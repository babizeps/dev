"""Abruf aller Quellen: Adapter aufrufen, speichern, protokollieren."""
from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import httpx

from .adapters import fetch_channel
from .config import Config
from .models import Channel, Source
from .store import iso, now_iso, save_entry, sync_sources

log = logging.getLogger(__name__)


@dataclass
class ChannelResult:
    source_id: str
    channel: str
    found: int = 0
    new: int = 0
    error: str | None = None


def run(conn: sqlite3.Connection, config: Config, client: httpx.Client,
        only: set[str] | None = None, since: datetime | None = None) -> list[ChannelResult]:
    since = since or datetime.now(timezone.utc) - timedelta(days=config.archive_days)
    sync_sources(conn, config.sources)
    results = []
    for source in config.sources:
        if only and source.id not in only:
            continue
        for channel in source.channels:
            results.append(_fetch_one(conn, client, source, channel, since))
    return results


def _fetch_one(conn: sqlite3.Connection, client: httpx.Client, source: Source,
               channel: Channel, since: datetime) -> ChannelResult:
    result = ChannelResult(source.id, channel.key)
    started = now_iso()
    newest = None
    try:
        entries = fetch_channel(client, channel, since)
        with conn:
            for entry in entries:
                result.found += 1
                if save_entry(conn, source, channel.key, entry):
                    result.new += 1
                if entry.published_at and (newest is None or entry.published_at > newest):
                    newest = entry.published_at
    except Exception as exc:  # ein kaputter Kanal darf den Rest nicht aufhalten
        result.error = f"{type(exc).__name__}: {exc}"[:500]
        log.warning("Abruf fehlgeschlagen: %s/%s – %s", source.id, channel.key, result.error)

    finished = now_iso()
    with conn:
        conn.execute(
            """INSERT INTO fetch_log (source_id, channel, started_at, finished_at, status,
                                      n_found, n_new, newest_at, error)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (source.id, channel.key, started, finished, "error" if result.error else "ok",
             result.found, result.new, iso(newest), result.error),
        )
        if result.error:
            conn.execute("UPDATE sources SET last_fetch_at = ?, last_error = ? WHERE id = ?",
                         (finished, result.error, source.id))
        else:
            conn.execute(
                "UPDATE sources SET last_fetch_at = ?, last_success_at = ?, last_error = NULL WHERE id = ?",
                (finished, finished, source.id))
    return result

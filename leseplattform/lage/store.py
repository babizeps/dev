"""Speichern von Quellen und Einträgen inklusive Duplikaterkennung."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from .models import Entry, Source
from .normalize import canonical_url, title_key


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def iso(value: datetime | None) -> str | None:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds") if value else None


def sync_sources(conn: sqlite3.Connection, sources: list[Source]) -> None:
    """Quellen aus der Konfiguration anlegen bzw. Name/Sprache aktualisieren.

    Status und Gewicht bleiben unberührt – die gehören dem Lernprozess.
    """
    with conn:
        for s in sources:
            conn.execute(
                """INSERT INTO sources (id, name, lang) VALUES (?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET name = excluded.name, lang = excluded.lang""",
                (s.id, s.name, s.lang),
            )


def find_duplicate(conn: sqlite3.Connection, source_id: str, entry: Entry) -> int | None:
    checks: list[tuple[str, tuple]] = []
    if entry.guid:
        checks.append(("source_id = ? AND guid = ?", (source_id, entry.guid)))
    checks.append(("canonical_url = ?", (canonical_url(entry.url),)))
    if entry.doi:
        checks.append(("doi = ?", (entry.doi,)))
    key = title_key(entry.title)
    if key:
        checks.append(("title_key = ?", (key,)))
    for where, params in checks:
        row = conn.execute(f"SELECT id FROM items WHERE {where} LIMIT 1", params).fetchone()
        if row:
            return row["id"]
    return None


def save_entry(conn: sqlite3.Connection, source: Source, channel: str, entry: Entry) -> bool:
    """Speichert einen Eintrag. Gibt True zurück, wenn er neu war.

    Bei einem Duplikat werden nur fehlende Felder ergänzt.
    """
    existing = find_duplicate(conn, source.id, entry)
    if existing is not None:
        conn.execute(
            """UPDATE items SET
                   abstract     = CASE WHEN abstract IS NULL OR length(abstract) < length(?)
                                       THEN ? ELSE abstract END,
                   pdf_url      = COALESCE(pdf_url, ?),
                   doi          = COALESCE(doi, ?),
                   published_at = COALESCE(published_at, ?)
               WHERE id = ?""",
            (entry.abstract or "", entry.abstract, entry.pdf_url, entry.doi,
             iso(entry.published_at), existing),
        )
        return False
    conn.execute(
        """INSERT INTO items (source_id, channel, guid, url, canonical_url, doi, title, title_key,
                              authors, published_at, item_type, abstract, pdf_url, tags, lang, fetched_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            source.id, channel, entry.guid, entry.url, canonical_url(entry.url), entry.doi,
            entry.title, title_key(entry.title), json.dumps(entry.authors, ensure_ascii=False),
            iso(entry.published_at), entry.item_type, entry.abstract, entry.pdf_url,
            json.dumps(entry.tags, ensure_ascii=False), source.lang, now_iso(),
        ),
    )
    return True

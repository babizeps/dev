"""Befehlszeile: `lage fetch`, `lage status`, `lage latest`."""
from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import compare, curator, db, fetch
from .config import DEFAULT_DB, DEFAULT_SOURCES, ROOT, load_config, load_curator_settings
from .http import make_client

STALE_DAYS = 120  # jüngster Eintrag älter als das → Feed wirkt verwaist


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lage", description="Die Lage – Leseplattform")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="Pfad zur Datenbank")
    parser.add_argument("--sources", type=Path, default=DEFAULT_SOURCES, help="Pfad zur Quellenliste")
    sub = parser.add_subparsers(dest="command", required=True)

    p_fetch = sub.add_parser("fetch", help="Neue Publikationen abrufen")
    p_fetch.add_argument("--source", action="append", help="Nur diese Quelle (mehrfach möglich)")
    p_fetch.add_argument("--since", help="Nur Einträge ab Datum (JJJJ-MM-TT), Standard: archive_days")

    sub.add_parser("status", help="Zustand der Quellen anzeigen")

    p_latest = sub.add_parser("latest", help="Neueste Einträge anzeigen")
    p_latest.add_argument("-n", type=int, default=20)

    p_curate = sub.add_parser("curate", help="Offene Einträge vom Kurator bewerten lassen")
    p_curate.add_argument("--limit", type=int, help="Höchstens so viele Einträge")

    p_compare = sub.add_parser("compare", help="Kurator-Modelle an echten Texten vergleichen")
    p_compare.add_argument("--per-source", type=int, default=1)
    p_compare.add_argument("--out", type=Path, default=ROOT / "berichte" / "modellvergleich.md")

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    conn = db.connect(args.db)

    if args.command == "fetch":
        return _cmd_fetch(conn, args)
    if args.command == "status":
        return _cmd_status(conn)
    if args.command == "latest":
        return _cmd_latest(conn, args.n)
    if args.command == "curate":
        return _cmd_curate(conn, args)
    if args.command == "compare":
        return _cmd_compare(conn, args)
    return 1


def _cmd_curate(conn, args) -> int:
    settings = load_curator_settings()
    curator.api_key()  # früh und verständlich scheitern
    with make_client() as client:
        ok, failed, cost = curator.curate_pending(conn, client, settings, args.limit)
    print(f"{ok} kuratiert, {failed} fehlgeschlagen, Kosten {cost:.4f} $ (Modell {settings.model})")
    return 1 if failed else 0


def _cmd_compare(conn, args) -> int:
    settings = load_curator_settings()
    curator.api_key()
    item_ids = compare.sample_items(conn, args.per_source)
    print(f"Vergleiche {len(settings.compare_models)} Modelle an {len(item_ids)} Texten …")
    with make_client() as client:
        stats = compare.run(conn, client, settings.compare_models, item_ids, settings.reasoning_effort)
    compare.write_report(conn, stats, item_ids, args.out)
    for model, s in stats.items():
        print(f"{model:40s} {s.ok} ok, {s.failed} Fehler, {s.cost:.4f} $")
    print(f"Bericht: {args.out}")
    return 0


def _cmd_fetch(conn, args) -> int:
    config = load_config(args.sources)
    since = None
    if args.since:
        since = datetime.fromisoformat(args.since).replace(tzinfo=timezone.utc)
    with make_client() as client:
        results = fetch.run(conn, config, client, only=set(args.source or []) or None, since=since)
    for r in results:
        state = f"FEHLER {r.error}" if r.error else f"{r.found:4d} gefunden, {r.new:4d} neu"
        print(f"{r.source_id:8s} {r.channel:14s} {state}")
    return 1 if any(r.error for r in results) else 0


def _cmd_status(conn) -> int:
    # letzter Abruf je Quelle und Kanal; Quellen ohne Abruf erscheinen mit leeren Feldern
    rows = conn.execute(
        """WITH last AS (
               SELECT * FROM fetch_log
               WHERE id IN (SELECT MAX(id) FROM fetch_log GROUP BY source_id, channel))
           SELECT s.id, l.channel, l.status AS last_status, l.finished_at, l.newest_at, l.error,
                  (SELECT COUNT(*) FROM items i WHERE i.source_id = s.id) AS n_items
           FROM sources s LEFT JOIN last l ON l.source_id = s.id
           ORDER BY s.id, l.channel"""
    ).fetchall()
    stale_before = (datetime.now(timezone.utc) - timedelta(days=STALE_DAYS)).isoformat()
    for r in rows:
        if r["last_status"] is None:
            note = "noch nie abgerufen"
        elif r["last_status"] == "error":
            note = f"FEHLER: {r['error']}"
        elif r["newest_at"] and r["newest_at"] < stale_before:
            note = f"VERALTET? jüngster Eintrag {r['newest_at'][:10]}"
        else:
            note = f"ok, zuletzt {r['finished_at'][:16]}"
        print(f"{r['id']:8s} {r['channel'] or '-':14s} {r['n_items']:5d} Einträge  {note}")
    return 0


def _cmd_latest(conn, n: int) -> int:
    rows = conn.execute(
        """SELECT source_id, published_at, title, authors FROM items
           ORDER BY COALESCE(published_at, fetched_at) DESC LIMIT ?""", (n,)
    ).fetchall()
    for r in rows:
        authors = ", ".join(json.loads(r["authors"])[:2])
        date = (r["published_at"] or "")[:10]
        print(f"{date}  {r['source_id']:7s} {r['title'][:80]}" + (f"  – {authors}" if authors else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Feed-Abfragen und Ranking (Phase 3: Qualität × Frische).

Das persönliche Interessenprofil kommt in Phase 5 dazu; bis dahin ordnet der
Feed nach Kurator-Qualität und Aktualität.
"""
from __future__ import annotations

import json
import math
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone

from .curator import PROMPT_VERSION
from .extract import MAX_BODY

HALF_LIFE_DAYS = 14.0
WORDS_PER_MINUTE = 220
EVENT_KINDS = {"seen", "open", "original", "heart", "unheart"}


@dataclass
class Card:
    id: int
    title: str
    url: str
    pdf_url: str | None
    source: str
    authors: list[str]
    published_at: datetime | None
    note: str
    quality: int
    text_type: str
    rubric: str
    fields: list[str]
    tags: list[str]
    abstract: str | None
    reading_minutes: int | None
    hearted: bool
    score: float


def _parse_dt(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def freshness(published: datetime | None, now: datetime) -> float:
    if not published:
        return 0.3
    age_days = max(0.0, (now - published).total_seconds() / 86400)
    return math.pow(0.5, age_days / HALF_LIFE_DAYS)


def score(quality: int, published: datetime | None, now: datetime) -> float:
    # Qualität zählt quadratisch: eine 8 schlägt eine 6 auch, wenn sie ein paar Tage älter ist.
    return (quality / 10) ** 2 * freshness(published, now)


def reading_minutes(body: str | None, abstract: str | None) -> int | None:
    # Nur wenn der ganze Haupttext vorliegt; ein auf MAX_BODY gekürzter Auszug sagt nichts.
    if not body or len(body) >= MAX_BODY - 100:
        return None
    return max(1, round(len(body.split()) / WORDS_PER_MINUTE))


_BASE_SQL = """
    SELECT i.id, i.title, i.url, i.pdf_url, i.authors, i.published_at, i.fetched_at, i.abstract, i.body,
           s.name AS source, c.note, c.quality, c.text_type, c.fields, c.tags,
           COALESCE((SELECT e.kind = 'heart' FROM events e
                     WHERE e.item_id = i.id AND e.kind IN ('heart', 'unheart')
                     ORDER BY e.id DESC LIMIT 1), 0) AS hearted
    FROM items i
    JOIN sources s ON s.id = i.source_id
    JOIN curation c ON c.item_id = i.id AND c.model = ? AND c.prompt_version = ?
"""


def _card(row: sqlite3.Row, now: datetime) -> Card:
    published = _parse_dt(row["published_at"])
    fields = json.loads(row["fields"])
    return Card(
        id=row["id"], title=row["title"], url=row["url"], pdf_url=row["pdf_url"],
        source=row["source"], authors=json.loads(row["authors"]), published_at=published,
        note=row["note"], quality=row["quality"], text_type=row["text_type"],
        rubric=fields[0] if fields else row["text_type"], fields=fields,
        tags=json.loads(row["tags"]), abstract=row["abstract"],
        reading_minutes=reading_minutes(row["body"], row["abstract"]),
        hearted=bool(row["hearted"]), score=score(row["quality"], published, now),
    )


def ranked(conn: sqlite3.Connection, model: str, offset: int = 0, limit: int = 20,
           now: datetime | None = None) -> list[Card]:
    now = now or datetime.now(timezone.utc)
    rows = conn.execute(_BASE_SQL + " WHERE c.include = 1", (model, PROMPT_VERSION)).fetchall()
    cards = sorted((_card(r, now) for r in rows), key=lambda c: c.score, reverse=True)
    return cards[offset:offset + limit]


def get_card(conn: sqlite3.Connection, model: str, item_id: int) -> Card | None:
    row = conn.execute(_BASE_SQL + " WHERE i.id = ?", (model, PROMPT_VERSION, item_id)).fetchone()
    return _card(row, datetime.now(timezone.utc)) if row else None


def record_event(conn: sqlite3.Connection, item_id: int, kind: str, ms: int | None = None,
                 context: str | None = None) -> bool:
    if kind not in EVENT_KINDS:
        return False
    if not conn.execute("SELECT 1 FROM items WHERE id = ?", (item_id,)).fetchone():
        return False
    if ms is not None:
        ms = max(0, min(int(ms), 30 * 60 * 1000))  # Ausreißer kappen (Tab offen gelassen)
    with conn:
        conn.execute(
            "INSERT INTO events (item_id, kind, ms, context, created_at) VALUES (?, ?, ?, ?, ?)",
            (item_id, kind, ms, context, datetime.now(timezone.utc).isoformat(timespec="seconds")),
        )
    return True


def reading_stats(conn: sqlite3.Connection) -> dict:
    """Einfache Kennzahlen für die Profilseite (bis Phase 5 das echte Profil liefert)."""
    opened = conn.execute(
        "SELECT COUNT(DISTINCT item_id) FROM events WHERE kind IN ('open','original')").fetchone()[0]
    dwell = conn.execute(
        "SELECT COALESCE(SUM(ms), 0) FROM events WHERE kind = 'seen'").fetchone()[0]
    sources = conn.execute(
        """SELECT s.name, COUNT(DISTINCT e.item_id) AS n FROM events e
           JOIN items i ON i.id = e.item_id JOIN sources s ON s.id = i.source_id
           WHERE e.kind IN ('open','original','heart') GROUP BY s.name ORDER BY n DESC LIMIT 5""").fetchall()
    tags: dict[str, int] = {}
    for (raw,) in conn.execute(
            """SELECT c.tags FROM events e JOIN curation c ON c.item_id = e.item_id
               WHERE e.kind IN ('open','original','heart')""").fetchall():
        for tag in json.loads(raw):
            tags[tag] = tags.get(tag, 0) + 1
    top_tags = sorted(tags.items(), key=lambda kv: kv[1], reverse=True)[:8]
    events = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    return {"opened": opened, "dwell_minutes": round(dwell / 60000), "sources": sources,
            "tags": top_tags, "events": events}

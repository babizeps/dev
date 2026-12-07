"""SQLite-Datenbank: Schema und Verbindung.

Weitere Tabellen (curation, embeddings, events, profile) kommen in späteren
Phasen als neue Migrationsschritte dazu.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

MIGRATIONS: list[str] = [
    # 1 – Fundament
    """
    CREATE TABLE sources (
        id              TEXT PRIMARY KEY,
        name            TEXT NOT NULL,
        lang            TEXT,
        status          TEXT NOT NULL DEFAULT 'active',  -- active | trial | paused
        weight          REAL NOT NULL DEFAULT 1.0,
        last_fetch_at   TEXT,
        last_success_at TEXT,
        last_error      TEXT
    );

    CREATE TABLE items (
        id            INTEGER PRIMARY KEY,
        source_id     TEXT NOT NULL REFERENCES sources(id),
        channel       TEXT NOT NULL,
        guid          TEXT,
        url           TEXT NOT NULL,
        canonical_url TEXT NOT NULL UNIQUE,
        doi           TEXT UNIQUE,
        title         TEXT NOT NULL,
        title_key     TEXT,
        authors       TEXT NOT NULL DEFAULT '[]',   -- JSON-Liste
        published_at  TEXT,                         -- ISO 8601, UTC
        item_type     TEXT,
        abstract      TEXT,
        pdf_url       TEXT,
        tags          TEXT NOT NULL DEFAULT '[]',   -- JSON-Liste (Quellen-Kategorien)
        lang          TEXT,
        fetched_at    TEXT NOT NULL
    );
    CREATE INDEX items_title_key ON items(title_key);
    CREATE INDEX items_published ON items(published_at);
    CREATE UNIQUE INDEX items_source_guid ON items(source_id, guid) WHERE guid IS NOT NULL;

    CREATE TABLE fetch_log (
        id          INTEGER PRIMARY KEY,
        source_id   TEXT NOT NULL,
        channel     TEXT NOT NULL,
        started_at  TEXT NOT NULL,
        finished_at TEXT,
        status      TEXT NOT NULL,      -- ok | error
        n_found     INTEGER NOT NULL DEFAULT 0,
        n_new       INTEGER NOT NULL DEFAULT 0,
        newest_at   TEXT,               -- jüngster Eintrag im Abruf (erkennt veraltete Feeds)
        error       TEXT
    );
    """,
    # 2 – Kurator
    """
    ALTER TABLE items ADD COLUMN body TEXT;              -- ausgelesener Haupttext (gekürzt)
    ALTER TABLE items ADD COLUMN body_fetched_at TEXT;   -- auch bei Fehlschlag gesetzt

    CREATE TABLE curation (
        item_id        INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
        model          TEXT NOT NULL,
        prompt_version INTEGER NOT NULL,
        note           TEXT NOT NULL,        -- Kurator-Notiz, deutsch
        quality        INTEGER NOT NULL,     -- 1–10
        text_type      TEXT NOT NULL,
        fields         TEXT NOT NULL,        -- JSON-Liste der vier Themenfelder
        tags           TEXT NOT NULL,        -- JSON-Liste freier Tags
        include        INTEGER NOT NULL,     -- gehört in den Feed?
        reason         TEXT,
        input_tokens   INTEGER,
        output_tokens  INTEGER,
        cost           REAL,                 -- US-Dollar laut OpenRouter
        created_at     TEXT NOT NULL,
        PRIMARY KEY (item_id, model, prompt_version)
    );
    """,
    # 3 – Leseverhalten
    """
    CREATE TABLE events (
        id         INTEGER PRIMARY KEY,
        item_id    INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
        kind       TEXT NOT NULL,     -- seen | open | original | heart | unheart
        ms         INTEGER,           -- Verweildauer bei "seen"
        context    TEXT,              -- feed | article
        created_at TEXT NOT NULL
    );
    CREATE INDEX events_item ON events(item_id);
    CREATE INDEX events_kind_time ON events(kind, created_at);
    """,
]


def connect(path: Path | str) -> sqlite3.Connection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    migrate(conn)
    return conn


def migrate(conn: sqlite3.Connection) -> None:
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
        with conn:
            conn.executescript(script)
            conn.execute(f"PRAGMA user_version = {number}")

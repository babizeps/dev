"""Der Kurator: bewertet jede Publikation über ein Open-Source-Modell (OpenRouter)."""
from __future__ import annotations

import json
import logging
import os
import sqlite3
import subprocess
import sys
from dataclasses import dataclass
from typing import Callable

import httpx

from . import http
from .config import CuratorSettings
from .extract import main_text
from .store import now_iso

log = logging.getLogger(__name__)

API_URL = "https://openrouter.ai/api/v1/chat/completions"
PROMPT_VERSION = 1
BODY_IF_ABSTRACT_SHORTER_THAN = 600

FIELDS = [
    "Sicherheit und Nachrichtendienste",
    "Militär und Technologie",
    "Politik und Strategie",
    "Gesellschaftlicher Wandel",
]
TEXT_TYPES = [
    "Studie", "Analyse", "Kommentar", "Fachartikel", "Rezension", "Interview",
    "Podcast/Video", "Veranstaltung", "Pressemitteilung", "Sonstiges",
]

SYSTEM_PROMPT = f"""Du bist der Kurator einer persönlichen Leseplattform für einen sehr \
anspruchsvollen Leser. Themen: aktuelle, historische und strategische Fragen in vier Feldern: \
{", ".join(FIELDS)}.

Du erhältst Metadaten und – falls verfügbar – Abstract oder Haupttext einer Publikation. \
Bewerte sie und antworte ausschließlich im vorgegebenen JSON-Format.

Regeln:
- note: 2–3 Sätze auf Deutsch, auch bei englischen Texten. Was ist die Frage, was die \
Kernthese oder der Befund, und warum ist das relevant oder neu? Sachlich, keine Werbesprache, \
keine Floskeln wie „Der Text beleuchtet“. Erfinde nichts: Steht nur der Titel zur Verfügung, \
sage knapp, worum es dem Titel nach geht, und dass der Inhalt nicht vorlag.
- quality (1–10), gemessen an Substanz, Originalität und Quellenbasis:
  9–10 originäre Forschung oder Analyse mit neuer These und starker Quellenbasis;
  7–8 fundierte Analyse mit eigenem Argument;
  5–6 solider Kommentar oder Überblick;
  3–4 dünn, wiederholt Bekanntes;
  1–2 kein inhaltlicher Beitrag.
  Fehlt der Inhalt, schätze vorsichtig aus Quelle und Textart und vergib höchstens 6.
- text_type: die Textart.
- fields: 1–2 der vier Themenfelder, wörtlich.
- tags: 3–6 kurze, spezifische deutsche Schlagworte (z. B. „Drohnenabwehr“, „Ostsee“, \
„Kalter Krieg“), keine allgemeinen wie „Politik“.
- include: false für Veranstaltungshinweise, Pressemitteilungen, Stellenanzeigen, \
Jahresberichte, reine Ankündigungen, Tätigkeitsberichte und Texte ohne Bezug zu den vier \
Feldern; sonst true.
- reason: ein kurzer Satz zur Begründung von quality und include."""

SCHEMA = {
    "type": "object",
    "properties": {
        "note": {"type": "string"},
        "quality": {"type": "integer", "minimum": 1, "maximum": 10},
        "text_type": {"type": "string", "enum": TEXT_TYPES},
        "fields": {"type": "array", "items": {"type": "string", "enum": FIELDS}},
        "tags": {"type": "array", "items": {"type": "string"}},
        "include": {"type": "boolean"},
        "reason": {"type": "string"},
    },
    "required": ["note", "quality", "text_type", "fields", "tags", "include", "reason"],
    "additionalProperties": False,
}


@dataclass
class Curation:
    note: str
    quality: int
    text_type: str
    fields: list[str]
    tags: list[str]
    include: bool
    reason: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost: float | None = None


class CuratorError(RuntimeError):
    pass


KEYCHAIN_SERVICE = "lage-openrouter"


def api_key() -> str:
    """Key aus der Umgebung oder – auf dem Mac – aus dem Schlüsselbund."""
    key = os.environ.get("OPENROUTER_API_KEY") or _keychain_key()
    if not key:
        raise CuratorError("Kein OpenRouter-Key: OPENROUTER_API_KEY setzen oder im "
                           "Schlüsselbund hinterlegen (siehe README)")
    return key


def _keychain_key() -> str | None:
    if sys.platform != "darwin":
        return None
    try:
        out = subprocess.run(
            ["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-w"],
            capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode != 0:
        return None
    return out.stdout.strip() or None


def ensure_body(conn: sqlite3.Connection, client: httpx.Client, item: sqlite3.Row) -> str | None:
    """Holt den Haupttext der Artikelseite, wenn der Abstract zu kurz ist (einmalig)."""
    if item["body"] or item["body_fetched_at"]:
        return item["body"]
    if item["abstract"] and len(item["abstract"]) >= BODY_IF_ABSTRACT_SHORTER_THAN:
        return None
    if item["url"].lower().endswith(".pdf"):
        body = None  # PDFs folgen später
    else:
        try:
            response = http.get(client, item["url"], attempts=2)
            body = main_text(response.text) if "html" in response.headers.get("content-type", "") else None
        except Exception as exc:
            log.info("Haupttext nicht abrufbar (%s): %s", item["url"], exc)
            body = None
    with conn:
        conn.execute("UPDATE items SET body = ?, body_fetched_at = ? WHERE id = ?",
                     (body, now_iso(), item["id"]))
    return body


def build_user_message(item: sqlite3.Row, source_name: str, body: str | None) -> str:
    authors = ", ".join(json.loads(item["authors"])) or "unbekannt"
    tags = ", ".join(json.loads(item["tags"])) or "–"
    lines = [
        f"Quelle: {source_name}",
        f"Titel: {item['title']}",
        f"Autoren: {authors}",
        f"Datum: {(item['published_at'] or 'unbekannt')[:10]}",
        f"Kategorien der Quelle: {tags}",
    ]
    if item["abstract"]:
        lines.append(f"\nAbstract/Teaser:\n{item['abstract']}")
    if body:
        lines.append(f"\nHaupttext (Auszug):\n{body}")
    if not item["abstract"] and not body:
        lines.append("\n(Kein Inhalt verfügbar – nur Metadaten.)")
    return "\n".join(lines)


def call_model(client: httpx.Client, model: str, user_message: str,
               reasoning_effort: str | None = None) -> Curation:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "kuration", "strict": True, "schema": SCHEMA},
        },
        "provider": {"require_parameters": True},
        "usage": {"include": True},
        "temperature": 0.2,
    }
    if reasoning_effort:
        payload["reasoning"] = {"effort": reasoning_effort}
    response = client.post(API_URL, json=payload,
                           headers={"Authorization": f"Bearer {api_key()}"}, timeout=180)
    if response.status_code != 200:
        raise CuratorError(f"OpenRouter {response.status_code}: {response.text[:300]}")
    data = response.json()
    if "error" in data:
        raise CuratorError(f"OpenRouter: {data['error']}")
    content = data["choices"][0]["message"].get("content") or ""
    return parse_curation(content, data.get("usage") or {})


def parse_curation(content: str, usage: dict) -> Curation:
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("json").strip()
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise CuratorError(f"Antwort ist kein JSON: {text[:200]}") from exc
    quality = max(1, min(10, int(raw["quality"])))
    fields = [f for f in raw.get("fields", []) if f in FIELDS][:2]
    tags = [t.strip() for t in raw.get("tags", []) if t and t.strip()][:6]
    text_type = raw.get("text_type") if raw.get("text_type") in TEXT_TYPES else "Sonstiges"
    return Curation(
        note=raw["note"].strip(), quality=quality, text_type=text_type, fields=fields,
        tags=tags, include=bool(raw["include"]), reason=(raw.get("reason") or "").strip(),
        input_tokens=usage.get("prompt_tokens"), output_tokens=usage.get("completion_tokens"),
        cost=usage.get("cost"),
    )


def save_curation(conn: sqlite3.Connection, item_id: int, model: str, c: Curation) -> None:
    with conn:
        conn.execute(
            """INSERT OR REPLACE INTO curation (item_id, model, prompt_version, note, quality,
                   text_type, fields, tags, include, reason, input_tokens, output_tokens, cost, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (item_id, model, PROMPT_VERSION, c.note, c.quality, c.text_type,
             json.dumps(c.fields, ensure_ascii=False), json.dumps(c.tags, ensure_ascii=False),
             int(c.include), c.reason, c.input_tokens, c.output_tokens, c.cost, now_iso()),
        )


def curate_item(conn: sqlite3.Connection, client: httpx.Client, item_id: int, model: str,
                reasoning_effort: str | None = None) -> Curation:
    item = conn.execute(
        "SELECT i.*, s.name AS source_name FROM items i JOIN sources s ON s.id = i.source_id WHERE i.id = ?",
        (item_id,),
    ).fetchone()
    body = ensure_body(conn, client, item)
    curation = call_model(client, model, build_user_message(item, item["source_name"], body),
                          reasoning_effort)
    save_curation(conn, item_id, model, curation)
    return curation


def pending_items(conn: sqlite3.Connection, model: str, limit: int | None = None) -> list[int]:
    rows = conn.execute(
        """SELECT id FROM items
           WHERE id NOT IN (SELECT item_id FROM curation WHERE model = ? AND prompt_version = ?)
           ORDER BY COALESCE(published_at, fetched_at) DESC
           LIMIT ?""",
        (model, PROMPT_VERSION, limit if limit else -1),
    ).fetchall()
    return [r["id"] for r in rows]


def curate_pending(conn: sqlite3.Connection, client: httpx.Client, settings: CuratorSettings,
                   limit: int | None = None,
                   progress: Callable[[int, int, str], None] | None = None) -> tuple[int, int, float]:
    """Kuratiert alle noch offenen Einträge. Gibt (erfolgreich, fehlgeschlagen, Kosten) zurück.

    `progress(nummer, gesamt, titel)` wird vor jedem Eintrag aufgerufen.
    """
    ok = failed = 0
    cost = 0.0
    todo = pending_items(conn, settings.model, limit)
    for number, item_id in enumerate(todo, start=1):
        if progress:
            title = conn.execute("SELECT title FROM items WHERE id = ?", (item_id,)).fetchone()[0]
            progress(number, len(todo), title)
        try:
            c = curate_item(conn, client, item_id, settings.model, settings.reasoning_effort)
            ok += 1
            cost += c.cost or 0.0
        except Exception as exc:
            failed += 1
            log.warning("Kuration fehlgeschlagen (Eintrag %s): %s", item_id, exc)
    return ok, failed, cost

"""Modellvergleich: dieselben Texte von mehreren Modellen kuratieren lassen."""
from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from . import curator


@dataclass
class ModelStats:
    ok: int = 0
    failed: int = 0
    cost: float = 0.0
    seconds: float = 0.0
    results: dict[int, curator.Curation | str] = field(default_factory=dict)


def sample_items(conn: sqlite3.Connection, per_source: int = 1, extra: dict[str, int] | None = None) -> list[int]:
    """Neueste Einträge je Quelle, bevorzugt solche mit Inhalt."""
    ids: list[int] = []
    for (source_id,) in conn.execute("SELECT id FROM sources ORDER BY id").fetchall():
        n = per_source + (extra or {}).get(source_id, 0)
        rows = conn.execute(
            """SELECT id FROM items WHERE source_id = ?
               ORDER BY (abstract IS NOT NULL) DESC, COALESCE(published_at, fetched_at) DESC LIMIT ?""",
            (source_id, n),
        ).fetchall()
        ids += [r["id"] for r in rows]
    return ids


def run(conn: sqlite3.Connection, client: httpx.Client, models: list[str], item_ids: list[int],
        reasoning_effort: str | None) -> dict[str, ModelStats]:
    stats = {m: ModelStats() for m in models}
    for item_id in item_ids:
        for model in models:
            s = stats[model]
            start = time.monotonic()
            try:
                c = curator.curate_item(conn, client, item_id, model, reasoning_effort)
                s.ok += 1
                s.cost += c.cost or 0.0
                s.results[item_id] = c
            except Exception as exc:
                s.failed += 1
                s.results[item_id] = f"Fehler: {exc}"[:300]
            s.seconds += time.monotonic() - start
    return stats


def write_report(conn: sqlite3.Connection, stats: dict[str, ModelStats], item_ids: list[int],
                 path: Path) -> None:
    lines = ["# Modellvergleich Kurator", "",
             f"{len(item_ids)} Texte, je einmal von jedem Modell kuratiert "
             f"(Prompt-Version {curator.PROMPT_VERSION}).", "",
             "| Modell | erfolgreich | Fehler | Kosten gesamt | Kosten je Text | Zeit je Text |",
             "|---|---|---|---|---|---|"]
    for model, s in stats.items():
        per = s.cost / s.ok if s.ok else 0
        secs = s.seconds / max(1, s.ok + s.failed)
        lines.append(f"| `{model}` | {s.ok} | {s.failed} | {s.cost:.4f} $ | {per:.5f} $ | {secs:.0f} s |")
    lines += ["", "Hochgerechnet auf 1.000 Texte (etwa ein Jahr Archiv):", ""]
    for model, s in stats.items():
        if s.ok:
            lines.append(f"- `{model}`: ca. {s.cost / s.ok * 1000:.2f} $")
    lines.append("")

    for item_id in item_ids:
        item = conn.execute(
            "SELECT i.title, i.url, i.abstract, i.body, s.name FROM items i JOIN sources s ON s.id = i.source_id WHERE i.id = ?",
            (item_id,)).fetchone()
        basis = "Haupttext" if item["body"] else ("Abstract" if item["abstract"] else "nur Titel")
        lines += ["---", "", f"## {item['title']}", "",
                  f"{item['name']} · Grundlage: {basis} · [Original]({item['url']})", ""]
        for model, s in stats.items():
            r = s.results.get(item_id)
            lines.append(f"**{model}**")
            lines.append("")
            if isinstance(r, curator.Curation):
                verdict = "in den Feed" if r.include else "aussortiert"
                lines.append(f"Qualität {r.quality}/10 · {r.text_type} · {verdict} · "
                             f"{', '.join(r.fields)}")
                lines.append("")
                lines.append(f"> {r.note}")
                lines.append("")
                lines.append(f"Tags: {', '.join(r.tags)}  ")
                lines.append(f"Begründung: {r.reason}")
            else:
                lines.append(str(r))
            lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def as_json(stats: dict[str, ModelStats]) -> str:
    return json.dumps({m: {"ok": s.ok, "failed": s.failed, "cost": s.cost} for m, s in stats.items()})

"""Adapter für Zeitschriften über die Crossref-API (per ISSN)."""
from __future__ import annotations

from datetime import datetime, timezone

import httpx

from .. import http
from ..models import Channel, Entry
from ..normalize import clean_text, normalize_doi

API = "https://api.crossref.org/journals/{issn}/works"
PAGE_SIZE = 100
MAX_PAGES = 20
FIELDS = "DOI,URL,title,subtitle,author,published,abstract,type,link"

# Crossref-Typen, die keine eigenständigen Beiträge sind
SKIP_TYPES = {"journal-issue", "journal-volume", "journal"}


def fetch(client: httpx.Client, channel: Channel, since: datetime) -> list[Entry]:
    # Crossref erlaubt mit Cursor keine Sortierung nach Datum – der Filter reicht.
    params = {
        "filter": f"from-pub-date:{since.date().isoformat()}",
        "rows": PAGE_SIZE,
        "select": FIELDS,
        "cursor": "*",
    }
    entries: list[Entry] = []
    for _ in range(MAX_PAGES):
        message = http.get(client, API.format(issn=channel.issn), params=params).json()["message"]
        items = message.get("items", [])
        entries += [e for e in (to_entry(i) for i in items) if e]
        cursor = message.get("next-cursor")
        if not items or not cursor or len(items) < PAGE_SIZE:
            break
        params["cursor"] = cursor
    return entries


def to_entry(item: dict) -> Entry | None:
    if item.get("type") in SKIP_TYPES:
        return None
    title = clean_text(" ".join(item.get("title") or []))
    doi = normalize_doi(item.get("DOI"))
    if not title or not doi:
        return None
    subtitle = clean_text(" ".join(item.get("subtitle") or []))
    if subtitle:
        title = f"{title}: {subtitle}"
    abstract = clean_text(item.get("abstract"))
    if abstract and abstract.lower().startswith("abstract "):
        abstract = abstract[len("abstract "):]
    return Entry(
        title=title,
        url=item.get("URL") or f"https://doi.org/{doi}",
        guid=doi,
        published_at=_date(item.get("published")),
        authors=[_author(a) for a in item.get("author", []) if _author(a)],
        abstract=abstract,
        item_type=item.get("type"),
        pdf_url=_pdf(item.get("link", [])),
        doi=doi,
    )


def _author(a: dict) -> str:
    return " ".join(p for p in (a.get("given"), a.get("family")) if p) or a.get("name", "")


def _date(value: dict | None) -> datetime | None:
    parts = (value or {}).get("date-parts", [[None]])[0]
    if not parts or parts[0] is None:
        return None
    year, month, day = (list(parts) + [1, 1])[:3]
    return datetime(year, month or 1, day or 1, tzinfo=timezone.utc)


def _pdf(links: list[dict]) -> str | None:
    for link in links:
        if link.get("content-type") == "application/pdf":
            return link.get("URL")
    return None

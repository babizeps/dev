"""Adapter für RSS- und Atom-Feeds."""
from __future__ import annotations

import re
from calendar import timegm
from datetime import datetime, timezone

import feedparser
import httpx

from .. import http
from ..models import Channel, Entry
from ..normalize import clean_text, normalize_doi

MAX_ABSTRACT = 4000
_AUTHOR_SPLIT = re.compile(r"\s*(?:,|;|&|\band\b|\bund\b)\s*")
_AUTHOR_JUNK = {"[object object]", "anonymous", "admin"}
# WordPress-Standardzeilen und vorangestelltes "Abstract:"
_BOILERPLATE = re.compile(
    r"\s*(The post .{0,300}? appeared first on .{0,120}?|Der Beitrag .{0,300}? erschien zuerst auf .{0,120}?)\s*\.?\s*$",
    re.S)
_ABSTRACT_PREFIX = re.compile(r"^(abstract|zusammenfassung)\s*:\s*", re.I)


def fetch(client: httpx.Client, channel: Channel, since: datetime) -> list[Entry]:
    response = http.get(client, channel.url)
    return parse(response.content, since)


def parse(content: bytes, since: datetime) -> list[Entry]:
    parsed = feedparser.parse(content)
    if parsed.bozo and not parsed.entries:
        raise ValueError(f"Feed nicht lesbar: {parsed.bozo_exception}")
    entries = []
    for e in parsed.entries:
        entry = _to_entry(e)
        if entry is None:
            continue
        if entry.published_at and entry.published_at < since:
            continue
        entries.append(entry)
    return entries


def _to_entry(e) -> Entry | None:
    title = clean_text(e.get("title"))
    link = e.get("link")
    if not title or not link:
        return None
    return Entry(
        title=title,
        url=link,
        guid=e.get("id") or None,
        published_at=_date(e),
        authors=split_authors([a.get("name", "") for a in e.get("authors", [])]),
        abstract=_abstract(e),
        pdf_url=_pdf(e),
        doi=normalize_doi(e.get("dc_identifier")),
        tags=[t.term for t in e.get("tags", []) if t.get("term")],
    )


def split_authors(names: list[str]) -> list[str]:
    result: list[str] = []
    for name in names:
        for part in _AUTHOR_SPLIT.split(name or ""):
            part = part.strip()
            if part and part.lower() not in _AUTHOR_JUNK and part not in result:
                result.append(part)
    return result


def _date(e) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        value = e.get(key)
        if value:
            return datetime.fromtimestamp(timegm(value), tz=timezone.utc)
    return None


def _abstract(e) -> str | None:
    candidates = [clean_text(e.get("summary"))]
    candidates += [clean_text(c.get("value")) for c in e.get("content", [])]
    candidates = [c for c in candidates if c]
    if not candidates:
        return None
    text = max(candidates, key=len)
    text = _ABSTRACT_PREFIX.sub("", _BOILERPLATE.sub("", text)).strip()
    return text[:MAX_ABSTRACT] or None


def _pdf(e) -> str | None:
    for link in list(e.get("enclosures", [])) + list(e.get("links", [])):
        href = link.get("href") or ""
        if link.get("type") == "application/pdf" or href.lower().endswith(".pdf"):
            return href
    return None

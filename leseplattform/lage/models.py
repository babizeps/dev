from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Entry:
    """Ein Eintrag, wie ihn ein Adapter liefert – unabhängig von der Quelle."""

    title: str
    url: str
    guid: str | None = None
    published_at: datetime | None = None
    authors: list[str] = field(default_factory=list)
    abstract: str | None = None
    item_type: str | None = None
    pdf_url: str | None = None
    doi: str | None = None
    tags: list[str] = field(default_factory=list)


@dataclass
class Channel:
    kind: str
    url: str | None = None
    issn: str | None = None
    label: str | None = None

    @property
    def key(self) -> str:
        return self.label or self.kind


@dataclass
class Source:
    id: str
    name: str
    lang: str | None
    channels: list[Channel]

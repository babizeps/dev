from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from .models import Channel, Source

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCES = ROOT / "config" / "sources.yaml"
DEFAULT_DB = ROOT / "data" / "lage.db"

KNOWN_KINDS = {"feed", "crossref"}


@dataclass
class Config:
    sources: list[Source]
    archive_days: int = 365


def load_config(path: Path = DEFAULT_SOURCES) -> Config:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    sources: list[Source] = []
    seen: set[str] = set()
    for s in raw.get("sources", []):
        sid = s["id"]
        if sid in seen:
            raise ValueError(f"Quelle '{sid}' ist doppelt definiert")
        seen.add(sid)
        channels = []
        for c in s.get("channels", []):
            kind = c["kind"]
            if kind not in KNOWN_KINDS:
                raise ValueError(f"Quelle '{sid}': unbekannte Kanal-Art '{kind}'")
            if kind == "feed" and not c.get("url"):
                raise ValueError(f"Quelle '{sid}': Feed-Kanal braucht 'url'")
            if kind == "crossref" and not c.get("issn"):
                raise ValueError(f"Quelle '{sid}': Crossref-Kanal braucht 'issn'")
            channels.append(Channel(kind=kind, url=c.get("url"), issn=c.get("issn"), label=c.get("label")))
        sources.append(Source(id=sid, name=s["name"], lang=s.get("lang"), channels=channels))
    return Config(sources=sources, archive_days=int(raw.get("archive_days", 365)))

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from .models import Channel, Source

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCES = ROOT / "config" / "sources.yaml"
DEFAULT_DB = ROOT / "data" / "lage.db"
DEFAULT_SETTINGS = ROOT / "config" / "settings.yaml"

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


@dataclass
class CuratorSettings:
    model: str
    reasoning_effort: str | None = "low"
    compare_models: list[str] | None = None


def load_curator_settings(path: Path = DEFAULT_SETTINGS) -> CuratorSettings:
    raw = (yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}).get("curator", {})
    if not raw.get("model"):
        raise ValueError("settings.yaml: curator.model fehlt")
    return CuratorSettings(
        model=raw["model"],
        reasoning_effort=raw.get("reasoning_effort"),
        compare_models=raw.get("compare_models") or [raw["model"]],
    )


@dataclass
class WebSettings:
    port: int = 8420
    access_code: str | None = None


def load_web_settings(path: Path = DEFAULT_SETTINGS) -> WebSettings:
    raw = (yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}).get("web", {}) or {}
    code = raw.get("access_code")
    return WebSettings(port=int(raw.get("port", 8420)), access_code=str(code) if code else None)

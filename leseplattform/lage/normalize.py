"""Bereinigung von Texten, URLs und Titeln für Speicherung und Duplikaterkennung."""
from __future__ import annotations

import html
import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")
_TRACKING = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref"}
_DOI = re.compile(r"10\.\d{4,9}/\S+", re.I)


def clean_text(value: str | None) -> str | None:
    """HTML entfernen, Entities auflösen, Leerraum glätten."""
    if not value:
        return None
    text = _TAG.sub(" ", value)
    text = html.unescape(text)
    text = text.replace("­", "")  # weiche Trennstriche
    text = _WS.sub(" ", text).strip()
    return text or None


def canonical_url(url: str) -> str:
    """URL ohne Tracking-Parameter, Fragment und abschließenden Schrägstrich."""
    parts = urlsplit(url.strip())
    query = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not k.lower().startswith("utm_") and k.lower() not in _TRACKING
    ]
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, urlencode(query), ""))


def title_key(title: str) -> str | None:
    """Vergleichsschlüssel für Titel; None bei zu kurzen Titeln (z. B. „Editorial“)."""
    text = unicodedata.normalize("NFKD", title.lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^a-z0-9]+", " ", text).strip()
    return text if len(text) >= 20 else None


def normalize_doi(value: str | None) -> str | None:
    if not value:
        return None
    match = _DOI.search(value)
    return match.group(0).rstrip(".").lower() if match else None

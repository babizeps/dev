"""Haupttext einer Artikelseite auslesen – als Grundlage für den Kurator."""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

MAX_BODY = 8000
_DROP = ["script", "style", "noscript", "nav", "header", "footer", "aside", "form",
         "button", "svg", "iframe", "figure"]
_WS = re.compile(r"\s+")


def main_text(html: str) -> str | None:
    """Liefert den vermutlichen Haupttext: <article>, <main> oder den textreichsten Block."""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(_DROP):
        tag.decompose()
    candidates = soup.find_all("article") + soup.find_all("main")
    if not candidates:
        candidates = soup.find_all(["div", "section"])
    best, best_len = None, 0
    for node in candidates:
        text = _paragraph_text(node)
        if len(text) > best_len:
            best, best_len = text, len(text)
    if not best or best_len < 300:
        return None
    return best[:MAX_BODY]


def _paragraph_text(node) -> str:
    parts = [p.get_text(" ", strip=True) for p in node.find_all(["p", "li", "h2", "h3"])]
    parts = [_WS.sub(" ", p.replace("­", "")) for p in parts if len(p) > 40]
    return "\n".join(parts)

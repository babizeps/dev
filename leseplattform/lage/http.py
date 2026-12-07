"""HTTP-Abruf mit Wiederholung bei vorübergehenden Fehlern."""
from __future__ import annotations

import time

import httpx

USER_AGENT = "Mozilla/5.0 (compatible; Leseplattform/0.1; persoenlicher Feed-Leser)"
RETRY_STATUS = {429, 500, 502, 503, 504}


def make_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(
        headers={"User-Agent": USER_AGENT},
        timeout=httpx.Timeout(30.0),
        follow_redirects=True,
        transport=transport,
    )


def get(client: httpx.Client, url: str, *, params: dict | None = None,
        attempts: int = 3, backoff: float = 2.0) -> httpx.Response:
    """GET mit bis zu `attempts` Versuchen; wirft beim letzten Fehlschlag."""
    for attempt in range(1, attempts + 1):
        try:
            response = client.get(url, params=params)
            if response.status_code in RETRY_STATUS and attempt < attempts:
                time.sleep(backoff * attempt)
                continue
            response.raise_for_status()
            return response
        except (httpx.TransportError, httpx.TimeoutException):
            if attempt == attempts:
                raise
            time.sleep(backoff * attempt)
    raise RuntimeError("unreachable")

"""Quellen-Adapter: jede Kanal-Art liefert eine Liste von `Entry`."""
from __future__ import annotations

from datetime import datetime
from typing import Callable

import httpx

from ..models import Channel, Entry
from . import crossref, feed

Fetcher = Callable[[httpx.Client, Channel, datetime], list[Entry]]

ADAPTERS: dict[str, Fetcher] = {
    "feed": feed.fetch,
    "crossref": crossref.fetch,
}


def fetch_channel(client: httpx.Client, channel: Channel, since: datetime) -> list[Entry]:
    return ADAPTERS[channel.kind](client, channel, since)

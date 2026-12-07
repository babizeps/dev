import json
from datetime import datetime, timezone

import httpx
import pytest

from lage import fetch
from lage.config import Config, load_config
from lage.http import make_client
from lage.models import Channel, Entry, Source
from lage.store import save_entry, sync_sources

from .conftest import SINCE, fixture_bytes

SWP = Source("swp", "SWP", "de", [Channel("feed", url="https://swp.test/rss")])
RUSI = Source("rusi", "RUSI", "en", [Channel("feed", url="https://rusi.test/a", label="A"),
                                     Channel("feed", url="https://rusi.test/b", label="B")])


def entry(**kw) -> Entry:
    base = dict(title="Abschreckung an der Ostflanke bis 2030", url="https://swp.test/p/1",
                guid="g1", published_at=datetime(2026, 12, 1, tzinfo=timezone.utc))
    base.update(kw)
    return Entry(**base)


def count(conn) -> int:
    return conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]


def test_dedupe_by_guid_url_doi_and_title(conn):
    sync_sources(conn, [SWP, RUSI])
    assert save_entry(conn, SWP, "feed", entry(doi="10.1/x"))
    assert not save_entry(conn, SWP, "feed", entry(url="https://swp.test/anders"))           # gleiche guid
    assert not save_entry(conn, SWP, "feed", entry(guid=None, url="https://swp.test/p/1/?utm_x=1"))  # URL
    assert not save_entry(conn, RUSI, "A", entry(guid="z", url="https://rusi.test/x", doi="10.1/X"))  # DOI
    assert not save_entry(conn, RUSI, "A", entry(guid="y", url="https://rusi.test/y",
                                                  title="Abschreckung an der Ostflanke – bis 2030!"))  # Titel
    assert count(conn) == 1


def test_short_titles_are_not_merged(conn):
    sync_sources(conn, [SWP])
    assert save_entry(conn, SWP, "feed", entry(title="Editorial", guid="a", url="https://swp.test/a"))
    assert save_entry(conn, SWP, "feed", entry(title="Editorial", guid="b", url="https://swp.test/b"))
    assert count(conn) == 2


def test_duplicate_fills_missing_fields(conn):
    sync_sources(conn, [SWP])
    save_entry(conn, SWP, "feed", entry(abstract="kurz"))
    save_entry(conn, SWP, "feed", entry(abstract="ein deutlich längerer Abstract", pdf_url="https://swp.test/x.pdf"))
    row = conn.execute("SELECT abstract, pdf_url FROM items").fetchone()
    assert row["abstract"] == "ein deutlich längerer Abstract"
    assert row["pdf_url"] == "https://swp.test/x.pdf"


def test_sync_sources_keeps_learned_weight(conn):
    sync_sources(conn, [SWP])
    conn.execute("UPDATE sources SET weight = 0.3, status = 'paused'")
    sync_sources(conn, [Source("swp", "SWP Berlin", "de", [])])
    row = conn.execute("SELECT name, weight, status FROM sources").fetchone()
    assert (row["name"], row["weight"], row["status"]) == ("SWP Berlin", 0.3, "paused")


def test_run_continues_after_failing_channel_and_logs(conn):
    rss = fixture_bytes("sample.rss")
    other_rss = rss.replace(b"example.org", b"rusi.test").replace(b"Ostflanke", b"Nordflanke")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "swp.test":
            return httpx.Response(200, content=rss)
        if request.url.path == "/a":
            return httpx.Response(503)
        return httpx.Response(200, content=other_rss)

    with make_client(httpx.MockTransport(handler)) as client:
        results = fetch.run(conn, Config([SWP, RUSI]), client, since=SINCE)

    by_key = {(r.source_id, r.channel): r for r in results}
    assert by_key[("swp", "feed")].new == 1
    assert by_key[("rusi", "A")].error and "503" in by_key[("rusi", "A")].error
    assert by_key[("rusi", "B")].new == 1
    log = conn.execute("SELECT source_id, channel, status, newest_at FROM fetch_log ORDER BY id").fetchall()
    assert [tuple(r)[:3] for r in log] == [("swp", "feed", "ok"), ("rusi", "A", "error"), ("rusi", "B", "ok")]
    assert log[0]["newest_at"] == "2026-12-04T09:00:00+00:00"
    # zweiter Lauf: nichts Neues
    with make_client(httpx.MockTransport(handler)) as client:
        again = fetch.run(conn, Config([SWP]), client, since=SINCE)
    assert again[0].new == 0


def test_crossref_pagination(conn):
    page = json.loads(fixture_bytes("crossref.json"))
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(dict(request.url.params))
        return httpx.Response(200, json=page)

    sirius = Source("sirius", "SIRIUS", "de", [Channel("crossref", issn="2510-2648")])
    with make_client(httpx.MockTransport(handler)) as client:
        (result,) = fetch.run(conn, Config([sirius]), client, since=SINCE)
    assert result.new == 1
    assert len(calls) == 1  # weniger als eine volle Seite → kein Folgeaufruf
    assert calls[0]["filter"] == "from-pub-date:2025-12-01"


def test_config_file_loads_and_validates(tmp_path):
    config = load_config()
    assert {s.id for s in config.sources} >= {"swp", "rusi", "sirius"}
    bad = tmp_path / "bad.yaml"
    bad.write_text("sources:\n  - id: x\n    name: X\n    channels:\n      - kind: feed\n")
    with pytest.raises(ValueError, match="braucht 'url'"):
        load_config(bad)

import json

import httpx
import pytest

from lage import curator, extract
from lage.config import CuratorSettings, load_curator_settings
from lage.http import make_client
from lage.models import Channel, Source
from lage.store import save_entry, sync_sources

from .test_store_and_fetch import entry

SRC = Source("swp", "SWP Berlin", "de", [Channel("feed", url="https://swp.test/rss")])

ARTICLE_HTML = """<html><body><nav><p>Menü Menü Menü Menü Menü Menü Menü Menü Menü Menü</p></nav>
<article>{}</article><footer><p>Impressum Impressum Impressum Impressum Impressum</p></footer>
<script>var x = 1;</script></body></html>""".format(
    "".join(f"<p>Absatz {i}: Die Analyse argumentiert ausführlich über Abschreckung und Logistik.</p>"
            for i in range(8)))

GOOD = {
    "note": "Die Studie zeigt, dass Logistik der Engpass ist.",
    "quality": 8, "text_type": "Studie",
    "fields": ["Militär und Technologie", "Erfundenes Feld"],
    "tags": ["Logistik", " ", "Ostflanke"],
    "include": True, "reason": "Fundiert.",
}


@pytest.fixture(autouse=True)
def fake_key(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")


def openrouter_handler(answer: dict, calls: list):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "openrouter.ai":
            calls.append(json.loads(request.content))
            assert request.headers["authorization"] == "Bearer test-key"
            return httpx.Response(200, json={
                "choices": [{"message": {"content": json.dumps(answer)}}],
                "usage": {"prompt_tokens": 1000, "completion_tokens": 100, "cost": 0.0003},
            })
        return httpx.Response(200, text=ARTICLE_HTML, headers={"content-type": "text/html"})
    return handler


def test_main_text_prefers_article_and_drops_navigation():
    text = extract.main_text(ARTICLE_HTML)
    assert text.startswith("Absatz 0")
    assert "Menü" not in text and "Impressum" not in text and "var x" not in text


def test_main_text_none_for_thin_pages():
    assert extract.main_text("<html><body><p>Zu kurz.</p></body></html>") is None


def test_parse_curation_sanitizes():
    c = curator.parse_curation("```json\n" + json.dumps({**GOOD, "quality": 14, "text_type": "Blog"}) + "\n```", {})
    assert c.quality == 10
    assert c.text_type == "Sonstiges"
    assert c.fields == ["Militär und Technologie"]
    assert c.tags == ["Logistik", "Ostflanke"]


def test_parse_curation_rejects_non_json():
    with pytest.raises(curator.CuratorError):
        curator.parse_curation("Ich kann das nicht bewerten.", {})


def test_curate_item_fetches_body_once_and_stores(conn):
    sync_sources(conn, [SRC])
    save_entry(conn, SRC, "feed", entry(abstract="Kurzer Teaser"))
    item_id = conn.execute("SELECT id FROM items").fetchone()[0]
    calls = []
    with make_client(httpx.MockTransport(openrouter_handler(GOOD, calls))) as client:
        c = curator.curate_item(conn, client, item_id, "test/model", "low")
        curator.curate_item(conn, client, item_id, "test/model", "low")

    assert c.quality == 8 and c.include and c.cost == 0.0003
    payload = calls[0]
    assert payload["model"] == "test/model"
    assert payload["reasoning"] == {"effort": "low"}
    assert payload["response_format"]["json_schema"]["strict"] is True
    user = payload["messages"][1]["content"]
    assert "Quelle: SWP Berlin" in user and "Kurzer Teaser" in user and "Absatz 3" in user
    row = conn.execute("SELECT * FROM curation").fetchone()
    assert row["model"] == "test/model" and json.loads(row["tags"]) == ["Logistik", "Ostflanke"]
    assert conn.execute("SELECT COUNT(*) FROM curation").fetchone()[0] == 1  # ersetzt, nicht doppelt
    assert conn.execute("SELECT body_fetched_at IS NOT NULL FROM items").fetchone()[0] == 1


def test_curate_pending_skips_done_and_counts_failures(conn):
    sync_sources(conn, [SRC])
    for i in range(3):
        save_entry(conn, SRC, "feed", entry(guid=f"g{i}", url=f"https://swp.test/p/{i}",
                                            title=f"Ein ausreichend langer Titel Nummer {i}",
                                            abstract="x" * 700))
    calls = []
    settings = CuratorSettings(model="test/model", reasoning_effort=None)
    with make_client(httpx.MockTransport(openrouter_handler(GOOD, calls))) as client:
        assert curator.curate_pending(conn, client, settings, limit=2)[:2] == (2, 0)
        assert curator.curate_pending(conn, client, settings)[:2] == (1, 0)
        assert curator.curate_pending(conn, client, settings)[:2] == (0, 0)
    assert "reasoning" not in calls[0]

    def broken(request):
        return httpx.Response(500, text="kaputt")
    other = CuratorSettings(model="other/model", reasoning_effort=None)
    with make_client(httpx.MockTransport(broken)) as client:
        assert curator.curate_pending(conn, client, other)[:2] == (0, 3)


def test_missing_key_is_reported(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY")
    with pytest.raises(curator.CuratorError, match="OPENROUTER_API_KEY"):
        curator.api_key()


def test_settings_file_loads():
    s = load_curator_settings()
    assert s.model and s.model in s.compare_models


def test_curate_pending_reports_progress(conn):
    sync_sources(conn, [SRC])
    for i in range(2):
        save_entry(conn, SRC, "feed", entry(guid=f"p{i}", url=f"https://swp.test/q/{i}",
                                            title=f"Fortschrittstitel mit genug Länge {i}",
                                            abstract="x" * 700))
    seen = []
    settings = CuratorSettings(model="test/model", reasoning_effort=None)
    with make_client(httpx.MockTransport(openrouter_handler(GOOD, []))) as client:
        curator.curate_pending(conn, client, settings, progress=lambda n, t, title: seen.append((n, t)))
    assert seen == [(1, 2), (2, 2)]

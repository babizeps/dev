import plistlib
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from lage import db, feed, launchd
from lage.config import WebSettings
from lage.curator import Curation, save_curation
from lage.models import Channel, Entry, Source
from lage.store import save_entry, sync_sources
from lage.web import dates
from lage.web.app import create_app

MODEL = "test/model"
SRC = Source("swp", "SWP Berlin", "de", [Channel("feed", url="https://swp.test/rss")])
NOW = datetime.now(timezone.utc)


def add(conn, n: int, quality: int, days_old: float, include: bool = True, pdf: bool = False) -> int:
    save_entry(conn, SRC, "feed", Entry(
        title=f"Ein ausreichend langer Beitragstitel Nummer {n}", url=f"https://swp.test/p/{n}",
        guid=f"g{n}", published_at=NOW - timedelta(days=days_old), authors=["Anna Muster"],
        abstract="Teaser", pdf_url="https://swp.test/x.pdf" if pdf else None))
    conn.commit()
    item_id = conn.execute("SELECT id FROM items WHERE guid = ?", (f"g{n}",)).fetchone()[0]
    save_curation(conn, item_id, MODEL, Curation(
        note=f"Notiz {n}", quality=quality, text_type="Studie", fields=["Militär und Technologie"],
        tags=["Logistik"], include=include, reason="r"))
    return item_id


@pytest.fixture
def setup(tmp_path):
    path = tmp_path / "lage.db"
    conn = db.connect(path)
    sync_sources(conn, [SRC])
    ids = {
        "fresh_good": add(conn, 1, 8, 1, pdf=True),
        "old_great": add(conn, 2, 9, 60),
        "fresh_weak": add(conn, 3, 4, 0.5),
        "excluded": add(conn, 4, 9, 0.2, include=False),
    }
    yield path, conn, ids
    conn.close()


def client_for(path, code=None, host="testclient"):
    app = create_app(path, model=MODEL, web=WebSettings(access_code=code))
    return TestClient(app, client=(host, 50000))


def test_ranking_prefers_quality_and_freshness(setup):
    _, conn, ids = setup
    order = [c.id for c in feed.ranked(conn, MODEL)]
    assert ids["excluded"] not in order
    assert order[0] == ids["fresh_good"]
    assert order.index(ids["fresh_weak"]) < order.index(ids["old_great"])  # 60 Tage alt verliert


def test_feed_page_renders_cards_in_order(setup):
    path, _, ids = setup
    html = client_for(path).get("/").text
    assert "Die Lage" in html and "Dein Feed" in html
    assert html.index("Notiz 1") < html.index("Notiz 3") < html.index("Notiz 2")
    assert "Notiz 4" not in html
    assert 'class="card lead"' in html
    assert "Du bist auf dem neuesten Stand." in html


def test_pagination_partial(setup, monkeypatch):
    path, _, _ = setup
    monkeypatch.setattr("lage.web.app.PAGE_SIZE", 2)
    c = client_for(path)
    first = c.get("/").text
    assert 'data-next="2"' in first
    rest = c.get("/feed/mehr?offset=2").text
    assert "Notiz 2" in rest and "card lead" not in rest and "neuesten Stand" in rest


def test_article_records_open_and_go_redirects(setup):
    path, conn, ids = setup
    c = client_for(path)
    page = c.get(f"/artikel/{ids['fresh_good']}")
    assert page.status_code == 200 and "Kurator-Notiz" in page.text and "PDF öffnen" in page.text
    assert "Von Anna Muster" in page.text
    r = c.get(f"/weiter/{ids['fresh_good']}?ziel=pdf", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "https://swp.test/x.pdf"
    kinds = [k for (k,) in conn.execute("SELECT kind FROM events ORDER BY id")]
    assert kinds == ["open", "original"]
    assert c.get("/artikel/9999").status_code == 404


def test_signals_and_heart_toggle(setup):
    path, conn, ids = setup
    c = client_for(path)
    r = c.post("/api/signale", json=[
        {"id": ids["fresh_good"], "kind": "seen", "ms": 4200, "context": "feed"},
        {"id": ids["old_great"], "kind": "seen", "ms": 99_999_999},   # wird gekappt
        {"id": ids["fresh_good"], "kind": "heart"},                    # nur über eigenen Endpunkt
        {"id": 9999, "kind": "seen", "ms": 10},                        # unbekannter Eintrag
        {"id": "x", "kind": "seen"}, "kaputt", {"id": ids["fresh_good"], "kind": "erfunden"},
    ])
    assert r.json() == {"ok": True, "stored": 2}
    assert conn.execute("SELECT MAX(ms) FROM events").fetchone()[0] == 30 * 60 * 1000
    assert c.post(f"/api/herz/{ids['fresh_good']}").json()["hearted"] is True
    assert c.post(f"/api/herz/{ids['fresh_good']}").json()["hearted"] is False
    assert c.post(f"/api/herz/{ids['fresh_good']}").json()["hearted"] is True
    assert 'aria-pressed="true"' in c.get("/").text
    assert c.post("/api/signale", content=b"kein json").status_code == 400


def test_profile_page_shows_stats(setup):
    path, _, ids = setup
    c = client_for(path)
    c.get(f"/artikel/{ids['fresh_good']}")
    html = c.get("/profil").text
    assert "Was der Feed über dich lernt" in html and "Logistik" in html and "SWP Berlin" in html


def test_remote_access_blocked_without_code(setup):
    path, _, _ = setup
    r = client_for(path, code=None, host="192.168.1.20").get("/")
    assert r.status_code == 403


def test_remote_access_with_code(setup):
    path, _, _ = setup
    c = client_for(path, code="ostsee", host="192.168.1.20")
    r = c.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"
    assert c.get("/static/style.css").status_code == 200
    bad = c.post("/login", data={"code": "falsch"}, follow_redirects=False)
    assert bad.headers["location"] == "/login?fehler=1"
    good = c.post("/login", data={"code": "ostsee"}, follow_redirects=False)
    assert good.status_code == 303 and "lage_zugang" in good.headers["set-cookie"]
    assert c.get("/").status_code == 200


def test_relative_dates():
    now = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)
    assert dates.relative(now - timedelta(hours=3), now) == "vor 3 Std."
    assert dates.relative(datetime(2026, 12, 7, tzinfo=timezone.utc), now) == "heute"
    assert dates.relative(now - timedelta(days=1), now) == "gestern"
    assert dates.relative(now - timedelta(days=4), now) == "vor 4 Tagen"
    assert dates.relative(now - timedelta(days=30), now) == "7. Nov. 2026"
    assert dates.long_date(now) == "Montag, 7. Dezember 2026"


def test_launchd_agents(tmp_path):
    paths = launchd.write_agents(tmp_path / "lage.db", target_dir=tmp_path)
    plists = {p.stem: plistlib.loads(p.read_bytes()) for p in paths}
    update, web = plists[launchd.UPDATE_LABEL], plists[launchd.WEB_LABEL]
    assert update["ProgramArguments"][-1] == "update" and update["StartInterval"] == 7200
    assert web["ProgramArguments"][-1] == "serve" and web["KeepAlive"] is True
    assert update["ProgramArguments"][1:3] == ["-m", "lage"]


def test_reading_minutes_only_for_full_text():
    assert feed.reading_minutes(None, "x") is None
    full = " ".join(["Wort"] * 660)                                    # ~3300 Zeichen, vollständig
    assert feed.reading_minutes(full, None) == 3
    assert feed.reading_minutes("x" * 7950, None) is None              # gekürzter Auszug

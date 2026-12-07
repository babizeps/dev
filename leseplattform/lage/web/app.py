"""Web-Oberfläche: Feed, Leseansicht, Profil und Signal-Empfang."""
from __future__ import annotations

import hashlib
import hmac
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .. import db, feed
from ..config import DEFAULT_DB, WebSettings, load_curator_settings, load_web_settings
from . import dates

HERE = Path(__file__).parent
PAGE_SIZE = 20
COOKIE = "lage_zugang"
LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}
OPEN_PATHS = ("/static/", "/login")


def create_app(db_path: Path | str = DEFAULT_DB, model: str | None = None,
               web: WebSettings | None = None) -> FastAPI:
    model = model or load_curator_settings().model
    web = web or load_web_settings()
    app = FastAPI(title="Die Lage", docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    templates = Jinja2Templates(directory=HERE / "templates")
    templates.env.filters["reldate"] = dates.relative
    templates.env.filters["shortdate"] = dates.short_date
    db.connect(db_path).close()  # Migrationen einmal beim Start

    def conn() -> sqlite3.Connection:
        c = sqlite3.connect(db_path)
        c.row_factory = sqlite3.Row
        return c

    token = hashlib.sha256(f"lage:{web.access_code}".encode()).hexdigest() if web.access_code else None

    @app.middleware("http")
    async def access_control(request: Request, call_next):
        client = request.client.host if request.client else ""
        if client in LOCAL_HOSTS or request.url.path.startswith(OPEN_PATHS):
            return await call_next(request)
        if token and hmac.compare_digest(request.cookies.get(COOKIE, ""), token):
            return await call_next(request)
        if not token:
            return Response("Nur auf diesem Mac erreichbar. Für andere Geräte in "
                            "config/settings.yaml einen access_code setzen.", status_code=403)
        return RedirectResponse("/login", status_code=303)

    @app.get("/login", response_class=HTMLResponse)
    def login_form(request: Request, fehler: int = 0):
        return templates.TemplateResponse(request, "login.html", {"error": bool(fehler)})

    @app.post("/login")
    def login(code: str = Form(...)):
        if not token or not hmac.compare_digest(
                hashlib.sha256(f"lage:{code}".encode()).hexdigest(), token):
            return RedirectResponse("/login?fehler=1", status_code=303)
        response = RedirectResponse("/", status_code=303)
        response.set_cookie(COOKIE, token, max_age=60 * 60 * 24 * 365, httponly=True, samesite="lax")
        return response

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request, offset: int = 0):
        with conn() as c:
            cards = feed.ranked(c, model, offset=offset, limit=PAGE_SIZE + 1)
        more = len(cards) > PAGE_SIZE
        return templates.TemplateResponse(request, "feed.html", {
            "cards": cards[:PAGE_SIZE], "offset": offset, "next_offset": offset + PAGE_SIZE if more else None,
            "today": dates.long_date(datetime.now(timezone.utc)), "page": "feed",
        })

    @app.get("/feed/mehr", response_class=HTMLResponse)
    def more(request: Request, offset: int):
        with conn() as c:
            cards = feed.ranked(c, model, offset=offset, limit=PAGE_SIZE + 1)
        has_more = len(cards) > PAGE_SIZE
        return templates.TemplateResponse(request, "_cards.html", {
            "cards": cards[:PAGE_SIZE], "offset": offset,
            "next_offset": offset + PAGE_SIZE if has_more else None,
        })

    @app.get("/artikel/{item_id}", response_class=HTMLResponse)
    def article(request: Request, item_id: int):
        with conn() as c:
            card = feed.get_card(c, model, item_id)
            if card is None:
                return HTMLResponse("Nicht gefunden", status_code=404)
            feed.record_event(c, item_id, "open", context="article")
        return templates.TemplateResponse(request, "article.html", {"card": card, "page": "feed"})

    @app.get("/weiter/{item_id}")
    def go(item_id: int, ziel: str = "original"):
        with conn() as c:
            row = c.execute("SELECT url, pdf_url FROM items WHERE id = ?", (item_id,)).fetchone()
            if row is None:
                return HTMLResponse("Nicht gefunden", status_code=404)
            feed.record_event(c, item_id, "original", context=ziel)
        target = row["pdf_url"] if ziel == "pdf" and row["pdf_url"] else row["url"]
        return RedirectResponse(target, status_code=302)

    @app.post("/api/signale")
    async def signals(request: Request):
        try:
            payload = await request.json()
        except Exception:
            return JSONResponse({"ok": False}, status_code=400)
        events = payload if isinstance(payload, list) else [payload]
        stored = 0
        with conn() as c:
            for e in events[:200]:
                if not isinstance(e, dict):
                    continue
                try:
                    item_id = int(e.get("id"))
                    ms = int(e["ms"]) if e.get("ms") is not None else None
                except (TypeError, ValueError):
                    continue
                if e.get("kind") in ("heart", "unheart"):
                    continue  # nur über den eigenen Endpunkt
                stored += feed.record_event(c, item_id, str(e.get("kind")), ms, e.get("context"))
        return {"ok": True, "stored": stored}

    @app.post("/api/herz/{item_id}")
    def heart(item_id: int):
        with conn() as c:
            card = feed.get_card(c, model, item_id)
            if card is None:
                return JSONResponse({"ok": False}, status_code=404)
            kind = "unheart" if card.hearted else "heart"
            feed.record_event(c, item_id, kind)
        return {"ok": True, "hearted": kind == "heart"}

    @app.get("/profil", response_class=HTMLResponse)
    def profile(request: Request):
        with conn() as c:
            stats = feed.reading_stats(c)
            total = c.execute("SELECT COUNT(*) FROM items").fetchone()[0]
            curated = c.execute("SELECT COUNT(*) FROM curation WHERE model = ?", (model,)).fetchone()[0]
            in_feed = c.execute("SELECT COUNT(*) FROM curation WHERE model = ? AND include = 1",
                                (model,)).fetchone()[0]
        return templates.TemplateResponse(request, "profile.html", {
            "stats": stats, "total": total, "curated": curated, "in_feed": in_feed,
            "model": model, "page": "profil",
        })

    return app

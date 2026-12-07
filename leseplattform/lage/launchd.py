"""Startdateien für macOS: regelmäßiger Abruf und dauerhaft laufender Web-Server."""
from __future__ import annotations

import plistlib
import sys
from pathlib import Path

from .config import ROOT

AGENTS_DIR = Path.home() / "Library" / "LaunchAgents"
LOG_DIR = ROOT / "data" / "logs"
UPDATE_LABEL = "de.die-lage.update"
WEB_LABEL = "de.die-lage.web"
UPDATE_INTERVAL = 2 * 60 * 60  # alle zwei Stunden

INSTRUCTIONS = f"""
Aktivieren (einmalig, im Terminal):
  launchctl load ~/Library/LaunchAgents/{UPDATE_LABEL}.plist
  launchctl load ~/Library/LaunchAgents/{WEB_LABEL}.plist

Deaktivieren:
  launchctl unload ~/Library/LaunchAgents/{UPDATE_LABEL}.plist
  launchctl unload ~/Library/LaunchAgents/{WEB_LABEL}.plist

Protokolle: {LOG_DIR}
"""


def agent(label: str, args: list[str], *, interval: int | None = None, keep_alive: bool = False) -> dict:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    plist = {
        "Label": label,
        "ProgramArguments": args,
        "WorkingDirectory": str(ROOT),
        "RunAtLoad": True,
        "StandardOutPath": str(LOG_DIR / f"{label}.log"),
        "StandardErrorPath": str(LOG_DIR / f"{label}.log"),
        "EnvironmentVariables": {"PYTHONUNBUFFERED": "1"},
    }
    if interval:
        plist["StartInterval"] = interval
    if keep_alive:
        plist["KeepAlive"] = True
    return plist


def build_agents(db_path: Path, python: str = sys.executable) -> dict[str, dict]:
    base = [python, "-m", "lage", "--db", str(Path(db_path).resolve())]
    return {
        UPDATE_LABEL: agent(UPDATE_LABEL, base + ["update"], interval=UPDATE_INTERVAL),
        WEB_LABEL: agent(WEB_LABEL, base + ["serve"], keep_alive=True),
    }


def write_agents(db_path: Path, target_dir: Path = AGENTS_DIR) -> list[Path]:
    target_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for label, plist in build_agents(db_path).items():
        path = target_dir / f"{label}.plist"
        with path.open("wb") as fh:
            plistlib.dump(plist, fh)
        paths.append(path)
    return paths

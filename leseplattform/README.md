# Die Lage – Leseplattform

Persönlicher Feed für hochwertige Publikationen zu Sicherheit, Militär, Strategie
und gesellschaftlichem Wandel – im Stil einer Zeitung, kuratiert von einem
Open-Source-Sprachmodell. Konzept: [`KONZEPT.md`](KONZEPT.md), Quellen:
[`QUELLEN.md`](QUELLEN.md).

**Stand: Phase 3 – erste benutzbare Version.** Abruf, Kurator und Feed laufen;
das Leseverhalten wird ab dem ersten Tag erfasst. Das Lernen daraus folgt in
Phase 5.

## Einrichtung auf dem Mac (einmalig, ca. 10 Minuten)

Alle Befehle im Programm **Terminal**. Voraussetzung: Python 3.11 oder neuer
(`python3 --version`; falls nötig `brew install python`).

**1. In den Projektordner wechseln** (Pfad an deinen Klon anpassen):

```bash
cd ~/dev/leseplattform
```

**2. Eigene Python-Umgebung anlegen und Programm installieren:**

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -e ".[dev]"
```

**3. OpenRouter-Key im Schlüsselbund ablegen.** Den Key legst du auf
[openrouter.ai](https://openrouter.ai) unter „Keys“ an (dort auch einen
Kostendeckel setzen). Der folgende Befehl fragt ihn verdeckt ab – er landet nur
im macOS-Schlüsselbund, nie in einer Datei:

```bash
security add-generic-password -a "$USER" -s lage-openrouter -w
```

**4. Erster Abruf und Kuratierung** (beim ersten Mal einige Minuten):

```bash
lage update
```

**5. Feed starten und im Browser öffnen:** <http://localhost:8420>

```bash
lage serve
```

### Auf dem Handy lesen (im heimischen WLAN)

1. In [`config/settings.yaml`](config/settings.yaml) unter `web:` einen
   `access_code` eintragen – ein beliebiges Wort, nicht dein Mac-Passwort.
2. `lage serve` neu starten.
3. Den Namen deines Macs findest du unter *Systemeinstellungen → Allgemein →
   Info → Name*. Auf dem Handy öffnen: `http://<Mac-Name>.local:8420`
   (Leerzeichen im Namen durch `-` ersetzen), Zugangscode eingeben.
4. Im Safari-Teilen-Menü **„Zum Home-Bildschirm“** wählen – dann startet
   „Die Lage“ wie eine App.

Ohne `access_code` ist der Feed nur auf dem Mac selbst erreichbar.

### Automatisch im Hintergrund

Damit alle zwei Stunden neue Texte abgerufen und kuratiert werden und der Feed
dauerhaft läuft (auch nach einem Neustart):

```bash
lage launchd
```

Der Befehl schreibt zwei Startdateien nach `~/Library/LaunchAgents` und zeigt
die beiden `launchctl load …`-Befehle zum Aktivieren. Protokolle landen in
`data/logs/`.

## Befehle

| Befehl | Zweck |
|---|---|
| `lage update` | Abrufen und kuratieren (macht der Hintergrunddienst) |
| `lage serve` | Feed im Browser starten |
| `lage fetch` | Nur abrufen; `--source sirius --since 2024-01-01` für eine Quelle/weiter zurück |
| `lage curate` | Nur kuratieren; `--limit 20` begrenzt |
| `lage status` | Zustand der Quellen, erkennt Fehler und verwaiste Feeds |
| `lage latest -n 20` | Neueste Einträge im Terminal |
| `lage compare` | Kurator-Modelle vergleichen (Bericht in `berichte/`) |
| `lage launchd` | Hintergrunddienste einrichten |

## Daten und Sicherung

Alles liegt in `data/lage.db` (nicht im Git). Sicherung = den Ordner `data/`
kopieren. An OpenRouter gehen nur öffentliche Publikationstexte; dein
Leseverhalten verlässt den Mac nie.

## Anpassen

- **Kurator-Modell:** `curator.model` in [`config/settings.yaml`](config/settings.yaml).
  Jedes Modell bewertet unabhängig; alte Bewertungen bleiben erhalten.
- **Quellen:** [`config/sources.yaml`](config/sources.yaml). Eine Quelle mit
  RSS/Atom-Feed oder Crossref-ISSN braucht nur einen Eintrag.

## Entwicklung

```bash
pytest
```

| Pfad | Inhalt |
|---|---|
| `lage/adapters/` | Ein Modul je Kanal-Art (`feed`, `crossref`) |
| `lage/normalize.py` | Text-, URL-, Titel- und DOI-Bereinigung |
| `lage/store.py` | Speichern und Duplikaterkennung |
| `lage/fetch.py` | Abruf aller Quellen mit Protokoll |
| `lage/extract.py` | Haupttext einer Artikelseite auslesen |
| `lage/curator.py` | Kurator: Prompt, OpenRouter-Aufruf, Speicherung |
| `lage/compare.py` | Modellvergleich mit Bericht |
| `lage/feed.py` | Ranking, Karten, Lesesignale |
| `lage/web/` | Web-Oberfläche (FastAPI, Vorlagen, CSS, JS) |
| `lage/launchd.py` | Startdateien für macOS |
| `lage/db.py` | SQLite-Schema mit Migrationen |
| `lage/cli.py` | Befehlszeile |

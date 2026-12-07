# Die Lage – Leseplattform

Persönlicher Feed für hochwertige Publikationen zu Sicherheit, Militär, Strategie
und gesellschaftlichem Wandel. Konzept: [`KONZEPT.md`](KONZEPT.md), Quellen:
[`QUELLEN.md`](QUELLEN.md).

**Stand: Phase 2 (Kurator).** Publikationen werden abgerufen, lokal gespeichert
und von einem Open-Source-Modell über OpenRouter bewertet. Der Feed folgt in Phase 3.

## Einrichtung auf dem Mac

Voraussetzung: Python 3.11 oder neuer (`python3 --version`). Falls nötig:
`brew install python`.

```bash
cd leseplattform
```

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -e ".[dev]"
```

### OpenRouter-Key

Der Kurator braucht einen API-Key von [openrouter.ai](https://openrouter.ai)
(dort unter „Keys“ anlegen, Kostendeckel im Konto setzen). Einmalig in die
Shell-Konfiguration eintragen – Key nur hier, nie ins Git:

```bash
echo 'export OPENROUTER_API_KEY="sk-or-…"' >> ~/.zshrc
```

```bash
source ~/.zshrc
```

## Benutzung

Neue Publikationen abrufen (beim ersten Mal bis zu einem Jahr zurück, soweit die
Quelle es hergibt):

```bash
lage fetch
```

Zustand der Quellen – erkennt Fehler und veraltete Feeds:

```bash
lage status
```

Die neuesten Einträge anzeigen:

```bash
lage latest -n 20
```

Nur eine Quelle abrufen, oder weiter zurück:

```bash
lage fetch --source sirius --since 2024-01-01
```

Neue Einträge vom Kurator bewerten lassen (Notiz, Qualität, Tags, Feed-Urteil):

```bash
lage curate
```

Modelle vergleichen (Modelle in `config/settings.yaml`, Bericht in
`berichte/modellvergleich.md`):

```bash
lage compare
```

Die Daten liegen in `data/lage.db` (nicht im Git). Sicherung = den Ordner `data/`
kopieren.

## Kurator-Modell wechseln

In [`config/settings.yaml`](config/settings.yaml) `curator.model` ändern. Jedes
Modell bewertet unabhängig; alte Bewertungen bleiben erhalten.

## Quellen ändern

Quellen stehen in [`config/sources.yaml`](config/sources.yaml). Eine neue Quelle
mit RSS/Atom-Feed oder Crossref-ISSN braucht nur einen neuen Eintrag dort.

## Tests

```bash
pytest
```

## Aufbau

| Pfad | Inhalt |
|---|---|
| `lage/adapters/` | Ein Modul je Kanal-Art (`feed`, `crossref`) |
| `lage/normalize.py` | Text-, URL-, Titel- und DOI-Bereinigung |
| `lage/store.py` | Speichern und Duplikaterkennung |
| `lage/fetch.py` | Abruf aller Quellen mit Protokoll |
| `lage/db.py` | SQLite-Schema mit Migrationen |
| `lage/extract.py` | Haupttext einer Artikelseite auslesen |
| `lage/curator.py` | Kurator: Prompt, OpenRouter-Aufruf, Speicherung |
| `lage/compare.py` | Modellvergleich mit Bericht |
| `lage/cli.py` | Befehle `fetch`, `status`, `latest`, `curate`, `compare` |

# Quellenbericht (Phase 0)

Stand: 7. Dezember 2026. Geprüft per Abruf aus einer Cloud-Umgebung; auf dem Mac
kann sich einzelnes Verhalten (Bot-Schutz) unterscheiden.

Legende Aufwand: **S** = nur Konfiguration, **M** = kleiner eigener Adapter,
**L** = aufwendig oder unsicher.

| # | Quelle | Zugang | Befund | Aufwand | MVP |
|---|---|---|---|---|---|
| 1 | CISS Working Papers | HTML | Liste mit PDF-Links, Autor und Titel im Linktext; kein Datum (nur Nummer im Dateinamen, z. B. `2026020`) | M | Phase 4 |
| 2 | SWP | RSS `https://www.swp-berlin.org/rss.xml` | 100 Einträge, aktuell, mit Teaser. Enthält auch Nicht-Studien → Kurator filtert | S | ✅ |
| 3 | PRIF/HSFK | HTML | `hsfk.de` leitet auf `www.prif.org` um – Domain noch nicht freigegeben, ungeprüft | ? | später |
| 4 | GIDS | RSS `https://gids-hamburg.de/category/publikationen/feed/` | 10 Einträge, aktuell. Antwortet gelegentlich mit 503 → Wiederholung nötig | S | ✅ |
| 5 | BAKS | HTML `/de/service/arbeitspapiere-sicherheitspolitik` | Arbeitspapiere mit sprechenden URLs (`/de/arbeitspapiere/2026/…`) | M | Phase 4 |
| 6 | SIRIUS | API Crossref, ISSN 2510-2648 | Funktioniert, aktuell (30.11.2026), Abstracts oft enthalten | S | ✅ |
| 7 | ZMSBw | HTML `/de/publikationen-ueberblick/zmsbw-kanal-publikationen-neuerscheinungen` | Kein Feed; Neuerscheinungen-Seite auslesbar | M | später |
| 8 | Metis | Atom `https://metis.unibw.de/en/feed.atom` | 57 Einträge, aktuell; enthält auch ältere Beiträge (ab 2020) | S | ✅ |
| 9 | CSS Analysen (ETH) | DSpace / OpenAlex | Such-API der ETH blockt automatisierte Abfragen; OpenAlex nur bis 2021. Alternative: `css.ethz.ch` prüfen | L | später |
| 10 | JIPSS/ACIPSS | HTML (PDF je Heft) | Zwei Hefte pro Jahr, nur Inhaltsverzeichnis-PDFs; kostenpflichtig | M | später |
| 11 | RUSI | RSS `/rss/latest-publications.xml` und `/rss/latest-commentary.xml` | Je 20 Einträge, aktuell | S | ✅ |
| 12 | Hybrid CoE | HTML `/publications/` | Verlinkter Feed liefert 404; Publikationsliste mit Typ (Paper, Strategic Analysis, Trend Report) gut auslesbar | M | Phase 4 |
| 13 | ICCT | HTML `/publications` | `rss.xml` ist veraltet (Stand 2023); Publikationsseite mit `/publication/…`-Links | M | Phase 4 |
| 14 | Journal of Strategic Security | RSS `https://digitalcommons.usf.edu/jss/recent.rss` | 12 Einträge, aktuell (30.11.2026) | S | ✅ |
| 15 | Studies in Intelligence | HTML | Quartalsweise Ausgaben (`…vol-70-no-3…`); Artikel je Ausgabe | M | später |
| 16 | Defence Horizon Journal | RSS `https://tdhj.org/feed/` | 10 Einträge, aktuell | S | ✅ |

## MVP-Auswahl

Phase 1 (nur Konfiguration, 7 Kanäle aus 7 Quellen):
SWP, GIDS, SIRIUS, Metis, RUSI (Publikationen + Kommentare), Journal of Strategic
Security, Defence Horizon Journal.

Phase 4 (eigene HTML-Adapter): CISS, BAKS, Hybrid CoE, ICCT.

Mischung: 4 deutschsprachige, 3 englischsprachige Quellen; Think Tanks,
Fachzeitschriften und ein Journal.

## Erkenntnisse

- **RSS-Feeds liefern nur 10–100 Einträge.** Ein Jahr Archiv gibt es darüber nur
  bei SWP. Für SIRIUS liefert Crossref beliebig weit zurück. Für die übrigen braucht
  das Archiv eigene Wege (Paginierung der Webseiten) – das gehört zu Phase 4.
- **Veraltete Feeds kommen vor** (ICCT). Der Quellenstatus muss auch melden, wenn
  ein Feed nur noch alte Einträge liefert.
- **Bot-Schutz** (ETH) und gelegentliche 503-Antworten (GIDS): Der Abruf braucht
  Wiederholungen mit Pause und einen höflichen User-Agent.

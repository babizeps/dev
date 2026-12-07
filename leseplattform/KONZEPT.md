# Leseplattform – Konzept

Persönliche, lokal laufende Leseplattform für hochwertige Publikationen zu
Sicherheit und Nachrichtendiensten, Militär und Technologie, Politik und
Strategie sowie gesellschaftlichem Wandel. Ein Nutzer, läuft auf dem eigenen Mac.

## Leitidee

Ein persönlicher Feed wie bei sozialen Medien, aber ausschließlich mit
hochwertigen Fachpublikationen und im Stil einer Zeitung. Kein manuelles
Sortieren: Was oben steht, ergibt sich organisch aus dem Leseverhalten. Ein
KI-Kurator sichert die Qualität. Die Quellenliste ist nur der Startpunkt und
entwickelt sich mit der Zeit selbständig weiter.

**Was das MVP beweisen soll:** Liest du über diesen Feed lieber und besser als
über die einzelnen Webseiten – und wird er mit der Zeit spürbar persönlicher?

## Entscheidungen

| Thema | Entscheidung |
|---|---|
| Kurator | Open-Source-Modell über OpenRouter (Cloud, API-Key, Modell austauschbar) |
| Archivtiefe | 1 Jahr, soweit eine Quelle es hergibt |
| Geräte | Mac-Browser plus Handy im heimischen WLAN |
| ★-Quellen | Kein Sonderschutz – allein das Verhalten entscheidet |
| System | macOS (Zeitsteuerung über launchd) |
| Design | Zeitung: reines Weiß, schwarze Serifenschrift, Rubriken, Linien statt Kästen |
| Daten | Lokal; nur öffentliche Publikationstexte gehen an den Kurator |

## MVP-Umfang

| Feature | MVP | Anmerkung |
|---|---|---|
| Quellen-Adapter | ✅ | ca. 8–11 gut zugängliche Quellen (siehe `QUELLEN.md`) |
| Kurator: Notiz, Qualitätsfilter, Tags | ✅ | Kern des Mehrwerts |
| Feed (Handy, WLAN) | ✅ | Zeitungsstil |
| Erfassung des Leseverhaltens | ✅ | ab dem ersten Tag der Nutzung |
| Ranking nach Interessenprofil | ✅ | zunächst einfach |
| Entdeckungsanteil ~15 % | ✅ | gegen die Filterblase |
| Quellen-Gewicht aus Verhalten | ✅ | ignorierte Quellen sinken automatisch |
| Profilseite | ⚠️ minimal | stärkste Themen und Quellen, ohne Eingreifen |
| Archiv | ⚠️ teilweise | nur wo einfach (SWP, Crossref) |
| Bezüge zwischen Texten, „Heute wichtig“ | ❌ später | |
| Quellen entdecken / pausieren | ❌ später | braucht ein stabiles Profil |
| Notizen, Zotero, E-Mail-Digest, Zugriff unterwegs | ❌ später | |

## Roadmap

### MVP
- **Phase 0 – Quellenprüfung** ✅ – Ergebnis in `QUELLEN.md`.
- **Phase 1 – Fundament** – Datenbank, Duplikaterkennung, Feed- und
  Crossref-Adapter für 7 Quellen, Abruf per Befehl.
- **Phase 2 – Kurator** – OpenRouter-Anbindung, Notiz/Qualität/Tags,
  Modellvergleich an echten Texten. *Braucht: OpenRouter-API-Key.*
- **Phase 3 – Feed** ⭐ erste benutzbare Version – Zeitungsfeed, WLAN-Zugriff,
  Signal-Erfassung, launchd. *Braucht: Einrichtung auf dem Mac.*
- **Phase 4 – Mehr Quellen** – HTML-Adapter (CISS, BAKS, Hybrid CoE, ICCT),
  Archiv wo einfach, Quellenstatus.
- **Phase 5 – Lernen** – Interessenprofil, Ranking, Entdeckungsanteil,
  Quellen-Gewichte, minimale Profilseite. **→ MVP fertig.**

### Nach dem MVP
- **Phase 6 – Lebendige Quellenliste** – Entdecken über Zitationen, Autoren,
  OpenAlex; Probezeit; Pausieren; Begründungen.
- **Phase 7 – Restliche Quellen und tieferes Archiv** – PRIF, ZMSBw, CSS, JIPSS,
  Studies in Intelligence.
- **Phase 8 – Kurator ausbauen** – Bezüge, „Heute wichtig“, „Passend dazu …“.

## Design

Zeitung, fürs Handy zuerst (Entwurf A auf der Design-Leinwand):
- Zeitungskopf „Die Lage“ mit Doppellinie und Datumszeile
- Rubrik über jedem Beitrag, Serifen-Schlagzeile, Quelle · Typ · Datum · Lesezeit
- Kurator-Notiz im Blocksatz
- Aufmacher („Heute wichtig“) größer, Entdeckungsbeitrag im umrandeten Kasten
- Unten nur zwei Bereiche: Feed und Profil
- Keine Zähler, keine Like-Zahlen; der Feed darf enden

## Architektur

Eine Python-Anwendung, zwei Prozesse, eine SQLite-Datei.

```
launchd (periodisch) ─▶ PIPELINE: Abruf → Normalisieren/Duplikate → Kurator (OpenRouter)
                                   → Embeddings (lokal) → Profil/Ranking
                                          │
                                          ▼
                                   SQLite-Datenbank
                                          ▲
launchd (dauerhaft)  ─▶ WEB-SERVER: Feed · Leseansicht · Profil · Signal-Empfang
                                          │ WLAN
                                Mac-Browser · Handy-Browser
```

| Baustein | Aufgabe |
|---|---|
| Adapter | Einheitliche Einträge aus RSS/Atom, APIs (Crossref, OpenAlex), HTML |
| Normalisierung | Datum, Sprache, Duplikate (DOI, bereinigte URL, Titel) |
| Kurator | Notiz, Qualitätswert 1–10, Textart, Tags, Feed-Urteil; Ergebnis gespeichert |
| Embeddings | Lokales mehrsprachiges Modell; Ähnlichkeit Text ↔ Text ↔ Profil |
| Signale | Gesehen (Verweildauer), aufgeklappt, Original geöffnet, ♥, Rückkehr |
| Profil | Gewichtete Embeddings gelesener Texte, ältere Signale verblassen |
| Ranking | Qualität × Profilnähe × Quellen-Gewicht × Frische, plus ~15 % Entdeckung |
| Web | FastAPI, serverseitige HTML-Vorlagen, HTMX, wenig JavaScript; Zugangscode |

**Datenmodell:** `sources`, `items`, `curation`, `embeddings`, `events`,
`profile`, `fetch_log`.

**Grundsätze:** Kurator (objektive Qualität, einmalig) und Ranking (persönliche
Relevanz, laufend) sind getrennt. Dein Verhalten und dein Profil verlassen den
Mac nie. Sicherung = Ordner `data/` kopieren.

## Startquellen

★ = ursprünglich als Hauptquelle markiert (keine Sonderbehandlung).

Deutschsprachiger Raum
1. ★ CISS Working Papers, UniBw München – https://www.unibw.de/ciss-en/working-paper-series
2. ★ SWP, Berlin – https://www.swp-berlin.org/publikationen
3. ★ PRIF/HSFK, Frankfurt – https://www.hsfk.de/en/publications
4. ★ GIDS, Hamburg – https://gids-hamburg.de/category/publikationen
5. ★ BAKS, Berlin – https://www.baks.bund.de/
6. ★ SIRIUS – Zeitschrift für Strategische Analysen – https://www.degruyterbrill.com/journal/key/sirius/html
7. ★ ZMSBw, Potsdam – https://zms.bundeswehr.de/
8. Metis Institut, UniBw München – https://metis.unibw.de/en/publications
9. CSS Analysen, ETH Zürich – https://www.research-collection.ethz.ch/entities/journal/e21b868a-6030-4f38-90ee-deb308049c9f
10. JIPSS/ACIPSS, Graz (kostenpflichtig) – https://acipss.org/en/about-us

International
11. ★ RUSI, London (teils Mitglieder) – https://www.rusi.org/publications
12. ★ Hybrid CoE, Helsinki – https://www.hybridcoe.fi/publications/
13. ★ ICCT, Den Haag – https://icct.nl/
14. ★ Journal of Strategic Security, USF – https://digitalcommons.usf.edu/jss/
15. ★ Studies in Intelligence, CIA – https://cia.gov/resources/csi
16. The Defence Horizon Journal – https://tdhj.org/

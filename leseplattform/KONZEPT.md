# Leseplattform – MVP-Konzept

Persönliche, lokal laufende Leseplattform für hochwertige Publikationen zu
Sicherheit, Nachrichtendiensten, Militär, Technologie, Politik, Strategie und
gesellschaftlichem Wandel. Ein Nutzer, läuft auf dem eigenen Mac.

## Leitidee

Ein endloser, persönlicher Feed wie bei sozialen Medien, aber ausschließlich mit
hochwertigen Fachpublikationen. Keine Ordner, keine Inbox, kein manuelles
Sortieren: Was oben steht, ergibt sich organisch aus dem Leseverhalten. Ein
KI-Kurator sichert die Qualität. Die Quellenliste ist nur der Startpunkt und
entwickelt sich selbständig weiter.

## Entscheidungen

| Thema | Entscheidung |
|---|---|
| Kurator | Open-Source-Modell über OpenRouter (Cloud, per API-Key, Modell austauschbar) |
| Archivtiefe beim Start | 1 Jahr |
| Geräte | Desktop-Browser plus Handy im heimischen WLAN |
| ★-Quellen | Kein Sonderschutz – allein das Verhalten entscheidet |
| Betriebssystem | macOS (Hintergrundabruf über launchd) |
| Datenhaltung | Lokal (SQLite); nur Publikationstexte gehen an den Kurator |

## MVP-Features

### 1. Quellen-Adapter
- Ein Adapter pro Quelle: RSS, API (Crossref, OpenAlex, DSpace/OAI-PMH) oder
  HTML-Scraping.
- Erfasst Titel, Autoren, Datum, Typ, Abstract, Link, PDF-Link.
- Duplikaterkennung über URL, DOI und Titel.
- Status pro Quelle (letzter Abruf, Fehler), damit kaputte Scraper auffallen.

### 2. Der Kurator (KI)
Liest jede neue Publikation, bevor sie im Feed erscheint, und erzeugt:
- **Kurator-Notiz** (deutsch, 2–3 Sätze): Inhalt, These, Relevanz.
- **Qualitätseinschätzung**: Substanz, Originalität, Quellenlage. Filtert
  Veranstaltungsberichte, Pressemitteilungen, Jahresberichte aus.
- **Bezüge** zu anderen Texten („widerspricht …“, „historischer Kontext zu …“).
- **Frei entstehende Themen-Tags**; die vier Felder dienen nur als Startwert.
- **„Heute wichtig“**: tägliche Auswahl der 1–3 stärksten Beiträge.

### 3. Der Feed
- Karten (Quelle, Titel, Kurator-Notiz, Lesezeit), endlos scrollbar,
  fürs Handy optimiert.
- Ranking = Kurator-Qualität × Interessenprofil × Aktualität.
- ca. 15 % Entdeckungsanteil gegen die Filterblase.
- Archivbeiträge werden gezielt eingestreut, wenn sie zu Aktuellem passen.
- Der Feed darf enden („Du bist auf dem neuesten Stand“).

### 4. Organisches Lernen aus Verhalten
- Implizite Signale: Verweildauer, Aufklappen der Notiz, Öffnen von Original
  oder PDF, Rückkehr zu einem Beitrag.
- Optional ein ♥ („mehr davon“) – nie Pflicht.
- Interessenprofil aus lokal berechneten Embeddings, gewichtet nach Signalen,
  verschiebt sich laufend.

### 5. Lebendige Quellenliste
- **Entdecken**: Kandidaten aus Zitationen gern gelesener Texte, Autoren, denen
  gefolgt wird, und OpenAlex/Crossref.
- **Probezeit**: Neue Quellen laufen nur im Entdeckungsanteil, markiert;
  Qualitätsprüfung durch den Kurator; feste Aufnahme nur bei echter Nutzung.
- **Abbau**: Dauerhaft ignorierte Quellen verlieren schrittweise Gewicht und
  werden pausiert (nicht gelöscht – reversibel).
- Automatische Aufnahme nur bei maschinenlesbarem Zugang (RSS, OpenAlex,
  Crossref); sonst Hinweis „braucht eigenen Adapter“.

### 6. Profilseite
- „Was der Feed über dich gelernt hat“: stärkste Themen und Quellen.
- Quellenstatus (aktiv / auf Probe / pausiert) mit Begründung.
- Eingreifen möglich, nie nötig.

## Nicht im MVP
Kommentare und Notizen, Zotero-Export, E-Mail-Digest, Zugriff von unterwegs,
mehrere Nutzer.

## Technik (Vorschlag)
- Python, SQLite, FastAPI + HTMX als lokale Weboberfläche (im WLAN erreichbar)
- `httpx`, `feedparser`, `BeautifulSoup` für Adapter
- OpenRouter-API für den Kurator, lokale Embeddings fürs Profil
- launchd für den zeitgesteuerten Abruf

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

## Nächste Schritte
1. Technische Prüfung aller 16 Quellen (RSS / API / Scraping, Metadatenqualität).
2. Durchgehender Prototyp mit 3–4 Quellen + Kurator + Feed.
3. Restliche Adapter, Lernen aus Verhalten, Quellen-Entdeckung.

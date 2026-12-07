import json
from datetime import datetime, timezone

from lage.adapters import crossref, feed
from lage.adapters.feed import split_authors

from .conftest import SINCE, fixture_bytes


def test_rss_parse_fields():
    entries = feed.parse(fixture_bytes("sample.rss"), SINCE)
    assert len(entries) == 1  # alter Beitrag und Eintrag ohne Titel fallen weg
    e = entries[0]
    assert e.title == "Abschreckung an der Ostflanke & Logistik"
    assert e.guid == "https://example.org/?p=1"
    assert e.published_at == datetime(2026, 12, 4, 9, 0, tzinfo=timezone.utc)
    assert e.authors == ["Anna Muster", "Ben Beispiel"]
    assert e.abstract == "Kurzer Teaser ."
    assert e.pdf_url == "https://example.org/files/ostflanke.pdf"
    assert e.tags == ["Studie", "NATO"]


def test_atom_parse_uses_content_and_updated():
    (e,) = feed.parse(fixture_bytes("sample.atom"), SINCE)
    assert e.abstract == "Ein längerer Inhalt, der als Abstract dienen soll."
    assert e.published_at == datetime(2026, 12, 1, 7, 0, tzinfo=timezone.utc)
    assert e.authors == ["Metis Team"]


def test_split_authors():
    assert split_authors(["A. Eins; B. Zwei & C. Drei", "Anonymous", "A. Eins"]) == [
        "A. Eins", "B. Zwei", "C. Drei"]
    assert split_authors(["Maria Müller und Hans Meier"]) == ["Maria Müller", "Hans Meier"]


def test_crossref_to_entry():
    items = json.loads(fixture_bytes("crossref.json"))["message"]["items"]
    e = crossref.to_entry(items[0])
    assert e.title == "Brauchen Demokratien geheime Nachrichtendienste?: Eine wissenssoziologische Perspektive"
    assert e.doi == "10.1515/sirius-2026-4001"
    assert e.guid == e.doi
    assert e.authors == ["Erika Beispiel", "Redaktion SIRIUS"]
    assert e.abstract == "Der Beitrag fragt nach der Legitimation."
    assert e.published_at == datetime(2026, 11, 30, tzinfo=timezone.utc)
    assert e.pdf_url == "https://example.org/sirius.pdf"
    assert crossref.to_entry(items[1]) is None  # Heft, kein Beitrag


def test_rss_strips_wordpress_boilerplate_and_prefix():
    rss = fixture_bytes("sample.rss").replace(
        b"<![CDATA[<p>Kurzer <em>Teaser</em>.</p>]]>",
        b"<![CDATA[<p>Abstract: Der eigentliche Inhalt. [&#8230;]</p><p>The post Abschreckung an der "
        b"Ostflanke appeared first on The Defence Horizon Journal .</p>]]>")
    (e,) = feed.parse(rss, SINCE)
    assert e.abstract == "Der eigentliche Inhalt. […]"

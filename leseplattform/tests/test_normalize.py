from lage.normalize import canonical_url, clean_text, normalize_doi, title_key


def test_canonical_url_strips_tracking_fragment_and_slash():
    url = "HTTPS://Example.org/a/b/?utm_source=rss&id=3&fbclid=x#top"
    assert canonical_url(url) == "https://example.org/a/b?id=3"


def test_clean_text_removes_html_entities_and_soft_hyphens():
    assert clean_text("<p>Betrugs­bekämpfung &amp;  <em>mehr</em></p>") == "Betrugsbekämpfung & mehr"
    assert clean_text("  ") is None
    assert clean_text(None) is None


def test_title_key_ignores_case_accents_punctuation():
    a = title_key("Russlands Einfluss im Südkaukasus – eine Bilanz")
    b = title_key("russlands einfluss im sudkaukasus: Eine Bilanz!")
    assert a == b


def test_title_key_none_for_short_titles():
    assert title_key("Editorial") is None


def test_normalize_doi():
    assert normalize_doi("https://doi.org/10.1515/SIRIUS-2026-4001.") == "10.1515/sirius-2026-4001"
    assert normalize_doi("keine doi") is None

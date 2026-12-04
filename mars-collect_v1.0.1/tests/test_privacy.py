import pytest

from mars_collect.privacy import PrivacyConfigError, PrivacyGuard

KEY = "sel-de-test-0123456789abcdef"


def test_key_required_and_min_length():
    for bad in (None, "", "court"):
        with pytest.raises(PrivacyConfigError):
            PrivacyGuard(bad)
    with pytest.raises(PrivacyConfigError, match="MARS_ANONYMIZATION_SALT"):
        PrivacyGuard.from_env({})


def test_pseudonym_deterministic_namespaced_and_case_sensitive():
    g = PrivacyGuard(KEY)
    a = g.pseudonymize("youtube", "UCabc")
    assert a == g.pseudonymize("youtube", "UCabc") and a.startswith("actor_") and "UCabc" not in a
    assert a != g.pseudonymize("reddit", "UCabc")  # non reliable entre plateformes
    assert a != g.pseudonymize("youtube", "ucabc")  # les ID YouTube sont sensibles à la casse
    assert a != PrivacyGuard("une-autre-cle-0123456789").pseudonymize("youtube", "UCabc")


def test_missing_author_stays_none():
    g = PrivacyGuard(KEY)
    assert g.pseudonymize("youtube", None) is None and g.pseudonymize("youtube", "  ") is None


@pytest.mark.parametrize("raw,expected", [
    ("écris à jean.dupont@example.org", "écris à [EMAIL]"),
    ("voir https://example.org/a?b=1 ok", "voir [URL] ok"),
    ("voir www.example.org", "voir [URL]"),
    ("@alice_92 a raison", "[USER] a raison"),
    ("appelle 06 12 34 56 78 vite", "appelle [PHONE] vite"),
    ("appelle +33 6 12 34 56 78 vite", "appelle [PHONE] vite"),
    ("le 2026-11-15 à 10h, 3 fois, 1200 vues", "le 2026-11-15 à 10h, 3 fois, 1200 vues"),
    ("signaux 💊🧱📈 conservés", "signaux 💊🧱📈 conservés"),
])
def test_scrub_text(raw, expected):
    assert PrivacyGuard.scrub_text(raw) == expected


def test_scrub_value_recursive():
    g = PrivacyGuard(KEY)
    out = g.scrub_value({"tags": ["@bob", "ok"], "n": 3, "x": {"u": "http://a.b"}})
    assert out == {"tags": ["[USER]", "ok"], "n": 3, "x": {"u": "[URL]"}}

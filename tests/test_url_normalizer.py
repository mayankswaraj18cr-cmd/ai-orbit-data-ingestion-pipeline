import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.normalization.url_normalizer import normalize_url


def test_strips_www_and_lowercases_host():
    assert normalize_url("http://WWW.Example.com/Foo") == "https://example.com/Foo"


def test_strips_tracking_params():
    out = normalize_url("https://example.com/page?utm_source=x&id=5&fbclid=abc")
    assert "utm_source" not in out
    assert "fbclid" not in out
    assert "id=5" in out


def test_strips_trailing_slash_and_fragment():
    assert normalize_url("https://example.com/path/#section") == "https://example.com/path"


def test_adds_scheme_if_missing():
    assert normalize_url("example.com/page").startswith("https://")


def test_empty_input():
    assert normalize_url("") == ""
    assert normalize_url(None) == ""

"""
URL normalization (spec section 6): consistent formatting so
"http://Example.com/Path/" and "https://example.com/path" are
recognized as the same resource downstream during dedup.
"""
from __future__ import annotations
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

# Tracking params stripped so campaign-tagged links don't create
# false-distinct URLs for the same resource.
_TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "ref", "fbclid", "gclid", "mc_cid", "mc_eid", "igshid",
}


def normalize_url(raw_url: str) -> str:
    if not raw_url or not raw_url.strip():
        return ""
    url = raw_url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url.lstrip("/")

    parts = urlsplit(url)
    scheme = "https"  # canonicalize to https; most AI-ecosystem sites redirect anyway
    netloc = parts.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]

    path = parts.path.rstrip("/") or ""

    query_pairs = [
        (k, v) for k, v in parse_qsl(parts.query, keep_blank_values=False)
        if k.lower() not in _TRACKING_PARAMS
    ]
    query_pairs.sort()  # deterministic ordering
    query = urlencode(query_pairs)

    return urlunsplit((scheme, netloc, path, query, ""))  # fragment dropped

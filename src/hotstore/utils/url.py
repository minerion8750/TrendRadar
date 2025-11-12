"""URL utilities."""

from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

TRACKING_PREFIXES = ("utm_", "spm", "fbclid", "igshid", "ref", "from")
SORT_QUERY_KEYS = {"sort", "page", "offset"}


def normalize_url(url: str) -> str:
    parsed = urlparse(url)
    query_pairs = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if not k.startswith(TRACKING_PREFIXES) and k not in SORT_QUERY_KEYS
    ]
    new_query = urlencode(query_pairs)
    fragmentless = parsed._replace(query=new_query, fragment="")
    return urlunparse(fragmentless)


def extract_site_name(url: str) -> str | None:
    host = urlparse(url).netloc
    return host or None


__all__ = ["normalize_url", "extract_site_name"]

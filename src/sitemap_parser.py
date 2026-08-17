"""Sitemap parser — fetches and extracts article URLs from a sitemap XML."""

import xml.etree.ElementTree as ET
from typing import List

import requests

SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def fetch_urls(sitemap_url: str) -> List[str]:
    """Fetch a sitemap XML and return all <loc> URLs inside <url> entries."""
    resp = requests.get(sitemap_url, timeout=30)
    resp.raise_for_status()

    root = ET.fromstring(resp.content)

    # Check if this is a sitemap index (links to sub-sitemaps)
    sitemap_index = root.findall("sm:sitemap", SITEMAP_NS)
    if sitemap_index:
        urls: List[str] = []
        for sitemap in sitemap_index:
            loc = sitemap.find("sm:loc", SITEMAP_NS)
            if loc is not None and loc.text:
                urls.extend(fetch_urls(loc.text.strip()))
        return urls

    # Standard sitemap: extract <url><loc> entries
    urls = []
    for url_elem in root.findall("sm:url", SITEMAP_NS):
        loc = url_elem.find("sm:loc", SITEMAP_NS)
        if loc is not None and loc.text:
            urls.append(loc.text.strip())
    return urls

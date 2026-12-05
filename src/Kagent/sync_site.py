from __future__ import annotations

import html
import json
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

SITE_URL = "https://creativesnext.com"
SITEMAP_INDEX = f"{SITE_URL}/sitemap_index.xml"
WP_PAGES_API = f"{SITE_URL}/wp-json/wp/v2/pages"
OUTPUT_PATH = Path("data/site_pages.json")


def clean_text(raw_html: str) -> str:
    if not raw_html:
        return ""
    soup = BeautifulSoup(raw_html, "html.parser")
    text = soup.get_text(" ", strip=True)
    return html.unescape(" ".join(text.split()))


def extract_headings(raw_html: str, limit: int = 10) -> list[str]:
    if not raw_html:
        return []
    soup = BeautifulSoup(raw_html, "html.parser")
    headings: list[str] = []
    for tag in soup.find_all(["h2", "h3"]):
        txt = html.unescape(" ".join(tag.get_text(" ", strip=True).split()))
        if txt and txt not in headings:
            headings.append(txt)
        if len(headings) >= limit:
            break
    return headings


def parse_sitemap_xml(xml_text: str) -> tuple[list[str], list[dict[str, str]]]:
    """Return (child_sitemap_urls, page_entries) from a sitemap XML."""
    root = ET.fromstring(xml_text)
    child_sitemaps: list[str] = []
    entries: list[dict[str, str]] = []

    for elem in root:
        tag = elem.tag.split("}")[-1].lower()
        loc = ""
        lastmod = ""
        for child in elem:
            ctag = child.tag.split("}")[-1].lower()
            if ctag == "loc" and child.text:
                loc = child.text.strip()
            elif ctag == "lastmod" and child.text:
                lastmod = child.text.strip()
        if not loc:
            continue
        if tag == "sitemap":
            child_sitemaps.append(loc)
        elif tag == "url":
            entries.append({"url": loc, "lastmod": lastmod})
    return child_sitemaps, entries


def fetch_sitemap_pages(client: httpx.Client) -> list[dict[str, str]]:
    resp = client.get(SITEMAP_INDEX)
    resp.raise_for_status()
    child_sitemaps, direct_urls = parse_sitemap_xml(resp.text)

    page_entries: list[dict[str, str]] = []
    if direct_urls:
        page_entries.extend(direct_urls)

    # Rank Math splits pages into page-sitemap.xml, page-sitemap2.xml, etc.
    target_sitemaps = [u for u in child_sitemaps if "page-sitemap" in u.lower()]
    if not target_sitemaps:
        target_sitemaps = child_sitemaps

    for sm_url in target_sitemaps:
        sm_resp = client.get(sm_url)
        sm_resp.raise_for_status()
        _, entries = parse_sitemap_xml(sm_resp.text)
        page_entries.extend(entries)

    # Deduplicate by normalized URL
    seen: set[str] = set()
    unique_entries: list[dict[str, str]] = []
    for entry in page_entries:
        norm = entry["url"].rstrip("/")
        if norm not in seen:
            seen.add(norm)
            unique_entries.append(entry)
    return unique_entries


def fetch_wp_rest_index(client: httpx.Client) -> dict[str, dict]:
    by_url: dict[str, dict] = {}
    page = 1
    total_pages = 1
    while page <= total_pages:
        resp = client.get(WP_PAGES_API, params={"per_page": 100, "page": page})
        if resp.status_code in (400, 401, 403):
            break
        resp.raise_for_status()
        total_pages = int(resp.headers.get("X-WP-TotalPages", "1"))
        items = resp.json()
        if not items:
            break
        for item in items:
            link = (item.get("link") or "").rstrip("/")
            if link:
                by_url[link] = item
        page += 1
    return by_url


def sync_pages() -> None:
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; CreativesNextAgent/1.0)",
    }

    with httpx.Client(timeout=25.0, headers=headers, follow_redirects=True) as client:
        sitemap_entries = fetch_sitemap_pages(client)
        rest_by_url = fetch_wp_rest_index(client)

        pages_out: list[dict] = []
        for entry in sitemap_entries:
            url = entry["url"]
            norm_url = url.rstrip("/")
            rest_item = rest_by_url.get(norm_url)

            if rest_item:
                title = clean_text(rest_item.get("title", {}).get("rendered", ""))
                excerpt = clean_text(rest_item.get("excerpt", {}).get("rendered", ""))[:260]
                headings = extract_headings(rest_item.get("content", {}).get("rendered", ""))
                slug = rest_item.get("slug", "") or norm_url.rsplit("/", 1)[-1]
                wp_id = rest_item.get("id")
            else:
                # Fallback if page is in sitemap but not returned by REST API
                page_resp = client.get(url)
                soup = BeautifulSoup(page_resp.text, "html.parser")
                title = clean_text(soup.title.string if soup.title and soup.title.string else "")
                headings = extract_headings(page_resp.text)
                excerpt = ""
                slug = norm_url.rsplit("/", 1)[-1] or "home"
                wp_id = None

            pages_out.append(
                {
                    "id": wp_id,
                    "title": title,
                    "slug": slug,
                    "url": url,
                    "lastmod": entry.get("lastmod", ""),
                    "headings": headings,
                    "excerpt": excerpt,
                }
            )

    payload = {
        "site": SITE_URL,
        "source": "rankmath_sitemap + wp_rest",
        "sitemap_index": SITEMAP_INDEX,
        "synced_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_pages": len(pages_out),
        "pages": pages_out,
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Sitemap synced: {len(pages_out)} indexable pages -> {OUTPUT_PATH}")
    print("\nLatest 10 pages (by sitemap order):")
    for p in pages_out[:10]:
        print(f"  - [{p['slug']}] {p['title']}")


if __name__ == "__main__":
    sync_pages()

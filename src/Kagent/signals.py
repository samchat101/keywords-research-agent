from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus

import feedparser
import httpx
import yaml
from pytrends.request import TrendReq

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SEEDS_PATH = Path("config/seeds.yaml")
SITE_PAGES_PATH = Path("data/site_pages.json")


def normalize(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9\s]", " ", text.lower()).split())


def load_site_pages() -> list[dict]:
    if not SITE_PAGES_PATH.exists():
        return []
    data = json.loads(SITE_PAGES_PATH.read_text(encoding="utf-8"))
    return data.get("pages", [])


def find_site_overlap(keyword: str, site_pages: list[dict]) -> list[dict]:
    kw_tokens = set(normalize(keyword).split()) - {"in", "for", "and", "the", "of", "to", "with", "2026", "2027"}
    if not kw_tokens:
        return []
    matches: list[tuple[float, dict]] = []
    for p in site_pages:
        title_tokens = set(normalize(p.get("title", "") + " " + p.get("slug", "").replace("-", " ")).split())
        if not title_tokens:
            continue
        overlap = len(kw_tokens & title_tokens) / len(kw_tokens)
        if overlap >= 0.5:
            matches.append((overlap, {"title": p["title"], "url": p["url"], "slug": p["slug"], "score": round(overlap, 2)}))
    matches.sort(key=lambda x: x[0], reverse=True)
    return [m[1] for m in matches[:3]]


def fetch_google_news(queries: list[str], geo_cfg: dict, per_query: int = 5) -> list[dict]:
    hl = geo_cfg["news_hl"]
    gl = geo_cfg["news_gl"]
    ceid = geo_cfg["news_ceid"]
    headers = {"User-Agent": "Mozilla/5.0 (compatible; CreativesNextAgent/1.0)"}
    articles: list[dict] = []
    seen_titles: set[str] = set()

    with httpx.Client(timeout=15.0, headers=headers, follow_redirects=True) as client:
        for q in queries:
            url = f"https://news.google.com/rss/search?q={quote_plus(q)}&hl={hl}&gl={gl}&ceid={ceid}"
            try:
                resp = client.get(url)
                resp.raise_for_status()
                feed = feedparser.parse(resp.text)
                count = 0
                for entry in feed.entries:
                    title = " ".join((entry.get("title") or "").split())
                    norm_t = normalize(title)
                    if not title or norm_t in seen_titles:
                        continue
                    seen_titles.add(norm_t)
                    articles.append(
                        {
                            "query": q,
                            "title": title,
                            "published": entry.get("published", ""),
                            "source": (entry.get("source") or {}).get("title", ""),
                            "link": entry.get("link", ""),
                        }
                    )
                    count += 1
                    if count >= per_query:
                        break
            except Exception as exc:
                print(f"[warn] News RSS failed for '{q}': {exc}")
            time.sleep(0.3)
    return articles


def build_clean_candidates(seeds: list[str], modifiers: list[str]) -> list[dict]:
    """Combine seeds + modifiers without duplicating overlapping words."""
    candidates: dict[str, dict] = {}
    for s in seeds:
        ns = normalize(s)
        candidates[ns] = {"keyword": s.strip(), "seed": s, "source": "seed"}
        s_words = set(ns.split())
        for m in modifiers:
            m_words = set(normalize(m).split())
            # Prevent bugs like 'brand film production production house'
            if s_words & m_words:
                continue
            combined = f"{s.strip()} {m.strip()}"
            nc = normalize(combined)
            if nc not in candidates:
                candidates[nc] = {"keyword": combined, "seed": s, "source": "modifier"}
    return list(candidates.values())


def fetch_autocomplete(seeds: list[str], geo_code: str, max_per_seed: int = 5) -> list[dict]:
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    gl = geo_code.lower() if geo_code and geo_code != "WW" else "us"
    results: list[dict] = []

    with httpx.Client(timeout=10.0, headers=headers) as client:
        for seed in seeds:
            try:
                resp = client.get(
                    "https://suggestqueries.google.com/complete/search",
                    params={"client": "firefox", "q": seed, "gl": gl, "hl": "en"},
                )
                resp.raise_for_status()
                data = resp.json()
                suggestions = data[1] if isinstance(data, list) and len(data) > 1 else []
                for sug in suggestions[:max_per_seed]:
                    results.append({"keyword": sug.strip(), "seed": seed, "source": "autocomplete"})
            except Exception as exc:
                print(f"[warn] Autocomplete failed for '{seed}': {exc}")
            time.sleep(0.35)
    return results


def fetch_trends_scores(keywords: list[str], trends_geo: str) -> tuple[dict[str, dict], str | None]:
    if not keywords:
        return {}, None
    scores: dict[str, dict] = {}
    warning: str | None = None
    try:
        pytrends = TrendReq(hl="en-US", tz=330, timeout=(10, 25))
    except Exception as exc:
        return {}, f"Trends client init failed: {exc}"

    # Batch 5 at a time (Google Trends limit)
    for i in range(0, len(keywords), 5):
        batch = keywords[i : i + 5]
        try:
            pytrends.build_payload(batch, cat=0, timeframe="today 3-m", geo=trends_geo)
            df = pytrends.interest_over_time()
            if df is not None and not df.empty:
                for kw in batch:
                    if kw in df.columns:
                        series = df[kw].tolist()
                        latest = int(series[-1])
                        avg_val = round(sum(series) / len(series), 1)
                        prev = sum(series[-6:-2]) / max(1, len(series[-6:-2]))
                        recent = sum(series[-2:]) / max(1, len(series[-2:]))
                        momentum = round(recent - prev, 1)
                        scores[normalize(kw)] = {
                            "latest_interest": latest,
                            "avg_interest_3m": avg_val,
                            "momentum": momentum,
                        }
        except Exception as exc:
            warning = f"Google Trends partial/blocked ({exc}). Ranked using Autocomplete + News relevance."
            break
        time.sleep(1.2)
    return scores, warning


def run_signals(leg: str, geo: str) -> Path:
    cfg = yaml.safe_load(SEEDS_PATH.read_text(encoding="utf-8"))
    leg_cfg = cfg["legs"][leg]
    geo_cfg = cfg["geos"][geo]
    site_pages = load_site_pages()

    print(f"Running Free Signal Engine -> leg={leg} ({leg_cfg['label']}), geo={geo}")

    # 1. Google News RSS
    news_items = fetch_google_news(leg_cfg["news_queries"], geo_cfg, per_query=4)
    print(f"  [1/3] News RSS headlines collected: {len(news_items)}")

    # 2. Seed + Modifier + Google Autocomplete
    base_candidates = build_clean_candidates(leg_cfg["keyword_seeds"], leg_cfg.get("modifiers", []))
    auto_items = fetch_autocomplete(leg_cfg["keyword_seeds"], geo, max_per_seed=5)

    merged: dict[str, dict] = {}
    for item in base_candidates + auto_items:
        nk = normalize(item["keyword"])
        if not nk:
            continue
        if nk not in merged:
            merged[nk] = {
                "keyword": item["keyword"],
                "seed": item["seed"],
                "sources": [item["source"]],
            }
        else:
            if item["source"] not in merged[nk]["sources"]:
                merged[nk]["sources"].append(item["source"])
    print(f"  [2/3] Unique keyword candidates: {len(merged)}")

    # 3. Google Trends on top seeds + autocomplete hits (max 25 to avoid 429 rate-limit)
    priority_kws = [
        v["keyword"]
        for v in merged.values()
        if "seed" in v["sources"] or "autocomplete" in v["sources"]
    ][:25]
    trends_map, trends_warn = fetch_trends_scores(priority_kws, geo_cfg["trends_geo"])
    if trends_warn:
        print(f"  [warn] {trends_warn}")
    print(f"  [3/3] Google Trends scored: {len(trends_map)} keywords")

    # 4. Score & rank (NO alphabetical sorting fallback unless true tie!)
    news_blob = normalize(" ".join(n["title"] for n in news_items))
    ranked: list[dict] = []
    for nk, item in merged.items():
        t_info = trends_map.get(nk, {})
        latest = t_info.get("latest_interest")
        avg_3m = t_info.get("avg_interest_3m")
        momentum = t_info.get("momentum")

        # Count how many non-trivial keyword tokens appear in current live news headlines
        tokens = [t for t in nk.split() if len(t) > 3]
        news_hits = sum(1 for t in tokens if t in news_blob)
        auto_bonus = 15 if "autocomplete" in item["sources"] else 0
        seed_bonus = 10 if "seed" in item["sources"] else 0
        trend_score = (latest or 0) * 0.6 + max(-20, min(30, momentum or 0))
        composite_score = round(trend_score + auto_bonus + seed_bonus + (news_hits * 6), 1)

        overlaps = find_site_overlap(item["keyword"], site_pages)
        ranked.append(
            {
                "keyword": item["keyword"],
                "composite_score": composite_score,
                "latest_interest": latest,
                "avg_interest_3m": avg_3m,
                "momentum": momentum,
                "news_token_hits": news_hits,
                "sources": item["sources"],
                "site_overlap": overlaps,
            }
        )

    ranked.sort(key=lambda x: (x["composite_score"], x["news_token_hits"], len(x["sources"])), reverse=True)

    out_path = Path(f"data/signals_{leg}_{geo.lower()}.json")
    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "leg": leg,
        "leg_label": leg_cfg["label"],
        "publish_day": leg_cfg["publish_day"],
        "brief_day": leg_cfg["brief_day"],
        "geo": geo,
        "trends_warning": trends_warn,
        "news_headlines": news_items,
        "top_keywords": ranked[:40],
    }
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nSaved signals -> {out_path}\n")
    print("Top 5 Live News Headlines:")
    for n in news_items[:5]:
        print(f"  * {n['title']} [{n['source']}]")

    print("\nTop 10 Ranked Keywords (by Signal Score):")
    for idx, r in enumerate(ranked[:10], 1):
        tr = r["latest_interest"] if r["latest_interest"] is not None else "-"
        ov = f" | site-match: {r['site_overlap'][0]['slug']}" if r["site_overlap"] else ""
        print(f"  {idx:>2}. {r['keyword']} (score={r['composite_score']}, trend={tr}, news_hits={r['news_token_hits']}){ov}")

    return out_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--leg", choices=["industrial", "comms"], required=True)
    parser.add_argument("--geo", choices=["IN", "US", "WW"], default="IN")
    args = parser.parse_args()
    run_signals(args.leg, args.geo)


if __name__ == "__main__":
    main()

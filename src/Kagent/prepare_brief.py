from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import yaml

# Allow running as `python src/Kagent/prepare_brief.py` without install
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from Kagent.signals import run_signals
from Kagent.sync_site import sync_pages


def build_context(leg: str, geo: str, skip_sync: bool = False) -> Path:
    if not skip_sync:
        print("[step 1/3] Syncing sitemap pages from creativesnext.com...")
        try:
            sync_pages()
        except Exception as exc:
            print(f"[warn] Sitemap sync failed ({exc}); using cached data/site_pages.json")

    print(f"[step 2/3] Collecting fresh free signals (leg={leg}, geo={geo})...")
    signals_path = run_signals(leg=leg, geo=geo)
    signals = json.loads(signals_path.read_text(encoding="utf-8"))

    site_pages_path = Path("data/site_pages.json")
    site_pages = []
    if site_pages_path.exists():
        site_pages = json.loads(site_pages_path.read_text(encoding="utf-8")).get("pages", [])

    cta_hooks = {}
    cta_path = Path("config/cta_hooks.yaml")
    if cta_path.exists():
        cta_hooks = yaml.safe_load(cta_path.read_text(encoding="utf-8")).get("hooks", {})

    today_str = datetime.now().strftime("%Y-%m-%d")
    out_md = Path(f"data/latest_context_{leg}.md")

    lines: list[str] = [
        f"# Weekly Brief Context Pack ({leg.upper()} | Geo: {geo} | Date: {today_str})",
        "",
        f"- **Target Publish Day:** {signals.get('publish_day')}",
        f"- **Target Brief Day:** {signals.get('brief_day')}",
        "",
        "## 1. Live Google News Headlines (Use for timely angle & citations)",
    ]

    for idx, n in enumerate(signals.get("news_headlines", [])[:15], 1):
        lines.append(f"{idx}. **{n['title']}** — *{n.get('source', '')}* ({n.get('published', '')}) | {n.get('link', '')}")

    lines.extend(["", "## 2. Top Keyword Candidates (Ranked by News + Autocomplete + Trends)"])
    for idx, kw in enumerate(signals.get("top_keywords", [])[:25], 1):
        ov_text = ""
        if kw.get("site_overlap"):
            slugs = ", ".join(o["slug"] for o in kw["site_overlap"])
            ov_text = f" | ⚠️ OVERLAP WITH EXISTING PAGES: [{slugs}]"
        tr = kw.get("latest_interest")
        tr_txt = f"{tr}" if tr is not None else "n/a"
        lines.append(
            f"{idx}. `{kw['keyword']}` — score={kw['composite_score']}, "
            f"news_hits={kw['news_token_hits']}, trend={tr_txt}, sources={','.join(kw['sources'])}{ov_text}"
        )

    if leg == "industrial" and cta_hooks:
        lines.extend(["", "## 3. Approved Communication CTA Hooks (Embed 1-2 naturally in Monday article)"])
        for key, h in cta_hooks.items():
            lines.append(f"### {h['service']} (Link slug: `/{h['suggested_page_slug']}/`)")
            for snip in h.get("snippets", []):
                lines.append(f"- \"{snip}\"")

    lines.extend(["", f"## 4. Existing Site Pages Index ({len(site_pages)} total pages — avoid duplicates & pick 2-3 internal links)"])
    for p in site_pages:
        if p.get("slug") in {"home", "blog", "about-us", "contact", "subscription-verified", "no-access"}:
            continue
        lines.append(f"- [{p['title']}]({p['url']}) (`/{p['slug']}/`)")

    out_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n[step 3/3] Context Pack ready -> {out_md}")
    return out_md


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--leg", choices=["industrial", "comms"], required=True)
    parser.add_argument("--geo", choices=["IN", "US", "WW"], default="IN")
    parser.add_argument("--skip-sync", action="store_true")
    args = parser.parse_args()
    build_context(args.leg, args.geo, args.skip_sync)


if __name__ == "__main__":
    main()

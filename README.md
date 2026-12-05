## Executive Summary

Built for **CreativesNext**, this agent automates weekly B2B topic discovery, keyword clustering, and long-form editorial drafting using a **100% free signal stack** (Google News RSS, Autocomplete, and Trends) and **zero extra WordPress plugins**. By syncing directly with the site's Rank Math XML sitemap, it prevents duplicate content, surfaces internal links across 100+ existing pages, and bridges high-traction industrial market intelligence with core corporate communication services.
 
 
 # CreativesNext Keyword & Editorial Agent

A lean, 100% free-stack **Keyword Research & Editorial Agent** built with Python (`uv`) and **OpenCode** (`AGENTS.md`) for [creativesnext.com](https://creativesnext.com).

It discovers live industry/B2B search signals, syncs with the site's Rank Math XML sitemap to prevent duplicate topics and suggest internal links, and guides OpenCode to generate structured SEO briefs and long-form WordPress-ready articles.

---

## Core Architecture (Two-Leg B2B Editorial Pipeline)

The agent supports two distinct weekly publishing pillars (all published as WordPress **Pages**, with zero extra WP plugins):

1. **Monday Slot — Industrial, Trade & Geopolitical Intelligence** (`/info/<slug>/`)
   - **Brief prepared:** Saturday (`Prepare Monday Industrial Brief`)
   - **Focus:** Global commodity outlooks (e.g., copper, metals), export-import shifts, tariffs, supply-chain relocation (e.g., Southeast Asia, India), and geopolitics.
   - **Built-in Conversion Bridge:** Automatically embeds 1–2 non-salesy **Communication CTA Hooks** inside each industry article linking back to Video, Annual Report, or Web Content services.

2. **Thursday Slot — Communication Domain** (`/blog/<slug>/`)
   - **Brief prepared:** Monday / Tuesday (`Prepare Thursday Comms Brief`)
   - **Focus:** Industrial films, corporate documentaries, Annual / ESG / BRSR report design, factory walkthroughs, and B2B web content.

---

## How the Pipeline Works

1. **Sitemap + REST Site Memory (`src/Kagent/sync_site.py`)**
   - Reads `sitemap_index.xml` / `page-sitemap.xml` (Rank Math) as the master index of live, indexable pages.
   - Enriches each entry via `/wp-json/wp/v2/pages` (title, H2/H3 headings, excerpt) into a local `data/site_pages.json` cache.
   - Prevents topic duplication and surfaces 2–3 relevant internal links per brief.

2. **100% Free 3-Signal Engine (`src/Kagent/signals.py`)**
   - **Google News RSS (`feedparser` + `httpx`):** Captures live industry headlines and geopolitical/trade shifts.
   - **Google Autocomplete:** Expands seed topics from `config/seeds.yaml` without paid APIs.
   - **Google Trends (`pytrends`):** Scores 3-month interest and short-term momentum (with graceful fallback if rate-limited).
   - Cross-checks every keyword candidate against `data/site_pages.json` for overlap warnings.

3. **Context Pack & OpenCode Skill Layer (`src/Kagent/prepare_brief.py` + `AGENTS.md`)**
   - Combines live news headlines, ranked keywords, `config/cta_hooks.yaml`, and existing site pages into a clean context bundle (`data/latest_context_<leg>.md`).
   - `AGENTS.md` instructs **OpenCode** on:
     - Rank Math Free SEO Pack (**1 Primary + up to 4 Secondary Focus Keywords**, SEO Title, Meta Description, Slug).
     - Parent URL path recommendations (`/blog/<slug>/` vs `/info/<slug>/`).
     - Long-form depth rules (2,300–2,600 words, comparison tables, actionable frameworks, B2B FAQs, and `[VERIFY STAT]` anti-hallucination flags).

---

## Project Structure

~~~text
.
├── AGENTS.md                  # OpenCode skill & editorial workflow instructions
├── pyproject.toml             # Project dependencies (managed via uv)
├── uv.lock                    # Reproducible dependency lockfile
├── .gitignore                 # Excludes secrets, .venv, data/, briefs/, drafts/
├── config/
│   ├── seeds.yaml             # Leg-wise news queries, keyword seeds, modifiers
│   └── cta_hooks.yaml         # Non-salesy CTA snippets for Industrial articles
└── src/
    └── Kagent/
        ├── __init__.py
        ├── sync_site.py       # Rank Math sitemap + WP REST page indexer
        ├── signals.py         # Free 3-signal collector (News RSS + Autocomplete + Trends)
        └── prepare_brief.py   # End-to-end context bundler for OpenCode

# Runtime directories (ignored by Git):
#   data/    -> cached site_pages.json, signals_*.json, latest_context_*.md
#   briefs/  -> generated weekly editorial briefs
#   drafts/  -> generated long-form article drafts
~~~

---

## Setup & Usage

### Prerequisites
- Python 3.10+ and `uv`
- OpenCode (Desktop UI or CLI) opened in the project root

### Install dependencies
~~~powershell
uv sync
~~~

### Run manually (optional CLI testing)
~~~powershell
uv run python src/Kagent/sync_site.py
uv run python src/Kagent/prepare_brief.py --leg industrial --geo WW
uv run python src/Kagent/prepare_brief.py --leg comms --geo IN
~~~

### OpenCode Trigger Commands
Open this directory in OpenCode and use any of the following prompts:
- `Prepare Monday Industrial Brief`
- `Prepare Thursday Comms Brief`
- `Create brief on: <topic> (angle: <B2B context>)`
- `Write full article from briefs/<file>.md`
- `Write article on: <topic> (angle: <B2B context>)`

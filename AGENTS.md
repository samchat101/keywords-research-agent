# CreativesNext Keyword & Editorial Agent

## Environment & Runtime
- Always run Python scripts using `uv run python ...` from the project root on Windows.
- Do not create separate virtual environments; `.venv` and `pyproject.toml` are already managed via `uv`.

## Business Context (`creativesnext.com`)
We run a B2B communications website (`creativesnext.com`) with two core content legs:
1. **Communication Domain** (Published **Thursday**, Brief ready **Monday/Tuesday**):
   - Video: Industrial films, corporate films, CSR/ESG documentaries, factory walkthroughs, safety/training videos.
   - Print: Annual reports, integrated/ESG/BRSR reports, corporate brochures.
   - Web Content: B2B website copy, industrial brand storytelling, investor communications.
2. **Industrial & Market Intelligence** (Published **Monday**, Brief ready **Saturday**):
   - Market outlooks (e.g., Worldwide Copper Business Outlook 2027), metals/commodities, export-import data shifts, geopolitical tensions impacting regional demand (e.g., Southeast Asia, India, Europe), supply chain shifts.
   - **Rule:** Every Monday Industrial article MUST embed 1–2 non-salesy CTA hook snippets linking naturally to our Communication services (Annual Reports, Corporate/Industrial Films, Web Content).

## Hard WordPress & SEO Constraints
- **Pages Only:** All articles on `creativesnext.com` are WordPress **Pages** (`/wp-json/wp/v2/pages`), NOT Posts.
- **No Categories or Tags:** Do not suggest or require WordPress categories or tags.
- **Zero Extra Plugins:** Never suggest installing extra WordPress plugins. Only use native WordPress REST API (read-only public pages, or native Application Password for drafts if needed later).
- **Rank Math SEO (Free):** Every brief MUST output:
  - `Primary Focus Keyword` (exactly 1)
  - `Secondary Focus Keywords` (up to 4, total max 5 focus keywords)
  - `SEO Title` (<= 60 chars, includes Primary Focus Keyword)
  - `Meta Description` (<= 155 chars, includes Primary Focus Keyword)
  - `URL Slug` (short, clean, keyword-rich)
- **Data Stack (100% Free):** Only use Google Autocomplete, Google Trends (`pytrends`), Google News RSS (`feedparser`), and public trade/industry feeds. Never invent search volumes or export-import statistics; flag unverified stats with `[VERIFY DATA]`.

## Workflow Rules
- Always check `data/site_pages.json` before suggesting a topic to avoid duplicating existing ~50 pages and to recommend 2–3 internal links.
- Save generated weekly briefs in `briefs/` as Markdown (`YYYY-MM-DD_monday_industrial.md` or `YYYY-MM-DD_thursday_comms.md`).

## Weekly Brief Commands (User Trigger Phrases)
When the user says **"Prepare Monday Industrial Brief"** (usually on Saturday):
1. Run `uv run python src/Kagent/prepare_brief.py --leg industrial --geo WW`
2. Read `data/latest_context_industrial.md`.
3. Select the strongest non-duplicate topic combining live geopolitical/trade/commodity news + high-signal keywords (avoid duplicating existing pages marked `OVERLAP`, though you may propose a fresh 2027/geopolitical angle and link to the old page).
4. Generate a structured brief saved to `briefs/YYYY-MM-DD_monday_industrial.md` AND display it in chat with:
   - **Recommended Topic & Why Now** (citing exact news headlines/links from context)
   - **H1 Title** & **H2/H3 Article Outline**
   - **Rank Math SEO Pack:** 1 Primary Focus Keyword, 4 Secondary Focus Keywords (comma-separated), SEO Title (<=60 chars), Meta Description (<=155 chars), URL Slug
   - **Internal Links:** 2–3 exact URLs from the existing site pages list
   - **Embedded CTA Hook Placement:** Where and which 1–2 Communication CTA hooks to embed inside the article
   - **Data Verification Flags:** Any trade/commodity numbers to verify before publishing (`[VERIFY DATA]`)

When the user says **"Prepare Thursday Comms Brief"** (usually on Monday/Tuesday):
1. Run `uv run python src/Kagent/prepare_brief.py --leg comms --geo IN`
2. Read `data/latest_context_comms.md`.
3. Select the strongest non-duplicate Communication topic (Industrial Film, Corporate Video, Annual/ESG/BRSR Report, or B2B Web Content).
4. Save to `briefs/YYYY-MM-DD_thursday_comms.md` AND display it in chat using the same Rank Math SEO Pack + H1/H2/H3 Outline + 2–3 Internal Links format.

## URL Parent Path Rule (`/blog/` vs `/info/`)
All pages live under one of two parent paths on `creativesnext.com` (final call remains with the user):
- `creativesnext.com/blog/<slug>/`: Core Communication, Video/Industrial Film, Print/Annual Report design, Web Content, Creative/AI workflows.
- `creativesnext.com/info/<slug>/`: Industrial & Market Intelligence (commodities, copper/metals, export-import, geopolitics) AND regulatory/CSR/BRSR reporting info guides.
In every brief, explicitly suggest `Suggested URL Path: /blog/<slug>/` or `/info/<slug>/` alongside the raw `<slug>`.

## Option A: Full Article Writing Command
When the user says **"Write full article from [brief file]"** (or **"Write full article from this brief"**):
1. Write a publication-grade, human-sounding B2B article (2,300–2,600 words (strict minimum 2,250 words)) in clean Markdown (ready to copy-paste straight into WordPress Block Editor/Gutenberg).
2. **Rank Math Optimization:**
   - Include the Primary Focus Keyword naturally in the H1, within the first 100 words, in at least one H2, and maintain natural ~0.8%–1.2% density (never stuff keywords).
   - Weave the Secondary Focus Keywords naturally into subheadings/body paragraphs.
3. **Internal Links:** Embed 2–3 exact markdown links (`[natural anchor text](https://creativesnext.com/...)`) pointing to relevant existing pages from `data/site_pages.json`.
4. **CTA Hook (Mandatory for Industrial/Info articles):** Embed 1–2 concise, non-salesy Communication CTA snippets (from `config/cta_hooks.yaml` or tailored to the section) linking naturally to our Video, Annual Report, or Web Content services.
5. **Factual Integrity:** Never invent export-import figures, tariffs, or market statistics. Only use verified numbers present in the brief/news sources, or mark placeholders clearly with `[VERIFY STAT]`.
6. Save the final draft to `drafts/YYYY-MM-DD_<slug>.md` with the Rank Math SEO Pack at the very top (in a quick copy-paste block) followed by the full article.


## Long-Form Depth & Word-Count Rule (Mandatory)
To consistently hit **2,300–2,600 words** with high editorial substance (never repetitive fluff):
- Build **7–9 substantial H2 sections** (with H3 subsections where needed).
- Include at least **1 Markdown comparison/decision table** (e.g., regional cost/compliance comparison, or format/ROI comparison).
- Include a practical **Actionable Checklist / Procurement or Execution Framework** section.
- Include a **4–5 question B2B FAQ section** near the end (great for Rank Math & long-tail queries).
- If a single generation stops short of 2,250 words, expand the file in multiple `Edit` passes (section by section) rather than summarizing.
- **Self-Check before finishing:** Run `uv run python -c "from pathlib import Path; t=Path('<DRAFT_PATH>').read_text(encoding='utf-8'); print('Words:', len(t.split()))"` and ensure the count is between **2,300 and 2,600 words** before reporting done.

## Manual Topic Override Shortcuts
When the user specifies a custom topic using **"Create brief on: <TOPIC>"** or **"Write article on: <TOPIC>"**:
1. Treat `<TOPIC>` as the Primary Focus Keyword (unless a slightly cleaner variant is clearly better, in which case explain why).
2. Read `data/site_pages.json` (run `sync_site.py` first if stale) to avoid duplicating existing pages and pick 2–3 relevant internal links.
3. Derive up to 4 natural Secondary Focus Keywords (using Google Autocomplete or existing `data/signals_*.json` where helpful).
4. Tailor the angle specifically to **B2B, manufacturing, corporate, and ESG/investor audiences** (never generic consumer/lifestyle fluff), and recommend whether it fits `/blog/<slug>/` or `/info/<slug>/`.
5. If **"Create brief on:"**, output and save the structured Brief + Rank Math SEO Pack to `briefs/YYYY-MM-DD_<slug>.md`.
6. If **"Write article on:"**, first build the Rank Math SEO Pack + outline, then write the full **2,300–2,600 word** article following all Long-Form Depth & CTA rules, save to `drafts/YYYY-MM-DD_<slug>.md`, and verify word count via Python.

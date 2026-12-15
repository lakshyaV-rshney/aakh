# Aakh: Automated Morning Briefing & Tech Feed Pipeline

[![Nightly Refresh](https://github.com/lakshyaV-rshney/aakh/actions/workflows/nightly-refresh.yml/badge.svg)](https://github.com/lakshyaV-rshney/aakh/actions/workflows/nightly-refresh.yml)
[![Live Dashboard](https://img.shields.io/badge/Live_Dashboard-GitHub_Pages-2ea44f?logo=githubpages&logoColor=white)](https://lakshyav-rshney.github.io/aakh/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**v1.4.0** — [Live Dashboard](https://lakshyav-rshney.github.io/aakh/) • [Developer Portfolio](https://lakshyavarshney.vercel.app)

A self-updating morning dashboard. Pulls trending repos, open hackathons, bug bounties, and developer news every night. Ready before you wake up.

![Aakh Dashboard Hot Picks](docs/screenshots/dashboard_hot_picks.png)

---

## Changelog

### v1.4.0 (Latest)
- **Studio Gemini TTS & -14 LUFS Mastering:** Upgraded `scripts/generate_audio.py` to synthesize morning briefings via Gemini TTS (`google-genai`, `v1beta`) with multi-project API key rotation, automatic TTS model discovery fallback, `-14 LUFS` broadcast loudness normalization (`ffmpeg`, 48 kHz stereo 192 kbps MP3), and resilient non-fatal `edge-tts` fallback.
- **Icons, PWA & Automated SEO:** Added geometric brand SVG/ICO/PNG icons (`favicon.svg`, `favicon.ico`, `apple-touch-icon.png`, `icon-192.png`, `icon-512.png`), `site.webmanifest`, accessible header/section/footer inline SVGs, rich OpenGraph/Twitter/`WebApplication` JSON-LD metadata, and automatic daily `<lastmod>` updates in `docs/sitemap.xml` via `scripts/build_dashboard_data.py`.

### v1.3.3
- **Zero-Maintenance AI:** Engineered dynamic Groq API model selection. The pipeline now queries Groq's available models list at runtime. If the configured LLM is deprecated, it automatically migrates to the best available fallback model, completely eliminating the need for manual config updates.

### v1.3.2
- **API Resilience:** Wrapped Groq LLM API calls in a robust exception handler to prevent pipeline crashes when external models are deprecated or return 404s, automatically falling back to local static JSON injection.
- **Model Migration:** Updated default LLM to `llama-3.1-70b-versatile` after Qwen deprecation.

### v1.3.1
- **UI Polish:** Replaced dynamically loaded Lucide icons in the footer with embedded inline SVGs to ensure flawless, immediate rendering and added developer credits.

### v1.3.0
- **Speed Optimization:** Migrated Python scrapers to run concurrently in GitHub Actions and implemented `pip` caching, reducing execution time from ~65s to ~30s.
- **Strategic Cron Timing:** Shifted GitHub Actions cron to `00:10 UTC` to dodge the notorious midnight server stampede and ensure smooth, unthrottled runs.
- **Resilience:** Built a bulletproof JSON loader in `build_dashboard_data.py` to gracefully handle and reset corrupt JSON files caused by Git merge conflicts.
- **Audio Revival:** Fixed dynamic path routing for `edge-tts` ensuring the daily TTS generation runs flawlessly.

### v1.2.1
- **Data Pipeline:** Migrated Bug Bounty scraping to `arkadiyt/bounty-targets-data`, tracking 600+ active programs across HackerOne, Bugcrowd, and Intigriti.
- **AI Stability:** Implemented a resilient local-data fallback mechanism for the Groq LLM to ensure the dashboard always populates exactly 8 hot picks even if the model hallucinates or degrades.
- **Codebase:** Removed legacy UI features, stripped unused CSS/JS parameters, and resolved Windows Unicode encoding crashes in the GitHub trending fetcher.

---

## What it shows

- **Word of the day** — rotating curated vocabulary, definition and example
- **Hot picks for you** — 8 cards ranked by an LLM: 2 repos, 2 HN stories, 1 hackathon, 1 bug bounty, 2 wildcards
- **Rising repos** — trending GitHub repositories across Python, JS, TS, Rust, Go, C, C++, Java, Shell, Kotlin, Swift
- **Open hackathons** — Unstop, Devpost, MLH with deadlines and closing-soon badges
- **Bug bounty programs** — open programs pulled directly from real-time open-source tracker datasets
- **Hacker News** — keyword-filtered top stories
- **Audio briefing** — 3-minute spoken summary, 4 voice options, playback speed control

---

## How it works

```
GitHub Actions (cron: 00:10 UTC) + Pip Caching
|
|- fetch_github_trending.py     & \
|- fetch_competitions.py        & | (Concurrent
|- fetch_bug_bounties.py        & |  Scraping)
|- fetch_hackernews_rss.py      & |
|- fetch_word_of_day.py         & /
|- wait
|
|- rank_hot_topics.py           Groq llama-3.1-70b-versatile -> data/hot_topics.json
|- build_dashboard_data.py      merge static JSON            -> docs/data/data.json
|- generate_audio.py            edge-tts x4 voices           -> docs/audio/*.mp3
|
git commit + push -> GitHub Pages redeploys automatically
```

Each script handles failures and corrupt JSON independently. One broken source does not affect the others.

---

## Stack

| Layer        | Tool                                    |
|--------------|-----------------------------------------|
| Scheduling   | GitHub Actions                          |
| Hosting      | GitHub Pages                            |
| Repo data    | GitHub REST API                         |
| Competitions | Unstop, Devpost, MLH (scraped)          |
| Bug bounties | arkadiyt/bounty-targets-data            |
| News         | HNRSS                                   |
| Vocabulary   | Free Dictionary API                     |
| LLM ranking  | Groq API (llama-3.1-70b-versatile)      |
| TTS          | Gemini TTS (`-14 LUFS` ffmpeg) + `edge-tts` fallback |
| Icons        | Custom inline SVG & multi-res PWA/favicon suite |
| Frontend     | HTML, CSS, vanilla JS — no framework    |
| Storage      | Flat JSON committed to repo             |
| Scripts      | Python                                  |

No database. No server. No paid infrastructure.

---

## Frontend features

**Word of the day** — hero section, changes daily, definition + example.
![Word of the day](docs/screenshots/dashboard_word_of_the_day.png)

**Theme toggle** — dark (default) and light, saved to localStorage.

**Hot picks** — 8 cards with guaranteed diversity: 2 repos, 2 HN stories, 1 hackathon, 1 bug bounty, plus 2 wildcards from whichever category has the strongest signal that day.

**Pinning** — bookmark any card. Pinned items appear in a bar at the top and survive nightly refreshes until you remove them.

**Audio popup** — 4 pre-generated MP3s (Neerja, Prabhat, Guy, Ryan). Controls: play/pause, restart, skip 15s, seek bar, playback speed, voice selector.
![Audio Player](docs/screenshots/audio_player.png)

**Scrollable sections** — Rising Repos, Open Hackathons, and Bug Bounties each have their own scroll container.

---

## Configuration

Edit `config/sources.yaml` — no code changes needed.

```yaml
competitions:
  sources:
    - name: MLH
      mlh_year: auto       # resolves active season from current UTC month & year
      rollover_month: 7

audio:
  voices:
    - name: "Neerja (Indian English)"
      voice: "en-IN-NeerjaNeural"
      file: "morning_neerja.mp3"
```

---

## Running locally

```bash
git clone https://github.com/lakshyaV-rshney/aakh.git
cd aakh
pip install -r requirements.txt
cp .env.example .env   # add GH_TOKEN and GROQ_API_KEY
```

### Option A: One-click build (Windows)

Double-click `build.bat` or run from PowerShell:

```powershell
.\build.bat
```

### Option B: Run scripts individually

```powershell
python scripts/fetch_github_trending.py
python scripts/fetch_competitions.py
python scripts/fetch_bug_bounties.py
python scripts/fetch_hackernews_rss.py
python scripts/fetch_word_of_day.py
python scripts/rank_hot_topics.py
python scripts/build_dashboard_data.py
python scripts/generate_audio.py
```

### Preview the dashboard

```powershell
cd docs
python -m http.server 8000
# open http://localhost:8000 in your browser
```

---

## Configuration & Maintenance Boundaries

| Boundary Item | Source Location | Handling / Action | Status |
|---|---|---|---|
| MLH Season Year & Quarter | `scripts/fetch_competitions.py` | Derived dynamically from current UTC month and year (`rollover_month: 7`) | **Fully automated** |
| Hacker News Feed | `scripts/fetch_hackernews_rss.py` | Algolia HN API + Official Firebase API + RSS fallback | **Fully automated** |
| Groq LLM & Gemini TTS | `rank_hot_topics.py`, `generate_audio.py` | Runtime REST model discovery + quota rotation fallback | **Fully automated** |
| Edge-TTS Neural Voices | `config/sources.yaml` -> `audio.voices` | Non-fatal sequential fallback if primary TTS or WebSockets fail | Config-driven |

---

[Create your own dashboard here.](https://github.com/lakshyaV-rshney/aakh)

Developed & Maintained by **Lakshya Varshney**  
🌐 [Portfolio](https://lakshyavarshney.vercel.app) | 🐙 [GitHub](https://github.com/lakshyaV-rshney) | 💼 [LinkedIn](https://www.linkedin.com/in/-lakshya-varshney/)

# Aakh: Automated Morning Briefing & Tech Feed Pipeline

[![Nightly Refresh](https://github.com/lakshyaV-rshney/aakh/actions/workflows/nightly-refresh.yml/badge.svg)](https://github.com/lakshyaV-rshney/aakh/actions/workflows/nightly-refresh.yml)
[![Live Dashboard](https://img.shields.io/badge/Live_Dashboard-GitHub_Pages-2ea44f?logo=githubpages&logoColor=white)](https://lakshyav-rshney.github.io/aakh/)
[![Android APK](https://img.shields.io/badge/Android-Aakh.apk-3DDC84?logo=android&logoColor=white)](https://lakshyav-rshney.github.io/aakh/downloads/Aakh.apk)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/lakshyaV-rshney/aakh)

**v1.5.0** — [Live Dashboard](https://lakshyav-rshney.github.io/aakh/) • [Download Android APK](docs/downloads/Aakh.apk) • [Developer Portfolio](https://lakshyavarshney.vercel.app)

A self-updating morning developer dashboard and installable PWA / Android WebAPK app. Pulls trending repositories, open hackathons, bug bounties, and Hacker News every night, ranks personalized picks, and synthesizes `-14 LUFS` morning audio briefings before you wake up.

![Aakh Dashboard Hot Picks](docs/screenshots/dashboard_hot_picks.png)

---

## Changelog

### v1.5.0 (Latest)
- **Android WebAPK Package (`docs/downloads/Aakh.apk`):** Added the Chrome-generated, APK v2-signed WebAPK (`183 KB`) created from Aakh's PWA manifest, served directly via GitHub Pages and linked in the dashboard footer and README.
- **Resilient Hacker News & Seasonal Date Automation:** Replaced timed-out `hnrss.org` calls in `scripts/fetch_hackernews_rss.py` with a 3-stage pipeline (Algolia HN API, Official HN Firebase API, and RSS fallback). Updated `scripts/fetch_competitions.py` to parse `www.mlh.com` Inertia JSON and resolve active MLH season years automatically from current UTC month and year (`mlh_year: auto`), and fixed competition closing-date range parsing in `scripts/build_dashboard_data.py`.

### v1.4.0
- **Studio Gemini TTS & -14 LUFS Mastering:** Upgraded `scripts/generate_audio.py` to synthesize morning briefings via Gemini TTS (`google-genai`, `v1beta`) with multi-project API key rotation, automatic TTS model discovery fallback, `-14 LUFS` broadcast loudness normalization (`ffmpeg`, 48 kHz stereo 192 kbps MP3), and resilient non-fatal `edge-tts` fallback.
- **Icons, PWA & Automated SEO:** Added geometric brand SVG/ICO/PNG icons (`favicon.svg`, `favicon.ico`, `apple-touch-icon.png`, `icon-192.png`, `icon-512.png`), `site.webmanifest`, accessible header/section/footer inline SVGs, rich OpenGraph/Twitter/`WebApplication` JSON-LD metadata, and automatic daily `<lastmod>` updates in `docs/sitemap.xml` via `scripts/build_dashboard_data.py`.

### v1.3.3
- **Zero-Maintenance AI:** Engineered dynamic Groq API model selection. The pipeline queries Groq's available models list at runtime and migrates automatically when configured LLMs deprecate.

### v1.3.2
- **API Resilience:** Wrapped Groq LLM API calls in an exception handler to prevent pipeline crashes when external models deprecate or return 404s, falling back to local static JSON injection.
- **Model Migration:** Updated default LLM to `llama-3.1-70b-versatile` after Qwen deprecation.

### v1.3.1
- **UI Polish:** Replaced dynamically loaded Lucide icons in the footer with embedded inline SVGs and added developer attribution links.

### v1.3.0
- **Speed Optimization:** Migrated Python scrapers to run concurrently in GitHub Actions with `pip` caching, reducing execution time from ~65s to ~30s.
- **Strategic Cron Timing:** Shifted GitHub Actions cron to `00:10 UTC` to avoid midnight runner contention.
- **Resilience:** Built a fault-tolerant JSON loader in `build_dashboard_data.py` to recover from corrupt JSON files, and fixed dynamic path routing for `edge-tts`.

### v1.2.1
- **Data Pipeline:** Migrated Bug Bounty scraping to `arkadiyt/bounty-targets-data`, tracking 600+ active programs across HackerOne, Bugcrowd, and Intigriti.
- **AI Stability:** Added local-data fallback in `rank_hot_topics.py` so the dashboard always populates 8 hot picks.

---

## What It Shows

- **Word of the day** — rotating curated vocabulary, phonetic notation, definition, and usage example
- **Hot picks for you** — 8 cards ranked by an LLM: 2 repos, 2 HN stories, 1 hackathon, 1 bug bounty, and 2 wildcards
- **Rising repos** — trending GitHub repositories across Python, JS, TS, Rust, Go, C, C++, Java, Shell, Kotlin, and Swift
- **Open hackathons** — Devpost, Devfolio, and MLH with dynamically resolved season years and closing-soon badges
- **Bug bounty programs** — open programs pulled from real-time open-source tracker datasets
- **Hacker News** — keyword-filtered front-page and top stories via Algolia/Firebase APIs
- **Audio briefing** — spoken daily briefing mastered to `-14 LUFS`, 4 selectable voices, playback speed control

---

## Architecture & Workflow

```text
GitHub Actions (cron: 22:37 UTC / 04:07 IST) + Pip Caching
|
|- fetch_github_trending.py     & \
|- fetch_competitions.py        & | (Concurrent
|- fetch_bug_bounties.py        & |  Scraping)
|- fetch_hackernews_rss.py      & |
|- fetch_word_of_day.py         & /
|- wait
|
|- rank_hot_topics.py           Groq (dynamic model discovery)      -> data/hot_topics.json
|- build_dashboard_data.py      merge JSON + update sitemap.xml     -> docs/data/data.json
|- generate_audio.py            Gemini TTS (-14 LUFS) / edge-tts    -> docs/audio/*.mp3
|
git commit + push -> GitHub Pages redeploys web PWA and serves docs/downloads/Aakh.apk
```

Each script isolates failures and corrupt JSON independently so one degraded upstream source never halts the rest of the pipeline.

### Repository Tree

```text
aakh/
├── .github/workflows/
│   └── nightly-refresh.yml           # Scheduled 22:37 UTC automation pipeline
├── config/
│   └── sources.yaml                  # Feed filters, voice presets, and rollover rules
├── data/                             # Raw JSON caches and 7-day rolling repo history
│   ├── bug_bounties.json
│   ├── competitions.json
│   ├── data_history.json
│   ├── hn.json
│   ├── hot_topics.json
│   ├── repos.json
│   └── word_of_day.json
├── docs/                             # GitHub Pages static web root & PWA bundle
│   ├── audio/                        # Four -14 LUFS mastered MP3 morning briefings
│   ├── data/
│   │   └── data.json                 # Aggregated daily dashboard payload
│   ├── downloads/
│   │   └── Aakh.apk                  # Installable Android Chrome WebAPK (183 KB)
│   ├── icons/                        # 180px, 192px, and 512px PNG app icons
│   ├── screenshots/
│   ├── app.js
│   ├── favicon.ico
│   ├── favicon.svg
│   ├── index.html
│   ├── robots.txt
│   ├── site.webmanifest
│   ├── sitemap.xml
│   └── style.css
├── pdf_scripts/                      # Utility batch/OCR helpers
├── scripts/
│   ├── build_dashboard_data.py
│   ├── fetch_bug_bounties.py
│   ├── fetch_competitions.py
│   ├── fetch_github_trending.py
│   ├── fetch_hackernews_rss.py
│   ├── fetch_word_of_day.py
│   ├── generate_audio.py
│   └── rank_hot_topics.py
├── .env.example
├── .gitignore
├── build.bat
├── README.md
└── requirements.txt
```

---

## Stack

| Layer        | Tool |
|--------------|------|
| Scheduling   | GitHub Actions (`cron: 37 22 * * *`) |
| Hosting      | GitHub Pages |
| Mobile App   | Chrome WebAPK ([docs/downloads/Aakh.apk](docs/downloads/Aakh.apk)) + PWA Manifest |
| Repo Data    | GitHub REST API (threaded language search) |
| Competitions | Devpost JSON API, Devfolio API, MLH (Inertia JSON + auto season year) |
| Bug Bounties | `arkadiyt/bounty-targets-data` |
| News         | Algolia HN API, Official HN Firebase API, HNRSS fallback |
| Vocabulary   | Free Dictionary API |
| LLM Ranking  | Groq API (runtime REST model discovery) |
| TTS Audio    | Concurrent Gemini TTS (`-14 LUFS` `ffmpeg`) + `edge-tts` fallback |
| Icons        | Custom inline SVG & multi-resolution PWA/favicon suite |
| Frontend     | HTML, CSS, vanilla JS — zero framework dependencies |
| Storage      | Flat JSON committed to repository |
| Scripts      | Python 3.11+ |

No database. No backend server. Zero paid infrastructure.

---

## Frontend & Android Features

- **Android App & PWA:** Install directly to Android via [Aakh.apk](https://lakshyav-rshney.github.io/aakh/downloads/Aakh.apk) (`docs/downloads/Aakh.apk`) or add to home screen from mobile browsers via `site.webmanifest`.
- **Word of the day:** Hero vocabulary card refreshed daily with phonetics, definition, and usage example.
![Word of the day](docs/screenshots/dashboard_word_of_the_day.png)
- **Theme toggle:** Dark (default) and light themes persisted in `localStorage`.
- **Hot picks:** Eight LLM-ranked cards enforcing category diversity across repos, HN stories, hackathons, bug bounties, and floaters.
- **Pinning:** Bookmark cards into a persistent bar that survives nightly refreshes.
- **Audio popup:** Four pre-generated `-14 LUFS` MP3 tracks (`Kore / Neerja`, `Charon / Prabhat`, `Puck / Guy`, `Fenrir / Ryan`) with play/pause, restart, skip 15s, seek bar, playback speed, and voice selector.
![Audio Player](docs/screenshots/audio_player.png)
- **Scrollable sections:** Dedicated scroll containers for Rising Repos, Open Hackathons, and Bug Bounties.

---

## Self-Installation Guide

Aakh is a Progressive Web App (PWA) backed by `docs/site.webmanifest`. You can install it as an app-like experience on mobile and desktop without needing native platform installers.

- **Android (Chrome PWA — Recommended):** Open [lakshyav-rshney.github.io/aakh](https://lakshyav-rshney.github.io/aakh/) in Google Chrome, open the browser menu, and tap **Install app** (or **Add to Home screen**). Chrome generates and manages a signed WebAPK that auto-updates with the live dashboard.
- **Android APK (Direct Sideload):** Download [Aakh.apk](docs/downloads/Aakh.apk) (`183 KB`, APK v2-signed Chrome WebAPK) and open it on your Android device to install (enable *Install unknown apps* for your browser or file manager if prompted). Requires Google Chrome on the device as the WebAPK host runtime.
- **iOS / iPadOS (Safari):** Open [lakshyav-rshney.github.io/aakh](https://lakshyav-rshney.github.io/aakh/) in Safari, tap the **Share** button, and select **Add to Home Screen** (`icons/apple-touch-icon.png` + `standalone` display mode). Apple restricts third-party APK/app sideloading outside Safari PWAs or the App Store.
- **Windows / macOS / Linux (Desktop Chrome or Edge):** Visit [lakshyav-rshney.github.io/aakh](https://lakshyav-rshney.github.io/aakh/) and click the **Install Aakh** icon in the address bar (or **Menu -> Cast, save, and share -> Install page as app...**). Chromium browsers register a local windowed app shim (`chrome_proxy.exe --app-id=...` on Windows) rather than building a standalone `.exe` or `.dmg` installer.

---

## Configuration

Edit `config/sources.yaml` — seasonal year transitions and model migrations require no manual code changes.

```yaml
competitions:
  sources:
    - name: MLH
      mlh_year: auto       # resolves active season from current UTC month & year
      rollover_month: 7

audio:
  gemini_model: gemini-2.5-flash-preview-tts
  rpm_delay_seconds: 2.5
  voices:
    - name: "Neerja (Indian English)"
      voice: "en-IN-NeerjaNeural"
      gemini_voice: "Kore"
      file: "morning_neerja.mp3"
```

---

## Running Locally

```bash
git clone https://github.com/lakshyaV-rshney/aakh.git
cd aakh
pip install -r requirements.txt
cp .env.example .env   # add GH_TOKEN, GROQ_API_KEY, and GEMINI_API_KEY
```

### Option A: One-Click Build (Windows)

Double-click `build.bat` or run from PowerShell:

```powershell
.\build.bat
```

### Option B: Run Scripts Individually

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

### Preview the Dashboard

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
| Android WebAPK Package | `docs/downloads/Aakh.apk` | Chrome WebAPK wrapper pointing to live GitHub Pages PWA (auto-updates content nightly) | Config-free |

---

[Create your own dashboard here.](https://github.com/lakshyaV-rshney/aakh)

Developed & Maintained by **Lakshya Varshney**  
[Portfolio](https://lakshyavarshney.vercel.app) | [GitHub](https://github.com/lakshyaV-rshney) | [LinkedIn](https://www.linkedin.com/in/-lakshya-varshney/) | [Android APK](https://lakshyav-rshney.github.io/aakh/downloads/Aakh.apk)

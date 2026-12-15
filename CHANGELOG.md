# Changelog

All notable changes to Aakh are documented in this file.

## v1.5.0
- **Android WebAPK Package (`docs/downloads/Aakh.apk`):** Added the Chrome-generated, APK v2-signed WebAPK (`183 KB`) created from Aakh's PWA manifest, served directly via GitHub Pages and linked in the dashboard footer and README.
- **Resilient Hacker News & Seasonal Date Automation:** Replaced timed-out `hnrss.org` calls in `scripts/fetch_hackernews_rss.py` with a 3-stage pipeline (Algolia HN API, Official HN Firebase API, and RSS fallback). Updated `scripts/fetch_competitions.py` to parse `www.mlh.com` Inertia JSON and resolve active MLH season years automatically from current UTC month and year (`mlh_year: auto`), and fixed competition closing-date range parsing in `scripts/build_dashboard_data.py`.

## v1.4.0
- **Studio Gemini TTS & -14 LUFS Mastering:** Upgraded `scripts/generate_audio.py` to synthesize morning briefings via Gemini TTS (`google-genai`, `v1beta`) with multi-project API key rotation, automatic TTS model discovery fallback, `-14 LUFS` broadcast loudness normalization (`ffmpeg`, 48 kHz stereo 192 kbps MP3), and resilient non-fatal `edge-tts` fallback.
- **Icons, PWA & Automated SEO:** Added geometric brand SVG/ICO/PNG icons (`favicon.svg`, `favicon.ico`, `apple-touch-icon.png`, `icon-192.png`, `icon-512.png`), `site.webmanifest`, accessible header/section/footer inline SVGs, rich OpenGraph/Twitter/`WebApplication` JSON-LD metadata, and automatic daily `<lastmod>` updates in `docs/sitemap.xml` via `scripts/build_dashboard_data.py`.

## v1.3.3
- **Zero-Maintenance AI:** Engineered dynamic Groq API model selection. The pipeline queries Groq's available models list at runtime and migrates automatically when configured LLMs deprecate.

## v1.3.2
- **API Resilience:** Wrapped Groq LLM API calls in an exception handler to prevent pipeline crashes when external models deprecate or return 404s, falling back to local static JSON injection.
- **Model Migration:** Updated default LLM to `llama-3.1-70b-versatile` after Qwen deprecation.

## v1.3.1
- **UI Polish:** Replaced dynamically loaded Lucide icons in the footer with embedded inline SVGs and added developer attribution links.

## v1.3.0
- **Speed Optimization:** Migrated Python scrapers to run concurrently in GitHub Actions with `pip` caching, reducing execution time from ~65s to ~30s.
- **Strategic Cron Timing:** Shifted GitHub Actions cron to `00:10 UTC` to avoid midnight runner contention.
- **Resilience:** Built a fault-tolerant JSON loader in `build_dashboard_data.py` to recover from corrupt JSON files, and fixed dynamic path routing for `edge-tts`.

## v1.2.1
- **Data Pipeline:** Migrated Bug Bounty scraping to `arkadiyt/bounty-targets-data`, tracking 600+ active programs across HackerOne, Bugcrowd, and Intigriti.
- **AI Stability:** Added local-data fallback in `rank_hot_topics.py` so the dashboard always populates 8 hot picks.

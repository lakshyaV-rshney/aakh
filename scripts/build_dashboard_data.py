"""
build_dashboard_data.py — merges all data into docs/data/data.json for the frontend.
Maintains 7-day rolling history for weekly digest.
"""

import json, os, re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

OUTPUT_PATH  = "docs/data/data.json"
HISTORY_PATH = "data/data_history.json"
SITEMAP_PATH = "docs/sitemap.xml"


def load(path, key, default=None):
    p = Path(path)
    if not p.exists():
        print(f"  missing: {path}")
        return default if default is not None else []
    try:
        return json.loads(p.read_text()).get(key, default if default is not None else [])
    except json.JSONDecodeError:
        print(f"  warning: {path} is corrupted. Using default.")
        return default if default is not None else []


def update_history(repos):
    path = Path(HISTORY_PATH)
    history = {"days": []}
    if path.exists():
        try:
            history = json.loads(path.read_text())
        except json.JSONDecodeError:
            print("  warning: data_history.json is corrupted (e.g. merge conflicts). Resetting history.")
            history = {"days": []}
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    days  = [d for d in history["days"] if d["date"] != today]
    days.append({"date": today, "repo_names": [r["name"] for r in repos]})
    history["days"] = sorted(days, key=lambda d: d["date"])[-7:]
    with open(HISTORY_PATH, "w") as f:
        json.dump(history, f, indent=2)
    counts = Counter(n for d in history["days"] for n in d["repo_names"])
    return {n for n, c in counts.items() if c >= 2}


def _parse_deadline(raw: str, fallback_year: int):
    """Extract closing date from single dates or ranges like 'Dec 02 - 14, 2026'."""
    from dateutil import parser as dp

    text = (raw or "").strip()
    if not text or text.lower() == "see link":
        return None
    # Normalize same-month day ranges ('Dec 02 - 14, 2026' -> 'Dec 14, 2026')
    text = re.sub(
        r"\b([A-Za-z]{3,9})\s+\d{1,2}\s*[-–]\s*(\d{1,2})(?:,\s*(\d{4}))?",
        lambda m: f"{m.group(1)} {m.group(2)}, {m.group(3) or fallback_year}",
        text,
    )
    # For cross-month ranges ('Nov 19 - Dec 14, 2026'), take the closing right side
    if " - " in text or " – " in text:
        text = re.split(r"\s[-–]\s", text)[-1].strip()
    dt = dp.parse(text, default=datetime(fallback_year, 1, 1, tzinfo=timezone.utc))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def tag_competitions(competitions):
    today = datetime.now(timezone.utc)
    for comp in competitions:
        comp["closing_soon"] = False
        try:
            dt = _parse_deadline(comp.get("deadline", ""), today.year)
            if dt is None:
                continue
            days = (dt.date() - today.date()).days
            comp["closing_soon"] = 0 <= days <= 7
            comp["days_left"]    = days
        except Exception:
            pass
    # Keep upcoming/undated competitions ahead of already-closed ones
    competitions.sort(key=lambda c: (c.get("days_left", 9999) < 0, c.get("days_left", 9999)))


def main():
    repos        = load("data/repos.json",        "repos")
    competitions = load("data/competitions.json",  "competitions")
    stories      = load("data/hn.json",            "stories")
    hot_topics   = load("data/hot_topics.json",    "hot_topics")
    word_of_day  = load("data/word_of_day.json",   "word_of_day", {})
    bug_bounties = load("data/bug_bounties.json",  "bug_bounties")

    os.makedirs("data", exist_ok=True)
    os.makedirs("docs/data", exist_ok=True)
    trending = update_history(repos)
    for r in repos:
        r["trending_multiday"] = r["name"] in trending

    tag_competitions(competitions)

    now = datetime.now(timezone.utc)
    quarter = (now.month - 1) // 3 + 1
    mlh_season_year = now.year + 1 if now.month >= 7 else now.year

    data = {
        "generated_at": now.isoformat(),
        "date_label":   now.strftime("%A, %d %B %Y"),
        "calendar": {
            "year": now.year,
            "month": now.month,
            "quarter": f"Q{quarter}",
            "mlh_season_year": mlh_season_year,
        },
        "word_of_day":  word_of_day,
        "hot_topics":   hot_topics,
        "repos":        repos[:20],
        "competitions": competitions[:8],
        "bug_bounties": bug_bounties[:10],
        "hn_stories":   stories[:8],
    }

    with open(OUTPUT_PATH, "w") as f:
        json.dump(data, f, indent=2)

    today_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    sitemap_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        '  <url>\n'
        '    <loc>https://lakshyav-rshney.github.io/aakh/</loc>\n'
        f'    <lastmod>{today_iso}</lastmod>\n'
        '    <changefreq>daily</changefreq>\n'
        '    <priority>1.0</priority>\n'
        '  </url>\n'
        '</urlset>\n'
    )
    Path(SITEMAP_PATH).write_text(sitemap_xml, encoding="utf-8")

    print(f"Done: repos={len(data['repos'])} comps={len(data['competitions'])} bounties={len(data['bug_bounties'])} hn={len(data['hn_stories'])}")


if __name__ == "__main__":
    main()

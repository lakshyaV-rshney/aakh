"""
fetch_hackernews_rss.py
Pulls top Hacker News stories using resilient multi-endpoint ingestion:
  1. Algolia HN API (front_page + popular recent stories)
  2. Official Hacker News Firebase API (topstories.json)
  3. Configured RSS fallback (hnrss.org via requests + feedparser)
Writes -> data/hn.json
"""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import feedparser
import requests
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config" / "sources.yaml"
OUTPUT_PATH = PROJECT_ROOT / "data" / "hn.json"

DEFAULT_ALGOLIA_FRONT = "https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=100"
DEFAULT_ALGOLIA_RECENT = "https://hn.algolia.com/api/v1/search_by_date?tags=story&numericFilters=points>=50&hitsPerPage=100"
DEFAULT_FIREBASE_TOP = "https://hacker-news.firebaseio.com/v0/topstories.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; AakhBot/1.4; +https://github.com/lakshyaV-rshney/aakh)"}


def fetch_from_algolia(front_url: str, limit: int) -> list[dict]:
    """Fetch front-page and high-signal HN stories from Algolia HN Search API."""
    stories: list[dict] = []
    seen: set[str] = set()
    urls = [front_url]
    if "front_page" in front_url:
        urls.append(DEFAULT_ALGOLIA_RECENT)

    for api_url in urls:
        resp = requests.get(api_url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        for hit in resp.json().get("hits", []):
            obj_id = str(hit.get("objectID") or "")
            title = (hit.get("title") or "").strip()
            if not title or obj_id in seen:
                continue
            seen.add(obj_id)
            link = (hit.get("url") or "").strip() or f"https://news.ycombinator.com/item?id={obj_id}"
            summary = (hit.get("story_text") or "").strip()
            stories.append({
                "title": title,
                "url": link,
                "summary": summary[:300] if summary else "",
                "published": hit.get("created_at") or "",
                "source": "Hacker News",
            })
            if len(stories) >= limit:
                return stories
    return stories


def fetch_from_firebase(top_url: str, limit: int) -> list[dict]:
    """Fetch top stories from the official Hacker News Firebase API."""
    resp = requests.get(top_url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    ids = resp.json()[: min(limit, 60)]

    def _get_item(item_id: int) -> dict | None:
        try:
            r = requests.get(
                f"https://hacker-news.firebaseio.com/v0/item/{item_id}.json",
                headers=HEADERS,
                timeout=10,
            )
            r.raise_for_status()
            it = r.json()
            if not it or it.get("type") != "story" or not it.get("title"):
                return None
            ts = it.get("time")
            pub = datetime.fromtimestamp(ts, tz=timezone.utc).isoformat() if ts else ""
            return {
                "title": it["title"].strip(),
                "url": (it.get("url") or "").strip() or f"https://news.ycombinator.com/item?id={item_id}",
                "summary": (it.get("text") or "")[:300],
                "published": pub,
                "source": "Hacker News",
            }
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = [item for item in pool.map(_get_item, ids) if item]
    return results


def fetch_from_rss(rss_url: str, limit: int) -> list[dict]:
    """Fetch RSS via requests with explicit timeout + User-Agent before parsing."""
    resp = requests.get(rss_url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    feed = feedparser.parse(resp.content)
    stories: list[dict] = []
    for entry in feed.entries[:limit]:
        title = (entry.get("title") or "").strip()
        if not title:
            continue
        stories.append({
            "title": title,
            "url": entry.get("link", ""),
            "summary": (entry.get("summary") or "")[:300],
            "published": entry.get("published", ""),
            "source": "Hacker News",
        })
    return stories


def filter_stories(raw_stories: list[dict], keywords: list[str]) -> list[dict]:
    """Filter stories by configured keywords, backfilling if matches are sparse."""
    if not keywords:
        return raw_stories
    matched = [
        s for s in raw_stories
        if any(kw in (s.get("title", "") + " " + s.get("summary", "")).lower() for kw in keywords)
    ]
    if len(matched) >= 5:
        return matched
    seen_urls = {s["url"] for s in matched}
    for s in raw_stories:
        if s["url"] not in seen_urls:
            matched.append(s)
            seen_urls.add(s["url"])
        if len(matched) >= min(10, len(raw_stories)):
            break
    return matched


def main() -> None:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        config = yaml.safe_load(f)["hackernews"]

    algolia_url = config.get("api_url", DEFAULT_ALGOLIA_FRONT)
    firebase_url = config.get("firebase_url", DEFAULT_FIREBASE_TOP)
    rss_url = config.get("rss_url", "https://hnrss.org/frontpage?count=100")
    limit = int(config.get("limit", 100))
    keywords = [kw.lower() for kw in config.get("keywords", [])]

    raw_stories: list[dict] = []
    for label, fn in [
        ("Algolia HN API", lambda: fetch_from_algolia(algolia_url, limit)),
        ("Official HN Firebase API", lambda: fetch_from_firebase(firebase_url, limit)),
        ("HN RSS fallback", lambda: fetch_from_rss(rss_url, limit)),
    ]:
        try:
            print(f"  fetching HN via {label}...")
            raw_stories = fn()
            if raw_stories:
                print(f"  ok {label}: {len(raw_stories)} raw stories")
                break
            print(f"  ! {label} returned 0 stories; trying next endpoint...")
        except Exception as exc:
            print(f"  ! {label} failed ({exc}); trying next endpoint...")

    stories = filter_stories(raw_stories, keywords)

    os.makedirs(OUTPUT_PATH.parent, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump({
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "stories": stories,
        }, f, indent=2)

    print(f"Done: Saved {len(stories)} HN stories to {OUTPUT_PATH.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()

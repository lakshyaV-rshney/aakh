"""
fetch_competitions.py
Uses Devpost JSON API + Devfolio JSON API + MLH (Inertia JSON / HTML fallback).
Automatically resolves MLH season year from the current UTC month and year.
"""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup
import requests
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config" / "sources.yaml"
OUTPUT_PATH = PROJECT_ROOT / "data" / "competitions.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
}


def resolve_mlh_season(sources: list, now: datetime) -> tuple[int, str]:
    """Compute active MLH season year and calendar quarter dynamically from UTC date."""
    quarter = (now.month - 1) // 3 + 1
    quarter_label = f"Q{quarter} {now.year}"
    mlh_cfg = next((s for s in sources if s.get("name") == "MLH" or "mlh_year" in s), {})
    raw_year = mlh_cfg.get("mlh_year", "auto")
    rollover_month = int(mlh_cfg.get("rollover_month", 7))

    if isinstance(raw_year, int) and raw_year > 0:
        return raw_year, quarter_label
    if isinstance(raw_year, str) and raw_year.strip().isdigit():
        return int(raw_year.strip()), quarter_label

    # MLH seasons run mid-year to mid-year (e.g., Jul–Dec 2026 = 2027 Season)
    season_year = now.year + 1 if now.month >= rollover_month else now.year
    return season_year, quarter_label


def fetch_devpost() -> list:
    results = []
    try:
        r = requests.get(
            "https://devpost.com/api/hackathons",
            headers=HEADERS,
            params={"status[]": "open", "order_by": "deadline", "per_page": 10},
            timeout=20,
        )
        r.raise_for_status()
        for h in r.json().get("hackathons", []):
            prize_raw = str(h.get("prize_amount", ""))
            prize_clean = ""
            if prize_raw and prize_raw != "None":
                prize_clean = BeautifulSoup(prize_raw, "html.parser").get_text()

            results.append({
                "title":    h.get("title", ""),
                "url":      h.get("url", ""),
                "deadline": h.get("submission_period_dates", "See link"),
                "prize":    prize_clean if prize_clean else None,
                "source":   "Devpost",
            })
        print(f"  Devpost: {len(results)}")
    except Exception as e:
        print(f"  x Devpost: {e}")
    return results


def fetch_devfolio() -> list:
    results = []
    try:
        r = requests.get(
            "https://api.devfolio.co/api/hackathons",
            headers=HEADERS,
            params={"page": 1, "per_page": 10},
            timeout=20,
        )
        r.raise_for_status()
        data = r.json()
        items = data if isinstance(data, list) else data.get("results", [])
        for h in items[:10]:
            ends = h.get("ends_at") or h.get("submission_deadline") or "See link"
            if "T" in str(ends):
                try:
                    ends = datetime.fromisoformat(
                        ends.replace("Z", "+00:00")
                    ).strftime("%b %d, %Y")
                except Exception:
                    pass
            results.append({
                "title":    h.get("name", h.get("title", "")),
                "url":      f"https://devfolio.co/hackathons/{h.get('slug','')}",
                "deadline": ends,
                "source":   "Devfolio",
            })
        print(f"  Devfolio: {len(results)}")
    except Exception as e:
        print(f"  x Devfolio: {e}")
    return results


def _parse_mlh_events_from_page(html: str) -> list:
    soup = BeautifulSoup(html, "html.parser")
    results = []

    # 1. Modern MLH Inertia JSON payload (<script data-page="app" type="application/json">)
    app_script = soup.find("script", attrs={"data-page": "app"})
    if app_script and app_script.string:
        try:
            payload = json.loads(app_script.string)
            upcoming = payload.get("props", {}).get("upcomingEvents", [])
            for ev in upcoming[:10]:
                name = (ev.get("name") or "").strip()
                if not name:
                    continue
                href = (ev.get("websiteUrl") or ev.get("url") or "#").strip()
                if href.startswith("/"):
                    href = "https://www.mlh.com" + href
                ends_raw = ev.get("endsAt") or ev.get("startsAt") or ""
                deadline = ev.get("dateRange") or "See link"
                if ends_raw:
                    try:
                        deadline = datetime.fromisoformat(
                            ends_raw.replace("Z", "+00:00")
                        ).strftime("%b %d, %Y")
                    except Exception:
                        pass
                results.append({
                    "title":    name,
                    "url":      href,
                    "deadline": deadline,
                    "source":   "MLH",
                })
            if results:
                return results
        except Exception:
            pass

    # 2. Legacy HTML selector fallback
    for event in soup.select(".event, div.feature.event")[:10]:
        title = event.select_one("h3.event-name, h3, h2")
        link  = event.select_one("a[href]")
        date  = event.select_one("p.event-date, [class*='date'], time")
        if not title:
            continue
        href = link["href"] if link else "#"
        if href.startswith("/"):
            href = "https://www.mlh.com" + href
        results.append({
            "title":    title.get_text(strip=True),
            "url":      href,
            "deadline": date.get_text(strip=True) if date else "See link",
            "source":   "MLH",
        })
    return results


def fetch_mlh(year: int) -> list:
    candidate_years = [year, year + 1, year - 1]
    for yr in candidate_years:
        try:
            r = requests.get(
                f"https://www.mlh.com/seasons/{yr}/events",
                headers={**HEADERS, "Accept": "text/html"},
                timeout=20,
            )
            r.raise_for_status()
            events = _parse_mlh_events_from_page(r.text)
            if events:
                print(f"  MLH ({yr} season): {len(events)}")
                return events
        except Exception as e:
            print(f"  x MLH ({yr}): {e}")
    print("  MLH: 0")
    return []


def main():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    sources = cfg["competitions"]["sources"]
    now = datetime.now(timezone.utc)
    mlh_year, quarter_label = resolve_mlh_season(sources, now)
    print(f"  calendar: {quarter_label} -> MLH season {mlh_year}")

    all_comps = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [
            pool.submit(fetch_devpost),
            pool.submit(fetch_devfolio),
            pool.submit(fetch_mlh, mlh_year),
        ]
        for fut in futures:
            all_comps.extend(fut.result())

    seen, unique = set(), []
    for c in all_comps:
        k = c["title"].lower().strip()
        if k and k not in seen:
            seen.add(k); unique.append(c)

    os.makedirs(OUTPUT_PATH.parent, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump({
            "fetched_at": now.isoformat(),
            "mlh_season_year": mlh_year,
            "season_quarter": quarter_label,
            "competitions": unique,
        }, f, indent=2)
    print(f"Done: {len(unique)} competitions")


if __name__ == "__main__":
    main()

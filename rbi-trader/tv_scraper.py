"""
RBI Trader - TradingView Script Scraper
Scrapes editors' picks metadata from TradingView
"""
import sys, os
os.environ["PYTHONIOENCODING"] = "utf-8"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json
import re
import requests
from datetime import datetime

CACHE_FILE = "tv_editors_picks.json"
CACHE_MAX_AGE = 3600  # 1 hour

def scrape_editors_picks():
    """Scrape TradingView editors' picks page for script metadata."""
    url = "https://www.tradingview.com/scripts/editors-picks/"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "en-US,en;q=0.9",
    }

    try:
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        html = resp.text
    except Exception as e:
        return {"error": str(e), "scripts": []}

    scripts = []

    # Extract script cards - TradingView uses data attributes and specific class patterns
    # Pattern for script titles and links
    title_pattern = re.compile(
        r'<a[^>]*href="(/script/[^"]+)"[^>]*>([^<]+)</a>', re.IGNORECASE
    )
    author_pattern = re.compile(
        r'<a[^>]*href="/u/([^"]+)"[^>]*class="[^"]*tv-widget-idea__author[^"]*"', re.IGNORECASE
    )

    # Simpler: extract all script links
    for match in title_pattern.finditer(html):
        link, title = match.groups()
        scripts.append({
            "title": title.strip(),
            "url": f"https://www.tradingview.com{link}",
            "author": "",
            "description": "",
            "likes": 0,
        })

    # Try JSON-LD or embedded data
    json_pattern = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.DOTALL)
    for match in json_pattern.finditer(html):
        try:
            data = json.loads(match.group(1))
            if isinstance(data, list):
                for item in data:
                    if item.get("@type") == "Article":
                        scripts.append({
                            "title": item.get("headline", ""),
                            "url": item.get("url", ""),
                            "author": item.get("author", {}).get("name", ""),
                            "description": item.get("description", "")[:200],
                            "likes": 0,
                        })
        except json.JSONDecodeError:
            pass

    # Deduplicate by URL
    seen = set()
    unique = []
    for s in scripts:
        if s["url"] not in seen and s["title"]:
            seen.add(s["url"])
            unique.append(s)

    result = {
        "scraped_at": datetime.utcnow().isoformat(),
        "count": len(unique),
        "scripts": unique[:50],  # Cap at 50
    }

    # Cache
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    return result


def get_editors_picks(force_refresh=False):
    """Get editors picks, using cache if fresh."""
    if not force_refresh and os.path.exists(CACHE_FILE):
        age = os.time() - os.path.getmtime(CACHE_FILE) if hasattr(os, 'time') else CACHE_MAX_AGE + 1
        try:
            mtime = os.path.getmtime(CACHE_FILE)
            import time as _time
            age = _time.time() - mtime
        except:
            age = CACHE_MAX_AGE + 1

        if age < CACHE_MAX_AGE:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)

    return scrape_editors_picks()


if __name__ == "__main__":
    result = scrape_editors_picks()
    print(f"Found {result['count']} scripts")
    for s in result["scripts"][:10]:
        print(f"  - {s['title']} ({s['url']})")

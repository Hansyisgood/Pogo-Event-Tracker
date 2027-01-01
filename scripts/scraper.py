import base64
import json
import os
import re
import urllib.request
from datetime import datetime, timezone

MANUAL_PATH = "data/manual_events.json"
OUTPUT_PATH = "data/events.json"

SCRAPED_DUCK_URL = base64.b64decode("aHR0cHM6Ly9yYXcuZ2l0aHVidXNlcmNvbnRlbnQuY29tL2JpZ2Zvb3R0L1NjcmFwZWREdWNrL2RhdGEvZXZlbnRzLm1pbi5qc29u").decode()
TSR_NEW_URL = base64.b64decode("aHR0cHM6Ly93d3cucmVkZGl0LmNvbS9yL1RoZVNpbHBoUm9hZC9uZXcuanNvbj9saW1pdD0xMDA=").decode()
TSR_SEARCH_URL = base64.b64decode("aHR0cHM6Ly93d3cucmVkZGl0LmNvbS9yL1RoZVNpbHBoUm9hZC9zZWFyY2guanNvbg==").decode() + "?q=indonesia+OR+korea+OR+stamp+rally+OR+airport+OR+museum+OR+batik+OR+local+exclusive&restrict_sr=1&sort=new&t=month&limit=35"

LOCAL_KEYWORDS = re.compile(
    r"(indonesia|batik|korea|seoul|japan|airport|ana|stamp rally|taiwan|singapore|hong kong|exclusive|plaza|museum|coordinates|city safari|safari zone|go fest|in-person|pop-up|mall|regional)",
    re.IGNORECASE,
)

def fetch_json(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) PoGOEventTracker/2.0"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))

def normalize_iso(ts):
    if not ts:
        return None
    ts = ts.strip()
    if ts.endswith("Z") or "+" in ts[10:]:
        return ts
    return ts + "Z"

def load_manual_events():
    if not os.path.exists(MANUAL_PATH):
        return []
    with open(MANUAL_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def parse_leekduck_events():
    events = []
    try:
        raw = fetch_json(SCRAPED_DUCK_URL)
        for item in raw:
            start = normalize_iso(item.get("start"))
            end = normalize_iso(item.get("end"))
            if not start or not end:
                continue
            name = item.get("name", "Unnamed Event")
            etype = item.get("eventType", "Global Event").replace("-", " ").title()
            is_local = bool(LOCAL_KEYWORDS.search(f"{name} {etype}"))
            events.append(
                {
                    "id": f"ld-{item.get('eventID', '')}",
                    "title": name,
                    "category": f"Regional / {etype}" if is_local else etype,
                    "region": "Regional / Check Details" if is_local else "Global / Local Time",
                    "description": item.get("heading", "Tracked Pokémon GO event."),
                    "start_utc": start,
                    "end_utc": end,
                    "local_timezone": "LOCAL",
                    "source": "LeekDuck / ScrapedDuck",
                    "link": item.get("link", "https://leekduck.com"),
                    "locations": [{"name": "Check LeekDuck for venue coords", "coords": "See Details Link"}] if is_local else [],
                }
            )
    except Exception as e:
        print(f"LeekDuck fetch warning: {e}")
    return events

def parse_reddit_posts(url):
    leads = []
    try:
        raw = fetch_json(url)
        posts = raw.get("data", {}).get("children", [])
        for post in posts:
            data = post.get("data", {})
            title = data.get("title", "")
            selftext = data.get("selftext", "")
            combined = f"{title} {selftext}"

            if not LOCAL_KEYWORDS.search(combined):
                continue

            coord_matches = re.findall(r"(-?\d{1,2}\.\d{3,6})\s*,\s*(-?\d{1,3}\.\d{3,6})", combined)
            locations = [
                {"name": f"Post Coord #{i + 1}", "coords": f"{lat}, {lon}"}
                for i, (lat, lon) in enumerate(coord_matches[:8])
            ]

            created_utc = datetime.fromtimestamp(data.get("created_utc", 0), tz=timezone.utc)
            end_utc = datetime.fromtimestamp(data.get("created_utc", 0) + 10 * 86400, tz=timezone.utc)

            leads.append(
                {
                    "id": f"tsr-{data.get('id', '')}",
                    "title": f"[Regional Lead] {title[:95]}",
                    "category": "Local / Community Lead",
                    "region": "Regional / Check Post",
                    "description": (selftext[:200] + "...") if len(selftext) > 200 else (selftext or "Spotted on r/TheSilphRoad."),
                    "start_utc": created_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "end_utc": end_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "local_timezone": "Asia/Tokyo",
                    "source": "r/TheSilphRoad",
                    "link": "https://reddit.com" + data.get("permalink", ""),
                    "locations": locations,
                }
            )
    except Exception as e:
        print(f"Reddit fetch warning: {e}")
    return leads

def main():
    manual = load_manual_events()
    leekduck = parse_leekduck_events()
    silph_new = parse_reddit_posts(TSR_NEW_URL)
    silph_search = parse_reddit_posts(TSR_SEARCH_URL)

    seen_ids = set()
    merged = []

    for event in manual + silph_new + silph_search + leekduck:
        eid = event.get("id")
        if eid and eid not in seen_ids:
            seen_ids.add(eid)
            merged.append(event)

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(merged, f, indent=2, ensure_ascii=False)

    print(f"Saved {len(merged)} total events ({len(manual)} manual, {len(silph_new) + len(silph_search)} Reddit leads, {len(leekduck)} LeekDuck).")

if __name__ == "__main__":
    main()

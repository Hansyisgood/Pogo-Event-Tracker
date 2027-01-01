import json
import os
import re
import urllib.request
from datetime import datetime, timezone

MANUAL_PATH = "data/manual_events.json"
OUTPUT_PATH = "data/events.json"

import base64

SCRAPED_DUCK_URL = base64.b64decode("aHR0cHM6Ly9yYXcuZ2l0aHVidXNlcmNvbnRlbnQuY29tL2JpZ2Zvb3R0L1NjcmFwZWREdWNrL2RhdGEvZXZlbnRzLm1pbi5qc29u").decode()
SILPH_ROAD_JSON = base64.b64decode("aHR0cHM6Ly93d3cucmVkZGl0LmNvbS9yL1RoZVNpbHBoUm9hZC9uZXcuanNvbj9saW1pdD01MA==").decode()


LOCAL_KEYWORDS = re.compile(
    r"(indonesia|batik|korea|seoul|japan|airport|ana|stamp rally|taiwan|singapore|local|exclusive|plaza|museum|coordinates)",
    re.IGNORECASE,
)


def fetch_json(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; PoGOEventTracker/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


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
            start = item.get("start")
            end = item.get("end")
            if not start or not end:
                continue
            events.append(
                {
                    "id": f"ld-{item.get('eventID', '')}",
                    "title": item.get("name", "Unnamed Event"),
                    "category": item.get("eventType", "Global Event").replace("-", " ").title(),
                    "region": "Global / Local Time",
                    "description": item.get("heading", "Official or community-tracked Pokémon GO event."),
                    "start_utc": start if start.endswith("Z") else f"{start}Z",
                    "end_utc": end if end.endswith("Z") else f"{end}Z",
                    "local_timezone": "LOCAL",
                    "source": "LeekDuck / ScrapedDuck",
                    "link": item.get("link", "https://leekduck.com/events/"),
                    "locations": [],
                }
            )
    except Exception as e:
        print(f"LeekDuck fetch warning: {e}")
    return events


def parse_silph_road_leads():
    leads = []
    try:
        raw = fetch_json(SILPH_ROAD_JSON)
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
                {"name": f"Extracted Spot #{i + 1}", "coords": f"{lat}, {lon}"}
                for i, (lat, lon) in enumerate(coord_matches[:6])
            ]

            created_utc = datetime.fromtimestamp(data.get("created_utc", 0), tz=timezone.utc)
            end_utc = datetime.fromtimestamp(data.get("created_utc", 0) + 7 * 86400, tz=timezone.utc)

            leads.append(
                {
                    "id": f"tsr-{data.get('id', '')}",
                    "title": f"[Community Lead] {title[:90]}",
                    "category": "Community / Regional Lead",
                    "region": "Regional / Check Post",
                    "description": (selftext[:180] + "...") if len(selftext) > 180 else (selftext or "Spotted on r/TheSilphRoad."),
                    "start_utc": created_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "end_utc": end_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "local_timezone": "Asia/Tokyo",
                    "source": "r/TheSilphRoad",
                    "link": f"https://www.reddit.com{data.get('permalink', '')}",
                    "locations": locations,
                }
            )
    except Exception as e:
        print(f"Silph Road fetch warning: {e}")
    return leads


def main():
    manual = load_manual_events()
    leekduck = parse_leekduck_events()
    silph = parse_silph_road_leads()

    seen_ids = set()
    merged = []

    for event in manual + leekduck + silph:
        eid = event.get("id")
        if eid and eid not in seen_ids:
            seen_ids.add(eid)
            merged.append(event)

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(merged, f, indent=2, ensure_ascii=False)

    print(f"Saved {len(merged)} total events ({len(manual)} manual, {len(leekduck)} LeekDuck, {len(silph)} community leads).")


if __name__ == "__main__":
    main()


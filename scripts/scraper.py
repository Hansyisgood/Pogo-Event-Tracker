import base64
import json
import os
import re
import urllib.request
from datetime import datetime, timezone

MANUAL_PATH = "data/manual_events.json"
OUTPUT_PATH = "data/events.json"

SCRAPED_DUCK_URL = base64.b64decode("aHR0cHM6Ly9yYXcuZ2l0aHVidXNlcmNvbnRlbnQuY29tL2JpZ2Zvb3R0L1NjcmFwZWREdWNrL2RhdGEvZXZlbnRzLm1pbi5qc29u").decode()
POGO_NEWS_FEEDS = [
    ("Global", "UTC", base64.b64decode("aHR0cHM6Ly9wb2tlbW9uZ29saXZlLmNvbS9uZXdz").decode()),
    ("Japan", "Asia/Tokyo", base64.b64decode("aHR0cHM6Ly9wb2tlbW9uZ29saXZlLmNvbS9qYS9uZXdz").decode()),
    ("South Korea", "Asia/Seoul", base64.b64decode("aHR0cHM6Ly9wb2tlbW9uZ29saXZlLmNvbS9rby9uZXdz").decode()),
    ("Indonesia", "Asia/Jakarta", base64.b64decode("aHR0cHM6Ly9wb2tlbW9uZ29saXZlLmNvbS9pZC9uZXdz").decode()),
]

LOCAL_KEYWORDS = re.compile(
    r"(indonesia|batik|korea|seoul|gwangju|japan|airport|ana|stamp|rally|taiwan|singapore|hong kong|exclusive|plaza|museum|safari|fest|in-person|pop-up|mall|regional|manila|スタンプ|박물관|바틱)",
    re.IGNORECASE,
)

def fetch_text(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="ignore")

def normalize_iso(ts):
    if not ts:
        return None
    ts = ts.strip()
    return ts if (ts.endswith("Z") or "+" in ts[10:]) else ts + "Z"

def load_manual_events():
    if not os.path.exists(MANUAL_PATH):
        return []
    with open(MANUAL_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def parse_leekduck_events():
    events = []
    try:
        raw = json.loads(fetch_text(SCRAPED_DUCK_URL))
        for item in raw:
            start = normalize_iso(item.get("start"))
            end = normalize_iso(item.get("end"))
            if not start or not end:
                continue
            name = item.get("name", "Unnamed Event")
            etype = item.get("eventType", "Global Event").replace("-", " ").title()
            is_local = bool(LOCAL_KEYWORDS.search(f"{name} {etype}"))
            events.append({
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
                "locations": [{"name": "Check LeekDuck for venue details", "coords": "See Details Link"}] if is_local else [],
            })
    except Exception as e:
        print(f"LeekDuck fetch warning: {e}")
    return events

def parse_pogo_official_news():
    leads = []
    now_utc = datetime.now(timezone.utc)
    end_utc = datetime.fromtimestamp(now_utc.timestamp() + 14 * 86400, tz=timezone.utc)

    for region_name, tz_name, url in POGO_NEWS_FEEDS:
        try:
            html = fetch_text(url)
            links = re.findall(r'href="(/(?:[a-z]{2}(?:-[A-Za-z]+)?/)?news/[^"]+)"', html)
            seen_paths = set()
            for path in links:
                if path in seen_paths:
                    continue
                seen_paths.add(path)
                slug = path.rstrip("/").split("/")[-1]
                title_guess = slug.replace("-", " ").title()

                if region_name == "Global" and not LOCAL_KEYWORDS.search(title_guess):
                    continue

                leads.append({
                    "id": f"pogo-{region_name.lower()[:2]}-{slug[:36]}",
                    "title": f"[{region_name} News] {title_guess}",
                    "category": "Official Regional News" if region_name != "Global" else "Official Local / Live Event",
                    "region": region_name,
                    "description": f"Official Pokémon GO Live ({region_name}) news post. Click Details to check exact venue dates/coords.",
                    "start_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "end_utc": end_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "local_timezone": tz_name,
                    "source": "PokemonGOLive.com",
                    "link": "https://pokemongolive.com" + path,
                    "locations": [{"name": f"{region_name} Official Post", "coords": "Check Details Link"}],
                })
        except Exception as e:
            print(f"PoGO News ({region_name}) warning: {e}")
    return leads[:25]

def main():
    manual = load_manual_events()
    pogo_news = parse_pogo_official_news()
    leekduck = parse_leekduck_events()

    seen_ids = set()
    merged = []
    for event in manual + pogo_news + leekduck:
        eid = event.get("id")
        if eid and eid not in seen_ids:
            seen_ids.add(eid)
            merged.append(event)

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(merged, f, indent=2, ensure_ascii=False)

    print(f"Saved {len(merged)} total events ({len(manual)} manual, {len(pogo_news)} PoGO Live news, {len(leekduck)} LeekDuck).")

if __name__ == "__main__":
    main()


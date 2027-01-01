import base64
import json
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

MANUAL_PATH = "data/manual_events.json"
OUTPUT_PATH = "data/events.json"

SCRAPED_DUCK_URL = base64.b64decode("aHR0cHM6Ly9yYXcuZ2l0aHVidXNlcmNvbnRlbnQuY29tL2JpZ2Zvb3R0L1NjcmFwZWREdWNrL2RhdGEvZXZlbnRzLm1pbi5qc29u").decode()
NOMINATIM_URL = base64.b64decode("aHR0cHM6Ly9ub21pbmF0aW0ub3BlbnN0cmVldG1hcC5vcmcvc2VhcmNo").decode()
POGO_NEWS_FEEDS = [
    ("Global", "UTC", base64.b64decode("aHR0cHM6Ly9wb2tlbW9uZ29saXZlLmNvbS9uZXdz").decode()),
    ("Japan", "Asia/Tokyo", base64.b64decode("aHR0cHM6Ly9wb2tlbW9uZ29saXZlLmNvbS9qYS9uZXdz").decode()),
    ("South Korea", "Asia/Seoul", base64.b64decode("aHR0cHM6Ly9wb2tlbW9uZ29saXZlLmNvbS9rby9uZXdz").decode()),
    ("Indonesia", "Asia/Jakarta", base64.b64decode("aHR0cHM6Ly9wb2tlbW9uZ29saXZlLmNvbS9pZC9uZXdz").decode()),
]

LOCAL_KEYWORDS = re.compile(
    r"(indonesia|batik|korea|seoul|gwangju|japan|airport|ana|stamp|rally|taiwan|singapore|hong kong|exclusive|plaza|museum|safari|fest|in-person|pop-up|mall|regional|manila|スタンプ|博物館|空港|박물관|공항|바틱|인도네시아)",
    re.IGNORECASE,
)

COUNTRY_HINTS = re.compile(
    r"\b(Indonesia|Jakarta|Bali|Japan|Tokyo|Osaka|Sendai|Korea|Seoul|Gwangju|Busan|Taiwan|Taipei|Kaohsiung|Singapore|Hong Kong|Philippines|Manila|Thailand|Bangkok|Malaysia|Kuala Lumpur)\b",
    re.IGNORECASE,
)

VENUE_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9'&-]+(?:\s+[A-Z][A-Za-z0-9'&-]+){0,4}\s+(?:Museum|Mall|Airport|Plaza|Park|Center|Centre|Station|Arena|Stadium|University|Gardens|Tower))\b"
)

MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12
}

def fetch_text(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "PoGOEventTracker/4.2 (GitHubPages; contact: https://github.com)"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="ignore")

def geocode_venue(venue_name, geo_hint=""):
    try:
        query = urllib.parse.quote(f"{venue_name} {geo_hint}".strip())
        url = f"{NOMINATIM_URL}?q={query}&format=json&limit=1"
        data = json.loads(fetch_text(url))
        time.sleep(1.1)
        if data:
            return f"{round(float(data[0]['lat']), 4)}, {round(float(data[0]['lon']), 4)}"
    except Exception:
        pass
    return None

def extract_real_dates(text, slug):
    if re.search(r"202[0-6]", slug) and not re.search(r"202[7-8]", slug):
        expired = datetime(2026, 1, 1, tzinfo=timezone.utc)
        return expired, expired

    found_dates = []
    for m in re.finditer(r"\b([A-Za-z]{3,9})\s+(\d{1,2}),?\s+(202[6-8])\b", text):
        mon = MONTHS.get(m.group(1).lower())
        if mon:
            try:
                found_dates.append(datetime(int(m.group(3)), mon, int(m.group(2)), 23, 59, tzinfo=timezone.utc))
            except ValueError:
                pass
    for m in re.finditer(r"(202[6-8])[-/年년.\s]+(\d{1,2})[-/月월.\s]+(\d{1,2})", text):
        try:
            found_dates.append(datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), 23, 59, tzinfo=timezone.utc))
        except ValueError:
            pass

    if found_dates:
        found_dates.sort()
        return found_dates[0].replace(hour=0, minute=0), found_dates[-1]
    return None, None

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
                "is_regional": is_local,
                "source": "LeekDuck / ScrapedDuck",
                "link": item.get("link", "https://leekduck.com"),
                "locations": [],
            })
    except Exception as e:
        print(f"LeekDuck fetch warning: {e}")
    return events

def parse_pogo_official_news():
    leads = []
    now_utc = datetime.now(timezone.utc)

    for region_name, tz_name, url in POGO_NEWS_FEEDS:
        try:
            html = fetch_text(url)
            links = re.findall(r'href="(/(?:[a-z]{2}(?:-[A-Za-z]+)?/)?news/[^"]+)"', html)
            seen_paths = set()
            for path in links:
                if path in seen_paths or len(leads) >= 18:
                    continue
                seen_paths.add(path)
                slug = path.rstrip("/").split("/")[-1]
                title_guess = slug.replace("-", " ").title()

                full_url = "https://pokemongolive.com" + path
                try:
                    article_html = fetch_text(full_url)
                    clean_text = re.sub(r"<[^>]+>", " ", article_html)
                except Exception:
                    continue

                if not LOCAL_KEYWORDS.search(f"{slug} {clean_text[:2500]}"):
                    continue

                start_dt, end_dt = extract_real_dates(clean_text, slug)
                if end_dt and end_dt < now_utc:
                    continue

                if not start_dt:
                    start_dt = now_utc
                    end_dt = datetime.fromtimestamp(now_utc.timestamp() + 7 * 86400, tz=timezone.utc)

                country_match = COUNTRY_HINTS.search(f"{title_guess} {clean_text[:2500]}")
                geo_hint = country_match.group(1) if country_match else ("" if region_name == "Global" else region_name)

                locations = []
                venues = list(dict.fromkeys(VENUE_RE.findall(clean_text)))[:2]
                for v in venues:
                    coords = geocode_venue(v, geo_hint)
                    if coords:
                        locations.append({"name": v, "coords": coords})

                leads.append({
                    "id": f"pogo-{region_name.lower()[:2]}-{slug[:36]}",
                    "title": f"[{region_name} News] {title_guess}",
                    "category": "Official Regional News" if region_name != "Global" else "Official Local / Live Event",
                    "region": geo_hint or region_name,
                    "description": f"Official Pokémon GO Live ({geo_hint or region_name}) post. Click Details to verify exact hours.",
                    "start_utc": start_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "end_utc": end_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "local_timezone": tz_name,
                    "is_regional": True,
                    "source": "PokemonGOLive.com",
                    "link": full_url,
                    "locations": locations,
                })
        except Exception as e:
            print(f"PoGO News ({region_name}) warning: {e}")
    return leads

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

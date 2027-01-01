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
BASE_POGO = base64.b64decode("aHR0cHM6Ly9wb2tlbW9uZ29saXZlLmNvbQ==").decode()

POGO_NEWS_FEEDS = [
    ("Global", "UTC", "en", f"{BASE_POGO}/news?hl=en"),
    ("Japan", "Asia/Tokyo", "ja", f"{BASE_POGO}/ja/news?hl=ja"),
    ("South Korea", "Asia/Seoul", "ko", f"{BASE_POGO}/ko/news?hl=ko"),
    ("Indonesia", "Asia/Jakarta", "id", f"{BASE_POGO}/id/news?hl=id"),
    ("Taiwan / HK", "Asia/Taipei", "zh-Hant", f"{BASE_POGO}/zh-Hant/news?hl=zh-Hant"),
    ("LATAM / Spain", "America/Mexico_City", "es-MX", f"{BASE_POGO}/es-MX/news?hl=es-MX"),
    ("Brazil", "America/Sao_Paulo", "pt-BR", f"{BASE_POGO}/pt-BR/news?hl=pt-BR"),
    ("Germany / DACH", "Europe/Berlin", "de", f"{BASE_POGO}/de/news?hl=de"),
    ("France", "Europe/Paris", "fr", f"{BASE_POGO}/fr/news?hl=fr"),
    ("Italy", "Europe/Rome", "it", f"{BASE_POGO}/it/news?hl=it"),
    ("UK / Europe", "Europe/London", "en-GB", f"{BASE_POGO}/en-GB/news?hl=en-GB"),
]

LOCAL_KEYWORDS = re.compile(
    r"(indonesia|batik|korea|seoul|gwangju|japan|airport|ana|stamp|rally|taiwan|singapore|hong kong|exclusive|plaza|museum|safari|fest|in-person|pop-up|mall|regional|manila|brazil|sao paulo|mexico|london|paris|berlin|madrid|sydney|melbourne|new york|los angeles|san francisco|chicago|honolulu|スタンプ|博物館|空港|박물관|공항|바틱|인도네시아|印章|機場)",
    re.IGNORECASE,
)

COUNTRY_HINTS = re.compile(
    r"\b(Indonesia|Jakarta|Bali|Japan|Tokyo|Osaka|Sendai|Korea|Seoul|Gwangju|Busan|Taiwan|Taipei|Kaohsiung|Singapore|Hong Kong|Philippines|Manila|Thailand|Bangkok|Malaysia|Kuala Lumpur|Australia|Sydney|Melbourne|New Zealand|Auckland|United States|USA|New York|Los Angeles|San Francisco|Chicago|Seattle|Honolulu|Canada|Toronto|Vancouver|Mexico|Mexico City|Brazil|Sao Paulo|Rio de Janeiro|Argentina|Buenos Aires|Chile|Santiago|UK|United Kingdom|London|Manchester|France|Paris|Lyon|Germany|Berlin|Munich|Dortmund|Spain|Madrid|Barcelona|Seville|Italy|Milan|Rome)\b",
    re.IGNORECASE,
)

EN_VENUE_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9'&-]+(?:\s+[A-Z][A-Za-z0-9'&-]+){0,4}\s+(?:Museum|Mall|Airport|Plaza|Park|Center|Centre|Station|Arena|Stadium|University|Gardens|Tower|Pier|Square))\b"
)
CJK_VENUE_RE = re.compile(
    r"([\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]{2,12}(?:空港|博物館|美術館|公園|駅|공항|박물관|미술관|공원|역|機場|廣場))"
)
IATA_RE = re.compile(
    r"\b(HND|NRT|KIX|CTS|FUK|OKA|NGO|NTQ|ITM|SDJ|FSZ|ICN|GMP|PUS|CJU|TPE|TSA|KHH|HKG|CGK|DPS|SIN|MNL|BKK|KUL|SYD|MEL|AKL|JFK|LAX|SFO|ORD|SEA|HNL|YYZ|YVR|MEX|GRU|GIG|EZE|SCL|LHR|LGW|CDG|ORY|BER|FRA|MUC|MAD|BCN|MXP|FCO)\b"
)

MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12
}

def fetch_text(url, lang="en"):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept-Language": f"{lang},en;q=0.8",
        },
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

def extract_venues(clean_text):
    venues = []
    for v in EN_VENUE_RE.findall(clean_text):
        if v not in venues:
            venues.append(v)
    for v in CJK_VENUE_RE.findall(clean_text):
        if v not in venues:
            venues.append(v)
    for code in IATA_RE.findall(clean_text):
        label = f"{code} Airport"
        if not any(code in existing for existing in venues):
            venues.append(label)
    return venues[:8]
def extract_real_dates(text):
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

def load_json_file(path):
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []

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
    seen_slugs = set()

    for region_name, tz_name, lang_code, url in POGO_NEWS_FEEDS:
        try:
            html = fetch_text(url, lang_code)
            links = re.findall(r'href="(/(?:[a-z]{2}(?:-[A-Za-z]+)?/)?news/[^"?]+)', html)
            for path in links:
                if len(leads) >= 35:
                    break
                slug = path.rstrip("/").split("/")[-1]
                norm_slug = slug.lower()
                if norm_slug in seen_slugs:
                    continue

                title_guess = slug.replace("-", " ").title()
                full_url = f"{BASE_POGO}{path}?hl={lang_code}"
                try:
                    article_html = fetch_text(full_url, lang_code)
                    clean_text = re.sub(r"<[^>]+>", " ", article_html)
                except Exception:
                    continue

                if not LOCAL_KEYWORDS.search(f"{slug} {clean_text[:2500]}"):
                    continue

                start_dt, end_dt = extract_real_dates(clean_text)
                if end_dt and end_dt < now_utc:
                    continue

                if not start_dt:
                    start_dt = now_utc
                    end_dt = datetime.fromtimestamp(now_utc.timestamp() + 7 * 86400, tz=timezone.utc)

                seen_slugs.add(norm_slug)
                country_match = COUNTRY_HINTS.search(f"{title_guess} {clean_text[:2500]}")
                geo_hint = country_match.group(1) if country_match else ("" if region_name == "Global" else region_name)

                locations = []
                for v in extract_venues(clean_text):
                    coords = geocode_venue(v, geo_hint)
                    if coords:
                        locations.append({"name": v, "coords": coords})

                leads.append({
                    "id": f"pogo-{norm_slug[:40]}",
                    "title": f"[{geo_hint or region_name}] {title_guess}",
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
    now_utc = datetime.now(timezone.utc)
    manual = load_json_file(MANUAL_PATH)
    existing = load_json_file(OUTPUT_PATH)
    pogo_news = parse_pogo_official_news()
    leekduck = parse_leekduck_events()

    retained_regional = []
    for ev in existing:
        eid = ev.get("id", "")
        if eid.startswith("pogo-") and len(eid.split("-")) > 2 and eid.split("-")[1] not in ("gl", "ja", "ko", "id", "ta", "en", "es", "pt", "de", "fr", "it"):
            try:
                end_dt = datetime.fromisoformat(ev["end_utc"].replace("Z", "+00:00"))
                if end_dt > now_utc:
                    retained_regional.append(ev)
            except Exception:
                pass

    seen_ids = set()
    merged = []
    for event in manual + pogo_news + retained_regional + leekduck:
        eid = event.get("id")
        if eid and eid not in seen_ids:
            seen_ids.add(eid)
            merged.append(event)

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(merged, f, indent=2, ensure_ascii=False)

    print(f"Saved {len(merged)} total events ({len(manual)} manual, {len(pogo_news)} fresh news, {len(retained_regional)} retained, {len(leekduck)} LeekDuck).")

if __name__ == "__main__":
    main()

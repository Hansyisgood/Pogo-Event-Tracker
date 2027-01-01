def extract_real_dates(text, slug):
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

import json
import os
import re
from urllib.parse import urlparse
from datetime import date

RESEARCH_FILE = "research-results.json"
EVENTS_FILE = "events.json"


def load(path, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default


def save(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def slug(name):
    s = name.lower()
    for a, b in {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}.items():
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def convert(item):
    return {
        "id": slug(item["title"]),
        "cat": f"prio{item.get('priority', 3)}",
        "name": item["title"],
        "status": "open",
        "status_text": "Offen",
        "date_text": "",
        "event_date": None,
        "event_end": None,
        "deadline": item.get("deadline"),
        "deadline_text": "",
        "type": "",
        "genres": ["Rock", "Metal"],
        "place": "",
        "venue": "",
        "dist": None,
        "region": item.get("region", ""),
        "apply": "Bandbewerbung über Website",
        "apply_url": item["source"],
        "contact_email": "",
        "contact_name": "",
        "terms": "",
        "note": "Automatisch übernommen, bitte prüfen.",
        "source_url": item["source"],
        "last_checked": date.today().isoformat(),
        "confidence": "unchecked",
    }

NEWS_HOSTS = {"meinbezirk.at", "sueddeutsche.de", "vorsprung-online.de", "festivalplaner.de"}


def norm(url):
    u = urlparse((url or "").strip().lower())
    host = u.netloc.removeprefix("www.")
    if host in NEWS_HOSTS:
        return host + u.path.rstrip("/")
    return host
def main():
    research = load(RESEARCH_FILE, {"events": []})
    events_data = load(EVENTS_FILE, [])
    target = events_data["events"] if isinstance(events_data, dict) else events_data

        seen = set()
    cleaned = []
    for e in target:
        k = norm(e.get("source_url") or e.get("apply_url"))
        if k and k in seen:
            continue
        if k:
            seen.add(k)
        cleaned.append(e)
    target[:] = cleaned

    by_url = {}
    ids = set()
    for e in target:
        ids.add(e.get("id"))
        for key in ("source_url", "apply_url"):
            if e.get(key):
                by_url[norm(e[key])] = e

    added = updated = 0
    today = date.today().isoformat()
    for item in research.get("events", []):
        url = norm(item["source"])
        existing = by_url.get(url)
        if existing:
            if item.get("deadline") and existing.get("deadline") != item["deadline"]:
                existing["deadline"] = item["deadline"]
                updated += 1
            existing["last_checked"] = today
            continue
        if not item.get("approved"):
            continue
        if item.get("deadline") and item["deadline"] < today:
            continue
        new = convert(item)
        base, n = new["id"], 2
        while new["id"] in ids:
            new["id"] = f"{base}-{n}"
            n += 1
        ids.add(new["id"])
        target.append(new)
        by_url[url] = new
        added += 1

    save(EVENTS_FILE, events_data)
    print(f"{added} neu, {updated} Fristen aktualisiert")


if __name__ == "__main__":
    main()

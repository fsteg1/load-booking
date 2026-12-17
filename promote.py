import json
import os
import re

STOP = {"festival", "open", "air", "bandwettbewerb", "bewerbung", "band",
        "solo", "kulturfestival", "jugendfestival", "contest", "der", "die",
        "das", "und", "für", "in", "am", "im", "von", "rock", "sommer",
        "2026", "2027", "2028"}

def name_tokens(e):
    words = re.findall(r"[a-zäöüß]{4,}", (e.get("name") or "").lower())
    return {w for w in words if w not in STOP}

def score(e):
    s = 10 if e.get("confidence") == "verified" else 0
    s += sum(1 for k in ("event_date", "date_text", "place", "venue",
                         "type", "contact_email") if e.get(k))
    return s

def same_event(a, b):
    if a.get("cat") != b.get("cat"):
        return False
    if not (name_tokens(a) & name_tokens(b)):
        return False
    da, db = a.get("event_date"), b.get("event_date")
    return not (da and db and da[:4] != db[:4])

def dedupe(events):
    kept = []
    for e in sorted(events, key=score, reverse=True):
        if not any(same_event(e, k) for k in kept):
            kept.append(e)
    order = {id(e): i for i, e in enumerate(events)}
    return sorted(kept, key=lambda e: order[id(e)])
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

  
        by_url[url] = new
        added += 1

    before = len(target)
    target[:] = dedupe(target)
    removed = before - len(target)

    save(EVENTS_FILE, events_data)
    print(f"{added} neu, {updated} Fristen aktualisiert, {removed} Dubletten entfernt")
    save(EVENTS_FILE, events_data)
    print(f"{added} neu, {updated} Fristen aktualisiert")


if __name__ == "__main__":
    main()

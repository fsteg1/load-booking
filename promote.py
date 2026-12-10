import json
import os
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
        json.dump(data, f, ensure_ascii=False, indent=2)


def convert(item):
    return {
        "name": item["title"],
        "region": item.get("region"),
        "cat": f"prio{item.get('priority', 3)}",
        "deadline": item.get("deadline"),
        "link": item["source"],
        "notes": item.get("notes", ""),
    }


def main():
    research = load(RESEARCH_FILE, {"events": []})
    events_data = load(EVENTS_FILE, [])

    if isinstance(events_data, dict):
        target = events_data.setdefault("events", [])
    else:
        target = events_data

    known = {e.get("link") for e in target}
    added = 0
    for item in research.get("events", []):
        if not item.get("approved"):
            continue
        if item.get("deadline") and item["deadline"] < date.today().isoformat():
            continue
        if item["source"] in known:
            continue
        target.append(convert(item))
        known.add(item["source"])
        added += 1

    save(EVENTS_FILE, events_data)
    print(f"{added} Einträge übernommen")


if __name__ == "__main__":
    main()
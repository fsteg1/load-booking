import json
import os
from datetime import datetime, timezone
from urllib.request import urlopen, Request
from urllib.parse import urljoin
from html.parser import HTMLParser

DATA_FILE = "research-results.json"
SOURCES_FILE = "sources.json"

class LinkParser(HTMLParser):
    def __init__(self, base_url):
        super().__init__()
        self.base_url = base_url
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "a":
            return
        for name, value in attrs:
            if name.lower() == "href" and value:
                self.links.append(urljoin(self.base_url, value))

def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

def fetch(url):
    request = Request(url, headers={"User-Agent": "Bandbooking-Research/1.0"})
    with urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8", errors="ignore")

def is_relevant(link):
    text = link.lower()
    return any(word in text for word in [
        "bandcontest",
        "bandwettbewerb",
        "open-call",
        "opencall",
        "bewerbung",
        "festival",
        "metal",
        "rock"
    ])

def research_source(source):
    print(f"Checking: {source['name']}")
    try:
        html = fetch(source["url"])
    except Exception as error:
        print(f"Error: {error}")
        return []

    parser = LinkParser(source["url"])
    parser.feed(html)

    results = []
    for link in parser.links:
        if is_relevant(link):
            results.append({
                "title": source["name"],
                "date": None,
                "location": None,
                "region": source.get("region", "Unbekannt"),
                "priority": source.get("priority", 3),
                "genre": "Rock / Metal / junge Bands",
                "status": "offen",
                "deadline": None,
                "source": link,
                "notes": "Automatisch gefundener Link. Bitte manuell prüfen."
            })
    return results

def main():
    sources = load_json(SOURCES_FILE, [])
    data = load_json(DATA_FILE, {"updated": None, "events": []})

    events = data.get("events", [])

    # Remove old, unwanted entries
    events = [
        event for event in events
        if event.get("title") not in [
            "Bayerischer Jugendring",
            "Stadt Freising Kultur",
            "Kreisjugendring Oberbayern",
            "Kulturamt München",
            "Kulturamt Ingolstadt",
            "Kulturamt Augsburg",
            "Kulturamt Nürnberg"
        ]
    ]

    known_sources = {event.get("source") for event in events if event.get("source")}

    for source in sources:
        for result in research_source(source):
            if result["source"] not in known_sources:
                events.append(result)
                known_sources.add(result["source"])

    data["updated"] = datetime.now(timezone.utc).date().isoformat()
    data["events"] = events
    save_json(DATA_FILE, data)
    print(f"Saved {len(events)} events")

if __name__ == "__main__":
    main()

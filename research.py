import json
import os
import re
from datetime import datetime, timezone, date
from urllib.request import urlopen, Request
from urllib.parse import urljoin, urldefrag
from html.parser import HTMLParser

DATA_FILE = "research-results.json"
SOURCES_FILE = "sources.json"

CORE_WORDS = [
    "bandbewerbung", "bandcontest", "bandwettbewerb", "bands gesucht",
    "bewerbungsfrist", "bewerbungsschluss", "anmeldefrist", "bewerbungsende",
]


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
                                self.links.append(urldefrag(urljoin(self.base_url, value))[0])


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


def page_text(html):
    html = re.sub(r"(?is)<(script|style).*?</\1>", " ", html)
    text = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", text)


def find_deadline(text):
    pattern = (
        r"(?:bewerbungs?(?:frist|schluss|ende)|anmeldefrist|anmeldeschluss)"
        r"[^0-9]{0,40}(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{4})"
    )
    dates = []
    for day, month, year in re.findall(pattern, text, re.IGNORECASE):
        try:
            dates.append(date(int(year), int(month), int(day)))
        except ValueError:
            continue
    if not dates:
        return None
    future = [d for d in dates if d >= date.today()]
    return (min(future) if future else max(dates)).isoformat()


def status_for(deadline):
    if deadline is None:
        return "offen"
    return "offen" if deadline >= date.today().isoformat() else "abgelaufen"


def is_relevant(link):
    text = link.lower()
    return any(word in text for word in [
        "bandcontest", "bandwettbewerb", "open-call", "opencall",
        "bewerbung", "festival", "metal", "rock",
    ])


def research_source(source):
    print(f"Checking: {source['name']}")
    try:
        html = fetch(source["url"])
    except Exception as error:
        print(f"Error: {error}")
        return []

    results = []
    text = page_text(html)
    lowered = text.lower()

    if any(word in lowered for word in CORE_WORDS):
        deadline = find_deadline(text)
        results.append({
            "title": source["name"],
            "date": None,
            "location": None,
            "region": source.get("region", "Unbekannt"),
            "priority": source.get("priority", 3),
            "genre": "Rock / Metal / junge Bands",
            "status": status_for(deadline),
            "deadline": deadline,
            "source": source["url"],
            "notes": "Bewerbungsseite erkannt. Bitte manuell prüfen."
        })

    parser = LinkParser(source["url"])
    parser.feed(html)
    for link in parser.links:
        if link != source["url"] and is_relevant(link):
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
        events = [e for e in events if "#" not in (e.get("source") or "")]

    by_source = {e.get("source"): e for e in events if e.get("source")}

    for source in sources:
        for result in research_source(source):
            old = by_source.get(result["source"])
            if old is None:
                events.append(result)
                by_source[result["source"]] = result
            elif result["notes"].startswith("Bewerbungsseite"):
                old["deadline"] = result["deadline"]
                old["status"] = result["status"]

    data["updated"] = datetime.now(timezone.utc).date().isoformat()
    data["events"] = events
    save_json(DATA_FILE, data)
    print(f"Saved {len(events)} events")


if __name__ == "__main__":
    main()

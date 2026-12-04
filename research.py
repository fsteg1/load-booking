import json
import os
from datetime import datetime, timezone
from urllib.request import urlopen, Request
from urllib.parse import urljoin
from html.parser import HTMLParser

DATA_FILE = "opportunities.json"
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
        text = link.lower()
        if any(word in text for word in source["keywords"]):
            results.append({
                "title": source["name"],
                "url": link,
                "source": source["url"],
                "priority": source.get("priority", 3),
                "category": source.get("category", "Opportunity"),
                "status": "Found",
                "deadline": None,
                "found_at": datetime.now(timezone.utc).isoformat()
            })
    return results

def main():
    sources = load_json(SOURCES_FILE, [])
    existing = load_json(DATA_FILE, {"last_updated": None, "opportunities": []})

    known_urls = {item["url"] for item in existing.get("opportunities", [])}
    opportunities = existing.get("opportunities", [])

    for source in sources:
        for result in research_source(source):
            if result["url"] not in known_urls:
                opportunities.append(result)
                known_urls.add(result["url"])

    existing["last_updated"] = datetime.now(timezone.utc).isoformat()
    existing["opportunities"] = opportunities
    save_json(DATA_FILE, existing)
    print(f"Saved {len(opportunities)} opportunities")

if __name__ == "__main__":
    main()
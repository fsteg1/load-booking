import json
import os
import re
from datetime import datetime, timezone, date
from urllib.parse import urlparse
from urllib.request import urlopen, Request
from urllib.parse import urljoin, urldefrag, urlparse, urlencode
from html.parser import HTMLParser
SKIP_HOSTS = {"iseshimaart.com","kufsteinunlimited.at"}

def is_blocked(url):
    host = urlparse(url or "").netloc.lower().removeprefix("www.")
    return any(host == h or host.endswith("." + h) for h in SKIP_HOSTS)

DATA_FILE = "research-results.json"
SOURCES_FILE = "sources.json"

CORE_WORDS = [
    "bandbewerbung", "bandcontest", "bandwettbewerb", "bands gesucht",
    "bewerbungsfrist", "bewerbungsschluss", "anmeldefrist", "bewerbungsende",
]

MONTHS = {
    "januar": 1, "februar": 2, "märz": 3, "maerz": 3, "april": 4,
    "mai": 5, "juni": 6, "juli": 7, "august": 8, "september": 9,
    "oktober": 10, "november": 11, "dezember": 12,
}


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
        r"[^0-9]{0,40}(\d{1,2})\.\s?(?:(\d{1,2})\.|([A-Za-zäöüÄÖÜ]+))\s?(\d{4})"
    )
    dates = []
    for day, num_month, name_month, year in re.findall(pattern, text, re.IGNORECASE):
        month = int(num_month) if num_month else MONTHS.get(name_month.lower())
        if not month:
            continue
        try:
            dates.append(date(int(year), month, int(day)))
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
        "bandbewerbung", "bandcontest", "bandwettbewerb",
        "open-call", "opencall",
    ])


def same_site(link, base):
    host = lambda u: urlparse(u).netloc.lower().replace("www.", "")
    return host(link) == host(base)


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
        if link != source["url"] and is_relevant(link) and same_site(link, source["url"]):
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

SEARCH_QUERIES = [
    "Bandcontest Bewerbung Rock Metal Nachwuchsbands",
    "Bandwettbewerb Bewerbungsfrist Newcomer",
    "Open Air Bands gesucht Bewerbung",
    "Bandbewerbung Festival Support Slot",
]


def web_search(query):
    key = os.environ.get("BRAVE_API_KEY")
    if not key:
        return []
    params = urlencode({"q": query, "count": 10, "country": "de",
                        "search_lang": "de", "freshness": "py"})
    request = Request(
        "https://api.search.brave.com/res/v1/web/search?" + params,
        headers={"X-Subscription-Token": key, "Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception as error:
        print(f"Search error: {error}")
        return []
    return data.get("web", {}).get("results", [])


def research_web():
    results = []
    for query in SEARCH_QUERIES:
        for hit in web_search(query):
            link = hit.get("url")
            if not link:
                continue
            try:
                text = page_text(fetch(link))
            except Exception:
                continue
            if not any(word in text.lower() for word in CORE_WORDS):
                continue
            deadline = find_deadline(text)
            if deadline and deadline < date.today().isoformat():
                continue
            results.append({
                "title": hit.get("title") or link,
                "date": None,
                "location": None,
                "region": "Unbekannt",
                "priority": 3,
                "genre": "Rock / Metal / junge Bands",
                "status": status_for(deadline),
                "deadline": deadline,
                "source": link,
                "notes": "Websuche-Fund. Bitte manuell prüfen."
            })
    return results
NEWS_HOSTS = {"meinbezirk.at", "sueddeutsche.de", "vorsprung-online.de"}

def norm(url):
    u = urlparse((url or "").strip().lower())
    host = u.netloc.removeprefix("www.")
    if host in NEWS_HOSTS:
        return host + u.path.rstrip("/")
    return host
def main():
    sources = load_json(SOURCES_FILE, [])
    data = load_json(DATA_FILE, {"updated": None, "events": []})
    old_events = data.get("events", [])
    known = {norm(e.get("source")) for e in old_events if e.get("source")}
    events = []
    by_source = {}
    for e in old_events:
        if e.get("notes", "").startswith("Automatisch gefundener Link"):
            continue
        if is_blocked(e.get("source")):
            continue
        k = norm(e.get("source"))
        if k and k in by_source:
            continue
        events.append(e)
        if k:
            by_source[k] = e
    new_findings = []
    for source in sources:
        for result in research_source(source):
            k = norm(result["source"])
            old = by_source.get(k)
            if old is None:
                events.append(result)
                by_source[k] = result
                if k not in known:
                    new_findings.append(result)
            elif result["notes"].startswith("Bewerbungsseite"):
                old["deadline"] = result["deadline"]
                old["status"] = result["status"]
    for result in research_web():
        if is_blocked(result["source"]):
            continue
        k = norm(result["source"])
        if k not in by_source:
            events.append(result)
            by_source[k] = result
            if k not in known:
                new_findings.append(result)
    data["updated"] = datetime.now(timezone.utc).date().isoformat()
    data["events"] = events
    save_json(DATA_FILE, data)
    print(f"Saved {len(events)} events, {len(new_findings)} new")

    if new_findings:
        lines = ["Neue Funde. Bitte prüfen:", ""]
        for item in new_findings:
            frist = item["deadline"] or "unbekannt"
            lines.append(f"- {item['title']} ({item['region']}), Frist: {frist}")
            lines.append(f"  {item['source']}")
        with open("new-findings.md", "w", encoding="utf-8") as file:
            file.write("\n".join(lines) + "\n")
    elif os.path.exists("new-findings.md"):
        os.remove("new-findings.md")


if __name__ == "__main__":
    main()

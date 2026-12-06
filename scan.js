// scan.js
// Opportunity-Scanner für Liver of a Duck
// Liest keywords.json, prüft eine Quelle und aktualisiert events.json.

import { readFile, writeFile } from 'node:fs/promises';

const KEYWORDS_FILE = './keywords.json';
const EVENTS_FILE = './events.json';
const RESULT_FILE = './scan-result.json';

const TEST_URL = 'https://www.kufsteinunlimited.at/de/die-stadt-ist-die-buehne-band-bewerbungen.html';

async function loadJson(file, fallback) {
  try {
    const raw = await readFile(file, 'utf8');
    return JSON.parse(raw);
  } catch (error) {
    if (fallback !== undefined) {
      return fallback;
    }

    throw error;
  }
}

async function loadKeywords() {
  return loadJson(KEYWORDS_FILE);
}

async function loadEvents() {
  const data = await loadJson(EVENTS_FILE, {
    version: 1,
    updated: new Date().toISOString(),
    events: []
  });

  if (!Array.isArray(data.events)) {
    data.events = [];
  }

  return data;
}

async function fetchPage(url) {
  const response = await fetch(url, {
    headers: {
      'user-agent': 'LiverOfADuck-OpportunityScanner/1.0'
    }
  });

  if (!response.ok) {
    throw new Error(`HTTP ${response.status} für ${url}`);
  }

  return await response.text();
}

function normalize(value) {
  return String(value || '')
    .toLowerCase()
    .replace(/\s+/g, ' ')
    .trim();
}

function countMatches(text, keywords) {
  const normalized = normalize(text);
  const found = [];

  for (const keyword of keywords) {
    const needle = normalize(keyword);

    if (needle && normalized.includes(needle)) {
      found.push(keyword);
    }
  }

  return found;
}

function getHostname(url) {
  try {
    return new URL(url).hostname;
  } catch {
    return '';
  }
}

function scorePage(pageText, url, rules) {
  const text = normalize(pageText);
  const hostname = getHostname(url);

  const positive = countMatches(text, rules.positive_keywords);
  const negative = countMatches(text, rules.negative_keywords);
  const regions = countMatches(text, rules.regions);
  const genres = countMatches(text, rules.genres);

  let score = 0;
  const reasons = [];

  if (hostname) {
    score += rules.weights.official_domain;
    reasons.push(`Offizielle Domain erkannt: ${hostname}`);
  }

  const strongSignals = positive.filter(keyword =>
    [
      'bandbewerbung',
      'bandcontest',
      'open call',
      'call for bands',
      'call for performers',
      'bewerbungsfrist',
      'bewerbungsformular',
      'booking'
    ].includes(normalize(keyword))
  );

  if (strongSignals.length) {
    score += rules.weights.bandbewerbung;
    reasons.push(`Starke Bewerbungssignale: ${strongSignals.join(', ')}`);
  }

  if (positive.length > strongSignals.length) {
    score += 5;
    reasons.push(`Weitere relevante Keywords: ${positive.length} Treffer`);
  }

  if (regions.length) {
    score += rules.weights.region;
    reasons.push(`Regionale Treffer: ${regions.join(', ')}`);
  }

  if (genres.length) {
    score += rules.weights.genre;
    reasons.push(`Genre-Treffer: ${genres.join(', ')}`);
  }

  if (/formular|anmeldung|einreichen|upload/i.test(text)) {
    score += rules.weights.form;
    reasons.push('Formular, Anmeldung oder Upload erkannt');
  }

  if (/frist|deadline|bewerbungsschluss/i.test(text)) {
    score += rules.weights.deadline;
    reasons.push('Frist oder Deadline erkannt');
  }

  if (/gage|honorar|rahmenbedingungen|backline|technik/i.test(text)) {
    score += rules.weights.terms;
    reasons.push('Rahmenbedingungen oder Technik erwähnt');
  }

  if (/jugend|jugendzentrum|jugendkultur|nachwuchs/i.test(text)) {
    score += rules.weights.youth;
    reasons.push('Jugend- oder Nachwuchsbezug erkannt');
  }

  if (negative.length) {
    score += rules.weights.tickets;
    reasons.push(`Negativ-Signale: ${negative.join(', ')}`);
  }

  return {
    score,
    reasons,
    positive,
    negative,
    regions,
    genres
  };
}

function determineStatus(score, rules) {
  if (score >= rules.min_score) {
    return rules.review_status;
  }

  return 'rejected';
}

function determineCategory(text, rules) {
  const normalized = normalize(text);

  if (rules.category_rules.jugend.some(keyword => normalized.includes(normalize(keyword)))) {
    return 'jugend';
  }

  if (rules.category_rules.prio1.some(keyword => normalized.includes(normalize(keyword)))) {
    return 'prio1';
  }

  if (rules.category_rules.prio2.some(keyword => normalized.includes(normalize(keyword)))) {
    return 'prio2';
  }

  return 'prio3';
}

function createEventId(name, url) {
  const cleanName = normalize(name)
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');

  const cleanUrl = normalize(url)
    .replace(/^https?:\/\//, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');

  return `${cleanName || 'event'}-${cleanUrl.slice(0, 40) || 'source'}`;
}

function extractEvent(pageText, url, analysis, rules) {
  const text = normalize(pageText);
  const category = determineCategory(pageText, rules);
  const status = determineStatus(analysis.score, rules);

  const nameMatch = pageText.match(/<title>([^<]+)<\/title>/i);
  const name = nameMatch ? nameMatch[1].trim() : 'Unbekannter Opportunity-Treffer';

  const deadlineMatch = text.match(/(\d{1,2}\.\d{1,2}\.\d{4})/);
  const deadline = deadlineMatch ? deadlineMatch[1] : '';

  const event = {
    id: createEventId(name, url),
    source: 'official',
    source_url: url,
    last_checked: new Date().toISOString(),
    status: status === 'rejected' ? 'needs_review' : status,
    cat: category,
    name,
    event_date: '',
    event_end: '',
    deadline,
    genres: analysis.genres,
    place: '',
    venue: '',
    dist: 0,
    region: analysis.regions[0] || '',
    apply: 'Bitte Details auf der verlinkten Seite prüfen.',
    apply_url: url,
    contact_email: '',
    terms: '',
    note: `Automatisch erkannt. Bewertung: ${analysis.score} Punkte.`,
    confidence: analysis.score >= rules.min_score ? 'needs_review' : 'low'
  };

  return event;
}

function eventExists(events, newEvent) {
  return events.some(existing =>
    normalize(existing.source_url) === normalize(newEvent.source_url) ||
    normalize(existing.name) === normalize(newEvent.name)
  );
}

function upsertEvent(events, newEvent) {
  const index = events.findIndex(existing =>
    normalize(existing.source_url) === normalize(newEvent.source_url) ||
    normalize(existing.name) === normalize(newEvent.name)
  );

  if (index === -1) {
    events.push(newEvent);
    return 'added';
  }

  const existing = events[index];

  existing.last_checked = newEvent.last_checked;
  existing.status = existing.status === 'approved' ? 'approved' : newEvent.status;
  existing.cat = existing.cat || newEvent.cat;
  existing.genres = existing.genres?.length ? existing.genres : newEvent.genres;
  existing.deadline = existing.deadline || newEvent.deadline;
  existing.apply_url = existing.apply_url || newEvent.apply_url;

  return 'updated';
}

async function main() {
  const rules = await loadKeywords();
  const eventData = await loadEvents();

  console.log('Lade Testseite:', TEST_URL);

  const pageText = await fetchPage(TEST_URL);
  const analysis = scorePage(pageText, TEST_URL, rules);
  const newEvent = extractEvent(pageText, TEST_URL, analysis, rules);

  const action = eventExists(eventData.events, newEvent)
    ? upsertEvent(eventData.events, newEvent)
    : upsertEvent(eventData.events, newEvent);

  eventData.updated = new Date().toISOString();

  const result = {
    scanned_at: new Date().toISOString(),
    source_url: TEST_URL,
    event_id: newEvent.id,
    action,
    status: newEvent.status,
    category: newEvent.cat,
    score: analysis.score,
    threshold: rules.min_score,
    reasons: analysis.reasons,
    matched_keywords: {
      positive: analysis.positive,
      negative: analysis.negative,
      regions: analysis.regions,
      genres: analysis.genres
    }
  };

  await writeFile(RESULT_FILE, JSON.stringify(result, null, 2), 'utf8');
  await writeFile(EVENTS_FILE, JSON.stringify(eventData, null, 2), 'utf8');

  console.log('Scan abgeschlossen.');
  console.log(`Aktion: ${action}`);
  console.log(`Event-ID: ${newEvent.id}`);
  console.log(`Status: ${newEvent.status}`);
  console.log(`Kategorie: ${newEvent.cat}`);
  console.log(`Punkte: ${analysis.score}/${rules.min_score}`);
  console.log('Ergebnis gespeichert in:', RESULT_FILE);
  console.log('Events aktualisiert in:', EVENTS_FILE);
}

main().catch(error => {
  console.error('Scan fehlgeschlagen:', error.message);
  process.exit(1);
});

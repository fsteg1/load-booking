// scan.js
// Erste Version: prüft eine Test-URL anhand von keywords.json
// Ergebnis wird in scan-result.json gespeichert.

import { readFile, writeFile } from 'node:fs/promises';

const KEYWORDS_FILE = './keywords.json';
const RESULT_FILE = './scan-result.json';

const TEST_URL = 'https://www.kufsteinunlimited.at/de/die-stadt-ist-die-buehne-band-bewerbungen.html';

async function loadKeywords() {
  const raw = await readFile(KEYWORDS_FILE, 'utf8');
  return JSON.parse(raw);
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

function normalize(text) {
  return String(text || '')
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

async function main() {
  const rules = await loadKeywords();

  console.log('Lade Testseite:', TEST_URL);

  const pageText = await fetchPage(TEST_URL);
  const analysis = scorePage(pageText, TEST_URL, rules);

  const result = {
    scanned_at: new Date().toISOString(),
    source_url: TEST_URL,
    status: determineStatus(analysis.score, rules),
    category: determineCategory(pageText, rules),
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

  console.log('Scan abgeschlossen.');
  console.log(`Status: ${result.status}`);
  console.log(`Kategorie: ${result.category}`);
  console.log(`Punkte: ${result.score}/${rules.min_score}`);
  console.log('Ergebnis gespeichert in:', RESULT_FILE);
}

main().catch(error => {
  console.error('Scan fehlgeschlagen:', error.message);
  process.exit(1);
});
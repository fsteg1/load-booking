document.body.insertAdjacentHTML('afterbegin','<div style="background:#22d3ee;color:#000;padding:8px;font-weight:bold">Skript läuft</div>');
const STOP = new Set(['festival','open','air','bandwettbewerb','bewerbung','band',
  'solo','kulturfestival','jugendfestival','contest','rock','sommer']);
const tok = e => new Set(((e.name || '').toLowerCase().match(/[a-zäöüß]{4,}/g) || [])
  .filter(w => !STOP.has(w)));
const sc = e => (e.confidence === 'verified' ? 10 : 0) +
  ['event_date','date_text','place','venue','type','contact_email'].filter(k => e[k]).length;
const same = (a, b) => {
  if (a.cat !== b.cat) return false;
  const tb = tok(b);
  if (![...tok(a)].some(w => tb.has(w))) return false;
  if (a.event_date && b.event_date && a.event_date.slice(0,4) !== b.event_date.slice(0,4)) return false;
  return true;
};
const dedupe = list => {
  const kept = [];
  [...list].sort((a, b) => sc(b) - sc(a)).forEach(e => {
    if (!kept.some(k => same(e, k))) kept.push(e);
  });
  return list.filter(e => kept.includes(e));
};
fetch('events.json?t=' + Date.now())
  .then(r => r.json())
  .then(d => {
    const de = s => s ? s.split('-').reverse().join('.') : '';

    DATA = (d.events || []).map(e => Object.assign({}, e, {
      date: e.date_text || de(e.event_date) || 'Termin offen',
      genres: (e.genres || []).join(', ') || 'offen',
      status: e.status_text || e.status,
      deadline: e.deadline ? de(e.deadline) : (e.deadline_text || 'Keine Frist'),
      contact: [e.contact_email, e.apply_url].filter(Boolean).join(' | '),
      dist: e.dist == null ? '?' : e.dist,
      terms: e.terms || '',
      note: e.note || ''
    }));
    DATA = dedupe(DATA);
    alert('Roh: ' + (d.events || []).length + ' / nach Prüfung: ' + DATA.length + '\n' + DATA.filter(x => /gauting|hohenkammer/i.test(x.name)).map(x => x.cat + ' | ' + x.id + ' | ' + x.name).join('\n'));

    const t = document.querySelector('.tab.active');
    if (t) t.click();
  })
    .catch(err => alert('Fehler: ' + err));

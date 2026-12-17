(function () {
  const bar = m => document.body.insertAdjacentHTML('beforeend',
    '<div style="position:fixed;top:120px;left:0;right:0;z-index:99999;background:yellow;color:#000;padding:12px;font-size:16px;font-weight:bold" onclick="this.remove()">' + m + '</div>');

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
      const raw = (d.events || []).length;
      DATA = dedupe(d.events || []);
      bar('Roh: ' + raw + ' / nach Prüfung: ' + DATA.length);
      const t = document.querySelector('.tab.active');
      if (t) t.click();
    })
    .catch(err => bar('Fehler: ' + err));
})();

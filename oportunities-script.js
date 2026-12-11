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

    const t = document.querySelector('.tab.active');
    if (t) t.click();
  })
  .catch(err => console.log('events.json Fehler', err));

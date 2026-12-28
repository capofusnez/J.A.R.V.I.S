// Ultron: la pagina. Chat, voce, ascolto con parola di risveglio, MIC/MUTO, pannelli.
const $ = id => document.getElementById(id);
const ottieni = u => fetch(u).then(r => r.json());
const invia_ = (u, d) => fetch(u, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(d || {}) })
  .then(r => r.json()).catch(() => ({}));
const attendi = ms => new Promise(f => setTimeout(f, ms));

const S = { parola: 'ultron', stato: 'standby', muto: false, orecchio: false, nome: '', titolo: 'signore', avviata: false, modo: 'attesa', voceSistema: false };

function mostraStato(nuovo) {
  S.stato = nuovo;
  const etichetta = S.muto ? 'MUTO' : { standby: 'STANDBY', ascolto: 'IN ASCOLTO', elabora: 'ELABORO', parla: 'PARLA' }[nuovo];
  $('stato').textContent = etichetta;
  document.documentElement.classList.toggle('muto', S.muto);
  document.documentElement.classList.toggle('attivo', !S.muto && nuovo !== 'standby');
  Scena.stato(S.muto ? 'muto' : nuovo);
}
function segnala(stato) { if (!S.orecchio) invia_('/api/interazione', { stato }); }

// ------------------------------------------------------------------------------------ orologio e meteo ---
function saluto() { const h = new Date().getHours(); return h < 6 ? 'Buonanotte' : h < 13 ? 'Buongiorno' : h < 19 ? 'Buon pomeriggio' : 'Buonasera'; }
function aggiornaOra() {
  const d = new Date();
  $('ora').textContent = d.toLocaleTimeString('it-IT', { hour: '2-digit', minute: '2-digit' });
  $('data').textContent = d.toLocaleDateString('it-IT', { weekday: 'long', day: 'numeric', month: 'long' });
  $('saluto').textContent = saluto() + (S.nome ? ', ' + S.nome : ', ' + S.titolo) + '.';
}
setInterval(aggiornaOra, 15000);
async function meteo() {
  try {
    const m = await ottieni('/api/meteo');
    if (m.ora) { $('meteoT').textContent = m.ora.temp + '°'; const g = m.giorni[0];
      $('meteoD').textContent = m.ora.cielo + ' · oggi ' + g.min + '–' + g.max + '° · pioggia ' + g.pioggia + '%'; }
  } catch (_) {}
}
setInterval(meteo, 600000); meteo();
if (navigator.getBattery) navigator.getBattery().then(b => {
  const agg = () => { $('schedaBatt').hidden = false; const p = Math.round(b.level * 100);
    $('battT').textContent = p + '%' + (b.charging ? ' ⚡' : ''); const i = $('battB'); i.style.width = p + '%'; i.style.background = p < 20 ? '#ff6b6b' : '#7cf5a0'; };
  b.addEventListener('levelchange', agg); b.addEventListener('chargingchange', agg); agg();
}).catch(() => {});

// ------------------------------------------------------------------------------------------- messaggi ---
function aggiungi(chi, testo) {
  if (!testo) return;
  const d = document.createElement('div'); d.className = 'msg ' + chi; d.textContent = testo;
  const s = $('storico'); s.append(d); while (s.children.length > 30) s.firstChild.remove(); s.scrollTop = s.scrollHeight;
}

// ------------------------------------------------------------------------------------------------ voce ---
let audioCorrente = null, turnoVoce = 0;
function fermaVoce() { turnoVoce++; if (audioCorrente) { audioCorrente.pause(); audioCorrente = null; } speechSynthesis && speechSynthesis.cancel(); }
async function scaricaPezzo(t) {
  const r = await fetch('/api/tts?t=' + encodeURIComponent(t));
  if (!r.ok) throw new Error('voce non disponibile');
  return URL.createObjectURL(await r.blob());
}
function suonaUrl(url, testo) {
  return new Promise(fine => {
    const a = new Audio(url); audioCorrente = a; a.playbackRate = 1.05;
    const stima = Math.max(.5, (testo || '').length * .062);
    Scena.labbra(testo || '', () => (isFinite(a.duration) && a.duration > 0 ? a.currentTime / a.duration : a.currentTime / stima));
    const chiudi = () => { Scena.fineLabbra(); URL.revokeObjectURL(url); fine(); };
    a.onended = chiudi; a.onerror = chiudi; a.play().catch(chiudi);
  });
}
function parlaSistema(t) {
  return new Promise(fine => {
    if (!window.speechSynthesis) return fine();
    const u = new SpeechSynthesisUtterance(t); u.lang = 'it-IT'; u.rate = 1.05;
    const inizio = performance.now(), stima = Math.max(500, t.length * 65), sicuro = { c: 0 };
    u.onboundary = e => { if (e.charIndex) sicuro.c = e.charIndex; };
    Scena.labbra(t, () => Math.max(sicuro.c / t.length, Math.min(.98, (performance.now() - inizio) / stima)));
    u.onend = u.onerror = () => { Scena.fineLabbra(); fine(); }; speechSynthesis.speak(u);
  });
}
async function parla(testo, pezzi) {
  const mio = ++turnoVoce; pezzi = pezzi && pezzi.length ? pezzi : [testo];
  mostraStato('parla'); segnala('parla');
  let prossimo = S.voceSistema ? null : scaricaPezzo(pezzi[0]).catch(() => null);
  for (let i = 0; i < pezzi.length && mio === turnoVoce; i++) {
    const url = await prossimo;
    prossimo = (i + 1 < pezzi.length && !S.voceSistema) ? scaricaPezzo(pezzi[i + 1]).catch(() => null) : null;
    if (url) await suonaUrl(url, pezzi[i]); else { S.voceSistema = true; await parlaSistema(pezzi[i]); }
  }
  if (mio === turnoVoce) { mostraStato('standby'); segnala('riposo'); }
}

// ---------------------------------------------------------------------------------------------- domande ---
async function chiedi(testo) {
  aggiungi('io', testo); $('risposta').textContent = 'Elaboro…'; mostraStato('elabora'); segnala('elabora');
  let r;
  try { r = await invia_('/api/chat', { messaggio: testo }); } catch (_) { r = {}; }
  if (!r.risposta) { mostraStato('standby'); $('risposta').textContent = 'Il collegamento con il cervello non risponde.'; return ''; }
  aggiungi('jarvis', r.risposta); $('risposta').textContent = '';
  if (r.appunti && r.appunti.length) Scena.accendi(r.appunti);
  await parla(r.risposta, r.pezzi);
  return r.risposta;
}
$('modulo').onsubmit = e => { e.preventDefault(); const q = $('campo').value.trim(); if (!q) return; $('campo').value = ''; fermaVoce(); chiedi(q); };
document.querySelectorAll('.suggerimenti li').forEach(li => li.onclick = () => { $('campo').value = li.textContent; $('campo').focus(); });

// ------------------------------------------------------------------------------ ascolto e parola chiave ---
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
let riconoscitore = null;
function distanza(a, b) {
  const d = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)]);
  for (let j = 1; j <= b.length; j++) d[0][j] = j;
  for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++)
    d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
  return d[a.length][b.length];
}
function norm(t) { return t.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim(); }
// come il riconoscimento vocale dei telefoni scrive di solito la parola di risveglio
const ALIAS = { ultron: ['ultra', 'ultimo', 'altro on', 'altron', 'ultro', 'ulron', 'ultrone', 'oltron', 'ultran', 'ultrom', 'altro n'], jarvis: ['giarvis', 'garvis', 'giarvi', 'jarvi', 'iarvis'] };
function eIlRisveglio(t) {
  const n = ' ' + norm(t) + ' ';
  if ((ALIAS[S.parola] || []).some(a => n.includes(' ' + a + ' '))) return true;
  return norm(t).split(' ').some(p => p.length >= 4 && 1 - distanza(p, S.parola) / Math.max(p.length, 6) >= .66);
}
const CONGEDO = /(basta cosi|grazie (jarvis|ultron)|a dopo (jarvis|ultron)|puoi andare|torna in standby)/;

function fermaAscolto() { if (riconoscitore) { try { riconoscitore.abort(); } catch (_) {} riconoscitore = null; } }
function attendiRisveglio() {
  if (!SR || S.muto || S.orecchio || !S.avviata || S.modo !== 'attesa') return;
  fermaAscolto();
  const r = riconoscitore = new SR(); r.lang = 'it-IT'; r.continuous = true; r.interimResults = true;
  r.onresult = e => {
    let t = ''; for (let i = Math.max(0, e.results.length - 2); i < e.results.length; i++) t += ' ' + e.results[i][0].transcript;
    if (S.modo === 'attesa' && eIlRisveglio(t)) { S.modo = 'conversazione'; fermaAscolto(); conversazione(t); }
  };
  r.onend = () => { if (riconoscitore === r) setTimeout(attendiRisveglio, 300); };
  r.onerror = e => { if (e.error === 'not-allowed') { $('risposta').textContent = 'Consenti il microfono a questo sito per usare la voce.'; riconoscitore = null; } };
  try { r.start(); } catch (_) {}
}
function ascoltaFrase() {
  return new Promise(fine => {
    const r = new SR(); r.lang = 'it-IT'; r.interimResults = true; let testo = '', finito = false;
    const chiudi = () => { if (!finito) { finito = true; try { r.abort(); } catch (_) {} mostraStato('standby'); fine(testo); } };
    const timer = setTimeout(chiudi, window.UltronApp ? 25000 : 9000);
    r.onstart = () => { mostraStato('ascolto'); segnala('ascolto'); };
    r.onresult = e => { testo = Array.from(e.results).map(x => x[0].transcript).join(' '); $('campo').value = testo;
      if (e.results[e.results.length - 1].isFinal) { clearTimeout(timer); chiudi(); } };
    r.onerror = () => { clearTimeout(timer); chiudi(); };
    r.onend = () => { clearTimeout(timer); chiudi(); };
    try { r.start(); } catch (_) { chiudi(); }
  });
}
async function conversazione(sentito) {
  let saluto_ = 'Sono qui, ' + (S.nome || S.titolo) + '. Dimmi.';
  if (/(sono a casa|sono tornat|siamo a casa)/.test(norm(sentito))) {
    try { const r = await ottieni('/api/rientro'); if (r.testo) saluto_ = r.testo; } catch (_) {}
  }
  $('risposta').textContent = saluto_; await parla(saluto_);
  let silenzi = 0;
  while (silenzi < 2 && !S.muto) {
    const frase = (await ascoltaFrase()).trim(); $('campo').value = '';
    if (!frase) { silenzi++; continue; }
    silenzi = 0;
    if (CONGEDO.test(norm(frase))) { await parla('A sua disposizione, ' + S.titolo + '.'); break; }
    await chiedi(frase);
  }
  S.modo = 'attesa'; mostraStato('standby'); attendiRisveglio();
}

// ------------------------------------------------------------------------------------------ MIC / MUTO ---
function mostraMic() {
  const b = $('mic'); b.textContent = S.muto ? 'MUTO' : 'MIC';
  b.classList.toggle('muto', S.muto); b.classList.toggle('on', !S.muto); b.setAttribute('aria-pressed', String(S.muto));
}
function impostaMuto(valore, dalServer) {
  S.muto = valore; mostraMic();
  if (valore) { fermaAscolto(); S.modo = 'attesa'; }
  mostraStato(S.stato);
  if (!dalServer) invia_('/api/muto', { muto: valore });
  if (!valore) { if (!S.orecchio && !SR) $('risposta').textContent = 'L\'ascolto a voce nella pagina funziona con Chrome o Edge; puoi scrivere.'; attendiRisveglio(); }
  else if (!dalServer) $('risposta').textContent = 'Microfono spento: resto a riposo.';
}
$('mic').onclick = () => impostaMuto(!S.muto);

// ---------------------------------------------------------------------------- stato dal server, pannelli ---
let ultimoEvento = 0, motore = { tipo: '—', nome: '—', modello: '', pensa: false, locale_modello: null, cloud_chiavi: [] };
function rigaEvento(e) { const d = document.createElement('div'); d.className = e.tipo; const t = document.createElement('i'); t.textContent = e.t; d.append(t, e.testo); return d; }
async function sonda() {
  try {
    const d = await ottieni('/api/eventi?dopo=' + ultimoEvento);
    for (const e of d.eventi) { ultimoEvento = Math.max(ultimoEvento, e.id); $('console').append(rigaEvento(e)); if (e.tipo === 'promemoria' && S.avviata && !S.muto) { aggiungi('jarvis', 'Promemoria: ' + e.testo); parla('Promemoria, ' + S.titolo + ': ' + e.testo + '.'); } }
    while ($('console').children.length > 14) $('console').firstChild.remove();
    motore = d.motore; testoMotore();
    if (d.muto !== S.muto) impostaMuto(d.muto, true);
  } catch (_) {}
}
setInterval(sonda, 1200);
async function aggiornaServizi() {
  try {
    const s = await ottieni('/api/stato');
    S.nome = s.nome; S.titolo = s.titolo; S.parola = s.parola || 'ultron'; S.orecchio = !!s.orecchio; aggiornaOra();
    $('servizi').replaceChildren(...s.servizi.map(v => { const r = document.createElement('div'); r.className = 'riga';
      const p = document.createElement('i'); p.className = 'p' + (v.ok ? ' ok' : ''); const n = document.createElement('span'); n.textContent = v.nome;
      const nota = document.createElement('span'); nota.className = 'n'; nota.textContent = v.nota || (v.ok ? 'attivo' : 'fermo'); r.append(p, n, nota); return r; }));
    if (S.orecchio) mostraStato(s.interazione === 'riposo' ? 'standby' : s.interazione);   // lo stato lo comanda l'orecchio
  } catch (_) {}
}
setInterval(aggiornaServizi, 2500); aggiornaServizi();
async function caricaRete() { try { Scena.rete(await ottieni('/api/appunti')); } catch (_) {} }
setInterval(caricaRete, 30000); caricaRete();

function testoMotore() {
  const m = motore; let t;
  if (m.pensa) t = 'Sto ragionando con ' + m.nome + (m.tipo === 'locale' ? ' (sul tuo PC)' : ' (in cloud)');
  else if (m.tipo === '—') t = 'In attesa · ' + (m.cloud_chiavi.length ? 'cloud: ' + m.cloud_chiavi.join(', ') : 'nessun cloud') + (m.locale_modello ? ' · locale: ' + m.locale_modello : '');
  else t = 'Ultima risposta: ' + m.nome + (m.modello ? ' · ' + m.modello : '');
  $('motoreT').textContent = t;
}
(function mappaMotore() {
  const cv = $('mappaMotore'), x = cv.getContext('2d'), nodi = { cloud: { x: 80, y: 90 }, jarvis: { x: 230, y: 90 }, locale: { x: 380, y: 90 } };
  const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  function nodo(n, r, et, sub, acceso, pulso) {
    x.beginPath(); x.arc(n.x, n.y, r + (acceso ? pulso * 4 : 0), 0, 6.3); x.fillStyle = acceso ? css('--c1') : 'rgba(120,160,200,.12)'; x.fill();
    x.lineWidth = 1.5; x.strokeStyle = acceso ? css('--c1') : css('--tenue'); x.stroke();
    x.fillStyle = acceso ? css('--testo') : 'rgba(211,232,255,.5)'; x.font = 'bold 11px monospace'; x.textAlign = 'center'; x.fillText(et, n.x, n.y + r + 16);
    if (sub) { x.font = '10px monospace'; x.fillText(sub.length > 20 ? sub.slice(0, 19) + '…' : sub, n.x, n.y + r + 29); }
  }
  function legame(a, b, acceso, t) {
    x.beginPath(); x.moveTo(a.x, a.y); x.lineTo(b.x, b.y); x.strokeStyle = acceso ? css('--c1') : css('--tenue'); x.lineWidth = acceso ? 2 : 1; x.stroke();
    if (acceso) for (let k = 0; k < 3; k++) { const p = (t * .0007 + k / 3) % 1; x.beginPath(); x.arc(a.x + (b.x - a.x) * p, a.y + (b.y - a.y) * p, 3, 0, 6.3); x.fillStyle = css('--c1'); x.fill(); }
  }
  setInterval(() => {
    if (document.hidden || !cv.offsetParent) return;
    const t = performance.now(), p = (Math.sin(t * .006) + 1) / 2, m = motore, cl = m.tipo === 'cloud', lo = m.tipo === 'locale';
    x.clearRect(0, 0, 460, 200);
    legame(nodi.cloud, nodi.jarvis, cl && m.pensa, t); legame(nodi.jarvis, nodi.locale, lo && m.pensa, t);
    nodo(nodi.cloud, 22, 'CLOUD', cl ? m.nome : (m.cloud_chiavi || []).join('+') || 'nessuna chiave', cl, m.pensa && cl ? p : 0);
    nodo(nodi.locale, 22, 'LOCALE', lo ? (m.modello || 'Ollama') : (m.locale_modello || 'non attivo'), lo, m.pensa && lo ? p : 0);
    nodo(nodi.jarvis, 28, 'ULTRON', m.pensa ? 'ragiona…' : '', m.pensa, m.pensa ? p : 0);
  }, 90);
})();

// ----------------------------------------------------------------------------------------------- avvio ---
$('avvioBtn').onclick = () => {
  S.avviata = true; $('avvio').classList.add('via'); setTimeout(() => $('avvio').remove(), 900);
  try { const c = new (window.AudioContext || window.webkitAudioContext)(); c.resume(); } catch (_) {}
  mostraMic(); mostraStato('standby'); attendiRisveglio();
};
// un tocco sulla faccia = parlo subito, senza dire la parola di risveglio
addEventListener('click', e => {
  if (e.target !== $('scena') || !S.avviata || S.muto || S.orecchio || S.modo !== 'attesa' || !SR) return;
  S.modo = 'conversazione'; fermaAscolto(); conversazione('');
});
addEventListener('pointermove', e => Scena.mira((e.clientX / innerWidth - .5) * 2, (e.clientY / innerHeight - .5) * 2));
mostraMic(); aggiornaOra(); Scena.colori();

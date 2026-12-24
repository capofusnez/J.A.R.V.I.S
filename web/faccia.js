// La scena di sfondo: una faccia che fluttua, fatta soltanto di cifre 0 e 1 minuscole. Quando parla muove la bocca
// seguendo le sillabe del testo (visemi italiani), così si può leggere il labiale. Intorno, la rete degli appunti.
const Scena = (() => {
  const cv = document.getElementById('scena'), x = cv.getContext('2d');
  let W = 0, H = 0, DPR = 1, stato = 'standby', ultimo = 0, colore = '#34b3ff', tempo = 0;
  let rete = { nodi: [], legami: [] }, accesi = new Set(), accesiFino = 0;
  let CS = 7, atlante = null, atlanteChiave = '';

  // ------------------------------------------------------------------------------------------- bocca ---
  // o = apertura, w = larghezza, r = labbra a cuore (o/u), t = denti superiori, f = labbro sotto i denti (f/v), p = labbra chiuse
  const V = {
    rest: { o: 0, w: 1, r: 0, t: 0, f: 0, p: 1 },
    a: { o: 1, w: 1.05, r: 0, t: 0, f: 0, p: 0 },
    e: { o: .5, w: 1.18, r: 0, t: 1, f: 0, p: 0 },
    i: { o: .2, w: 1.32, r: 0, t: 1, f: 0, p: 0 },
    o: { o: .78, w: .62, r: 1, t: 0, f: 0, p: 0 },
    u: { o: .34, w: .46, r: 1, t: 0, f: 0, p: 0 },
    mbp: { o: 0, w: .96, r: 0, t: 0, f: 0, p: 1 },
    fv: { o: .13, w: 1.02, r: 0, t: 1, f: 1, p: 0 },
    sc: { o: .22, w: .72, r: .7, t: 0, f: 0, p: 0 },
    td: { o: .2, w: 1.04, r: 0, t: 1, f: 0, p: 0 },
  };
  const VOC = { a: 'a', e: 'e', i: 'i', o: 'o', u: 'u' };
  const SENZA_ACCENTO = { 'à': 'a', 'á': 'a', 'è': 'e', 'é': 'e', 'ì': 'i', 'í': 'i', 'ò': 'o', 'ó': 'o', 'ù': 'u', 'ú': 'u' };

  // Dal testo a una sequenza di forme della bocca con il loro peso (durata relativa).
  function visemi(testo) {
    const s = Array.from(testo.toLowerCase()).map(c => SENZA_ACCENTO[c] || c);
    const seq = [];
    const prossimaVocale = i => { for (let k = i + 1; k < s.length && k < i + 4; k++) if (VOC[s[k]]) return VOC[s[k]]; return null; };
    let ultimaVocale = null;
    for (let i = 0; i < s.length; i++) {
      const c = s[i], p = s[i - 1], n = s[i + 1];
      let forma, peso = .6;
      if (VOC[c]) { forma = V[VOC[c]]; peso = 1.25; ultimaVocale = VOC[c]; }
      else if ('mpb'.includes(c)) { forma = V.mbp; peso = p === c ? 1.1 : .6; }
      else if ('fv'.includes(c)) forma = V.fv;
      else if (c === 'w' || (c === 'q' && n === 'u')) { forma = V.u; peso = .7; }
      else if ((c === 'c' || c === 'g') && n && 'ei'.includes(n)) forma = V.sc;
      else if (c === 's' && n === 'c' && s[i + 2] && 'ei'.includes(s[i + 2])) forma = V.sc;
      else if (c === ' ') { forma = null; peso = .35; }
      else if (',;:.!?—-'.includes(c)) { forma = V.rest; peso = c === ',' ? 1.2 : 1.8; }
      else if (/[a-z]/.test(c)) {
        // consonante: prende un po' la forma della vocale vicina (coarticolazione) ma resta più chiusa
        const v = V[prossimaVocale(i) || ultimaVocale || 'e'];
        forma = { o: Math.max(.12, v.o * .5), w: (v.w + 1) / 2, r: v.r * .6, t: 'tdnlszrx'.includes(c) ? 1 : v.t, f: 0, p: 0 };
        if (p === c) peso = 1.1;
      } else continue;
      seq.push({ forma, peso });
    }
    // gli spazi (null) mantengono la forma precedente
    let tot = 0, prec = V.rest;
    const chiavi = [];
    for (const e of seq) {
      if (e.forma) prec = e.forma;
      chiavi.push({ forma: prec, a: tot, b: tot + e.peso });
      tot += e.peso;
    }
    chiavi.push({ forma: V.rest, a: tot, b: tot + 1 });
    return { chiavi, tot: tot + 1 };
  }
  const bocca = { o: 0, w: 1, r: 0, t: 0, f: 0, p: 1 };
  let parlato = null;     // { chiavi, tot, frazione }
  function bersaglioBocca() {
    if (!parlato || stato !== 'parla') return V.rest;
    const f = Math.max(0, Math.min(1, parlato.frazione())) * (parlato.tot - 1), ch = parlato.chiavi;
    let lo = 0, hi = ch.length - 1;
    while (lo < hi) { const m = (lo + hi + 1) >> 1; if (ch[m].a <= f) lo = m; else hi = m - 1; }
    return ch[lo].forma;
  }

  // ----------------------------------------------------------------------------------------- disegno ---
  function misura() {
    DPR = Math.min(devicePixelRatio || 1, 2); W = innerWidth; H = innerHeight;
    cv.width = W * DPR; cv.height = H * DPR; x.setTransform(DPR, 0, 0, DPR, 0, 0);
  }
  addEventListener('resize', misura); misura();
  function aggiornaColore() { colore = getComputedStyle(document.documentElement).getPropertyValue('--c1').trim() || '#34b3ff'; }
  function centro() { const mobile = W < 820; return { cx: W / 2, cy: H * (mobile ? .3 : .47), R: Math.min(W * (mobile ? .46 : .3), H * (mobile ? .235 : .3)) }; }

  function costruisciAtlante() {
    const dim = Math.ceil(CS * DPR), chiave = [dim, colore].join('|');
    if (chiave === atlanteChiave) return; atlanteChiave = chiave;
    // 2 colori × 2 cifre × 8 livelli di trasparenza
    const sheet = document.createElement('canvas'); sheet.width = dim * 8; sheet.height = dim * 4;
    const g = sheet.getContext('2d'); g.textAlign = 'center'; g.textBaseline = 'middle'; g.font = `600 ${Math.round(dim * 1.05)}px ui-monospace,Menlo,Consolas,monospace`;
    for (let col = 0; col < 2; col++) for (let c = 0; c < 2; c++) for (let l = 0; l < 8; l++) {
      g.globalAlpha = (l + 1) / 8; g.fillStyle = col ? '#ffffff' : colore; g.fillText(String(c), l * dim + dim / 2, (col * 2 + c) * dim + dim / 2 + 1);
    }
    atlante = { sheet, dim };
  }

  const liscia = (a, b, t) => { t = Math.max(0, Math.min(1, (t - a) / (b - a))); return t * t * (3 - 2 * t); };
  const ash = (i, j) => { let h = (i * 374761393 + j * 668265263) | 0; h = (h ^ (h >>> 13)) * 1274126177; return ((h ^ (h >>> 16)) >>> 0) / 4294967295; };

  // I parametri vivi del volto, aggiornati a ogni fotogramma.
  const F = { blink: 0, px: 0, py: 0, sopr: 0, inclina: 0, buio: 1 };
  let prossimoBattito = 2, battitoInizio = -9;

  // Per un punto (u,v) del volto (altezza della testa = 1) ritorna [densità, luminoso].
  function campo(u, v, jaw, fine) {
    const vv = v - jaw * liscia(.12, .5, v);
    const hu = .62 * (vv > 0 ? 1 - .3 * vv * vv : 1);
    const e = Math.hypot(u / hu, vv);
    let d = 0, hot = 0;
    if (e > 1.35) return null;
    // contorno e riempimento
    const dc = Math.abs(e - 1), sp = Math.max(.045, fine * 1.3);
    if (dc < sp) d = Math.max(d, .95 * (1 - dc / sp * .5));
    if (e < 1) d = Math.max(d, .04 + .09 * Math.max(0, Math.min(1, .55 - u * .55 - vv * .22)));
    else d = Math.max(d, .28 * Math.exp(-(e - 1) * 9));
    // occhi
    for (const s of [-1, 1]) {
      const eu = (u - s * .29) / .15, apri = (1 - F.blink) * (stato === 'ascolto' ? 1.2 : 1);
      const ev = (vv + .22) / (.062 * apri + .004), ee = Math.hypot(eu, ev);
      if (ee < 1) { d = Math.max(d, ee > 1 - Math.max(.28, fine * 3) ? .95 : .3); }
      if (F.blink > .75 && Math.abs(vv + .22) < Math.max(.012, fine * .8) && Math.abs(eu) < 1) d = Math.max(d, .95);
      if (apri > .3) {
        const dp = Math.hypot(u - s * .29 - F.px * .045, vv + .22 - F.py * .02);
        if (dp < Math.max(.036, fine * .9)) { d = 1; hot = 1; }
      }
      // sopracciglia
      const bx = (u - s * .3) / .17, by = vv + .4 + F.sopr * .05 - s * bx * .0 - Math.abs(bx) * .02 + (bx * s) * -.015;
      if (Math.abs(bx) < 1 && Math.abs(by) < Math.max(.017, fine * .8)) d = Math.max(d, .8);
    }
    // naso
    if (vv > -.14 && vv < .13 && Math.abs(u - .035) < Math.max(.016, fine * .8)) d = Math.max(d, .5);
    for (const s of [-1, 1]) if (Math.hypot(u - s * .075, vv - .155) < Math.max(.03, fine * 1.2)) d = Math.max(d, .85);
    if (vv > .14 && vv < .19 && Math.abs(u) < .075) d = Math.max(d, .22);
    // bocca
    const w = .25 * bocca.w, xx = u / w;
    if (Math.abs(xx) < 1.18 && Math.abs(vv - .5) < .2) {
      const T = Math.max(.016, fine * .85), q = Math.max(0, 1 - xx * xx), forma = Math.pow(q, .85 - .35 * bocca.r);
      const h = bocca.o * .13 * (1 - bocca.p), cy = .5 + .012 * xx * xx * (1 - bocca.r) * -1;
      const yU = cy - h * forma - .012, yL = cy + h * forma * 1.05 + .012;
      if (h < .006) {
        if (Math.abs(xx) < 1 && Math.abs(vv - cy) < T * 1.1) d = Math.max(d, 1);
      } else {
        if (Math.abs(xx) < 1 && Math.abs(vv - yU) < T) d = Math.max(d, 1);
        if (Math.abs(xx) < 1 && Math.abs(vv - (yL + .008)) < T * 1.3) d = Math.max(d, 1);
        if (Math.abs(xx) < 1 && vv > yU && vv < yL) {
          d = Math.min(d, .05);
          if (bocca.t && vv < yU + Math.max(.045, fine * 1.8)) { d = 1; hot = 1; }
          if (bocca.o > .55 && vv > yL - .035) d = Math.max(d, .3);
        }
      }
      if (bocca.f && Math.abs(xx) < .8 && vv > yU - .005 && vv < yU + Math.max(.04, fine * 1.8)) { d = 1; hot = 1; }
      if (Math.abs(Math.abs(xx) - 1) < .08 && Math.abs(vv - cy) < T * 1.2) d = Math.max(d, 1);
      if (Math.abs(xx) < 1 && Math.abs(vv - (yL + .06 * forma + .02)) < .012) d = Math.max(d, .35);
    }
    return [d, hot];
  }

  function disegnaRete(c) {
    const pos = rete.nodi.map(n => { const a = n.id * 2.39996, r = c.R * (1.3 + (n.id % 6) * .13); return [c.cx + Math.cos(a) * r * 1.25, c.cy + Math.sin(a) * r * .8]; });
    x.lineWidth = 1; x.strokeStyle = colore;
    for (const [i, j] of rete.legami) { x.globalAlpha = .09; x.beginPath(); x.moveTo(...pos[i]); x.lineTo(...pos[j]); x.stroke(); }
    const accese = performance.now() < accesiFino;
    rete.nodi.forEach((n, i) => {
      const lui = accese && accesi.has(n.id);
      x.globalAlpha = lui ? 1 : .35; x.fillStyle = lui ? '#ffb347' : colore;
      x.beginPath(); x.arc(pos[i][0], pos[i][1], lui ? 5 : 2.2, 0, 6.3); x.fill();
    });
  }

  function aggiornaVolto(dt) {
    const t = tempo;
    // battito di ciglia
    if (t > prossimoBattito) { battitoInizio = t; prossimoBattito = t + 2.5 + Math.random() * 4; }
    const bt = (t - battitoInizio) / .22;
    F.blink = stato === 'muto' ? 1 : bt >= 0 && bt <= 1 ? Math.sin(bt * Math.PI) : 0;
    // sguardo
    const px = stato === 'elabora' ? Math.sin(t * 2.4) : Math.sin(t * .5) * .3, py = stato === 'elabora' ? -.4 : Math.cos(t * .7) * .2;
    F.px += (px - F.px) * Math.min(1, dt * 8); F.py += (py - F.py) * Math.min(1, dt * 8);
    const sopr = stato === 'ascolto' ? 1 : stato === 'parla' ? Math.sin(t * 5) * .4 : stato === 'elabora' ? -.3 : 0;
    F.sopr += (sopr - F.sopr) * Math.min(1, dt * 6);
    const incl = stato === 'ascolto' ? .06 : stato === 'muto' ? -.03 : Math.sin(t * .5) * .025;
    F.inclina += (incl - F.inclina) * Math.min(1, dt * 3);
    F.buio += ((stato === 'muto' ? .45 : 1) - F.buio) * Math.min(1, dt * 3);
    // bocca: verso la forma del momento
    const b = bersaglioBocca(), k = Math.min(1, dt * (stato === 'parla' ? 22 : 8));
    for (const n of ['o', 'w', 'r', 't', 'f', 'p']) bocca[n] += (b[n] - bocca[n]) * k;
  }

  function disegna(ms) {
    const dt = Math.min((ms - ultimo) / 1000, .1); ultimo = ms; tempo += dt;
    x.clearRect(0, 0, W, H);
    const c = centro(), { R } = c;
    aggiornaVolto(dt);
    disegnaRete(c);
    CS = Math.max(6, Math.round(R / 40)); costruisciAtlante();
    const { sheet, dim } = atlante;
    // la faccia fluttua: ondeggia piano e si inclina appena
    const fx = c.cx + Math.sin(tempo * .6) * R * .035, fy = c.cy + Math.sin(tempo * .9) * R * .04;
    const co = Math.cos(F.inclina + Math.sin(tempo * .4) * .015), si = Math.sin(F.inclina + Math.sin(tempo * .4) * .015);
    const jaw = bocca.o * .17 * (1 - bocca.p), respiro = 1 + Math.sin(tempo * 1.3) * .006;
    const x0 = Math.floor((fx - R * .85) / CS), x1 = Math.ceil((fx + R * .85) / CS);
    const y0 = Math.floor((fy - R * 1.2) / CS), y1 = Math.ceil((fy + R * 1.45) / CS);
    const cifra = CS;
    for (let j = y0; j <= y1; j++) for (let i = x0; i <= x1; i++) {
      const sx = i * CS + CS / 2, sy = j * CS + CS / 2;
      const dx = (sx - fx) / (R * respiro), dy = (sy - fy) / (R * respiro);
      const u = dx * co + dy * si, v = -dx * si + dy * co;
      const r = campo(u, v, jaw, CS / R); if (!r) continue;
      let d = r[0] * F.buio; if (d < .06) continue;
      if (d < .9) d *= .8 + .2 * Math.sin(tempo * 3 + ash(i, j) * 40);
      const liv = Math.max(0, Math.min(7, Math.ceil(d * 8) - 1));
      const cf = ((ash(i, j) * 3 + tempo * (.4 + ash(j, i) * 2.2)) | 0) & 1;
      x.drawImage(sheet, liv * dim, (r[1] * 2 + cf) * dim, dim, dim, i * CS, j * CS, cifra, cifra);
    }
    requestAnimationFrame(disegna);
  }
  requestAnimationFrame(disegna);

  return {
    stato(s) { stato = s; aggiornaColore(); if (s !== 'parla') parlato = null; },
    colori() { aggiornaColore(); },
    livello() {},
    rete(r) { rete = r; },
    accendi(ids) { accesi = new Set(ids); accesiFino = performance.now() + 15000; },
    // frazione(): quanto del testo è già stato pronunciato (0..1), letto a ogni fotogramma
    labbra(testo, frazione) { const v = visemi(testo); parlato = { chiavi: v.chiavi, tot: v.tot, frazione }; },
    fineLabbra() { parlato = null; },
  };
})();

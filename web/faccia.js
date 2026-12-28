// La scena di sfondo: un reattore di anelli fatti soltanto di cifre 0 e 1 che ruotano; il nucleo pulsa seguendo le sillabe di quello che dice. Intorno, la rete degli appunti.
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

  // ------------------------------------------------------------------------------------ il reattore ---
  // Anelli di cifre 0 e 1 che ruotano. Al centro un nucleo che pulsa: quando Ultron parla segue le sillabe (la stessa bocca di prima
  // guida l'ampiezza), quando ascolta gli anelli si allargano, quando elabora una luce li percorre, da muto si spengono.
  const PIANO = (navigator.hardwareConcurrency || 4) <= 4;          // PC datati: 30 fotogrammi al secondo bastano
  let saltato = false;
  const F = { blink: 0, px: 0, py: 0, sopr: 0, buio: 1, yaw: 0, pitch: 0, roll: 0, scala: 1, amp: 0, giro: 0, vel: 1 };
  let mira = { x: 0, y: 0 }, ultimaMira = 0, prossimoBattito = 2, battitoInizio = -9;
  const ANELLI = [
    { r: 1.0, n: 140, v: .12, f: .085, a: .55, tratti: 4 },
    { r: .84, n: 108, v: -.2, f: .075, a: .7, tratti: 0 },
    { r: .68, n: 80, v: .34, f: .07, a: .8, tratti: 3 },
    { r: .52, n: 56, v: -.5, f: .065, a: .9, tratti: 0 },
  ];
  const NUCLEO = [{ r: .1, n: 8 }, { r: .2, n: 16 }, { r: .3, n: 24 }, { r: .4, n: 32 }];
  function disegna(ms) {
    if (PIANO && (saltato = !saltato)) { requestAnimationFrame(disegna); return; }
    const dt = Math.min((ms - ultimo) / 1000, .1); ultimo = ms; tempo += dt;
    x.clearRect(0, 0, W, H);
    const c = centro(), { R } = c;
    aggiornaVolto(dt);
    disegnaRete(c);
    const fx = c.cx + F.px * R * .03, fy = c.cy + Math.sin(tempo * .9) * R * .015 + F.py * R * .03;
    const S = R * .74 * F.scala * (1 + F.amp * .04);
    const fs = Math.max(8, Math.round(R / 24));
    x.font = `600 ${fs}px ui-monospace,Menlo,Consolas,monospace`; x.textAlign = 'center'; x.textBaseline = 'middle';
    F.giro += dt * F.vel;
    const sweep = (stato === 'elabora' ? tempo * 3.2 : tempo * .8) % (Math.PI * 2);
    const luce = (ang) => { let d = Math.abs(((ang - sweep) % (Math.PI * 2) + Math.PI * 3) % (Math.PI * 2) - Math.PI); return Math.max(0, 1 - d / .9); };
    const cifra = (px, py, a, bianco, k) => {
      const c01 = ((ash(k, 7) * 3 + tempo * (.25 + ash(7, k) * 1.4)) | 0) & 1;
      x.globalAlpha = Math.min(1, a * F.buio); x.fillStyle = bianco ? '#ffffff' : colore; x.fillText(c01 ? '1' : '0', px, py);
    };
    for (let i = 0; i < ANELLI.length; i++) {
      const A = ANELLI[i], r = S * A.r * (1 + (stato === 'ascolto' ? .05 : 0) + F.amp * .03 * (i + 1) / 4);
      for (let k = 0; k < A.n; k++) {
        const ang = k / A.n * Math.PI * 2 + F.giro * A.v;
        if (A.tratti) { const s = (k / A.n * A.tratti) % 1; if (s < .12) continue; }     // spazi tra i tratti
        const l = luce(ang);
        cifra(fx + Math.cos(ang) * r, fy + Math.sin(ang) * r, A.a * (.72 + .28 * Math.sin(ang * 3 + tempo)) * .95 + l * .5, l > .55, k + i * 100);
      }
    }
    // il nucleo: più grande e luminoso quando parla
    const amp = F.amp;
    for (let i = 0; i < NUCLEO.length; i++) {
      const N = NUCLEO[i];
      for (let k = 0; k < N.n; k++) {
        const ang = k / N.n * Math.PI * 2 + F.giro * (i % 2 ? -.9 : .9);
        const onda = 1 + amp * .55 * Math.sin(ang * (3 + i) + tempo * 9) + amp * .25;
        const r = S * N.r * onda * (1 + Math.sin(tempo * 1.6 + i) * .03);
        cifra(fx + Math.cos(ang) * r, fy + Math.sin(ang) * r, .55 + amp * .45 + (i === 0 ? .2 : 0), amp > .45 && i < 2, k + i * 37 + 500);
      }
    }
    cifra(fx, fy, .9 + amp * .1, true, 999);
    requestAnimationFrame(disegna);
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
    if (performance.now() - ultimaMira > 4000) { mira.x *= 1 - Math.min(1, dt * 1.2); mira.y *= 1 - Math.min(1, dt * 1.2); }
    if (t > prossimoBattito) { battitoInizio = t; prossimoBattito = t + 2.5 + Math.random() * 4; }
    const bt = (t - battitoInizio) / .22;
    F.blink = stato === 'muto' ? 1 : bt >= 0 && bt <= 1 ? Math.sin(bt * Math.PI) : 0;
    const px = stato === 'elabora' ? Math.sin(t * 2.4) : mira.x * .9 + Math.sin(t * .5) * .15, py = stato === 'elabora' ? -.5 : mira.y * .8 + Math.cos(t * .7) * .1;
    F.px += (px - F.px) * Math.min(1, dt * 8); F.py += (py - F.py) * Math.min(1, dt * 8);
    const sopr = stato === 'ascolto' ? 1 : stato === 'parla' ? Math.sin(t * 5) * .4 : stato === 'elabora' ? -.3 : 0;
    F.sopr += (sopr - F.sopr) * Math.min(1, dt * 6);
    const k3 = Math.min(1, dt * 3);
    F.yaw += (mira.x * .35 - F.yaw) * k3; F.pitch += ((mira.y * .2 + (stato === 'muto' ? .12 : stato === 'ascolto' ? -.04 : 0)) - F.pitch) * k3;
    F.roll += (((stato === 'ascolto') ? .06 : 0) - F.roll) * k3;
    F.scala += (((stato === 'ascolto') ? 1.04 : 1) - F.scala) * k3;
    F.buio += ((stato === 'muto' ? .45 : 1) - F.buio) * k3;
    const b = bersaglioBocca(), k = Math.min(1, dt * (stato === 'parla' ? 22 : 8));
    for (const nm of ['o', 'w', 'r', 't', 'f', 'p']) bocca[nm] += (b[nm] - bocca[nm]) * k;
    F.amp += ((stato === 'parla' ? Math.min(1, bocca.o * 1.1) : stato === 'ascolto' ? .25 + .1 * Math.sin(t * 5) : 0) - F.amp) * Math.min(1, dt * 14);
    F.vel += ((({ elabora: 3, ascolto: 1.6, parla: 1.3, muto: .2 })[stato] || 1) - F.vel) * Math.min(1, dt * 3);
  }

  requestAnimationFrame(disegna);

  return {
    stato(s) { stato = s; aggiornaColore(); if (s !== 'parla') parlato = null; },
    colori() { aggiornaColore(); },
    livello() {},
    mira(nx, ny) { ultimaMira = performance.now(); mira.x = Math.max(-1, Math.min(1, nx)); mira.y = Math.max(-1, Math.min(1, ny)); },
    rete(r) { rete = r; },
    accendi(ids) { accesi = new Set(ids); accesiFino = performance.now() + 15000; },
    // frazione(): quanto del testo è già stato pronunciato (0..1), letto a ogni fotogramma
    labbra(testo, frazione) { const v = visemi(testo); parlato = { chiavi: v.chiavi, tot: v.tot, frazione }; },
    fineLabbra() { parlato = null; },
  };
})();

// La scena di sfondo: una sfera dorata di cifre 0 e 1 con orbite, satelliti e barre di spettro; pulsa seguendo le sillabe di quello che dice. Intorno, la rete degli appunti.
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

  // ---------------------------------------------------------------------------------- la sfera dorata ---
  const PIANO = (navigator.hardwareConcurrency || 4) <= 4;          // PC datati: 30 fotogrammi al secondo bastano
  let saltato = false;
  const F = { blink: 0, px: 0, py: 0, sopr: 0, buio: 1, yaw: 0, pitch: 0, roll: 0, scala: 1, amp: 0, giro: 0, vel: 1 };
  let mira = { x: 0, y: 0 }, ultimaMira = 0, prossimoBattito = 2, battitoInizio = -9;
  // La sfera dorata: un globo di cifre che gira, orbite con satelliti, raggi di energia, barre di spettro e tacche tutt'intorno.
  const ORO = '#ffcc3a', CHIARO = '#fff3cf', AZZ = '#4ab8ff';
  const ORBITE = [{ r: 1.34, t: .32, ph: 0, col: AZZ, v: .5 }, { r: 1.5, t: -.26, ph: 2, col: ORO, v: -.38 }, { r: 1.64, t: .2, ph: 4, col: AZZ, v: .28 }, { r: 1.25, t: -.4, ph: 1, col: ORO, v: .62 }];
  const RIGHE = []; for (let la = -84; la <= 84; la += 7) RIGHE.push(la);
  let qual = 1, fpsMedio = 60;
  function disegna(ms) {
    if (PIANO && (saltato = !saltato)) { requestAnimationFrame(disegna); return; }
    const dt = Math.min((ms - ultimo) / 1000, .1); ultimo = ms; tempo += dt;
    fpsMedio += (1 / Math.max(dt, .001) - fpsMedio) * .05; qual = fpsMedio < 28 ? .55 : fpsMedio < 45 ? .8 : 1;       // se il telefono fatica, meno cifre
    x.clearRect(0, 0, W, H);
    const c = centro(), { R } = c;
    aggiornaVolto(dt);
    disegnaRete(c);
    const fx = c.cx + F.px * R * .03, fy = c.cy + Math.sin(tempo * .9) * R * .012 + F.py * R * .03;
    const U = R * .86 * F.scala, amp = F.amp, buio = F.buio;
    F.giro += dt * F.vel;
    const elabora = stato === 'elabora', ascolta = stato === 'ascolto', parla = stato === 'parla', muto = stato === 'muto';
    const vivo = muto ? .35 : 1;
    // alone
    x.globalCompositeOperation = 'lighter';
    let g = x.createRadialGradient(fx, fy, 0, fx, fy, U * 1.3);
    g.addColorStop(0, `rgba(255,204,58,${(.18 + amp * .22 + (ascolta ? .08 : 0)) * vivo * buio})`); g.addColorStop(1, 'rgba(255,204,58,0)');
    x.fillStyle = g; x.fillRect(fx - U * 1.4, fy - U * 1.4, U * 2.8, U * 2.8);
    // barre di spettro tutt'intorno
    const NB = Math.round(150 * qual), rb = U * 1.02;
    x.lineWidth = Math.max(1.2, U * 2 * Math.PI / NB * .3); x.lineCap = 'butt';
    for (let k = 0; k < NB; k++) {
      const A = k / NB * Math.PI * 2, base = .008 + .006 * Math.sin(k * .43 + tempo * .8) + (ascolta ? .012 : 0);
      const viva = parla ? amp * (.07 + .05 * Math.sin(k * .7 + tempo * 11) + .04 * Math.sin(k * 1.9 - tempo * 7)) : 0;
      const h = U * Math.max(.01, base + Math.max(0, viva)), ca = Math.cos(A), sa = Math.sin(A);
      x.strokeStyle = k % 4 ? ORO : AZZ; x.globalAlpha = (.55 + .3 * (viva > .05)) * vivo * buio;
      x.beginPath(); x.moveTo(fx + ca * rb, fy + sa * rb); x.lineTo(fx + ca * (rb + h), fy + sa * (rb + h)); x.stroke();
    }
    // tacche e segmenti
    x.lineWidth = 1.2; x.strokeStyle = ORO; x.globalAlpha = .55 * vivo * buio;
    for (let k = 0; k < 200; k++) { const A = k / 200 * Math.PI * 2 + F.giro * .02, l = k % 10 ? U * .018 : U * .045, r1 = U * .97; x.beginPath(); x.moveTo(fx + Math.cos(A) * r1, fy + Math.sin(A) * r1); x.lineTo(fx + Math.cos(A) * (r1 - l), fy + Math.sin(A) * (r1 - l)); x.stroke(); }
    x.lineWidth = Math.max(2.5, U * .018); const NS = 40, att = Math.round(NS * (.55 + .4 * Math.min(1, amp + (ascolta ? .4 : 0) + (elabora ? .5 : 0))));
    for (let i = 0; i < NS; i++) { x.globalAlpha = (i < att ? .95 : .2) * vivo * buio; x.strokeStyle = i < att ? ORO : '#8a6a10'; x.beginPath(); x.arc(fx, fy, U * .93, i / NS * Math.PI * 2 + F.giro * .05, (i + .88) / NS * Math.PI * 2 + F.giro * .05); x.stroke(); }
    x.globalAlpha = .5 * vivo * buio; x.lineWidth = 1; x.strokeStyle = AZZ; x.beginPath(); x.arc(fx, fy, U * .85, 0, Math.PI * 2); x.stroke();
    x.globalCompositeOperation = 'source-over';
    x.textAlign = 'center'; x.textBaseline = 'middle';
    let fontAtt = 0, fillAtt = '';
    const dig = (px, py, fs, col, a, k) => {
      const f = Math.round(fs); if (f !== fontAtt) { fontAtt = f; x.font = `600 ${f}px ui-monospace,Menlo,Consolas,monospace`; }
      if (col !== fillAtt) { fillAtt = col; x.fillStyle = col; }
      x.globalAlpha = Math.min(1, a * buio * vivo);
      x.fillText(((ash(k, 7) * 3 + tempo * (.2 + ash(7, k) * 1.3)) | 0) & 1 ? '1' : '0', px, py);
    };
    // la sfera
    const Rg = U * .56 * (1 + amp * .045), rot = F.giro * .42, tilt = -.2, ct = Math.cos(tilt), st = Math.sin(tilt);
    const sweep = elabora ? (tempo * 2.6) % (Math.PI * 2) : -9;
    for (let ri = 0; ri < RIGHE.length; ri++) {
      const la = RIGHE[ri] * Math.PI / 180, cl = Math.cos(la), sl = Math.sin(la), n = Math.max(6, Math.round(Rg * cl / (U * .0125) * qual));
      for (let k = 0; k < n; k++) {
        const lo = k / n * Math.PI * 2 + rot + ri * .13, X = Rg * cl * Math.sin(lo), Y0 = Rg * sl, Z0 = Rg * cl * Math.cos(lo);
        const Y = Y0 * ct - Z0 * st, Z = (Y0 * st + Z0 * ct) / Rg;
        if (Z < -.06) continue;
        let a = .22 + .8 * Z, bianco = Z > .84;
        if (elabora) { const d = Math.abs(((lo - sweep) % 6.283 + 9.425) % 6.283 - 3.1416); if (d < .5) { a += (1 - d / .5) * .7; bianco = true; } }
        if (parla) a += amp * .25 * Z;
        dig(fx + X, fy - Y, U * (.028 + .028 * Z), bianco ? CHIARO : ORO, a, ri * 97 + k);
      }
    }
    // le orbite, con il satellite
    for (let oi = 0; oi < ORBITE.length; oi++) {
      const O = ORBITE[oi], r = U * O.r * .62 * (1 + (ascolta ? .04 : 0) + amp * .02), n = Math.round(110 * qual), sat = O.ph + tempo * O.v * (elabora ? 3 : 1) * 1.2;
      for (let k = 0; k < n; k++) {
        const A = k / n * Math.PI * 2 + O.ph, f = (Math.sin(A + F.giro * O.v * .3) + 1) / 2, d = Math.abs(((A - sat) % 6.283 + 9.425) % 6.283 - 3.1416);
        dig(fx + Math.cos(A) * r, fy + Math.sin(A) * r * O.t * 2.2, U * (.022 + .016 * f), f > .55 ? CHIARO : O.col, .22 + .65 * f + (d < .5 ? .5 : 0), oi * 311 + k);
      }
      const px = fx + Math.cos(sat) * r, py = fy + Math.sin(sat) * r * O.t * 2.2;
      x.globalCompositeOperation = 'lighter';
      const gg = x.createRadialGradient(px, py, 0, px, py, U * .06); gg.addColorStop(0, 'rgba(255,255,255,.95)'); gg.addColorStop(1, 'rgba(255,255,255,0)');
      x.globalAlpha = vivo * buio; x.fillStyle = gg; x.fillRect(px - U * .06, py - U * .06, U * .12, U * .12); fillAtt = ''; x.globalCompositeOperation = 'source-over';
    }
    // raggi di energia: dalla sfera verso l'esterno quando ascolta, elabora o parla
    const forza = Math.max(parla ? amp : 0, ascolta ? .5 : 0, elabora ? .6 : 0);
    if (forza > .05) {
      x.globalCompositeOperation = 'lighter';
      for (let i = 0; i < 7; i++) {
        const A = i / 7 * Math.PI * 2 + F.giro * .3 + Math.sin(tempo * .7 + i) * .2, r0 = Rg * .95, r1 = U * (.85 + .1 * Math.sin(tempo * 3 + i));
        x.strokeStyle = i % 2 ? AZZ : ORO; x.lineWidth = 1.4; x.globalAlpha = forza * .6 * buio;
        x.beginPath(); x.moveTo(fx + Math.cos(A) * r0, fy + Math.sin(A) * r0); x.lineTo(fx + Math.cos(A) * r1, fy + Math.sin(A) * r1); x.stroke();
      }
      x.globalCompositeOperation = 'source-over';
    }
    x.globalAlpha = 1;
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

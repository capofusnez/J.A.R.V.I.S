// La scena di sfondo: una testa 3D che fluttua e segue il puntatore, fatta soltanto di cifre 0 e 1 minuscole. Quando parla muove la bocca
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

  // ------------------------------------------------------------------------------- la testa in 3D ---
  // Una testa umana vera (scansione di Lee Perry-Smith, CC-BY 3.0): circa 100 mila punti di superficie con normale e
  // occlusione. Ogni punto è una cifra: ruota nello spazio, è illuminato e il più vicino copre gli altri. Per parlare si
  // sposta la mascella e si muovono le labbra; dietro compaiono interno della bocca, denti e lingua.
  const F = { blink: 0, px: 0, py: 0, sopr: 0, buio: 1, yaw: 0, pitch: 0, roll: 0, scala: 1 };
  let prossimoBattito = 2, battitoInizio = -9, mira = { x: 0, y: 0 }, ultimaMira = 0;
  const MX = -.08, SEAM = .47, HW = .72, CERNIERA = [1.3, .2], OCCHIO_Y = 1.67, OCCHI_X = [MX - .63, MX + .63];
  let NP = 0, OX, OY, OZ, ONX, ONY, ONZ, OAO, CX, CY, CZ, CNX, CNY, CNZ, MATP, GRP, regione = new Int32Array(0), pronta = false, chiaveBocca = '';

  function carica() {
    fetch('/testa.bin').then(r => r.arrayBuffer()).then(buf => {
      const n = new DataView(buf).getUint32(0, true);
      const pos = new Int16Array(buf, 4, n * 3), nor = new Int8Array(buf, 4 + n * 6, n * 3), ao = new Uint8Array(buf, 4 + n * 9, n);
      const ex = [];                                                        // interno della bocca: cavità, denti, lingua
      const aggiungi = (px, py, pz, mat, g) => ex.push([px, py, pz, mat, g]);
      for (let px = -HW * .98; px <= HW * .98; px += .028) for (let py = SEAM - .62; py <= SEAM + .45; py += .028) {
        const xn = (px - MX) / HW; if (Math.abs(xn) > 1) continue;
        aggiungi(px, py, 1.62 + .22 * Math.cos(xn * 1.4) - .2 * Math.max(0, SEAM - .1 - py), 1, py < SEAM ? 1 : 0);
      }
      for (let px = -HW * .62; px <= HW * .62; px += .024) for (let py = SEAM - .13; py <= SEAM + .22; py += .024) {
        const xn = (px - MX) / (HW * .62); if (Math.abs(xn) > 1) continue;
        aggiungi(px, py, 2.08 - .42 * xn * xn, 2, 0);
      }
      for (let px = -HW * .55; px <= HW * .55; px += .024) for (let py = SEAM - .36; py <= SEAM - .08; py += .024) {
        const xn = (px - MX) / (HW * .55); if (Math.abs(xn) > 1) continue;
        aggiungi(px, py, 2.02 - .4 * xn * xn, 2, 1);
      }
      for (let px = -HW * .42; px <= HW * .42; px += .03) for (let py = SEAM - .5; py <= SEAM - .22; py += .03) {
        const xn = (px - MX) / (HW * .42); if (Math.abs(xn) > 1) continue;
        aggiungi(px, py, 1.78 - .2 * xn * xn, 3, 1);
      }
      NP = n + ex.length;
      const f = () => new Float32Array(NP);
      OX = f(); OY = f(); OZ = f(); ONX = f(); ONY = f(); ONZ = f(); OAO = f(); CX = f(); CY = f(); CZ = f(); CNX = f(); CNY = f(); CNZ = f();
      MATP = new Uint8Array(NP); GRP = new Uint8Array(NP);
      for (let i = 0; i < n; i++) { OX[i] = pos[i * 3] / 7000; OY[i] = pos[i * 3 + 1] / 7000; OZ[i] = pos[i * 3 + 2] / 7000; ONX[i] = nor[i * 3] / 127; ONY[i] = nor[i * 3 + 1] / 127; ONZ[i] = nor[i * 3 + 2] / 127; OAO[i] = ao[i] / 255; }
      ex.forEach((p, k) => { const i = n + k; OX[i] = p[0]; OY[i] = p[1]; OZ[i] = p[2]; ONZ[i] = 1; MATP[i] = p[3]; GRP[i] = p[4]; OAO[i] = p[3] === 1 ? 1 : 0; });
      const reg = [];
      for (let i = 0; i < NP; i++) if (i >= n || (Math.abs(OX[i] - MX) < 1.5 && OY[i] > -1.5 && OY[i] < 1.1 && OZ[i] > .7)) reg.push(i);
      regione = Int32Array.from(reg);
      CX.set(OX); CY.set(OY); CZ.set(OZ); CNX.set(ONX); CNY.set(ONY); CNZ.set(ONZ);
      pronta = true; chiaveBocca = '';
    }).catch(() => {});
  }
  carica();

  // Sposta i punti della parte bassa del volto secondo la forma della bocca.
  function deforma() {
    const jaw = bocca.o * .24 * (1 - bocca.p * .9);
    const chiave = [jaw, bocca.o, bocca.w, bocca.r, bocca.p].map(v => (+v).toFixed(2)).join();
    if (chiave === chiaveBocca) return; chiaveBocca = chiave;
    const cj = Math.cos(jaw), sj = Math.sin(jaw), o = bocca.o, w = bocca.w, r = bocca.r, p = bocca.p;
    for (let a = 0; a < regione.length; a++) {
      const i = regione[a], g = GRP[i], mat = MATP[i];
      let px = OX[i], py = OY[i], pz = OZ[i], nx = ONX[i], ny = ONY[i], nz = ONZ[i];
      const dxm = px - MX, adx = Math.abs(dxm);
      // peso della mascella: 1 sotto la bocca, 0 sopra; si spegne sul collo e ai lati del volto
      let wj = mat ? (mat === 1 ? (g ? .7 : .25) : g ? 1 : 0) : liscia(.6, .28, py) * liscia(-1.5, -.7, py) * liscia(1.5, 1.05, adx);
      if (wj > 0) {
        const dy = py - CERNIERA[0], dz = pz - CERNIERA[1];
        const ry = CERNIERA[0] + dy * cj - dz * sj, rz = CERNIERA[1] + dy * sj + dz * cj;
        const oy = py; py += wj * (ry - py); pz += wj * (rz - pz);
        const rny = ny * cj - nz * sj, rnz = ny * sj + nz * cj; ny += wj * (rny - ny); nz += wj * (rnz - nz);
        if (oy < -5) py = oy;
      }
      if (!mat) {
        const xn = dxm / HW, lat = Math.max(0, 1 - xn * xn * .55), gy = Math.exp(-Math.pow((OY[i] - SEAM) / .36, 2)), glat = liscia(1.45, .95, adx);
        if (OY[i] > SEAM) py += o * .2 * liscia(.98, .5, OY[i]) * lat;                   // il labbro superiore sale
        else py -= o * .05 * liscia(.1, .46, OY[i]) * lat;                                // quello inferiore scende un po' di più
        px = MX + (px - MX) * (1 + (w - 1) * gy * glat);                                  // angoli: larga (e, i) o stretta (o, u)
        pz += r * .32 * gy * glat * Math.max(0, 1 - Math.abs(xn));                        // labbra in avanti per o, u
        py = SEAM + (py - SEAM) * (1 - .22 * r * gy * glat);
        py -= p * .02 * gy;
      } else if (g === 0 && mat === 2) {
        py += o * .12; px = MX + (px - MX) * (1 + (w - 1) * .6); pz += r * .2;            // i denti di sopra seguono il labbro
      }
      CX[i] = px; CY[i] = py; CZ[i] = pz; CNX[i] = nx; CNY[i] = ny; CNZ[i] = nz;
    }
  }

  const LUCE = (() => { const l = Math.hypot(-.22, .18, .95); return [-.22 / l, .18 / l, .95 / l]; })();
  // luminosità del materiale: occhi dipinti sulle palpebre (si aprono e si chiudono). Ritorna [moltiplicatore, luminoso]
  function materiale(px, py, mat) {
    if (mat === 1) return [.04, 0];
    if (mat === 2) return [1.45, 1];
    if (mat === 3) return [.5, 0];
    if (F.blink < .85) for (const ex of OCCHI_X) {
      const dx = px - ex, dy = py - OCCHIO_Y;
      if (Math.abs(dx) < .42 && Math.abs(dy) < .22) {
        const apri = Math.max(.05, 1 - F.blink * 1.15), e = Math.pow(dx / .36, 2) + Math.pow(dy / (.13 * apri), 2);
        if (e < 1) {
          const di = Math.hypot(dx - F.px * .09, dy - F.py * .035);
          if (Math.hypot(dx + .05 - F.px * .09, dy - .06 - F.py * .035) < .026) return [1.8, 1];
          if (di < .045) return [.1, 0];
          if (di < .125) return [1.2, 1];
          return [e > .7 ? .3 : .75, 0];
        }
      }
    }
    return [1, 0];
  }

  const cols = () => Math.ceil(W / CS) + 2;
  let zbuf = new Float32Array(1), vinc = new Int32Array(1);
  const PIANO = (navigator.hardwareConcurrency || 4) <= 4;          // PC datati: 30 fotogrammi al secondo bastano
  let saltato = false;

  function disegna(ms) {
    if (PIANO && (saltato = !saltato)) { requestAnimationFrame(disegna); return; }
    const dt = Math.min((ms - ultimo) / 1000, .1); ultimo = ms; tempo += dt;
    x.clearRect(0, 0, W, H);
    const c = centro(), { R } = c;
    aggiornaVolto(dt);
    disegnaRete(c);
    if (!pronta) { requestAnimationFrame(disegna); return; }
    deforma();
    CS = Math.max(4, Math.round(R / 62)); costruisciAtlante();
    const { sheet, dim } = atlante;
    const fx = c.cx + Math.sin(tempo * .6) * R * .02, fy = c.cy + Math.sin(tempo * .9) * R * .025;
    const yaw = F.yaw + Math.sin(tempo * .45) * .06, pit = F.pitch + Math.sin(tempo * .33) * .025, rol = F.roll + Math.sin(tempo * .4) * .01;
    const cy_ = Math.cos(yaw), sy_ = Math.sin(yaw), cp = Math.cos(pit), sp = Math.sin(pit), cr = Math.cos(rol), sr = Math.sin(rol);
    const S = R * .5 * F.scala * (1 + Math.sin(tempo * 1.3) * .003);
    const nc = cols(), nr = Math.ceil(H / CS) + 2, n = nc * nr;
    if (zbuf.length < n) { zbuf = new Float32Array(n); vinc = new Int32Array(n); }
    zbuf.fill(-99, 0, n);
    for (let i = 0; i < NP; i++) {
      if (-CNX[i] * sy_ + CNZ[i] * cy_ < -.25) continue;           // rivolto dall'altra parte
      const px = CX[i] - MX, py = CY[i], pz = CZ[i];
      const X1 = px * cy_ + pz * sy_, Z1 = -px * sy_ + pz * cy_;
      const Y2 = py * cp - Z1 * sp, Z2 = py * sp + Z1 * cp;
      const X3 = X1 * cr - Y2 * sr, Y3 = X1 * sr + Y2 * cr;
      const pr = 1 / (1 - .04 * Z2);
      const ci = Math.floor((fx + X3 * S * pr) / CS), cj = Math.floor((fy - (Y3 - 1.25) * S * pr) / CS);
      if (ci < 0 || cj < 0 || ci >= nc || cj >= nr) continue;
      const q = cj * nc + ci;
      if (Z2 > zbuf[q]) { zbuf[q] = Z2; vinc[q] = i; }
    }
    const fumo = F.buio;
    for (let cj = 0; cj < nr; cj++) for (let ci = 0; ci < nc; ci++) {
      const q = cj * nc + ci; if (zbuf[q] < -50) continue;
      const k = vinc[q];
      const nx = CNX[k], ny = CNY[k], nz = CNZ[k];
      const a1 = nx * cy_ + nz * sy_, b1 = -nx * sy_ + nz * cy_;       // normale ruotata come la testa
      const nY = ny * cp - b1 * sp, nZ = ny * sp + b1 * cp;
      const nX = a1 * cr - nY * sr, nYY = a1 * sr + nY * cr;
      const dif = Math.max(0, nX * LUCE[0] + nYY * LUCE[1] + nZ * LUCE[2]);
      const spec = Math.pow(Math.max(0, nX * LUCE[0] * .5 + nYY * LUCE[1] * .5 + nZ * .9), 24);
      const [mol, caldo] = materiale(OX[k], OY[k], MATP[k]);
      let sh = (.08 + .95 * Math.pow(dif, 1.4) + .35 * Math.pow(1 - Math.max(0, nZ), 3) + .08 * spec) * mol;
      sh *= 1 - OAO[k] * (mol === 1 ? .8 : .3);
      const yy = CY[k]; if (yy < -.9) sh *= Math.max(0, 1 - (-.9 - yy) / 1.25);        // le spalle sfumano
      sh = Math.min(1, Math.max(0, sh)) * fumo;
      if (sh < .1) continue;
      const liv = Math.max(0, Math.min(7, Math.ceil(Math.pow(Math.min(1, sh * 1.15), 1.3) * 8) - 1));
      const cf = ((ash(ci, cj) * 3 + tempo * (.3 + ash(cj, ci) * 1.6)) | 0) & 1;
      x.drawImage(sheet, liv * dim, ((caldo || sh > .8) ? 2 : 0) * dim + cf * dim, dim, dim, ci * CS, cj * CS, CS, CS);
    }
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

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
  // Una testa vera: una mappa di rilievi (altezza z in ogni punto x,y) con ellissoide, naso, occhi, zigomi, labbra, mento e
  // collo. Ogni punto della superficie è una cifra: ruota nello spazio, è illuminato da una luce e il più vicino copre gli altri.
  const F = { blink: 0, px: 0, py: 0, sopr: 0, buio: 1, yaw: 0, pitch: 0, roll: 0, scala: 1 };
  let prossimoBattito = 2, battitoInizio = -9, mira = { x: 0, y: 0 }, ultimaMira = 0;
  const DS = .012, X0 = -.72, Y0 = -1.12, NXG = 121, NYG = 224, YDIN = .3, OF = 6;
  const Z = new Float32Array(NXG * NYG), NXn = new Float32Array(NXG * NYG), NYn = new Float32Array(NXG * NYG), NZn = new Float32Array(NXG * NYG);
  const AO = new Float32Array(NXG * NYG), MAT = new Uint8Array(NXG * NYG);                     // 0 pelle, 1 interno bocca, 2 denti, 3 lingua
  const gau = (dx, sx, dy, sy) => Math.exp(-(dx * dx) / (sx * sx) - (dy * dy) / (sy * sy));
  let chiaveBocca = '';

  function punto(x, y, jaw, m, idx) {
    const yy = y - jaw * liscia(.62, .9, y);
    const a = .64 * (1 - .3 * Math.pow(Math.max(0, yy), 2)), e2 = (x / a) * (x / a) + yy * yy;
    let z = e2 < 1 ? .7 * Math.pow(1 - e2, .5) : -9, mat = 0;
    const an = Math.abs(x);
    const lc = .2 + .34 * liscia(1, 1.5, y);
    if (y > .6 && an < lc) {                                         // collo e spalle
      const zn = .2 * Math.sqrt(1 - (x / lc) * (x / lc)) * liscia(.6, .95, y);
      if (zn > z) z = zn;
    }
    if (z < -5) { Z[idx] = -9; return; }
    if (e2 < 1) {
      // fronte, sopracciglia, occhi
      z += .075 * Math.exp(-Math.pow((yy + .385 - .05 * an) / .06, 2)) * Math.exp(-Math.pow(an / .46, 4));
      for (const s of [-1, 1]) {
        z -= .085 * gau(x - s * .27, .17, yy + .22, .1);
        z += .06 * gau(x - s * .27, .11, yy + .22, .055);
        z += .05 * gau(x - s * .33, .16, yy - .08, .13);        // zigomi
        z -= .02 * gau(x - s * .4, .1, yy - .33, .12);
        z += .06 * gau(x - s * .09, .045, yy - .16, .04);       // ali del naso
        z -= .07 * gau(x - s * .04, .024, yy - .19, .02);      // narici
      }
      const tn = liscia(-.28, .14, yy);
      z += .12 * tn * Math.exp(-Math.pow(x / (.04 + .03 * tn), 2));
      z += .09 * gau(x, .075, yy - .15, .06);
      z -= .02 * gau(x, .03, yy - .33, .08);                      // filtro
      z += .06 * gau(x, .13, yy - .8, .08);                       // mento
      z -= .025 * gau(x, .12, yy - (.64 + jaw * .6), .03);
    }
    // bocca
    if (y > .3 && y < .78 && an < .4) {
      const w = .25 * m.w, xx = x / w;
      if (Math.abs(xx) < 1.5) {
        const f = Math.pow(Math.max(0, 1 - xx * xx), .85 - .35 * m.r), h = m.o * .13 * (1 - m.p), cy = .5 - .012 * Math.min(xx * xx, 1.4);
        const yU = cy - h * f, yL = cy + h * f * 1.05, env = Math.exp(-Math.pow(Math.abs(xx), 4) * .45);
        const protr = .05 * m.r;
        z += (.06 + protr) * Math.exp(-Math.pow((y - (yU - .02)) / .022, 2)) * env;
        z += (.07 + protr) * Math.exp(-Math.pow((y - (yL + .028)) / .03, 2)) * env;
        z -= .03 * gau(Math.abs(xx) - 1.05, .12, y - cy, .035);          // angoli
        if (h > .006 && Math.abs(xx) < 1 && y > yU && y < yL) {
          z = -.16; mat = 1;
          if (m.t && y < yU + .05) { z = -.04; mat = 2; }
          else if (m.o > .55 && y > yL - .07) { z = -.1; mat = 3; }
          else if (m.o > .75 && y > yL - .04) { mat = 2; }
        } else if (h <= .006) z -= .02 * Math.exp(-Math.pow((y - cy) / .008, 2)) * env;
        if (m.f && Math.abs(xx) < .8 && y > yU - .005 && y < yU + .045) { z = Math.max(z, -.02); mat = 2; }
      }
    }
    Z[idx] = z; MAT[idx] = mat;
  }

  function normali(j0, j1) {
    for (let j = Math.max(1, j0); j < Math.min(NYG - 1, j1); j++) for (let i = 1; i < NXG - 1; i++) {
      const k = j * NXG + i; if (Z[k] < -5) continue;
      const zl = Z[k - 1] < -5 ? 0 : Z[k - 1], zr = Z[k + 1] < -5 ? 0 : Z[k + 1], zu = Z[k - NXG] < -5 ? 0 : Z[k - NXG], zd = Z[k + NXG] < -5 ? 0 : Z[k + NXG];
      let nx = -(zr - zl) / (2 * DS), ny = -(zd - zu) / (2 * DS), nz = 1; const l = Math.hypot(nx, ny, nz);
      NXn[k] = nx / l; NYn[k] = ny / l; NZn[k] = nz / l;
      // occlusione: quanto il punto è più basso di ciò che ha intorno (occhiaie, narici, angoli della bocca, sotto le labbra)
      let somma = 0, nn = 0;
      for (const [di, dj] of [[OF, 0], [-OF, 0], [0, OF], [0, -OF], [OF - 1, OF - 1], [1 - OF, 1 - OF], [OF - 1, 1 - OF], [1 - OF, OF - 1]]) {
        const ii = i + di, jj = j + dj; if (ii < 0 || jj < 0 || ii >= NXG || jj >= NYG) continue;
        const zz = Z[jj * NXG + ii]; if (zz < -5) continue; somma += zz; nn++;
      }
      AO[k] = nn ? Math.max(0, Math.min(.9, (somma / nn - Z[k]) * 11)) : 0;
    }
  }
  function costruisciStatica() {
    for (let j = 0; j < NYG; j++) for (let i = 0; i < NXG; i++) punto(X0 + i * DS, Y0 + j * DS, 0, V.rest, j * NXG + i);
    normali(0, NYG);
  }
  costruisciStatica();
  function aggiornaBocca() {
    const jaw = bocca.o * .12 * (1 - bocca.p), chiave = [jaw, bocca.o, bocca.w, bocca.r, bocca.t > .5, bocca.f > .5, bocca.p].map(v => typeof v === 'number' ? v.toFixed(2) : v).join();
    if (chiave === chiaveBocca) return; chiaveBocca = chiave;
    const m = { o: bocca.o, w: bocca.w, r: bocca.r, t: bocca.t > .5, f: bocca.f > .5, p: bocca.p };
    const j0 = Math.floor((YDIN - Y0) / DS), j1 = Math.min(NYG, Math.floor((1.12 - Y0) / DS));
    for (let j = j0; j < j1; j++) for (let i = 0; i < NXG; i++) { MAT[j * NXG + i] = 0; punto(X0 + i * DS, Y0 + j * DS, jaw, m, j * NXG + i); }
    normali(j0 - OF - 1, j1 + OF + 1);
  }

  const LUCE = (() => { const l = Math.hypot(-.04, -.32, .95); return [-.04 / l, -.32 / l, .95 / l]; })();
  const OCCHI = [-1, 1].map(s => s * .27);
  // luminosità del materiale in un punto (occhi, sopracciglia): ritorna [moltiplicatore, luminoso]
  function materiale(x, y, mat) {
    if (mat === 1) return [.05, 0];
    if (mat === 2) return [1.3, 1];
    if (mat === 3) return [.55, 0];
    for (const ex of OCCHI) {
      const dx = x - ex, dy = y + .22, apri = Math.max(0, 1 - F.blink * 1.15);
      if (Math.abs(dx) < .13 && Math.abs(dy) < .06 && apri > .1) {
        const e = Math.pow(dx / .115, 2) + Math.pow(dy / (.05 * apri + .004), 2);
        if (e < 1) {
          const di = Math.hypot(dx - F.px * .03, dy - F.py * .012);
          if (Math.hypot(dx + .02 - F.px * .03, dy + .022 - F.py * .012) < .01) return [1.6, 1];     // riflesso
          if (di < .017) return [.12, 0];                                                               // pupilla
          if (di < .05) return [1.15, 1];                                                               // iride
          return [e > .72 ? .35 : .7, 0];                                                               // bianco e palpebra
        }
      }
      if (F.blink > .5 && Math.abs(dx) < .12 && Math.abs(dy) < .01) return [.4, 0];                   // occhio chiuso
      if (Math.abs(dx) < .17 && Math.abs(y + .385 - .05 * Math.abs(x)) < .024 + F.sopr * 0) return [.38, 0]; // sopracciglio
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
    aggiornaVolto(dt); aggiornaBocca();
    disegnaRete(c);
    CS = Math.max(4, Math.round(R / 70)); costruisciAtlante();
    const { sheet, dim } = atlante;
    // la testa fluttua, si gira piano e segue il puntatore
    const fx = c.cx + Math.sin(tempo * .6) * R * .03, fy = c.cy + Math.sin(tempo * .9) * R * .035;
    const yaw = F.yaw + Math.sin(tempo * .45) * .09, pit = F.pitch + Math.sin(tempo * .33) * .035, rol = F.roll + Math.sin(tempo * .4) * .012;
    const cy_ = Math.cos(yaw), sy_ = Math.sin(yaw), cp = Math.cos(pit), sp = Math.sin(pit), cr = Math.cos(rol), sr = Math.sin(rol);
    const Rs = R * F.scala * (1 + Math.sin(tempo * 1.3) * .004);
    const nc = cols(), nr = Math.ceil(H / CS) + 2, n = nc * nr;
    if (zbuf.length < n) { zbuf = new Float32Array(n); vinc = new Int32Array(n); }
    zbuf.fill(-9, 0, n);
    for (let j = 0; j < NYG; j++) for (let i = 0; i < NXG; i++) {
      const k = j * NXG + i, pz = Z[k]; if (pz < -5) continue;
      const px = X0 + i * DS, py = Y0 + j * DS;
      const X1 = px * cy_ + pz * sy_, Z1 = -px * sy_ + pz * cy_;
      const Y2 = py * cp - Z1 * sp, Z2 = py * sp + Z1 * cp;
      const X3 = X1 * cr - Y2 * sr, Y3 = X1 * sr + Y2 * cr;
      const pr = 1 / (1 - .16 * Z2);
      const sx = fx + X3 * Rs * pr, sy = fy + Y3 * Rs * pr;
      const ci = Math.floor(sx / CS), cj = Math.floor(sy / CS);
      if (ci < 0 || cj < 0 || ci >= nc || cj >= nr) continue;
      const q = cj * nc + ci;
      if (Z2 > zbuf[q]) { zbuf[q] = Z2; vinc[q] = k; }
    }
    const cifra = CS, fumo = F.buio;
    for (let cj = 0; cj < nr; cj++) for (let ci = 0; ci < nc; ci++) {
      const q = cj * nc + ci; if (zbuf[q] < -5) continue;
      const k = vinc[q], i = k % NXG, j = (k / NXG) | 0;
      const px = X0 + i * DS, py = Y0 + j * DS;
      // normale ruotata come la testa
      const nx = NXn[k], ny = NYn[k], nz = NZn[k];
      const a1 = nx * cy_ + nz * sy_, b1 = -nx * sy_ + nz * cy_;
      const a2 = a1 * cr - (ny * cp - b1 * sp) * sr, b2 = a1 * sr + (ny * cp - b1 * sp) * cr, c2 = ny * sp + b1 * cp;
      const dif = Math.max(0, a2 * LUCE[0] + b2 * LUCE[1] + c2 * LUCE[2]);
      const spec = Math.pow(Math.max(0, a2 * (LUCE[0]) * .3 + b2 * (LUCE[1]) * .3 + (c2) * .95), 28);
      const [mol, caldo] = materiale(px, py, MAT[k]);
      const fill = 0;
      let sh = (.06 + .95 * Math.pow(dif, 1.6) + fill + .3 * Math.pow(1 - Math.max(0, c2), 3) + .45 * spec) * mol;
      sh *= 1 - AO[k] * (mol === 1 ? 1 : .35);
      if (py > 1) sh *= 1 - liscia(1, 1.5, py) * .9;               // il collo sfuma
      sh = Math.min(1, Math.max(0, sh)) * fumo;
      if (sh < .12) continue;
      const liv = Math.max(0, Math.min(7, Math.ceil(Math.pow(Math.min(1, sh * 1.2), 1.4) * 8) - 1));
      const cf = ((ash(ci, cj) * 3 + tempo * (.3 + ash(cj, ci) * 1.6)) | 0) & 1;
      x.drawImage(sheet, liv * dim, ((caldo || sh > .74) ? 2 : 0 + 0) * dim + cf * dim, dim, dim, ci * CS, cj * CS, cifra, cifra);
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

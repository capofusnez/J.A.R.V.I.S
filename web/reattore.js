// La scena di sfondo: il «reattore» al centro e, intorno, la rete degli appunti. Disegnata a mano con il canvas.
const Scena = (() => {
  const cv = document.getElementById('scena'), x = cv.getContext('2d');
  const VEL = { standby: .3, ascolto: .8, elabora: 2.4, parla: 1.1, muto: .08 };
  let W = 0, H = 0, DPR = 1, stato = 'standby', fase = 0, ultimo = 0, livello = 0, colore = '#34b3ff';
  let rete = { nodi: [], legami: [] }, accesi = new Set(), accesiFino = 0;

  function misura() {
    DPR = Math.min(devicePixelRatio || 1, 2); W = innerWidth; H = innerHeight;
    cv.width = W * DPR; cv.height = H * DPR; x.setTransform(DPR, 0, 0, DPR, 0, 0);
  }
  addEventListener('resize', misura); misura();

  function aggiornaColore() { colore = getComputedStyle(document.documentElement).getPropertyValue('--c1').trim() || '#34b3ff'; }
  function centro() { const mobile = W < 820; return { cx: W / 2, cy: H * (mobile ? .3 : .46), R: Math.min(W * (mobile ? .35 : .3), H * (mobile ? .22 : .33)) }; }
  function arco(cx, cy, r, a0, a1, sp, al) { x.beginPath(); x.arc(cx, cy, r, a0, a1); x.lineWidth = sp; x.globalAlpha = al; x.strokeStyle = colore; x.stroke(); }
  function posNodo(n, c) { const a = n.id * 2.39996, r = c.R * (1.3 + (n.id % 6) * .13); return [c.cx + Math.cos(a) * r * 1.25, c.cy + Math.sin(a) * r * .8]; }

  function disegnaRete(c) {
    const pos = rete.nodi.map(n => posNodo(n, c));
    x.lineWidth = 1; x.strokeStyle = colore;
    for (const [i, j] of rete.legami) { x.globalAlpha = .09; x.beginPath(); x.moveTo(...pos[i]); x.lineTo(...pos[j]); x.stroke(); }
    const accese = performance.now() < accesiFino;
    rete.nodi.forEach((n, i) => {
      const lui = accese && accesi.has(n.id);
      x.globalAlpha = lui ? 1 : .35; x.fillStyle = lui ? '#ffb347' : colore;
      x.beginPath(); x.arc(pos[i][0], pos[i][1], lui ? 5 : 2.2, 0, 6.3); x.fill();
    });
  }

  function disegna(ms) {
    const dt = Math.min((ms - ultimo) / 1000, .1); ultimo = ms; fase += dt * (VEL[stato] || .3);
    x.clearRect(0, 0, W, H);
    const c = centro(), { cx, cy, R } = c;
    disegnaRete(c);
    const respiro = stato === 'parla' ? .5 + .5 * Math.sin(ms / 90) * livello : stato === 'ascolto' ? .35 + .1 * Math.sin(ms / 200) : .15;
    const g = x.createRadialGradient(cx, cy, 0, cx, cy, R * .62);
    g.addColorStop(0, '#ffffff'); g.addColorStop(.25, colore); g.addColorStop(1, 'rgba(0,0,0,0)');
    x.globalAlpha = .55 + respiro * .4; x.fillStyle = g; x.beginPath(); x.arc(cx, cy, R * .62, 0, 6.3); x.fill();
    arco(cx, cy, R, 0, 6.3, 2, .9); arco(cx, cy, R * .93, 0, 6.3, 1, .35); arco(cx, cy, R * .55, 0, 6.3, 1, .5);
    [[.82, 11, 1.2, 1], [.72, 6, 1.6, -1.3], [.64, 4, 1.0, 1.9]].forEach(([r, sp, len, v], k) => {
      const a = fase * v + k * 2; arco(cx, cy, R * r, a, a + len, sp, .75);
      arco(cx, cy, R * r, a + 3.14, a + 3.14 + len * .6, sp * .6, .5);
    });
    x.save(); x.translate(cx, cy); x.rotate(-fase * .35); x.strokeStyle = colore; x.lineWidth = 1;
    for (let i = 0; i < 120; i++) { const a = i / 120 * 6.2832, l = i % 5 ? 6 : 12; x.globalAlpha = .5;
      x.beginPath(); x.moveTo(Math.cos(a) * R * 1.04, Math.sin(a) * R * 1.04); x.lineTo(Math.cos(a) * (R * 1.04 + l), Math.sin(a) * (R * 1.04 + l)); x.stroke(); }
    x.restore();
    if (stato === 'elabora') for (let k = 0; k < 5; k++) { const a = fase * 2.2 + k * 1.2566; x.globalAlpha = .9; x.fillStyle = colore;
      x.beginPath(); x.arc(cx + Math.cos(a) * R * .72, cy + Math.sin(a) * R * .72, 4, 0, 6.3); x.fill(); }
    if (stato === 'parla' || stato === 'ascolto') for (let k = 0; k < 3; k++) { const p = (ms / 1400 + k / 3) % 1;
      arco(cx, cy, stato === 'parla' ? R * (1.1 + p * .35) : R * (1.45 - p * .35), 0, 6.3, 2, (1 - p) * .35); }
    x.globalAlpha = 1; requestAnimationFrame(disegna);
  }
  requestAnimationFrame(disegna);

  return {
    stato(s) { stato = s; aggiornaColore(); },
    colori: aggiornaColore,
    livello(v) { livello = v; },
    rete(r) { rete = r; },
    accendi(ids) { accesi = new Set(ids); accesiFino = performance.now() + 15000; },
  };
})();

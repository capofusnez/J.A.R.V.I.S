"""
Jarvis – nucleo energetico: solo il globo, fluttuante, senza pannello né bordi.

Avvio:   python jarvis_nucleo.py
         Resta nascosto: compare da solo al centro esatto dello schermo quando Jarvis
         ascolta, elabora o parla, poi si dissolve. Mentre è visibile puoi trascinarlo
         dove vuoi tenendo premuto sul globo; alla comparsa successiva torna al centro.
Opzioni: --sempre       lo tiene sempre visibile (utile per provarlo)
         --senza-tasti  non mostra la pulsantiera fissa in basso a sinistra
Pulsantiera (fissa in basso a sinistra), tasti che comandano Jarvis davvero:
             ASCOLTA  = lo risveglia, come "Jarvis ascolta"      ATTESA = lo mette in attesa, come "Jarvis attesa"
             RAGIONA  = modalità ragionamento profondo           RAPIDO = torna alla modalità veloce
             FINESTRE = passa da AUTO (le finestre si dissolvono quando lavori in un'altra app) a SEMPRE a NASCOSTE
             ✕ chiude il nucleo. Sulla tastiera 1-4 provano i colori del globo (con la finestra in primo piano).
"""
import json
import math
import random
import sys
import threading
import time
import urllib.request

from PyQt6.QtCore import Qt, QTimer, QPointF, QRectF
from PyQt6.QtGui import (QBrush, QColor, QFont, QPainter, QPainterPath, QPen,
                         QPolygonF, QRadialGradient)
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from jarvis_visibilita import Visibilita

# ---------------------------------------------------------------- stati ----
# colore (R, G, B), velocità di rotazione, ampiezza del battito, nome a schermo
STATI = {
    "riposo":  {"colore": (70, 160, 255), "vel": 0.35, "batti": 0.06, "nome": "IN ATTESA"},
    "ascolto": {"colore": (255, 190, 70), "vel": 0.60, "batti": 0.14, "nome": "IN ASCOLTO"},
    "elabora": {"colore": (255, 70, 40),  "vel": 1.90, "batti": 0.10, "nome": "ELABORO"},
    "parla":   {"colore": (255, 150, 40), "vel": 0.80, "batti": 0.30, "nome": "PARLO"},
}
BLU = (90, 190, 255)


def mescola(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


class Nucleo(QWidget):
    """Globo geometrico + raggi + particelle + nucleo luminoso."""

    def __init__(self):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMinimumSize(360, 360)
        self.stato = "riposo"
        self.colore = list(STATI["riposo"]["colore"])
        self.vel = STATI["riposo"]["vel"]
        self.batti = STATI["riposo"]["batti"]
        self.livello = 0.0        # 0..1: volume della voce (vero o simulato)
        self.livello_reale = None  # se lo imposti da fuori, vince su quello simulato
        self.angolo = 0.0
        self.t0 = time.time()
        self.ultimo_t = time.time()
        rnd = random.Random(7)
        # raggi: direzioni fisse sulla sfera
        self.raggi = []
        for _ in range(26):
            z = rnd.uniform(-1, 1)
            a = rnd.uniform(0, 2 * math.pi)
            r = math.sqrt(1 - z * z)
            self.raggi.append((r * math.cos(a), z, r * math.sin(a), rnd.uniform(0, 6.28)))
        # particelle: puntini che orbitano attorno al globo
        self.particelle = []
        for _ in range(260):
            z = rnd.uniform(-1, 1)
            a = rnd.uniform(0, 2 * math.pi)
            r = math.sqrt(1 - z * z)
            self.particelle.append((r * math.cos(a), z, r * math.sin(a),
                                    rnd.uniform(1.05, 1.55), rnd.uniform(0.3, 1.2)))
        # reticolo del globo calcolato una volta sola: meridiani e paralleli
        N = 36
        ts = [k / N * 2 * math.pi for k in range(N + 1)]
        self.cerchi = []
        for m in range(10):
            lon = m * math.pi / 10
            self.cerchi.append([(math.cos(t) * math.cos(lon), math.sin(t), math.cos(t) * math.sin(lon)) for t in ts])
        for pa in range(-3, 4):
            lat = pa * math.pi / 8
            self.cerchi.append([(math.cos(lat) * math.cos(t), math.sin(lat), math.cos(lat) * math.sin(t)) for t in ts])
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.passo)
        self.timer.start(16)  # punta a 60 fotogrammi al secondo; se il Mac è sotto sforzo ne salta, ma il moto resta fluido

    # --- API da collegare a Jarvis -----------------------------------------
    def imposta_stato(self, stato):
        if stato in STATI:
            self.stato = stato

    def imposta_livello(self, valore):
        """Volume reale 0..1 (es. dall'audio che sta uscendo). None = simulato."""
        self.livello_reale = valore

    # --- animazione: tutto calcolato sul tempo reale, così non scatta se un fotogramma tarda ----
    def passo(self):
        ora = time.time()
        dt = min(0.1, max(0.001, ora - self.ultimo_t))
        self.ultimo_t = ora
        s = STATI[self.stato]
        self.colore = list(mescola(self.colore, s["colore"], 1 - math.exp(-2.8 * dt)))
        self.vel += (s["vel"] - self.vel) * (1 - math.exp(-1.9 * dt))
        self.batti += (s["batti"] - self.batti) * (1 - math.exp(-3.4 * dt))
        self.angolo += self.vel * dt
        if self.livello_reale is not None:
            bersaglio = self.livello_reale
        elif self.stato == "parla":
            # voce simulata: onde lente sovrapposte (prima era casuale a ogni fotogramma, e dava l'effetto scattoso)
            bersaglio = (0.55 + 0.22 * math.sin(ora * 7.3) + 0.14 * math.sin(ora * 12.1 + 1.0)
                         + 0.09 * math.sin(ora * 3.1 + 2.0))
            bersaglio = max(0.0, min(1.0, bersaglio))
        elif self.stato == "ascolto":
            bersaglio = 0.25 + 0.15 * math.sin(ora * 3)
        else:
            bersaglio = 0.0
        self.livello += (bersaglio - self.livello) * (1 - math.exp(-9 * dt))
        self.update()

    def ruota(self, x, y, z, ay, ax):
        # rotazione attorno a Y (giro) poi a X (inclinazione)
        x, z = x * math.cos(ay) + z * math.sin(ay), -x * math.sin(ay) + z * math.cos(ay)
        y, z = y * math.cos(ax) - z * math.sin(ax), y * math.sin(ax) + z * math.cos(ax)
        return x, y, z

    def proietta(self, x, y, z, cx, cy, R):
        f = 3.0 / (3.0 - z)  # prospettiva leggera
        return QPointF(cx + x * R * f, cy + y * R * f), f

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        # velo quasi invisibile: serve solo perché il globo si possa afferrare e trascinare anche negli spazi vuoti
        p.fillRect(self.rect(), QColor(0, 0, 0, 1))
        cx, cy = w / 2, h / 2
        tm = time.time() - self.t0
        pulsa = 1 + self.batti * math.sin(tm * 2.2) + self.livello * 0.18
        R = min(w, h) * 0.20 * pulsa
        r, g, b = (int(c) for c in self.colore)
        ay, ax = self.angolo, 0.45
        cay, say, cax, sax = math.cos(ay), math.sin(ay), math.cos(ax), math.sin(ax)

        # alone di fondo (mai più grande della finestra, così non si vede un taglio netto)
        hr = min(R * 2.3, min(w, h) / 2)
        alone = QRadialGradient(cx, cy, hr)
        alone.setColorAt(0.0, QColor(r, g, b, 90))
        alone.setColorAt(0.5, QColor(r, g, b, 25))
        alone.setColorAt(1.0, QColor(r, g, b, 0))
        p.setBrush(QBrush(alone))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), hr, hr)

        # anelli esterni che girano
        for i, (raggio, spess, vel) in enumerate([(1.55, 7, 38), (1.38, 4, -55)]):
            pen = QPen(QColor(r, g, b, 170 - i * 50), spess)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            rr = R * raggio
            inizio = int(((tm * vel) % 360) * 16)
            p.drawArc(QRectF(cx - rr, cy - rr * 0.92, rr * 2, rr * 1.84), inizio, 100 * 16)
            p.drawArc(QRectF(cx - rr, cy - rr * 0.92, rr * 2, rr * 1.84), inizio + 180 * 16, 70 * 16)

        # reticolo del globo: pochi tratti lunghi invece di centinaia di righine (molto più leggero)
        alfe = (45, 95, 145, 195)              # dal fondo (dietro) al davanti
        percorsi = [QPainterPath() for _ in range(4)]
        for cerchio in self.cerchi:
            prec = None
            for (x0, y0, z0) in cerchio:
                x = x0 * cay + z0 * say
                z1 = -x0 * say + z0 * cay
                y = y0 * cax - z1 * sax
                z = y0 * sax + z1 * cax
                f = 3.0 / (3.0 - z)
                pt = QPointF(cx + x * R * f, cy + y * R * f)
                if prec is not None:
                    prof = (prec[1] + z) / 2
                    t = 0 if prof < -0.5 else 1 if prof < 0 else 2 if prof < 0.5 else 3
                    percorsi[t].moveTo(prec[0])
                    percorsi[t].lineTo(pt)
                prec = (pt, z)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for t in range(4):
            p.setPen(QPen(QColor(r, g, b, alfe[t]), 1.1))
            p.drawPath(percorsi[t])

        # raggi che escono dal nucleo
        for (x0, y0, z0, fase) in self.raggi:
            x, y, z = self.ruota(x0, y0, z0, ay * 1.3, ax)
            lungh = 1.0 + 0.45 * (0.5 + 0.5 * math.sin(tm * 1.7 + fase)) + self.livello * 0.5
            a1, _ = self.proietta(x * 0.15, y * 0.15, z * 0.15, cx, cy, R)
            a2, _ = self.proietta(x * lungh, y * lungh, z * lungh, cx, cy, R)
            alfa = int(70 + 110 * (z + 1) / 2)
            p.setPen(QPen(QColor(r, g, b, alfa), 1.6))
            p.drawLine(a1, a2)

        # particelle orbitanti, raggruppate in tre livelli di luminosità
        gruppi = ([], [], [])
        for (x0, y0, z0, rag, v) in self.particelle:
            ang = ay * v * 1.6 + tm * 0.15
            ca, sa = math.cos(ang), math.sin(ang)
            x = x0 * ca + z0 * sa
            z1 = -x0 * sa + z0 * ca
            y = y0 * cax - z1 * sax
            z = y0 * sax + z1 * cax
            f = 3.0 / (3.0 - z * rag)
            t = 0 if z < -0.33 else 1 if z < 0.33 else 2
            gruppi[t].append(QPointF(cx + x * rag * R * f, cy + y * rag * R * f))
        for t, alfa in enumerate((70, 140, 215)):
            pen = QPen(QColor(255, min(255, g + 80), min(255, b + 60), alfa), 2.4)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawPoints(QPolygonF(gruppi[t]))

        # nucleo luminoso al centro
        rc = R * (0.34 + 0.12 * self.livello)
        nucleo = QRadialGradient(cx, cy, rc * 2.2)
        nucleo.setColorAt(0.0, QColor(255, 250, 220, 255))
        nucleo.setColorAt(0.25, QColor(255, min(255, g + 70), min(255, b + 30), 235))
        nucleo.setColorAt(0.6, QColor(r, g, b, 90))
        nucleo.setColorAt(1.0, QColor(r, g, b, 0))
        p.setBrush(QBrush(nucleo))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), rc * 2.2, rc * 2.2)
        p.end()


from jarvis_config import SERVER
URL_STATO = SERVER + "/interazione"
URL_COMANDO = SERVER + "/comando"
SEMPRE = "--sempre" in sys.argv
SENZA_TASTI = "--senza-tasti" in sys.argv


def invia_comando(azione):
    """Manda un comando al server in un thread, così la grafica non si blocca mai."""
    def vai():
        try:
            rich = urllib.request.Request(URL_COMANDO, data=json.dumps({"azione": azione}).encode(),
                                          headers={"Content-Type": "application/json"})
            urllib.request.urlopen(rich, timeout=3).read()
        except Exception:
            pass
    threading.Thread(target=vai, daemon=True).start()


class Ascoltatore(threading.Thread):
    """Chiede al server ogni 0,4 s cosa sta facendo Jarvis (in un thread, senza bloccare la grafica)."""

    def __init__(self):
        super().__init__(daemon=True)
        self.stato = "riposo"

    def run(self):
        while True:
            try:
                with urllib.request.urlopen(URL_STATO, timeout=1) as r:
                    s = json.loads(r.read()).get("stato", "riposo")
                    self.stato = s if s in STATI else "riposo"
            except Exception:
                self.stato = "riposo"
            time.sleep(0.4)


class FinestraJarvis(QWidget):
    """Solo il globo che fluttua: nessun pannello, nessun bordo."""
    LATO = 560

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.Window
                            | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)  # non ruba il focus
        self.resize(self.LATO, self.LATO)
        self.sposta = None
        self.nucleo = Nucleo()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.nucleo)
        self.stato_corrente = "riposo"
        self.centra()

        # collegamento col server e comparsa/dissolvenza automatiche
        self.ascoltatore = Ascoltatore()
        self.ascoltatore.start()
        self.ultimo_attivo = 0.0
        self.forzato = None
        self.forzato_fino = 0.0
        self.opacita = 0.0
        self.ultima_opacita = -1.0
        self.setWindowOpacity(0.0)
        self.ciclo = QTimer(self)
        self.ciclo.timeout.connect(self.controlla)
        self.ciclo.start(40)

    def centra(self):
        """Centro esatto dello schermo."""
        g = QApplication.primaryScreen().geometry()
        self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)

    def cambia(self, stato):
        self.stato_corrente = stato
        self.nucleo.imposta_stato(stato)

    def prova(self, stato):
        """Pulsanti e tasti: forza uno stato per 8 secondi, per provare la grafica."""
        self.forzato, self.forzato_fino = stato, time.time() + 8

    def controlla(self):
        ora = time.time()
        stato = self.forzato if (self.forzato and ora < self.forzato_fino) else self.ascoltatore.stato
        if stato != "riposo":
            self.ultimo_attivo = ora
            if stato != self.stato_corrente:
                self.cambia(stato)
        elif self.stato_corrente != "riposo" and ora - self.ultimo_attivo > 1.2:
            self.cambia("riposo")          # attende 1,2 s per non lampeggiare tra una fase e l'altra
        # comparsa e dissolvenza
        vuole = SEMPRE or (ora - self.ultimo_attivo < 5)
        self.opacita += ((1.0 if vuole else 0.0) - self.opacita) * 0.18
        if vuole and not self.isVisible():
            self.centra()
            self.show()
            self.raise_()
        if abs(self.opacita - self.ultima_opacita) > 0.004:     # cambia l'opacità solo se serve: è un'operazione costosa
            self.setWindowOpacity(max(0.0, min(1.0, self.opacita)))
            self.ultima_opacita = self.opacita
        if not vuole and self.opacita < 0.02 and self.isVisible():
            self.hide()

    # --- trascinare il globo e scorciatoie ----------------------------------
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.sposta = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self.sposta is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self.sposta)

    def mouseReleaseEvent(self, _):
        self.sposta = None

    def keyPressEvent(self, e):
        mappa = {Qt.Key.Key_1: "riposo", Qt.Key.Key_2: "ascolto",
                 Qt.Key.Key_3: "elabora", Qt.Key.Key_4: "parla"}
        if e.key() in mappa:
            self.prova(mappa[e.key()])
        elif e.key() == Qt.Key.Key_Escape:
            QApplication.quit()


class Pulsantiera(QWidget):
    """Tasti fissi in basso a sinistra dello schermo, sempre nello stesso punto."""

    def __init__(self, finestra):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.Window
                            | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(8)
        for azione, testo in [("ascolta", "ASCOLTA"), ("attesa", "ATTESA"),
                              ("ragiona", "RAGIONA"), ("rapido", "RAPIDO")]:
            bt = QPushButton(testo)
            bt.setCursor(Qt.CursorShape.PointingHandCursor)
            bt.clicked.connect(lambda _=False, a=azione: invia_comando(a))
            lay.addWidget(bt)
        self.vis = Visibilita()
        self.vis.start()
        self.bt_voce = QPushButton("VOCE: ON")                    # sveglia a voce accesa/spenta
        self.bt_voce.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bt_voce.clicked.connect(lambda _=False: invia_comando("voce"))
        lay.addWidget(self.bt_voce)
        self.bt_finestre = QPushButton("FINESTRE: NASCOSTE")       # testo più lungo, per dare alla striscia la larghezza giusta
        self.bt_finestre.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bt_finestre.clicked.connect(lambda _=False: invia_comando("finestre"))
        lay.addWidget(self.bt_finestre)
        chiudi = QPushButton("✕")
        chiudi.setFixedWidth(34)
        chiudi.setCursor(Qt.CursorShape.PointingHandCursor)
        chiudi.clicked.connect(QApplication.quit)
        lay.addWidget(chiudi)
        r, g, b = BLU
        self.setFont(QFont("Menlo", 10, QFont.Weight.Bold))
        self.setStyleSheet(f"""
            QPushButton {{ color: rgb({r},{g},{b}); background: rgba({r},{g},{b},35);
                          border: 1px solid rgba({r},{g},{b},160); border-radius: 6px;
                          padding: 7px 10px; }}
            QPushButton:hover {{ background: rgba({r},{g},{b},90); }}
        """)
        self.adjustSize()
        self.bt_finestre.setMinimumWidth(self.bt_finestre.width())
        self.bt_finestre.setText("FINESTRE: AUTO")
        area = QApplication.primaryScreen().availableGeometry()
        self.move(area.left() + 20, area.bottom() - self.height() - 20)
        self.t_modo = QTimer(self)
        self.t_modo.timeout.connect(self.aggiorna_etichette)
        self.t_modo.start(700)

    def aggiorna_etichette(self):
        self.bt_finestre.setText("FINESTRE: " + self.vis.modo.upper())
        self.bt_voce.setText("VOCE: ON" if self.vis.voce else "VOCE: OFF")

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r, g, b = BLU
        p.setBrush(QColor(8, 22, 45, 120))
        p.setPen(QPen(QColor(r, g, b, 90), 1))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 12, 12)
        p.end()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)   # resta in vita anche quando la finestra è nascosta
    finestra = FinestraJarvis()
    tasti = None
    if not SENZA_TASTI:
        tasti = Pulsantiera(finestra)
        tasti.show()
    print("Nucleo in attesa di Jarvis" + (" (sempre visibile)" if SEMPRE else "") + ". Ctrl+C per uscire.")
    sys.exit(app.exec())

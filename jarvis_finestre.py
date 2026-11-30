"""
Jarvis – finestre dati: la cornice comune e tutte le finestre trasparenti dello schermo.

Avvio:   python jarvis_finestre.py   (oppure ./avvia_hud.sh, che accende tutto l'HUD del Mac)
Finestre fisse:      POSTA (le email importanti trovate da controlla_posta.py) · CERVELLO (la rete di appunti)
Finestre a comparsa: CONVERSAZIONE (compare quando parli con Jarvis, sparisce dopo 25 secondi)
Quando lavori:  in modo AUTO le finestre fisse si dissolvono se un'altra app (Safari...) è in primo piano e
         tornano quando la scrivania è libera o Jarvis parla. Il tasto FINESTRE (in basso a sinistra, col globo)
         passa da AUTO a SEMPRE a NASCOSTE. Le altezze si adattano al contenuto.
Uso:     trascina una finestra tenendo premuto su di essa: la posizione viene ricordata
         (file layout_finestre.json). Opzione --reset-layout: rimette tutte le finestre ai posti iniziali.
Aggiungere una finestra: scrivi una classe che eredita da Finestra (vedi Posta, la più semplice),
         e inseriscila nell'elenco FINESTRE in fondo al file. Stile, trascinamento e posizione sono già nella cornice.
"""
import html
import json
import math
import sys
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from PyQt6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from jarvis_visibilita import Visibilita

from jarvis_config import SERVER
CARTELLA = Path(__file__).resolve().parent
FILE_LAYOUT = CARTELLA / "layout_finestre.json"
BLU = (90, 190, 255)
VERDE = (90, 230, 150)
ROSSO = (255, 80, 70)
COLORI_NODI = {"nota": BLU, "info": (140, 160, 255)}
SECONDI_CONVERSAZIONE = 25         # quanto resta aperta la finestra Conversazione dopo l'ultimo scambio


def stile_comune():
    r, g, b = BLU
    return f"""
        QLabel {{ color: rgb(200,230,255); background: transparent; }}
        QLabel#tenue {{ color: rgba({r},{g},{b},175); }}
        QLabel#titolo {{ color: rgb({r},{g},{b}); }}
        QPushButton {{ color: rgb({r},{g},{b}); background: rgba({r},{g},{b},35);
                      border: 1px solid rgba({r},{g},{b},160); border-radius: 6px; }}
        QPushButton:hover {{ background: rgba({r},{g},{b},90); }}
    """


def etichetta(testo="", corpo=11, grassetto=False, tenue=False, rich=False):
    e = QLabel(testo)
    e.setFont(QFont("Menlo", corpo, QFont.Weight.Bold if grassetto else QFont.Weight.Normal))
    if tenue:
        e.setObjectName("tenue")
    if rich:
        e.setTextFormat(Qt.TextFormat.RichText)
    e.setWordWrap(True)
    return e


def breve(testo, n):
    testo = " ".join(str(testo).split())
    return testo if len(testo) <= n else testo[:n - 1].rstrip() + "…"


def migliaia(n):
    return f"{int(n):,}".replace(",", ".")


def fa(iso):
    try:
        t = datetime.strptime(iso[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
        s = (datetime.now(timezone.utc) - t).total_seconds()
    except Exception:
        return ""
    if s < 3600:
        return f"{max(1, int(s // 60))} min fa"
    if s < 86400:
        return f"{int(s // 3600)} h fa"
    g = int(s // 86400)
    return "1 giorno fa" if g == 1 else f"{g} giorni fa"


# ------------------------------------------------------------------- dati ---
class Dati:
    """Chiede i dati al server in due thread (la grafica non aspetta mai la rete)."""

    def __init__(self):
        self.finestre = {}
        self.grafo = {"nodi": [], "legami": []}
        self.raggiungibile = False

    def avvia(self):
        threading.Thread(target=self._ciclo_finestre, daemon=True).start()
        threading.Thread(target=self._ciclo_grafo, daemon=True).start()

    def _ciclo_finestre(self):
        while True:
            try:
                with urllib.request.urlopen(SERVER + "/finestre", timeout=3) as r:
                    self.finestre = json.loads(r.read())
                self.raggiungibile = True
            except Exception:
                self.raggiungibile = False
            time.sleep(3)

    def _ciclo_grafo(self):
        while True:
            try:
                with urllib.request.urlopen(SERVER + "/cervello", timeout=20) as r:
                    self.grafo = json.loads(r.read())
            except Exception:
                pass
            time.sleep(60)


# --------------------------------------------------------------- posizioni ---
class Posizioni:
    """Ricorda dove hai messo ogni finestra."""

    def __init__(self, reset=False):
        self.dati = {}
        if reset and FILE_LAYOUT.exists():
            FILE_LAYOUT.unlink()
        try:
            self.dati = json.loads(FILE_LAYOUT.read_text())
        except Exception:
            self.dati = {}

    def leggi(self, nome):
        p = self.dati.get(nome)
        if not p:
            return None
        area = QApplication.primaryScreen().availableGeometry().adjusted(-40, -40, 40, 40)
        return QPoint(int(p[0]), int(p[1])) if area.contains(QPoint(int(p[0]) + 40, int(p[1]) + 20)) else None

    def salva(self, nome, punto):
        self.dati[nome] = [punto.x(), punto.y()]
        try:
            FILE_LAYOUT.write_text(json.dumps(self.dati))
        except Exception:
            pass


# ----------------------------------------------------------------- cornice ---
class Finestra(QWidget):
    """Cornice comune: senza bordi, trasparente, sempre in primo piano, trascinabile, con la posizione ricordata."""
    NOME = "finestra"
    TITOLO = "FINESTRA"
    W, H = 270, 200                # larghezza; altezza minima (poi si adatta al contenuto)
    H_MAX = 420
    ALTEZZA_FISSA = False          # True: l'altezza resta H (per le finestre disegnate a mano)
    A_COMPARSA = False             # True: resta nascosta e compare solo quando serve

    def __init__(self, dati, posizioni):
        super().__init__()
        self.dati, self.posizioni = dati, posizioni
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)    # non ruba il focus
        self.setFixedWidth(self.W)
        self.resize(self.W, self.H)
        self.sposta = None
        self.sottotitolo = ""
        self.posizione_scelta = False      # True se l'hai trascinata tu: non la riordino più
        self.vuole = not self.A_COMPARSA
        self.opacita = 0.0 if self.A_COMPARSA else 1.0
        self.ultima_opacita = -1.0
        self.setWindowOpacity(self.opacita)

        self.lbl_titolo = etichetta(self.TITOLO, 9, grassetto=True)
        self.lbl_titolo.setObjectName("titolo")
        alto = QHBoxLayout()
        alto.addWidget(self.lbl_titolo)
        alto.addStretch()
        if self.A_COMPARSA:
            chiudi = QPushButton("✕")
            chiudi.setFixedSize(22, 22)
            chiudi.setCursor(Qt.CursorShape.PointingHandCursor)
            chiudi.clicked.connect(self.nascondi)
            alto.addWidget(chiudi)
        self.corpo = QVBoxLayout()
        self.corpo.setSpacing(6)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 14)
        lay.addLayout(alto)
        lay.addLayout(self.corpo, 1)
        self.setStyleSheet(stile_comune())
        self.costruisci()

    # --- da ridefinire nelle finestre -------------------------------------
    def costruisci(self):
        """Mette le etichette dentro self.corpo."""

    def aggiorna(self, d):
        """Chiamata due volte al secondo con i dati del server (d = dizionario di /finestre)."""

    def ogni_fotogramma(self):
        """Chiamata 25 volte al secondo: per le animazioni."""

    def adatta(self):
        """Altezza = quanto serve al contenuto. True se è cambiata."""
        if self.ALTEZZA_FISSA:
            return False
        lay = self.layout()
        h = lay.totalHeightForWidth(self.W)
        if h <= 0:
            h = lay.sizeHint().height()
        h = int(max(60, min(self.H_MAX, h)))
        if h != self.height():
            self.setFixedHeight(h)
            return True
        return False

    # --- comparsa -----------------------------------------------------------
    def mostra(self):
        self.vuole = True
        if not self.isVisible():
            self.show()
        self.raise_()

    def nascondi(self):
        self.vuole = False

    def passo(self):
        self.ogni_fotogramma()
        self.opacita += ((1.0 if self.vuole else 0.0) - self.opacita) * 0.2
        if abs(self.opacita - self.ultima_opacita) > 0.004:
            self.setWindowOpacity(max(0.0, min(1.0, self.opacita)))
            self.ultima_opacita = self.opacita
        if self.vuole and not self.isVisible():
            self.show()
        elif not self.vuole and self.opacita < 0.02 and self.isVisible():
            self.hide()

    def aggiorna_tutto(self):
        self.aggiorna(self.dati.finestre)
        offline = "" if self.dati.raggiungibile else "  ·  NON RAGGIUNGIBILE"
        self.lbl_titolo.setText(self.TITOLO + (f"  ·  {self.sottotitolo}" if self.sottotitolo else "") + offline)

    # --- aspetto e trascinamento ----------------------------------------------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r, g, b = BLU
        p.setBrush(QColor(8, 22, 45, 120))
        p.setPen(QPen(QColor(r, g, b, 60), 1))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 10, 10)
        p.setPen(QPen(QColor(r, g, b, 210), 2))
        p.drawLine(QPointF(10, 1), QPointF(34, 1))
        p.drawLine(QPointF(1, 10), QPointF(1, 28))
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.sposta = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self.sposta is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self.sposta)

    def mouseReleaseEvent(self, _):
        if self.sposta is not None:
            self.posizioni.salva(self.NOME, self.frameGeometry().topLeft())
            self.posizione_scelta = True
        self.sposta = None


class Posta(Finestra):
    NOME, TITOLO, W, H = "posta", "POSTA IMPORTANTE", 270, 60

    def costruisci(self):
        self.testo = etichetta("", 10, rich=True)
        self.corpo.addWidget(self.testo)

    def aggiorna(self, d):
        posta = d.get("posta") or []
        self.testo.setText("<br><br>".join("› " + html.escape(breve(x, 105)) for x in posta[:3])
                           if posta else "Nessuna email importante di recente.")


# ------------------------------------------------------------- CONVERSAZIONE ---
class Conversazione(Finestra):
    NOME, TITOLO, W, H = "conversazione", "CONVERSAZIONE", 320, 100
    A_COMPARSA = True

    def costruisci(self):
        self.ultimo_id = None          # lo scambio già presente all'avvio non deve far comparire la finestra
        self.chiudi_alle = 0.0
        self.testo = etichetta("", 10, rich=True)
        self.corpo.addWidget(self.testo)

    def aggiorna(self, d):
        scambi = d.get("conversazione") or []
        ultimo = scambi[-1]["id"] if scambi else 0
        if self.ultimo_id is None:
            self.ultimo_id = ultimo
            return
        if ultimo != self.ultimo_id:
            self.ultimo_id = ultimo
            r, g, b = BLU
            blocchi = []
            for s in scambi[-3:]:
                blocchi.append(f"<span style='color:rgba({r},{g},{b},150)'>TU {s['ora']}</span><br>{html.escape(breve(s['tu'], 160))}"
                               f"<br><span style='color:rgb({r},{g},{b})'>JARVIS</span><br>{html.escape(breve(s['jarvis'], 260))}")
            self.testo.setText("<br><br>".join(blocchi))
            self.chiudi_alle = time.time() + SECONDI_CONVERSAZIONE
            self.mostra()
        elif self.vuole and time.time() > self.chiudi_alle:
            self.nascondi()


# ----------------------------------------------------------------- CERVELLO ---
class Cervello(Finestra):
    NOME, TITOLO, W, H = "cervello", "CERVELLO", 270, 210
    ALTEZZA_FISSA = True

    def costruisci(self):
        self.angolo = 0.0
        self.conta = etichetta("", 9, tenue=True)
        self.corpo.addStretch()
        self.corpo.addWidget(self.conta)

    def aggiorna(self, d):
        g = self.dati.grafo or {}
        self.conta.setText(f"{len(g.get('nodi', []))} NEURONI  ·  {len(g.get('legami', []))} COLLEGAMENTI")

    def ogni_fotogramma(self):
        if not self.isVisible():
            return
        self.angolo += 0.004
        self.update()

    def paintEvent(self, ev):
        super().paintEvent(ev)
        g = self.dati.grafo or {}
        nodi = g.get("nodi", [])[:90]
        if not nodi:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2, 28 + (self.height() - 70) / 2
        rx, ry = self.width() / 2 - 24, (self.height() - 80) / 2
        n = len(nodi)
        punti = []
        for i in range(n):                         # disposizione a spirale, che ruota piano
            a = i * 2.39996 + self.angolo
            r = math.sqrt((i + 0.5) / n)
            punti.append(QPointF(cx + math.cos(a) * r * rx, cy + math.sin(a) * r * ry))
        r0, g0, b0 = BLU
        p.setPen(QPen(QColor(r0, g0, b0, 50), 1))
        for l in g.get("legami", []):
            try:
                a, b = int(l["a"]), int(l["b"])
                if a < n and b < n:
                    p.drawLine(punti[a], punti[b])
            except Exception:
                continue
        p.setPen(Qt.PenStyle.NoPen)
        for nodo, pt in zip(nodi, punti):
            c = COLORI_NODI.get(nodo.get("t"), BLU)
            p.setBrush(QColor(c[0], c[1], c[2], 220))
            p.drawEllipse(pt, 3.2, 3.2)
        p.end()


# ----------------------------------------------------------------- l'elenco ---
# Per aggiungere una finestra: crea la classe e scrivila qui, con la colonna (0 = prima, 1 = seconda) in cui metterla.
FINESTRE = [(Posta, 0), (Cervello, 1), (Conversazione, 1)]


COLONNA_X = {0: 20, 1: 20 + 270 + 12}


def riordina(aperte, area):
    """Impila le finestre di ogni colonna in base alla loro altezza reale; non tocca quelle che hai spostato tu."""
    y = {0: area.top() + 30, 1: area.top() + 30}
    for f, col in aperte:
        if f.posizione_scelta:
            continue
        x = area.left() + COLONNA_X[col]
        if f.A_COMPARSA:
            punto = QPoint(x, area.bottom() - f.height() - 20)
        else:
            punto = QPoint(x, y[col])
            y[col] += f.height() + 12
        if f.pos() != punto:
            f.move(punto)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)        # resta in vita anche quando una finestra è nascosta
    dati = Dati()
    dati.avvia()
    vis = Visibilita()
    vis.start()
    area = QApplication.primaryScreen().availableGeometry()
    posizioni = Posizioni(reset="--reset-layout" in sys.argv)
    aperte = []
    for classe, col in FINESTRE:
        f = classe(dati, posizioni)
        scelta = posizioni.leggi(classe.NOME)
        if scelta:
            f.move(scelta)
            f.posizione_scelta = True
        aperte.append((f, col))
    for f, _ in aperte:
        f.adatta()
    riordina(aperte, area)
    for f, _ in aperte:
        if not f.A_COMPARSA:
            f.show()

    def ciclo_fotogrammi():
        for f, _ in aperte:
            if not f.A_COMPARSA:
                f.vuole = vis.mostra       # le finestre fisse seguono la modalità (auto / sempre / nascoste)
            f.passo()

    def ciclo_dati():
        cambiato = False
        for f, _ in aperte:
            f.aggiorna_tutto()
            cambiato = f.adatta() or cambiato
        if cambiato:
            riordina(aperte, area)

    t_fotogrammi = QTimer()
    t_fotogrammi.timeout.connect(ciclo_fotogrammi)
    t_fotogrammi.start(40)
    t_dati = QTimer()
    t_dati.timeout.connect(ciclo_dati)
    t_dati.start(500)
    print("Finestre di Jarvis attive:", ", ".join(c.NOME for c, _ in FINESTRE), "- Ctrl+C per uscire.")
    sys.exit(app.exec())

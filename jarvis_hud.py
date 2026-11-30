"""
Jarvis – HUD blu trasparente con tutte le informazioni a vista.
Finestra senza bordi, semi-trasparente, sempre in primo piano (trascinabile).

Avvio:   python jarvis_hud.py   (oppure ./avvia_hud.sh, che accende tutto l'HUD del Mac)
Opzioni: --normale       non la tiene sopra le altre finestre
         --senza-avvio   salta la schermata di avvio e apre subito l'HUD
Esc chiude. Sotto il 20% di batteria (a batteria) tutto l'HUD diventa rosso.
Il server di Jarvis deve essere acceso (localhost:8765).
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

from PyQt6.QtCore import (QEasingCurve, QParallelAnimationGroup, QPointF, QPropertyAnimation,
                          QRect, QRectF, Qt, QTimer)
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QRadialGradient
from PyQt6.QtWidgets import (QApplication, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLayout,
                             QPushButton, QVBoxLayout, QWidget)

from jarvis_visibilita import Visibilita

from jarvis_config import SERVER
from impostazioni import env, nome_utente, titolo
LAT, LON = env.get("LAT", ""), env.get("LON", "")    # coordinate per il meteo (LAT e LON nel .env)
SOGLIA_BATTERIA = 20               # sotto questa percentuale, a batteria: allarme rosso
NOME = nome_utente() or titolo()   # come ti saluta Jarvis (NOME nel .env)
VOCE_AVVIO = True                  # Jarvis dice a voce il saluto all'avvio: False per toglierla
MINUTI_STANDBY = 10                # senza richieste per tanto tempo: il cervello è in standby
BLU = (90, 190, 255)
ROSSO = (255, 80, 70)
VERDE = (90, 230, 150)
GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre"]
STATI_NOME = {"riposo": "IN ATTESA", "ascolto": "ASCOLTO", "elabora": "ELABORO", "parla": "PARLO"}


def descrizione_meteo(c):
    if c == 0: return "Sereno"
    if c in (1, 2): return "Poco nuvoloso"
    if c == 3: return "Coperto"
    if c in (45, 48): return "Nebbia"
    if 51 <= c <= 57: return "Pioggerella"
    if 61 <= c <= 67: return "Pioggia"
    if 71 <= c <= 77 or c in (85, 86): return "Neve"
    if 80 <= c <= 82: return "Rovesci"
    if c >= 95: return "Temporale"
    return "—"


def prendi(url, timeout=4):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read())


def leggi_batteria():
    """Batteria del Mac con pmset. None se il computer non ha batteria (es. mini PC)."""
    try:
        out = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return None
    m = re.search(r"(\d+)%;\s*([^;]+);?\s*(\d+:\d+)?", out)
    if "InternalBattery" not in out or not m:
        return None
    stato = m.group(2).strip().lower()
    return {"pct": int(m.group(1)), "carica": stato in ("charging", "finishing charge"),
            "completa": stato == "charged", "rete": "AC Power" in out, "resto": m.group(3)}


class Dati(threading.Thread):
    """Raccoglie i dati in un thread, così la grafica non si blocca mai."""

    def __init__(self):
        super().__init__(daemon=True)
        self.server_ok = False
        self.interazione = "riposo"
        self.stato = {}
        self.meteo = None
        self.batteria = None
        self.batteria_letta = False
        self.ultimo_attivo = time.time()

    def run(self):
        t_stato = t_meteo = t_batt = 0.0
        while True:
            ora = time.time()
            try:
                self.interazione = prendi(SERVER + "/interazione", 1).get("stato", "riposo")
                self.server_ok = True
                if self.interazione != "riposo":
                    self.ultimo_attivo = ora
            except Exception:
                self.server_ok = False
            if self.server_ok and ora - t_stato > 5:
                try:
                    self.stato = prendi(SERVER + "/stato", 8)
                except Exception:
                    pass
                t_stato = ora
            if ora - t_meteo > 600:
                try:
                    url = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
                           "&current=temperature_2m,weather_code,wind_speed_10m"
                           "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max"
                           "&timezone=auto" % (LAT, LON))
                    self.meteo = prendi(url, 6)
                    t_meteo = ora
                except Exception:
                    t_meteo = ora - 540        # riprova tra un minuto
            if ora - t_batt > 20:
                self.batteria = leggi_batteria()
                self.batteria_letta = True
                t_batt = ora
            time.sleep(0.5)


def saluto_ora():
    h = time.localtime().tm_hour
    return "Buongiorno" if 5 <= h < 13 else ("Buon pomeriggio" if h < 18 else "Buonasera")


def parla(testo):
    """Fa dire una frase alla voce di Jarvis (Kokoro, dal server) con afplay di macOS."""
    def lavoro():
        try:
            rich = urllib.request.Request(SERVER + "/tts", data=json.dumps({"text": testo}).encode(),
                                          headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(rich, timeout=20) as r:
                wav = r.read()
            percorso = os.path.join(tempfile.gettempdir(), "jarvis_avvio.wav")
            with open(percorso, "wb") as f:
                f.write(wav)
            subprocess.run(["afplay", "-r", "1.15", percorso])
        except Exception:
            pass
    threading.Thread(target=lavoro, daemon=True).start()


def _posta_ok(d):
    return any("posta" in s.get("nome", "").lower() and s.get("ok") for s in d.stato.get("servizi", []))


# passi della schermata di avvio: (nome, "ho finito di controllare?", esito = (testo, riuscito))
PASSI = [
    ("INIZIALIZZAZIONE SISTEMI", lambda d, a: True, lambda d: ("OK", True)),
    ("COLLEGAMENTO AL CERVELLO", lambda d, a: d.server_ok,
     lambda d: ("OK", True) if d.server_ok else ("NON RAGGIUNGIBILE", False)),
    ("SINTESI VOCALE", lambda d, a: d.server_ok or a.server_ko,
     lambda d: ("PRONTA", True) if d.server_ok else ("NON DISPONIBILE", False)),
    ("POSTA E CALENDARIO", lambda d, a: bool(d.stato) or a.server_ko,
     lambda d: ("OK", True) if _posta_ok(d) else ("DA VERIFICARE", False)),
    ("METEO", lambda d, a: d.meteo is not None,
     lambda d: ("OK", True) if d.meteo else ("OFFLINE", False)),
    ("BATTERIA MAC", lambda d, a: d.batteria_letta,
     lambda d: ("OK", True) if d.batteria else ("NON PRESENTE", True)),
]


class Avvio(QWidget):
    """Schermata di avvio orizzontale: controlli veri, barra di caricamento e saluto a voce."""

    def __init__(self, padre, dati, alla_fine):
        super().__init__(padre)
        self.dati, self.alla_fine = dati, alla_fine
        self.righe = []                  # (nome, esito, riuscito)
        self.indice = 0
        self.server_ko = False
        self.voce_partita = False
        self.chiamato = False
        self.fine = None
        self.t0 = self.t_passo = time.time()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.passo)
        self.timer.start(33)

    def passo(self):
        ora = time.time()
        if self.indice < len(PASSI):
            nome, pronto, esito = PASSI[self.indice]
            if self.indice == len(PASSI) - 1 and not self.voce_partita:
                self.voce_partita = True        # la voce parte un attimo prima, così è pronta al saluto
                if VOCE_AVVIO and self.dati.server_ok:
                    parla("Sistemi online. %s, %s." % (saluto_ora(), NOME))
            trascorso = ora - self.t_passo
            if trascorso >= 0.45 and (pronto(self.dati, self) or trascorso > 3.0):
                testo, ok = esito(self.dati)
                if nome.startswith("COLLEGAMENTO") and not ok:
                    self.server_ko = True
                self.righe.append((nome, testo, ok))
                self.indice += 1
                self.t_passo = ora
                if self.indice == len(PASSI):
                    self.fine = ora
        elif not self.chiamato and ora - self.fine > 2.4:
            self.chiamato = True
            self.alla_fine()
        self.update()

    def paintEvent(self, _):
        r, g, b = self.window().tinta
        t = time.time() - self.t0
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.setBrush(QColor(8, 22, 45, 175))
        p.setPen(QPen(QColor(r, g, b, 130), 1.5))
        p.drawRoundedRect(QRectF(2, 2, w - 4, h - 4), 20, 20)

        # anelli rotanti a destra
        cx, cy = w - 130, h / 2
        for rr, sp, vel in [(84, 3, 55), (60, 2, -95), (38, 2, 150)]:
            p.setPen(QPen(QColor(r, g, b, 200), sp, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            ini = int(((t * vel) % 360) * 16)
            p.drawArc(QRectF(cx - rr, cy - rr, rr * 2, rr * 2), ini, 110 * 16)
            p.drawArc(QRectF(cx - rr, cy - rr, rr * 2, rr * 2), ini + 180 * 16, 70 * 16)
        nucleo = QRadialGradient(cx, cy, 30)
        nucleo.setColorAt(0, QColor(255, 255, 255, 255))
        nucleo.setColorAt(0.4, QColor(r, g, b, 220))
        nucleo.setColorAt(1, QColor(r, g, b, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(nucleo)
        p.drawEllipse(QPointF(cx, cy), 30, 30)

        # titolo e sottotitolo (diventa il saluto a fine caricamento)
        f = QFont("Menlo", 26, QFont.Weight.Bold)
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 8)
        p.setFont(f)
        p.setPen(QColor(r, g, b))
        p.drawText(QPointF(30, 58), "J.A.R.V.I.S")
        p.setFont(QFont("Menlo", 12))
        if self.fine:
            p.drawText(QPointF(32, 86), "%s, %s." % (saluto_ora(), NOME))
        else:
            p.setPen(QColor(r, g, b, 160))
            p.drawText(QPointF(32, 86), "AVVIO IN CORSO" + "." * (int(t * 3) % 4))

        # righe di controllo
        for i, (nome, esito, ok) in enumerate(self.righe):
            y = 126 + i * 28
            p.setPen(QColor(r, g, b))
            p.setFont(QFont("Menlo", 11))
            p.drawText(QPointF(32, y), nome)
            p.setPen(QColor(*(VERDE if ok else ROSSO)))
            p.setFont(QFont("Menlo", 11, QFont.Weight.Bold))
            p.drawText(QPointF(330, y), esito)
        if self.indice < len(PASSI):
            y = 126 + self.indice * 28
            p.setPen(QColor(r, g, b, 170))
            p.setFont(QFont("Menlo", 11))
            p.drawText(QPointF(32, y), PASSI[self.indice][0] + "." * (int(t * 4) % 4))

        # barra di caricamento
        x0, larg = 32, 440
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(r, g, b, 50))
        p.drawRoundedRect(QRectF(x0, h - 46, larg, 6), 3, 3)
        p.setBrush(QColor(r, g, b, 230))
        p.drawRoundedRect(QRectF(x0, h - 46, larg * self.indice / len(PASSI), 6), 3, 3)
        p.end()


class Pannello(QWidget):
    """Riquadro semi-trasparente con angoli a "L" e titolo."""

    def __init__(self, titolo):
        super().__init__()
        self.titolo = titolo
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(14, 28, 14, 12)
        self.lay.setSpacing(3)

    def paintEvent(self, _):
        r, g, b = self.window().tinta
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width() - 1, self.height() - 1
        p.setBrush(QColor(8, 22, 45, 120))
        p.setPen(QPen(QColor(r, g, b, 60), 1))
        p.drawRect(0, 0, w, h)
        p.setPen(QPen(QColor(r, g, b, 210), 2))
        L = 12
        for (x, y, dx, dy) in [(0, 0, 1, 1), (w, 0, -1, 1), (0, h, 1, -1), (w, h, -1, -1)]:
            p.drawLine(x, y, x + dx * L, y)
            p.drawLine(x, y, x, y + dy * L)
        f = QFont("Menlo", 9, QFont.Weight.Bold)
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2)
        p.setFont(f)
        p.setPen(QColor(r, g, b, 190))
        p.drawText(QPointF(14, 18), self.titolo)
        p.end()


class BarraBatteria(QWidget):
    """Batteria che si svuota e passa con continuità da verde a rosso."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(30)
        self.pct, self.carica = 0, False

    def imposta(self, pct, carica):
        self.pct, self.carica = pct, carica
        self.update()

    def paintEvent(self, _):
        r, g, b = self.window().tinta
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width() - 10, self.height() - 2
        p.setPen(QPen(QColor(r, g, b, 200), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(1, 1, w, h - 1), 5, 5)
        p.setBrush(QColor(r, g, b, 200))
        p.drawRect(QRectF(w + 2, h * 0.3, 5, h * 0.4))
        colore = QColor.fromHsvF(max(0.0, min(1.0, self.pct / 100 * 0.33)), 0.85, 1.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(colore)
        p.drawRoundedRect(QRectF(4, 4, max(0.0, (w - 6) * self.pct / 100), h - 7), 3, 3)
        if self.carica:
            p.setPen(QColor(255, 255, 255, 230))
            p.setFont(QFont("Menlo", 12, QFont.Weight.Bold))
            p.drawText(QRectF(1, 1, w, h), Qt.AlignmentFlag.AlignCenter, "⚡")
        p.end()


def etichetta(testo="", corpo=11, grassetto=False, tenue=False, rich=False):
    e = QLabel(testo)
    e.setFont(QFont("Menlo", corpo, QFont.Weight.Bold if grassetto else QFont.Weight.Normal))
    if tenue:
        e.setObjectName("tenue")
    if rich:
        e.setTextFormat(Qt.TextFormat.RichText)
    e.setWordWrap(True)
    return e


class Hud(QWidget):
    def __init__(self):
        super().__init__()
        flags = Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
        if "--normale" not in sys.argv:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.sposta = None
        self.tinta = BLU
        self.allarme = False
        self.batt_visibile = None

        # titolo e chiusura
        titolo = etichetta("J.A.R.V.I.S", 16, True)
        chiudi = QPushButton("✕")
        chiudi.setFixedSize(26, 26)
        chiudi.clicked.connect(QApplication.quit)
        alto = QHBoxLayout()
        alto.addWidget(titolo)
        alto.addStretch()
        alto.addWidget(chiudi)

        # orologio
        self.p_ora = Pannello("ORA")
        self.l_ora = etichetta("", 30, True)
        self.l_data = etichetta("", 11, tenue=True)
        self.p_ora.lay.addWidget(self.l_ora)
        self.p_ora.lay.addWidget(self.l_data)

        # meteo
        self.p_meteo = Pannello("METEO")
        self.l_temp = etichetta("—", 26, True)
        self.l_cielo = etichetta("in caricamento…", 11)
        self.l_meteo_dett = etichetta("", 10, tenue=True)
        self.p_meteo.lay.addWidget(self.l_temp)
        self.p_meteo.lay.addWidget(self.l_cielo)
        self.p_meteo.lay.addWidget(self.l_meteo_dett)

        # batteria del Mac
        self.p_batt = Pannello("BATTERIA MAC")
        self.barra = BarraBatteria()
        self.l_pct = etichetta("—", 22, True)
        self.l_batt_stato = etichetta("", 10, tenue=True)
        self.p_batt.lay.addWidget(self.barra)
        self.p_batt.lay.addWidget(self.l_pct)
        self.p_batt.lay.addWidget(self.l_batt_stato)

        # cervello
        self.p_cerv = Pannello("CERVELLO")
        self.l_cerv = etichetta("—", 20, True)
        self.l_adesso = etichetta("", 11)
        self.l_motore = etichetta("", 10, tenue=True)
        self.l_ragion = etichetta("ragionamento  —", 10, tenue=True)
        for x in (self.l_cerv, self.l_adesso, self.l_motore, self.l_ragion):
            self.p_cerv.lay.addWidget(x)

        # servizi e posta
        self.p_serv = Pannello("SERVIZI E POSTA")
        self.l_serv = etichetta("", 11, rich=True)
        self.p_serv.lay.addWidget(self.l_serv)

        # proposte
        self.p_prop = Pannello("POSTA IMPORTANTE")
        self.l_prop = etichetta("—", 10, tenue=True)
        self.p_prop.lay.addWidget(self.l_prop)

        self.contenuto = QWidget(self)
        principale = QVBoxLayout(self)
        principale.setContentsMargins(0, 0, 0, 0)
        principale.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)   # la finestra può cambiare forma
        principale.addWidget(self.contenuto)
        lay = QVBoxLayout(self.contenuto)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)
        lay.addLayout(alto)
        for pannello in (self.p_ora, self.p_meteo, self.p_batt, self.p_cerv, self.p_serv, self.p_prop):
            lay.addWidget(pannello)
        lay.addStretch()

        self.applica_tinta()
        self.dati = Dati()
        self.dati.start()
        self.area = QApplication.primaryScreen().availableGeometry()
        self.avvio_finito = False
        t = QTimer(self)
        t.timeout.connect(self.aggiorna)
        t.start(1000)
        self.aggiorna()
        # dissolvenza quando lavori in un'altra app (vedi jarvis_visibilita.py e il tasto FINESTRE)
        self.vis = Visibilita()
        self.vis.start()
        self.opacita_vis = 1.0
        t2 = QTimer(self)
        t2.timeout.connect(self.dissolvenza)
        t2.start(40)

        if "--senza-avvio" in sys.argv:
            self.fine_trasformazione(subito=True)
        else:
            # parte orizzontale al centro dello schermo con la schermata di avvio
            self.contenuto.hide()
            self.setGeometry(self.area.center().x() - 360, self.area.center().y() - 170, 720, 340)
            self.avvio = Avvio(self, self.dati, self.trasforma)
            self.avvio.setGeometry(0, 0, 720, 340)
            self.avvio.show()

    def dissolvenza(self):
        if not self.avvio_finito:
            return
        vuole = self.vis.mostra
        self.opacita_vis += ((1.0 if vuole else 0.0) - self.opacita_vis) * 0.2
        self.setWindowOpacity(max(0.0, min(1.0, self.opacita_vis)))
        if vuole and not self.isVisible():
            self.show()
        elif not vuole and self.opacita_vis < 0.02 and self.isVisible():
            self.hide()

    def altezza_finale(self):
        h = self.contenuto.layout().totalHeightForWidth(380)
        return h if h > 0 else self.contenuto.sizeHint().height()

    def posizione_finale(self):
        return QRect(self.area.right() - 400, self.area.top() + 30, 380, self.altezza_finale())

    def trasforma(self):
        """Da orizzontale a verticale: la finestra si muove e si ridimensiona, la schermata sfuma nell'HUD."""
        ef_avvio = QGraphicsOpacityEffect(self.avvio)
        ef_hud = QGraphicsOpacityEffect(self.contenuto)
        ef_hud.setOpacity(0.0)
        self.avvio.setGraphicsEffect(ef_avvio)
        self.contenuto.setGraphicsEffect(ef_hud)
        self.contenuto.show()
        geo = QPropertyAnimation(self, b"geometry")
        geo.setDuration(1000)
        geo.setStartValue(self.geometry())
        geo.setEndValue(self.posizione_finale())
        geo.setEasingCurve(QEasingCurve.Type.InOutCubic)
        sfuma_avvio = QPropertyAnimation(ef_avvio, b"opacity")
        sfuma_avvio.setDuration(450)
        sfuma_avvio.setStartValue(1.0)
        sfuma_avvio.setEndValue(0.0)
        sfuma_hud = QPropertyAnimation(ef_hud, b"opacity")
        sfuma_hud.setDuration(550)
        sfuma_hud.setStartValue(0.0)
        sfuma_hud.setEndValue(1.0)
        self.anim = QParallelAnimationGroup(self)
        self.anim.addAnimation(geo)
        self.anim.addAnimation(sfuma_avvio)
        self.anim.start()
        self.anim_hud = sfuma_hud
        QTimer.singleShot(450, sfuma_hud.start)
        QTimer.singleShot(1100, self.fine_trasformazione)

    def fine_trasformazione(self, subito=False):
        if getattr(self, "avvio", None) is not None:
            self.avvio.timer.stop()
            self.avvio.hide()
        self.contenuto.setGraphicsEffect(None)
        self.contenuto.show()
        self.avvio_finito = True
        self.setFixedWidth(380)
        self.setGeometry(self.posizione_finale())

    def applica_tinta(self):
        r, g, b = self.tinta
        self.setStyleSheet(f"""
            QLabel {{ color: rgb({r},{g},{b}); background: transparent; }}
            QLabel#tenue {{ color: rgba({r},{g},{b},170); }}
            QPushButton {{ color: rgb({r},{g},{b}); background: rgba({r},{g},{b},30);
                          border: 1px solid rgba({r},{g},{b},140); border-radius: 6px; }}
            QPushButton:hover {{ background: rgba({r},{g},{b},90); }}
        """)
        self.update()
        for pannello in self.findChildren(Pannello):
            pannello.update()

    def aggiorna(self):
        d = self.dati
        adesso = time.localtime()
        self.l_ora.setText(time.strftime("%H:%M:%S", adesso))
        self.l_data.setText("%s %d %s %d" % (GIORNI[adesso.tm_wday], adesso.tm_mday,
                                              MESI[adesso.tm_mon - 1], adesso.tm_year))

        # meteo
        if d.meteo:
            try:
                c, g = d.meteo["current"], d.meteo["daily"]
                self.l_temp.setText("%d°C" % round(c["temperature_2m"]))
                self.l_cielo.setText(descrizione_meteo(c["weather_code"]))
                self.l_meteo_dett.setText("min %d° · max %d° · pioggia %d%% · vento %d km/h" % (
                    round(g["temperature_2m_min"][0]), round(g["temperature_2m_max"][0]),
                    g["precipitation_probability_max"][0] or 0, round(c["wind_speed_10m"])))
            except Exception:
                pass

        # batteria (il pannello sparisce se il computer non ha batteria)
        bt = d.batteria
        visibile = bool(bt) or not d.batteria_letta
        if bt:
            self.barra.imposta(bt["pct"], bt["carica"])
            self.l_pct.setText("%d%%" % bt["pct"])
            if bt["completa"]:
                testo = "CARICA COMPLETA"
            elif bt["carica"]:
                testo = "IN CARICA"
            elif bt["rete"]:
                testo = "ALIMENTATORE COLLEGATO"
            elif bt["resto"]:
                o, m = bt["resto"].split(":")
                testo = ("CIRCA %d H %s MIN" % (int(o), m)) if int(o) else ("CIRCA %d MIN" % int(m))
            else:
                testo = "STIMA IN CORSO"
            self.l_batt_stato.setText(testo)
            # allarme: sotto la soglia a batteria; si spegne collegando l'alimentatore o sopra soglia + 2
            if bt["rete"] or bt["pct"] > SOGLIA_BATTERIA + 2:
                self.allarme = False
            elif bt["pct"] < SOGLIA_BATTERIA:
                self.allarme = True
        else:
            self.allarme = False
        if visibile != self.batt_visibile:
            self.batt_visibile = visibile
            self.p_batt.setVisible(visibile)
            if self.avvio_finito:
                self.resize(380, self.altezza_finale())

        # cervello
        if not d.server_ok:
            self.l_cerv.setText("INATTIVO")
            self.l_adesso.setText("server non raggiungibile")
        else:
            fermo = time.time() - d.ultimo_attivo > MINUTI_STANDBY * 60
            self.l_cerv.setText("STANDBY" if fermo else "ATTIVO")
            self.l_adesso.setText("adesso: " + STATI_NOME.get(d.interazione, "IN ATTESA"))
        self.l_motore.setText("motore  " + str(d.stato.get("motore", "—")))
        self.l_ragion.setText("ragionamento  " + str(d.stato.get("ragionamento", "—")))

        # servizi e posta
        righe = []
        for s in d.stato.get("servizi", []):
            colore = "rgb(%d,%d,%d)" % (VERDE if s.get("ok") else ROSSO)
            nota = ('  <span style="opacity:0.6">%s</span>' % s["nota"]) if s.get("nota") else ""
            righe.append('<span style="color:%s">●</span> %s%s' % (colore, s["nome"], nota))
        self.l_serv.setText("<br>".join(righe) if righe else "—")
        prop = d.stato.get("proposte", [])
        self.l_prop.setText("\n\n".join(prop) if prop else "nessuna proposta")

        nuova = ROSSO if self.allarme else BLU
        if nuova != self.tinta:
            self.tinta = nuova
            self.applica_tinta()

    # trascinare la finestra e uscire con Esc
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.sposta = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self.sposta is not None and e.buttons() & Qt.MouseButton.LeftButton:
            self.move(e.globalPosition().toPoint() - self.sposta)

    def mouseReleaseEvent(self, _):
        self.sposta = None

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            QApplication.quit()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    hud = Hud()
    hud.show()
    sys.exit(app.exec())

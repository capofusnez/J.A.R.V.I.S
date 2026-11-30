"""
Jarvis – finestra delle note: testo da copiare e incollare.
Resta nascosta. Compare da sola, nello stile blu trasparente dell'HUD, solo quando Jarvis produce un testo
da copiare (idee, copioni, risposte lunghe, cose mandate su Telegram). Resta aperta finché non la chiudi.

Avvio:  python jarvis_note.py
Uso:    COPIA mette il testo negli appunti del Mac · ✕ la chiude · si trascina tenendo premuto sul bordo o sul titolo.
        Il testo si può anche selezionare col mouse e copiare a pezzi. Esc la chiude.
"""
import json
import sys
import threading
import time
import urllib.request

from PyQt6.QtCore import QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QPushButton,
                             QTextEdit, QVBoxLayout, QWidget)

from jarvis_config import SERVER
URL_NOTA = SERVER + "/nota"
BLU = (90, 190, 255)


class Ascoltatore(threading.Thread):
    """Controlla ogni secondo se Jarvis ha prodotto una nota nuova (in un thread, senza bloccare la grafica)."""

    def __init__(self):
        super().__init__(daemon=True)
        self.ultimo_id = None      # None = non ho ancora parlato col server: la nota già presente all'avvio non deve comparire
        self.nuova = None

    def run(self):
        while True:
            try:
                with urllib.request.urlopen(URL_NOTA, timeout=2) as r:
                    d = json.loads(r.read())
                if self.ultimo_id is None:
                    self.ultimo_id = d.get("id", 0)
                elif d.get("id", 0) != self.ultimo_id:
                    self.ultimo_id = d.get("id", 0)
                    if d.get("testo", "").strip():
                        self.nuova = (d.get("titolo", "NOTA"), d["testo"])
            except Exception:
                pass
            time.sleep(1)


class FinestraNota(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.Window
                            | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)  # compare senza rubarti il focus
        self.resize(620, 440)
        self.sposta = None
        r, g, b = BLU

        self.titolo = QLabel("NOTA")
        self.titolo.setFont(QFont("Menlo", 11, QFont.Weight.Bold))
        chiudi = QPushButton("✕")
        chiudi.setFixedSize(28, 28)
        chiudi.setCursor(Qt.CursorShape.PointingHandCursor)
        chiudi.clicked.connect(self.chiudi)
        alto = QHBoxLayout()
        alto.addWidget(self.titolo)
        alto.addStretch()
        alto.addWidget(chiudi)

        self.testo = QTextEdit()
        self.testo.setReadOnly(True)
        self.testo.setFont(QFont("Menlo", 12))
        self.testo.setFrameShape(QTextEdit.Shape.NoFrame)

        self.copia = QPushButton("COPIA")
        self.copia.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copia.clicked.connect(self.copia_testo)
        basso = QHBoxLayout()
        basso.addStretch()
        basso.addWidget(self.copia)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 16, 22, 18)
        lay.addLayout(alto)
        lay.addWidget(self.testo, 1)
        lay.addLayout(basso)

        self.setStyleSheet(f"""
            QLabel {{ color: rgb({r},{g},{b}); background: transparent; }}
            QTextEdit {{ color: rgb(200,230,255); background: transparent; border: none;
                        selection-background-color: rgba({r},{g},{b},110); }}
            QPushButton {{ color: rgb({r},{g},{b}); background: rgba({r},{g},{b},35);
                          border: 1px solid rgba({r},{g},{b},160); border-radius: 6px; padding: 7px 14px; }}
            QPushButton:hover {{ background: rgba({r},{g},{b},90); }}
        """)

        # in basso a destra, vicino all'angolo, ma si può spostare dove vuoi
        area = QApplication.primaryScreen().availableGeometry()
        self.move(area.right() - self.width() - 30, area.center().y() - self.height() // 2)

        self.ascoltatore = Ascoltatore()
        self.ascoltatore.start()
        self.vuole = False
        self.opacita = 0.0
        self.ultima_opacita = -1.0
        self.setWindowOpacity(0.0)
        self.ciclo = QTimer(self)
        self.ciclo.timeout.connect(self.controlla)
        self.ciclo.start(40)

    def mostra(self, titolo, testo):
        self.titolo.setText("J.A.R.V.I.S  ·  " + titolo)
        self.testo.setPlainText(testo)
        self.copia.setText("COPIA")
        self.vuole = True
        if not self.isVisible():
            self.show()
        self.raise_()

    def chiudi(self):
        self.vuole = False

    def copia_testo(self):
        QApplication.clipboard().setText(self.testo.toPlainText())
        self.copia.setText("COPIATO ✓")

    def controlla(self):
        nuova, self.ascoltatore.nuova = self.ascoltatore.nuova, None
        if nuova:
            self.mostra(*nuova)
        self.opacita += ((1.0 if self.vuole else 0.0) - self.opacita) * 0.2
        if abs(self.opacita - self.ultima_opacita) > 0.004:
            self.setWindowOpacity(max(0.0, min(1.0, self.opacita)))
            self.ultima_opacita = self.opacita
        if not self.vuole and self.opacita < 0.02 and self.isVisible():
            self.hide()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r, g, b = BLU
        p.setBrush(QColor(8, 22, 45, 190))
        p.setPen(QPen(QColor(r, g, b, 130), 1.5))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(2, 2, -2, -2), 18, 18)
        p.end()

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
            self.chiudi()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)   # resta in vita anche quando la finestra è nascosta
    finestra = FinestraNota()
    print("Finestra note in attesa di Jarvis. Ctrl+C per uscire.")
    sys.exit(app.exec())

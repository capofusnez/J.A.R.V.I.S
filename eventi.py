"""Registro eventi in memoria: alimenta il pannello "Elaborazione dati" della pagina."""
import threading
import time

_dati = []
_n = [0]
_blocco = threading.Lock()
MAX = 200


def registra(tipo, testo, **extra):
    """tipo: ascolto, cervello, modello, voce, modulo, sistema, errore"""
    with _blocco:
        _n[0] += 1
        _dati.append({"id": _n[0], "t": time.strftime("%H:%M:%S"), "tipo": tipo, "testo": str(testo)[:300], **extra})
        del _dati[:-MAX]
    return _n[0]


def dopo(ultimo=0):
    with _blocco:
        return [e for e in _dati if e["id"] > ultimo]

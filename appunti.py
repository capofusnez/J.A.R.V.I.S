"""Gli appunti di Ultron: un file JSON accanto al programma, con ricerca per parole (nessun servizio esterno).

Si scrive con «appunta: …» e si interroga con «cosa ho scritto su …». Le parole comuni e le desinenze vengono ignorate
confrontando le prime lettere, così «latte» trova anche «latticini».
"""
import json
import re
import threading
import time
import unicodedata

from impostazioni import CARTELLA

FILE = CARTELLA / "appunti.json"
_lucchetto = threading.Lock()
VUOTE = set("""il lo la i gli le un uno una di a da in con su per tra fra e o ma che chi cui non mi ti ci vi si
sono è ho hai ha abbiamo hanno del dello della dei degli delle al allo alla ai agli alle dal dallo dalla nel nello nella
sul sulla cosa cose come quando dove quale quali questo questa quello quella mio mia miei mie tuo tua suo sua cosa
ricordi sai avevo scritto appunti note nei nelle mie miei jarvis ultron""".split())


def _parole(testo):
    t = unicodedata.normalize("NFD", testo.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return [p for p in re.findall(r"[a-z0-9]{3,}", t) if p not in VUOTE]


def _radice(p):
    return p[:5]


def _leggi():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def salva(testo):
    testo = testo.strip()
    if not testo:
        return None
    with _lucchetto:
        elenco = _leggi()
        nota = {"id": (elenco[-1]["id"] + 1) if elenco else 1, "quando": time.strftime("%Y-%m-%d %H:%M"), "testo": testo}
        elenco.append(nota)
        FILE.write_text(json.dumps(elenco, ensure_ascii=False, indent=1), encoding="utf-8")
    return nota


def tutti():
    return _leggi()


def cerca(domanda, quanti=4):
    voglio = {_radice(p) for p in _parole(domanda)}
    if not voglio:
        return []
    punteggi = []
    for n in _leggi():
        hanno = {_radice(p) for p in _parole(n["testo"])}
        punti = len(voglio & hanno)
        if punti:
            punteggi.append((punti, n["id"], n))
    punteggi.sort(key=lambda x: (-x[0], -x[1]))
    return [n for _, _, n in punteggi[:quanti]]


def collegamenti():
    """Per la mappa nella pagina: nodi (gli appunti) e legami tra appunti che condividono almeno due parole."""
    elenco = _leggi()[-60:]
    radici = [{_radice(p) for p in _parole(n["testo"])} for n in elenco]
    legami = [[i, j] for i in range(len(elenco)) for j in range(i + 1, len(elenco)) if len(radici[i] & radici[j]) >= 2]
    return {"nodi": [{"id": n["id"], "testo": n["testo"][:80]} for n in elenco], "legami": legami}

"""Il secondo cervello di Jarvis: raccoglie i tuoi appunti, li cerca per significato e disegna la rete nella pagina.

Fonti: cervello/note.md (gli appunti dettati con "appunta ...") e ogni altro file .md che metti in cervello/
(per esempio cose che vuoi che Jarvis sappia di te: un titolo con "## " per ogni argomento).
La ricerca per significato usa gli embedding gratuiti di Gemini (gemini-embedding-001), salvati in
cervello/.indice.json: ogni testo viene inviato una volta sola. Se Gemini non risponde, si torna alla
ricerca per parole come prima.
"""
import hashlib, json, math, re, time, urllib.request
from pathlib import Path

from impostazioni import CARTELLA as _CARTELLA
CERVELLO = _CARTELLA / "cervello"
INDICE = CERVELLO / ".indice.json"
MODELLO = "gemini-embedding-001"
DIMENSIONI = 768
MAX_NODI = 200
PAUSA_DOPO_ERRORE = 600          # secondi prima di riprovare Gemini dopo un errore

PAROLE_VUOTE = {"cosa", "sai", "avevo", "scritto", "hai", "appunti", "appunto", "note", "miei", "mie", "nelle", "nei",
                "della", "dello", "delle", "sulla", "sullo", "sulle", "degli", "dalle", "come", "quando", "perché",
                "perche", "quello", "quella", "ricordi", "dimmi", "puoi", "sapere", "riguardo", "propos", "jarvis",
                "questo", "questa", "anche", "sono", "stato", "essere", "fatto", "fare", "molto", "ogni", "tutto",
                "tutti", "dopo", "prima", "ancora", "senza", "solo", "più", "loro", "nostro", "vostro", "abbiamo"}

_ultimi = []
_errore_fino = 0


# ---------- Raccolta ----------

def _id(tipo, testo):
    return hashlib.md5((tipo + "|" + testo).encode()).hexdigest()[:16]


def raccogli():
    """Tutti i pezzi di conoscenza, dal più vecchio al più recente."""
    pezzi = []

    def aggiungi(etichetta, tipo, testo, data=""):
        testo = testo.strip()
        if testo:
            pezzi.append({"id": _id(tipo, testo), "e": etichetta.strip()[:40] or tipo, "t": tipo,
                          "testo": testo, "data": data})

    for f in sorted(CERVELLO.glob("*.md")):
        corpo = f.read_text(errors="ignore")
        if f.name == "note.md":
            for r in corpo.splitlines():
                if r.startswith("- "):
                    m = re.match(r"- (\d{2}/\d{2}/\d{4}) \d{2}:\d{2} (.*)", r)
                    aggiungi(m.group(2) if m else r[2:], "nota", r[2:], m.group(1) if m else "")
        else:
            for blocco in re.split(r"\n## ", corpo):
                if blocco.strip():
                    aggiungi(blocco.splitlines()[0].lstrip("# "), "info", blocco)
    return pezzi[-MAX_NODI:]


# ---------- Embedding (ricerca per significato) ----------

def _leggi_indice():
    try:
        return json.loads(INDICE.read_text())
    except Exception:
        return {}


def _embedding(testi, chiave, compito):
    """Chiede a Gemini i vettori di significato, a gruppi di 50 (una richiesta per gruppo)."""
    global _errore_fino
    if not chiave or time.time() < _errore_fino:
        return None
    vettori = []
    try:
        for i in range(0, len(testi), 50):
            corpo = json.dumps({"requests": [
                {"model": f"models/{MODELLO}", "content": {"parts": [{"text": t[:6000]}]},
                 "taskType": compito, "outputDimensionality": DIMENSIONI} for t in testi[i:i + 50]]}).encode()
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{MODELLO}:batchEmbedContents", corpo,
                {"Content-Type": "application/json", "x-goog-api-key": chiave})
            r = json.load(urllib.request.urlopen(req, timeout=60))
            vettori += [e["values"] for e in r["embeddings"]]
        return vettori
    except Exception as e:
        print("Embedding non disponibili, uso la ricerca per parole:", str(e)[:150], flush=True)
        _errore_fino = time.time() + PAUSA_DOPO_ERRORE
        return None


def _normalizza(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [round(x / n, 5) for x in v]


def aggiorna_indice(pezzi, chiave):
    """Calcola i vettori mancanti e restituisce {id: vettore} per tutti i pezzi che ce l'hanno."""
    indice = _leggi_indice()
    mancanti = [p for p in pezzi if p["id"] not in indice]
    if mancanti:
        vettori = _embedding([f"{p['t']}: {p['testo']}" for p in mancanti], chiave, "RETRIEVAL_DOCUMENT")
        if vettori:
            for p, v in zip(mancanti, vettori):
                indice[p["id"]] = _normalizza(v)
            vivi = {p["id"] for p in pezzi}
            indice = {k: v for k, v in indice.items() if k in vivi}
            CERVELLO.mkdir(exist_ok=True)
            INDICE.write_text(json.dumps(indice))
    return indice


def _simile(a, b):
    return sum(x * y for x, y in zip(a, b))


# ---------- Ricerca ----------

def _parole(testo):
    return {p for p in re.findall(r"[a-zàèéìòù0-9]{4,}", testo.lower()) if p not in PAROLE_VUOTE}


def cerca(domanda, chiave="", quanti=8):
    """Restituisce il testo dei pezzi più pertinenti. Ricorda quali erano, per farli illuminare nell'interfaccia."""
    global _ultimi
    pezzi = raccogli()
    parole = _parole(domanda)
    parola = {}
    for p in pezzi:
        testo = p["testo"].lower()
        parola[p["id"]] = sum(1 for w in parole if w in testo) / max(len(parole), 1)
    senso = {}
    indice = aggiorna_indice(pezzi, chiave)
    if indice:
        q = _embedding([domanda], chiave, "RETRIEVAL_QUERY")
        if q:
            q = _normalizza(q[0])
            senso = {p["id"]: _simile(q, indice[p["id"]]) for p in pezzi if p["id"] in indice}
    if senso:
        # vale il significato; le parole in comune danno solo una piccola spinta
        migliore = max(senso.values())
        buoni = [p for p in pezzi if senso.get(p["id"], 0) >= max(0.5, migliore - 0.15) or parola[p["id"]] >= 0.5]
        scelti = sorted(buoni, key=lambda p: -(senso.get(p["id"], 0) + 0.1 * parola[p["id"]]))[:quanti]
    else:
        scelti = sorted([p for p in pezzi if parola[p["id"]] > 0], key=lambda p: -parola[p["id"]])[:quanti]
    _ultimi = [p["e"] + "|" + p["t"] for p in scelti]
    nomi = {"nota": "Appunto", "info": "Informazione"}
    return "\n\n".join(
        f"[{nomi.get(p['t'], p['t'])}{' del ' + p['data'] if p['data'] else ''}] {p['testo'][:700]}" for p in scelti)


def ultimi():
    """I neuroni usati dall'ultima ricerca (poi si azzera)."""
    global _ultimi
    usciti, _ultimi = _ultimi, []
    return usciti


# ---------- Rete per l'interfaccia ----------

def grafo(chiave=""):
    pezzi = raccogli()
    nodi = [{"e": p["e"], "t": p["t"], "testo": p["testo"][:600]} for p in pezzi]
    legami = set()
    indice = aggiorna_indice(pezzi, chiave)
    con_vettore = [i for i, p in enumerate(pezzi) if p["id"] in indice]
    if len(con_vettore) >= 3:
        # per significato: ogni neurone si lega ai 2 più affini, se l'affinità supera la media della rete
        v = {i: indice[pezzi[i]["id"]] for i in con_vettore}
        vicini = {i: [] for i in con_vettore}
        valori = []
        for a, i in enumerate(con_vettore):
            for j in con_vettore[a + 1:]:
                s = _simile(v[i], v[j])
                valori.append(s)
                vicini[i].append((s, j))
                vicini[j].append((s, i))
        valori.sort()
        soglia = valori[int(len(valori) * 0.75)] if valori else 1
        for i in con_vettore:
            for s, j in sorted(vicini[i])[-2:]:
                if s >= soglia:
                    legami.add((min(i, j), max(i, j)))
    else:
        # per parole rare in comune, come prima
        parole = [_parole(p["testo"]) for p in pezzi]
        frequenza = {}
        for ins in parole:
            for w in ins:
                frequenza[w] = frequenza.get(w, 0) + 1
        limite = max(3, 0.3 * len(pezzi))
        parole = [{w for w in ins if frequenza[w] <= limite} for ins in parole]
        for i in range(len(pezzi)):
            for j in range(i + 1, len(pezzi)):
                if len(parole[i] & parole[j]) >= 2:
                    legami.add((i, j))
    return {"nodi": nodi, "legami": [{"a": a, "b": b} for a, b in sorted(legami)],
            "semantica": len(con_vettore) >= 3}

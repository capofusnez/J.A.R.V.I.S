"""Moduli: piccoli programmi che insegnano nuove abilità a Jarvis.

Un modulo è un file .py in moduli_utente/ con:
    NOME = "dado"                         # nome breve
    DESCRIZIONE = "Tira un dado"          # una riga
    PAROLE = ("tira un dado", "lancia il dado")   # frasi che lo attivano
    def esegui(testo): return "È uscito 4."       # ritorna la risposta parlata

Si possono scrivere a mano oppure farli creare a Jarvis ("Crea un modulo che ..."): il codice generato viene
controllato (solo librerie sicure, niente accesso ai file o al sistema), provato in un processo separato e messo
"in attesa". Si attiva solo quando l'utente conferma (parola "installa" o il pulsante nella pagina).
"""
import ast
import importlib.util
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import eventi
from impostazioni import CARTELLA

CARTELLA_MODULI = CARTELLA / "moduli_utente"
IN_ATTESA = CARTELLA_MODULI / "in_attesa"
ESEMPIO = '''NOME = "dado"
DESCRIZIONE = "Tira un dado a sei facce"
PAROLE = ("tira un dado", "lancia un dado")


def esegui(testo):
    import random
    return f"È uscito il {random.randint(1, 6)}."
'''

IMPORT_OK = {"json", "math", "re", "random", "datetime", "time", "string", "statistics", "secrets", "calendar",
             "itertools", "collections", "hashlib", "base64", "urllib.parse", "platform", "fractions",
             "decimal", "textwrap", "unicodedata", "uuid"}
NOMI_VIETATI = {"exec", "eval", "compile", "__import__", "open", "input", "globals", "locals", "vars", "getattr",
                "setattr", "delattr", "breakpoint", "exit", "quit", "memoryview", "os", "sys", "subprocess", "shutil"}

_cache = {}
_blocco = threading.Lock()


def _nome_valido(n):
    return bool(re.fullmatch(r"[a-z][a-z0-9_]{1,30}", n or ""))


def controlla(codice):
    """Ritorna (True, "") se il codice è accettabile, altrimenti (False, motivo)."""
    try:
        albero = ast.parse(codice)
    except SyntaxError as e:
        return False, f"errore di sintassi alla riga {e.lineno}"
    if len(codice) > 12000:
        return False, "codice troppo lungo"
    trovati = {"NOME": False, "PAROLE": False, "esegui": False}
    for nodo in ast.walk(albero):
        if isinstance(nodo, ast.Import):
            for a in nodo.names:
                if a.name not in IMPORT_OK:
                    return False, f"libreria non permessa: {a.name}"
        elif isinstance(nodo, ast.ImportFrom):
            if (nodo.module or "") not in IMPORT_OK or nodo.level:
                return False, f"libreria non permessa: {nodo.module}"
        elif isinstance(nodo, ast.Name) and nodo.id in NOMI_VIETATI:
            return False, f"uso non permesso di {nodo.id}"
        elif isinstance(nodo, ast.Attribute) and (nodo.attr.startswith("__") or nodo.attr in ("system", "popen", "urlopen_")):
            return False, f"attributo non permesso: {nodo.attr}"
    for nodo in albero.body:
        if isinstance(nodo, ast.Assign):
            for t in nodo.targets:
                if isinstance(t, ast.Name) and t.id in trovati:
                    trovati[t.id] = True
        elif isinstance(nodo, ast.FunctionDef) and nodo.name == "esegui":
            trovati["esegui"] = True
    mancanti = [k for k, v in trovati.items() if not v]
    return (False, "mancano: " + ", ".join(mancanti)) if mancanti else (True, "")


_PROVA = r'''
import importlib.util, sys
s = importlib.util.spec_from_file_location("m", sys.argv[1]); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
r = m.esegui(sys.argv[2])
assert isinstance(r, str) and r.strip(), "esegui deve ritornare un testo"
print(r[:200])
'''


def prova(percorso, frase=""):
    """Esegue il modulo in un processo separato con tempo massimo. Ritorna (ok, messaggio)."""
    try:
        p = subprocess.run([sys.executable, "-I", "-c", _PROVA, str(percorso), frase or "prova"],
                           capture_output=True, text=True, timeout=10)
    except subprocess.TimeoutExpired:
        return False, "il modulo ci mette troppo"
    except Exception as e:
        return False, str(e)[:120]
    if p.returncode != 0:
        return False, (p.stderr.strip().splitlines() or ["errore"])[-1][:160]
    return True, p.stdout.strip()


def estrai_codice(testo):
    m = re.search(r"```(?:python)?\s*(.*?)```", testo or "", re.S)
    return (m.group(1) if m else testo or "").strip()


def crea(descrizione, genera):
    """genera(sistema, richiesta) -> testo. Ritorna dict {ok, nome, errore, risposta}."""
    sistema = ("Scrivi un modulo Python per un assistente vocale. Rispondi SOLO con il codice. Formato obbligatorio:\n"
               + ESEMPIO + "\nRegole: PAROLE sono frasi in italiano minuscolo che attivano il modulo; esegui(testo) ritorna "
               "una frase da leggere ad alta voce, senza simboli. Librerie ammesse: "
               + ", ".join(sorted(IMPORT_OK)) + ". Vietati: file, sistema operativo, processi, eval/exec.")
    ultimo = ""
    for _ in range(2):
        grezzo = genera(sistema, descrizione + (f"\nL'ultimo tentativo non andava: {ultimo}" if ultimo else ""))
        if not grezzo:
            return {"ok": False, "errore": "il cervello non ha risposto"}
        codice = estrai_codice(grezzo)
        ok, motivo = controlla(codice)
        if ok:
            tmp = IN_ATTESA / "_prova.py"
            IN_ATTESA.mkdir(parents=True, exist_ok=True)
            tmp.write_text(codice, encoding="utf-8")
            ok, risposta = prova(tmp)
            if ok:
                nome = re.search(r'^NOME\s*=\s*["\'](.+?)["\']', codice, re.M)
                nome = re.sub(r"[^a-z0-9_]", "_", (nome.group(1) if nome else "modulo").lower())[:30]
                if not _nome_valido(nome):
                    nome = "modulo_" + str(int(time.time()) % 10000)
                tmp.replace(IN_ATTESA / (nome + ".py"))
                eventi.registra("modulo", f"Modulo '{nome}' pronto, in attesa di conferma")
                return {"ok": True, "nome": nome, "risposta": risposta}
            motivo = risposta
        ultimo = motivo
    return {"ok": False, "errore": ultimo}


def installa(nome):
    if not _nome_valido(nome) or not (IN_ATTESA / (nome + ".py")).exists():
        return False
    CARTELLA_MODULI.mkdir(exist_ok=True)
    (IN_ATTESA / (nome + ".py")).replace(CARTELLA_MODULI / (nome + ".py"))
    _cache.clear()
    eventi.registra("modulo", f"Modulo '{nome}' installato")
    return True


def rimuovi(nome, in_attesa=False):
    if not _nome_valido(nome):
        return False
    f = (IN_ATTESA if in_attesa else CARTELLA_MODULI) / (nome + ".py")
    if f.exists():
        f.unlink()
        _cache.clear()
        return True
    return False


def _carica(f):
    spec = importlib.util.spec_from_file_location("jmod_" + f.stem, f)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def attivi():
    with _blocco:
        if not CARTELLA_MODULI.exists():
            return []
        out = []
        for f in sorted(CARTELLA_MODULI.glob("*.py")):
            stamp = f.stat().st_mtime
            if f.name not in _cache or _cache[f.name][0] != stamp:
                codice = f.read_text(encoding="utf-8")
                if not controlla(codice)[0]:           # ricontrollo ad ogni caricamento: un file modificato a mano non passa
                    _cache[f.name] = (stamp, None)
                else:
                    try:
                        _cache[f.name] = (stamp, _carica(f))
                    except Exception:
                        _cache[f.name] = (stamp, None)
            if _cache[f.name][1]:
                out.append(_cache[f.name][1])
        return out


def elenco():
    def riga(f, attivo):
        try:
            cod = f.read_text(encoding="utf-8")
            d = re.search(r'^DESCRIZIONE\s*=\s*["\'](.+?)["\']', cod, re.M)
            p = re.search(r'^PAROLE\s*=\s*\((.*?)\)', cod, re.M | re.S)
            return {"nome": f.stem, "descrizione": d.group(1) if d else "", "parole": re.findall(r'["\'](.+?)["\']', p.group(1)) if p else [],
                    "attivo": attivo}
        except OSError:
            return None
    liste = [riga(f, True) for f in sorted(CARTELLA_MODULI.glob("*.py"))] if CARTELLA_MODULI.exists() else []
    attesa = [riga(f, False) for f in sorted(IN_ATTESA.glob("*.py")) if f.stem != "_prova"] if IN_ATTESA.exists() else []
    return [x for x in liste + attesa if x]


def esegui_se_richiesto(messaggio):
    """Se una frase di un modulo attivo è nel messaggio, lo esegue e ritorna la risposta; altrimenti None."""
    basso = messaggio.lower()
    for m in attivi():
        try:
            if any(p.lower() in basso for p in m.PAROLE):
                eventi.registra("modulo", f"Eseguo modulo {m.NOME}")
                r = m.esegui(messaggio)
                return str(r) if r else None
        except Exception as e:
            eventi.registra("errore", f"Modulo {getattr(m, 'NOME', '?')}: {str(e)[:80]}")
    return None

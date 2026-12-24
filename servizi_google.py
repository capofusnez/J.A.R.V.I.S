"""Collegamento a Google (Calendar e Gmail) scelto dalla pagina delle Impostazioni.

L'utente inserisce il proprio «ID client» (creato su console.cloud.google.com, tipo «App desktop»), spunta i permessi che
vuole concedere e preme «Collega»: si apre la pagina di Google dove approva. Se la pagina si apre sul computer su cui
gira Jarvis il collegamento si completa da solo; se l'approvazione avviene dal telefono basta incollare nella pagina
l'indirizzo su cui Google rimanda (anche se mostra un errore) e Jarvis ne ricava il codice.

Il token resta nel file google_token.json accanto al programma. Si può scollegare in qualsiasi momento, e i permessi
si possono cambiare ricollegando. Solo libreria standard.
"""
import base64
import hashlib
import json
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import eventi
from impostazioni import CARTELLA, PORTA, env

FILE_TOKEN = CARTELLA / "google_token.json"
AUTORIZZA = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
REVOCA = "https://oauth2.googleapis.com/revoke"

# i permessi che l'utente può spuntare: chiave -> (etichetta, scope di Google)
PERMESSI = {
    "calendario": ("Calendario: leggere e aggiungere eventi", "https://www.googleapis.com/auth/calendar.events"),
    "gmail": ("Gmail: leggere la posta (non può scrivere né cancellare)", "https://www.googleapis.com/auth/gmail.readonly"),
}
_lucchetto = threading.Lock()
_in_corso = {}       # state -> {"verifier", "permessi", "scadenza"}
_cache = {"token": None, "fino": 0.0}


def redirect_uri():
    return f"http://127.0.0.1:{PORTA}/api/google/ritorno"


def configurato():
    return bool(env.get("GOOGLE_CLIENT_ID"))


def _leggi():
    try:
        return json.loads(FILE_TOKEN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def collegato():
    return bool(_leggi().get("refresh_token"))


def permessi_attivi():
    return [p for p in _leggi().get("permessi", []) if p in PERMESSI]


def ha(permesso):
    return collegato() and permesso in permessi_attivi()


def stato():
    d = _leggi()
    return {"client": configurato(), "collegato": bool(d.get("refresh_token")), "permessi": permessi_attivi(),
            "email": d.get("email", ""), "disponibili": {k: v[0] for k, v in PERMESSI.items()}, "ritorno": redirect_uri()}


def _post(url, dati, attesa=20):
    r = urllib.request.Request(url, urllib.parse.urlencode(dati).encode(),
                               {"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(r, timeout=attesa) as ris:
            return json.load(ris)
    except urllib.error.HTTPError as e:
        try:
            corpo = json.load(e)
        except Exception:
            corpo = {}
        raise RuntimeError(corpo.get("error_description") or corpo.get("error") or f"errore {e.code}")


def inizia(permessi):
    """Ritorna l'indirizzo della pagina di Google da aprire."""
    scelti = [p for p in permessi if p in PERMESSI]
    if not configurato():
        raise RuntimeError("Prima inserisca l'ID client di Google.")
    if not scelti:
        raise RuntimeError("Scelga almeno un permesso.")
    verifier = secrets.token_urlsafe(64)
    state = secrets.token_urlsafe(16)
    with _lucchetto:
        for k in [k for k, v in _in_corso.items() if v["scadenza"] < time.time()]:
            del _in_corso[k]
        _in_corso[state] = {"verifier": verifier, "permessi": scelti, "scadenza": time.time() + 900}
    sfida = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    scope = " ".join(["openid", "email"] + [PERMESSI[p][1] for p in scelti])
    q = {"client_id": env["GOOGLE_CLIENT_ID"], "redirect_uri": redirect_uri(), "response_type": "code", "scope": scope,
         "access_type": "offline", "prompt": "consent", "state": state, "code_challenge": sfida, "code_challenge_method": "S256"}
    return AUTORIZZA + "?" + urllib.parse.urlencode(q)


def completa(indirizzo_o_codice):
    """Riceve l'indirizzo di ritorno (o il solo codice) e salva il token. Ritorna il messaggio di esito."""
    testo = (indirizzo_o_codice or "").strip()
    q = urllib.parse.parse_qs(urllib.parse.urlparse(testo).query) if "=" in testo or testo.startswith("http") else {}
    codice = (q.get("code") or [testo])[0]
    state = (q.get("state") or [""])[0]
    if q.get("error"):
        raise RuntimeError("Google ha rifiutato: " + q["error"][0])
    with _lucchetto:
        pratica = _in_corso.pop(state, None) if state else (_in_corso.pop(next(iter(_in_corso))) if len(_in_corso) == 1 else None)
    if not pratica or pratica["scadenza"] < time.time():
        raise RuntimeError("Collegamento scaduto o non avviato: ricominci da «Collega».")
    dati = {"client_id": env["GOOGLE_CLIENT_ID"], "code": codice, "code_verifier": pratica["verifier"],
            "grant_type": "authorization_code", "redirect_uri": redirect_uri()}
    if env.get("GOOGLE_CLIENT_SECRET"):
        dati["client_secret"] = env["GOOGLE_CLIENT_SECRET"]
    r = _post(TOKEN, dati)
    if not r.get("refresh_token"):
        raise RuntimeError("Google non ha rilasciato un accesso duraturo: ricolleghi.")
    email = ""
    try:
        carico = r.get("id_token", "").split(".")[1]
        email = json.loads(base64.urlsafe_b64decode(carico + "=" * (-len(carico) % 4))).get("email", "")
    except Exception:
        pass
    FILE_TOKEN.write_text(json.dumps({"refresh_token": r["refresh_token"], "permessi": pratica["permessi"], "email": email}), encoding="utf-8")
    _cache.update(token=r.get("access_token"), fino=time.time() + int(r.get("expires_in", 3000)) - 60)
    eventi.registra("sistema", "Google collegato: " + ", ".join(pratica["permessi"]))
    return "Google collegato" + (f" ({email})" if email else "") + "."


def scollega():
    d = _leggi()
    if d.get("refresh_token"):
        try:
            _post(REVOCA, {"token": d["refresh_token"]}, 10)
        except Exception:
            pass
    try:
        FILE_TOKEN.unlink()
    except OSError:
        pass
    _cache.update(token=None, fino=0.0)
    eventi.registra("sistema", "Google scollegato")


def _accesso():
    if _cache["token"] and time.time() < _cache["fino"]:
        return _cache["token"]
    d = _leggi()
    if not d.get("refresh_token"):
        raise RuntimeError("Google non è collegato.")
    dati = {"client_id": env.get("GOOGLE_CLIENT_ID", ""), "refresh_token": d["refresh_token"], "grant_type": "refresh_token"}
    if env.get("GOOGLE_CLIENT_SECRET"):
        dati["client_secret"] = env["GOOGLE_CLIENT_SECRET"]
    r = _post(TOKEN, dati)
    _cache.update(token=r["access_token"], fino=time.time() + int(r.get("expires_in", 3000)) - 60)
    return _cache["token"]


def _api(url, dati=None, metodo=None):
    r = urllib.request.Request(url, json.dumps(dati).encode() if dati is not None else None,
                               {"Authorization": "Bearer " + _accesso(), "Content-Type": "application/json"}, method=metodo)
    with urllib.request.urlopen(r, timeout=20) as ris:
        return json.load(ris)


# ------------------------------------------------------------------------------------------ calendario ---
def _rfc(t):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t)) + time.strftime("%z")[:3] + ":" + time.strftime("%z")[3:]


def eventi_calendario(giorni=2, massimo=10):
    """Elenco testuale degli eventi dei prossimi giorni (da adesso)."""
    if not ha("calendario"):
        raise RuntimeError("Il permesso Calendario non è attivo.")
    ora = time.time()
    q = urllib.parse.urlencode({"timeMin": _rfc(ora), "timeMax": _rfc(ora + giorni * 86400), "singleEvents": "true",
                                "orderBy": "startTime", "maxResults": massimo})
    righe = []
    for e in _api("https://www.googleapis.com/calendar/v3/calendars/primary/events?" + q).get("items", []):
        inizio = e.get("start", {})
        quando = inizio.get("dateTime", inizio.get("date", ""))
        quando = quando.replace("T", " alle ")[:21] if "T" in quando else quando + " (tutto il giorno)"
        righe.append(f"- {quando}: {e.get('summary', 'senza titolo')}")
    return "\n".join(righe) or "Nessun evento in programma."


def aggiungi_evento(titolo_evento, quando, minuti=60):
    """quando = secondi epoch locali. Ritorna il titolo creato."""
    if not ha("calendario"):
        raise RuntimeError("Il permesso Calendario non è attivo.")
    corpo = {"summary": titolo_evento, "start": {"dateTime": _rfc(quando)}, "end": {"dateTime": _rfc(quando + minuti * 60)}}
    _api("https://www.googleapis.com/calendar/v3/calendars/primary/events", corpo, "POST")
    eventi.registra("sistema", "Evento aggiunto: " + titolo_evento[:50])


# -------------------------------------------------------------------------------------------------- gmail ---
def posta_recente(massimo=8):
    if not ha("gmail"):
        raise RuntimeError("Il permesso Gmail non è attivo.")
    elenco = _api("https://gmail.googleapis.com/gmail/v1/users/me/messages?" + urllib.parse.urlencode(
        {"maxResults": massimo, "q": "in:inbox newer_than:3d"})).get("messages", [])
    righe = []
    for m in elenco:
        d = _api(f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{m['id']}?format=metadata&metadataHeaders=From&metadataHeaders=Subject")
        h = {x["name"]: x["value"] for x in d.get("payload", {}).get("headers", [])}
        righe.append(f"- {h.get('From', '').split('<')[0].strip()} | {h.get('Subject', '')[:100]} | {d.get('snippet', '')[:200]}")
    return "\n".join(righe) or "Nessuna email recente."


def non_lette():
    if not ha("gmail"):
        raise RuntimeError("Il permesso Gmail non è attivo.")
    r = _api("https://gmail.googleapis.com/gmail/v1/users/me/messages?" + urllib.parse.urlencode(
        {"maxResults": 50, "q": "in:inbox is:unread newer_than:1d"}))
    return len(r.get("messages", []))

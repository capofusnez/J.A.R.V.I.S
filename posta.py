"""Posta Gmail in sola lettura (IMAP). Serve una «password per le app» di Google, non la password normale."""
import email
import imaplib
import re
import time
from email.header import decode_header, make_header
from email.utils import parseaddr

from impostazioni import env


def configurata():
    return bool(env.get("GMAIL_INDIRIZZO") and env.get("GMAIL_PASSWORD_APP"))


def _testo(valore):
    try:
        return str(make_header(decode_header(valore or "")))
    except Exception:
        return valore or ""


def _anteprima(msg):
    for parte in msg.walk():
        if parte.get_content_type() == "text/plain":
            try:
                corpo = parte.get_payload(decode=True).decode(parte.get_content_charset() or "utf-8", "replace")
            except Exception:
                continue
            return re.sub(r"\s+", " ", corpo).strip()[:220]
    return ""


def recenti(massimo=8, giorni=3):
    """Elenco testuale delle ultime email: mittente, oggetto, anteprima. Solleva eccezione se l'accesso fallisce."""
    desde = time.strftime("%d-%b-%Y", time.gmtime(time.time() - giorni * 86400))
    with imaplib.IMAP4_SSL("imap.gmail.com", timeout=20) as m:
        m.login(env["GMAIL_INDIRIZZO"], env["GMAIL_PASSWORD_APP"])
        m.select("INBOX", readonly=True)
        _, trovati = m.search(None, "SINCE", desde)
        ids = trovati[0].split()[-massimo:][::-1]
        righe = []
        for i in ids:
            _, dati = m.fetch(i, "(RFC822)")
            msg = email.message_from_bytes(dati[0][1])
            mittente = parseaddr(_testo(msg.get("From")))
            righe.append(f"- {mittente[0] or mittente[1]} | {_testo(msg.get('Subject'))[:100]} | {_anteprima(msg)}")
    return "\n".join(righe) or "Nessuna email recente."


def quante_recenti(giorni=1):
    desde = time.strftime("%d-%b-%Y", time.gmtime(time.time() - giorni * 86400))
    with imaplib.IMAP4_SSL("imap.gmail.com", timeout=20) as m:
        m.login(env["GMAIL_INDIRIZZO"], env["GMAIL_PASSWORD_APP"])
        m.select("INBOX", readonly=True)
        _, trovati = m.search(None, "UNSEEN", "SINCE", desde)
        return len(trovati[0].split())

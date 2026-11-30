"""Jarvis su Telegram: scrivigli o mandagli un vocale dal telefono, ovunque tu sia.

Risponde solo alla tua chat (TELEGRAM_CHAT_ID nel .env). Ai vocali risponde anche con un vocale.
Avvio (con il server già acceso):  python telegram_bot.py
"""
import base64, json, shutil, subprocess, sys, tempfile, time, urllib.parse, urllib.request
from pathlib import Path

from impostazioni import PORTA, env

if not (env.get("TELEGRAM_BOT_TOKEN") and env.get("TELEGRAM_CHAT_ID")):
    sys.exit("Telegram non configurato: servono TELEGRAM_BOT_TOKEN e TELEGRAM_CHAT_ID nel .env (vedi README).")

TOKEN = env["TELEGRAM_BOT_TOKEN"]
MIA_CHAT = str(env["TELEGRAM_CHAT_ID"])
API = f"https://api.telegram.org/bot{TOKEN}/"
SERVER = f"http://127.0.0.1:{PORTA}"
GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/"
MODELLI_TRASCRIZIONE = ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.5-flash"]


def telegram(metodo, **parametri):
    dati = urllib.parse.urlencode(parametri).encode()
    return json.load(urllib.request.urlopen(API + metodo, dati, timeout=40))


def chiedi_a_jarvis(testo):
    req = urllib.request.Request(SERVER + "/chat", json.dumps({"message": testo}).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=120))["reply"]


def scarica_vocale(file_id):
    percorso = telegram("getFile", file_id=file_id)["result"]["file_path"]
    return urllib.request.urlopen(f"https://api.telegram.org/file/bot{TOKEN}/{percorso}", timeout=60).read()


def trascrivi(audio):
    """Prima Whisper di Groq (gratuito, veloce), poi Gemini."""
    if env.get("GROQ_API_KEY"):
        lim = "jarvisconfine"
        corpo = (f'--{lim}\r\nContent-Disposition: form-data; name="model"\r\n\r\nwhisper-large-v3-turbo\r\n'
                 f'--{lim}\r\nContent-Disposition: form-data; name="language"\r\n\r\nit\r\n'
                 f'--{lim}\r\nContent-Disposition: form-data; name="file"; filename="vocale.ogg"\r\n'
                 "Content-Type: audio/ogg\r\n\r\n").encode() + audio + f"\r\n--{lim}--\r\n".encode()
        try:
            req = urllib.request.Request("https://api.groq.com/openai/v1/audio/transcriptions", corpo, {
                "Content-Type": f"multipart/form-data; boundary={lim}", "Authorization": "Bearer " + env["GROQ_API_KEY"],
                "User-Agent": "jarvis"})
            testo = json.load(urllib.request.urlopen(req, timeout=40)).get("text", "").strip()
            if testo:
                return testo
        except Exception as e:
            print("Errore trascrizione Groq:", str(e)[:120], flush=True)
    if env.get("GEMINI_API_KEY"):
        corpo = json.dumps({"contents": [{"parts": [
            {"inline_data": {"mime_type": "audio/ogg", "data": base64.b64encode(audio).decode()}},
            {"text": "Trascrivi questo messaggio vocale in italiano. Rispondi solo con la trascrizione."}]}]}).encode()
        intestazioni = {"Content-Type": "application/json", "x-goog-api-key": env["GEMINI_API_KEY"]}
        for modello in MODELLI_TRASCRIZIONE:
            try:
                req = urllib.request.Request(GEMINI + modello + ":generateContent", corpo, intestazioni)
                return json.load(urllib.request.urlopen(req, timeout=40))["candidates"][0]["content"]["parts"][0]["text"].strip()
            except Exception as e:
                print("Errore trascrizione", modello, ":", str(e)[:120], flush=True)
    return None


def invia_vocale(testo):
    """La risposta come vocale di Telegram (serve ffmpeg installato)."""
    if not shutil.which("ffmpeg"):
        return
    req = urllib.request.Request(SERVER + "/tts", json.dumps({"text": testo}).encode(), {"Content-Type": "application/json"})
    cartella = Path(tempfile.mkdtemp())
    wav, ogg = cartella / "jarvis.wav", cartella / "jarvis.ogg"
    wav.write_bytes(urllib.request.urlopen(req, timeout=90).read())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-c:a", "libopus", "-b:a", "32k", str(ogg)], check=True)
    lim = "jarvisconfine"
    corpo = (f'--{lim}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{MIA_CHAT}\r\n'
             f'--{lim}\r\nContent-Disposition: form-data; name="voice"; filename="jarvis.ogg"\r\n'
             "Content-Type: audio/ogg\r\n\r\n").encode() + ogg.read_bytes() + f"\r\n--{lim}--\r\n".encode()
    urllib.request.urlopen(urllib.request.Request(API + "sendVoice", corpo, {"Content-Type": f"multipart/form-data; boundary={lim}"}),
                           timeout=60)
    shutil.rmtree(cartella, ignore_errors=True)


print("Bot Telegram avviato", flush=True)
offset = 0
while True:
    try:
        for u in telegram("getUpdates", offset=offset, timeout=25)["result"]:
            offset = u["update_id"] + 1
            m = u.get("message")
            if not m or str(m["chat"]["id"]) != MIA_CHAT:          # risponde solo a te
                continue
            testo, vocale = m.get("text"), m.get("voice")
            if not testo and not vocale:
                continue
            if vocale:
                try:
                    testo = trascrivi(scarica_vocale(vocale["file_id"]))
                except Exception as e:
                    print("Errore vocale:", str(e)[:150], flush=True)
                    testo = None
                if not testo:
                    telegram("sendMessage", chat_id=MIA_CHAT, text="Non sono riuscito a capire il vocale. Riprova.")
                    continue
                telegram("sendMessage", chat_id=MIA_CHAT, text="Ho capito: " + testo)
            try:
                risposta = chiedi_a_jarvis(testo)
            except Exception as e:
                print("Errore:", str(e)[:150], flush=True)
                risposta = "Non riesco a raggiungere il mio cervello. Il server di Jarvis è acceso?"
            telegram("sendMessage", chat_id=MIA_CHAT, text=risposta)
            if vocale:
                try:
                    invia_vocale(risposta)
                except Exception as e:
                    print("Errore vocale di risposta:", str(e)[:150], flush=True)
    except Exception as e:
        print("Errore Telegram:", str(e)[:150], flush=True)
        time.sleep(5)

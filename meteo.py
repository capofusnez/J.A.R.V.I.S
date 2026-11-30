"""Meteo da Open-Meteo (gratuito, senza chiave), per le coordinate LAT e LON delle impostazioni."""
import json
import time
import urllib.request

from impostazioni import env

CODICI = {0: "sereno", 1: "quasi sereno", 2: "poco nuvoloso", 3: "coperto", 45: "nebbia", 48: "nebbia con brina",
          51: "pioviggine leggera", 53: "pioviggine", 55: "pioviggine intensa", 61: "pioggia debole", 63: "pioggia",
          65: "pioggia forte", 71: "neve debole", 73: "neve", 75: "neve forte", 80: "rovesci", 81: "rovesci forti",
          82: "rovesci violenti", 95: "temporale", 96: "temporale con grandine", 99: "temporale con grandine"}
_cache = {"quando": 0.0, "chiave": None, "dati": None}


def dati():
    """Ritorna un dizionario o None (coordinate mancanti o rete assente). Risposta in cache per 10 minuti."""
    lat, lon = env.get("LAT", "").strip(), env.get("LON", "").strip()
    if not lat or not lon:
        return None
    if _cache["chiave"] == (lat, lon) and time.time() - _cache["quando"] < 600:
        return _cache["dati"]
    url = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s&timezone=auto&forecast_days=3"
           "&current=temperature_2m,weather_code,wind_speed_10m"
           "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max") % (lat, lon)
    try:
        with urllib.request.urlopen(url, timeout=8) as r:
            grezzo = json.load(r)
    except Exception:
        return _cache["dati"] if _cache["chiave"] == (lat, lon) else None
    ora, g = grezzo["current"], grezzo["daily"]
    risultato = {
        "ora": {"temp": round(ora["temperature_2m"]), "cielo": CODICI.get(ora["weather_code"], "variabile"),
                "vento": round(ora["wind_speed_10m"])},
        "giorni": [{"data": g["time"][i], "cielo": CODICI.get(g["weather_code"][i], "variabile"),
                    "min": round(g["temperature_2m_min"][i]), "max": round(g["temperature_2m_max"][i]),
                    "pioggia": g["precipitation_probability_max"][i]} for i in range(len(g["time"]))],
    }
    _cache.update(quando=time.time(), chiave=(lat, lon), dati=risultato)
    return risultato


def testo_per_il_cervello():
    d = dati()
    if not d:
        return "Il meteo non è disponibile (coordinate non impostate o rete assente): dillo all'utente."
    righe = [f"Adesso: {d['ora']['temp']} gradi, {d['ora']['cielo']}, vento {d['ora']['vento']} km/h."]
    for nome, g in zip(("Oggi", "Domani", "Dopodomani"), d["giorni"]):
        righe.append(f"{nome}: {g['cielo']}, da {g['min']} a {g['max']} gradi, probabilità di pioggia {g['pioggia']}%.")
    return "Dati meteo reali, usali per rispondere:\n" + "\n".join(righe)

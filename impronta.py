"""Impronta della voce: per rispondere solo al proprietario e ignorare TV, video e altre persone.

È un filtro leggero che gira sul computer (solo numpy): da pochi secondi di voce ricava una «firma» fatta di timbro
(MFCC) e altezza della voce, e la confronta con quella delle frasi successive. Niente audio viene salvato, solo i numeri.
Non è un sistema biometrico di sicurezza: riconosce bene voci diverse (uomo/donna, timbri distanti), meno bene voci simili.
Si regola dalla sensibilità nelle Impostazioni. Con microfoni o stanze molto diversi da quelli della registrazione conviene
registrare di nuovo.
"""
import json
import threading

import numpy as np

from impostazioni import CARTELLA, env

FILE = CARTELLA / "impronta.json"
HZ = 16000
_lucchetto = threading.Lock()
_mel_cache = {}


def _mel_banco(n_mel=40, n_fft=512, fmin=100.0, fmax=7000.0):
    chiave = (n_mel, n_fft)
    if chiave in _mel_cache:
        return _mel_cache[chiave]
    mel = lambda f: 2595 * np.log10(1 + f / 700)
    inv = lambda m: 700 * (10 ** (m / 2595) - 1)
    punti = inv(np.linspace(mel(fmin), mel(fmax), n_mel + 2))
    bin_ = np.floor((n_fft + 1) * punti / HZ).astype(int)
    banco = np.zeros((n_mel, n_fft // 2 + 1))
    for i in range(1, n_mel + 1):
        a, b, c = bin_[i - 1], bin_[i], bin_[i + 1]
        for k in range(a, b):
            banco[i - 1, k] = (k - a) / max(1, b - a)
        for k in range(b, c):
            banco[i - 1, k] = (c - k) / max(1, c - b)
    _mel_cache[chiave] = banco
    return banco


def _dct(n_in, n_out):
    k = np.arange(n_out)[:, None]
    n = np.arange(n_in)[None, :]
    return np.cos(np.pi / n_in * (n + .5) * k) * np.sqrt(2.0 / n_in)


def _fotogrammi(x, lung=400, passo=160):
    n = 1 + max(0, (len(x) - lung) // passo)
    idx = np.arange(lung)[None, :] + passo * np.arange(n)[:, None]
    return x[idx] * np.hamming(lung)


def _altezza(fot, energia_ok):
    """Frequenza fondamentale (Hz) dei fotogrammi con voce, per autocorrelazione."""
    f0 = []
    lo, hi = HZ // 400, HZ // 70
    for f in fot[energia_ok][:300]:
        f = f - f.mean()
        ac = np.correlate(f, f, "full")[len(f) - 1:]
        if ac[0] <= 0:
            continue
        ac = ac / ac[0]
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] > .45:
            f0.append(HZ / k)
    return f0


def firma(pcm):
    """pcm: bytes int16 mono 16 kHz (o array). Ritorna un vettore numpy, o None se c'è troppo poca voce."""
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float64) if isinstance(pcm, (bytes, bytearray)) else np.asarray(pcm, float)
    if len(x) < HZ * .8:
        return None
    x = np.append(x[0], x[1:] - .97 * x[:-1])
    fot = _fotogrammi(x)
    en = np.log(np.sum(fot ** 2, axis=1) + 1e-6)
    ok = en > (en.max() - 7.0)                         # tiene solo i fotogrammi con voce (circa 30 dB sotto il massimo)
    ok &= en > np.percentile(en, 35)
    if ok.sum() < 25:
        return None
    sp = np.abs(np.fft.rfft(fot[ok], 512)) ** 2
    mfcc = (_dct(40, 24) @ np.log(sp @ _mel_banco().T + 1e-8).T).T[:, 1:]
    f0 = _altezza(fot, ok)
    if len(f0) < 8:
        return None
    lf = np.log(f0)
    return np.concatenate([mfcc.mean(0), mfcc.std(0), [np.median(lf) * 6, lf.std() * 3]])


def registra(blocchi_pcm, durata_pezzo=2.0):
    """Da una lunga registrazione (bytes) ricava la media e la dispersione delle firme dei pezzi. Ritorna dict o None."""
    x = np.frombuffer(blocchi_pcm, dtype=np.int16)
    passo = int(HZ * durata_pezzo)
    firme = [f for f in (firma(x[i:i + passo]) for i in range(0, len(x) - passo + 1, passo // 2)) if f is not None]
    if len(firme) < 5:
        return None
    m = np.array(firme)
    media = m.mean(0)
    std = np.maximum(m.std(0), .5 * np.median(m.std(0)) + 1e-3)
    dist = [float(np.mean(((f - media) / std) ** 2)) for f in firme]
    return {"media": media.tolist(), "std": std.tolist(), "rif": float(np.mean(dist)), "pezzi": len(firme)}


def salva(dati):
    with _lucchetto:
        FILE.write_text(json.dumps(dati), encoding="utf-8")


def cancella():
    try:
        FILE.unlink()
    except OSError:
        pass


def carica():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def registrata():
    return carica() is not None


def sensibilita():
    """Fattore di tolleranza: più alto = accetta di più. 1.0 molto severo, 3.0 molto permissivo."""
    try:
        return max(1.0, min(4.0, float(env.get("SOGLIA_VOCE", "2.0"))))
    except ValueError:
        return 2.0


def e_il_proprietario(pcm, riferimento=None):
    """True se la voce corrisponde (o se non si può giudicare: troppo breve). Ritorna (ok, distanza)."""
    ref = riferimento or carica()
    if not ref:
        return True, 0.0
    f = firma(pcm)
    if f is None:
        return True, 0.0           # frase troppo breve per giudicare: non si blocca
    d = float(np.mean(((f - np.array(ref["media"])) / np.array(ref["std"])) ** 2))
    return d <= max(ref["rif"], 1.0) * sensibilita() * 1.5 + 2.5, d

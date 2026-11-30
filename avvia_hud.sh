#!/bin/zsh
# HUD di Jarvis per il Mac: pannello blu trasparente (ora, meteo, batteria, cervello, servizi, posta), globo
# indipendente che cambia colore quando Jarvis ascolta, pensa o parla, finestre a vetro (posta, rete degli appunti,
# conversazione) e finestra delle note da copiare. Il server di Jarvis deve essere acceso (./avvia.sh).
# Una volta sola:  .venv/bin/pip install -r requirements-hud.txt
cd "$(dirname "$0")"
PY=python3
[ -x .venv/bin/python ] && PY=.venv/bin/python
$PY jarvis_hud.py &
$PY jarvis_nucleo.py &
$PY jarvis_note.py &
$PY jarvis_finestre.py &
trap 'kill $(jobs -p) 2>/dev/null' INT TERM
wait

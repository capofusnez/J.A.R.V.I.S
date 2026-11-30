@echo off
rem Accende Jarvis su Windows. La prima volta installa da solo cio' che serve (serve Python 3.10 o piu' recente).
cd /d "%~dp0"
if not exist .venv (
  python -m venv .venv || (echo Installa Python da python.org e riprova. & pause & exit /b 1)
  .venv\Scripts\python -m pip install -q --upgrade pip
  .venv\Scripts\python -m pip install -q -r requirements.txt
)
.venv\Scripts\python avvia.py %*
pause

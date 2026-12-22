@echo off
rem Windows: instala lo necesario la primera vez y arranca el bot y el panel.
cd /d "%~dp0"
if not exist .venv (
  py -3 -m venv .venv || goto falla
  .venv\Scripts\pip install -q -r requirements.txt || goto falla
  .venv\Scripts\playwright install chromium
)
start "CENTROBET bot" /min .venv\Scripts\python -m centrobet correr
.venv\Scripts\streamlit run panel.py --server.address 127.0.0.1 --browser.gatherUsageStats false
goto :eof
:falla
echo Hace falta Python 3.11 o mas nuevo: https://www.python.org/downloads/
pause

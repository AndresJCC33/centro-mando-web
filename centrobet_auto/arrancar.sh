#!/usr/bin/env bash
# Mac o Linux: instala lo necesario la primera vez y arranca el bot y el panel.
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
  .venv/bin/playwright install chromium || echo "Sin navegador: la lectura de pantalla queda apagada, lo demás funciona."
fi
.venv/bin/python -m centrobet correr &
trap 'kill %1 2>/dev/null' EXIT
.venv/bin/streamlit run panel.py --server.address 127.0.0.1 --browser.gatherUsageStats false

"""Sondeo (solo lee): calendario y resultados de las copas UEFA en ESPN (para el motor de Champions/Europa/Conference)."""
import json
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from actualizar import bajar  # noqa: E402

for liga in ("uefa.champions", "uefa.europa", "uefa.europa.conf", "uefa.champions_qual", "uefa.europa_qual", "uefa.europa.conf_qual",
             "cze.1", "cro.1", "srb.1", "isr.1", "cyp.1", "ukr.1", "hun.1", "bul.1", "aze.1", "kaz.1", "svk.1", "svn.1", "ksa.1"):
    for f in ("20261210", "20250917"):
        try:
            d = json.loads(bajar(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{liga}/scoreboard?dates={f}"))
            lg = (d.get("leagues") or [{}])[0]
            cal = lg.get("calendar") or []
            tipo = type(cal[0]).__name__ if cal else None
            n = len(cal) if tipo == "str" else sum(len(c.get("entries", [])) for c in cal) if cal else 0
            ej = cal[:2] if tipo == "str" else [ (c.get("label"), [e.get("startDate") for e in c.get("entries", [])[:2]]) for c in cal[:2]]
            print(liga, f, "| eventos", len(d.get("events", [])), "| temporada", (lg.get("season") or {}).get("year"), "| calendario", tipo, n, ej)
        except Exception as e:  # noqa: BLE001
            print(liga, f, "error", str(e)[:100])

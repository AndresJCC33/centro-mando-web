"""Sondeo (solo lee e imprime): viento de Open-Meteo a la hora de cada juego NFL al aire libre, para medir la regla del viento."""
import base64, gzip, io, json, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pandas as pd
from curl_cffi import requests as R
C = {"NYC01": (40.834, -74.097), "BOS00": (42.065, -71.248), "KAN00": (39.1, -94.579), "PHI00": (39.952, -75.164), "SEA00": (47.606, -122.332), "DEN00": (39.739, -104.985), "PIT00": (40.441, -79.996),
     "GNB00": (44.519, -88.02), "BAL00": (39.29, -76.612), "CAR00": (35.227, -80.843), "CHI98": (41.85, -87.65), "TAM00": (27.948, -82.458), "WAS00": (38.934, -76.897), "BUF00": (42.768, -78.744),
     "CIN00": (39.127, -84.514), "NAS00": (36.166, -86.784), "CLE00": (41.499, -81.695), "MIA00": (25.942, -80.246), "JAX00": (30.332, -81.656), "SFO01": (37.354, -121.955), "OAK00": (37.752, -122.2),
     "SDG00": (32.783, -117.12), "SFO00": (37.714, -122.386), "LAX99": (34.014, -118.288), "LON00": (51.556, -0.28), "LON02": (51.604, -0.066), "LAX97": (33.864, -118.261), "MIN98": (44.976, -93.225), "MEX00": (19.303, -99.15)}
modo, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
API = {"arch": "https://archive-api.open-meteo.com/v1/archive", "pron": "https://historical-forecast-api.open-meteo.com/v1/forecast"}[modo]
g = pd.read_csv(io.StringIO(R.get("https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv", impersonate="chrome", timeout=60).text))
g = g[(g.season.between(a, b)) & g.roof.isin(["outdoors", "open"]) & g.result.notna() & g.stadium_id.isin(C)]
filas = []
for x in g.itertuples():
    t = datetime.fromisoformat(f"{x.gameday}T{x.gametime}").replace(tzinfo=ZoneInfo("America/New_York")).astimezone(ZoneInfo("UTC"))
    filas.append((x.game_id, *C[x.stadium_id], t))
print("SON juegos", len(filas))
sal, lotes = {}, [filas[i:i + 30] for i in range(0, len(filas), 30)]
def pide(l):
    q = dict(latitude=",".join(str(f[1]) for f in l), longitude=",".join(str(f[2]) for f in l), start_date=",".join(f[3].date().isoformat() for f in l),
             end_date=",".join((f[3] + timedelta(hours=3)).date().isoformat() for f in l), hourly="wind_speed_10m,wind_gusts_10m,temperature_2m,precipitation", timezone="UTC")
    ult = ""
    for i in range(4):
        try:
            r = R.get(API, params=q, timeout=30)
            if r.status_code == 200:
                return r.json()
            ult = r.text[:160]; time.sleep(20 if r.status_code == 429 else 3)
        except Exception as e:
            ult = type(e).__name__; time.sleep(3)
    print("SON fallo", ult); return None
t0 = time.time()
for n, l in enumerate(lotes):
    if time.time() - t0 > 690:
        print("SON corto en", n, "de", len(lotes)); break
    d = pide(l)
    if d:
        d = d if isinstance(d, list) else [d]
        for f, x in zip(l, d):
            h = x["hourly"]; k = f[3].replace(minute=0).strftime("%Y-%m-%dT%H:00")
            if k in h["time"]:
                i = h["time"].index(k); js = range(i, min(i + 3, len(h["time"])))
                w = [h["wind_speed_10m"][j] for j in js]
                if None not in w:
                    sal[f[0]] = [w[0], max(w), max(h["wind_gusts_10m"][j] or 0 for j in js), h["temperature_2m"][i], round(sum(h["precipitation"][j] or 0 for j in js), 1)]
    time.sleep(max(0, (n + 1) * 3.4 - (time.time() - t0)))
print("SON listos", len(sal), round(time.time() - t0), "s")
print("CRU viento_%s_%d" % (modo, a), base64.b64encode(gzip.compress(json.dumps(sal).encode())).decode())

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
APIS = {"pron": ("https://historical-forecast-api.open-meteo.com/v1/forecast", 2021, "wind_speed_10m,wind_gusts_10m"),
        "prev": ("https://previous-runs-api.open-meteo.com/v1/forecast", 2024, "wind_speed_10m,wind_speed_10m_previous_day1,wind_speed_10m_previous_day2")}
g0 = pd.read_csv(io.StringIO(R.get("https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv", impersonate="chrome", timeout=60).text))
T0 = time.time()
for modo in sys.argv[1:]:
    api, a, hv = APIS[modo]
    g = g0[(g0.season >= a) & g0.roof.isin(["outdoors", "open"]) & g0.result.notna() & g0.stadium_id.isin(C)]
    filas = []
    for x in g.itertuples():
        t = datetime.fromisoformat(f"{x.gameday}T{x.gametime}").replace(tzinfo=ZoneInfo("America/New_York")).astimezone(ZoneInfo("UTC"))
        filas.append((x.game_id, *C[x.stadium_id], t))
    lotes = [filas[i:i + 15] for i in range(0, len(filas), 15)]
    print("SON", modo, "juegos", len(filas), "lotes", len(lotes), flush=True)
    sal, fallos, t1 = {}, [], time.time()

    def pide(l):
        q = dict(latitude=",".join(str(f[1]) for f in l), longitude=",".join(str(f[2]) for f in l), start_date=",".join(f[3].date().isoformat() for f in l),
                 end_date=",".join((f[3] + timedelta(hours=3)).date().isoformat() for f in l), hourly=hv, timezone="UTC")
        ult = ""
        for i in range(3):
            try:
                r = R.get(api, params=q, timeout=45)
                if r.status_code == 200:
                    return l, r.json()
                ult = r.text[:120]
                time.sleep(15 if r.status_code == 429 else 2)
            except Exception as e:
                ult = type(e).__name__
                time.sleep(2)
        fallos.append(ult)
        return l, None

    with ThreadPoolExecutor(4) as ex:
        for l, d in ex.map(pide, lotes):
            if not d:
                continue
            for f, x in zip(l, d if isinstance(d, list) else [d]):
                h = x["hourly"]
                k = f[3].replace(minute=0).strftime("%Y-%m-%dT%H:00")
                if k in h["time"]:
                    i = h["time"].index(k)
                    js = range(i, min(i + 3, len(h["time"])))
                    sal[f[0]] = [[h[v][j] for j in js] for v in hv.split(",")]
    print("SON", modo, "listos", len(sal), "fallos", len(fallos), fallos[:2], round(time.time() - t1), "s", flush=True)
    print("CRU vt_" + modo, base64.b64encode(gzip.compress(json.dumps(sal).encode())).decode(), flush=True)

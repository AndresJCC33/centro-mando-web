"""Ensayo: corre el análisis completo sin publicar ni avisar y compara contra lo publicado."""
import base64, gzip, json, os, runpy, sys, time
os.environ.pop("NTFY_TOPIC", None)
AQ = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(AQ, "..", "datos")
t = time.time()
for s in sys.argv[1:] or ["lineas_eeuu", "analisis_juego"]:
    sys.argv = [s] + (["3"] if s == "lineas_eeuu" else [])
    try:
        runpy.run_path(os.path.join(AQ, s + ".py"), run_name="__main__")
    except SystemExit:
        pass
    print("SON corrió", s, round(time.time() - t))
for n in ("juegos_analisis.json", "lineas_eeuu.json"):
    b = base64.b64encode(gzip.compress(open(os.path.join(D, n), "rb").read())).decode()
    for i in range(0, len(b), 3000):
        print("CRU", n.split(".")[0], b[i:i + 3000])

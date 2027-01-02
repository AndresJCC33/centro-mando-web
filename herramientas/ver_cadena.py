"""Solo lectura (rama prueba-auditoria): corre mercado y reloj con el arreglo, sin publicar, y mira qué enlaces cambian y qué dice el revisor."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mercado as M, revisor as V, ojo as O
L = lambda n: json.load(open(os.path.join(V.DATOS, n + ".json"), encoding="utf-8"))
e0, v0, m0 = L("espn_enlaces"), L("vivo_enlaces")["juegos"], L("mercado")["juegos"]
m = V.Mundo()
print("=== antes", V.r_calendario(m))
M.correr()
e1, m1 = L("espn_enlaces"), L("mercado")["juegos"]
k = lambda x: (x.get("n_local"), x.get("n_visita"), x.get("invertido"))
print("=== enlaces nuevos", [(i, *k(x), x["inicio"]) for i, x in e1.items() if i not in e0])
print("=== enlaces que cambian", [(i, k(e0[i]), k(x)) for i, x in e1.items() if i in e0 and k(e0[i]) != k(x)])
print("=== enlaces que se pierden", [i for i in e0 if i not in e1])
print("=== juegos de mercado:", len(m0), "->", len(m1), "| sin nuestro nombre:", [(x["local"], x["visita"]) for x in m1 if not x.get("n_local")])
import reloj
reloj.correr()
v1 = L("vivo_enlaces")["juegos"]
print("=== vivo: nuevos", {i: e for i, e in v1.items() if i not in v0}, "| cambian", {i: (v0[i], e) for i, e in v1.items() if i in v0 and v0[i] != e}, "| se van", [i for i in v0 if i not in v1])
m = V.Mundo()
for n, nom, f in V.REVISIONES:
    if n in ("calendario", "resultados", "cuotas", "motores", "picks", "lvbp", "bajas"):
        try:
            print("===", nom, f(m))
        except Exception as ex:
            print("===", nom, type(ex).__name__, ex)
H = V._finales(m)
print("=== pantalla", O.comparar(m, [(i, "Final", [str(x) for x in H[i]["res"]]) for i in m.juegos() if i in H], V._oficiales(m)))

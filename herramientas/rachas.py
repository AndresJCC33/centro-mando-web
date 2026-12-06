"""Rachas de los equipos (señal adicional del análisis, no un filtro: no cambia ningún pick).

Sin empate (NBA, NFL, NHL, NCAAB, NCAAF, LVBP): 5 o más victorias seguidas o 5 o más derrotas seguidas.
Fútbol: además, 5 o más partidos sin perder (victorias y empates) o sin ganar (derrotas y empates), cuando la racha
sin perder (o sin ganar) es más larga que la de solo victorias (o solo derrotas).

cuentas(resultados) -> [g, p, sp, sg]: largo de la racha actual de victorias, derrotas, sin perder y sin ganar.
describir(equipo, cuentas, futbol) -> lista de {"eq", "tipo", "n", "signo"} con las rachas de 5 o más.
por_equipo(res) -> {equipo: [(fecha, "G"|"P"|"E"), ...]} desde {(local, visita, fecha): (gl, gv)}.
"""
MIN = 5


def cuentas(res):
    """res: resultados en orden cronológico ("G", "P" o "E"), el más reciente al final."""
    def largo(ok):
        n = 0
        for r in reversed(res):
            if r not in ok:
                break
            n += 1
        return n
    return [largo({"G"}), largo({"P"}), largo({"G", "E"}), largo({"P", "E"})]


def describir(eq, c, futbol=False):
    if not c:
        return []
    g, p, sp, sg = c
    out = []
    if g >= MIN:
        out.append({"eq": eq, "tipo": "victorias seguidas", "n": g, "signo": 1})
    if p >= MIN:
        out.append({"eq": eq, "tipo": "derrotas seguidas", "n": p, "signo": -1})
    if futbol:
        if sp >= MIN and sp > g:
            out.append({"eq": eq, "tipo": "partidos sin perder", "n": sp, "signo": 1})
        if sg >= MIN and sg > p:
            out.append({"eq": eq, "tipo": "partidos sin ganar", "n": sg, "signo": -1})
    return out


def por_equipo(res):
    """{(local, visita, fecha): (gl, gv)} → {equipo: [(fecha, r)]} en orden cronológico. Un mismo juego guardado dos veces
    (con local y visita al revés, como hacen algunos motores por si la casa los invierte) cuenta una sola vez."""
    vistos, out = set(), {}
    for (l, v, f), (gl, gv) in sorted(res.items(), key=lambda kv: str(kv[0][2])):
        k = (frozenset((l, v)), str(f)[:10])
        if k in vistos:
            continue
        vistos.add(k)
        rl = "G" if gl > gv else "P" if gl < gv else "E"
        rv = {"G": "P", "P": "G", "E": "E"}[rl]
        out.setdefault(l, []).append((str(f)[:10], rl))
        out.setdefault(v, []).append((str(f)[:10], rv))
    return out


def antes_de(seq, fecha):
    """Cuentas con los juegos anteriores a la fecha (AAAA-MM-DD) del partido."""
    return cuentas([r for f, r in seq if f < str(fecha)[:10]]) if seq else None


# ---------------------------------------------------------------- últimos 5 y enfrentamientos directos
def partidos(res):
    """{(local, visita, fecha): (gl, gv)} → [(fecha, local, visita, gl, gv)] en orden cronológico, sin repetidos
    (el mismo juego guardado con local y visita al revés cuenta una vez: queda el primero que se guardó)."""
    vistos, out = set(), []
    for (l, v, f), (gl, gv) in sorted(res.items(), key=lambda kv: str(kv[0][2])):
        k = (frozenset((l, v)), str(f)[:10])
        if k in vistos:
            continue
        vistos.add(k)
        out.append((str(f)[:10], l, v, int(gl), int(gv)))
    return out


def forma(lista, a, b, fecha, nom=str, n=5):
    """Últimos n juegos de a y de b, y los últimos n enfrentamientos entre ellos, todos antes de la fecha del partido.
    lista: [(fecha, local, visita, gl, gv)] cronológica. nom: clave → nombre para mostrar."""
    antes = [x for x in lista if x[0] < str(fecha)[:10]]

    def ult(eq):
        out = []
        for f, l, v, gl, gv in [x for x in antes if eq in (x[1], x[2])][-n:][::-1]:
            casa = l == eq
            gf, gc = (gl, gv) if casa else (gv, gl)
            out.append({"f": f, "rival": nom(v if casa else l), "casa": casa, "m": f"{gf}-{gc}",
                        "r": "G" if gf > gc else "P" if gf < gc else "E"})
        return out
    h2h = []
    for f, l, v, gl, gv in [x for x in antes if {x[1], x[2]} == {a, b}][-n:][::-1]:
        gana = "e" if gl == gv else ("l" if gl > gv else "v")
        quien = None if gana == "e" else (l if gana == "l" else v)
        h2h.append({"f": f, "local": nom(l), "visita": nom(v), "m": f"{gl}-{gv}", "la": l == a,
                    "g": "e" if quien is None else ("a" if quien == a else "b")})
    if not antes or (a is None and b is None):
        return None
    return {"l": ult(a), "v": ult(b), "h2h": h2h}

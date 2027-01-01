"""Las ligas de béisbol de invierno de la página (1-ene-2027: entran LIDOM y LMP junto a la LVBP). No están en ESPN: todo sale de
statsapi.mlb.com. La LVBP tiene su motor en el repositorio privado; LIDOM y LMP usan caribe.py."""
import difflib
import re
import unicodedata

# deporte de la página → lo propio de cada liga. «ronda»: cómo se llama el todos contra todos de enero (LMP no tiene: va directo a series)
LIGAS = {"LVBP": {"id": 135, "pais": "Venezuela", "nombre": "Liga Venezolana de Béisbol Profesional", "kalshi": "KXLVBPGAME", "tz": "America/Caracas"},
         "LIDOM": {"id": 131, "pais": "República Dominicana", "nombre": "Liga Dominicana de Béisbol", "kalshi": "KXLIDOMGAME", "tz": "America/Santo_Domingo"},
         "LMP": {"id": 132, "pais": "México", "nombre": "Liga Mexicana del Pacífico", "kalshi": "KXLMPGAME", "tz": "America/Hermosillo"}}
DEPS = tuple(LIGAS)
DE_ID = {v["id"]: k for k, v in LIGAS.items()}
CARIBE = ("LIDOM", "LMP")      # las que corre caribe.py
# statsapi id del equipo → ciudad sede (todos los estadios son abiertos)
SEDE = {"Tigres de Aragua": ("Maracay", "Venezuela"), "Tiburones de La Guaira": ("La Guaira", "Venezuela"), "Leones del Caracas": ("Caracas", "Venezuela"),
        "Navegantes del Magallanes": ("Valencia", "Venezuela"), "Cardenales de Lara": ("Barquisimeto", "Venezuela"), "Aguilas del Zulia": ("Maracaibo", "Venezuela"),
        "Caribes de Anzoategui": ("Puerto La Cruz", "Venezuela"), "Bravos de Margarita": ("Porlamar", "Venezuela"),
        "Tigres del Licey": ("Santo Domingo", "República Dominicana"), "Leones del Escogido": ("Santo Domingo", "República Dominicana"),
        "Águilas Cibaeñas": ("Santiago de los Caballeros", "República Dominicana"), "Estrellas Orientales": ("San Pedro de Macorís", "República Dominicana"),
        "Gigantes del Cibao": ("San Francisco de Macorís", "República Dominicana"), "Toros del Este": ("La Romana", "República Dominicana"),
        "Águilas de Mexicali": ("Mexicali", "México"), "Charros de Jalisco": ("Zapopan", "México"), "Jaguares de Nayarit": ("Tepic", "México"),
        "Cañeros de Los Mochis": ("Los Mochis", "México"), "Mayos de Navojoa": ("Navojoa", "México"), "Naranjeros de Hermosillo": ("Hermosillo", "México"),
        "Tomateros de Culiacán": ("Culiacán", "México"), "Venados de Mazatlán": ("Mazatlán", "México"), "Yaquis de Obregón": ("Ciudad Obregón", "México"),
        "Algodoneros de Guasave": ("Guasave", "México")}


def llano(t):
    return " ".join(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()))


# statsapi escribe los nombres sin tildes ni eñes; aquí entran bien escritos (los de la LVBP siguen como estaban: su historial ya los usa así)
_BIEN = {llano(n): n for n in SEDE if SEDE[n][1] != "Venezuela"}


def nombre(n):
    return _BIEN.get(llano(n), n)


def es(dep):
    return dep in LIGAS


# escudos oficiales (MLB los publica para todas las ligas de invierno) y colores: los del escudo
_ID = {"Tigres del Licey": 672, "Águilas Cibaeñas": 667, "Toros del Este": 668, "Estrellas Orientales": 669, "Gigantes del Cibao": 670, "Leones del Escogido": 671,
       "Águilas de Mexicali": 673, "Charros de Jalisco": 674, "Jaguares de Nayarit": 6483, "Cañeros de Los Mochis": 675, "Mayos de Navojoa": 676,
       "Naranjeros de Hermosillo": 677, "Tomateros de Culiacán": 678, "Venados de Mazatlán": 679, "Yaquis de Obregón": 680, "Algodoneros de Guasave": 5482}
ESCUDOS = {n: f"https://www.mlbstatic.com/team-logos/{i}.svg" if i != 6483 else f"https://midfield.mlbstatic.com/v1/team/{i}/spots/144" for n, i in _ID.items()}   # la N de Nayarit es azul oscuro: con su círculo
ESCUDO_LIGA = {"LIDOM": "iconos/ligas/lidom-g.png", "LMP": "https://r2.thesportsdb.com/images/media/league/badge/vefg091641808224.png"}
ESCUDO_LIGA_OSC = {"LIDOM": "https://www.mlbstatic.com/team-logos/league-on-dark/131.svg", "LMP": "iconos/ligas/lmp-g.png"}   # sobre fondo oscuro
COLORES = {"Tigres del Licey": ["#2a4a9b", "#ffffff"], "Águilas Cibaeñas": ["#f8cb17", "#000000"], "Toros del Este": ["#e53712", "#000000"],
           "Estrellas Orientales": ["#00754a", "#f2b01e"], "Gigantes del Cibao": ["#b41a49", "#ffffff"], "Leones del Escogido": ["#ea0029", "#ffffff"],
           "Águilas de Mexicali": ["#104e9d", "#e42430"], "Charros de Jalisco": ["#02529a", "#f0a800"], "Jaguares de Nayarit": ["#00214e", "#b4c0cc"],
           "Cañeros de Los Mochis": ["#124734", "#f0a80c"], "Mayos de Navojoa": ["#e1251b", "#905424"], "Naranjeros de Hermosillo": ["#ee7b0f", "#000000"],
           "Tomateros de Culiacán": ["#7a113a", "#ffffff"], "Venados de Mazatlán": ["#e40024", "#ffffff"], "Yaquis de Obregón": ["#0c3c84", "#ffffff"],
           "Algodoneros de Guasave": ["#87a9e2", "#001848"]}
_PAIS = {v["pais"]: k for k, v in LIGAS.items()}


def liga_de(equipo):
    """Nombre del equipo (como lo escribe statsapi) → su liga en la página, o None."""
    return _PAIS.get((SEDE.get(equipo) or (None, None))[1])


def corto(n):
    """«Leones del Escogido» → «Leones»; en su liga no se repite. La Guaira y Magallanes se conocen por la ciudad."""
    return "La Guaira" if "La Guaira" in n else n.split()[0] if n else n


def mismo(a, b, liga=False):
    """liga=True: ya se sabe que los dos son de la misma liga y basta el apodo. ¿Es el mismo equipo? Los apodos se repiten entre ligas (Tigres, Leones, Águilas): manda la última palabra, que es única."""
    a, b = llano(a).split(), llano(b).split()
    if not a or not b:
        return False
    return a == b or a[-1] == b[-1] or difflib.SequenceMatcher(None, a[-1], b[-1]).ratio() >= .8 or (len(a) == 1 or len(b) == 1) and bool(set(a) & set(b)) and a[0] == b[0] and (liga or a[0] in UNICOS)


_AP = [llano(n).split()[0] for n in SEDE]
UNICOS = {x for x in _AP if _AP.count(x) == 1}      # apodos que no se repiten en ninguna otra liga: bastan solos

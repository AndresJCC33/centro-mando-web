"""Ficha del jugador en el reloj (27-dic-2026, Andrés: «que le dé click y me traiga las estadísticas de la temporada y de los últimos juegos»).

Una sola página, reloj/u.html, que recibe en la dirección quién es y pide sus números a ESPN o a la liga al abrirla. Lo que lee e interpreta es el
mismo código de la página grande: se saca de app.js al armar el reloj, para que no haya dos versiones."""
import html
import os
import re
from urllib.parse import quote

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CAMPOS = ("ruta", "id", "nombre", "equipo", "puesto", "dorsal", "color", "lineas")


def enlace(**k):
    """La dirección de su ficha, o '' si no se sabe quién es en la fuente."""
    if not k.get("ruta") or not k.get("id"):
        return ""
    return html.escape("../u.html#" + quote("|".join(str(k.get(c) or "").replace("|", " ") for c in CAMPOS), safe="|/.,:-"))


def comun():
    with open(os.path.join(RAIZ, "app.js"), encoding="utf-8") as f:
        s = f.read()
    return s[s.index("  const FICHA_ESPN = "):s.index("  // quién es: su número de ficha")]


JS = """(()=>{const D=document,$=(q)=>D.querySelector(q),el=(t,c,x)=>{const e=D.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
%s
  const [ruta, id, n, eq, pos, num, color, li] = decodeURIComponent(location.hash.slice(1)).split('|'), dep = (ruta || '').split('/')[0], LI = Object.fromEntries((li || '').split(',').filter(Boolean).map((x) => x.split(':')));
  const hoy = new Date(), y8 = hoy.getFullYear() - (hoy.getMonth() < 8 ? 1 : 0), caja = $('#u'), N = (v) => (/^-?\\d+(\\.\\d+)?$/.test(v || '') ? +v : null);
  if (/^#[0-9a-f]{3,8}$/i.test(color || '')) D.body.style.setProperty('--c', color);
  if (num) $('.uh').append(el('u', '', num)); { const w = el('span', '', n || 'Jugador'); w.append(el('small', '', [eq, pos].filter(Boolean).join(' · '))); $('.uh').append(w); D.title = n || 'Jugador'; }
  $('.vo').addEventListener('click', (e) => { if (history.length > 1) { e.preventDefault(); history.back(); } });
  const pide = (u) => { const c = new AbortController(), t = setTimeout(() => c.abort(), 15e3); return fetch(u, { signal: c.signal }).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).finally(() => clearTimeout(t)); };
  const M = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'], dia = (t) => { const x = new Date(t).toLocaleDateString('en-CA', { timeZone: 'America/Caracas' }).split('-'); return +x[2] + ' ' + M[x[1] - 1]; };
  const pinta = (d) => {
    caja.textContent = '';
    if (!d || !d.chicos.length && !d.filas.length) { caja.append(el('p', 'nt', d ? 'Todavía no ha jugado esta temporada.' : 'La fuente no publica estadísticas de este jugador.')); return; }
    if (d.chicos.length) { const s = el('div', 'b'), g = el('dl', 'ug'); s.append(el('h2', '', d.anio ? 'Temporada ' + d.anio : 'Esta temporada')); d.chicos.slice(0, 8).forEach(([a, v], i) => { const q = el('div', i < 4 ? 'gr' : ''); q.append(el('dd', '', v), el('dt', '', a)); g.append(q); }); s.append(g); caja.append(s); }
    if (d.otras.length) { const s = el('div', 'b'); for (const [a, v] of d.otras) { const p = el('p', 'uo'); p.append(el('b', '', a), el('small', '', v)); s.append(p); } caja.append(s); }
    if (!d.filas.length) return;
    const s = el('div', 'b'), C = d.cols.map((c, i) => i).filter((i) => d.cols.length < 6 || i !== (dep === 'soccer' ? 0 : 4)).slice(0, 5), t = el('table', 'ut'), h = el('tr'), L = C.map((i) => (LI[d.cols[i][2]] ? +LI[d.cols[i][2]] : null)), hay = L.some((x) => x != null);
    s.append(el('h2', '', d.filas.length > 1 ? 'Últimos ' + d.filas.length : 'Su último juego')); for (const i of C) h.append(el('th', '', d.cols[i][1])); t.append(h);
    if (hay) { const r = el('tr', 'ul'); for (const x of L) r.append(el('td', '', x == null ? '' : x.toFixed(1))); t.append(r); }
    for (const f of d.filas) {
      const a = el('tr', 'ur'), b = el('tr'), q = el('td'); q.colSpan = C.length; q.append(el('b', '', f.rival)); if (f.casa) { const z = el('span'); z.innerHTML = '<svg class="cs" role="img" aria-label="en casa"><use href="#cs"/></svg>'; q.append(z); } q.append(' ' + [dia(f.t), f.res].filter(Boolean).join(' · ')); a.append(q);
      C.forEach((i, k) => { const v = f.v[i], x = N(v); b.append(el('td', L[k] != null && x != null ? (x > L[k] ? 'si' : 'no') : '', v == null ? '–' : v === 'Titular' ? 'Tit.' : v === 'Suplente' ? 'Sup.' : v)); }); t.append(a, b);
    }
    if (d.filas.length > 2) {
      const pie = (nom, F) => { const ys = C.map((i, k) => { const y = d.filas.map((x) => N(x.v[i])).filter((v) => v != null); return y.length ? F(y, k, i) : ''; }); if (!ys.some(Boolean)) return; const a = el('tr', 'ur'), b = el('tr', 'up'), q = el('td', '', nom); q.colSpan = C.length; a.append(q); for (const y of ys) b.append(el('td', '', y)); t.append(a, b); };
      pie('Promedio', (y, k, i) => (/^(%%|Largo)$/.test(d.cols[i][1]) || d.cols[i][0] === 'inningsPitched' ? '' : ((m) => m.toFixed(m >= 100 ? 0 : 1))(y.reduce((a, c) => a + c, 0) / y.length)));
      if (hay) pie('Pasó la línea', (y, k) => (L[k] == null ? '' : y.filter((v) => v > L[k]).length + '/' + y.length));
    }
    s.append(t); caja.append(s, el('p', 'nt', (hay ? 'Línea de TriunfoBet. ' : '') + (d.nota || '')));
  };
  const trae = () => {
    caja.textContent = ''; caja.append(el('p', 'nt', 'Buscando sus números…')); const u = `${FICHA_ESPN}${ruta}/athletes/${id}/`;
    (dep in LIGA_BEI ? pide(`https://statsapi.mlb.com/api/v1/people/${id}?hydrate=stats(group=[hitting,pitching],type=[season,gameLog],season=${y8},sportId=17,gameType=[R,F,D,L,W])`).then((j) => fichaLVBP(j, pos, dep))
      : Promise.all([pide(u + 'overview').catch((e) => { if (e.message === '404') return null; throw e; }), dep === 'soccer' ? null : pide(u + 'gamelog').catch(() => null)]).then(([o, l]) => fichaEspn(ruta, o, l)))
      .then(pinta).catch(() => { caja.textContent = ''; const b = el('button', 'ub', 'Intentar de nuevo'); b.onclick = trae; caja.append(el('p', 'nt', 'La fuente no respondió.'), b); });
  };
  if (ruta && id) trae(); else caja.append(el('p', 'nt', 'Abre un jugador desde la alineación.'));
})();
"""

CSS = """
a.ju{color:inherit;text-decoration:none}a.ju:after{content:"\\203a";margin-left:auto;padding-right:3px;color:#7d8593;font-size:18px;font-weight:600}a.bjn{color:inherit;text-decoration:underline dotted #7d8593;text-underline-offset:3px}
.uh{display:flex;align-items:center;gap:8px;margin:2px 0 4px;font-size:18px;font-weight:800;line-height:1.08}.uh u{flex:none;min-width:34px;padding:6px 3px;border-radius:9px;background:var(--c,#2c3039);text-align:center;text-decoration:none;font-size:17px;text-shadow:0 0 2px #000,0 1px 2px rgba(0,0,0,.8);box-shadow:inset 0 0 0 1px #ffffff40}.uh small{display:block;margin-top:3px;color:#c9ced7;font-size:12.5px;font-weight:600}
.ug{display:grid;grid-template-columns:1fr 1fr;gap:9px 8px;margin:5px 0 0}.ug dd{margin:0;font-size:16px;font-weight:750;line-height:1.05}.ug .gr dd{font-size:25px;font-weight:800;letter-spacing:-.4px}.ug dt{color:#aab1bd;font-size:12px;line-height:1.15}
.uo:first-child{border:0}.uo{margin:0;padding:6px 0;border-top:1px solid #262b34;font-size:13.5px}.uo small{display:block;color:#aab1bd;font-size:12px}
.ut{width:100%;border-collapse:collapse;table-layout:fixed;font-variant-numeric:tabular-nums}.ut th{padding:2px 0;color:#aab1bd;font-size:11.5px;font-weight:600;text-align:right}.ut td{padding:0 0 5px;border:0;text-align:right;font-size:15px;font-weight:700}.ut .ur td{padding:5px 0 1px;border-top:1px solid #262b34;color:#aab1bd;font-size:12px;font-weight:500;text-align:left}.ut .ur b{color:#fff;font-size:13px}.ut .ur .cs{margin-left:3px}.ut .ul td{color:#c9ced7;font-size:12.5px}.ut .up td{font-size:13.5px}.ut .si{color:#4ade80}.ut .no{color:#ff9c9c}
.ub{width:100%;padding:11px;border:0;border-radius:11px;background:#1b1f27;color:#ff6b2c;font:700 14px/1 inherit;font-family:inherit}
"""


def escribir(V, simb):
    h = (f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="disabled-adaptations" content="watch"><meta name="robots" content="noindex">'
         f'<meta name="theme-color" content="#000000"><title>Jugador</title><link rel="stylesheet" href="v.css?v={V}"></head><body class="f_">{simb}<main><p class="ar"><a class="vo" href="./">‹ Volver</a></p><p class="uh"></p><div id="u"></div></main>'
         f'<script src="u.js?v={V}"></script></body></html>\n')
    for n, t in (("u.html", h), ("u.js", js())):
        with open(os.path.join(RAIZ, "reloj", n), "w", encoding="utf-8") as f:
            f.write(t)


def js():
    return JS.replace("%s", comun(), 1).replace("%%", "%")


def nn(t):
    import unicodedata
    return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", unicodedata.normalize("NFD", str(t or "")).encode("ascii", "ignore").decode().lower()))

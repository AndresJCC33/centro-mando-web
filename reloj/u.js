(()=>{const D=document,$=(q)=>D.querySelector(q),el=(t,c,x)=>{const e=D.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
  const FICHA_ESPN = 'https://site.web.api.espn.com/apis/common/v3/sports/', FJ = {}, PLANT = {};
  const FA_NBA = [['avgPoints', 'Puntos'], ['avgRebounds', 'Rebotes'], ['avgAssists', 'Asist.'], ['avgMinutes', 'Minutos'], ['gamesPlayed', 'Juegos'], ['fieldGoalPct', 'Tiros %'], [['threePointPct', 'threePointFieldGoalPct'], 'Triples %'], ['freeThrowPct', 'Libres %'], ['avgSteals', 'Robos'], ['avgBlocks', 'Tapones'], ['avgTurnovers', 'Pérdidas'], ['avgFouls', 'Faltas']];
  // [temporada: nombre en ESPN y rótulo; los cuatro primeros van grandes], [últimos juegos: nombre, rótulo, línea de TriunfoBet, cuál mitad de «7-14»]
  const FICHAS = {
    basketball: [FA_NBA, [['minutes', 'Min'], ['points', 'Pts', 'pts'], ['totalRebounds', 'Reb', 'reb'], ['assists', 'Ast', 'ast'], ['threePointFieldGoalsMade-threePointFieldGoalsAttempted', '3P', 'tpm', 0]]],
    'hockey-G': [[['savePct', 'Atajadas %'], ['avgGoalsAgainst', 'Goles rec.'], ['wins', 'Ganados'], ['losses', 'Perdidos'], ['games', 'Juegos'], ['overtimeLosses', 'Perd. T. E.'], ['saves', 'Atajadas'], ['shutouts', 'En cero']], [['shotsAgainst', 'Tiros'], ['saves', 'Ataj.', 'sv'], ['goalsAgainst', 'Goles'], ['savePct', '%']]],
    hockey: [[['goals', 'Goles'], ['assists', 'Asist.'], ['points', 'Puntos'], ['shotsTotal', 'Tiros'], ['games', 'Juegos'], ['plusMinus', '+/−'], ['timeOnIcePerGame', 'Minutos'], ['powerPlayGoals', 'Goles sup.']], [['goals', 'G'], ['assists', 'A'], ['points', 'Pts', 'hpts'], ['shotsTotal', 'Tiros', 'sog'], ['timeOnIcePerGame', 'Min']]],
    'football-QB': [[['passingYards', 'Yardas'], ['passingTouchdowns', 'TD'], ['interceptions', 'Interc.'], ['completionPct', 'Compl. %'], ['QBRating', 'Rating'], ['sacks', 'Capturas'], ['rushingYards', 'Yds tierra'], ['rushingTouchdowns', 'TD tierra']], [['completions', 'Compl.'], ['passingYards', 'Yardas', 'pass_yds'], ['passingTouchdowns', 'TD', 'pass_td'], ['interceptions', 'Int.'], ['rushingYards', 'Tierra', 'rush_yds']]],
    'football-RB': [[['rushingYards', 'Yds tierra'], ['rushingAttempts', 'Acarreos'], ['yardsPerRushAttempt', 'Yds/acarreo'], ['rushingTouchdowns', 'TD tierra'], ['receptions', 'Recep.'], ['receivingYards', 'Yds recep.'], ['receivingTouchdowns', 'TD recep.'], ['fumblesLost', 'Balones perd.']], [['rushingAttempts', 'Acar.'], ['rushingYards', 'Yardas', 'rush_yds'], ['rushingTouchdowns', 'TD'], ['receptions', 'Rec.', 'rec'], ['receivingYards', 'Yds rec.', 'rec_yds']]],
    'football-WR': [[['receivingYards', 'Yardas'], ['receptions', 'Recep.'], ['receivingTouchdowns', 'TD'], ['receivingTargets', 'Pases a él'], ['yardsPerReception', 'Yds/recep.'], ['longReception', 'Más larga'], ['rushingYards', 'Yds tierra'], ['fumblesLost', 'Balones perd.']], [['receivingTargets', 'A él'], ['receptions', 'Rec.', 'rec'], ['receivingYards', 'Yardas', 'rec_yds'], ['receivingTouchdowns', 'TD']]],
    'football-D': [[['totalTackles', 'Tacleos'], ['sacks', 'Capturas'], ['interceptions', 'Interc.'], ['passesDefended', 'Pases def.'], ['soloTackles', 'Solo'], ['fumblesForced', 'Balones forz.'], ['fumblesRecovered', 'Balones rec.']], [['totalTackles', 'Tacleos'], ['sacks', 'Capt.'], ['interceptions', 'Int.'], ['passesDefended', 'P. def.']]],
    'football-K': [[['fieldGoalsMade-fieldGoalAttempts', 'Goles de campo'], ['fieldGoalPct', '%'], ['longFieldGoalMade', 'Más largo'], ['totalKickingPoints', 'Puntos']], [['fieldGoalsMade-fieldGoalAttempts', 'Goles c.'], ['longFieldGoalMade', 'Largo'], ['totalKickingPoints', 'Pts']]],
    'soccer-G': [[['starts', 'De titular'], ['cleanSheet', 'En cero'], ['saves', 'Atajadas'], ['goalsConceded', 'Goles rec.']], [['appearances', 'Salió'], ['saves', 'Ataj.'], ['goalsConceded', 'Goles']]],
    soccer: [[['totalGoals', 'Goles'], ['goalAssists', 'Asist.'], ['totalShots', 'Tiros'], ['starts', 'De titular'], ['shotsOnTarget', 'Al arco'], ['foulsCommitted', 'Faltas'], ['foulsSuffered', 'Faltas recib.'], ['yellowCards', 'Amarillas']], [['appearances', 'Salió'], ['totalGoals', 'G'], ['goalAssists', 'A'], ['totalShots', 'Tiros'], ['shotsOnTarget', 'Arco'], ['foulsCommitted', 'Faltas']]],
    'lvbp-P': [[['era', 'Efectividad'], ['strikeOuts', 'Ponches'], ['inningsPitched', 'Innings'], ['whip', 'WHIP'], ['gamesPlayed', 'Juegos'], ['gamesStarted', 'De abridor'], ['_gp', 'Gan.–perd.'], ['baseOnBalls', 'Boletos']], [['inningsPitched', 'Inn.'], ['hits', 'H'], ['earnedRuns', 'CL'], ['baseOnBalls', 'BB'], ['strikeOuts', 'K']]],
    'lvbp-B': [[['avg', 'Promedio'], ['homeRuns', 'Jonrones'], ['rbi', 'Impulsadas'], ['ops', 'OPS'], ['gamesPlayed', 'Juegos'], ['hits', 'Hits'], ['runs', 'Anotadas'], ['baseOnBalls', 'Boletos'], ['strikeOuts', 'Ponches'], ['doubles', 'Dobles'], ['obp', 'Se embasa'], ['stolenBases', 'Robadas']], [['_ha', 'H–VB'], ['homeRuns', 'HR'], ['rbi', 'CI'], ['runs', 'CA'], ['baseOnBalls', 'BB'], ['strikeOuts', 'K']]],
  };
  const valF = (ns, vs, k) => { const i = (Array.isArray(k) ? k : [k]).map((q) => (ns || []).indexOf(q)).find((q) => q >= 0), v = i == null ? null : (vs || [])[i]; return v == null || v === '' || v === '-' || v === '--' ? null : String(v).replace(/(\d),(?=\d{3})/g, '$1'); };
  const tipoFicha = (dep, ns) => (dep === 'basketball' ? dep : dep === 'hockey' ? (ns.includes('saves') ? 'hockey-G' : dep) : dep === 'soccer' ? (ns.includes('saves') ? 'soccer-G' : dep)
    : ns[0] === 'completions' ? 'football-QB' : ns[0] === 'rushingAttempts' ? 'football-RB' : ns[0] === 'receptions' ? 'football-WR' : ns[0] === 'totalTackles' ? 'football-D' : ns.some((n) => /fieldGoal/.test(n)) ? 'football-K' : null);
  const anioF = (dep) => { const d = new Date(), y = d.getFullYear() - (d.getMonth() < 6 ? 1 : 0); return dep === 'football' ? String(y) : `${y}-${String(y + 1).slice(2)}`; };
  // lo que devuelve ESPN → {anio, chicos: [[rótulo, valor]], otras: [[competición, texto]], cols, filas: [{rival, casa, f, res, v}]}
  const fichaEspn = (ruta, o, l) => {
    const dep = ruta.split('/')[0], st = (o || {}).statistics || {}, ns = st.names || [], F = dep === 'soccer';
    // fútbol: el registro completo rellena con ceros los juegos en que no salió; el resumen trae solo los que jugó
    const gl = F ? ((o || {}).gameLog || {}).statistics || [] : [], nl = F ? (gl[0] || {}).names || [] : (l || {}).names || [], ev = F ? ((o || {}).gameLog || {}).events || {} : (l || {}).events || {};
    const tp = tipoFicha(dep, ns.length ? ns : nl), D = FICHAS[tp]; if (!D) return null;
    const TS = ((l || {}).seasonTypes || []).filter((t) => !/preseason/i.test(t.displayName || '')), sp = st.splits || [], liga = ruta.split('/')[1];
    const s = F ? sp.find((x) => x.leagueSlug === liga) : sp.find((x) => /^regular season$/i.test(x.displayName)) || (/^\d{4}/.test((sp[0] || {}).displayName || '') ? sp[0] : null);
    const an = (t) => (String(t || '').match(/^\d{4}(-\d\d)?/) || [])[0];
    const anio = an((s || {}).displayName) || an(st.displayName) || an((TS[0] || {}).displayName) || '';
    const R = { anio, chicos: s ? D[0].map(([k, t]) => [t, valF(ns, s.stats, k)]).filter((x) => x[1] != null) : [], otras: [], cols: D[1], filas: [] };
    if (F) {
      const pe = tp === 'soccer-G' ? [['starts', 'de titular'], ['saves', 'atajadas'], ['goalsConceded', 'goles recibidos']] : [['starts', 'de titular'], ['totalGoals', 'G'], ['goalAssists', 'A'], ['totalShots', 'tiros']];
      for (const x of sp) if (x !== s && x.stats.some((v) => +v > 0)) R.otras.push([String(x.displayName).replace(/^\d{4}(-\d\d)?\s+/, '').replace(/^(International|Club) Friendly$/, 'Amistosos').replace(/^FIFA World Cup$/, 'Mundial'), pe.map(([k, t]) => `${valF(ns, x.stats, k) || 0} ${t}`).join(' · ')]);
    }
    const xs = F ? gl.flatMap((t) => t.events || []) : TS.flatMap((t) => (t.categories || []).filter((c) => c.type === 'event').flatMap((c) => c.events || []));
    for (const x of xs) {
      const e = (Array.isArray(ev) ? ev.find((q) => String(q.id) === String(x.eventId)) : ev[x.eventId]); if (!e) continue;
      const casa = e.team && e.team.id != null && e.homeTeamId != null ? String(e.team.id) === String(e.homeTeamId) : e.atVs !== '@', a = casa ? [e.homeTeamScore, e.awayTeamScore] : [e.awayTeamScore, e.homeTeamScore];
      R.filas.push({ rival: (e.opponent || {}).abbreviation || (e.opponent || {}).displayName || '', largo: (e.opponent || {}).displayName || '', casa, t: Date.parse(e.gameDate),
        res: `${{ W: 'G ', L: 'P ', D: 'E ', T: 'E ' }[e.gameResult] || ''}${a.every((q) => q != null && q !== '') ? a.join('-') : ''}`, liga: F && String(e.leagueShortName || e.leagueAbbreviation || ''),
        v: D[1].map(([k, , , m]) => { const v = valF(nl, x.stats, k); return v === 'Started' ? 'Titular' : v === 'Sub' ? 'Suplente' : v != null && m != null ? v.split('-')[m] : v; }) });
    }
    R.filas = R.filas.filter((x) => x.t).sort((a, b) => b.t - a.t).filter((x, i, y) => !i || y[i - 1].t !== x.t || y[i - 1].rival !== x.rival).slice(0, 10);
    R.nota = `Fuente: ESPN${F && R.filas.length ? '. Solo publica los últimos que jugó' : ''}`;
    return R;
  };
  const CLUB = { 692: 'Águilas', 693: 'Cardenales', 694: 'Caribes', 695: 'Leones', 696: 'Navegantes', 697: 'Tigres', 698: 'Tiburones', 699: 'Bravos', 667: 'Águilas', 673: 'Águilas', 675: 'Cañeros' };   // las demás: la primera palabra, que en su liga no se repite
  const LIGA_BEI = { lvbp: 135, lidom: 131, lmp: 132 };
  const fichaLVBP = (j, pos, ruta) => {
    const p = ((j || {}).people || [])[0]; if (!p) return null;
    const G = { hitting: { s: [], l: [] }, pitching: { s: [], l: [] } };
    // solo su liga: la fuente mezcla todas las del Caribe
    for (const x of p.stats || []) { const g = G[(x.group || {}).displayName]; if (g) g[x.type.displayName === 'season' ? 's' : 'l'].push(...(x.splits || []).filter((z) => (z.league || {}).id === LIGA_BEI[ruta])); }
    const lanza = ((p.primaryPosition || {}).abbreviation === 'P' || /^(P|Abridor)$/.test(pos || '')) && G.pitching.l.length > 0 || !G.hitting.l.length, g = lanza ? G.pitching : G.hitting, D = FICHAS[lanza ? 'lvbp-P' : 'lvbp-B'];
    const val = (s, k) => (k === '_gp' ? `${s.wins}–${s.losses}` : k === '_ha' ? `${s.hits}–${s.atBats}` : s[k] == null || /^-?[.-]+-+$/.test(s[k]) ? null : String(s[k]));
    const fase = (t) => { const xs = g.s.filter((z) => z.gameType === t); return xs.find((z) => !z.team || z.numTeams) || xs[0]; };   // con varios equipos viene uno con la suma
    const r = fase('R'), R = { anio: '', chicos: r ? D[0].map(([k, t]) => [t, val(r.stat, k)]).filter((x) => x[1] != null) : [], otras: [], cols: D[1], filas: [], nota: `Fuente: MLB, datos oficiales de la ${ruta.toUpperCase()}`, pos: (p.primaryPosition || {}).abbreviation, num: p.primaryNumber };
    for (const [t, n] of ruta === 'lmp' ? [['W', 'Final'], ['L', 'Semifinal'], ['D', 'Primera ronda'], ['F', 'Primera ronda']] : [['L', 'Round Robin'], ['D', 'Comodín'], ['F', 'Comodín'], ['W', 'Final']]) { const z = fase(t); if (z) R.otras.push([n, lanza ? `${z.stat.inningsPitched} innings · ${z.stat.era} EFE · ${z.stat.strikeOuts} K` : `${z.stat.avg} · ${z.stat.homeRuns} HR · ${z.stat.rbi} CI en ${z.stat.gamesPlayed} JJ`]); }
    R.filas = g.l.map((z) => ({ rival: CLUB[(z.opponent || {}).id] || String((z.opponent || {}).name || '').split(' ')[0], largo: (z.opponent || {}).name || '', casa: !!z.isHome, t: Date.parse(z.date + 'T12:00:00-04:00') + ((z.game || {}).gameNumber || 1),
      res: `${z.isWin == null ? '' : z.isWin ? 'Ganó' : 'Perdió'}${lanza && z.stat.gamesStarted ? ' · abrió' : ''}`, v: D[1].map(([k]) => val(z.stat, k)) })).sort((a, b) => b.t - a.t).slice(0, 10);
    return R;
  };

  const [ruta, id, n, eq, pos, num, color, li] = decodeURIComponent(location.hash.slice(1)).split('|'), dep = (ruta || '').split('/')[0], LI = Object.fromEntries((li || '').split(',').filter(Boolean).map((x) => x.split(':')));
  const hoy = new Date(), y8 = hoy.getFullYear() - (hoy.getMonth() < 8 ? 1 : 0), caja = $('#u'), N = (v) => (/^-?\d+(\.\d+)?$/.test(v || '') ? +v : null);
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
      pie('Promedio', (y, k, i) => (/^(%|Largo)$/.test(d.cols[i][1]) || d.cols[i][0] === 'inningsPitched' ? '' : ((m) => m.toFixed(m >= 100 ? 0 : 1))(y.reduce((a, c) => a + c, 0) / y.length)));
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

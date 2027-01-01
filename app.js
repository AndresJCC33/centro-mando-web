// Centro de Mando, página pública. Lee datos/vitrina.json (lo escribe el hub después de cada corrida).
(() => {
  const $ = (s) => document.querySelector(s);
  const NF = [], nf = (d) => NF[d] || (NF[d] = new Intl.NumberFormat('es-VE', { minimumFractionDigits: d, maximumFractionDigits: d }));
  const FMT_DM = new Intl.DateTimeFormat('es-VE', { day: 'numeric', month: 'short', timeZone: 'UTC' });
  const conSigno = (v, t) => (/[1-9]/.test(t) ? (v > 0 ? '+' : '−') : '') + t;   // lo que redondea a cero va sin signo
  const F = {
    u: (v) => (v == null ? '—' : conSigno(v, nf(2).format(Math.abs(v)))),
    pct: (v, d = 0) => (v == null ? '—' : nf(d).format(v * 100) + ' %'),
    pcts: (v, d = 1) => (v == null ? '—' : conSigno(v, nf(d).format(Math.abs(v) * 100)) + ' %'),
    am: (v) => (v == null || v === '' ? '—' : (v > 0 ? '+' : '−') + Math.abs(Math.round(v))),
    ll: (v) => (v == null ? '—' : nf(3).format(v)),
    dia: (f) => {
      const d = new Date(String(f).slice(0, 10) + 'T12:00:00Z');
      return Number.isNaN(+d) ? String(f) : FMT_DM.format(d);
    },
  };
  const signo = (v) => (v > 0 ? 'pos' : v < 0 ? 'neg' : '');
  const leerJSON = (u) => fetch(u, { cache: 'no-store' }).then((r) => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); });
  const LIQ = new Set(['GANADO', 'PERDIDO', 'PUSH']);
  const DECISION = { 'PICK CONFIABLE': 'Pick confiable', 'EV SIN CONFIANZA': 'Valor sin confianza', 'CONFIANZA SIN EV': 'Confianza sin valor', 'CONFIABLE BLOQUEADO': 'Frenado por el motor', 'SIN SEÑAL': 'Sin señal', DESCARTADO: 'Sin señal', SEGUIMIENTO: 'Solo seguimiento', 'NO CONFIABLE': 'No confiable', 'SIN PICK': 'Sin pick', VALOR: 'Pick de valor', CONFIABLE: 'Pick confiable' };
  const decision = (r) => {
    if (r.confiable) return 'Pick confiable';
    const base = String(r.filtro || '').split(' · ')[0];
    return DECISION[base] || (base ? base.charAt(0) + base.slice(1).toLowerCase().replace(/_/g, ' ') : 'Sin pick');
  };

  let D = null;
  let dep = 'Todos';
  const tabla = (nombre) => {
    const t = D.tablas[nombre];
    if (!t) return [];
    return t.data.map((fila) => Object.fromEntries(t.cols.map((c, i) => [c, t.dic && t.dic[c] && typeof fila[i] === 'number' ? t.dic[c][fila[i]] : fila[i]])));
  };
  const T = {};
  // 1-ene (Andrés): arriba se elige el deporte; los que tienen varias ligas las abren debajo. «dep» puede ser Todos, un deporte o una liga
  const FAMILIA = { 'Básquet': ['NBA', 'NCAAB'], 'Béisbol': ['LVBP', 'LIDOM', 'LMP', 'MLB'], Americano: ['NFL', 'NCAAF'] };
  const famDe = (d) => Object.keys(FAMILIA).find((k) => k === d || FAMILIA[k].includes(d)) || d;
  const enDep = (d) => dep === 'Todos' || d === dep || (FAMILIA[dep] || []).includes(d);
  const varias = () => dep === 'Todos' || !!FAMILIA[dep];
  const nomDep = () => ({ 'Básquet': 'básquet', 'Béisbol': 'béisbol', Americano: 'fútbol americano', 'Fútbol': 'fútbol', NHL: 'hockey' }[dep] || dep);
  const deDep = (filas) => filas.filter((r) => enDep(r.deporte));
  // 26-dic: pedirle la fecha a toLocaleDateString miles de veces tardaba segundos; un solo formato y cada fecha se calcula una vez
  const FMT_DIA = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Caracas', year: 'numeric', month: '2-digit', day: '2-digit' });
  const hoy = () => FMT_DIA.format(new Date());
  const menos = (f, n) => new Date(Date.parse(f + 'T12:00:00Z') - n * 86400000).toISOString().slice(0, 10);
  // béisbol de invierno (sale de statsapi.mlb.com, no de ESPN): 1-ene-2027 entran LIDOM y LMP junto a la LVBP
  const BEIS = ['LVBP', 'LIDOM', 'LMP'], esBei = (d) => BEIS.includes(d);
  const corto = (r, eq) => (esBei(r.deporte) ? String(eq || '').split(' ')[0] : String(eq || ''));
  const final = (r) => {
    if (!r.marcador) return '—';
    const p = String(r.marcador).split('-');
    if (p.length !== 2 || !(r.deporte === 'NBA' || esBei(r.deporte)) || !r.visitante) return String(r.marcador);
    return `${corto(r, r.visitante)} ${p[0]} – ${p[1]} ${corto(r, r.local)}`;
  };

  const fila = (tbody, celdas, clase) => {
    const tr = document.createElement('tr');
    if (clase) tr.className = clase;
    for (const c of celdas) {
      const td = document.createElement('td');
      if (c && typeof c === 'object') { td.textContent = c.t; if (c.c) td.className = c.c; } else td.textContent = c == null ? '—' : c;
      tr.append(td);
    }
    tbody.append(tr);
  };
  const llenar = (sel, filas, vacio) => {
    const tbody = $(sel + ' tbody');
    tbody.replaceChildren();
    if (!filas.length) {
      const tr = document.createElement('tr');
      const td = document.createElement('td');
      td.colSpan = $(sel + ' thead tr').children.length;
      td.className = 'tenue';
      td.textContent = vacio;
      tr.append(td);
      tbody.append(tr);
      return;
    }
    for (const f of filas) fila(tbody, f.celdas, f.clase);
  };
  const AMPM = /\s?([ap])\.\s?m\./gi;   // «1:51 a. m.» → «1:51 am»
  const el = (tag, clase, texto) => { const e = document.createElement(tag); if (clase) e.className = clase; if (texto != null) e.textContent = texto; return e; };
  // cada sección por separado: si un dato raro rompe una, las demás siguen funcionando
  const seguro = (f, ...a) => { try { return f(...a); } catch (e) { console.error(f.name, e); return undefined; } };

  // ---------- Cabecera ----------
  const pintarCabecera = () => {
    const previa = deDep(T.previa);
    const fechas = [...new Set(previa.map((r) => r.fecha))].sort();
    const dia = hoy();   // solo la jornada de hoy: lo de días anteriores vive en Resultados
    const delDia = previa.filter((r) => r.fecha === dia);
    const conf = delDia.filter((r) => r.confiable).length;
    const cuando = dia === hoy() ? 'Hoy' : dia ? `El ${F.dia(dia)}` : 'Hoy';
    const nombre = dep === 'Todos' ? '' : ` de ${nomDep()}`;
    $('#titular').textContent = !delDia.length ? `Todavía no hay juegos${nombre} de hoy cargados` : conf ? `${cuando}: ${conf} pick${conf === 1 ? '' : 's'} confiable${conf === 1 ? '' : 's'}${nombre}` : `${cuando} no hay pick confiable${nombre}`;
    const liq = deDep(T.picks).filter((p) => p.tipo === 'PICK' && LIQ.has(p.resultado));
    const u = liq.reduce((s, p) => s + (p.unidades || 0), 0);
    $('#bajada').textContent = `${delDia.length} juego${delDia.length === 1 ? '' : 's'} evaluado${delDia.length === 1 ? '' : 's'} por el motor.` + (liq.length ? ` En la temporada, los picks reales${nombre} llevan ${F.u(u)} unidades en ${liq.length} apuestas.` : ` Todavía no hay picks reales${nombre} liquidados.`);
    if (dep === 'MLB') {
      $('#titular').textContent = 'MLB en stand-by hasta 2027';
      $('#bajada').textContent = 'No hay juegos hasta la próxima temporada. El historial de 2026 está en la pestaña Historial.';
    } else if (SOLO_PRECIO.has(dep)) {
      const vp = (PR && PR.picks ? PR.picks : []).filter((x) => enDep(x.deporte) && String(x.inicio || '').slice(0, 10) === dia);
      const c = vp.filter((x) => APOSTABLE.has(x.tipo)).length;
      const jj = ligasPrecio().reduce((s, l) => s + l.partidos.filter((p) => String(p.inicio || '').slice(0, 10) === dia).length, 0);
      $('#titular').textContent = c ? `Hoy: ${c} pick${c === 1 ? '' : 's'} confiable${c === 1 ? '' : 's'} de ${nomDep()}` : jj ? `Hoy no hay pick confiable de ${nomDep()}` : `Hoy no hay juegos de ${nomDep()} con cuotas`;
      $('#bajada').textContent = `${jj} juego${jj === 1 ? '' : 's'} vigilado${jj === 1 ? '' : 's'} hoy contra el precio justo de Pinnacle. Detalle en la pestaña Precios.`;
    }
    return dia;
  };
  const SOLO_PRECIO = new Set(['NCAAB', 'NHL', 'NFL', 'NCAAF', 'Americano']);

  // ---------- Hoy ----------
  const pintarHoy = (dia) => {
    const cp = $('#hoy-picks');
    cp.replaceChildren();
    const mios = deDep(T.picks).filter((p) => p.fecha === dia && p.tipo === 'PICK');
    if (mios.length) {
      const g = el('div', 'picks');
      for (const p of mios) {
        const a = el('article', 'pick');
        a.append(el('span', 'liga', p.competicion && p.competicion !== p.deporte ? `${p.deporte} · ${p.competicion}` : p.deporte));
        a.append(el('span', 'partido', p.partido));
        a.append(el('span', 'sel', p.seleccion));
        a.append(el('span', 'cuota', `${p.mercado} a ${F.am(p.cuota_am)}`));
        const det = [];
        if (p.p_modelo != null) det.push(`el motor le da ${F.pct(p.p_modelo)}`);
        if (p.ev != null) det.push(`valor esperado ${F.pcts(p.ev)}`);
        if (p.resultado !== 'PENDIENTE') det.push(p.resultado.toLowerCase() + (p.marcador ? ` (${p.marcador})` : ''));
        if (det.length) a.append(el('span', 'detalle', det.join('; ')));
        g.append(a);
      }
      cp.append(g);
    } else {
      const d = el('div', 'sin-pick');
      d.append(el('b', '', dia === hoy() ? 'Hoy no hay pick confiable.' : 'Sin pick confiable en la última jornada cargada.'));
      d.append(el('span', 'detalle', 'Ningún juego cumplió todas las reglas. Abajo está lo que el motor ve en cada uno y por qué no pasó.'));
      cp.append(d);
    }
    const caja = $('#hoy-juegos');
    caja.replaceChildren();
    const delDia = deDep(T.previa).filter((r) => r.fecha === dia).sort((a, b) => Number(b.confiable) - Number(a.confiable) || String(a.deporte).localeCompare(b.deporte) || (b.p_fav || 0) - (a.p_fav || 0));
    if (SOLO_PRECIO.has(dep)) {
      const n = pintarMotorEEUU(caja, dia);
      if (!n) caja.append(el('p', 'vacio', `Hoy no hay juegos de ${nomDep()} con cuotas.`));
    }
    if (!delDia.length && !SOLO_PRECIO.has(dep)) caja.append(el('p', 'vacio', 'Todavía no hay juegos de hoy. Aparecen cuando se cargan las cuotas del día.'));
    for (const r of delDia) {
      const a = el('article', 'juego');
      a.dataset.estado = r.confiable ? 'pick' : r.fav_ok === 1 ? 'acerto' : r.fav_ok === 0 ? 'fallo' : '';
      a.append(el('span', 'liga', r.competicion && r.competicion !== r.deporte ? `${r.deporte} · ${r.competicion}` : r.deporte));
      a.append(el('span', 'partido', r.partido));
      a.append(el('span', 'gana', r.favorito === 'Empate' ? `Empate ${F.pct(r.p_fav)}` : `${corto(r, r.favorito)} ${F.pct(r.p_fav)}`));
      const det = [];
      if (r.cuota_fav_am != null) a.append(el('span', 'cuota', `Cuota ${F.am(r.cuota_fav_am)}`));
      if (r.p_mer_fav != null) det.push(`la casa le da ${F.pct(r.p_mer_fav)}`);
      if (r.total_pred != null) det.push(`total ${nf(1).format(r.total_pred)}${r.linea_total != null ? `, línea ${nf(1).format(r.linea_total)}` : ''}`);
      if (det.length) a.append(el('span', 'detalle', det.join('; ')));
      a.append(el('span', 'decision', decision(r) + (r.confiable && r.senal ? `: ${r.senal}` : '')));
      if (!r.confiable && r.senal) a.append(el('span', 'detalle', `Mejor señal: ${r.senal}${r.senal_ev != null ? ` (EV ${F.pcts(r.senal_ev)})` : ''}`));
      if (r.marcador) a.append(el('span', 'detalle', `Final: ${final(r)}`));
      const an = analisisDe(r.deporte, r.local, r.visitante);
      if (an) a.append(an);
      caja.append(a);
    }
    const pend = deDep(T.picks).filter((p) => p.resultado === 'PENDIENTE').sort((a, b) => String(a.fecha).localeCompare(b.fecha));
    llenar('#hoy-pend', pend.map((p) => ({ celdas: [F.dia(p.fecha), p.partido, p.seleccion, { t: F.am(p.cuota_am), c: 'n' }, p.tipo === 'PICK' ? 'Real' : 'Simulado'] })), 'No hay picks esperando resultado.');
  };

  // ---------- Resultados ----------
  const enDia = (f) => {
    const v = $('#res-dia').value;
    const h = hoy();
    f = String(f).slice(0, 10);
    if (v === 'todos') return true;
    if (v === 'hoy') return f === h;
    if (v === 'ayer') return f === menos(h, 1);
    return f >= menos(h, 6) && f <= h;
  };
  const pintarResultados = () => {
    const juegos = deDep(T.previa).filter((r) => enDia(r.fecha)).sort((a, b) => String(b.fecha).localeCompare(a.fecha) || String(a.deporte).localeCompare(b.deporte));
    const term = juegos.filter((r) => r.fav_ok != null);
    const ok = term.filter((r) => r.fav_ok === 1).length;
    $('#res-resumen').textContent = !juegos.length ? '' : `${juegos.length} juegos. El favorito del motor acertó ${ok} de ${term.length} terminados${term.length ? ` (${F.pct(ok / term.length)})` : ''}.`;
    llenar('#res-juegos', juegos.map((r) => ({ celdas: [F.dia(r.fecha), r.partido, r.favorito ? `${corto(r, r.favorito)} ${F.pct(r.p_fav)}` : '—', { t: F.am(r.cuota_fav_am), c: 'n' }, final(r), { t: r.fav_ok === 1 ? 'Acertó' : r.fav_ok === 0 ? 'Falló' : 'Pendiente', c: r.fav_ok === 1 ? 'pos' : r.fav_ok === 0 ? 'neg' : 'tenue' }, decision(r)] })), 'Sin juegos evaluados en esos días.');
    const picks = deDep(T.picks).filter((p) => enDia(p.fecha)).sort((a, b) => String(b.fecha).localeCompare(a.fecha));
    llenar('#res-picks', picks.map((p) => ({ celdas: [F.dia(p.fecha), p.partido, p.seleccion, { t: F.am(p.cuota_am), c: 'n' }, { t: p.resultado.charAt(0) + p.resultado.slice(1).toLowerCase(), c: p.resultado === 'GANADO' ? 'pos' : p.resultado === 'PERDIDO' ? 'neg' : 'tenue' }, { t: F.u(p.unidades), c: 'n ' + signo(p.unidades) }, p.tipo === 'PICK' ? 'Real' : 'Simulado'] })), 'Sin picks en esos días.');
  };

  // ---------- Rendimiento ----------
  const pintarRendimiento = () => {
    const picks = deDep(T.picks).filter((p) => String(p.fecha) < '2026-11-26');
    const reales = picks.filter((p) => p.tipo === 'PICK' && LIQ.has(p.resultado));
    const u = reales.reduce((s, p) => s + (p.unidades || 0), 0);
    const g = reales.filter((p) => p.resultado === 'GANADO').length;
    const pe = reales.filter((p) => p.resultado === 'PERDIDO').length;
    const pu = reales.filter((p) => p.resultado === 'PUSH').length;
    const k = $('#ren-kpis');
    k.replaceChildren();
    const kpi = (valor, etiqueta, clase) => { const d = el('div'); d.append(el('b', clase, valor), el('span', '', etiqueta)); k.append(d); };
    kpi(reales.length ? F.u(u) : '—', 'unidades', signo(u));
    kpi(reales.length ? F.pcts(u / reales.length) : '—', 'ROI', signo(u));
    kpi(`${g}-${pe}-${pu}`, 'ganados, perdidos, push');
    kpi(String(reales.length), 'apuestas liquidadas');

    const motores = deDep(T.motores);
    llenar('#ren-motores', motores.map((m) => {
      const suyos = picks.filter((p) => p.motor === m.motor);
      const r = suyos.filter((p) => p.tipo === 'PICK' && LIQ.has(p.resultado));
      const s = suyos.filter((p) => p.tipo === 'SIMULADO' && LIQ.has(p.resultado));
      const ur = r.reduce((x, p) => x + (p.unidades || 0), 0);
      const us = s.reduce((x, p) => x + (p.unidades || 0), 0);
      const c = (res) => r.filter((p) => p.resultado === res).length;
      return { celdas: [m.motor, m.estado, { t: `${c('GANADO')}-${c('PERDIDO')}-${c('PUSH')}`, c: 'n' }, { t: r.length ? F.u(ur) : '—', c: 'n ' + signo(ur) }, { t: r.length ? F.pcts(ur / r.length) : '—', c: 'n ' + signo(ur) }, { t: String(suyos.filter((p) => p.resultado === 'PENDIENTE').length), c: 'n' }, { t: s.length ? F.u(us) : '—', c: 'n ' + signo(us) }] };
    }), 'Sin motores para este deporte.');
    grafico(reales);
  };
  const grafico = (reales) => {
    const caja = $('#ren-grafico');
    caja.replaceChildren();
    if (!reales.length) { caja.append(el('p', 'vacio', 'Todavía no hay picks reales liquidados para graficar.')); return; }
    const porDia = new Map();
    for (const p of reales) porDia.set(p.fecha, (porDia.get(p.fecha) || 0) + (p.unidades || 0));
    let ac = 0;
    const pts = [...porDia].sort((a, b) => a[0].localeCompare(b[0])).map(([f, v]) => { ac += v; return { f, t: Date.parse(f + 'T12:00:00Z'), v: ac }; });
    const W = Math.max(320, caja.clientWidth - 24);
    const H = 220;
    const m = { l: 44, r: 16, t: 14, b: 26 };
    const xs = pts.map((p) => p.t);
    const ys = [0, ...pts.map((p) => p.v)];
    const x0 = Math.min(...xs);
    const x1 = Math.max(...xs) === x0 ? x0 + 86400000 : Math.max(...xs);
    const y0 = Math.min(...ys);
    const y1 = Math.max(...ys) === y0 ? y0 + 1 : Math.max(...ys);
    const x = (t) => m.l + ((t - x0) / (x1 - x0)) * (W - m.l - m.r);
    const y = (v) => H - m.b - ((v - y0) / (y1 - y0)) * (H - m.t - m.b);
    const NS = 'http://www.w3.org/2000/svg';
    const s = (tag, attrs, texto) => { const e = document.createElementNS(NS, tag); for (const [a, v] of Object.entries(attrs)) e.setAttribute(a, v); if (texto != null) e.textContent = texto; return e; };
    const svg = s('svg', { viewBox: `0 0 ${W} ${H}` });
    for (const v of [y0, 0, y1].filter((v, i, a) => a.indexOf(v) === i)) {
      svg.append(s('line', { x1: m.l, x2: W - m.r, y1: y(v), y2: y(v), stroke: v === 0 ? '#a3abbf' : '#3d445b', 'stroke-width': 1 }));
      svg.append(s('text', { x: m.l - 6, y: y(v) + 4, 'text-anchor': 'end' }, v === 0 ? '0' : F.u(v)));
    }
    const color = getComputedStyle(document.body).getPropertyValue('--acento').trim() || '#f1592a';
    svg.append(s('polyline', { points: pts.map((p) => `${x(p.t)},${y(p.v)}`).join(' '), fill: 'none', stroke: color, 'stroke-width': 2.5, 'stroke-linejoin': 'round' }));
    for (const p of pts) { const c = s('circle', { cx: x(p.t), cy: y(p.v), r: 3.5, fill: color }); c.append(s('title', {}, `${F.dia(p.f)}: ${F.u(p.v)} u acumuladas`)); svg.append(c); }
    svg.append(s('text', { x: m.l, y: H - 6 }, F.dia(pts[0].f)));
    if (pts.length > 1) svg.append(s('text', { x: W - m.r, y: H - 6, 'text-anchor': 'end' }, F.dia(pts[pts.length - 1].f)));
    const ult = pts[pts.length - 1];
    svg.append(s('text', { x: Math.min(x(ult.t), W - m.r) - 6, y: y(ult.v) - 8, 'text-anchor': 'end', style: `fill:${color};font-weight:600` }, `${F.u(ult.v)} u`));
    caja.append(svg);
  };

  // ---------- Motor ----------
  const pintarMotor = () => {
    const por = new Map();
    for (const r of deDep(T.modelo)) {
      const a = por.get(r.motor) || { motor: r.motor, n: 0, ok: 0, nm: 0, lm: 0, lk: 0 };
      a.n += r.n || 0; a.ok += r.aciertos || 0; a.nm += r.n_mer || 0; a.lm += r.ll_mod_m || 0; a.lk += r.ll_mer || 0;
      por.set(r.motor, a);
    }
    llenar('#mot-calidad', [...por.values()].map((a) => {
      const lm = a.nm ? a.lm / a.nm : null;
      const lk = a.nm ? a.lk / a.nm : null;
      const mejor = lm == null ? '—' : lm < lk ? 'El motor' : 'El mercado';
      return { celdas: [a.motor, { t: String(a.n), c: 'n' }, { t: a.n ? F.pct(a.ok / a.n, 1) : '—', c: 'n' }, { t: F.ll(lm), c: 'n' }, { t: F.ll(lk), c: 'n' }, { t: mejor, c: mejor === 'El motor' ? 'pos' : '' }] };
    }), 'Aún no hay juegos terminados con cuota.');
    const juegos = deDep(T.juegos).filter((j) => j.origen === 'real').sort((a, b) => String(b.fecha).localeCompare(a.fecha)).slice(0, 150);
    llenar('#mot-juegos', juegos.map((j) => ({ celdas: [F.dia(j.fecha), j.partido, j.marcador || '—', { t: F.pct(j.p_mod), c: 'n' }, { t: F.pct(j.p_mer), c: 'n' }, { t: j.fav_ok === 1 ? 'Acertó' : 'Falló', c: j.fav_ok === 1 ? 'pos' : 'neg' }] })), 'Sin juegos terminados todavía.');
  };

  // ---------- Explorar ----------
  const ORDEN = ['PICK CONFIABLE', 'CONFIABLE BLOQUEADO', 'EV SIN CONFIANZA', 'CONFIANZA SIN EV', 'SIN SEÑAL'];
  const pintarExplorar = () => {
    const g = new Map();
    for (const r of deDep(T.filtros)) {
      const k = r.motor + '|' + r.filtro;
      const a = g.get(k) || { motor: r.motor, filtro: r.filtro, n: 0, ga: 0, pe: 0, pu: 0, u: 0 };
      if (LIQ.has(r.resultado)) { a.n += 1; a.u += r.unidades || 0; if (r.resultado === 'GANADO') a.ga += 1; else if (r.resultado === 'PERDIDO') a.pe += 1; else a.pu += 1; }
      g.set(k, a);
    }
    const filas = [...g.values()].sort((a, b) => a.motor.localeCompare(b.motor) || ORDEN.indexOf(a.filtro) - ORDEN.indexOf(b.filtro));
    llenar('#exp-filtros', filas.map((a) => ({ celdas: [a.motor, DECISION[a.filtro] || a.filtro, { t: a.n + (a.n && a.n < 100 ? ' *' : ''), c: 'n' }, { t: `${a.ga}-${a.pe}-${a.pu}`, c: 'n' }, { t: a.n ? F.u(a.u) : '—', c: 'n ' + (a.n >= 100 ? signo(a.u) : 'tenue') }, { t: a.n ? F.pcts(a.u / a.n) : '—', c: 'n ' + (a.n >= 100 ? signo(a.u) : 'tenue') }] })), dep === 'Fútbol' ? 'El motor de fútbol no clasifica por estos filtros.' : 'Sin lados clasificados todavía.');
  };

  // ---------- Ligas ----------
  let P = { ligas: [] };
  const ligasDisponibles = () => {
    const pos = P.ligas.filter((l) => enDep(l.deporte)).map((l) => l.liga);
    const hist = [...new Set(deDep(T.previa).map((r) => r.competicion || r.deporte))];
    return [...new Set([...pos, ...hist])];
  };
  const ult5 = (txt) => {
    const s = el('span', 'ult');
    for (const r of String(txt || '')) { const i = el('i', '', r); i.dataset.r = r; s.append(i); }
    return s;
  };
  const pintarLigas = () => {
    const sel = $('#lig-sel');
    const ligas = ligasDisponibles();
    const antes = sel.value;
    sel.replaceChildren(...ligas.map((l) => new Option(l, l)));
    sel.value = ligas.includes(antes) ? antes : (ligas[0] || '');
    const liga = sel.value;
    const L = P.ligas.find((l) => l.liga === liga);
    const cab = $('#lig-tabla thead tr');
    const tb = $('#lig-tabla tbody');
    cab.replaceChildren();
    tb.replaceChildren();
    if (!L) {
      $('#lig-nota').textContent = liga ? 'Todavía no hay tabla de posiciones para esta liga.' : 'Sin ligas para este deporte.';
    } else {
      $('#lig-nota').textContent = `Temporada ${L.temporada}. A favor y en contra: promedio de ${L.unidad} por juego. Actualizado el ${L.actualizado}.`;
      const cols = L.empates ? ['#', 'Equipo', 'PJ', 'G', 'E', 'P', 'Pts', 'Últimos 5', 'Racha', 'Casa', 'Visita', 'A favor', 'En contra']
        : ['#', 'Equipo', 'PJ', 'G', 'P', '% G', 'Últimos 5', 'Racha', 'Casa', 'Visita', 'A favor', 'En contra'];
      for (const c of cols) { const th = el('th', ['#', 'Equipo', 'Últimos 5'].includes(c) ? '' : 'n', c); cab.append(th); }
      L.equipos.forEach((e, i) => {
        const tr = document.createElement('tr');
        const td = (t, c) => { const d = el('td', c || 'n', t); tr.append(d); return d; };
        td(String(i + 1), 'pos-n');
        td(e.equipo, ' ');
        td(String(e.pj)); td(String(e.g));
        if (L.empates) td(String(e.e));
        td(String(e.p));
        td(L.empates ? String(e.pts) : nf(3).format(e.pct));
        td('', ' ').append(ult5(e.ult5));
        td(e.racha, 'n ' + (e.racha[0] === 'G' ? 'pos' : e.racha[0] === 'P' ? 'neg' : ''));
        td(e.casa); td(e.visita);
        td(nf(1).format(e.pf)); td(nf(1).format(e.pc));
        tb.append(tr);
      });
    }
    const hist = T.previa.filter((r) => (r.competicion || r.deporte) === liga).sort((a, b) => String(b.fecha).localeCompare(a.fecha));
    const term = hist.filter((r) => r.fav_ok != null);
    const ok = term.filter((r) => r.fav_ok === 1).length;
    const pk = T.picks.filter((p) => (p.competicion || p.deporte) === liga && p.tipo === 'PICK' && LIQ.has(p.resultado));
    const u = pk.reduce((x, p) => x + (p.unidades || 0), 0);
    $('#lig-resumen').textContent = !hist.length ? '' : `El favorito del motor acertó ${ok} de ${term.length} juegos terminados${term.length ? ` (${F.pct(ok / term.length)})` : ''}.` + (pk.length ? ` Picks reales: ${pk.filter((p) => p.resultado === 'GANADO').length} ganados de ${pk.length}, ${F.u(u)} unidades.` : ' Sin picks reales liquidados.');
    llenar('#lig-hist', hist.slice(0, 120).map((r) => ({ celdas: [F.dia(r.fecha), r.partido, r.favorito ? `${corto(r, r.favorito)} ${F.pct(r.p_fav)}` : '—', { t: F.am(r.cuota_fav_am), c: 'n' }, final(r), { t: r.fav_ok === 1 ? 'Acertó' : r.fav_ok === 0 ? 'Falló' : 'Pendiente', c: r.fav_ok === 1 ? 'pos' : r.fav_ok === 0 ? 'neg' : 'tenue' }, decision(r)] })), 'El motor todavía no ha evaluado juegos de esta liga.');
  };


  let FUT = null;
  const RES = { L: 'Local', E: 'Empate', V: 'Visita' };
  const PROB_MIN = 0.45;
  const estadoFut = (p) => {
    if (!p.tipo_pick) return null;
    if (/NO CONFIABLE/.test(p.tipo_pick)) return { ok: false, txt: 'No confiable (no apostar)' };
    if (p.pick_prob != null && p.pick_prob < PROB_MIN) return { ok: false, txt: `Valor sin confianza: prob. ${F.pct(p.pick_prob, 1)}, bajo el 45 % que exige un pick confiable (no apostar)` };
    return { ok: true, txt: 'Pick confiable' };
  };
  const decAm = (d) => (d >= 2 ? Math.round((d - 1) * 100) : Math.round(-100 / (d - 1)));
  const pintarFutbol = () => {
    const sec = $('#futbol');
    const ps = FUT && Array.isArray(FUT.partidos) ? FUT.partidos : [];
    sec.hidden = !ps.length || !(dep === 'Todos' || dep === 'Fútbol');
    if (sec.hidden) return;
    const conRef = ps.filter((p) => p.referencia).length;
    $('#fut-nota').textContent = `${FUT.fecha === hoy() ? 'Jornada de hoy' : 'Última jornada analizada'}: ${F.dia(FUT.fecha)}, ${ps.length} partidos. ` +
      (conRef ? `${conRef} con cuotas de otras casas como referencia.` : 'Sin cuotas de otras casas como referencia: ningún partido puede dar pick confiable.');
    const picks = $('#fut-picks');
    picks.replaceChildren();
    const buenos = ps.filter((p) => estadoFut(p) && estadoFut(p).ok);
    const valor = ps.filter((p) => estadoFut(p) && !estadoFut(p).ok && !/NO CONFIABLE/.test(p.tipo_pick));
    picks.append(el('p', 'resumen', buenos.length ? `Picks confiables: ${buenos.map((p) => `${p.pick_txt} (prob. ${F.pct(p.pick_prob)}, ventaja ${F.pcts(p.pick_ev)})`).join('; ')}.` : 'Picks confiables de fútbol: ninguno en esta jornada.'));
    if (valor.length) picks.append(el('p', 'nota', `Con valor pero sin confianza (no se apuestan, quedan simulados): ${valor.map((p) => `${p.pick_txt}, prob. ${F.pct(p.pick_prob)}`).join('; ')}.`));
    const caja = $('#fut-juegos');
    caja.replaceChildren();
    for (const p of ps) {
      const c = el('article', 'juego');
      const est = estadoFut(p);
      if (est && est.ok) c.dataset.estado = 'pick';
      c.append(el('div', 'liga', `${p.competicion} · confianza ${String(p.confianza || '—').toLowerCase()}${p.referencia ? ' · ref. ' + p.referencia : ''}`));
      c.append(el('div', 'partido', p.partido));
      const t = el('table', 'mini');
      const th = el('tr');
      for (const h of ['', 'Cuota', 'Prob.', 'Justa', 'Ventaja']) th.append(el('th', h ? 'n' : '', h));
      const thd = el('thead');
      thd.append(th);
      t.append(thd);
      const tb = el('tbody');
      for (const k of ['L', 'E', 'V']) {
        const pr = p['p' + k];
        const ev = p['EV_' + k];
        const tr = el('tr');
        tr.append(el('td', '', k === 'L' ? p.local : k === 'V' ? p.visita : 'Empate'));
        tr.append(el('td', 'n cuota', pr && ev != null ? F.am(decAm((1 + ev) / pr)) : '—'));
        tr.append(el('td', 'n', F.pct(pr)));
        tr.append(el('td', 'n', F.am(p['justa_' + k])));
        tr.append(el('td', 'n ' + signo(ev), F.pcts(ev)));
        tb.append(tr);
      }
      t.append(tb);
      c.append(t);
      c.append(el('div', 'detalle', `Goles esperados ${nf(1).format(p.xG_L)} – ${nf(1).format(p.xG_V)}. Más de 2.5: ${F.pct(p.O25)} (justa ${F.am(p.O25_justa)}); menos de 2.5: ${F.pct(p.U25)}. Más de 1.5: ${F.pct(p.O15)}; más de 3.5: ${F.pct(p.O35)}. Ambos anotan: ${F.pct(p.BTTS)}.`));
      if (p.marcadores_top5) c.append(el('div', 'detalle', 'Marcadores más repetidos: ' + p.marcadores_top5.split(', ').slice(0, 3).join(', ') + '.'));
      if (est) c.append(el('div', 'detalle ' + (est.ok ? 'pos' : 'neg'), `${est.txt}: ${p.pick_txt}, ventaja ${F.pcts(p.pick_ev)}${p.razon ? '. ' + p.razon.charAt(0).toUpperCase() + p.razon.slice(1) : ''}.`));
      const an = analisisFutbol(p.local, p.visita);
      if (an) c.append(an);
      caja.append(c);
    }
  };


  // ---------------------------------------------------------------- Análisis por partido (estadísticas reales)
  let AN = null;
  const n1 = (v) => (v == null || !isFinite(v) ? '—' : nf(1).format(v));
  const forma = (u) => (u || []).map((x) => x.r).join(' ');
  const tablaAn = (cab, filas) => {
    const t = el('table', 'mini an');
    const thd = el('thead');
    const tr = el('tr');
    cab.forEach((h, i) => tr.append(el('th', i ? 'n' : '', h)));
    thd.append(tr);
    t.append(thd);
    const tb = el('tbody');
    for (const f of filas) {
      const r = el('tr');
      f.forEach((v, i) => r.append(el('td', i ? 'n' : '', v)));
      tb.append(r);
    }
    t.append(tb);
    return t;
  };
  const plegable = (titulo, ...hijos) => {
    const d = el('details', 'analisis');
    d.append(el('summary', '', titulo), ...hijos);
    return d;
  };
  // proyección: promedio entre lo que hace cada equipo y lo que concede su rival
  const proy = (a, b) => (a == null || b == null ? null : (a + b) / 2);
  const ladoFut = (e, casa) => {
    const l = e[casa ? 'casa' : 'fuera'];
    const o = e[casa ? 'fuera' : 'casa'];
    if (l && l.pj >= 3) return l;
    const m = {};   // con menos de 3 partidos de ese lado, uso el promedio de los dos lados
    for (const k of Object.keys({ ...l, ...o })) if (k !== 'pj') m[k] = l && l[k] != null && o && o[k] != null ? (l[k] + o[k]) / 2 : (l && l[k]) ?? (o && o[k]);
    return m;
  };
  const STATS_FUT = [['goles', 'Goles'], ['tiros', 'Tiros'], ['arco', 'Tiros al arco'], ['corners', 'Córners'], ['faltas', 'Faltas'], ['amarillas', 'Amarillas'], ['rojas', 'Rojas']];
  const analisisFutbol = (local, visita) => {
    if (!AN || !AN.futbol) return null;
    const nom = (n) => AN.futbol.nombres[n] || (AN.futbol.equipos[n] ? n : null);
    const L = AN.futbol.equipos[nom(local)];
    const V = AN.futbol.equipos[nom(visita)];
    if (!L || !V) return null;
    const a = ladoFut(L, true);
    const b = ladoFut(V, false);
    const filas = [];
    for (const [k, t] of STATS_FUT) {
      const pl = proy(a[k], b[k + '_c']);
      const pv = proy(b[k], a[k + '_c']);
      if (pl == null && pv == null) continue;
      filas.push([t, n1(pl), n1(pv), n1(pl != null && pv != null ? pl + pv : null)]);
    }
    const hijos = [tablaAn(['Proyección', local, visita, 'Partido'], filas)];
    hijos.push(el('p', 'detalle', `En casa ${local} promedia ${n1(L.casa.goles)} goles a favor y ${n1(L.casa.goles_c)} en contra (${L.casa.pj} PJ); fuera ${visita} promedia ${n1(V.fuera.goles)} y ${n1(V.fuera.goles_c)} (${V.fuera.pj} PJ).`));
    hijos.push(el('p', 'detalle', `Más de 2.5 goles en sus partidos: ${local} ${F.pct(L.mas25)}, ${visita} ${F.pct(V.mas25)}. Ambos anotan: ${F.pct(L.ambos)} y ${F.pct(V.ambos)}.`));
    hijos.push(el('p', 'detalle', `Últimos 5 (más reciente primero): ${local} ${forma(L.ultimos)}; ${visita} ${forma(V.ultimos)}.`));
    hijos.push(el('p', 'nota', `Temporada en curso de su liga (${L.liga}${V.liga !== L.liga ? ' / ' + V.liga : ''}), datos de football-data. La proyección es el promedio entre lo que cada equipo hace (local en casa, visita fuera) y lo que concede su rival; no es la simulación del motor.`));
    return plegable('Análisis: goles, tiros, córners, faltas y tarjetas', ...hijos);
  };
  const NBA_ST = [['pts', 'Puntos'], ['reb', 'Rebotes'], ['ast', 'Asistencias'], ['tri', 'Triples'], ['perd', 'Pérdidas'], ['robos', 'Robos'], ['tapones', 'Tapones'], ['faltas', 'Faltas']];
  const analisisNBA = (local, visita) => {
    const L = AN && AN.nba && AN.nba[local];
    const V = AN && AN.nba && AN.nba[visita];
    if (!L || !V) return null;
    const filas = NBA_ST.map(([k, t]) => {
      const pl = proy(L[k], V[k + '_c']);
      const pv = proy(V[k], L[k + '_c']);
      return [t, n1(pl), n1(pv), n1(pl != null && pv != null ? pl + pv : null)];
    });
    const hijos = [tablaAn(['Proyección', local, visita, 'Partido'], filas)];
    hijos.push(el('p', 'detalle', `${local} en casa: ${n1(L.casa.pts)} a favor y ${n1(L.casa.pts_c)} en contra (${L.casa.pj} PJ). ${visita} fuera: ${n1(V.fuera.pts)} y ${n1(V.fuera.pts_c)} (${V.fuera.pj} PJ).`));
    hijos.push(el('p', 'detalle', `Últimos 5: ${local} ${forma(L.ultimos)}; ${visita} ${forma(V.ultimos)}.`));
    for (const [eq, E] of [[local, L], [visita, V]]) {
      if (!E.jugadores || !E.jugadores.length) continue;
      hijos.push(tablaAn([`${eq} (promedios)`, 'Min', 'Pts', 'Reb', 'Ast', '3P'], E.jugadores.map((j) => [j.n, n1(j.min), n1(j.pts), n1(j.reb), n1(j.ast), n1(j.tri)])));
    }
    hijos.push(el('p', 'nota', 'Promedios de la temporada con las cajas oficiales de la NBA. La proyección es el promedio entre lo que hace cada equipo y lo que permite su rival; el total y el margen del motor están arriba.'));
    return plegable('Análisis: puntos, rebotes, asistencias, triples y jugadores', ...hijos);
  };
  const LV_ST = [['carreras', 'Carreras'], ['hits', 'Hits'], ['hr', 'Jonrones'], ['ponches', 'Ponches (bateando)'], ['boletos', 'Boletos (bateando)']];
  const analisisLVBP = (local, visita, dep) => {
    const T = (AN && AN[dep.toLowerCase()]) || {}, L = T[local], V = T[visita];
    if (!L || !V) return null;
    const filas = LV_ST.map(([k, t]) => {
      const pl = proy(L[k], V[k + '_c']);
      const pv = proy(V[k], L[k + '_c']);
      return [t, n1(pl), n1(pv), n1(pl != null && pv != null ? pl + pv : null)];
    });
    return plegable('Análisis: carreras, hits, jonrones, ponches y boletos',
      tablaAn(['Proyección', corto({ deporte: 'LVBP' }, local), corto({ deporte: 'LVBP' }, visita), 'Juego'], filas),
      el('p', 'detalle', `Total de carreras promedio en sus juegos: ${corto({ deporte: 'LVBP' }, local)} ${n1(L.total_prom)}, ${corto({ deporte: 'LVBP' }, visita)} ${n1(V.total_prom)}. Últimos 5: ${forma(L.ultimos)}; ${forma(V.ultimos)}.`),
      el('p', 'nota', 'Temporada en curso, cajas oficiales de la liga. La proyección es el promedio entre lo que hace cada equipo y lo que permite su rival.'));
  };
  const analisisDe = (deporte, local, visita) => (deporte === 'Fútbol' ? analisisFutbol(local, visita) : deporte === 'NBA' ? analisisNBA(local, visita) : esBei(deporte) ? analisisLVBP(local, visita, deporte) : null);


  // ---------------------------------------------------------------- Historial
  let hisTopeP = 50;
  let hisTopeJ = 50;
  const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
  const nomMes = (m) => `${MESES[Number(m.slice(5, 7)) - 1]} ${m.slice(0, 4)}`;
  const ANTES = '2026-11-26';   // 25-dic: estos cuadros son de antes de esa fecha y sumaban también lo de después
  const pintarHistorial = () => {
    const soloPrecio = SOLO_PRECIO.has(dep);
    $('#his-titulo').textContent = dep === 'Todos' ? 'Historial de todos los deportes' : `Historial de ${nomDep()}`;
    // picks del hub y, para los deportes solo de precio, los del vigilante
    let todos = deDep(T.picks).map((p) => ({ fecha: String(p.fecha).slice(0, 10), partido: p.partido, sel: `${p.mercado === 'Moneyline' ? '' : p.mercado + ' '}${p.seleccion}`, cuota: p.cuota_am, resultado: p.resultado, u: p.unidades, real: p.tipo === 'PICK', motor: p.motor }));
    const vig = (PR && PR.picks ? PR.picks : []).filter((x) => enDep(x.deporte))
      .map((x) => ({ fecha: String(x.inicio || x.fecha).slice(0, 10), partido: x.partido, sel: x.seleccion, cuota: x.cuota, resultado: x.resultado, u: x.unidades, real: APOSTABLE.has(x.tipo), motor: `${TIPO_PRE[x.tipo] || 'Vigilante'} · ${x.liga}` }));
    todos = todos.concat(vig).filter((x) => x.fecha < ANTES).sort((a, b) => b.fecha.localeCompare(a.fecha));
    const sel = $('#his-mes');
    const meses = [...new Set(todos.map((p) => p.fecha.slice(0, 7)))].sort().reverse();
    const previo = sel.value;
    sel.replaceChildren(el('option', '', 'Todos'));
    sel.firstChild.value = 'todos';
    for (const m of meses) { const o = el('option', '', nomMes(m)); o.value = m; sel.append(o); }
    sel.value = meses.includes(previo) ? previo : 'todos';
    const tipo = $('#his-tipo').value;
    const xs = todos.filter((p) => (tipo === 'todos' || (tipo === 'real') === p.real) && (sel.value === 'todos' || p.fecha.startsWith(sel.value)));
    const liq = (ys) => ys.filter((p) => LIQ.has(p.resultado));
    const rec = (ys) => { const l = liq(ys); const u = l.reduce((s, p) => s + (p.u || 0), 0); return { n: l.length, g: l.filter((p) => p.resultado === 'GANADO').length, p: l.filter((p) => p.resultado === 'PERDIDO').length, pu: l.filter((p) => p.resultado === 'PUSH').length, u }; };
    const k = $('#his-kpis');
    k.replaceChildren();
    for (const [nom, ys] of [['reales', xs.filter((p) => p.real)], ['simulados', xs.filter((p) => !p.real)]]) {
      const r = rec(ys);
      const d = el('div');
      d.append(el('b', signo(r.u), r.n ? F.u(r.u) : '—'), el('span', '', `u en ${r.n} ${nom} (${r.g}-${r.p}-${r.pu})`));
      k.append(d);
    }
    const pend = xs.filter((p) => p.resultado === 'PENDIENTE').length;
    const d = el('div'); d.append(el('b', '', String(pend)), el('span', '', 'pendientes')); k.append(d);
    const por = new Map();
    for (const p of xs) { const a = por.get(p.motor) || []; a.push(p); por.set(p.motor, a); }
    llenar('#his-motores', [...por.entries()].map(([m, ys]) => { const r = rec(ys); return { celdas: [m, { t: String(ys.length), c: 'n' }, { t: `${r.g}-${r.p}-${r.pu}`, c: 'n' }, { t: r.n ? F.u(r.u) : '—', c: 'n ' + signo(r.u) }, { t: r.n ? F.pcts(r.u / r.n) : '—', c: 'n ' + signo(r.u) }] }; }), 'Sin picks guardados para este deporte.');
    llenar('#his-picks', xs.slice(0, hisTopeP).map((p) => ({ celdas: [F.dia(p.fecha), p.partido, p.sel, { t: F.am(p.cuota), c: 'n' }, { t: p.resultado.charAt(0) + p.resultado.slice(1).toLowerCase(), c: p.resultado === 'GANADO' ? 'pos' : p.resultado === 'PERDIDO' ? 'neg' : 'tenue' }, { t: F.u(p.u), c: 'n ' + signo(p.u) }, p.real ? 'Real' : 'Simulado'] })), 'Sin picks con ese filtro.');
    $('#his-mas-p').hidden = xs.length <= hisTopeP;
    const deME = (ME && ME.historial ? ME.historial : []).filter((x) => x.marcador && enDep(x.deporte))
      .map((x) => ({ fecha: x.fecha, partido: x.partido, marcador: x.marcador, p_mod: x.gano_local ? x.p_motor : 1 - x.p_motor, fav_ok: (x.p_motor >= 0.5) === x.gano_local ? 1 : 0 }));
    const js = deDep(T.juegos).filter((j) => j.origen === 'real').concat(deME).filter((j) => String(j.fecha) < ANTES).filter((j) => sel.value === 'todos' || String(j.fecha).startsWith(sel.value)).sort((a, b) => String(b.fecha).localeCompare(a.fecha));
    const ok = js.filter((j) => j.fav_ok === 1).length;
    $('#his-jres').textContent = js.length ? `${js.length} juegos terminados; el favorito del motor acertó ${ok} (${F.pct(ok / js.length)}).` : '';
    llenar('#his-juegos', js.slice(0, hisTopeJ).map((j) => ({ celdas: [F.dia(j.fecha), j.partido, j.marcador || '—', { t: F.pct(j.p_mod), c: 'n' }, { t: j.fav_ok === 1 ? 'Acertó' : 'Falló', c: j.fav_ok === 1 ? 'pos' : 'neg' }] })), soloPrecio ? 'El motor empezó el 25-nov-2026: aquí aparecen sus juegos a medida que terminan.' : 'Sin juegos terminados con ese filtro.');
    $('#his-mas-j').hidden = js.length <= hisTopeJ;
  };

  // ---------------------------------------------------------------- Motores NCAAB, NHL y NFL
  let ME = null;
  const UNIDAD = { NCAAB: 'puntos', NHL: 'goles', NFL: 'puntos' };
  const juegosME = (d) => (ME && ME.deportes && ME.deportes[d] ? ME.deportes[d].juegos : []);
  const tarjetaME = (d, j) => {
    const a = el('article', 'juego');
    const conValor = j.lados.filter((l) => APOSTABLE.has(l.tipo_precio));
    if (conValor.length) a.dataset.estado = 'pick';
    a.append(el('span', 'liga', `${d} · ${hora(j.inicio)}${j.neutral ? ' · cancha neutral' : ''}`));
    a.append(el('span', 'partido', `${j.visita} @ ${j.local}`));
    const fav = j.p_final >= 0.5 ? j.local : j.visita;
    a.append(el('span', 'gana', `${fav} ${F.pct(Math.max(j.p_final, 1 - j.p_final))}`));
    const dig = d === 'NHL' ? 1 : 0;
    a.append(el('span', 'detalle', `Marcador proyectado: ${j.local} ${nf(dig).format(j.pts_local)} – ${nf(dig).format(j.pts_visita)} ${j.visita} (${UNIDAD[d]}).`));
    a.append(el('span', 'detalle', `${j.local}: motor ${F.pct(j.p_motor)}, mercado ${j.p_mercado == null ? '—' : F.pct(j.p_mercado)}${ME.mezcla[d] ? `, combinado ${F.pct(j.p_final)}` : ''}.`));
    if (d === 'NHL' && j.portero_local) a.append(el('span', 'detalle', `Porteros probables: ${j.portero_local} (${nf(3).format(j.sv_local)} de atajadas) y ${j.portero_visita} (${nf(3).format(j.sv_visita)}). Tiros esperados: ${nf(1).format(j.tiros_local)} – ${nf(1).format(j.tiros_visita)}.`));
    if (d === 'NFL' && j.qb_local) a.append(el('span', 'detalle', `Mariscales: ${j.qb_local}${j.ajuste_qb_local ? ` (${j.ajuste_qb_local > 0 ? '+' : ''}${nf(1).format(j.ajuste_qb_local)} pts frente a su promedio reciente)` : ''} y ${j.qb_visita}${j.ajuste_qb_visita ? ` (${j.ajuste_qb_visita > 0 ? '+' : ''}${nf(1).format(j.ajuste_qb_visita)} pts)` : ''}.`));
    if (d === 'NHL') a.append(el('span', 'detalle', `Prórroga ${F.pct(j.p_prorroga)}. Gana por 2 o más (−1.5): ${j.local} ${F.pct(j.p_local_m15)}, ${j.visita} ${F.pct(j.p_visita_m15)}. Marcadores más repetidos: ${j.marcadores}.`));
    if (j.pj_local != null && (j.pj_local < 5 || j.pj_visita < 5)) a.append(el('span', 'detalle neg', 'Pocos juegos esta temporada: el motor todavía se apoya mucho en la temporada pasada.'));
    for (const l of conValor) {
      const ok = l.ventaja_final >= 0.02;
      a.append(el('span', 'decision', `${TIPO_PRE[l.tipo_precio]}: ${l.nombre}` + (ME.mezcla[d] ? (ok ? ` (con el motor sigue habiendo valor: ${F.pcts(l.ventaja_final)})` : ' (el motor no acompaña: mejor no)') : '')));
    }
    if (!conValor.length) {
      const mejor = j.lados.reduce((m, l) => (m == null || l.ventaja_final > m.ventaja_final ? l : m), null);
      if (ME.mezcla[d] && mejor && mejor.ventaja_final >= 0.03) a.append(el('span', 'decision', `Señal del motor: ${mejor.nombre}, ventaja ${F.pcts(mejor.ventaja_final)} con la probabilidad combinada (en prueba, sin dinero).`));
      else a.append(el('span', 'decision', 'Sin pick'));
    }
    return a;
  };
  const pintarMotorEEUU = (caja, dia) => {
    const ds = [...SOLO_PRECIO].filter((d) => enDep(d) && !FAMILIA[d]);
    let n = 0;
    for (const d of ds) {
      for (const j of juegosME(d).filter((x) => String(x.inicio).slice(0, 10) === dia)) { caja.append(tarjetaME(d, j)); n += 1; }
    }
    return n;
  };

  // ---------------------------------------------------------------- Análisis a fondo por juego
  let JA = null;
  let EXX = null;   // árbitros NBA y pronóstico de ESPN (espn_extra.json)
  let DSC = null;   // descanso y calendario de cada equipo (descanso.json)
  let TAB = null;   // posiciones, próximos juegos y récords (tabla.json)
  // 24-dic (Andrés): «Ayer» en Análisis. Cada juego como estaba antes de empezar (datos/dias/AAAA-MM-DD.json, dias.py)
  const FOTOS = {};   // día -> {juegos: {id: foto}} | 'cargando' | 'error'
  let TBX = null;   // 1-ene: TriunfoBet en 1.er periodo y 1.ª mitad (tb_extra.json)
  let PAR = null;   // 1-ene: parley recomendado (parley.json)
  let DIN = null;   // 24-dic: recomendado según el dinero y la línea, con su registro (dinero.json)
  let DKS = null;   // DraftKings: % del dinero y % de los boletos por juego (dk_splits.json)
  let ALI = null;   // alineaciones: oficial, esperada o probable (alineaciones.json)
  let LA = null;   // LVBP: abridores y alineación oficial (lvbp_abridores.json)
  // 21-dic: las barras van con el color de cada equipo (cada tarjeta pone --bl y --bv); más/menos y sí/no, con colores aparte
  const C_LOC = 'var(--bl)', C_VIS = 'var(--bv)', C_EMP = 'var(--be)', C_MAS = 'var(--mas)', C_MENOS = 'var(--menos)';
  const NS = 'http://www.w3.org/2000/svg';
  const svgEl = (tag, at) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); return e; };

  // ---------------------------------------------------------------- Jugadores y bajas (ESPN, gratis)
  let JG = null;
  let AH = null;
  let PRS = null;
  let CL = null;             // clima por juego            // resumen del historial de altas y bajas (props)
  const PDIA = {};           // detalle por día, se baja al abrirlo
  let mhVista = 'juegos';    // juegos | altas
  let mhSec = 'picks';       // historial: picks | ligas | juegos | acierto
  // 26-dic (Andrés): líneas por jugador de TriunfoBet (datos/tb_jugadores.json): {id: {t, l: [[jugador, {k: [línea, más, menos]}]], v}}
  let TJ = null;
  const clavJ = (n) => _nq(n).replace(/[^a-z ]/g, '').replace(/\b(jr|sr|ii|iii|iv)\b/g, '').replace(/\s+/g, ' ').trim();
  const tbJug = (id, k) => (((TJ || {}).juegos || {})[id] || {})[k] || [];
  const tbDeJug = (id, k, nombre) => {   // el nombre igual; si no, el único con la misma inicial y apellido
    // si no está en su equipo, se busca en el otro: TriunfoBet tarda en mover a los cambiados (Murphy y Porter, dic-2026)
    const c = clavJ(nombre), xs = tbJug(id, k), sin = (n) => clavJ(n).replace(/ /g, ''), q = [...xs, ...tbJug(id, k === 'l' ? 'v' : 'l')].find(([n]) => sin(n) === sin(c));
    if (q || !c) return q ? q[1] : null;
    const ab = (n) => { const w = n.split(' '); return w.length > 1 ? w[0][0] + ' ' + w.slice(1).join(' ') : n; }, ys = xs.filter(([n]) => ab(clavJ(n)) === ab(c));
    return ys.length === 1 ? ys[0][1] : null;
  };
  const jf = (nodo, g, k, n, id, pos, num) => {   // un jugador que se puede tocar
    if (!g || !k || !n) return nodo;
    nodo.classList.add('jf'); nodo.tabIndex = 0; nodo.setAttribute('role', 'button'); nodo.ficha = { g, k, n, id, pos, num };
    return nodo;
  };
  const jugadoresDe = (local, visita) => {
    if (!JG || !JG.juegos) return null;
    return JG.juegos.find((x) => x.local === local && x.visita === visita) || null;
  };
  // ---------------------------------------------------------------- Bajas (presentación)
  const SEV = { alta: 'Grave', media: 'Atención', baja: 'Menor' };
  const FUENTE = { reporte: 'Reporte de lesiones', boxscore: 'No aparece en sus últimos partidos', 'alineación': 'Alineación oficial' };
  // posiciones de ESPN en palabras
  const POS = {
    Fútbol: { G: 'Portero', GK: 'Portero', CD: 'Central', 'CD-L': 'Central', 'CD-R': 'Central', D: 'Defensa', LB: 'Lateral izq.', RB: 'Lateral der.',
      'LB-L': 'Lateral izq.', 'RB-R': 'Lateral der.', DM: 'Pivote', CM: 'Mediocentro', 'CM-L': 'Mediocentro', 'CM-R': 'Mediocentro', M: 'Medio',
      AM: 'Mediapunta', 'AM-L': 'Mediapunta', 'AM-R': 'Mediapunta', LM: 'Volante izq.', RM: 'Volante der.', LW: 'Extremo izq.', RW: 'Extremo der.',
      F: 'Delantero', CF: 'Delantero', 'CF-L': 'Delantero', 'CF-R': 'Delantero', ST: 'Delantero' },
    NBA: { PG: 'Base', SG: 'Escolta', SF: 'Alero', PF: 'Ala-pívot', C: 'Pívot', G: 'Base/escolta', F: 'Alero/ala-pívot' },
    NFL: { QB: 'Mariscal', RB: 'Corredor', WR: 'Receptor', TE: 'Ala cerrada', K: 'Pateador', P: 'Despejador', OL: 'Línea ofensiva', DL: 'Línea defensiva',
      LB: 'Apoyador', CB: 'Esquinero', S: 'Profundo', DE: 'Ala defensiva', DT: 'Tackle defensivo', FB: 'Fullback', T: 'Tackle', G: 'Guardia', C: 'Centro',
      LT: 'Tackle izq.', RT: 'Tackle der.', LG: 'Guardia izq.', RG: 'Guardia der.', NT: 'Tackle defensivo', LDT: 'Tackle defensivo', RDT: 'Tackle defensivo', LDE: 'Ala defensiva', RDE: 'Ala defensiva',
      WLB: 'Apoyador', MLB: 'Apoyador', SLB: 'Apoyador', LILB: 'Apoyador', RILB: 'Apoyador', LCB: 'Esquinero', RCB: 'Esquinero', NB: 'Esquinero', SS: 'Profundo', FS: 'Profundo', PK: 'Pateador' },
    NHL: { C: 'Centro', LW: 'Ala izq.', RW: 'Ala der.', W: 'Ala', D: 'Defensa', LD: 'Defensa', RD: 'Defensa', G: 'Portero', F: 'Delantero' },
    LVBP: { C: 'Receptor', '1B': 'Primera base', '2B': 'Segunda base', '3B': 'Tercera base', SS: 'Campocorto', LF: 'Jardín izq.', CF: 'Jardín central',
      RF: 'Jardín der.', DH: 'Bateador designado', P: 'Lanzador', OF: 'Jardinero', IF: 'Infielder', Abridor: 'Abridor' },
  };
  POS.NCAAB = POS.NBA; POS.NCAAF = POS.NFL; POS.LIDOM = POS.LMP = POS.LVBP;
  const posTxt = (dep, p) => (p ? ((POS[dep] || {})[p] || p) : '');
  const filaBaja = (b, dep, x, k) => {
    const li = el('li', 'bj-item bj-' + b.sev);
    const top = el('div', 'bj-top');
    const nom = el('div', 'bj-nom');
    nom.append(jf(el('b', '', b.nombre), x, k, b.nombre, null, b.pos), el('span', 'bj-pos', posTxt(dep, b.pos)));
    top.append(nom, el('span', 'bj-sev', SEV[b.sev] || ''));
    li.append(top, el('p', 'bj-estado', b.estado));
    if (b.impacto) li.append(el('p', 'bj-det', `Por qué importa: ${b.impacto}.`));
    if (b.detalle) {
      // las notas del reporte vienen en inglés y pueden ser largas: tres líneas y se abren al tocar
      const ing = b.fuente === 'reporte';
      const p = el('p', 'bj-det' + (ing ? ' bj-nota' : ''), (ing ? 'Nota (inglés): ' : '') + b.detalle);
      if (ing) p.addEventListener('click', () => p.classList.toggle('abierta'));
      li.append(p);
    }
    li.append(el('p', 'bj-fuente', `${FUENTE[b.fuente] || b.fuente}${b.fecha ? ' · ' + F.dia(b.fecha) : ''}`));
    return li;
  };
  const listaBajas = (bajas, dep, x, k) => {
    const ul = el('ul', 'bj-lista');
    const fuertes = bajas.filter((b) => b.sev !== 'baja');
    const menores = bajas.filter((b) => b.sev === 'baja');
    for (const b of fuertes.slice(0, 6)) ul.append(filaBaja(b, dep, x, k));
    const resto = [...fuertes.slice(6), ...menores];
    if (resto.length) {
      const li = el('li', 'bj-resto');
      const d = el('details');
      d.append(el('summary', '', `${resto.length} ${resto.length === 1 ? 'baja menor' : 'bajas menores'}`));
      const ul2 = el('ul', 'bj-lista');
      for (const b of resto.slice(0, 10)) ul2.append(filaBaja(b, dep, x, k));
      d.append(ul2);
      li.append(d);
      ul.append(li);
    }
    return ul;
  };
  const bloqueBajas = (x) => {
    const dep = x.deporte;
    const lados = [['l', x.local], ['v', x.visita]];
    if (!lados.some(([k]) => x[k].bajas.length || x[k].noticias.length || x[k].partidos)) return null;
    const sec = el('section', 'an-bloque bj-sec');
    sec.append(el('h4', '', 'Bajas'));
    const cols = el('div', 'bj-cols');
    for (const [k, nombre] of lados) {
      const c = el('div', 'bj-eq'); c.style.setProperty('--c', k === 'l' ? C_LOC : C_VIS);
      const bs = x[k].bajas;
      const g = bs.filter((b) => b.sev === 'alta').length;
      const m = bs.filter((b) => b.sev === 'media').length;
      const cab = el('div', 'bj-eq-cab');
      cab.append(conEscudo(nombre), el('span', 'bj-resumen ' + (g ? 'alta' : m ? 'media' : 'ok'),
        g ? `${g} ${g === 1 ? 'grave' : 'graves'}` : m ? `${m} a tener en cuenta` : x[k].partidos ? 'Sin bajas importantes' : 'Sin datos'));
      c.append(cab);
      if (x[k].alineacion) c.append(el('p', 'bj-ali', '✓ Alineación oficial publicada'));
      if (bs.length) c.append(listaBajas(bs, dep, x, k));
      if (x[k].noticias.length) {
        const d = el('details', 'bj-notis');
        d.append(el('summary', '', `Titulares recientes (${x[k].noticias.length}, en inglés)`));
        const ul = el('ul', '');
        for (const n of x[k].noticias) {
          const li = el('li', '');
          li.append(el('span', 'bj-noti-f', F.dia(n.fecha)), el('span', '', n.titulo));
          ul.append(li);
        }
        d.append(ul);
        c.append(d);
      }
      cols.append(c);
    }
    sec.append(cols);
    const ley = el('details', 'pj-ayuda');
    ley.append(el('summary', '', '¿De dónde sale esto?'));
    ley.append(el('p', '', 'Grave: puede cambiar el resultado (titular clave fuera, mariscal que no jugó, titular fuera de la alineación). Si el pick va con ese equipo y el motor lo ve mucho mejor que el mercado, el pick se frena: el motor no sabe de lesiones.'),
      el('p', '', 'Fuentes: reporte de lesiones de ESPN en NBA, NFL y NHL; en los demás deportes, los jugadores clave que no aparecen en sus últimos partidos y, en fútbol, la alineación oficial (desde 3 h antes). Suplente sin jugar o «decisión del técnico» cuenta como menor: está disponible.'));
    sec.append(ley);
    return sec;
  };

  // ---------------------------------------------------------------- Apuestas por jugador (presentación)
  const GRUPO_J = { NBA: 'NBA', NCAAB: 'NCAAB', NHL: 'NHL', NFL: 'AMER', NCAAF: 'AMER', 'Fútbol': 'Fútbol', LVBP: 'LVBP', LIDOM: 'LIDOM', LMP: 'LMP' };
  const calidadDe = (dep, k) => {
    const q = JG && JG.calidad && (JG.calidad[GRUPO_J[dep]] || {})[k];
    if (!q || !q.cal) return null;
    // calibración floja: en la prueba la probabilidad se apartó en promedio 5 puntos o más de lo que pasó.
    // Entonces se muestra el tramo que más se equivocó; si no, el tramo más usado de las líneas fuertes.
    const flojo = q.ece != null && q.ece >= 0.05;
    const b = flojo ? [...q.cal].sort((a, b2) => Math.abs(b2.p - b2.real) - Math.abs(a.p - a.real))[0]
      : (q.cal.filter((c) => c.p >= 0.6).sort((a, b2) => b2.n - a.n)[0] || q.cal.filter((c) => c.p < 0.4).sort((a, b2) => b2.n - a.n)[0]);
    if (!b) return null;
    return { flojo, txt: flojo
      ? `Todavía no es confiable: en la prueba, cuando decía ${pct0(b.p)}, pasó ${pct0(b.real)} (${nf(0).format(q.n)} casos).`
      : `Probado en ${nf(0).format(q.n)} casos pasados: cuando dice ${pct0(b.p)}, pasa ${pct0(b.real)}.` };
  };
  const ORDEN_ST = ['pts', 'reb', 'ast', 'tpm', 'pra', 'pass_yds', 'pass_td', 'rush_yds', 'rec_yds', 'rec', 'sog', 'hpts', 'sv',
    'tiros', 'arco', 'faltas', 'k_p', 'outs', 'hits', 'tb', 'hrr', 'runs', 'rbi'];
  const CORTO = { pts: 'Puntos', reb: 'Rebotes', ast: 'Asistencias', tpm: 'Triples', pra: 'P+R+A', pass_yds: 'Yardas pase', pass_td: 'TD pase',
    rush_yds: 'Yardas tierra', rec_yds: 'Yardas recep.', rec: 'Recepciones', sog: 'Tiros', hpts: 'Puntos', sv: 'Atajadas', tiros: 'Tiros',
    arco: 'Al arco', faltas: 'Faltas', k_p: 'Ponches', hits: 'Hits', tb: 'Bases', hrr: 'H+C+CI', runs: 'Anotadas', rbi: 'Impulsadas', outs: 'Outs',
    e_corners: 'Córners', e_amarillas: 'Amarillas', e_faltas: 'Faltas del partido', e_arco: 'Al arco del partido' };
  const fmtN = (v, k) => (/yds/.test(k) ? nf(0).format(v) : Number.isInteger(v) ? String(v) : nf(1).format(v));
  // línea principal: la más pareja (cerca de 50 %)
  const lineaCentral = (st) => [...st.lineas].sort((a, b) => Math.abs(a.p_mas - 0.5) - Math.abs(b.p_mas - 0.5))[0];
  const celdaLado = (p, cuota, fuerte) => {
    const td = el('td', 'n pj-lado' + (fuerte ? ' fuerte' : ''));
    td.append(el('b', '', pct0(p)), el('span', '', cuota.toFixed(2)));
    return td;
  };
  const ultimos = (vals, linea, k) => {
    const caja = el('div', 'pj-ult');
    const xs = vals.filter((v) => v != null);
    const max = Math.max(linea * 1.6, ...xs, 1);
    for (const v of vals) {
      const c = el('div', 'pj-ult-c');
      const barra = el('i', v != null && v > linea ? 'si' : '');
      barra.style.height = `${v == null ? 0 : Math.max(4, (v / max) * 100)}%`;
      c.append(barra, el('span', '', v == null ? '—' : fmtN(v, k)));
      caja.append(c);
    }
    return caja;
  };
  const detalleLineas = (st, k, nota) => {
    const caja = el('div', 'pj-det');
    if (st.ult5 && st.ult5.length) {
      caja.append(el('p', 'pj-det-t', `Sus últimos ${st.ult5.length} (verde = pasó la línea de ${nf(1).format(lineaCentral(st).linea)})`));
      caja.append(ultimos(st.ult5, lineaCentral(st).linea, k));
    }
    const t = el('table', 'pj-tabla');
    const th = el('tr');
    th.append(el('th', '', 'Otras líneas'), el('th', 'n', 'Más'), el('th', 'n', 'Menos'));
    const thead = el('thead'); thead.append(th); t.append(thead);
    const tb = el('tbody');
    for (const e of st.lineas) {
      const tr = el('tr');
      tr.append(el('td', '', nf(1).format(e.linea)), celdaLado(e.p_mas, e.justa_mas, e.p_mas >= 0.5), celdaLado(1 - e.p_mas, e.justa_menos, e.p_mas < 0.5));
      tb.append(tr);
    }
    t.append(tb);
    caja.append(t);
    if (nota) caja.append(el('p', /solo vale|confirma/.test(nota) ? 'pj-nota' : 'pj-det-t', nota.charAt(0).toUpperCase() + nota.slice(1) + '.'));
    return caja;
  };
  // tabla tipo pizarra: un renglón por jugador (o por estadística del partido); toca para ver más líneas
  const pizarra = (filas, k) => {
    const t = el('table', 'pj-board');
    const thead = el('thead'); const hr = el('tr');
    hr.append(el('th', '', ''), el('th', 'n', 'Proy.'), el('th', 'n', 'Línea'), el('th', 'n', 'Más'), el('th', 'n', 'Menos'));
    thead.append(hr); t.append(thead);
    const tb = el('tbody');
    for (const f of filas) {
      const st = f.st;
      const c = lineaCentral(st);
      if (!c) continue;
      const tr = el('tr', 'pj-row');
      tr.tabIndex = 0;
      tr.setAttribute('role', 'button');
      tr.setAttribute('aria-expanded', 'false');
      const td0 = el('td', 'pj-quien');
      td0.append(el('b', '', f.nombre));
      if (f.sub) td0.append(el('span', '', f.sub));
      if (f.tb) { const q = el('span', 'pj-tb'); q.append(logoTB(), document.createTextNode(`${nf(1).format(f.tb[0])} · más ${f.tb[1].toFixed(2)} · menos ${f.tb[2].toFixed(2)}`)); q.setAttribute('aria-label', `En TriunfoBet, línea ${f.tb[0]}: más paga ${f.tb[1]}, menos paga ${f.tb[2]}`); td0.append(q); }
      tr.append(td0, el('td', 'n pj-proy', fmtN(st.media, k)), el('td', 'n', nf(1).format(c.linea)),
        celdaLado(c.p_mas, c.justa_mas, c.p_mas >= 0.5), celdaLado(1 - c.p_mas, c.justa_menos, c.p_mas < 0.5));
      const det = el('tr', 'pj-row-det');
      det.hidden = true;
      const tdd = el('td'); tdd.colSpan = 5;
      tdd.append(detalleLineas(st, k, f.nota)); if (f.jf) { const b = jf(el('button', 'fj-otra', 'Su temporada y últimos juegos'), ...f.jf); b.type = 'button'; tdd.append(b); }
      det.append(tdd);
      const abrir = () => { det.hidden = !det.hidden; tr.setAttribute('aria-expanded', String(!det.hidden)); tr.classList.toggle('abierta', !det.hidden); };
      tr.addEventListener('click', abrir);
      tr.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); abrir(); } });
      tb.append(tr, det);
    }
    t.append(tb);
    return t;
  };
  const bloqueJugadores = (x, dep, id) => {
    const eq = x.equipo || [];
    const n = x.l.props.length + x.v.props.length + eq.length;
    if (!n) return null;
    const d = el('details', 'analisis pj-sec');
    d.append(el('summary', '', `Apuestas por jugador${eq.length ? ' y del partido' : ''}`));
    const cuerpo = el('div', 'pj-cuerpo');
    d.append(cuerpo);
    if (new Date(x.inicio) <= new Date()) d.insertBefore(el('p', 'pj-aviso', 'El juego ya empezó: las líneas son las de antes del inicio.'), cuerpo);
    const vistas = [];
    if (x.l.props.length) vistas.push(['l', x.local]);
    if (x.v.props.length) vistas.push(['v', x.visita]);
    if (eq.length) vistas.push(['eq', 'Del partido']);
    let vista = vistas[0][0];
    let stat = null;
    const pintar = () => {
      cuerpo.replaceChildren();
      // equipo / partido
      const seg = el('div', 'pj-seg');
      for (const [k, nombre] of vistas) {
        const b = el('button', '');
        b.append(k === 'eq' ? document.createTextNode(nombre) : conEscudo(nombre));
        b.type = 'button';
        b.setAttribute('aria-pressed', String(k === vista));
        b.addEventListener('click', () => { vista = k; pintar(); });
        seg.append(b);
      }
      cuerpo.append(seg);
      if (esBei(dep)) {
        const ab = vista === 'l' ? x.l.abridor : vista === 'v' ? x.v.abridor : null;
        if (vista !== 'eq') cuerpo.append(el('p', 'pj-aviso', ab ? `Abridor anunciado: ${ab}.` : 'Abridor sin anunciar: los ponches salen cuando se conozca.'));
      }
      if (vista === 'eq') {
        cuerpo.append(el('p', 'pj-aviso', 'Totales de los dos equipos juntos. Toca una fila para ver más líneas.'));
        const filas = eq.map((e) => ({ nombre: e.nombre.replace(' del partido', ''), sub: `${nf(1).format(e.local)} + ${nf(1).format(e.visita)}`, st: e }));
        // cada estadística tiene su escala: una pizarra por fila no hace falta; se usa la misma con k de cada una
        const t = el('table', 'pj-board');
        const thead = el('thead'); const hr = el('tr');
        hr.append(el('th', '', ''), el('th', 'n', 'Proy.'), el('th', 'n', 'Línea'), el('th', 'n', 'Más'), el('th', 'n', 'Menos'));
        thead.append(hr); t.append(thead);
        const tb = el('tbody');
        for (const f of filas) tb.append(...pizarra([f], f.st.k).querySelector('tbody').children);
        t.append(tb);
        cuerpo.append(t);
        for (const e of eq) {
          const q = calidadDe(dep, e.k);
          if (q && q.flojo) cuerpo.append(el('p', 'pj-cal flojo', `${e.nombre}: ${q.txt}`));
        }
      } else {
        const props = x[vista].props;
        const ks = ORDEN_ST.filter((k) => props.some((p) => p.stats.some((s2) => s2.k === k)));
        if (!ks.includes(stat)) stat = ks[0];
        const chips = el('div', 'chips pj-chips');
        for (const k of ks) {
          const b = el('button', '', CORTO[k] || k);
          b.type = 'button';
          b.setAttribute('aria-pressed', String(k === stat));
          b.addEventListener('click', () => { stat = k; pintar(); });
          chips.append(b);
        }
        cuerpo.append(chips);
        const q = calidadDe(dep, stat);
        if (q) cuerpo.append(el('p', 'pj-cal' + (q.flojo ? ' flojo' : ''), (q.flojo ? '⚠ ' : '✓ ') + q.txt));
        const filas = props.map((p) => {
          const st = p.stats.find((s2) => s2.k === stat);
          return st ? { nombre: p.jugador, jf: [id ? { ...x, id } : x, vista, p.jugador, p.pid, p.pos], tb: ((id && tbDeJug(id, vista, p.jugador)) || {})[stat], sub: [posTxt(dep, p.pos), p.nota && /solo vale|confirma/.test(p.nota) ? p.nota.split(' · ').pop() : ''].filter(Boolean).join(' · '), st, nota: p.nota } : null;
        }).filter(Boolean).sort((a, b) => b.st.media - a.st.media);
        cuerpo.append(pizarra(filas, stat));
      }
      const ay = el('details', 'pj-ayuda');
      ay.append(el('summary', '', '¿Cómo se lee?'));
      ay.append(el('p', '', 'Proy. es lo que esperamos que haga. Para cada línea, el % es la probabilidad de pasarla (Más) o no (Menos), y debajo la cuota justa: lo mínimo que debería pagar tu casa. Si paga más que eso, hay valor.'),
        el('p', '', 'La proyección se parece mucho al promedio de la temporada; lo valioso es comparar la cuota justa con la de tu casa. Toca un jugador para ver sus últimos partidos y otras líneas.'));
      cuerpo.append(ay);
    };
    pintar();
    return d;
  };

  // ---------------------------------------------------------------- Mercado (ESPN / DraftKings, gratis)
  let MK = null;
  const mercadoDe = (local, visita) => {
    if (!MK || !MK.juegos) return null;
    return MK.juegos.find((j) => (j.n_local === local && j.n_visita === visita) || (j.local === local && j.visita === visita)) || null;
  };
  const nomLado = (j, k) => (k === 'l' ? (j.n_local || j.local) : k === 'v' ? (j.n_visita || j.visita) : 'el empate');
  const signoN = (x) => (x > 0 ? '+' : x < 0 ? '−' : '') + nf(1).format(Math.abs(x)).replace(',0', '');
  const hcpTxt = (h) => (h == null ? '—' : h === 0 ? 'pick' : signoN(h));
  const hhmm = (iso) => new Date(iso).toLocaleTimeString('es-VE', { hour: 'numeric', minute: '2-digit', timeZone: 'America/Caracas' }).replace(AMPM, '\u00a0$1m');
  const titularMercado = (j) => {
    if (j.apertura_propia && !j.p0) return `Primera foto de TriunfoBet a las ${hhmm(j.apertura_propia)}: el movimiento se mide desde ahí`;
    if (j.apertura_propia && j.hacia && j.dp >= 0.015) return `El mercado se fue con ${nomLado(j, j.hacia)} (+${Math.round(j.dp * 100)} pts desde las ${hhmm(j.apertura_propia)})`;
    if (j.apertura_propia) return `Mercado quieto desde las ${hhmm(j.apertura_propia)}${j.total ? ` · el total ${j.total}` : ''}`;
    if (j.hacia && j.dp >= 0.015) return `El mercado se fue con ${nomLado(j, j.hacia)} (+${Math.round(j.dp * 100)} pts desde la apertura)`;
    if (j.hacia && j.dhcp) return `El mercado se fue con ${nomLado(j, j.hacia)}`;
    if (j.p0) return 'Mercado quieto: casi no se ha movido desde la apertura';
    return 'Sin apertura fiable: se mide desde nuestras fotos';
  };
  const chispa = (serie) => {
    if (!serie || serie.length < 3) return null;
    const W = 120, H = 28, lo = Math.min(...serie), hi = Math.max(...serie), r = Math.max(hi - lo, 0.02);
    const pts = serie.map((v, i) => `${(i / (serie.length - 1)) * W},${H - 2 - ((v - lo) / r) * (H - 4)}`).join(' ');
    const sv = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, class: 'mk-chispa', role: 'img', 'aria-label': 'Probabilidad del local en cada foto' });
    sv.append(svgEl('polyline', { points: pts, fill: 'none', stroke: 'currentColor', 'stroke-width': 1.6 }));
    return sv;
  };
  // ¿el mercado va con el pick? (lado del pick: l, v o e) → 'a favor' | 'en contra' | null
  const mercadoConPick = (g, j) => {
    const m = g.mejor && g.mejor.meta;
    if (!m || !j || !j.hacia || (j.dp < 0.015 && !j.dhcp)) return null;
    if (m.m === 'tot') return j.total ? ((j.total === 'sube') === (m.lado === 'o') ? 'a favor' : 'en contra') : null;
    return j.hacia === m.lado ? 'a favor' : 'en contra';
  };
  const bloqueMercado = (j, g) => {
    const b = el('div', 'mk-bloque');
    const cab = el('div', 'mk-cab');
    cab.append(el('b', '', titularMercado(j)));
    const ch = chispa(j.serie);
    if (ch) cab.append(ch);
    b.append(cab);
    if (j.congelado || new Date(j.inicio) <= new Date()) b.append(el('p', 'pj-aviso', 'El juego ya empezó: esto es como estaba el mercado justo antes del inicio.'));
    const ul = el('ul', 'mk-lista');
    if (j.p) {
      for (const k of Object.keys(j.p)) {
        const li = el('li');
        const d = j.p0 ? j.p[k] - j.p0[k] : null;
        li.append(k === 'l' || k === 'v' ? conEscudo(nomLado(j, k)) : el('span', '', 'Empate'),
          el('span', 'n', j.p0 ? `${pct0(j.p0[k])} → ${pct0(j.p[k])}` : pct0(j.p[k])),
          el('span', 'n ' + (d == null ? '' : d >= 0.015 ? 'sube' : d <= -0.015 ? 'baja' : ''), d == null ? '' : d >= 0.015 ? '↑' : d <= -0.015 ? '↓' : '='));
        ul.append(li);
      }
    }
    if (j.hcp != null) {
      const li = el('li');
      li.append(el('span', '', `Hándicap ${nomLado(j, 'l')}`), el('span', 'n', j.hcp0 != null ? `${hcpTxt(j.hcp0)} → ${hcpTxt(j.hcp)}` : hcpTxt(j.hcp)), el('span', 'n', ''));
      ul.append(li);
    }
    if (j.tot != null) {
      const li = el('li');
      const over = j.po != null ? ` · alta ${j.po0 != null && j.tot0 === j.tot ? pct0(j.po0) + ' → ' : ''}${pct0(j.po)}` : '';
      li.append(el('span', '', 'Total'), el('span', 'n', (j.tot0 != null && j.tot0 !== j.tot ? `${j.tot0} → ${j.tot}` : String(j.tot)) + over),
        el('span', 'n ' + (j.total || ''), j.total === 'sube' ? '↑' : j.total === 'baja' ? '↓' : '='));
      ul.append(li);
    }
    if (j.ml) {   // LVBP: las cuotas de TriunfoBet, de la primera foto a ahora
      const am = (d) => (d >= 2 ? `+${Math.round((d - 1) * 100)}` : `-${Math.round(100 / (d - 1))}`);
      for (const [k, i] of [['l', 0], ['v', 1]]) {
        const li = el('li');
        li.append(el('span', '', `Cuota ${nomLado(j, k)}`), el('span', 'n', j.ml0 && j.ml0[i] !== j.ml[i] ? `${am(j.ml0[i])} → ${am(j.ml[i])}` : am(j.ml[i])), el('span', 'n', ''));
        ul.append(li);
      }
    }
    b.append(ul);
    const notas = [];
    if (j.volteo) notas.push('Cambió el favorito desde la apertura.');
    if (j.reciente) notas.push(`En las últimas 3 horas se movió ${Math.round(Math.abs(j.d3h) * 100)} pts hacia ${j.d3h > 0 ? nomLado(j, 'l') : nomLado(j, 'v')}.`);
    if (g && g.apostar) {
      const c = mercadoConPick(g, j);
      if (c) notas.push(c === 'a favor' ? `El mercado va a favor del pick (${g.mejor.apuesta}): buena señal.` : `Ojo: el mercado va en contra del pick (${g.mejor.apuesta}).`);
    }
    if (j.apertura_propia) notas.push('TriunfoBet publica esta liga el mismo día: la «apertura» es nuestra primera foto (cada 30 min), sin su margen.');
    for (const n of notas) b.append(el('p', 'mk-nota', n));
    b.append(el('p', 'an-ley', `Líneas de ${(j.casa || 'DraftKings').replace('Draft Kings', 'DraftKings')}`));
    return b;
  };
  const pct0 = (p) => `${Math.round(p * 100)} %`;
  const pct1 = (p) => `${(p * 100).toFixed(1).replace('.', ',')} %`;
  // puntos de color con su nombre
  const leyendaColor = (xs) => { const u = el('ul', 'an-puntos'); for (const [c, t] of xs) { const li = el('li', '', t); li.style.setProperty('--c', c); u.append(li); } return u; };
  const barraApilada = (partes, alto = 34) => {
    const b = el('div', 'an-apilada');
    b.style.height = alto + 'px';
    // el nombre va solo si caben enteros en el teléfono los de todos los lados grandes; si no, solo los porcentajes
    const cabe = partes.every(([p, , txt]) => p < 0.3 || !txt || txt.length * 8 + 8 <= p * 218);
    for (const [p, color, txt] of partes) {
      if (p <= 0) continue;
      const s = el('span', p < 0.17 ? 'chico' : '', p >= 0.3 ? (cabe && txt ? txt : pct0(p)) : p >= 0.08 ? pct0(p) : '');
      s.style.width = (p * 100) + '%';
      s.style.background = color;
      b.append(s);
    }
    return b;
  };
  const histograma = (hist, linea, unidad) => {
    const W = 320, H = 120, M = 18;
    const paso0 = hist.length > 1 ? hist[1][0] - hist[0][0] : 1;
    if (paso0 === 1) hist = hist.map(([x, p]) => [x - 0.5, p]);   // valores enteros: la barra queda centrada en su número
    const xs = hist.map((h) => h[0]);
    const min = Math.min(...xs), max = Math.max(...xs) + (xs[1] - xs[0] || 1);
    const pmax = Math.max(...hist.map((h) => h[1]));
    const ancho = (W - 8) / ((max - min) / (xs[1] - xs[0] || 1));
    const sx = (x) => 4 + ((x - min) / (max - min)) * (W - 8);
    const s = svgEl('svg', { viewBox: `0 0 ${W} ${H + M}`, class: 'an-hist', role: 'img', 'aria-label': `Distribución del total de ${unidad}` });
    for (const [x, p] of hist) {
      const h = (p / pmax) * (H - 6);
      s.append(svgEl('rect', { x: sx(x) + 0.5, y: H - h, width: Math.max(1, ancho - 1), height: h, rx: 1.5, style: `fill:${linea == null || x + (xs[1] - xs[0] || 1) / 2 > linea ? C_MAS : C_MENOS}` }));
    }
    if (linea != null) s.append(svgEl('line', { x1: sx(linea), x2: sx(linea), y1: 0, y2: H, stroke: '#f2f4f8', 'stroke-dasharray': '4 3', 'stroke-width': 1.5 }));
    const marcas = paso0 === 1 && hist.length <= 16 ? hist.map((h) => h[0] + 0.5) : [0, 1, 2, 3, 4].map((k) => min + ((max - min) * k) / 4);
    for (const x of marcas) {
      const borde = paso0 === 1 && hist.length <= 16 ? 0 : x === marcas[0] ? -1 : x === marcas[marcas.length - 1] ? 1 : 0;   // los de las puntas, sin cortarse
      const t = svgEl('text', { x: sx(x), y: H + 14, 'text-anchor': borde < 0 ? 'start' : borde > 0 ? 'end' : 'middle', class: 'an-eje' });
      t.textContent = Math.round(x);
      s.append(t);
    }
    return s;
  };
  const unidadTotal = (g) => ({ NHL: 'goles', 'Fútbol': 'goles', LVBP: 'carreras', LIDOM: 'carreras', LMP: 'carreras', MLB: 'carreras' }[g.deporte] || 'puntos');
  const tablaDatos = (d, g) => {
    // dos columnas, una por equipo: cara a cara
    const es = (h, i) => h === (i ? g.visita : g.local) || h === (g.cod || [])[i];
    if (g && d.cab.length === 3 && !d.cab[0] && es(d.cab[1], 0) && es(d.cab[2], 1)) {
      const s = el('section', 'an-bloque cc-sec');
      s.append(el('h4', '', d.t.replace(/ en casa y .* fuera \(promedios por partido\)$/, ' en casa, rival fuera').replace(/ \(temporada\)$/, '')), cabCara(g));
      for (const f of d.filas) s.append(caraACara(f[0], f[1], f[2]));
      return [s];
    }
    const ad = g && g.cod && d.cab.length === 5 && /^ataque /.test(d.cab[1]) && /^defensa /.test(d.cab[3]);
    if (ad) {
      const i = g.cod.indexOf(d.cab[1].slice(7)), n = [g.local, g.visita];
      const s = el('section', 'an-bloque cc-sec');
      if (i >= 0) { s.style.setProperty('--bl', i ? 'var(--bv0)' : 'var(--bl0)'); s.style.setProperty('--bv', i ? 'var(--bl0)' : 'var(--bv0)'); }
      const cab = el('div', 'cc-cab');
      for (const [k, que] of [[i, 'Ataque'], [1 - i, 'Defensa']]) { const b = conEscudo(i >= 0 ? n[k] : ''), w = el('span', ''); w.append(b.lastChild, el('small', '', que)); b.append(w); cab.append(b); }
      s.append(el('h4', '', d.t), cab);
      for (const f of d.filas) s.append(caraPuestos(f));
      s.append(el('p', 'cc-pie', 'Entre paréntesis, el puesto en la liga (1.º es el mejor). Barra más larga: mejor puesto.'));
      return [s];
    }
    // «Rating ajustado por rival (ataque / defensa, …)»: título corto y la explicación debajo
    const largo = d.t.match(/^(Rating ajustado por rival) \((.*)\)$/);
    if (largo) d = { ...d, t: largo[1], cab: d.cab.map((c, i) => (i === 2 ? c.replace('puesto de', 'Puesto de') : i === 1 ? 'Rating' : c)) };
    const t = el('table', 'mini an');
    const th = el('thead'); const tr = el('tr');
    d.cab.forEach((h, i) => tr.append(el('th', i ? 'n' : '', h)));
    th.append(tr); t.append(th);
    const tb = el('tbody');
    for (const f of d.filas) { const r = el('tr'); f.forEach((v, i) => r.append(el('td', i ? 'n' : '', v == null ? '—' : String(v)))); tb.append(r); }
    t.append(tb);
    const s = el('section', 'an-bloque an-tabla');
    const i = g && g.cod ? g.cod.findIndex((c) => new RegExp(`^Jugadores de ${c}\\b`).test(d.t)) : -1;
    const h4 = el('h4', '');
    if (i >= 0) { h4.append(conEscudo(i ? g.visita : g.local)); s.style.setProperty('--c', i ? C_VIS : C_LOC); s.append(h4, ''); } else { h4.textContent = d.t; s.append(h4); if (d.baja) s.append(el('p', 'an-bajada', d.baja)); }
    s.append(t);
    return [s];
  };
  // clima a la hora del juego (datos/clima.json): solo deportes al aire libre
  const bloqueClima = (g) => {
    const c = CL && CL.juegos ? CL.juegos[`${g.deporte}|${g.local}|${g.visita}|${g.inicio.slice(0, 10)}`] : null;
    const alAire = ['NFL', 'NCAAF', 'Fútbol', ...BEIS].includes(g.deporte);
    if (!c && !alAire) return null;
    const sec = el('section', 'an-bloque cl-sec');
    sec.append(el('h4', '', 'Clima a la hora del juego'));
    if (!c) return null;   // sin pronóstico todavía (sale hasta 50 h antes): no ocupa lugar
    if (c.techado) {
      sec.append(el('p', 'cl-techo', `${c.estadio ? c.estadio + ': e' : 'E'}stadio techado, el clima no cuenta.`));
      return sec;
    }
    const fila = el('div', 'cl-fila');
    const dato = (v, t) => { const d = el('div', 'cl-dato'); d.append(el('b', '', v), el('span', '', t)); return d; };
    fila.append(dato(`${nf(0).format(c.temp)} °C`, c.cielo || 'temperatura'), dato(`${c.lluvia_p} %`, c.lluvia_mm ? `lluvia · ${nf(1).format(c.lluvia_mm)} mm` : 'lluvia'),
      dato(`${nf(0).format(c.viento)} km/h`, `viento · ráfagas ${nf(0).format(c.rafagas)}`));
    sec.append(fila);
    for (const n of c.notas || []) sec.append(el('p', 'cl-nota', n));
    sec.append(el('p', 'bj-fuente', `${[c.estadio, c.ciudad].filter(Boolean).join(', ')} · pronóstico de Open-Meteo para las horas del juego`));
    return sec;
  };

  // últimos 5 de cada equipo y enfrentamientos directos (antes del partido)
  // nombre del equipo con su escudo delante
  // 26-dic (Andrés: «no se ve quién es local o visitante»): la casita va al lado del que juega en su casa, en toda la página
  const casita = () => { const i = el('span', 'casita'); i.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3.5 11.5 12 4l8.5 7.5M6 9.8V20h12V9.8M10 20v-5.5h4V20"/></svg>'; i.setAttribute('role', 'img'); i.setAttribute('aria-label', 'local'); i.title = 'Local'; return i; };
  // la casita no se separa de la última palabra del nombre cuando no cabe en una línea
  const nomLocal = (n) => { const f = document.createDocumentFragment(), i = n.lastIndexOf(' ') + 1, u = el('span', 'nb', n.slice(i)); u.append(casita()); f.append(n.slice(0, i), u); return f; };
  // en los textos va primero el local, con su casita: «Fulham ⌂ vs Brighton»; con marcador, «Bears ⌂ 21 – 19 Packers»
  const duelo = (x, cola, res) => {
    const w = el('span', 'duelo');
    if (!x.local || !x.visita) { const p = String(x.juego || x.id || '').split('|'); x = { ...x, local: p[1] || '', visita: p[2] || '' }; }   // los picks viejos solo guardaban el juego
    w.append(nomLocal(x.local), document.createTextNode(res ? ` ${res[0]} – ${res[1]} ${x.visita}` : ` vs ${x.visita}`), document.createTextNode(cola || ''));
    return w;
  };
  const linea = (cl, ...xs) => { const d = el('div', cl); d.append(...xs.filter((x) => x != null)); return d; };
  const conEscudo = (n, txt) => { const w = el('b', 'con-esc'); const e = escudoEq(n); if (e) { e.className = 'mini-esc'; w.append(e); } w.append(document.createTextNode(txt || n)); return w; };
  const pipas = (t) => { const w = el('span', 'an-pipas'); for (const c of String(t).split(/\s+/)) w.append(el('i', 'an-gpe ' + c, c)); return w; };
  // «cara a cara»: el valor de cada equipo a su lado, el nombre al centro y dos barras que salen del medio con sus colores
  // en estas filas el número más bajo es el mejor; las neutras llevan barra pero no resaltan a nadie
  const MENOS_MEJOR = /puntos en contra|permitid|pérdidas$|\(defensa\)|rival$|^faltas|^amarillas|^rojas|^ponches|^balones perdidos|^castigos|^minutos de castigo|^errores/i;
  const SIN_BARRA = /^juegos|^liga|portero|descanso/i, NEUTRO = /^ritmo|más de|ambos anotan|total/i;
  const numDe = (v) => { const m = String(v == null ? '' : v).replace(',', '.').match(/-?\d+(\.\d+)?/); return m ? +m[0] : null; };
  const caraACara = (nom, a, b) => {
    const f = el('div', 'cc');
    if (/^últimos/i.test(nom)) { f.append(pipas(a), el('span', 'cc-n', nom), pipas(b)); f.classList.add('cc-pip'); return f; }
    const x = numDe(a), y = numDe(b), ok = x != null && y != null && x >= 0 && y >= 0 && !SIN_BARRA.test(nom);
    const gana = !ok || x === y || NEUTRO.test(nom) ? '' : (x > y) !== MENOS_MEJOR.test(nom) ? 'l' : 'v';
    if (!gana) f.classList.add('igual');
    f.append(el('b', 'cc-l' + (gana === 'l' ? ' mejor' : ''), a == null ? '—' : String(a)), el('span', 'cc-n', nom), el('b', 'cc-v' + (gana === 'v' ? ' mejor' : ''), b == null ? '—' : String(b)));
    if (ok && Math.max(x, y) > 0) {
      const mx = Math.max(x, y), p = el('div', 'cc-b');
      for (const [k, v] of [['l', x], ['v', y]]) { const w = el('i', k); const z = el('em', ''); z.style.width = (v / mx) * 100 + '%'; w.append(z); p.append(w); }
      f.append(p);
    }
    return f;
  };
  // ataque de uno contra defensa del otro: [dato, ataque, puesto, defensa, puesto]; la barra es el puesto entre los 32
  const caraPuestos = ([nom, a, pa, b, pb]) => {
    const f = el('div', 'cc');
    const x = numDe(pa), y = numDe(pb), v = (val, pu, c) => { const w = el('b', c, String(val == null ? '—' : val)); if (pu != null) w.append(el('small', '', ` (${pu}.º)`)); return w; };
    f.append(v(a, x, 'cc-l' + (x != null && y != null && x < y ? ' mejor' : '')), el('span', 'cc-n', nom), v(b, y, 'cc-v' + (x != null && y != null && y < x ? ' mejor' : '')));
    if (x != null && y != null) {
      const p = el('div', 'cc-b');
      for (const [k, z] of [['l', x], ['v', y]]) { const w = el('i', k), m = el('em', ''); m.style.width = Math.max(4, ((33 - z) / 32) * 100) + '%'; w.append(m); p.append(w); }
      f.append(p);
    }
    return f;
  };
  const cabCara = (g) => { const c = el('div', 'cc-cab'); for (const n of [g.local, g.visita]) c.append(conEscudo(n)); return c; };
  // «Oklahoma City Thunder» → «Thunder»: solo en ligas de EE. UU., con los nombres cortos de la tabla de posiciones
  const APODOS = {};
  const apodo = (g, n) => {
    const e = fichaTab(g, 'l') || fichaTab(g, 'v');
    if (!e || !/\/(nba|nfl|nhl)\|/.test(e.tabla || '')) return n;
    const dep = e.tabla.split('|')[0];
    if (!APODOS[dep]) APODOS[dep] = Object.entries(TAB.tablas).filter(([k]) => k.startsWith(dep + '|')).flatMap(([, t]) => t.filas.map((f) => f[0]));
    return APODOS[dep].find((c) => n.endsWith(' ' + c)) || n;
  };
  const bloqueForma = (g) => {
    const fo = g.forma;
    if (!fo || (!(fo.l || []).length && !(fo.v || []).length && !(fo.h2h || []).length)) return null;
    const RT = { G: 'G', P: 'P', E: 'E' };
    const sec = el('section', 'an-forma');
    sec.append(el('h4', '', 'Últimos 5 y enfrentamientos'));
    const fecha = (f) => F.dia(f);
    const equipo = (nom, xs) => {
      const b = el('div', 'an-forma-eq'); b.style.setProperty('--c', nom === g.local ? C_LOC : C_VIS);
      const res = xs.map((x) => x.r);
      const cab = el('div', 'an-forma-cab');
      cab.append(conEscudo(nom, apodo(g, nom)), el('span', 'an-forma-res', `${res.filter((r) => r === 'G').length}G ${res.filter((r) => r === 'E').length ? res.filter((r) => r === 'E').length + 'E ' : ''}${res.filter((r) => r === 'P').length}P`));
      b.append(cab);
      if (!xs.length) { b.append(el('p', 'nota', 'Sin juegos en los datos.')); return b; }
      const t = el('table', 'an-forma-t');
      const tb = el('tbody');
      for (const x of xs) {
        const tr = el('tr');
        const ri = el('td', 'r'), rw = el('div', 'px-r'); ri.append(rw); rw.append(el('span', 'an-vs', x.casa ? 'casa' : 'fuera')); const er = escudoEq(x.rival); if (er) { er.className = 'mini-esc'; rw.append(er); } rw.append(el('span', 'px-n', nomCorto(g, x.rival)));
        tr.append(el('td', 'f', fecha(x.f)), ri, el('td', 'n', x.m),
          el('td', 'rr'));
        tr.lastChild.append(el('span', 'an-gpe ' + x.r, RT[x.r] || x.r));
        tb.append(tr);
      }
      t.append(tb);
      b.append(t);
      return b;
    };
    const dos = el('div', 'an-forma-dos');
    dos.append(equipo(g.local, fo.l || []), equipo(g.visita, fo.v || []));
    sec.append(dos);
    const h = fo.h2h || [];
    const hb = el('div', 'an-forma-eq an-h2h');
    const cab = el('div', 'an-forma-cab');
    const ga = h.filter((x) => x.g === 'a').length, gb = h.filter((x) => x.g === 'b').length, ge = h.filter((x) => x.g === 'e').length;
    const sig = (i) => { const c = (g.cod || [])[i]; const n = i ? g.visita : g.local; return c && c.length <= 4 ? c : n.replace(/^(FC|CF|AC|AS|SC|CD|RC|UD|SD|CA|1\.)\s+/i, '').slice(0, 3).toUpperCase(); };
    cab.append(el('b', '', 'Entre ellos'), el('span', 'an-forma-res', h.length ? `${sig(0)} ${ga}${ge || g.tres ? ` · E ${ge}` : ''} · ${sig(1)} ${gb}` : ''));
    hb.append(cab);
    if (!h.length) hb.append(el('p', 'nota', 'No se enfrentaron en el periodo que cubren los datos.'));
    else {
      const t = el('table', 'an-forma-t h2h');
      const tb = el('tbody');
      for (const x of h) {
        const tr = el('tr');
        const la = x.la != null ? x.la : x.local === g.local;
        const [d_, m_, a_] = [x.f.slice(8, 10), x.f.slice(5, 7), x.f.slice(2, 4)];
        tr.append(el('td', 'f', `${d_}/${m_}/${a_}`), el('td', 'r', `${sig(la ? 0 : 1)} ${x.m} ${sig(la ? 1 : 0)}`), el('td', 'rr'));
        tr.lastChild.append(el('span', 'an-gpe ' + (x.g === 'a' ? 'A' : x.g === 'b' ? 'B' : 'E'), x.g === 'e' ? 'E' : sig(x.g === 'a' ? 0 : 1)));
        tb.append(tr);
      }
      t.append(tb);
      hb.append(t);
    }
    sec.append(hb);
    return sec;
  };
  // 23-dic (pedido de Andrés): posiciones, cómo llega cada equipo y sus próximos 5 juegos (tabla.json, de ESPN)
  const fichaTab = (g, lado) => {
    const k = TAB && TAB.juegos && TAB.juegos[g.id] ? TAB.juegos[g.id][lado] : null;
    return k ? TAB.equipos[k] : null;
  };
  const escudoUrl = (u, cls) => { if (!u) return null; const i = escudoImg(u, cls); i.addEventListener('error', () => i.remove()); return i; };
  const grupoCorto = (t) => String(t && t.nombre || '').replace(/^(Conferencia|División) /, '');
  const bloqueLlegan = (g) => {
    const L = fichaTab(g, 'l'), V = fichaTab(g, 'v');
    if (!L && !V) return null;
    const fut = g.deporte === 'Fútbol';
    const sg = (x) => (x > 0 ? '+' : x < 0 ? '−' : '') + nf(1).format(Math.abs(x));
    const pct = (a) => (a && a[1] ? Math.round((100 * a[0]) / a[1]) + ' %' : null);
    // parte ganada de un récord «G-P» o «G-E-P» (para resaltar al que llega mejor)
    const parte = (t) => {
      const n = String(t || '').split('-').map(Number);
      if (n.length < 2 || n.some(Number.isNaN)) return null;
      const tot = n.reduce((a, b) => a + b, 0);
      if (!tot) return null;
      return fut ? (n[0] + (n[1] || 0) / 3) / tot : (n[0] + (g.deporte === 'NHL' ? 0 : (n[2] || 0) / 2)) / tot;
    };
    const cuanto = (t) => (t ? (t[0] === 'G' ? 1 : t[0] === 'P' ? -1 : 0) * Number(t.slice(1)) : null);
    const filas = [];
    const fila = (nom, f, val, info) => {
      const a = L ? f(L, 'l') : null, b = V ? f(V, 'v') : null;
      if (a == null && b == null) return;
      const x = val && L ? val(L, 'l') : null, y = val && V ? val(V, 'v') : null;
      filas.push([nom, a, b, info || x == null || y == null || x === y ? 0 : x > y ? 1 : 2]);
    };
    fila('Récord', (e) => e.rec, (e) => parte(e.rec));
    fila('Casa / Visita', (e, k) => (k === 'l' ? e.casa : e.fuera), (e, k) => parte(k === 'l' ? e.casa : e.fuera));
    fila('Últimos 10', (e) => e.u10, (e) => parte(e.u10));
    fila('Racha', (e) => e.racha, (e) => cuanto(e.racha));
    if (fut) {
      fila('Goles por partido', (e) => (e.pf != null ? nf(1).format(e.pf) : null), (e) => e.pf);
      fila('Goles en contra', (e) => (e.pc != null ? nf(1).format(e.pc) : null), (e) => -e.pc);
      fila('Más de 2.5', (e) => pct(e.m25), null, true);
      fila('Ambos marcan', (e) => pct(e.ambos), null, true);
      fila('Arco en cero', (e) => pct(e.cero), (e) => (e.cero ? e.cero[0] / e.cero[1] : null));
    } else {
      fila('Diferencia por juego', (e) => (e.dif != null ? sg(e.dif) : null), (e) => e.dif);
      fila('Contra la línea', (e) => e.linea, (e) => parte(e.linea));
      fila('Altas y bajas', (e) => e.altas, null, true);
    }
    const sec = el('section', 'an-forma an-llegan');
    sec.append(el('h4', '', 'Cómo llegan'));
    const t = el('table', 'll-t');
    const cab = el('tr');
    const eq = (e, nom, k) => {
      const d = el('td', 'll-eq'); d.style.setProperty('--c', k === 'l' ? C_LOC : C_VIS);
      const i = escudoEq(nom); if (i) { i.className = 'll-esc'; d.append(i); }
      d.append(el('b', '', e ? e.corto : nom));
      if (e) d.append(el('span', '', `${e.pos}.º${grupoCorto(TAB.tablas[e.tabla]) ? ' · ' + grupoCorto(TAB.tablas[e.tabla]) : ''}`));
      if (e && e.zona) d.append(el('i', 'z-' + e.zona[1], e.zona[0]));
      return d;
    };
    const th = el('thead'); th.append(cab);
    cab.append(eq(L, g.local, 'l'), el('td'), eq(V, g.visita, 'v'));
    const tb = el('tbody');
    for (const [nom, a, b, m] of filas) {
      const tr = el('tr');
      const c = (x, gana) => { const d = el('td', 'll-v' + (gana ? ' mejor' : '')); d.append(/^[GPE]\d+$/.test(x || '') ? el('span', 'll-r ' + x[0], x) : document.createTextNode(x == null ? '—' : x)); return d; };
      tr.append(c(a, m === 1), el('th', '', nom), c(b, m === 2));
      tr.children[1].scope = 'row';
      tb.append(tr);
    }
    t.append(th, tb);
    sec.append(t);
    return sec;
  };
  const bloquePosiciones = (g) => {
    const fs = [['l', fichaTab(g, 'l')], ['v', fichaTab(g, 'v')]].filter((x) => x[1]);
    if (!fs.length) return null;
    const sec = el('section', 'an-forma an-pos');
    const h = el('div', 'pos-cab');
    h.append(el('h4', '', 'Posiciones'));
    const cu = new Date(TAB.generado);
    h.append(el('span', '', `al ${cu.toLocaleString('es-VE', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'America/Caracas' }).replace(AMPM, '\u00a0$1m')}`));
    sec.append(h);
    const cambios = [], zonas = new Map();
    for (const k of [...new Set(fs.map((x) => x[1].tabla))]) {
      const T = TAB.tablas[k];
      const mios = new Map(fs.filter((x) => x[1].tabla === k).map(([l, e]) => [e.pos - 1, l]));
      if (T.nombre) sec.append(el('p', 'pos-grupo', T.nombre));
      const t = el('table', 'pos-t');
      const thr = el('tr');
      thr.append(el('th', 'p', '#'), el('th', 'q', 'Equipo'), ...T.cab.map((c) => el('th', 'n', c)));
      const th = el('thead'); th.append(thr);
      const tb = el('tbody');
      const N = T.filas.length, cerca = (i) => N <= 8 || [...mios.keys()].some((m) => Math.abs(m - i) <= 2 || (m < 2 && i < 5) || (m > N - 3 && i > N - 6));
      const pinta = (todo) => {
        tb.replaceChildren();
        let salto = false;
        T.filas.forEach((f, i) => {
          if (!todo && !cerca(i)) { if (!salto && tb.childElementCount) { const s = el('tr', 'pos-salto'); const d = el('td', '', '⋯'); d.colSpan = 2 + T.cab.length; s.append(d); tb.append(s); } salto = true; return; }
          salto = false;
          const tr = el('tr', mios.has(i) ? 'yo' : '');
          if (mios.has(i)) tr.style.setProperty('--c', mios.get(i) === 'l' ? C_LOC : C_VIS);
          const q = el('td', 'q'); const e = escudoUrl(f[1], 'mini-esc'); if (e) q.append(e); q.append(document.createTextNode(f[0]));
          tr.append(el('td', 'p' + (f[2] ? ' z-' + f[2] : ''), String(i + 1)), q, ...f.slice(3).map((x, j) => {
            const v = String(x), rr = T.cab[j] === 'Racha' && /^[GPE]\d/.test(v);
            return el('td', 'n' + (rr ? ' ll-r ' + v[0] : ''), v.replace(/^-(?=\d+$)/, '−').replace(/^(\d+)\.5$/, '$1,5'));
          }));
          tb.append(tr);
        });
        const u = tb.lastElementChild; if (u && u.className === 'pos-salto') u.remove();
      };
      pinta(false);
      t.append(th, tb);
      sec.append(t);
      if (N > tb.querySelectorAll('tr:not(.pos-salto)').length) cambios.push([pinta, N]);
      for (const [n, c] of T.zonas || []) zonas.set(n, c);
    }
    if (zonas.size) {
      const z = el('p', 'pos-zonas');
      for (const [n, c] of zonas) z.append(el('span', 'z-' + c, n));
      sec.append(z);
    }
    if (cambios.length) {
      const b = el('button', 'pos-mas', cambios.length > 1 ? 'Ver las tablas completas' : `Ver los ${cambios[0][1]} equipos`); b.type = 'button';
      const corto_ = b.textContent;
      b.setAttribute('aria-expanded', 'false');
      b.addEventListener('click', () => {
        const ab = b.getAttribute('aria-expanded') !== 'true';
        b.setAttribute('aria-expanded', String(ab)); b.textContent = ab ? 'Ver menos' : corto_;
        for (const [p] of cambios) p(ab);
      });
      sec.append(b);
    }
    return sec;
  };
  // 24-dic (Andrés): las tablas completas de todas las ligas, haya juego o no (tablas.json, tabla.py). Se bajan al abrir la pestaña.
  let TBL = null, tblLiga = '', tblDep = 'Todos', tblPide = false;
  const pintarTablas = () => {
    const c = $('#tb-cuerpo');
    if (!c || tabActual !== 'posiciones') return;
    if (!TBL) {
      c.replaceChildren(el('p', 'vacio', 'Cargando…'));
      if (!tblPide) { tblPide = true; leerJSON('datos/tablas.json').then((d) => { TBL = d; pintarTablas(); }).catch(() => { c.replaceChildren(el('p', 'vacio', 'No se pudo cargar. Toca la pestaña otra vez.')); }).finally(() => { tblPide = false; }); }
      return;
    }
    // 1-ene: el deporte de arriba deja solo sus tablas; con una liga elegida en otra sección se abre la suya, junto a las de su deporte
    const fam = famDe(dep), ls = TBL.ligas.filter((x) => dep === 'Todos' || famDe(x.dep) === fam);
    if (!ls.length) { c.replaceChildren(el('p', 'vacio', `No hay tabla${dep === 'Todos' ? '' : ` de ${nomDep()}`} ahora.`)); return; }
    if (tblDep !== dep) { tblDep = dep; if (dep !== 'Todos') tblLiga = (ls.find((x) => enDep(x.dep)) || {}).liga || tblLiga; }
    const act = ls.find((x) => x.liga === tblLiga) || ls[0];
    const fr = [];
    if (ls.length > 1) {
      const f = el('div', 'tb-ligas'); fr.push(f);
      for (const x of ls) {
        const b = el('button', ''); b.type = 'button'; b.setAttribute('aria-pressed', String(x === act)); b.append(marcaLiga(x.liga), document.createTextNode(ligaCorta(x.liga)));
        b.addEventListener('click', () => { tblLiga = x.liga; const sx = f.scrollLeft; pintarTablas(); const n = $('#tb-cuerpo .tb-ligas'); if (n) n.scrollLeft = sx; }); f.append(b);
      }
    }
    const sec = el('section', 'an-forma an-pos tb-pos');
    const h = el('div', 'pos-cab'); h.append(el('h2', '', ligaCorta(act.liga)));
    h.append(el('span', '', `al ${new Date(act.t || TBL.generado).toLocaleString('es-VE', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'America/Caracas' }).replace(AMPM, '\u00a0$1m')}`)); sec.append(h);
    const zonas = new Map();
    for (const T of act.tablas) {
      if (T.nombre) sec.append(el('p', 'pos-grupo', T.nombre));
      const t = el('table', 'pos-t'), thr = el('tr'), th = el('thead'), tb = el('tbody');
      thr.append(el('th', 'p', '#'), el('th', 'q', 'Equipo'), ...T.cab.map((x) => el('th', 'n', x))); th.append(thr);
      T.filas.forEach((f, i) => {
        const tr = el('tr'), q = el('td', 'q'), e = f[1] && escudoUrl(f[1], 'mini-esc'); if (e) q.append(e); q.append(document.createTextNode(f[0]));
        tr.append(el('td', 'p' + (f[2] ? ' z-' + f[2] : ''), String(i + 1)), q, ...f.slice(3).map((x, j) => {
          const v = String(x), rr = T.cab[j] === 'Racha' && /^[GPE]\d/.test(v);
          return el('td', 'n' + (rr ? ' ll-r ' + v[0] : ''), v.replace(/^-(?=\d+$)/, '−').replace(/^(\d+)\.5$/, '$1,5'));
        }));
        tb.append(tr);
      });
      t.append(th, tb); sec.append(t);
      for (const [n, k] of T.zonas || []) zonas.set(n, k);
    }
    if (zonas.size) { const z = el('p', 'pos-zonas'); for (const [n, k] of zonas) z.append(el('span', 'z-' + k, n)); sec.append(z); }
    c.replaceChildren(...fr, sec);
    const f = c.querySelector('.tb-ligas'), b = f && f.querySelector('[aria-pressed="true"]');   // la elegida, a la vista
    if (b) requestAnimationFrame(() => { const q = f.getBoundingClientRect(), r = b.getBoundingClientRect(); if (q.width && (r.left < q.left || r.right > q.right)) f.scrollLeft += r.left - q.left - (q.width - r.width) / 2; });
  };
  const bloqueProximos = (g) => {
    const L = fichaTab(g, 'l'), V = fichaTab(g, 'v');
    if (!L && !V) return null;
    const sec = el('section', 'an-forma an-prox');
    sec.append(el('h4', '', 'Próximos 5 juegos'));
    const COPA = [[/champions/i, 'Champions'], [/europa league/i, 'Europa L.'], [/conference league/i, 'Conference'], [/super ?cup|supercopa|supercoppa/i, 'Supercopa'], [/cup|copa|coppa|coupe|pokal|carabao|efl trophy/i, 'Copa']];
    const equipo = (nom, e, c) => {
      const b = el('div', 'an-forma-eq'); b.style.setProperty('--c', c);
      const cab = el('div', 'an-forma-cab');
      cab.append(conEscudo(nom, e && e.corto));
      const px = (e && e.prox) || [];
      const en = px.filter((x) => x.casa && !x.neutral).length;
      if (px.length) cab.append(el('span', 'an-forma-res', `${en} en casa · ${px.length - en} fuera`));
      b.append(cab);
      if (!px.length) { b.append(el('p', 'nota', !e || e.sin_cal ? 'Sin calendario por ahora.' : 'No tiene más juegos programados.')); return b; }
      const t = el('table', 'an-forma-t');
      const tb = el('tbody');
      for (const x of px) {
        const tr = el('tr');
        const d = new Date(String(x.f).slice(0, 10) + 'T12:00:00Z');
        const f = el('td', 'f'); f.append(el('span', '', d.toLocaleDateString('es-VE', { weekday: 'short', timeZone: 'UTC' }).slice(0, 3)), document.createTextNode(' ' + F.dia(x.f)));
        const td = el('td', 'r'); const ri = el('div', 'px-r'); td.append(ri);
        ri.append(el('span', 'an-vs', x.neutral ? 'neutral' : x.casa ? 'casa' : 'fuera'));
        const i = escudoUrl(x.logo, 'mini-esc'); if (i) ri.append(i);
        ri.append(el('span', 'px-n', x.rival));
        const copa = x.liga ? COPA.find(([re]) => re.test(x.liga)) : null;
        if (x.seguido) { const m = el('small', 'px-seg', 'b2b'); m.title = 'Segundo juego en dos días seguidos'; ri.append(m); }
        const rec = el('td', 'n' + (copa ? ' px-copa' : ''), copa ? copa[1] : x.rec || '—');
        if (x.rpct != null && !copa) rec.classList.add(x.rpct >= 0.6 ? 'duro' : x.rpct <= 0.4 ? 'facil' : 'medio');
        tr.append(f, td, rec);
        tb.append(tr);
      }
      t.append(tb);
      b.append(t);
      return b;
    };
    const dos = el('div', 'an-forma-dos');
    dos.append(equipo(g.local, L, C_LOC), equipo(g.visita, V, C_VIS));
    sec.append(dos);
    return sec;
  };
  // estadísticas de liga (football-data): últimos 10 de cada equipo y proyección del partido; sin cuotas, solo información
  const bloqueEstad = (g) => {
    const e = g.estad;
    if (!e || (!e.l && !e.v)) return null;
    const A = e.l || {}, B = e.v || {};
    const sec = el('section', 'an-bloque cc-sec');
    sec.append(el('h4', '', 'Últimos 10 de liga'));
    const n1 = (x) => (x == null ? '—' : nf(1).format(x));
    const par = (o, k) => (o[k] == null && o[k + '_c'] == null ? '—' : `${n1(o[k])} / ${n1(o[k + '_c'])}`);
    const pc = (o, k) => (o[k] == null ? '—' : pct0(o[k]));
    sec.append(cabCara(g));
    const fila = (nom, a, b) => sec.append(caraACara(nom, a, b));
    const grupo = (nom) => sec.append(el('h5', 'an-h5', nom));
    if (!e.misma_liga) fila('Liga', A.liga || 'sin datos', B.liga || 'sin datos');
    grupo('Promedio por partido · a favor / en contra');
    fila('Goles', par({ g: A.gf, g_c: A.gc }, 'g'), par({ g: B.gf, g_c: B.gc }, 'g'));
    fila('Tiros al arco', par(A, 'arco'), par(B, 'arco'));
    fila('Tiros', par(A, 'tiros'), par(B, 'tiros'));
    fila('Córners', par(A, 'corners'), par(B, 'corners'));
    fila('Faltas', par(A, 'faltas'), par(B, 'faltas'));
    fila('Amarillas', par(A, 'amarillas'), par(B, 'amarillas'));
    fila('Rojas', par(A, 'rojas'), par(B, 'rojas'));
    grupo('Partidos que pasaron la línea');
    fila('Más de 1.5 goles', pc(A, 'o15'), pc(B, 'o15'));
    fila('Más de 2.5 goles', pc(A, 'o25'), pc(B, 'o25'));
    fila('Más de 3.5 goles', pc(A, 'o35'), pc(B, 'o35'));
    fila('Ambos anotan', pc(A, 'ambos'), pc(B, 'ambos'));
    fila('Más de 9.5 córners', pc(A, 'c95'), pc(B, 'c95'));
    fila('Más de 4.5 amarillas', pc(A, 't45'), pc(B, 't45'));
    // proyección: lo que hace uno y lo que permite el otro, promediado
    const pr = e.proy || {};
    const ls = [];
    const txt = (k, nom) => { const x = pr[k]; if (x) ls.push([`${nom} · total ${n1(x[0] + x[1])}`, n1(x[0]), n1(x[1])]); };
    txt('goles', 'Goles'); txt('arco', 'Tiros al arco'); txt('tiros', 'Tiros'); txt('corners', 'Córners'); txt('faltas', 'Faltas'); txt('amarillas', 'Amarillas');
    if (ls.length) {
      grupo('Proyección del partido');
      for (const [n, x, y] of ls) { const f = caraACara(n, x, y); f.classList.add('igual'); sec.append(f); }
    }
    const notas = [];
    if (!e.l || !e.v) notas.push(`Sin datos de ${!e.l ? g.local : g.visita}.`);
    else if (!e.misma_liga) notas.push('Ligas distintas: comparar con cuidado.');
    if ((A.liga && A.arco == null) || (B.liga && B.arco == null)) notas.push('Esa liga solo trae goles.');
    if (notas.length) sec.append(el('p', 'nota', notas.join(' ')));
    return sec;
  };
  // otros mercados de fútbol: precio justo de Pinnacle contra la mejor casa (informativo)

  // 21-dic (Andrés): ¿dónde está el dinero? % de boletos y % del dinero en DraftKings, con cómo se movieron
  const _apodo = (t) => String(t || '').toLowerCase().replace(/[^a-z0-9áéíóúñ ]/g, '').trim().split(/\s+/).pop();
  // de qué lado es una selección de DraftKings («KC Chiefs -10.5» → local o visita del juego)
  const ladoDK = (d, sel) => {
    const t = String(sel).replace(/\s[+−-]?\d+(\.\d+)?$/, '');
    if (t === d.local || _apodo(t) === _apodo(d.local)) return 'l';
    if (t === d.visita || _apodo(t) === _apodo(d.visita)) return 'v';
    return null;
  };
  // 21-dic (Andrés): ¿hay sharps? el lado con mucho más % de dinero que de boletos (12 puntos o más), en ganador y hándicap
  // (lado l/v) y en el total (o/u); «contra» = la línea se movió hacia ese lado aunque el público va con el otro
  const sharpDK = (d, total = false) => {
    // 21-dic (2.ª versión, casi todos salían marcados): solo hándicap y total (en el ganador el favorito siempre junta
    // más dinero por boleto porque paga poco); sin repartos extremos (0-3 % o 97-100 %: poco volumen todavía); y la
    // firma clásica: la mayoría del dinero (50 % o más) con la minoría de los boletos (menos de 50 %), 20 puntos o más
    let mejor = null;
    const k = total ? 'total' : 'spread';
    const fs = (d.mercados || {})[k] || [];
    if (fs.length !== 2 || fs.some((f) => [f[2], f[3]].some((v) => v <= 3 || v >= 97))) return null;
    for (const f of fs) {
      const dif = f[2] - f[3];
      const lado = k === 'total' ? (/^Over/.test(f[0]) ? 'o' : 'u') : ladoDK(d, f[0]);
      if (dif >= 20 && f[2] >= 50 && f[3] < 50 && lado && (!mejor || dif > mejor.dif)) mejor = { lado, mer: k, sel: f[0], din: f[2], bol: f[3], dif };
    }
    return mejor;
  };
  // los dos lados de un mercado. En fútbol DraftKings da varias líneas a la vez (−0.5, −0.25…) y el 100 % es la suma de todas:
  // se suman por equipo. Devuelve [[etiqueta, dinero, boletos, lado], …] con el local (o el Más) primero
  const paresDK = (d, k) => {
    const fs = (d.mercados || {})[k] || [], lado = (f) => (k === 'total' ? (/^Over/.test(f[0]) ? 'l' : 'v') : ladoDK(d, f[0]));
    if (fs.length === 2) { const xs = fs.map((f) => [selDK(f[0]), f[2], f[3], lado(f)]); return xs[0][3] === 'v' ? xs.reverse() : xs; }
    const suma = (i) => fs.reduce((a, f) => a + f[i], 0);
    if (fs.length < 3) return null;
    if (Math.abs(suma(2) - 100) > 4 || Math.abs(suma(3) - 100) > 4) {   // la NHL trae dos mercados de ganador: vale el primero
      const xs = fs.slice(0, 2); return Math.abs(xs[0][2] + xs[1][2] - 100) <= 2 ? paresDK({ ...d, mercados: { [k]: xs } }, k) : null;
    }
    const de = (l) => fs.filter((f) => lado(f) === l), t = (l, i) => de(l).reduce((a, f) => a + f[i], 0);
    if (!de('l').length || !de('v').length) return null;
    const nom = (l) => (k === 'total' ? (l === 'l' ? 'Más' : 'Menos') : String(de(l)[0][0]).replace(/\s[+\-−]?[\d.]+$/, ''));
    return ['l', 'v'].map((l) => [nom(l), t(l, 2), t(l, 3), l]);
  };
  const MER_DK = { ml: 'ganador', spread: 'hándicap', total: 'total' };
  const selDK = (t) => String(t).replace(/^Over /, 'Más de ').replace(/^Under /, 'Menos de ');
  // 24-dic (Andrés): arriba de Mercado, un recomendado según los boletos, el dinero y el movimiento de la línea (dinero.py)
  const recBD = (r) => (r && r.g + r.p ? `${r.g}-${r.p}` : '');
  // 26-dic (Andrés: «no entiendo mucho»): lo que dice el mercado, en tres frases. Igual que en el reloj (reloj_juego.py, claro)
  const bloqueClaro = (g, j) => {
    const d = DKS && DKS.juegos ? DKS.juegos[g.id] : null, r = (DIN && DIN.rec ? DIN.rec[g.id] : null) || {}, F = [];
    const pc = (x) => `${Math.round(x * 100)} %`, nom = { l: g.local, v: g.visita, e: 'el empate' };
    if (j && j.p) {
      const k = j.hacia, a = k && (j.p0 || {})[k], b = k && j.p[k];
      if (k && j.dp >= 0.015 && a != null && b != null) F.push(['Cuota', ['Se movió hacia ', nom[k], `: abrió en ${pc(a)} y ${new Date(j.inicio) <= new Date() ? 'cerró' : 'va'} en ${pc(b)}.`]]);
      else F.push(['Cuota', [j.p0 || j.apertura_propia ? 'Casi no se ha movido desde que abrió.' : 'No hay apertura para comparar.']]);
    }
    if (d && d.mercados && Object.keys(d.mercados).length) {
      let t = null;
      for (const k of ['ml', 'spread']) {
        const fs = paresDK(d, k);
        if (t || !fs || fs.some((f) => f[1] >= 97 || f[2] >= 97)) continue;
        const x = fs[1][1] > fs[0][1] ? fs[1] : fs[0], q = x[0];
        t = x[1] < 55 && x[2] >= 45 && x[2] <= 55 ? ['Muy repartido entre los dos.']
          : x[2] >= 50 ? ['La mayoría va con ', q, `: ${x[1]} % del dinero y ${x[2]} % de los boletos.`]
            : ['Hay más dinero con ', q, ` (${x[1]} %), pero solo ${x[2]} % de los boletos: ahí apuestan más fuerte.`];
      }
      F.push(['Público', t || ['Todavía hay muy pocas apuestas.']]);
      F.push(['Señal', r.si ? ['Sí, hacia ', r.si[0].apuesta, ' (en prueba).'] : !t ? ['Todavía no se puede leer.'] : r.no ? [`No. El dinero va con ${r.no.apuesta}, pero la línea no lo sigue.`] : ['Ninguna en este juego.']]);
    }
    else if (F.length && g.tres && !/· Premier League$|^(Champions|Europa) League$/.test(g.liga)) F.push(['Público', ['DraftKings no publica el reparto de esta liga.']]);
    if (!F.length) return null;
    const s = el('section', 'an-bloque mer-claro'); s.append(el('h4', '', 'En pocas palabras'));
    for (const [n, x] of F) { const p = el('p'); p.append(el('small', '', n)); x.forEach((t, i) => p.append(i === 1 ? el('b', '', t) : document.createTextNode(t))); s.append(p); }
    return s;
  };
  const bloqueRecDinero = (g) => {
    const d = DKS && DKS.juegos ? DKS.juegos[g.id] : null, r = DIN && DIN.rec ? DIN.rec[g.id] : null;
    if (!DIN || (!d && !r)) return null;
    const s = el('section', 'din-rec' + (r && r.si ? '' : ' no'));
    if (!r || !r.si) return null;   // sin recomendado, lo dice «En pocas palabras»
    s.append(el('span', 'din-n', r.si.length > 1 ? 'Recomendados por el dinero' : 'Recomendado por el dinero'));
    for (const x of r.si) {
      const b = el('div', 'din-x');
      const t = el('b', 'din-t'); t.append(conSello(g, x.apuesta, x.lado)); b.append(t);
      b.append(el('p', 'din-d', `${x.din} % del dinero con ${x.bol} % de los boletos · la línea pasó de ${x.de} a ${x.a}`));
      if (g.tb) b.append(lineaTB(tbDe(g, { m: x.m, lado: x.lado, linea: x.linea })));
      s.append(b);
    }
    const R = DIN.resumen || {}, v = recBD(R.vivo && R.vivo.todo), m = recBD(R.medida && R.medida.todo);
    s.append(el('p', 'din-r', `En prueba: ${v ? `${v} (${F.u(R.vivo.todo.u)} u) desde el 24-dic` : 'se cuenta desde el 24-dic'}${m ? ` · ${m} al medir la regla (21 al 23-dic)` : ''}`));
    return s;
  };
  const bloqueDinero = (g) => {
    const d = DKS && DKS.juegos ? DKS.juegos[g.id] : null;
    if (!d || !d.mercados) return null;
    const s = el('section', 'an-bloque dk-sec');
    s.append(el('h4', '', '¿Dónde está el dinero? · DraftKings'));
    // 24-dic: lo que ya dice el recomendado de arriba no se repite aquí
    const rd = DIN && DIN.rec ? DIN.rec[g.id] || {} : {}, dichos = new Set([...(rd.si || []), ...(rd.no && !rd.si ? [rd.no] : [])].map((x) => x.m));
    const shs = [sharpDK(d), sharpDK(d, true)].filter((x) => x && !dichos.has(x.mer === 'total' ? 'tot' : 'hcp'));
    const caja = el('div', 'dk-sharp');
    caja.append(el('b', '', '🔎 Dinero fuerte (posibles sharps)'));
    for (const x of shs) caja.append(el('p', '', `${MER_DK[x.mer][0].toUpperCase() + MER_DK[x.mer].slice(1)}: ${selDK(x.sel)} — ${x.din} % del dinero con solo ${x.bol} % de los boletos (+${x.dif} puntos).`));
    if (shs.length) s.append(caja);
    const NOMS = { ml: 'Ganador', spread: 'Hándicap', total: 'Total' };
    const tr = selDK, lecturas = [], poco = [];
    // 1. cómo se reparte el 100 % de los boletos y del dinero en cada mercado
    for (const k of ['ml', 'spread', 'total']) {
      const ps = paresDK(d, k);
      if (!ps) continue;
      const [a, b] = ps, caja2 = el('div', 'dk-rep'), cab = el('div', 'dk-rep-cab');
      const quien = (x) => { const e = k === 'total' ? null : escudoEq(x[3] === 'l' ? g.local : g.visita), w = el('span', 'con-esc'); if (e) { e.className = 'mini-esc'; w.append(e); } w.append(document.createTextNode(x[0])); return w; };
      caja2.append(el('div', 'dk-mer', NOMS[k])); cab.append(quien(a), quien(b)); caja2.append(cab);
      for (const [n, i] of [['Dinero', 1], ['Boletos', 2]]) {
        const fila = el('div', 'dk-res-fila'), barra = el('div', 'dk-res-barra');
        for (const [x, cls] of [[a, 'izq'], [b, 'der']]) {
          const seg = el('div', 'dk-seg ' + cls);
          seg.style.background = k === 'total' ? (cls === 'izq' ? C_MAS : C_MENOS) : cls === 'izq' ? C_LOC : C_VIS;
          seg.style.flex = String(Math.max(x[i], 0.0001));
          if (x[i] >= 14) seg.textContent = `${x[i]} %`;
          seg.title = `${x[0]}: ${x[i]} %`;
          barra.append(seg);
        }
        fila.append(el('span', 'dk-n', n), barra);
        caja2.append(fila);
      }
      s.append(caja2);
      // lectura: el lado con mucho más % de dinero que de boletos
      if (ps.some((f) => [f[1], f[2]].some((v) => v <= 3 || v >= 97))) { poco.push(NOMS[k].toLowerCase()); continue; }
      const sh = k === 'ml' ? null : sharpDK(d, k === 'total'), top = b[2] > a[2] ? b : a;
      if (sh) { const otro = d.mercados[k].find((f) => f[0] !== sh.sel); lecturas.push(`${NOMS[k]}: el dinero fuerte va con ${tr(sh.sel)} (${sh.din} % del dinero con ${sh.bol} % de los boletos); el público, con ${tr(otro[0])} (${otro[3]} % de los boletos).`); }
      else if (top[2] >= 70) lecturas.push(`${NOMS[k]}: casi todos van con ${top[0]} (${top[2]} % de los boletos y ${top[1]} % del dinero).`);
    }
    if (poco.length) lecturas.push(`Todavía hay pocas apuestas en ${poco.join(', ').replace(/, ([^,]+)$/, ' y $1')}: no se lee como señal.`);
    // la línea se movió en contra de lo que apuesta la mayoría (suele indicar apuestas fuertes del otro lado)
    for (const seg of String(d.mov_linea || '').split(' · ')) {
      let m = seg.match(/^Total ([\d.]+) → ([\d.]+)$/);
      const tot = d.mercados.total || [];
      if (m && tot.length === 2) {
        const baja = +m[2] < +m[1], mas = tot.find((x) => /^Over/.test(x[0]));
        if (mas && +m[2] !== +m[1] && (baja ? mas[3] >= 60 : mas[3] <= 40))
          lecturas.push(`Total: la línea ${baja ? 'bajó' : 'subió'} de ${m[1]} a ${m[2]} aunque ${baja ? mas[3] : 100 - mas[3]} % de los boletos va al ${baja ? 'Más' : 'Menos'}: se movió en contra del público (suele ser dinero fuerte al ${baja ? 'Menos' : 'Más'}).`);
      }
      m = seg.match(/^Ganador (.+) ([+−-]?\d+) → ([+−-]?\d+)$/);
      const ml = d.mercados.ml || [];
      if (m && ml.length === 2) {
        const num = (t) => +String(t).replace('−', '-');
        const dec = (a) => (a > 0 ? 1 + a / 100 : 1 + 100 / -a);
        const lado = ml.find((x) => x[0] === m[1]);
        if (lado && dec(num(m[3])) < dec(num(m[2])) - 0.03 && lado[3] <= 40)
          lecturas.push(`Ganador: ${m[1]} pasó de ${m[2]} a ${m[3]} (más favorito) aunque solo tiene ${lado[3]} % de los boletos: se movió en contra del público.`);
      }
    }
    if (lecturas.length) { const ul = el('ul', 'dk-lect'); for (const t of lecturas) ul.append(el('li', '', t)); s.append(ul); }
    // 2. cada línea con su cuota, plegado (en fútbol son unas veinte)
    const det = el('details', 'dk-det'), cuantas = ['ml', 'spread', 'total'].reduce((n, k) => n + (d.mercados[k] || []).length, 0);
    det.append(el('summary', '', `Línea por línea, con su cuota (${cuantas})`));
    for (const k of ['ml', 'spread', 'total']) {
      const filas = d.mercados[k] || [];
      if (!filas.length) continue;
      const t = el('table', 'dk-t'), h = el('tr'); for (const [x, c] of [[NOMS[k], ''], ['Cuota', 'n'], ['Boletos', 'n'], ['Dinero', 'n']]) h.append(el('th', c, x)); t.append(h);
      for (const [sel, am, din, bol] of filas) {
        const lado = ladoDK(d, sel), q = el('td'), esc = k !== 'total' && lado ? escudoEq(lado === 'l' ? g.local : g.visita) : null, w = el('span', 'con-esc');
        if (esc) { esc.className = 'mini-esc'; w.append(esc); } w.append(document.createTextNode(tr(sel))); q.append(w);
        const f = el('tr', din || bol ? '' : 'cero'); f.append(q, el('td', 'n', F.am(am)), el('td', 'n', bol + ' %'), el('td', 'n', din + ' %')); t.append(f);
      }
      det.append(t);
    }
    if (cuantas) s.append(det);
    if (d.mov_linea) s.append(el('p', 'nota', 'Línea en DraftKings: ' + d.mov_linea));
    if (d.mov_reparto) s.append(el('p', 'nota', 'Reparto: ' + d.mov_reparto));
    return s;
  };
  // 26-dic: fútbol. La probabilidad que da cada mercado, en una tabla: Pinnacle al abrir y ahora, las demás casas, Betfair, Kalshi,
  // Polymarket y TriunfoBet (sin su margen). Igual en el reloj (reloj_juego.py, fuentes)
  const fuentesMer = (g) => {
    const pr = movimientoDe(g.local, g.visita), ks = pr ? [g.local, 'Draw', g.visita] : [], F = [];
    const lado = (k) => pr.lados.find((x) => x.clave === k) || {}, tres = (n, xs, cl) => { if (xs.length === 3 && xs.every((x) => x != null)) F.push([n, xs, cl]); };
    if (pr) {
      tres('Pinnacle, al abrir', ks.map((k) => lado(k).p_apertura), 'antes');
      tres('Pinnacle, ahora', ks.map((k) => lado(k).p), 'pin');
      const c = (pr.cons || {}).ml, n = lado(g.local).casas;
      if (c) tres(n ? `Promedio de ${n} casas` : 'Promedio de casas', ks.map((k) => c[k]));
      if (pr.bf) tres('Betfair', ks.map((k) => pr.bf[k]));
    }
    if (g.kalshi && g.kalshi.p) tres('Kalshi', g.kalshi.p);
    if (g.poly && g.poly.p) tres('Polymarket', g.poly.p);
    const tb = ['l', 'e', 'v'].map((k) => (((g.tb || {}).op || []).find((o) => o.m === 'ml' && o.lado === k) || {}).cuota);
    if (tb.every(Boolean)) { const s = tb.reduce((a, c) => a + 1 / c, 0); tres('TriunfoBet', tb.map((c) => 1 / c / s)); }
    return { F, tot: pr && pr.tot };
  };
  const bloqueFuentesMer = (g) => {
    if (!g.tres) return null;
    const { F, tot } = fuentesMer(g);
    if (F.length < 2) return null;
    const s = el('section', 'an-bloque an-ks'), t = el('table', 'pj-tabla an-ks-t mer-f'), th = el('tr');
    s.append(el('h4', '', 'Qué probabilidad da cada mercado'));
    for (const n of ['', nomCorto(g, g.local), 'Empate', nomCorto(g, g.visita)]) th.append(el('th', n ? 'n' : '', n));
    t.append(th);
    const pin = (F.find((f) => f[2] === 'pin') || [])[1];
    for (const [n, ps, cl] of F) {
      const tr = el('tr', cl || ''); tr.append(el('td', '', n));
      ps.forEach((p, i) => { const d = pin && !cl ? p - pin[i] : 0; tr.append(el('td', 'n' + (d >= 0.03 ? ' pos' : d <= -0.03 ? ' neg' : ''), pct0(p))); });
      t.append(tr);
    }
    s.append(t);
    if (tot && tot.p_over != null) s.append(el('p', 'nota', `Total ${tot.linea} en Pinnacle: Más ${pct0(tot.p_over)}, Menos ${pct0(1 - tot.p_over)}`));
    const v = [g.kalshi && g.kalshi.p && g.kalshi.vol ? `Kalshi ${miles(g.kalshi.vol)} contratos` : '', g.poly && g.poly.p && g.poly.vol ? `Polymarket ${usd(g.poly.vol)}` : ''].filter(Boolean);
    if (v.length) s.append(el('p', 'nota', `Negociado: ${v.join(' y ')}`));
    return s;
  };
  // sin DraftKings en ESPN (algunas ligas), el movimiento sale de Pinnacle
  const mercadoPin = (g) => {
    const pr = g.tres ? movimientoDe(g.local, g.visita) : null;
    if (!pr) return null;
    const p = {}, p0 = {};
    for (const [k, n] of [['l', g.local], ['e', 'Draw'], ['v', g.visita]]) { const x = pr.lados.find((q) => q.clave === n); if (!x || x.p == null) return null; p[k] = x.p; if (x.p_apertura != null) p0[k] = x.p_apertura; }
    const hay = Object.keys(p0).length === 3, hacia = hay ? Object.keys(p).reduce((a, b) => (p[b] - p0[b] > p[a] - p0[a] ? b : a)) : null;
    return { p, p0: hay ? p0 : null, hacia, dp: hay ? p[hacia] - p0[hacia] : 0, casa: 'Pinnacle', inicio: pr.inicio, tot: (pr.tot || {}).linea, po: (pr.tot || {}).p_over, n_local: g.local, n_visita: g.visita };
  };
  const bloqueOtrosMercados = (g) => {
    const m = g.mk_extra;
    if (!m) return null;
    const grupos = [['dc', 'Doble oportunidad'], ['btts', 'Ambos anotan'], ['corners', 'Córners'], ['tarjetas', 'Tarjetas'],
      ['tt', 'Total por equipo'], ['h1tot', 'Total 1.ª mitad'], ['h1hcp', 'Hándicap 1.ª mitad'], ['p1tot', 'Total 1.er periodo'], ['p1ml', 'Ganador 1.er periodo']]
      .filter(([k]) => (m[k] || []).length);
    if (!grupos.length) return null;
    const sec = el('section', 'an-forma an-otros'), ya = yaEmpezoG(g), X = (!ya && TBX && TBX.juegos ? TBX.juegos[g.id] : null) || null;
    sec.append(el('h4', '', ya ? 'Otros mercados, antes del juego' : 'Otros mercados'));
    const deTB = (f) => { const l = f.eq === g.local ? 'l' : 'v', n = (x) => String(+x); return X && X.m[['p1tot', 'h1tot'].includes(f.k) ? `${f.k}|${f.lado}|${n(f.linea)}` : f.k === 'h1hcp' ? `${f.k}|${l}|${n(f.punto)}` : `${f.k}|${l}|`]; };
    const fresco = X && m.t && Math.abs(new Date(X.t) - new Date(m.t)) <= 60 * 60e3;   // el valor en TriunfoBet, solo si los dos precios son de la misma hora
    const am = (d) => (d == null ? '—' : d >= 2 ? `+${Math.round((d - 1) * 100)}` : `-${Math.round(100 / (d - 1))}`);
    for (const [k, nom] of grupos) {
      const t = el('table', 'pj-tabla an-estad-t');
      const th = el('tr');
      for (const [h, cl] of [[nom, ''], ['Prob.', 'n'], ['Justa', 'n'], ['Mejor', 'n'], ['Valor', 'n']]) th.append(el('th', cl, h));
      const thead = el('thead'); thead.append(th); t.append(thead);
      const tb = el('tbody');
      for (const f of m[k]) {
        const tr = el('tr', !ya && f.ev != null && f.ev >= 0.03 ? 'an-valor-si' : '');
        const tdM = el('td', 'n', f.mejor ? am(f.mejor) : '—');
        if (f.mejor) tdM.append(el('small', 'an-casa', String(f.casa || '').replace(/\.ag$/, '')));
        const sel = String(f.sel).replace(/ \((1\.er periodo|1\.ª mitad)\)$/, ''), tdS = el('td', '');
        const deEq = sel.startsWith(g.local) ? 'l' : sel.startsWith(g.visita) ? 'v' : null; tdS.append(deEq ? conSello(g, sel, deEq) : sel);
        { const c = deTB(f); if (c) { const e = f.p * c - 1; tdS.append(el('small', 'an-tbx' + (fresco && e >= 0.03 ? ' pos' : ''), `TriunfoBet ${am(c)}${fresco ? ` (${F.pcts(e).replace(/\s%/, '\u00a0%')})` : ''}`)); } }
        tr.append(tdS, el('td', 'n', pct0(f.p)), el('td', 'n', am(f.justa)), tdM,
          el('td', 'n ' + (ya || f.ev == null ? '' : f.ev >= 0.03 ? 'pos' : f.ev < 0 ? 'neg' : ''), f.ev == null ? '—' : F.pcts(f.ev)));
        tb.append(tr);
      }
      t.append(tb);
      sec.append(t);
    }
    if (m.t) sec.append(el('p', 'nota', `Precios de las ${h12(m.t.slice(11, 16))}${X ? `; TriunfoBet, de las ${h12(X.t.slice(11, 16))}` : ''}. ${ya ? 'El juego ya empezó.' : 'En prueba: se miden, todavía no son pick.'}`));
    return sec;
  };
  // TriunfoBet (18-dic): la cuota de cada mercado en la casa donde apuesta el usuario y su valor contra el precio justo
  const amTB = (d) => (d == null ? '—' : d >= 2 ? `+${Math.round((d - 1) * 100)}` : `-${Math.round(100 / (d - 1))}`);
  const valorTB = (o) => (o.ev == null ? '—' : o.viejo ? 'por confirmar' : `${['≥', '≤', '≈'].includes(o.cmp) ? o.cmp + ' ' : ''}${F.pcts(o.ev)}`);
  const tbSirve = (o) => !o.viejo && o.ev != null && o.ev >= 0.03 && o.cmp !== '≤';
  // 19-dic (Andrés): TriunfoBet es la casa principal; un pick se juega si la mejor cuota es la suya o si allá da 3 % o más
  const jugableTB = (casa, o, yaTB) => casa === 'TriunfoBet' || !!(o && (yaTB || (o.conf !== false && !o.viejo)) && o.cmp === '=' && o.misma_linea !== false && o.ev != null && o.ev >= 0.03);
  const marcaRef = (c, jug) => {
    if (jug) return;
    c.classList.add('pk-ref');
    c.prepend(el('p', 'pk-ref-t', 'Solo referencia: en TriunfoBet no tiene valor'));
  };
  const tbDe = (g, meta) => {   // la opción de TriunfoBet de una apuesta (mismo mercado y lado; línea más cercana)
    if (!g || !g.tb || !meta) return null;
    const m = meta.m === '1x2' ? 'ml' : meta.m;
    const xs = g.tb.op.filter((o) => o.m === m && o.lado === meta.lado);
    if (!xs.length) return null;
    if (meta.linea != null) xs.sort((a, b) => Math.abs((a.linea || 0) - meta.linea) - Math.abs((b.linea || 0) - meta.linea));
    const o = xs[0];
    return { ...o, misma_linea: meta.linea == null || o.linea == null || Math.abs(o.linea - meta.linea) < 1e-9 };
  };
  // icono de TriunfoBet (el que publica su página, guardado en datos/triunfobet.png)
  const logoTB = () => { const i = el('img', 'logo-tb'); i.src = 'datos/triunfobet.png'; i.alt = ''; i.width = 20; i.height = 20; i.addEventListener('error', () => i.remove()); return i; };
  // una apuesta con el escudo de su equipo delante; el total lleva flecha (más / menos) y el empate un «=»
  const conSello = (g, txt, lado) => {
    const w = el('span', 'con-esc ap-sello');
    const l = String(lado || '');
    for (const [k, eq] of [['l', g.local], ['v', g.visita]]) if (l.includes(k)) { const e = escudoEq(eq); if (e) { e.className = 'mini-esc'; w.append(e); } }
    if (l === 'o' || l === 'u' || l === 'e') w.append(el('i', 'sello ' + l, l === 'o' ? '↑' : l === 'u' ? '↓' : '='));
    w.append(el('span', '', txt));
    return w;
  };
  const lineaTB = (tb) => {   // «TriunfoBet: -110 (1.91) · +4,2 %» para las tarjetas de pick
    if (!tb || !tb.cuota) return el('p', 'pk-tb no', 'TriunfoBet: no la ofrece ahora');
    const p = el('p', 'pk-tb ' + (tbSirve(tb) ? 'pos' : tb.ev != null && tb.ev < 0 ? 'neg' : ''));
    p.append(logoTB(), el('b', '', 'TriunfoBet: '), document.createTextNode(`${tb.misma_linea === false ? tb.apuesta + ' a ' : ''}${amTB(tb.cuota)} (${tb.cuota.toFixed(2)})${tb.viejo ? ' · por confirmar: el precio de Pinnacle es de antes' : tb.ev != null ? ' · valor ' + valorTB(tb) : ''}`));
    return p;
  };
  // 19-dic: nombre corto de cada fila de «¿Quién gana?» y qué es (los nombres largos se cortaban en el teléfono)
  const FILA_QUIEN = {
    Mercado: ['Mercado', 'las cuotas sin margen (las de Pinnacle cuando las publica)'],
    'Mercado (Pinnacle)': ['Mercado', 'las cuotas de Pinnacle sin margen'],
    'Mercado (DraftKings)': ['DraftKings', 'las cuotas de DraftKings sin margen (en las supercopas no hay precio de Pinnacle)'],
    'Mercado (TriunfoBet)': ['TriunfoBet', 'las cuotas de TriunfoBet sin margen (el béisbol de invierno no tiene Pinnacle)'],
    'Mercado (≈ por hándicap)': ['Mercado ≈', 'estimado desde el hándicap de Pinnacle, que no publica ganador en una paliza anunciada'],
    'Motor 1 (ratings)': ['Ratings', 'motor 1: fuerza de cada equipo por EPA por jugada, puntos y mariscal'],
    'Motor 2 (series)': ['Series', 'motor 2: simula el juego serie por serie, 100.000 veces'],
    'Motor (Poisson)': ['Motor', 'goles esperados de cada equipo según su liga (Poisson)'],
    'Motor NCAAB': ['Motor', 'eficiencia por posesión de cada equipo, ajustada por rival, y simulación del juego'],
    'Motor NHL': ['Motor', 'goles de Poisson de cada equipo, con prórroga y shootout'],
    'Motor NCAAF': ['Motor', 'ataque y defensa de cada equipo por puntos, y simulación del juego'],
    'Motor NBA': ['Motor', 'el motor de simulación de la NBA, con su margen propio'],
    'Motor LVBP': ['Motor', 'nivel de cada bateador y lanzador (invierno y verano), con los abridores publicados y la alineación oficial (mientras no salgan, es provisional)'],
    'Motor LIDOM': ['Motor', 'nivel de cada bateador y lanzador (invierno y verano), con los abridores publicados y la alineación oficial (mientras no salgan, es provisional)'],
    'Motor LMP': ['Motor', 'nivel de cada bateador y lanzador (invierno y verano), con los abridores publicados y la alineación oficial (mientras no salgan, es provisional)'],
    Temporada: ['Temporada', 'ventaja de casa y carreras de la temporada, mientras salen los abridores y corre el motor'],
    'Elo de CFBD': ['Elo CFBD', 'rating Elo de CollegeFootballData'],
    FINAL: ['FINAL', 'la que vale para el valor: la del mercado cuando hay; si no, la del motor'],
  };
  // Kalshi (19-dic): cuánto dinero se movió en el juego y qué probabilidad le da esa gente, al lado de Pinnacle
  const miles = (n) => (n >= 1e6 ? `${(n / 1e6).toFixed(1).replace('.', ',')} M` : n >= 1e4 ? `${Math.round(n / 1e3)} mil`
    : n >= 1e3 ? `${(n / 1e3).toFixed(1).replace('.', ',')} mil` : String(Math.round(n)));
  const KS_MIN = 1000;   // con menos contratos negociados el precio de Kalshi todavía no dice mucho

  // 21-dic: descanso y calendario (NBA, NHL, NFL): días desde el último juego, dos días seguidos, juegos en la semana
  const _nqd = (t) => sinAcento(String(t || '')).toLowerCase().replace(/[.']/g, '').replace(/\s+/g, ' ').trim();
  const descansoDe = (dep, eq) => {
    if (!DSC || !DSC.equipos) return null;
    const k = `${dep}|${eq}`;
    if (DSC.equipos[k]) return DSC.equipos[k];
    const n = _nqd(eq);
    const hit = Object.keys(DSC.equipos).find((x) => x.startsWith(dep + '|') && _nqd(x.slice(dep.length + 1)) === n);
    return hit ? DSC.equipos[hit] : null;
  };
  const bloqueDescanso = (g) => {
    const dep = String(g.id || '').split('|')[0];
    if (!['NBA', 'NHL', 'NFL'].includes(dep)) return null;
    const L = descansoDe(dep, g.local), V = descansoDe(dep, g.visita);
    if (!L && !V) return null;
    const s = el('section', 'an-bloque an-desc');
    s.append(el('h4', '', 'Descanso y calendario'));
    const t = el('div', 'an-desc-grid');
    const col = (eq, r) => {
      const c = el('div', 'an-desc-eq');
      const cab = el('div', 'an-desc-cab');
      const e = escudoEq(eq); if (e) { e.className = 'dk-logo'; cab.append(e); }
      cab.append(el('b', '', eq));
      c.append(cab);
      if (!r) { c.append(el('p', 'nota', 'Sin dato')); return c; }
      c.append(el('p', r.seguidos ? 'an-desc-mal' : '', r.seguidos ? 'Segundo de dos días seguidos (sin descanso)' : `${r.dias - 1} día${r.dias - 1 === 1 ? '' : 's'} de descanso`));
      if (r.en_4 >= 3) c.append(el('p', 'an-desc-mal', `${r.en_4} juegos en 4 noches`));
      if (r.en_7 != null) c.append(el('p', '', `${r.en_7} juegos en los últimos 7 días`));
      c.append(el('p', 'nota', `Último juego: ${r.ultimo_visita ? 'de visitante' : 'en casa'}${r.ultimo_visita && !r.proximo_casa ? ' (sigue de gira)' : r.ultimo_visita && r.proximo_casa ? ' (vuelve a casa)' : ''}`));
      return c;
    };
    t.append(col(g.local, L), col(g.visita, V));
    s.append(t);
    // lectura
    const lec = [];
    if (L && V && dep !== 'NFL') {
      if (L.seguidos && !V.seguidos) lec.push(`${g.local} juega su segundo día seguido y ${g.visita} viene con ${V.dias - 1} día${V.dias - 1 === 1 ? '' : 's'} de descanso.`);
      if (V.seguidos && !L.seguidos) lec.push(`${g.visita} juega su segundo día seguido y ${g.local} viene con ${L.dias - 1} día${L.dias - 1 === 1 ? '' : 's'} de descanso.`);
    }
    if (L && V && dep !== 'NFL' && !lec.length) {
      if (L.en_4 >= 3 && !(V.en_4 >= 3)) lec.push(`${g.local} juega su tercer partido en 4 noches; ${g.visita} viene más descansado.`);
      if (V.en_4 >= 3 && !(L.en_4 >= 3)) lec.push(`${g.visita} juega su tercer partido en 4 noches; ${g.local} viene más descansado.`);
    }
    if (L && V && dep === 'NFL' && Math.abs(L.dias - V.dias) >= 3) { const [a, b] = L.dias > V.dias ? [g.local, g.visita] : [g.visita, g.local]; lec.push(`${a} llega con ${Math.max(L.dias, V.dias) - 1} días de descanso y ${b} con ${Math.min(L.dias, V.dias) - 1}.`); }
    for (const x of lec) s.append(el('p', 'an-desc-lect', x));
    return s;
  };
  const PM_MIN = 5000;   // 21-dic: con menos de US$5.000 negociados el precio de Polymarket todavía no dice mucho
  const usd = (x) => 'US$' + miles(x);

  // 21-dic: árbitros de la NBA (official.nba.com) con su historial de la temporada (ESPN + línea de DraftKings)
  const bloqueArbitros = (g) => {
    if (!/^NBA\|/.test(g.id || '') || !EXX || !EXX.arbitros) return null;
    const k = `NBA|${g.local}|${g.visita}`;
    let r = EXX.arbitros[k];
    if (!r) { const n = _nqd(g.local), m = _nqd(g.visita); r = Object.values(EXX.arbitros).find((x) => _nqd(x.local) === n && _nqd(x.visita) === m); }
    if (!r || !(r.cuadrilla || []).length) return null;
    const L = EXX.liga_arb || {};
    const s = el('section', 'an-bloque an-arb');
    s.append(el('h4', '', 'Árbitros'));
    const t = el('table', 'pj-tabla an-arb-t');
    const th = el('tr', '');
    for (const [h, cl] of [['', ''], ['Juegos', 'n'], ['Over', 'n'], ['vs línea', 'n']]) th.append(el('th', cl, h));
    t.append(th);
    const fmt = (x) => (x == null ? '—' : (x > 0 ? '+' : '') + Number(x).toFixed(1).replace('.', ','));
    const fila = (nom, sub, x, cl) => {
      const tr = el('tr', cl || '');
      const td = el('td', ''); td.append(el('b', '', nom)); if (sub) td.append(el('span', 'nota', ' ' + sub));
      const ov = x.over != null ? pct0(x.over) : '—';
      const cO = x.over != null && x.n >= 10 && Math.abs(x.over - 0.5) >= 0.1 ? (x.over > 0.5 ? ' pos' : ' neg') : '';
      const cD = x.dif != null && x.n >= 10 && Math.abs(x.dif) >= 4 ? (x.dif > 0 ? ' pos' : ' neg') : '';
      tr.append(td, el('td', 'n', String(x.n || 0)), el('td', 'n' + cO, ov), el('td', 'n' + cD, fmt(x.dif)));
      t.append(tr);
    };
    for (const c of r.cuadrilla) fila(c.nombre, c.rol === 'Jefe de cuadrilla' ? '(jefe)' : c.rol === 'Suplente' ? '(suplente)' : '', c);
    if (r.juntos && r.juntos.n) fila('Los tres juntos', '', r.juntos, 'an-arb-tot');
    if (L.n) fila('Liga', '', L, 'tenue');
    s.append(t);
    const J = r.juntos || {};
    if (J.n >= 30 && J.dif != null && Math.abs(J.dif) >= 4) {
      s.append(el('p', 'an-desc-lect', J.dif > 0
        ? `Con estos árbitros los juegos han terminado ${fmt(J.dif)} puntos sobre la línea en promedio (${pct0(J.over)} pasaron el total). Tendencia hacia el Over.`
        : `Con estos árbitros los juegos han terminado ${fmt(J.dif)} puntos bajo la línea en promedio (${pct0(J.over)} pasaron el total). Tendencia hacia el Under.`));
    }
    return s;
  };
  const bloqueKalshi = (g) => {
    const k = g.kalshi && g.kalshi.p ? g.kalshi : null;
    const pm = g.poly && g.poly.p ? g.poly : null;
    if (!k && !pm) return null;
    const sec = el('section', 'an-bloque an-ks');
    sec.append(el('h4', '', k && pm ? 'Kalshi y Polymarket' : k ? 'Dinero en Kalshi' : 'Dinero en Polymarket'));
    const pin = (g.fuentes || []).find((f) => f.n.startsWith('Mercado') && (esBei(g.deporte) || f.n !== 'Mercado (TriunfoBet)') && f.n !== 'Mercado (≈ por hándicap)');
    const pp = pin ? (pin.p.length === 3 ? pin.p : [pin.p[0], 1 - pin.p[0]]) : null;
    const n3 = (k || pm).p.length === 3;
    const nombres = n3 ? [g.local, 'Empate', g.visita] : [g.local, g.visita];
    const t = el('table', 'pj-tabla an-ks-t');
    const th = el('tr', '');
    const cols = [['', '']];
    if (k) cols.push(['Kalshi', 'n']);
    if (pm) cols.push(['Polymarket', 'n']);
    cols.push([esBei(g.deporte) ? 'TriunfoBet' : g.sin_pinnacle ? 'DraftKings' : 'Pinnacle', 'n']);
    for (const [h, cl] of cols) th.append(el('th', cl, h));
    t.append(th);
    const celda = (p, i) => {
      if (p == null) return el('td', 'n tenue', '—');
      const dif = pp ? p - pp[i] : null;
      return el('td', 'n' + (dif != null && Math.abs(dif) >= 0.03 ? (dif > 0 ? ' pos' : ' neg') : ''), pct0(p));
    };
    nombres.forEach((nm, i) => {
      const tr = el('tr', '');
      const td = el('td', ''); td.append(nm === 'Empate' ? nm : conEscudo(nm)); tr.append(td);
      if (k) tr.append(celda(k.p.length === nombres.length ? k.p[i] : null, i));
      if (pm) tr.append(celda(pm.p.length === nombres.length ? pm.p[i] : null, i));
      tr.append(el('td', 'n tenue', pp ? pct0(pp[i]) : '—'));
      t.append(tr);
    });
    for (const [nom, kk] of [['Negociado', 'vol'], ['Últimas 24 h', 'vol24']]) {   // contratos en Kalshi, dólares en Polymarket
      const tr = el('tr', 'an-ks-vol');
      tr.append(el('td', '', nom));
      if (k) tr.append(el('td', 'n', miles(k[kk])));
      if (pm) tr.append(el('td', 'n', usd(pm[kk])));
      tr.append(el('td', 'n', ''));
      t.append(tr);
    }
    sec.append(t);
    // lectura: si los dos mercados de predicción coinciden en apartarse de Pinnacle hacia el mismo lado
    if (k && pm && pp && k.p.length === pm.p.length && k.vol >= KS_MIN && pm.vol >= PM_MIN) {
      nombres.forEach((nm, i) => {
        const a = k.p[i] - pp[i], b = pm.p[i] - pp[i];
        if (Math.abs(a) >= 0.03 && Math.abs(b) >= 0.03 && Math.sign(a) === Math.sign(b))
          sec.append(el('p', 'an-desc-lect', `Kalshi y Polymarket le dan ${a > 0 ? 'más' : 'menos'} a ${nm} que ${g.sin_pinnacle ? 'DraftKings' : 'Pinnacle'} (${pct0(k.p[i])} y ${pct0(pm.p[i])} contra ${pct0(pp[i])}).`));
      });
    }
    if (k && k.vol < KS_MIN) sec.append(el('p', 'nota', 'Kalshi: poco volumen'));
    if (pm && pm.vol < PM_MIN) sec.append(el('p', 'nota', 'Polymarket: poco volumen'));
    return sec;
  };
  // 19-dic: cuando la casa que más paga es TriunfoBet, la cuota de la tarjeta ya es la de allá
  const lineaTBpropia = (dep, tipo) => {
    const p = el('p', 'pk-tb pos');
    p.append(logoTB(), el('b', '', 'TriunfoBet: '), document.createTextNode(esBei(dep) ? 'esta cuota es la de TriunfoBet (valor contra el motor).' : tipo === 'mercado' ? 'esta cuota es la de TriunfoBet.' : 'esta cuota es la de TriunfoBet, la casa que más paga.'));
    return p;
  };
  const NOM_MK_TB = { ml: 'Ganador', dnb: 'Sin empate', dc: 'Doble oportunidad', hcp: 'Hándicap', tot: 'Total', ambos: 'Ambos marcan' };

  // LVBP: alineación oficial y abridores (19-dic, pedido de Andrés: ver cuando un equipo sale sin sus titulares)
  const _nq = (t) => sinAcento(String(t || '')).toLowerCase().replace(/\s+/g, ' ').trim();
  const bloqueAlineacion = (g) => {
    if (!LA || !esBei(g.deporte || (g.id || '').split('|')[0])) return null;
    const t0 = Date.parse(g.inicio);
    const r = g.mlb ? LA[g.mlb] : Object.values(LA).find((x) => _nq(x.local) === _nq(g.local) && _nq(x.visita) === _nq(g.visita)
      && Math.abs(Date.parse(x.inicio) - t0) < 8 * 3600e3);
    if (!r || (!r.alineacion && !r.sp_local)) return null;
    const s = el('section', 'an-bloque an-alin');
    s.append(el('h4', '', 'Alineación oficial'));
    if (r.sp_local) { const p = el('p', 'nota', 'Abridores: '); p.append(jf(el('span', '', r.sp_visita), g, 'v', r.sp_visita, null, 'P'), ` (${r.visita}) vs `, jf(el('span', '', r.sp_local), g, 'l', r.sp_local, null, 'P'), ` (${r.local})`); s.append(p); }
    const al = r.alineacion || {};
    for (const [lado, eq] of [['visita', r.visita], ['local', r.local]]) {
      const v = al[lado];
      if (!v) continue;
      const flojo = v.habituales != null && v.habituales <= 5;
      const p = el('p', flojo ? 'an-alin-alerta' : '', `${eq}: ${v.habituales != null ? v.habituales + ' de 9 titulares habituales' : 'alineación publicada'}`);
      s.append(p);
      if (flojo && (v.faltan || []).length) s.append(el('p', 'nota', 'No juegan: ' + v.faltan.join(', ') + '.'));
    }
    if (al.visto) s.append(el('p', 'nota', 'Visto a las ' + h12(al.visto.slice(11, 16))));
    return s;
  };
  // 24-dic (Andrés): alineaciones. Oficial si ya salió, esperada (formación) o probable (los que más arrancan)
  const aliDe = (g) => ((ALI && ALI.juegos) || {})[g.id] || null;
  const LADOS = [['l', 'local'], ['v', 'visita']];
  const EST_ALI = { oficial: 'Oficial', esperada: 'Esperada', probable: 'Probable' };
  const horaAli = (t) => new Date(t).toLocaleTimeString('es-VE', { hour: 'numeric', minute: '2-digit', timeZone: 'America/Caracas' }).replace(AMPM, '\u00a0$1m');
  const apeAli = (n) => { const w = String(n).replace(/\s(Jr\.?|Sr\.?|II|III|IV)$/, '').split(' '); return w.length > 1 ? w.slice(1).join(' ') : n; };
  const sinPartir = (t) => String(t).replace(/ (Jr\.?|Sr\.?|II|III|IV)(?=$|,)/g, '\u00a0$1');
  const filaCancha = (p, conF) => (/^(G|GK)$/.test(p) ? 0 : /^(RB|LB|CD|CB|D|[LR]WB)/.test(p) ? 1 : /^(DM|SW)/.test(p) ? 2 : /^AM/.test(p) || (conF && /^CF-[LR]$/.test(p)) ? 4 : /^(CM|LM|RM|M)/.test(p) ? 3 : 5);
  const ladoCancha = (p) => (/^(LB|LWB|LM|LF|LW)$/.test(p) ? -2 : /^(RB|RWB|RM|RF|RW)$/.test(p) ? 2 : /-L$|^LCF$/.test(p) ? -1 : /-R$|^RCF$/.test(p) ? 1 : 0);
  // 26-dic (Andrés: «¿no lo podemos poner así?»): la alineación en la cancha de cada deporte. Camiseta del color del equipo con su dorsal
  // (sin fotos: tienen derechos) y, debajo, un dato real: goles y asistencias, puntos o yardas por juego, promedio al bate.
  const CAMISETA = 'M11.4 1.8 4 4.9.9 12l5.5 2.7.9-1.7V27h17.4V13l.9 1.7L31.1 12 28 4.9l-7.4-3.1c-1.7 2.7-7.5 2.7-9.2 0Z';
  const TIRANTES = 'M9.8 1.2c.4 5.2-.9 8.7-3.6 10.8V27h19.6V12c-2.7-2.1-4-5.6-3.6-10.8h-3.3c-.5 3.7-5.3 3.7-5.8 0Z';
  const jugAli = (x, col, forma, g, k) => {
    const [ps, n, mk, num, dato, ord, id] = x, p = jf(el('div', 'ali-j'), g, k, n, id, ps, num), claro = lumDe(col) > 0.62;
    p.innerHTML = `<svg viewBox="0 0 32 28" aria-hidden="true"><path d="${forma}" fill="${col}" stroke="${claro ? 'rgba(0,0,0,.55)' : 'rgba(255,255,255,.8)'}" stroke-width="1.3" stroke-linejoin="round"/><text x="16" y="20" text-anchor="middle" fill="${claro ? '#14161b' : '#fff'}">${String(num || '').replace(/\D/g, '')}</text></svg>`;
    p.append(el('span', '', sinPartir(x.corto || apeAli(n))));
    const pie = [ord || '', dato].filter(Boolean).join(' · ');
    if (mk && !/^\d/.test(mk)) p.append(el('small', mk === 'duda' ? 'duda' : '', mk)); else if (pie) p.append(el('small', '', pie));
    return p;
  };
  const filaAli = (xs, col, forma, g, k) => { const r = el('div', 'ali-fila'); for (const x of xs) r.append(jugAli(x, col, forma, g, k)); return r; };
  const cabAli = (g, q, x, form) => {
    const c = el('div', 'ali-eq'); c.append(conEscudo(g[q], nomCorto(g, g[q]))); if (q === 'local') c.append(casita());
    if (x) c.append(estadoAli(x)); if (form) c.append(el('span', 'form', form));
    return c;
  };
  // las filas de cada equipo, desde su arco (o aro) hacia el centro, de izquierda a derecha del equipo
  const sinRepetir = (xs) => {   // dos Rodríguez en el mismo equipo: «D. Rodríguez» y «K. Rodriguez»
    const v = {}; for (const j of xs) { const a = _nq(apeAli(j[1])); v[a] = (v[a] || 0) + 1; }
    return xs.map((j) => (v[_nq(apeAli(j[1]))] > 1 ? Object.assign([...j], { corto: `${j[1][0]}. ${apeAli(j[1])}` }) : j));
  };
  const filasAli = (g, x) => {
    const xs = sinRepetir(x.c || x.f || []), por = (...ks) => ks.map((k) => xs.find((j) => j[0] === k)).filter(Boolean);
    if (g.deporte === 'Fútbol') {
      const conF = xs.some((j) => j[0] === 'F'), fs = [[], [], [], [], [], []];
      for (const j of xs) fs[filaCancha(j[0], conF)].push(j);
      const lado = (f) => f.sort((a, b) => ladoCancha(a[0]) - ladoCancha(b[0])), n = (String(x.form || '').match(/\d/g) || []).map(Number);
      if (xs.length === 11 && n.reduce((a, b) => a + b, 0) === 10) {   // 29-dic: las filas son las de la formación
        const o = x.ord ? [...xs] : fs.map(lado).flat(), ys = [1, ...n].map((k) => o.splice(0, k));
        return x.ord ? ys : ys.map(lado);
      }
      return fs.filter((f) => f.length).map(lado);
    }
    if (g.deporte === 'NHL') return [por('G'), por('LD', 'RD'), por('LW', 'C', 'RW')].filter((f) => f.length);
    if (g.deporte === 'NCAAF') return [xs.filter((j) => j[0] === 'RB'), xs.filter((j) => j[0] === 'QB'), xs.filter((j) => !/^(RB|QB)$/.test(j[0]))].filter((f) => f.length);
    const exacto = por('PF', 'C', 'SF', 'SG', 'PG').length === 5;   // básquet: los altos cerca del aro, los aleros abiertos y el base arriba
    const o = exacto ? por('PF', 'C', 'SF', 'SG', 'PG') : [...xs].sort((a, b) => 'CFG'.indexOf(a[0][0]) - 'CFG'.indexOf(b[0][0]));
    return [o.slice(0, 2), o.slice(2, 4), o.slice(4)].filter((f) => f.length);
  };
  const LINEAS_CAMPO = { 'Fútbol': 'fut', NBA: 'bas', NCAAB: 'bas', NHL: 'hoc', NCAAF: 'nfl', NFL: 'nfl' };
  // 1-ene (Andrés): de fondo, el escudo del local transparente, que respira despacio, y un toque de su color
  const fondoLocal = (c, g, donde) => {
    c.style.setProperty('--local', coloresDe(g)[0]); c.classList.add('con-local');
    const u = (escudoEq(g.local) || {}).src; if (!u) return;
    const i = escudoImg(u, 'ali-fondo'); i.setAttribute('aria-hidden', 'true'); i.addEventListener('error', () => i.remove()); (donde || c).append(i);
  };
  const canchaAli = (g, o) => {
    const tipo = LINEAS_CAMPO[g.deporte], c = el('div', 'ali-campo ' + tipo), cs = coloresDe(g), forma = tipo === 'bas' ? TIRANTES : CAMISETA;
    for (const k of ['medio', 'circulo', 'area arriba', 'area abajo', 'chica arriba', 'chica abajo']) c.append(el('i', 'ln ' + k));
    fondoLocal(c, g);
    LADOS.forEach(([k, q], i) => {
      const x = o[k], m = el('div', 'ali-medio ' + k), fs = x ? filasAli(g, x) : [];
      const form = !x ? '' : x.form || (g.deporte === 'Fútbol' && fs.length > 2 ? fs.slice(1).map((f) => f.length).join('-') : '');
      const filas = fs.map((f) => filaAli(k === 'l' ? [...f].reverse() : f, cs[i], forma, g, k));   // el de arriba ataca hacia abajo: se ve al revés
      const cab = cabAli(g, q, x, form);
      if (!x) filas.push(el('p', 'ali-sin', 'Sin alineación todavía'));
      if (k === 'l') m.append(cab, ...filas); else m.append(...filas.reverse(), cab);
      c.append(m);
    });
    return c;
  };
  // dos vistas con un botón para cada equipo (ataque de NFL contra la defensa rival; los nueve de la LVBP)
  const dosVistas = (g, nom, arma) => {
    const w = el('div', 'ali-dos'), seg = el('div', 'pj-seg'), caja = el('div'), ver = (k) => { for (const b of seg.children) b.setAttribute('aria-pressed', String(b.dataset.k === k)); caja.replaceChildren(arma(k)); };
    for (const [k, q] of LADOS) { const b = el('button'); b.type = 'button'; b.dataset.k = k; b.append(conEscudo(g[q], nom(g[q]))); b.addEventListener('click', () => ver(k)); seg.append(b); }
    w.append(seg, caja); ver('l');
    return w;
  };
  const campoNFL = (g, o) => dosVistas(g, (n) => `Ataca ${nomCorto(g, n)}`, (k) => {
    const r = k === 'l' ? 'v' : 'l', cs = coloresDe(g), [ca, cd] = k === 'l' ? cs : [cs[1], cs[0]], c = el('div', 'ali-campo nfl uno'); fondoLocal(c, g);
    const Oc = sinRepetir(o[k].c), Od = sinRepetir(o[r].c2), at = (...ks) => ks.map((q) => Oc.find((x) => x[0] === q)).filter(Boolean), de = (...ks) => ks.map((q) => Od.find((x) => x[0] === q)).filter(Boolean);
    const tres4 = !!de('NT').length, eq = (q) => g[q === 'l' ? 'local' : 'visita'];
    const cabD = el('div', 'ali-eq'); cabD.append(conEscudo(eq(r), `Defensa de ${nomCorto(g, eq(r))}`), estadoAli(o[r]));
    const cabA = el('div', 'ali-eq'); cabA.append(conEscudo(eq(k), `Ataque de ${nomCorto(g, eq(k))}`), estadoAli(o[k]));
    const D_ = [de('FS', 'SS'), tres4 ? de('RCB', 'RILB', 'LILB', 'LCB') : de('RCB', 'WLB', 'MLB', 'SLB', 'LCB'), tres4 ? de('WLB', 'RDE', 'NT', 'LDE', 'SLB') : de('RDE', 'RDT', 'LDT', 'LDE')];
    const A_ = [at('LT', 'LG', 'C', 'RG', 'RT'), at('WR1', 'WR3', 'TE', 'WR2'), at('QB'), at('RB')];
    c.append(cabD, ...D_.filter((f) => f.length).map((f) => filaAli(f, cd, CAMISETA, g, r)), el('i', 'golpeo'), ...A_.filter((f) => f.length).map((f) => filaAli(f, ca, CAMISETA, g, k)), cabA);
    return c;
  });
  const SITIO = { CF: [50, 11], LF: [17, 22], RF: [83, 22], SS: [33, 40], '2B': [67, 40], '3B': [15, 57], '1B': [85, 57], P: [50, 57], C: [50, 82], DH: [85, 84] };
  const campoLVBP = (g, o) => dosVistas(g, (n) => nomCorto(g, n), (k) => {
    const q = k === 'l' ? 'local' : 'visita', x = o[k], c = el('div', 'ali-campo bei'), col = coloresDe(g)[k === 'l' ? 0 : 1];
    if (!x || !x.c) { c.append(cabAli(g, q, x), el('p', 'ali-sin', 'Sin alineación todavía')); return c; }
    const d = el('div', 'ali-diam');
    d.innerHTML = '<svg viewBox="0 0 100 96" aria-hidden="true"><path class="pasto" d="M50 90 2 40Q50-22 98 40Z"/><path class="tierra" d="M50 91 17 57Q50 14 83 57Z"/><path class="cuadro" d="M50 85 28 62 50 39 72 62Z"/><path class="raya" d="M2 40 50 90 98 40"/><circle class="tierra" cx="50" cy="62" r="4"/></svg>';
    fondoLocal(c, g, d);
    for (const j of sinRepetir(x.c)) { const s = SITIO[j[0]]; if (!s) continue; const p = jugAli(j, col, CAMISETA, g, k); p.style.left = s[0] + '%'; p.style.top = s[1] + '%'; if (j[0] === 'DH') p.classList.add('dh'); d.append(p); }
    c.append(cabAli(g, q, x), d);
    if (!x.c.some((j) => j[0] === 'P')) c.append(el('p', 'ali-sin', 'Abridor sin anunciar'));
    return c;
  });
  const nombresJ = (caja, t, g, k, id, pos, num) => { String(t).split(', ').forEach((n, i, xs) => { if (i) caja.append(', '); caja.append(jf(el('span', '', sinPartir(n)), g, k, n, xs.length > 1 ? null : id, xs.length > 1 ? '' : pos, num)); }); return caja; };
  const tablaAli = (a, b, g) => {   // un puesto por fila, con los de cada equipo a los lados
    const t = el('div', 'ali-t'), puestos = [];
    for (const x of [a, b]) for (const [p] of x) if (!puestos.includes(p)) puestos.push(p);
    const cel = (xs, k) => { const d = el('div', k); for (const [ps, n, mk, num, , , id] of xs) { const p = nombresJ(el('p'), n, g, k, id, ps, num); if (mk) p.append(' ', el('small', mk === 'duda' ? 'duda' : '', mk)); d.append(p); } return d; };
    for (const p of puestos) t.append(cel(a.filter((x) => x[0] === p), 'l'), el('span', '', p), cel(b.filter((x) => x[0] === p), 'v'));
    return t;
  };
  const estadoAli = (x) => {
    const s = el('span', 'ali-est ' + x.est, EST_ALI[x.est]);
    s.append(el('small', '', x.est === 'oficial' ? (x.t ? horaAli(x.t) : '') : x.est === 'probable' ? (x.ult ? '' : `últimos ${x.n || 5}`) : ''));
    return s;
  };
  const bloqueAli = (g) => {
    const o = aliDe(g);
    if (!o || (!o.l && !o.v)) return null;
    const s = el('section', 'an-bloque ali'); s.dataset.ali = g.id;
    for (const t of o.ojo || []) s.append(el('p', 'ali-ojo', t));
    const los = [o.l, o.v].filter(Boolean), dib = g.deporte === 'NFL' ? o.l && o.v && los.every((x) => x.c && x.c2) : esBei(g.deporte) ? los.every((x) => x.c) : g.deporte === 'NHL' ? los.every((x) => x.c) : !!LINEAS_CAMPO[g.deporte];
    if (dib) {
      s.append(g.deporte === 'NFL' ? campoNFL(g, o) : esBei(g.deporte) ? campoLVBP(g, o) : canchaAli(g, o));
      if (g.deporte === 'NHL') {   // en la pista va la primera línea; las demás, debajo
        const resto = (x) => ((x || {}).f || []).filter((j) => !/^(Portero|1\.ª línea|1\.er par)$/.test(j[0]));
        s.append(el('h5', 'ali-h', 'Las otras líneas'), tablaAli(resto(o.l), resto(o.v), g));
      }
      if (g.deporte === 'NFL') for (const [k, q] of LADOS) {   // el tercer esquinero, que entra en vez de un apoyador
        const van = new Set(o[k].c2.map((j) => j[1])), mas = ((o[k].f2 || [])[1] || []).filter((j) => !van.has(j[1])).map((j) => j[1]);
        if (mas.length) { const p = el('p', 'ali-nickel'); p.append(conEscudo(g[q], ' '), nombresJ(el('span', '', 'Quinto defensivo atrás: '), mas.join(', '), g, k)); s.append(p); }
      }
    } else {
      const cab = el('div', 'ali-cab');
      for (const [k, q] of LADOS) { const d = el('div', k); d.append(conEscudo(g[q], nomCorto(g, g[q]))); if (o[k]) d.append(estadoAli(o[k])); cab.append(d); }
      s.append(cab, tablaAli((o.l || {}).f || [], (o.v || {}).f || [], g));
      const f2 = [(o.l || {}).f2, (o.v || {}).f2];
      if (f2[0] || f2[1]) s.append(el('h5', 'ali-h', (f2[0] || f2[1])[0]), tablaAli((f2[0] || [])[1] || [], (f2[1] || [])[1] || [], g));
    }
    const fal = LADOS.filter(([k]) => o[k] && (o[k].falta || []).length);
    if (fal.length) {
      const d = el('div', 'ali-falta'); d.append(el('h5', 'ali-h', 'Habituales que no salen'));
      for (const [k, q] of fal) { const p = el('p'); p.append(conEscudo(g[q], ' '), nombresJ(el('span'), o[k].falta.join(', '), g, k)); d.append(p); }
      s.append(d);
    }
    const nota = ['Toca un jugador para ver su temporada y sus últimos juegos'];
    if (!dib && [o.l, o.v].some((x) => x && x.f.some((j) => /^\d\/\d$/.test(j[2] || '')))) nota.push('3/5: arrancó 3 de los últimos 5');
    const DATO = { 'Fútbol': 'G goles, A asistencias, PJ partidos en su liga', NBA: 'Puntos por juego, últimos 12', NCAAB: 'Puntos por juego, últimos 10', NFL: 'Yardas por juego, últimos 8', NCAAF: 'Yardas por juego, últimos 8', NHL: 'Goles y asistencias en sus últimos 12', LVBP: 'Promedio al bate; EFE, efectividad' };
    DATO.LIDOM = DATO.LMP = DATO.LVBP;
    if (dib && [o.l, o.v].some((x) => x && [...(x.c || []), ...x.f].some((j) => j[4]))) nota.push(DATO[g.deporte]);
    if (esBei(g.deporte) && [o.l, o.v].some((x) => x && (x.c || []).some((j) => j[5]))) nota.push('1.º a 9.º: turno al bate');
    if ([o.l, o.v].some((x) => x && x.est === 'probable' && x.ult)) nota.push(esBei(g.deporte) ? 'Probable: los de su último juego' : 'Probable: su último once, sin las bajas');
    const fu = [...new Set([o.l, o.v].filter((x) => x && x.fuente).map((x) => x.fuente))]; if (fu.length) nota.push('Fuente: ' + fu.join(' y '));
    if (nota.length) s.append(el('p', 'nota', nota.join(' · ')));
    return s;
  };
  // en Resumen solo lo que pesa: mariscal distinto al del motor, o alineación oficial sin habituales
  const avisoAli = (g) => {
    const o = aliDe(g); if (!o) return null;
    const s = el('section', 'an-bloque ali-res');
    for (const t of o.ojo || []) s.append(el('p', 'ali-ojo', t));
    if (!esBei(g.deporte)) for (const [k, q] of LADOS) {
      const x = o[k];
      if (x && x.est === 'oficial' && (x.falta || []).length) { const p = el('p', 'ali-no'); p.append(conEscudo(g[q], 'No arrancan: '), document.createTextNode(x.falta.join(', '))); s.append(p); }
    }
    return s.childElementCount ? s : null;
  };
  // en la tarjeta del pick: si ya salió la alineación y quién falta
  const lineaAli = (g) => {
    const o = g && aliDe(g); if (!o) return null;
    if (o.ojo) return el('p', 'pk-bajas', o.ojo[0]);
    const of = LADOS.filter(([k]) => o[k] && o[k].est === 'oficial'); if (!of.length) return null;
    const f = of.filter(([k]) => (o[k].falta || []).length).map(([k, q]) => `${nomCorto(g, g[q])} sin ${o[k].falta.join(', ')}`);
    return el('p', f.length ? 'pk-bajas' : 'pk-mercado pos', f.length ? `Alineación oficial: ${f.join(' · ')}` : of.length === 2 ? 'Alineación oficial: salen los habituales' : 'Alineación oficial de ' + nomCorto(g, g[of[0][1]]));
  };
  // fútbol: el once sale ~1 h antes; el teléfono lo pide directo a ESPN para no esperar la próxima corrida
  // el lugar de cada uno en su formación (igual que ORDEN_FUT de alineaciones.py): del portero hacia adelante y de izquierda a derecha
  const ORDEN_FUT = {
    '4-2-3-1': '1 3 6 5 2 4 8 11 10 7 9',
    '3-4-2-1': '1 4 5 6 3 8 7 2 11 10 9',
    '4-4-2': '1 3 6 5 2 11 8 4 7 9 10',
    '4-3-3': '1 3 6 5 2 8 4 7 11 9 10',
    '3-5-2': '1 4 5 6 3 8 11 7 2 9 10',
    '3-4-3': '1 4 5 6 3 8 7 2 11 9 10',
    '4-1-4-1': '1 3 6 5 2 4 11 10 8 7 9',
    '5-3-2': '1 3 4 5 6 2 11 8 7 9 10',
    '3-1-4-2': '1 6 4 5 8 3 11 7 2 10 9',
    '5-4-1': '1 3 4 5 6 2 11 10 8 7 9',
    '3-4-1-2': '1 4 5 6 3 8 7 2 9 11 10',
    '4-1-3-2': '1 3 6 5 2 4 11 8 7 10 9',
    '4-4-1-1': '1 3 6 5 2 11 8 4 7 10 9',
    '3-5-1-1': '1 4 5 6 3 8 11 7 2 10 9',
    '4-3-2-1': '1 3 6 5 2 7 4 8 11 10 9',
    '4-5-1': '1 3 6 5 2 11 8 10 4 7 9',
    '4-3-1-2': '1 3 6 5 2 11 4 7 8 10 9',
    '3-2-4-1': '1 4 5 6 3 2 11 8 7 10 9',
    '4-1-2-1-2': '1 3 6 5 2 4 11 7 8 9 10',
    '4-2-2-2': '1 3 6 5 2 8 4 11 7 9 10',
  };
  const enOrden = (form, xs) => {   // xs: [[lugar, jugador]]
    const o = (ORDEN_FUT[form] || '').split(' '), q = new Map(xs.map(([a, b]) => [String(a), b]));
    return xs.length === 11 && q.size === 11 && o.every((k) => q.has(k)) ? o.map((k) => q.get(k)) : null;
  };
  // antes del juego ESPN solo dice defensa, medio o delantero; al empezar pone el puesto exacto y a veces corrige a alguno
  const onceFijo = (x) => !!(x && x.est === 'oficial' && x.ord && x.f.filter((j) => /^[DM]$/.test(j[0])).length < 3);
  const onceFutbol = (g) => {
    if (g.deporte !== 'Fútbol' || !ALI || !VE) return;
    const r = refVivo(g.id), o = aliDe(g), falta = Date.parse(g.inicio) - Date.now();
    if (!r || falta > 80 * 60e3 || falta < -3 * 3600e3 || (o && onceFijo(o.l) && onceFijo(o.v)) || Date.now() - (onceFutbol.t[g.id] || 0) < 60e3) return;
    onceFutbol.t[g.id] = Date.now();
    pedirEspn(`${r.ruta}/summary?event=${r.ev}`, 15000).then((j) => {
      const n = { ...(aliDe(g) || {}) }; let hay = false;
      for (const x of j.rosters || []) {
        const k = (x.homeAway === 'home') !== !!r.inv ? 'l' : 'v', t = (x.roster || []).filter((p) => p.starter).slice(0, 11);
        if (t.length < 11 || onceFijo(n[k])) continue;
        const f = t.map((p) => [(p.position || {}).abbreviation || '', p.athlete.displayName, '', p.jersey || '', '', '', String(p.athlete.id || '')]), van = new Set(f.map((p) => _nq(p[1])));
        const jx = jugadoresDe(g.local, g.visita), fijos = ((((jx || {})[k] || {}).tit || {}).fijos) || [];
        const dt = new Map(((n[k] || {}).f || []).map((p) => [_nq(p[1]), p[4]])); for (const p of f) p[4] = dt.get(_nq(p[1])) || '';
        const w = enOrden(x.formation || '', t.map((p, i) => [p.formationPlace, f[i]]));
        n[k] = { est: 'oficial', fuente: 'ESPN', form: x.formation || '', f: w || f, ord: w ? 1 : 0, t: (n[k] || {}).est === 'oficial' ? n[k].t : undefined, falta: fijos.filter((q) => !van.has(_nq(q))).slice(0, 6) }; hay = true;
      }
      if (!hay) return;
      ALI.juegos[g.id] = n;
      for (const s of document.querySelectorAll('.ali')) if (s.dataset.ali === g.id) { const q = bloqueAli(g); q.hidden = s.hidden; s.replaceWith(q); }
    }).catch(() => {});
  };
  onceFutbol.t = {};
  const bloqueTB = (g) => {
    const sec = el('section', 'an-bloque an-tb');
    const h4 = el('h4', 'h-tb', 'En TriunfoBet'); h4.prepend(logoTB()); sec.append(h4);
    if (!g.tb) {
      sec.append(el('p', 'nota', yaEmpezoG(g) ? 'Ya empezó: sin cuotas en vivo.' : 'No está en TriunfoBet.'));
      return sec;
    }
    const t = el('table', 'pj-tabla an-estad-t');
    const th = el('tr');
    for (const [h, cl] of [['Apuesta', ''], ['Cuota', 'n'], ['Valor', 'n']]) th.append(el('th', cl, h));
    const thead = el('thead'); thead.append(th); t.append(thead);
    const tbody = el('tbody');
    let grupo = null;
    for (const o of g.tb.op) {
      if (o.m !== grupo) {
        grupo = o.m;
        const tr = el('tr', 'an-tb-grupo'); const td = el('td', '', NOM_MK_TB[o.m] || o.m); td.colSpan = 3; tr.append(td); tbody.append(tr);
      }
      const tr = el('tr', tbSirve(o) ? 'an-valor-si' : '');
      const tdC = el('td', 'n', amTB(o.cuota)); tdC.append(el('small', 'an-casa', o.cuota.toFixed(2)));
      const tdV = el('td', 'n ' + (o.ev == null ? '' : tbSirve(o) ? 'pos' : 'tenue'), valorTB(o));
      if (o.cmp && o.cmp !== '=' && o.linea_ref != null) tdV.append(el('small', 'an-casa', `Pinnacle ${o.linea_ref > 0 && o.m === 'hcp' ? '+' : ''}${o.linea_ref}`));
      const tdA = el('td', ''); tdA.append(o.m === 'ambos' ? o.apuesta : conSello(g, o.m === 'ml' ? o.apuesta.replace(/ gana$/, '') : o.m === 'dnb' ? o.apuesta.replace(/ \(sin empate\)$/, '') : selDK(o.apuesta), o.lado));
      tr.append(tdA, tdC, tdV);
      tbody.append(tr);
    }
    t.append(tbody);
    sec.append(t);
    sec.append(el('p', 'nota', `Cuotas de las ${h12(String(g.tb.act || '').slice(11, 16))}`));
    return sec;
  };
  // pestaña abierta en las tarjetas de análisis: se recuerda al abrir otro juego
  let jugVista = 'x';   // en la pestaña Jugadores: alineación, bajas o apuestas por jugador
  let anTab = 'res';
  const ICONO_TAB = {
    viv: '<circle cx="12" cy="12" r="3"/><path d="M7 17a7 7 0 0 1 0-10M17 7a7 7 0 0 1 0 10"/>',
    res: '<path d="M4 18a8 8 0 1 1 16 0M12 18l4-6"/>',
    gol: '<path d="M5 20V11M10 20V5M15 20V9M20 20V14"/>',
    for: '<path d="M3 16l5-5 4 4 8-9M15 6h5v5"/>',
    est: '<path d="M11 6H4M11 12H7M11 18H3M13 6h5M13 12h8M13 18h6"/>',
    mer: '<path d="M7 20V5M3.5 8.5 7 5l3.5 3.5M17 4v15M13.5 15.5 17 19l3.5-3.5"/>',
    jug: '<circle cx="12" cy="8" r="3.6"/><path d="M4.8 20c.8-4 3.700-6 7.200-6s6.400 2 7.200 6"/>',
  };
  const NO_JUEGA_N = /^(Fuera|Duda \(dif|Suspendido|Lista|Lesionado)/;
  // 24-dic (Andrés): campana para que el teléfono y el reloj avisen al terminar un juego. ntfy no acepta envíos desde páginas web, así que
  // abre en GitHub un pedido ya escrito (repo medidor-cloudbet); al tocar «Create», el vigía lo anota y contesta con un aviso.
  const CAMP = { on: {}, t: 0, mias: [], fin: {}, auto: new Set(), pend: {} };   // auto: juegos con pick, que avisan solos; pend: pedidos recién abiertos
  //   // mias: las que tocó «La puse», aunque el pick se haya caído después
  const leerCampanas = () => {
    if (Date.now() - CAMP.t < 20e3) return;
    CAMP.t = Date.now();
    // con un pedido recién abierto se lee sin la copia de unos minutos que guarda GitHub
    const espera = Object.values(CAMP.pend).some((t) => Date.now() - t < 4 * 60e3);
    (espera ? fetch('https://api.github.com/repos/AndresJCC33/medidor-cloudbet/contents/datos/tb.json', { headers: { Accept: 'application/vnd.github.raw+json' }, cache: 'no-store' })
      : fetch(`https://raw.githubusercontent.com/AndresJCC33/medidor-cloudbet/main/datos/tb.json?t=${Math.floor(Date.now() / 20e3)}`)).then((r) => r.json()).then((j) => {
      if (!j.picks) return;
      CAMP.on = j.juegos || {}; CAMP.fin = j.fin || {};
      CAMP.auto = new Set(Object.values(j.picks).filter((x) => ['puesta', 'avisado', 'sin respuesta'].includes(x.estado) && x.u == null).map((x) => x.juego));
      CAMP.mias = Object.values(j.picks || {}).filter((x) => x.estado === 'puesta').map((x) => ({ juego: x.juego, apuesta: x.apuesta, local: x.local, visita: x.visita, mia: true, meta: { m: x.m, lado: x.lado, linea: x.linea } }));
      seguro(() => { pintarFranja(); for (const d of document.querySelectorAll('#an-juegos .an-juego')) pintarMas(d); });
      for (const b of document.querySelectorAll('.an-camp')) if (b.pinta) b.pinta();
    }).catch(() => {});
  };
  document.addEventListener('visibilitychange', () => { if (!document.hidden) leerCampanas(); });
  setInterval(() => { if (!document.hidden && Object.values(CAMP.pend).some((t) => Date.now() - t < 4 * 60e3)) leerCampanas(); }, 21e3);
  const SVG_CAMP = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 17V11a6 6 0 0 1 12 0v6l1.500 2h-15z M10 21h4"/></svg>';
  const campana = (g, chica) => {   // chica: solo el dibujo, para las filas
    if (!g.id || g.sin_hora || fDia === 'ayer' || Date.now() - Date.parse(g.inicio) > 6 * 3600e3 || (VIVO[g.id] || {}).fin || finalDe(g.id) || CAMP.fin[g.id]) return null;
    const b = el('a', 'an-camp' + (chica ? ' chica' : '')); b.target = '_blank'; b.rel = 'noopener';
    b.pinta = () => {
      if (CAMP.fin[g.id]) { (b.parentNode && b.parentNode.className === 'an-campw' ? b.parentNode : b).remove(); return; }   // ya se avisó el final
      const si = !!CAMP.on[g.id] || CAMP.auto.has(g.id) || picksCentro(g.id).length > 0, pd = !si && Date.now() - (CAMP.pend[g.id] || 0) < 4 * 60e3;
      const t = si ? 'Te aviso al terminar' : pd ? 'Esperando la confirmación' : 'Avisarme al terminar';
      b.classList.toggle('on', si); b.classList.toggle('pd', pd); b.innerHTML = SVG_CAMP; b.setAttribute('aria-label', t); if (!chica) b.append(el('span', '', t));
      if (si) b.removeAttribute('href');
      else b.href = `https://github.com/AndresJCC33/medidor-cloudbet/issues/new?title=${encodeURIComponent(`Avisar: ${g.local} – ${g.visita}`)}&body=${encodeURIComponent(`Toca «Create» y te llega el aviso de confirmación.\n\njuego: ${g.id}`)}`;
    };
    b.addEventListener('click', (e) => { e.stopPropagation(); if (!b.href) { if (chica) e.preventDefault(); return; } CAMP.pend[g.id] = Date.now(); setTimeout(() => { for (const x of document.querySelectorAll('.an-camp')) if (x.pinta) x.pinta(); }, 800); });
    b.pinta();
    return b;
  };
  // 26-dic (Andrés: «con un botón, que yo le pregunte»): abre su Claude con la pregunta y los datos de este juego ya escritos. La página es
  // pública y no puede guardar una clave, así que la conversación va en su cuenta. También se copia, por si la app no trae el texto puesto.
  const textoIA = (g, pregunta) => {
    const L = [], pon = (t, xs) => { const y = xs.filter(Boolean); if (y.length) L.push('', `${t}:`, ...y.map((x) => `- ${x}`)); };
    const x = VIVO[g.id] && VIVO[g.id].estado !== 'pre' ? VIVO[g.id] : deHistorial(g.id), pr = (ps) => (ps.length === 3 ? `${g.local} ${pct0(ps[0])}, empate ${pct0(ps[1])}, ${g.visita} ${pct0(ps[2])}` : `${g.local} ${pct0(ps[0])}, ${g.visita} ${pct0(1 - ps[0])}`);
    const hora = (t) => (t ? h12(String(t).slice(11, 16)) : '');
    L.push(pregunta, '', `Juego: ${g.local} (local) contra ${g.visita} (visitante). ${g.liga}, ${String(g.inicio).slice(0, 10)}${g.sin_hora ? '' : `, ${hora(g.inicio)} hora de Caracas`}.`);
    if (x) L.push(`Marcador ${x.fin ? 'final' : 'ahora'}: ${g.local} ${x.l}, ${g.visita} ${x.v}${x.fin ? '' : ` (${x.largo || x.corto})`}.`);
    L.push('Los datos de abajo son de mi página. Antes de responder, busca en la web las noticias, bajas y alineaciones más recientes. Responde en español, corto. No inventes datos: si algo no lo sabes, dilo.' + (x && x.fin ? '' : ' Si lo mejor es no apostar, dilo también.'));
    const ab = esBei(g.deporte) && LA ? g.mlb ? (LA[g.mlb] || {}).sp_local && LA[g.mlb] : Object.values(LA).find((q) => q && q.sp_local && _nq(q.local) === _nq(g.local) && _nq(q.visita) === _nq(g.visita) && Math.abs(Date.parse(q.inicio) - Date.parse(g.inicio)) < 8 * 3600e3) : null;
    if (ab) pon('Abridores', [`${ab.sp_local} (${g.local})`, `${ab.sp_visita} (${g.visita})`]);
    pon('Probabilidad de ganar', [...(g.fuentes || []).map((f) => `${f.n === 'FINAL' ? 'Final de la página' : f.n}: ${pr(f.p)}`),
      ...[['Kalshi', g.kalshi], ['Polymarket', g.poly]].map(([n, k]) => (k && k.p && k.p.every((v) => v != null) ? `${n}: ${pr(k.p)}` : ''))]);
    if (g.tres && g.extras) pon('Goles', [g.extras.xg ? `Esperados: ${g.extras.xg[0]} – ${g.extras.xg[1]}` : '', g.extras.o25 != null ? `Más de 2.5: ${pct0(g.extras.o25)}` : '', g.extras.ambos != null ? `Ambos anotan: ${pct0(g.extras.ambos)}` : '']);
    else if (g.marcador) pon('Marcador medio según el motor', [`${g.local} ${Math.round(g.marcador[0])} – ${Math.round(g.marcador[1])} ${g.visita}`]);
    pon('Picks que ya tengo en este juego', picksDe(g.id).map((p) => `${p.apuesta}${p.cuota ? ` a ${(+p.cuota).toFixed(2)}` : ''}`));
    if (!x) pon(`Cuotas de TriunfoBet (donde apuesto), ${hora((g.tb || {}).act)}${((g.tb || {}).op || []).some((o) => o.ev != null && o.cmp === '=') ? `, con su valor contra ${g.tb.ref || 'el mercado'}` : ''}`, ((g.tb || {}).op || []).slice(0, 14).map((o) => `${selDK(o.apuesta)}: ${o.cuota.toFixed(2)}${o.ev != null && o.cmp === '=' ? ` (${F.pcts(o.ev)})` : ''}`));
    const mk = g.doble ? null : mercadoDe(g.local, g.visita) || mercadoPin(g), dk = ((DKS || {}).juegos || {})[g.id];
    pon('Mercado', [mk ? titularMercado(mk) : '', mk && mk.hcp != null ? `Hándicap ${g.local}: ${mk.hcp0 != null ? `${hcpTxt(mk.hcp0)} → ` : ''}${hcpTxt(mk.hcp)}` : '', mk && mk.tot != null ? `Total: ${mk.tot0 != null ? `${mk.tot0} → ` : ''}${mk.tot}` : '',
      ...(dk ? ['ml', 'spread', 'total'].map((k) => { const f = paresDK(dk, k); return f ? `DraftKings, ${{ ml: 'ganador', spread: 'hándicap', total: 'total' }[k]}: ${f.map((q) => `${q[0]} ${q[1]} % del dinero y ${q[2]} % de los boletos`).join('; ')}` : ''; }) : [])]);
    const jg = JGF[g.id] || jugadoresDe(g.local, g.visita);
    for (const [k, n] of [['l', g.local], ['v', g.visita]]) {
      const b = (((jg || {})[k] || {}).bajas || []).filter((q) => q.sev !== 'baja').slice(0, 6);
      pon(`Bajas de ${n}`, b.length ? b.map((q) => `${q.nombre}${q.pos ? ` (${q.pos})` : ''}: ${q.estado}${q.impacto ? `, ${q.impacto}` : ''}`) : (g.bajas_graves || {})[k] || []);
    }
    const T = TAB && TAB.juegos && TAB.juegos[g.id];
    pon('Tabla', T ? ['l', 'v'].map((k) => { const e = (TAB.equipos || {})[T[k]]; return e ? [`${e.eq}: ${e.rec}`, e.casa && `en casa ${e.casa}`, e.fuera && `fuera ${e.fuera}`, e.u10 && `últimos 10 ${e.u10}`].filter(Boolean).join(', ') : ''; }) : []);
    const fo = (k) => ((g.forma || {})[k] || []).slice(0, 5).map((q) => `${q.r} ${q.m} ${q.casa ? 'vs' : 'en'} ${q.rival}`).join('; ');
    pon('Últimos juegos', [['l', g.local], ['v', g.visita]].map(([k, n]) => (fo(k) ? `${n}: ${fo(k)}` : '')));
    return L.join('\n').slice(0, 4500);
  };
  const botonIA = (g) => {
    const s = el('div', 'ia'), b = el('a', 'an-camp ia-b'), av = el('p', 'nota', 'Copiado. Si Claude abre vacío, pégalo.'); av.hidden = true;
    b.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M11 4l1.800 5.200L18 11l-5.200 1.800L11 18l-1.800-5.200L4 11l5.200-1.800zM18.500 16v4M16.500 18h4"/></svg>'; b.append(el('span', '', 'Analizar con IA'));
    b.target = '_blank'; b.rel = 'noopener'; b.href = 'https://claude.ai/new';
    b.addEventListener('click', () => {   // se arma al tocar: lleva las cuotas y el marcador de ese momento
      const t = textoIA(g, !enCurso(g) && terminoG(g) ? 'Analízame cómo terminó este juego y por qué.' : 'Analízame este juego.');
      b.href = `https://claude.ai/new?q=${encodeURIComponent(t)}`;
      try { navigator.clipboard.writeText(t).then(() => { av.hidden = false; }).catch(() => {}); } catch (e) { /* sin portapapeles */ }
    });
    s.append(b, av);
    return s;
  };
  const tarjetaAnalisis = (g) => {
    const a = el('article', 'an-card');
    const [bl, bv] = coloresBarra(g);
    for (const [k, c] of [['--bl', bl], ['--bv', bv]]) { a.style.setProperty(k, c); a.style.setProperty(k + '0', c); }
    const sub = g.tres ? String(g.sub || '').replace(/^./, (c) => (/^xG/.test(g.sub) ? c : c.toUpperCase())) : `Marcador medio ${g.cod[0]} ${Math.round(g.marcador[0])} – ${Math.round(g.marcador[1])} ${g.cod[1]} · Total esperado ${nf(1).format(g.total_esp)}`;
    a.append(cartel(g));   // 21-dic (Andrés eligió «Mezcla»): cartel con los colores de cada equipo; la campana está en la fila, arriba
    // 23-dic (Andrés): lo que cambió en el reporte de lesiones, con su hora (reportes.py)
    if ((g.novedades || []).length) {
      const n = el('ul', 'an-nov');
      const EST = { Duda: 'en duda', 'Duda (difícil)': 'casi seguro fuera', Disponible: 'juega', Active: 'juega' };
      for (const x of g.novedades) {
        const li = el('li', NO_JUEGA_N.test(x.a) ? 'neg' : /^(Disponible|Probable|Active)$/.test(x.a) ? 'pos' : '');
        const e = escudoEq(x.eq); if (e) { e.className = 'mini-esc'; li.append(e); }
        const t = el('span'); t.append(el('b', '', x.nombre), document.createTextNode(`: ${(EST[x.de] || x.de).toLowerCase()} → ${(EST[x.a] || x.a).toLowerCase()}`));
        li.append(t, el('small', '', F.hora ? F.hora(x.t) : h12(x.t.slice(11, 16))));
        n.append(li);
      }
      a.append(n);
    }
    const m = g.mejor;
    // 26-dic: si el juego tiene pick ahora, es lo primero que se ve al abrirlo (como en el reloj)
    const pas = yaEmpezoG(g) ? [] : (PD && PD.ahora ? PD.ahora : []).filter((x) => x.juego === g.id && ['oro', 'dale'].includes(x.cat) && jugableTB(x.casa, x.tb || tbDe(g, x.meta), x.en_tb));
    for (const x of pas) {
      const c = el('div', `an-pick ${x.cat}`), iz = el('div', ''), de = el('div', 'der');
      iz.append(el('small', '', NOM_CAT[x.cat]), el('b', '', selDK(x.apuesta)), el('span', '', `Prob. ${F.pct(x.p)} · valor ${F.pcts(x.ev)}`));
      de.append(el('small', '', x.casa), el('b', '', cuotaTxt(x.cuota)));
      c.append(iz, de); a.append(c);
    }
    if (m && !yaEmpezoG(g) && (g.apostar || g.razon) && !pas.some((x) => x.apuesta === m.apuesta)) {   // sin pick ni razón, ya lo dice su ficha en Resumen
      a.append(el('p', 'an-veredicto ' + (g.apostar ? 'si' : 'no'), g.apostar
        ? `Apuesta con valor: ${selDK(m.apuesta)} en ${m.casa} a ${m.cuota.toFixed(2)} (valor ${F.pcts(m.ev)})`
        : `Mejor valor: ${selDK(m.apuesta)} en ${m.casa} a ${m.cuota.toFixed(2)} (${F.pcts(m.ev)}) · ${g.razon}`));
    }
    // 21-dic (Andrés): si el pick (o el mejor valor) va contra el dinero fuerte de DraftKings, se dice aquí mismo
    const dkj = DKS && DKS.juegos ? DKS.juegos[g.id] : null;
    const pkj = (PD && PD.hist ? Object.values(PD.hist) : []).find((h) => h.juego === g.id && h.estado === 'vivo' && CAT_FUERTE.has(catDe(h)));
    const mm = (pkj && pkj.meta) || (m && m.meta);
    if (dkj && mm && ['ml', 'hcp', 'tot', 'dnb'].includes(mm.m)) {
      const tot = mm.m === 'tot', sh = sharpDK(dkj, tot);
      if (sh) {
        const mio = tot ? mm.lado : mm.lado;
        const con = sh.lado === mio;
        a.append(el('p', 'an-dk-aviso ' + (con ? 'con' : 'contra'), `${con ? '🔎 El dinero fuerte de DraftKings va con este lado' : '⚠️ El dinero fuerte de DraftKings va con el otro lado'}: ${MER_DK[sh.mer]} ${selDK(sh.sel)}, ${sh.din} % del dinero con ${sh.bol} % de los boletos.`));
      }
    }
    // 20-dic (Andrés): si el juego tuvo un Pick CTF o Dorado que se cayó, aquí mismo se dice cuál y por qué
    for (const h of (PD && PD.hist ? Object.values(PD.hist) : []).filter((h) => h.juego === g.id && h.estado === 'retirado' && CAT_FUERTE.has(catDe(h)))) {
      const hh = (iso) => (iso ? h12(String(iso).slice(11, 16)) : '');
      const c = el('div', 'an-cayo-caja');
      c.append(el('b', '', `Se cayó el ${NOM_CAT[catDe(h)] || 'pick'}: ${h.apuesta} a ${h.primero.cuota.toFixed(2)} en ${h.casa}`));
      c.append(el('p', '', `${h.motivo ? h.motivo.charAt(0).toUpperCase() + h.motivo.slice(1) : 'Dejó de cumplir antes del juego'}.`));
      c.append(el('p', 'nota', `Salió ${hh(h.primero.t)}${h.avisado ? ' (con aviso: cuenta en el récord)' : ''} · se cayó ${hh(h.retirado_t)}`));
      a.append(c);
    }
    if (m && g.tb && g.apostar && !pas.length) a.append(lineaTB(tbDe(g, m.meta)));   // si no es pick, está en la lista de TriunfoBet, más abajo
    if (g.sin_pinnacle) a.append(el('p', 'an-veredicto no', 'Informativo: sin precio de Pinnacle'));
    if (!m && g.aviso) a.append(el('p', 'an-veredicto no', esBei(g.deporte) && g.abr
      ? `Abridores: ${g.abr.v} (${g.visita}) vs ${g.abr.l} (${g.local}) · informativo`
      : esBei(g.deporte) && 'abr' in g
      ? g.aviso : g.tb && g.tb.ref === 'motor'
      ? 'Informativo: valor según el motor'
      : g.aviso));
    const paneles = [];   // [clave, nombre, nodo]
    const panel = (k, nom, ...hijos) => { const xs = hijos.filter(Boolean); if (xs.length) paneles.push([k, nom, xs]); };
    // 1. quién gana
    const q = el('section', 'an-bloque');
    q.append(el('h4', '', '¿Quién gana?'));
    // 19-dic (Andrés): el escudo de cada equipo centrado sobre su parte de la primera barra (el empate, sin nada)
    if (g.fuentes && g.fuentes.length) {
      const p0 = g.fuentes[0].p, pl = p0[0], pv = p0.length === 3 ? p0[2] : 1 - p0[0];
      const eL = escudoEq(g.local), eV = escudoEq(g.visita);
      if (eL || eV) {
        const fila = el('div', 'an-fila an-logos');
        fila.append(el('span', 'an-et', ''));
        const pista = el('div', 'an-logos-pista');
        const pon = (img, x) => { if (!img) return; img.className = 'an-logo-eq'; img.style.left = Math.min(94, Math.max(6, x * 100)) + '%'; pista.append(img); };
        pon(eL, pl / 2);
        pon(eV, 1 - pv / 2);
        fila.append(pista);
        q.append(fila);
      }
    }
    // 21-dic (Andrés): FINAL va de última, después de Kalshi y Polymarket (que son solo referencia)
    const filaFinal = [];
    for (const f of g.fuentes) {
      const fila = el('div', 'an-fila' + (f.n === 'FINAL' ? ' final' : ''));
      const [corto] = FILA_QUIEN[f.n] || [f.n];
      fila.append(el('span', 'an-et', corto));
      const partes = f.p.length === 3
        ? [[f.p[0], C_LOC, `${pct0(f.p[0])}`], [f.p[1], C_EMP, `E ${pct0(f.p[1])}`], [f.p[2], C_VIS, `${pct0(f.p[2])}`]]
        : [[f.p[0], C_LOC, `${g.cod ? g.cod[0] : ''} ${pct0(f.p[0])}`], [1 - f.p[0], C_VIS, `${g.cod ? g.cod[1] : ''} ${pct0(1 - f.p[0])}`]];
      fila.append(barraApilada(partes, f.n === 'FINAL' ? 30 : 24));
      if (f.n === 'FINAL') filaFinal.push(fila); else q.append(fila);
    }
    if (g.kalshi && g.kalshi.p && (g.kalshi.vol >= KS_MIN || esBei(g.deporte))) {   // 19-dic: Kalshi (dinero real): referencia aparte, no entra en FINAL
      const k = g.kalshi.p;
      const fila = el('div', 'an-fila an-ks-fila');
      fila.append(el('span', 'an-et', 'Kalshi'));
      fila.append(barraApilada(k.length === 3
        ? [[k[0], C_LOC, pct0(k[0])], [k[1], C_EMP, `E ${pct0(k[1])}`], [k[2], C_VIS, pct0(k[2])]]
        : [[k[0], C_LOC, `${g.cod ? g.cod[0] : ''} ${pct0(k[0])}`], [k[1], C_VIS, `${g.cod ? g.cod[1] : ''} ${pct0(k[1])}`]], 24));
      q.append(fila);
    }
    if (g.poly && g.poly.p && g.poly.vol >= PM_MIN) {   // 21-dic: Polymarket, igual que Kalshi: referencia aparte
      const k = g.poly.p;
      const fila = el('div', 'an-fila an-ks-fila');
      fila.append(el('span', 'an-et', 'Polymarket'));
      fila.append(barraApilada(k.length === 3
        ? [[k[0], C_LOC, pct0(k[0])], [k[1], C_EMP, `E ${pct0(k[1])}`], [k[2], C_VIS, pct0(k[2])]]
        : [[k[0], C_LOC, `${g.cod ? g.cod[0] : ''} ${pct0(k[0])}`], [k[1], C_VIS, `${g.cod ? g.cod[1] : ''} ${pct0(k[1])}`]], 24));
      q.append(fila);
    }
    if (g.espn && g.espn.p) {   // 21-dic: pronóstico del modelo de ESPN (BPI/FPI): referencia aparte, no entra en FINAL
      const k = g.espn.p;
      const fila = el('div', 'an-fila an-ks-fila');
      fila.append(el('span', 'an-et', 'ESPN'));
      fila.append(barraApilada([[k[0], C_LOC, `${g.cod ? g.cod[0] : ''} ${pct0(k[0])}`], [k[1], C_VIS, `${g.cod ? g.cod[1] : ''} ${pct0(k[1])}`]], 24));
      q.append(fila);
    }
    for (const f of filaFinal) q.append(f);
    if (g.tres) q.append(leyendaColor([[C_LOC, g.local], [C_EMP, 'Empate'], [C_VIS, g.visita]]));
    const mv = movimientoTxt(g.local, g.visita, g);
    if (mv) q.append(el('p', 'an-mov ' + mv.c, 'Pinnacle: ' + mv.t));
    // 2. valor esperado
    const ve = el('section', 'an-bloque');
    if (g.sin_pinnacle || yaEmpezoG(g)) ve.hidden = true;   // sin Pinnacle, o con el juego empezado, no hay valor que mostrar
    ve.append(el('h4', '', 'Valor en todas las casas'));
    const lim = Math.max(0.08, ...g.valor.map((x) => Math.abs(x.ev)));
    for (const x of g.valor) {
      const fila = el('div', 'an-ev');
      const nx = el('span', 'an-ev-n'); const nb = el('b', ''), sm = el('small', '', `${x.casa} ${x.cuota.toFixed(2)}`);
      const cs = conSello(g, selDK(x.apuesta), x.meta && x.meta.lado); if (x.casa === 'TriunfoBet') sm.prepend(logoTB()); cs.lastChild.append(sm); nb.append(cs); nx.append(nb); fila.append(nx);
      const pista = el('div', 'an-pista');
      const barra = el('span', x.ev >= 0.03 ? 'si' : x.ev > 0 ? 'casi' : 'no');
      const w = (Math.abs(x.ev) / lim) * 50;
      barra.style.width = w + '%';
      barra.style.left = x.ev >= 0 ? '50%' : (50 - w) + '%';
      const meta = el('i', 'meta'); meta.style.left = (50 + (0.03 / lim) * 50) + '%';
      pista.append(barra, meta);
      fila.append(pista, el('b', x.ev >= 0.03 ? 'pos' : x.ev > 0 ? 'casi' : 'neg', F.pcts(x.ev)));
      ve.append(fila);
    }
    if (!g.valor.length) ve.append(el('p', 'nota', 'Sin cuotas cargadas todavía.'));
    // 3. lo esencial, arriba: fichas con los números y, debajo, lo que hay que saber (bajas, señal del motor…)
    const resumen = el('section', 'an-esencial');
    const fichas = el('div', 'an-fichas');
    const ficha = (v, t, c, cls) => { const d = el('div', 'an-ficha ' + (cls || '')); if (c) d.style.setProperty('--c', c); d.append(el('b', '', v), el('span', '', t)); fichas.append(d); };
    const colFav = g.favorito === g.local ? C_LOC : g.favorito === g.visita ? C_VIS : C_EMP;
    ficha(pct0(g.p_fav), g.favorito === 'Empate' ? 'Empate' : `Gana ${g.favorito}`, colFav);
    // 21-dic: hándicap y total salen del mercado (Pinnacle sin margen), igual que el ganador; el motor solo cuando no hay
    const delMer = (m) => { const xs = (g.valor || []).filter((x) => x.meta && x.meta.m === m && x.p != null); return g.tres || !xs.length ? null : xs.reduce((a, b) => (b.p > a.p ? b : a)); };
    const mh = delMer('hcp'), mt = delMer('tot');
    if (mh) ficha(pct0(mh.p), `Cubre ${mh.apuesta}`, mh.meta.lado === 'l' ? C_LOC : C_VIS);
    else if (g.hcp && g.hcp.tramos) {
      const pl = g.hcp.tramos.filter((t) => t.c === 'l' || t.c === 'vc').reduce((s2, t) => s2 + t.p, 0), pp = g.hcp.tramos.filter((t) => t.c === 'push').reduce((s2, t) => s2 + t.p, 0);
      const pvi = 1 - pl - pp, L = g.hcp.linea, sg = (x) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${Math.abs(x)}`;
      if (pl >= pvi) ficha(pct0(pl), `Cubre ${g.cod[0]} ${sg(L)} (motor)`, C_LOC); else ficha(pct0(pvi), `Cubre ${g.cod[1]} ${sg(-L)} (motor)`, C_VIS);
    }
    if (mt) ficha(pct0(mt.p), `${mt.meta.lado === 'o' ? 'Más' : 'Menos'} de ${mt.meta.linea}`, mt.meta.lado === 'o' ? C_MAS : C_MENOS);
    else if (g.total && g.total.linea) { const o = g.total.over >= g.total.under; ficha(pct0(o ? g.total.over : g.total.under), `${o ? 'Más' : 'Menos'} de ${g.total.linea} (motor)`, o ? C_MAS : C_MENOS); }
    if (g.tres && g.extras && g.extras.o25 != null) {
      const o = g.extras.o25 >= 0.5; ficha(pct0(o ? g.extras.o25 : 1 - g.extras.o25), `${o ? 'Más' : 'Menos'} de 2.5 goles`, o ? C_MAS : C_MENOS);
      const am2 = g.extras.ambos >= 0.5; ficha(pct0(am2 ? g.extras.ambos : 1 - g.extras.ambos), am2 ? 'Ambos anotan' : 'No anotan ambos', am2 ? C_MAS : C_MENOS);
    }
    if (m && !yaEmpezoG(g)) ficha(F.pcts(m.ev), `Mejor valor: ${selDK(m.apuesta)} a ${m.cuota.toFixed(2)} en ${m.casa}`, null, m.ev >= 0.03 ? 'si' : m.ev > 0 ? 'casi' : 'no');
    resumen.append(fichas);
    const yaEsta = /^(Gana |Lo más probable es|Hándicap |Total |Mejor valor esperado|Apuesta con valor|Goles esperados|Marcador más probable|.*\(sin señal\))/;
    const deBaja = (l) => (String(l).match(/^Baja importante en [^:]+:/) || [])[0];
    const otras = (g.pocas || []).filter((l, i, xs) => !yaEsta.test(l) && !(deBaja(l) && xs.slice(i + 1).some((q) => deBaja(q) === deBaja(l))));   // de cada equipo, la última
    if (otras.length) { const ul = el('ul', 'an-pocas'); for (const l of otras) ul.append(el('li', /^Baja/.test(l) ? 'baja' : '', l)); resumen.append(ul); }
    const conVivo = enCurso(g), conFin = !conVivo && terminoG(g);   // 26-dic (Andrés): al terminar no se borra, queda como «Final»
    if (conVivo || conFin) panel('viv', conFin ? 'Final' : 'En vivo', cajaVivo(g));
    panel('res', 'Resumen', resumen, g.id && fDia !== 'ayer' ? botonIA(g) : null, q, avisoAli(g), bloqueTB(g), ve, bloqueAlineacion(g), bloqueDescanso(g), bloqueArbitros(g), g.tres ? null : bloqueKalshi(g));
    // goles (fútbol) o puntos: hándicap, total y clima
    const h = el('section', 'an-bloque');
    if (g.hcp) {
      h.append(el('h4', '', `Hándicap ${g.cod[0]} ${g.hcp.linea > 0 ? '+' : ''}${g.hcp.linea}: cómo termina el margen`));
      const col = { v: C_VIS, l: C_LOC, lc: 'color-mix(in srgb, var(--bl) 50%, #15171c)', vc: 'color-mix(in srgb, var(--bv) 50%, #15171c)', push: C_EMP };
      h.append(barraApilada(g.hcp.tramos.map((t) => [t.p, col[t.c]]), 40));
      const ul = el('ul', 'an-leyenda');
      for (const t of g.hcp.tramos) { const li = el('li', '', `${t.n}: ${pct0(t.p)}`); li.style.setProperty('--c', col[t.c]); ul.append(li); }
      h.append(ul);
    } else if (g.tres && g.extras && g.extras.o25 != null) {
      const x = g.extras;
      h.append(el('h4', '', 'Goles'));
      // 20-dic (Andrés): los escudos con los goles esperados de cada uno
      if (x.xg) {
        const fx = el('div', 'an-xg');
        const lado = (n, v, cls) => { const d = el('span', 'an-xg-eq ' + cls); const e = escudoEq(n); if (e) { e.className = 'an-xg-logo'; d.append(e); } else d.append(el('span', 'an-xg-n', n)); d.append(el('b', '', nf(2).format(v))); d.title = n; return d; };
        fx.append(lado(g.local, x.xg[0], 'l'), el('span', 'an-xg-t', 'goles esperados'), lado(g.visita, x.xg[1], 'v'));
        h.append(fx);
      }
      for (const [t, p] of [['Más de 1.5', x.o15], ['Más de 2.5', x.o25], ['Más de 3.5', x.o35], ['Ambos anotan', x.ambos]]) {
        const fila = el('div', 'an-fila');
        fila.append(el('span', 'an-et', t));
        fila.append(barraApilada([[p, C_MAS, `sí ${pct0(p)}`], [1 - p, C_MENOS, `no ${pct0(1 - p)}`]], 24));
        h.append(fila);
      }
      h.append(el('h5', 'an-h5', 'Marcadores más probables'));
      const mc = el('div', 'an-marcs');
      x.marcadores.forEach((m2, i) => { const d = el('div', i ? '' : 'uno'); d.append(el('b', '', m2[0].replace('-', ' – ')), el('span', '', pct0(m2[1]))); mc.append(d); });
      h.append(mc);
    }
    const t = el('section', 'an-bloque');
    if (g.tres && g.goles) {
      t.append(el('h4', '', `Goles totales${g.extras && g.extras.fuente === 'Pinnacle' ? ' (según Pinnacle)' : g.extras && g.extras.fuente === 'ligas' ? ' (ligas y Pinnacle)' : ' (motor)'}`));
      t.append(histograma(g.goles, 2.5, 'goles'));
      t.append(el('p', 'an-ley', `2 o menos: ${pct0(1 - g.extras.o25)} · 3 o más: ${pct0(g.extras.o25)}`));
    } else if (g.total && g.total.hist) {
      t.append(el('h4', '', `Total de ${unidadTotal(g)} según el motor${g.total.linea ? ': línea ' + g.total.linea : ''}`));
      t.append(histograma(g.total.hist, g.total.linea, unidadTotal(g)));
      if (g.total.linea) {
        const r = el('p', 'an-ou');
        r.append(el('b', 'u', `Menos ${pct0(g.total.under)}`), el('b', 'o', `Más ${pct0(g.total.over)}`));
        t.append(r);
      }
    }
    const gr2 = el('div', 'an-grid');
    for (const b of [h, t]) if (b.childElementCount) gr2.append(b);
    let mm_ = null;
    if (!g.tres && g.marcador) {
      mm_ = el('section', 'an-bloque'); mm_.append(el('h4', '', 'Marcador medio'));
      const fx = el('div', 'an-xg');
      const lado = (n, v, cls) => { const d = el('span', 'an-xg-eq ' + cls), e = escudoEq(n); if (e) { e.className = 'an-xg-logo'; d.append(e); } else d.append(el('span', 'an-xg-n', nomCorto(g, n))); d.append(el('b', '', String(Math.round(v)))); d.title = n; return d; };
      fx.append(lado(g.local, g.marcador[0], 'l'), el('span', 'an-xg-t', `total esperado ${nf(1).format(g.total_esp)}`), lado(g.visita, g.marcador[1], 'v')); mm_.append(fx);
    } else if (g.tres && sub && !(g.extras && g.extras.xg)) { mm_ = el('section', 'an-bloque'); mm_.append(el('p', 'an-sub', sub)); }
    panel('gol', { goles: 'Goles', carreras: 'Carreras' }[unidadTotal(g)] || 'Puntos', mm_, gr2.childElementCount ? gr2 : null, bloqueClima(g));
    // forma: rachas, últimos 5 y enfrentamientos
    let rachas = null;
    if ((g.rachas || []).length) {
      rachas = el('div', 'an-rachas');
      rachas.append(el('h4', '', 'Rachas'));
      const ul = el('ul', '');
      for (const r of g.rachas) {
        const li = el('li', r.signo > 0 ? 'pos' : 'neg');
        li.append(el('b', '', r.eq), document.createTextNode(`: ${r.n} ${r.tipo}`));
        ul.append(li);
      }
      rachas.append(ul);
    }
    panel('for', 'Forma', bloqueLlegan(g), bloquePosiciones(g), rachas, bloqueForma(g), bloqueProximos(g));
    // estadísticas: las de liga (fútbol) o los datos de los equipos
    let datos = null;
    if (g.datos && g.datos.length) {
      datos = el('div', 'an-datos');
      for (const x of g.datos) datos.append(...tablaDatos(x, g));
    }
    panel('est', 'Estadísticas', bloqueEstad(g), datos);
    // mercado: hacia dónde se mueve y otros mercados
    const armaMer = (q) => {
      const mk = q.doble ? null : mercadoDe(q.local, q.visita) || mercadoPin(q);   // el mercado va por equipos: es el del primer juego
      let smk = null;
      if (mk) {
        smk = el('section', 'an-bloque mk-sec');
        smk.append(el('h4', '', '¿A dónde va el mercado?'), bloqueMercado(mk, q));
      }
      return [bloqueRecDinero(q), bloqueClaro(q, mk), smk, bloqueFuentesMer(q), bloqueDinero(q), bloqueOtrosMercados(q)].filter(Boolean);   // 21-dic: primero la gráfica de siempre
    };
    // 26-dic (Andrés: «¿por qué no veo mayor detalle en el mercado de fútbol?»): al empezar el juego las fuentes lo quitan; se usa la foto de antes
    if (conVivo || conFin) {
      const c = el('div', 'mer-foto'), pon = (f) => { c.replaceChildren(...(f ? conFoto(f, () => armaMer(f.g)) : armaMer(g))); if (!c.childElementCount) c.append(el('p', 'nota', 'Este juego no tiene datos de mercado guardados.')); };
      const f = fotoHoy(g);
      if (f) pon(f);
      else { c.append(el('p', 'nota', 'Cargando el mercado…')); traerFotoHoy(g).then(pon); }
      panel('mer', 'Mercado', c);
    } else panel('mer', 'Mercado', ...armaMer(g));
    // jugadores: bajas y líneas por jugador
    const jx = jugadoresDe(g.local, g.visita);
    const jb = jx ? bloqueBajas(jx) : null, ja = jx ? bloqueJugadores(jx, g.deporte, g.id) : null;
    const jal = bloqueAli(g); if (!conVivo || jal) setTimeout(() => seguro(onceFutbol, g), 50);
    let sel = null;
    if (ja) {   // dentro de la pestaña las líneas van abiertas, en su hoja; con bajas también, un botón cambia de una a otra
      ja.open = true; ja.classList.add('pj-plano');
    }
    const vis = [['x', 'Alineación', () => sec.querySelector('.ali')], ['b', 'Bajas', () => jb], ['a', 'Apuestas', () => ja]].filter(([k]) => ({ x: jal, b: jb, a: ja })[k]);
    const sec = el('div', 'an-jug');
    for (const q of [jal, jb, ja]) if (q) sec.append(q);
    if (vis.length > 1) {
      sel = el('div', 'pj-seg an-seg');
      const ver = (k) => { for (const [q, , n] of vis) n().hidden = q !== k; for (const b of sel.children) b.setAttribute('aria-pressed', String(b.dataset.k === k)); };
      for (const [k, nom] of vis) { const b = el('button', '', nom); b.type = 'button'; b.dataset.k = k; b.addEventListener('click', () => { jugVista = k; ver(k); }); sel.append(b); }
      ver(vis.some(([k]) => k === jugVista) ? jugVista : vis[0][0]);
      sec.prepend(sel);
    }
    panel('jug', 'Jugadores', sec.childElementCount ? sec : null);
    // barra de pestañas: la última elegida queda abierta al abrir otro juego
    const barra = el('div', 'an-tabs');
    barra.setAttribute('role', 'tablist');
    barra.setAttribute('aria-label', 'Partes del análisis');
    const cuerpo = el('div', 'an-paneles');
    const abrir = (k) => {
      for (const b of barra.children) b.setAttribute('aria-selected', String(b.dataset.k === k));
      for (const pn of cuerpo.children) pn.hidden = pn.dataset.k !== k;
    };
    const ini = (conVivo || conFin) && anTab === 'res' ? 'viv' : paneles.some(([k]) => k === anTab) ? anTab : 'res';
    for (const [k, nom, hijos] of paneles) {
      const b = el('button', 'an-tab');
      b.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">${ICONO_TAB[k] || ''}</svg>`;
      b.append(el('span', '', nom));
      b.type = 'button';
      b.dataset.k = k;
      b.setAttribute('role', 'tab');
      b.addEventListener('click', () => {
        anTab = k;
        abrir(k);
        if (k === 'viv') detallesVivo();
        // si la barra quedó arriba de la pantalla, se vuelve al inicio de la tarjeta
        const alto = (($('.indice') || {}).offsetHeight || 0) + barra.offsetHeight, y = cuerpo.getBoundingClientRect().top;
        if (y < alto) window.scrollTo({ top: window.scrollY + y - alto, behavior: 'instant' });
      });
      barra.append(b);
      const pn = el('div', 'an-panel');
      pn.dataset.k = k;
      pn.setAttribute('role', 'tabpanel');
      pn.append(...hijos);
      cuerpo.append(pn);
    }
    {   // lo que hay que saber antes del partido abre Resumen; así las pestañas quedan siempre pegadas al cartel
      const res = [...cuerpo.children].find((x) => x.dataset.k === 'res');
      if (res) res.prepend(...[...a.children].slice(1));
    }
    if (paneles.length > 1) a.append(barra);
    a.append(cuerpo);
    abrir(ini);
    // la pestaña abierta queda a la vista dentro de la barra (si está más a la derecha)
    requestAnimationFrame(() => {
      const b = barra.querySelector('[aria-selected="true"]');
      if (b && b.offsetLeft + b.offsetWidth > barra.clientWidth) barra.scrollLeft = b.offsetLeft - 8;
    });
    return a;
  };
  // Movimiento de Pinnacle desde la primera foto (el dinero fuerte mueve esa línea)
  const movimientoDe = (local, visita) => {
    for (const l of (PR && PR.ligas) || []) {
      const p = l.partidos.find((x) => x.local === local && x.visita === visita);
      if (p) return p;
    }
    return null;
  };
  const movimientoTxt = (local, visita, g) => {
    const p = movimientoDe(local, visita);
    if (!p) return null;
    // 1-ene: la tarjeta puede tener un precio de Pinnacle más nuevo que precios.json (decía «subió a 77 %» con 74 % al lado)
    const M = g && ((g.fuentes || []).find((f) => /^Mercado/.test(f.n)) || {}).p;
    const aho = (l) => (!M ? l.p : l.clave === g.local ? M[0] : l.clave === g.visita ? (g.tres ? M[2] : 1 - M[0]) : g.tres ? M[1] : l.p);
    const ls = p.lados.filter((l) => l.mov != null).map((l) => (l.p_apertura != null && aho(l) != null ? { ...l, p: aho(l), mov: aho(l) - l.p_apertura } : l));
    if (!ls.length) return null;
    const desde = new Date(p.desde).toLocaleString('es-VE', { weekday: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'America/Caracas' }).replace(AMPM, '\u00a0$1m');
    const top = [...ls].sort((a, b) => b.mov - a.mov)[0];
    if (top.mov < 0.015) return { t: `Mercado estable: Pinnacle casi no ha movido la línea (desde el ${desde})`, c: '' };
    return { t: `El mercado se mueve hacia ${top.nombre}: Pinnacle lo subió de ${pct0(top.p_apertura)} a ${pct0(top.p)} (desde el ${desde})`, c: 'sube' };
  };
  const hora_ = (iso) => new Date(iso).toLocaleString('es-VE', { weekday: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', hour12: true, timeZone: 'America/Caracas' }).replace(/\s?([ap])\.\s?m\./i, '\u00a0$1m');
  const h12 = (t) => { const [h, m] = String(t).split(':'); return `${+h % 12 || 12}:${m}\u00a0${+h < 12 ? 'am' : 'pm'}`; };
  const BANDERA = { 'Inglaterra': '🏴󠁧󠁢󠁥󠁮󠁧󠁿', 'España': '🇪🇸', 'Alemania': '🇩🇪', 'Italia': '🇮🇹', 'Francia': '🇫🇷', 'Países Bajos': '🇳🇱',
    'Grecia': '🇬🇷', 'Bélgica': '🇧🇪', 'Austria': '🇦🇹', 'Dinamarca': '🇩🇰', 'Argentina': '🇦🇷', 'Brasil': '🇧🇷', 'México': '🇲🇽', 'Japón': '🇯🇵',
    'Turquía': '🇹🇷', 'Portugal': '🇵🇹', 'Escocia': '🏴󠁧󠁢󠁳󠁣󠁴󠁿', 'Suiza': '🇨🇭', 'Polonia': '🇵🇱', 'Arabia Saudita': '🇸🇦', 'Australia': '🇦🇺',
    'Champions League': '🇪🇺', 'Europa League': '🇪🇺', 'Conference League': '🇪🇺', NFL: '🇺🇸', NBA: '🇺🇸', NCAAB: '🇺🇸', NCAAF: '🇺🇸', NHL: '🇺🇸', LVBP: '🇻🇪', LIDOM: '🇩🇴', LMP: '🇲🇽' };
  const bandera = (liga) => BANDERA[liga.split(' · ')[0]] || BANDERA[liga] || '';
  // escudos de ESPN (datos/logos.json, lo arma mercado.py); si no hay o no carga, queda la bandera
  let LG = null;
  // 22-dic: colores de cada equipo (datos/colores.json) para los carteles de partido
  let COL = null;
  const rgbDe = (h) => [1, 3, 5].map((i) => parseInt(String(h).slice(i, i + 2), 16));
  const lumDe = (h) => { const [r, g, b] = rgbDe(h); return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255; };
  const lejosDe = (a, b) => { const x = rgbDe(a), y = rgbDe(b); return Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]); };
  // el color principal, salvo que sea casi negro, casi blanco o casi igual al del rival: entonces el alterno
  const tonoEq = (n, rival) => {
    const cs = ((COL && COL[n]) || []).filter((c) => /^#[0-9a-f]{6}$/i.test(c));
    if (!cs.length) return '#3a3f4a';
    const sirve = (c) => lumDe(c) > 0.05 && lumDe(c) < 0.86 && (!rival || lejosDe(c, rival) > 90);
    return cs.find(sirve) || cs.find((c) => lumDe(c) > 0.05 && lumDe(c) < 0.86 && !rival) || '#59606c';
  };
  // para barras con texto blanco encima: ni muy claro (se oscurece) ni casi negro (se aclara)
  const mezclaHex = (a, b, k) => '#' + rgbDe(a).map((x, i) => Math.round(x * (1 - k) + rgbDe(b)[i] * k).toString(16).padStart(2, '0')).join('');
  const paraBarra = (c) => {
    let x = c;
    for (let i = 0; i < 12 && lumDe(x) > 0.4; i++) x = mezclaHex(x, '#000000', 0.1);
    for (let i = 0; i < 12 && lumDe(x) < 0.16; i++) x = mezclaHex(x, '#ffffff', 0.08);
    return x;
  };
  const coloresBarra = (g) => {
    const [l, v] = coloresDe(g).map(paraBarra);
    return lejosDe(l, v) > 70 ? [l, v] : [l, lejosDe(l, '#7c8598') > 70 ? '#7c8598' : '#a3472f'];
  };
  const coloresDe = (g) => { const l = tonoEq(g.local); return [l, tonoEq(g.visita, l)]; };
  const horaCorta = (g) => {
    if (g.sin_hora) return F.dia(String(g.inicio).slice(0, 10));
    const d = new Date(g.inicio), h = d.toLocaleTimeString('es-VE', { hour: 'numeric', minute: '2-digit', hour12: true, timeZone: 'America/Caracas' }).replace(/\s?([ap])\.\s?m\./i, ' $1m');
    return diaCcs(g.inicio) === diaCcs(new Date().toISOString()) ? h : `${F.dia(diaCcs(g.inicio))} ${h}`;
  };
  // cartel del partido: una mitad por equipo con su escudo grande, la liga y la hora al centro
  const cartel = (g, abajo) => {
    const [cl, cv] = coloresDe(g);
    const c = el('div', 'cartel');
    if (g.id && fDia !== 'ayer' && (enCurso(g) || terminoG(g))) c.dataset.viv = g.id;   // terminado también: el resultado, no el porcentaje de antes
    c.style.setProperty('--cl', cl); c.style.setProperty('--cv', cv);
    for (const [k, n] of [['l', g.local], ['v', g.visita]]) {
      const m = el('div', 'cartel-m cartel-' + k);
      const e = escudoEq(n);
      const ini = el('span', 'cartel-ini', n.split(' ').map((w) => w[0]).join('').slice(0, 2).toUpperCase());
      if (e) { e.className = 'cartel-esc'; e.addEventListener('error', () => m.append(ini)); m.append(e); } else m.append(ini);
      c.append(m);
    }
    const ce = el('div', 'cartel-c');
    const lg = el('span', 'cartel-liga'); lg.append(marcaLiga(g.liga)); ce.append(lg);
    ce.append(el('b', '', horaCorta(g)));
    c.append(ce);
    const p = el('div', 'cartel-p');
    const pl = g.p_fav == null ? null : (g.fuentes || []).find((f) => f.n === 'FINAL');
    const pp = pl ? (pl.p.length === 3 ? [pl.p[0], pl.p[2]] : [pl.p[0], 1 - pl.p[0]]) : [null, null];
    [[g.local, pp[0]], [g.visita, pp[1]]].forEach(([n, x], i) => { const w = el('div', i ? 'v' : 'l'); if (x != null && !abajo) w.append(el('b', '', pct0(x))); w.append(el('span', '', n)); const lv = el('small', 'cartel-lv', i ? 'Visitante' : 'Local'); if (!i) lv.prepend(casita()); w.append(lv); p.append(w); });
    c.append(p);
    if (c.dataset.viv) seguro(ponVivo, c);
    return c;
  };
  const escudoImg = (url, cls) => {
    const i = el('img', cls);
    i.src = String(url).replace(/^http:/, 'https:'); i.alt = ''; i.loading = 'lazy'; i.decoding = 'async';
    return i;
  };
  const marcaLiga = (liga) => {
    const u = LG && LG.ligas ? LG.ligas[liga] : null;
    const b = bandera(liga);
    if (!u) return el('span', 'an-bandera', b);
    const i = escudoImg(u, 'escudo escudo-liga');
    i.addEventListener('error', () => i.replaceWith(el('span', 'an-bandera', b)));
    return i;
  };
  const escudoEq = (nombre) => {
    const u = LG && LG.equipos ? LG.equipos[nombre] : null;
    if (!u) return null;
    const i = escudoImg(u, 'escudo escudo-eq');
    i.addEventListener('error', () => i.remove());
    return i;
  };
  // cabecera: los escudos reales de la liga elegida (o de las ligas del deporte) sobre la cancha
  const LIGA_DEP = { NBA: ['NBA'], NFL: ['NFL'], NHL: ['NHL'], NCAAB: ['NCAAB'], NCAAF: ['NCAAF'], LVBP: ['LVBP'], LIDOM: ['LIDOM'], LMP: ['LMP'], MLB: ['MLB'] };
  const elegirDep = (d) => { if (d === dep) return; dep = d; fLiga = ''; pintar(); };
  const pintarBarraDep = () => {
    const fam = famDe(dep), sub = $('#dep-ligas'), ls = tabActual === 'posiciones' ? null : FAMILIA[fam];   // en posiciones, las ligas ya van sobre la tabla
    document.querySelectorAll('.deportes button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.dep === fam)));
    sub.hidden = !ls; document.body.classList.toggle('con-ligas', !!ls);
    if (ls && (sub.dataset.fam !== fam || !sub.querySelector('img'))) {
      sub.dataset.fam = fam; sub.setAttribute('aria-label', `Ligas de ${fam}`); sub.replaceChildren();
      for (const d of [fam, ...ls]) {
        const b = el('button', ''), u = d !== fam && LG && LG.ligas ? LG.ligas[d] : null; b.type = 'button'; b.dataset.dep = d;
        if (u) { const i = escudoImg(u, 'dep-logo'); i.loading = 'eager'; i.addEventListener('error', () => i.remove()); b.append(i); }
        b.append(document.createTextNode(d === fam ? 'Todas' : d)); b.addEventListener('click', () => elegirDep(d)); sub.append(b);
      }
    }
    sub.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.dep === dep)));
    for (const f of [document.querySelector('.deportes'), sub]) {   // el elegido queda completo a la vista
      const b = f.querySelector('[aria-pressed="true"]');
      if (b && f.scrollWidth > f.clientWidth) f.scrollTo({ left: b.offsetLeft - f.offsetLeft - (f.clientWidth - b.offsetWidth) / 2, behavior: 'smooth' });
    }
  };
  const PRINCIPALES = ['Champions League', 'Inglaterra · Premier League', 'España · LaLiga', 'Italia · Serie A', 'Alemania · Bundesliga', 'Francia · Ligue 1', 'Europa League'];
  const pintarFondoLiga = () => {
    const caja = $('#cancha-logos');
    if (!caja) return;
    caja.replaceChildren();
    {   // 21-dic: la portada es el partido destacado (un pick vivo o, si no, el juego de hoy con más dinero negociado)
      const vivo = (PD && PD.ahora ? PD.ahora : []).find((x) => ['oro', 'dale'].includes(x.cat) && x.juego && enDep(x.deporte) && tienePick((JA && JA.juegos ? JA.juegos : []).find((q) => q.id === x.juego) || {}));
      const hoy = (JA && JA.juegos ? JA.juegos : []).filter((g) => enDep(g.deporte) && !yaEmpezoG(g) && escudoEq(g.local) && escudoEq(g.visita));
      const vol = (g) => ((g.kalshi && g.kalshi.vol) || 0) + ((g.poly && g.poly.vol) || 0);
      const cerca = hoy.filter((g) => new Date(g.inicio) - new Date() < 20 * 3600e3);
      const g = (vivo && hoy.find((x) => x.id === vivo.juego)) || (cerca.length ? cerca : hoy).slice().sort((a, b) => vol(b) - vol(a))[0];
      const viejo = document.getElementById('destacado'); if (viejo) viejo.remove();
      document.body.classList.toggle('con-destacado', !!g);
      if (g) {
        const [cl, cv] = coloresDe(g);
        caja.style.setProperty('--cl', cl); caja.style.setProperty('--cv', cv);
        caja.dataset.n = 'd';
        for (const [k, n] of [['l', g.local], ['v', g.visita]]) { const e = escudoEq(n); e.className = 'dest-esc esc-' + k; caja.append(el('div', 'dest-m dest-' + k), e); }
        const b = el('button', 'destacado'); b.id = 'destacado'; b.type = 'button';
        b.append(el('span', '', vivo ? 'Pick de ahora' : 'Partido destacado'), el('br'), document.createTextNode(`${g.local} – ${g.visita}, ${horaCorta(g)}`));
        b.addEventListener('click', () => abrirJuego(g.id));
        document.querySelector('.cancha-contenido').append(b);
        return;
      }
    }
    const url = (l) => (LG && LG.ligas_osc && LG.ligas_osc[l]) || (LG && LG.ligas && LG.ligas[l]) || null;
    let ls = [];
    if (fLiga && url(fLiga)) ls = [fLiga];
    else if (LIGA_DEP[dep] || FAMILIA[dep]) ls = LIGA_DEP[dep] || FAMILIA[dep].slice(0, 3);
    else if (dep === 'Fútbol' || dep === 'Todos') {
      // las ligas que juegan hoy o mañana, las grandes primero
      const hay = new Set((JA && JA.juegos ? JA.juegos : []).filter((g) => enDep(g.deporte) && !yaEmpezoG(g)).map((g) => g.liga));
      const orden = [...(dep === 'Todos' ? ['NBA', 'NFL', 'NHL'] : []), ...PRINCIPALES, ...[...hay].sort()];
      ls = [...new Set(orden)].filter((l) => hay.has(l) && url(l)).slice(0, dep === 'Todos' ? 4 : 3);
    }
    ls = ls.filter(url);
    document.body.classList.toggle('con-logos', ls.length > 0);
    caja.dataset.n = String(ls.length);
    for (const l of ls) {
      const i = escudoImg(url(l), 'cancha-logo' + (LG.ligas_osc && LG.ligas_osc[l] ? '' : ' claro'));   // sin versión oscura: sobre placa blanca
      i.addEventListener('error', () => { i.remove(); if (!caja.childElementCount) document.body.classList.remove('con-logos'); });
      caja.append(i);
    }
  };
  // «Local ⌂ vs Visita» con sus escudos
  const partidoConEscudos = (visita, local) => {
    const f = document.createDocumentFragment();
    for (const n of [local, visita]) {
      const w = el('span', 'eq-nombre');
      const e = escudoEq(n);
      if (e) w.append(e);
      w.append(n === local ? nomLocal(n) : n);
      f.append(w);
      if (n === local) f.append(document.createTextNode(' vs '));
    }
    return f;
  };
  const yaEmpezoG = (g) => g.en_juego || (VIVO[g.id] && VIVO[g.id].estado !== 'pre') || (g.sin_hora ? new Date(String(g.inicio).slice(0, 10) + 'T23:59:00-04:00') : new Date(g.inicio)) < new Date();
  const filaJuego = (g, foto) => {   // foto: juego de «Ayer», con la tarjeta como estaba antes de empezar
    const d = el('details', 'an-juego' + (g.apostar ? ' verde' : ''));
    d.dataset.id = g.id;
    if (foto) d.dataset.foto = '1';
    const s = el('summary', 'an-row');
    const hr = el('span', 'an-hora'), [h1, h2] = g.sin_hora ? ['—', ''] : g.doble ? ['2.º', 'juego'] : h12(new Date(g.inicio).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'America/Caracas' })).split('\u00a0');
    hr.append(el('b', '', h1)); if (h2) hr.append(el('small', '', h2));
    s.append(hr);
    if (!foto && fDia !== 'vivo') { const cp = seguro(campana, g, true); if (cp) hr.append(cp); }   // 25-dic (Andrés): la campana a la vista, sin abrir el juego
    const eq = el('span', 'an-equipos');
    // 23-dic (Andrés): al lado de cada equipo, lo que paga TriunfoBet a que gane (en fútbol, también el empate)
    const mlTB = (lado) => {
      const o = (foto || !yaEmpezoG(g)) && g.tb ? g.tb.op.find((x) => x.m === 'ml' && x.lado === lado && x.cuota) : null;
      if (!o) return null;
      const b = el('b', 'an-ml', amTB(o.cuota));
      b.title = `TriunfoBet: ${o.cuota.toFixed(2)}`;
      b.setAttribute('aria-label', `paga ${amTB(o.cuota)} en TriunfoBet`);
      return b;
    };
    // 23-dic (Andrés): cada equipo con su probabilidad en su misma línea (antes había una sola, suelta entre los dos)
    const fin = ((g.fuentes || []).find((f) => f.n === 'FINAL') || {}).p;
    const pDe = (lado) => {
      if (fin && fin.length === 3) return fin[{ l: 0, e: 1, v: 2 }[lado]];
      if (lado === 'e') return null;
      const pl = fin && fin.length ? fin[0] : g.p_fav == null ? null : g.favorito === g.local ? g.p_fav : 1 - g.p_fav;
      return pl == null ? null : lado === 'l' ? pl : 1 - pl;
    };
    const prob = (lado, fav) => el('b', 'an-p' + (fav ? ' si' : ''), pDe(lado) == null ? '' : pct0(pDe(lado)));
    // ya terminó: el marcador al lado de cada equipo (como en vivo) y la cuota que tenía baja a la línea de las etiquetas
    const rh = yaEmpezoG(g) ? finalDe(g.id) : null;
    for (const [n, lado] of [[g.local, 'l'], [g.visita, 'v']]) {
      const w = el('span', g.favorito === n ? 'fav' : '');
      const e = escudoEq(n);
      if (e) w.append(e);
      const nm = el('span', 'an-nom'); nm.append(lado === 'l' ? nomLocal(n) : n);
      w.append(nm);
      const ml = foto ? null : mlTB(lado);
      if (ml) w.append(ml);
      if (rh) { const [a, b] = lado === 'l' ? rh.res : [rh.res[1], rh.res[0]]; w.append(el('b', 'an-marc' + (a < b ? ' menos' : ''), String(a))); }
      w.append(prob(lado, g.favorito === n));
      // racha de 5 o más: flecha con el número (el detalle va en la tarjeta). 25-dic (Andrés): solo antes de empezar; junto al marcador parece la ventaja
      for (const r of (yaEmpezoG(g) ? [] : g.rachas || []).filter((x) => x.eq === n)) {
        const m = el('span', 'an-racha ' + (r.signo > 0 ? 'pos' : 'neg'), `${r.signo > 0 ? '▲' : '▼'}${r.n}`);
        m.title = `${r.n} ${r.tipo}`;
        m.setAttribute('aria-label', `${r.n} ${r.tipo}`);
        w.append(m);
      }
      eq.append(w);
    }
    if (g.tres && pDe('e') != null) {
      const w = el('span', 'an-emp'), mlE = foto ? null : mlTB('e');
      w.append(el('span', 'an-nom', 'Empate'));
      if (mlE) w.append(mlE);
      w.append(prob('e', g.favorito === 'Empate'));
      eq.append(w);
    }
    s.append(eq);
    // la etiqueta dice en qué sección de Picks está el juego (CTF, Batacazo o Pick): un juego va en una sola
    const empezo = yaEmpezoG(g);
    const pdsJ = [...(PD && PD.ahora ? PD.ahora : []).filter((x) => x.juego === g.id),
      ...(PD && PD.hist ? Object.values(PD.hist) : []).filter((h) => h.juego === g.id && cuentaPD(h))];
    const enPD = ['oro', 'dale'].map((k) => pdsJ.find((x) => x.cat === k)).find(Boolean) || (g.apostar ? null : pdsJ.find((x) => x.cat === 'bata'));
    const nomPD = enPD ? NOM_CAT[enPD.cat] : g.apostar ? 'Pick' : '';
    if (rh) s.append(el('span', 'an-chip', `Final${rh.prorroga ? ' (prórroga)' : ''}${nomPD ? ` · era ${nomPD}` : ''}`));
    else if (empezo) s.append(el('span', 'an-chip', nomPD ? `Ya empezó · era ${nomPD}` : 'Ya empezó'));
    // 19-dic: la etiqueta dice dónde está en Picks: el pick (TriunfoBet), «Otras casas» (informativo) o «Se cayó»
    else if (enPD) {
      const cayo = enPD.estado === 'retirado';
      const tbOk = jugableTB(enPD.casa, enPD.tb || tbDe(g, enPD.meta), enPD.en_tb);
      s.append(el('span', 'an-chip ' + (cayo ? 'an-cayo' : tbOk ? 'si an-' + enPD.cat : 'an-otras'),
        cayo ? `Se cayó · era ${nomPD}` : tbOk ? `${nomPD} · ${F.pcts(enPD.ev)}` : `Otras casas · ${F.pcts(enPD.ev)}`));
    } else if (esBei(g.deporte) && 'abr' in g) {
      s.append(el('span', 'an-chip', g.abr ? 'Con abridores' : 'Provisional: sin abridores'));
    } else if (g.mejor || !g.tb) {
      const tbOk = g.apostar && jugableTB(g.mejor.casa, tbDe(g, g.mejor.meta));
      s.append(el('span', 'an-chip ' + (tbOk ? 'si' : g.apostar ? 'an-otras' : g.mejor ? '' : 'nada'),
        g.apostar ? `${tbOk ? 'Pick' : 'Otras casas'} · ${F.pcts(g.mejor.ev)}` : g.mejor ? `Valor ${F.pcts(g.mejor.ev)}` : 'Sin cuotas'));
    }
    // TriunfoBet: su mejor valor en el juego (verde si llega a 3 %)
    if (!empezo && g.tb) {
      const xs = g.tb.op.filter((o) => o.ev != null && o.cmp !== '≤').sort((a, b) => !!a.viejo - !!b.viejo || b.ev - a.ev);
      const chip = el('span', 'an-chip an-chip-tb' + (xs[0] && tbSirve(xs[0]) ? ' si' : ''), xs[0] ? `TriunfoBet ${F.pcts(xs[0].ev)}` : 'En TriunfoBet');
      const ult = s.lastElementChild;
      if (ult && ult.classList.contains('an-chip')) { const w = el('span', 'an-chips'); s.insertBefore(w, ult); w.append(ult, chip); } else s.append(chip);
    }
    if (foto && mlTB('l')) {
      const c = el('span', 'an-chip', `TriunfoBet ${['l', ...(g.tres ? ['e'] : []), 'v'].map((k) => (mlTB(k) || {}).textContent).filter(Boolean).join(' / ')}`), ult = s.lastElementChild, w = el('span', 'an-chips');
      c.title = `Lo que pagaba a ganador: local, ${g.tres ? 'empate, ' : ''}visitante`; s.insertBefore(w, ult); w.append(ult, c);
    }
    { const o = !empezo && aliDe(g); if (o && o.l && o.v && o.l.est === 'oficial' && o.v.est === 'oficial') { const w = s.querySelector('.an-chips') || s, c = el('span', 'an-chip an-chip-ali', 'Alineación oficial'); w.append(c); } }
    {
      const [cl, cv] = coloresDe(g);
      s.style.setProperty('--cl', cl); s.style.setProperty('--cv', cv);
      const e = escudoEq(g.favorito); if (e) { e.className = 'an-agua'; e.setAttribute('aria-hidden', 'true'); s.append(e); }
    }
    d.append(s);
    if (!foto && empezo) seguro(ponVivo, d);
    d.addEventListener('toggle', () => {
      if (d.open && d.childElementCount === 1) d.append(foto ? conFoto(foto, () => { const a = tarjetaAnalisis(g); a.prepend(cajaQueSeDio(foto)); return a; }) : tarjetaAnalisis(g));
    });
    return d;
  };
  // ---- «Ayer»: la tarjeta con los datos de esa foto (los globales se cambian solo mientras se arma) y qué se dio
  const conFoto = (f, fn) => {
    const g = f.g, antes = [MK, DKS, DIN, JG, TAB, CL, DSC, EXX, PR, LA, ALI];
    MK = { juegos: f.mk ? [f.mk] : [] };
    DKS = { juegos: f.dk ? { [g.id]: f.dk } : {} };
    DIN = { ...(DIN || {}), rec: f.din ? { [g.id]: f.din } : {} };
    JG = { ...(JG || {}), juegos: f.jg ? [f.jg] : [] };
    TAB = f.tab || null;
    CL = { juegos: f.cl || {} };
    DSC = { equipos: f.dsc || {} };
    EXX = { ...(EXX || {}), arbitros: f.arb || {} };
    PR = { ligas: f.pr ? [{ partidos: [f.pr] }] : [] };
    LA = f.la ? { x: f.la } : null;
    ALI = { juegos: f.ali ? { [g.id]: f.ali } : {} };
    try { return fn(); } finally { [MK, DKS, DIN, JG, TAB, CL, DSC, EXX, PR, LA, ALI] = antes; }
  };
  // El resultado de un juego, UNO SOLO para toda la página (27-dic, Andrés: «¿cuántas veces te tengo que decir?»: en «Ayer» seguían como
  // empezados juegos que en «Hoy» ya decían Final). Primero el historial; si no está o ese juego no se califica, el marcador oficial.
  const finalDe = (id) => (AH && AH.juegos ? AH.juegos.find((x) => x.id === id && x.res) : null) || finalMarcador(id);
  const finalMarcador = (id) => {
    const r = refVivo(id); let x = VIVO[id];
    if (r && !(x && x.fin)) { const m = MV && MV.juegos ? MV.juegos[`${r.ruta}/${r.ev}`] : null; if (m) try { x = deMarcador(r, m.j); } catch (e) { x = null; } }
    return x && x.estado === 'post' && !x.susp ? { id, res: [x.l, x.v], prorroga: !!x.pro } : null;
  };
  // ¿se dio? true / false / null (push, prórroga de fútbol o sin marcador)
  const seDio = (meta, rh) => {
    if (!meta || !rh) return null;
    const [l, v] = rh.res, x = meta.lado;
    if (rh.prorroga) return ['ml', '1x2'].includes(meta.m) ? x === 'e' : null;   // fútbol: a los 90' fue empate
    if (meta.m === 'ml' || meta.m === '1x2') return x === 'l' ? l > v : x === 'v' ? v > l : l === v;
    const d = meta.m === 'hcp' ? (l - v + meta.linea) * (x === 'l' ? 1 : -1) : meta.m === 'tot' ? (l + v - meta.linea) * (x === 'o' ? 1 : -1) : null;
    return d ? d > 0 : null;
  };
  // lo que decía cada parte de la tarjeta y si se dio: [clave, qué es, apuesta, ok, unidades]
  const loQueDecia = (f) => {
    const g = f.g, rh = finalDe(g.id), out = [];
    const u = (ok, c) => (ok == null || !c ? null : ok ? c - 1 : -1);
    const mas = (m) => { const xs = (g.valor || []).filter((x) => x.meta && x.meta.m === m && x.p != null); return xs.length ? xs.reduce((a, b) => (b.p > a.p ? b : a)) : null; };
    const pon = (k, t, ap, meta, c) => { const ok = seDio(meta, rh); out.push([k, t, ap, ok, u(ok, c)]); };
    if (g.favorito) pon('fav', 'Favorito', `${g.favorito === 'Empate' ? 'Empate' : g.favorito} · ${pct0(g.p_fav)}`, { m: 'ml', lado: g.favorito === g.local ? 'l' : g.favorito === g.visita ? 'v' : 'e' });
    const h = g.tres ? null : mas('hcp'), t = mas('tot');
    if (h) pon('hcp', 'Hándicap', `${h.apuesta} · ${pct0(h.p)}`, h.meta);
    if (t) pon('tot', 'Total', `${t.meta.lado === 'o' ? 'Más' : 'Menos'} de ${t.meta.linea} · ${pct0(t.p)}`, t.meta);
    if (g.mejor && g.mejor.meta) pon(g.mejor.ev >= 0.03 ? 'val' : 'val0', 'Mejor valor', `${selDK(g.mejor.apuesta)} a ${g.mejor.cuota.toFixed(2)} (${F.pcts(g.mejor.ev)})`, g.mejor.meta, g.mejor.cuota);
    for (const x of (f.din && f.din.si) || []) pon('din', 'Por el dinero', `${x.apuesta} a ${x.cuota.toFixed(2)}`, x, x.cuota);
    if (f.mk && f.mk.p0 && f.mk.p) {   // a quién se fue el mercado (ganador), si se movió 1,5 puntos o más
      const ks = Object.keys(f.mk.p).filter((k) => f.mk.p0[k] != null).sort((a, b) => (f.mk.p[b] - f.mk.p0[b]) - (f.mk.p[a] - f.mk.p0[a])), k = ks[0];
      if (k && f.mk.p[k] - f.mk.p0[k] >= 0.015) pon('mov', 'El mercado se fue con', `${k === 'l' ? g.local : k === 'v' ? g.visita : 'Empate'} (${pct0(f.mk.p0[k])} → ${pct0(f.mk.p[k])})`, { m: 'ml', lado: k });
    }
    return out;
  };
  const marcaOk = (ok, fin) => { const i = el('i', ok == null ? '' : ok ? 'si' : 'no', ok == null ? (fin ? '=' : '·') : ok ? '✓' : '✗'); i.setAttribute('aria-label', ok == null ? (fin ? 'No cuenta' : 'Pendiente') : ok ? 'Se dio' : 'No se dio'); return i; };
  const cajaQueSeDio = (f) => {
    const g = f.g, rh = finalDe(g.id), s = el('section', 'ay-caja');
    const c = el('div', 'ay-fin');
    if (rh) {
      for (const [n, p, r] of [[g.local, rh.res[0], rh.res[1]], [g.visita, rh.res[1], rh.res[0]]]) {
        const w = el('span', p > r ? 'gana' : ''); const e = escudoEq(n); if (e) { e.className = 'mini-esc'; w.append(e); }
        const q = el('span', ''); q.append(n === g.local ? nomLocal(n) : n); w.append(q, el('b', '', String(p))); c.append(w);
      }
    } else c.append(el('span', '', 'Todavía sin marcador final'));
    s.append(c);
    const ul = el('ul', 'ay-l');
    for (const [, t, ap, ok, u] of loQueDecia(f)) {
      const li = el('li'); li.append(marcaOk(ok, rh), el('span', 'ay-t', t), el('span', 'ay-a', ap));
      if (u != null) li.append(el('b', u >= 0 ? 'pos' : 'neg', `${F.u(u)} u`));
      ul.append(li);
    }
    s.append(ul, el('p', 'nota', f.tarde ? 'Lo de abajo se guardó con el juego ya empezado.' : `Lo de abajo es como estaba a las ${hhmm(f.t)}, antes de empezar.`));
    return s;
  };
  // 26-dic (Andrés): «más amigable»: el día se ve completo de un vistazo, una fila por liga, y se abre la que interesa
  const ORDEN_DEP = ['NFL', 'NBA', ...BEIS, 'Fútbol', 'NCAAF', 'NHL', 'NCAAB', 'MLB'];
  const LIGAS_GRANDES = ['Champions League', 'Inglaterra · Premier League', 'España · LaLiga', 'Italia · Serie A', 'Alemania · Bundesliga', 'Francia · Ligue 1', 'Europa League', 'Conference League',
    'España · Copa del Rey', 'Inglaterra · FA Cup', 'Inglaterra · EFL Cup', 'Italia · Coppa Italia', 'Italia · Supercoppa', 'Alemania · DFB-Pokal', 'Francia · Coupe de France', 'Portugal · Primeira Liga',
    'Países Bajos · Eredivisie', 'Inglaterra · Championship', 'España · LaLiga 2', 'Italia · Serie B', 'Alemania · 2. Bundesliga', 'Francia · Ligue 2'];
  const tienePick = (g) => (g.apostar && g.mejor && jugableTB(g.mejor.casa, tbDe(g, g.mejor.meta))) || (PD && PD.ahora ? PD.ahora : []).some((x) => x.juego === g.id && ['oro', 'dale'].includes(x.cat) && jugableTB(x.casa, x.tb || tbDe(g, x.meta), x.en_tb));
  const porLiga = (xs) => {
    const m = new Map(), peso = (l) => { const d = ORDEN_DEP.indexOf(m.get(l)[0].deporte), i = LIGAS_GRANDES.indexOf(l); return (d < 0 ? 9 : d) * 100 + (i < 0 ? 99 : i); };
    for (const g of [...xs].sort((a, b) => new Date(a.inicio) - new Date(b.inicio))) { if (!m.has(g.liga)) m.set(g.liga, []); m.get(g.liga).push(g); }
    return [...m.keys()].sort((a, b) => m.get(b).some(tienePick) - m.get(a).some(tienePick) || peso(a) - peso(b) || a.localeCompare(b, 'es')).map((l) => [l, m.get(l)]);
  };
  const LIGA_AB = new Map();   // lo que él abrió o cerró, mientras la página siga abierta
  const grupoLiga = (liga, xs, hacer, plegar, dia) => {
    const d = el('details', 'an-grupo an-liga-g'), cab = el('summary', 'an-grupo-cab'), k = `${dia}|${liga}`, [pais, corto_] = liga.includes(' · ') ? liga.split(' · ') : ['', liga];
    const nom = el('span', 'lg-nom', corto_), n = xs.filter(tienePick).length;
    if (pais) nom.append(el('small', '', pais));
    cab.append(marcaLiga(liga), nom);
    if (n) cab.append(el('span', 'lg-pick', `${n} pick${n === 1 ? '' : 's'}`));
    cab.append(el('span', 'an-n', String(xs.length)));
    d.append(cab);
    d.llenar = () => {
      if (d.childElementCount > 1) return;
      const c = el('div', 'an-cols'), l = el('span', 'cols-loc'); l.append(casita(), document.createTextNode('local'));
      c.append(l, el('span', '', dia === ayerDia() ? 'Marcador' : 'S/TriunfoBet'), el('span', '', 'S/Análisis'));
      d.append(c, ...xs.map(hacer));
    };
    d.ids = xs.map((g) => g.id);
    d.open = LIGA_AB.has(k) ? LIGA_AB.get(k) : !plegar;
    if (d.open) d.llenar();
    cab.addEventListener('click', () => { LIGA_AB.set(k, !d.open); });
    d.addEventListener('toggle', () => { if (d.open) { d.llenar(); pintarVivos(); } });
    return d;
  };
  const PLEGAR = 10;   // con más juegos que estos y más de una liga, las ligas salen cerradas
  const pintarAyer = (caja) => {
    const dia = ayerDia(), D_ = FOTOS[dia];
    if (!D_) {
      FOTOS[dia] = 'cargando';
      leerJSON(`datos/dias/${dia}.json`).then((d) => { FOTOS[dia] = d; }).catch(() => { FOTOS[dia] = 'error'; })
        .then(() => { if (fDia === 'ayer') { seguro(pintarAnalisis); pintarFiltros(); } });
    }
    $('#an-nota').textContent = 'Cada juego como estaba antes de empezar';
    if (!FOTOS[dia].juegos) { caja.append(el('p', 'vacio', FOTOS[dia] === 'error' ? 'No hay juegos guardados de ayer.' : 'Cargando los juegos de ayer…')); return; }
    const fs = Object.values(FOTOS[dia].juegos).filter((f) => enDep(f.g.deporte) && pasaLiga(f.g.liga));
    if (!fs.length) { vacioFiltro(caja, `No hay juegos${conFiltro()}.`, (JA.juegos || []).filter((g) => enDep(g.deporte))); return; }
    const cab = el('h2', 'an-dia'); cab.append(el('span', '', etqDia(dia)), el('span', 'an-dia-n', `${fs.length} juego${fs.length === 1 ? '' : 's'}`)); caja.append(cab);
    // resumen del día: cuántas se dieron de cada cosa
    const R = new Map();
    for (const f of fs) for (const [k, t, , ok, u] of loQueDecia(f)) { if (ok == null) continue; const o = R.get(k) || { t, g: 0, p: 0, u: 0, hay: false }; o[ok ? 'g' : 'p'] += 1; if (u != null) { o.u += u; o.hay = true; } R.set(k, o); }
    if (R.size) {
      const t = el('table', 'mh-tabla mh-apretada'), th = el('thead'), tr0 = el('tr'), tb = el('tbody');
      ['Qué se dio', 'Récord', 'Acierto', 'Unid.'].forEach((h, i) => tr0.append(el('th', i ? 'n' : '', h))); th.append(tr0); t.append(th);
      for (const [k, n] of [['fav', 'Favorito'], ['hcp', 'Hándicap más probable'], ['tot', 'Total más probable'], ['val', 'Mejor valor, 3 % o más'], ['val0', 'Mejor valor, menos de 3 %'], ['din', 'Por el dinero'], ['mov', 'A quien se fue el mercado']]) {
        const o = R.get(k); if (!o) continue;
        const tr = el('tr'); tr.append(el('td', '', n), el('td', 'n', `${o.g}-${o.p}`), el('td', 'n', pct0(o.g / (o.g + o.p))), el('td', 'n ' + (!o.hay ? '' : o.u > 0 ? 'pos' : o.u < 0 ? 'neg' : ''), o.hay ? F.u(o.u) : '—')); tb.append(tr);
      }
      t.append(tb); const cj = el('div', 'caja mh-caja'); cj.append(t); caja.append(cj);
    }
    const FD = new Map(fs.map((f) => [f.g.id, f])), gs = porLiga(fs.map((f) => f.g));
    for (const [liga, xs] of gs) caja.append(grupoLiga(liga, xs, (g) => filaJuego(g, FD.get(g.id)), gs.length > 1 && fs.length > PLEGAR, dia));
    pedirSinFinal(); pintarVivos();   // los que siguen en juego pasada la medianoche llevan su marcador
  };
  const pintarAnalisis = () => {
    const caja = $('#an-juegos');
    caja.replaceChildren();
    if (!JA || !JA.juegos) { CUENTAS.analisis = []; caja.append(el('p', 'vacio', 'Todavía no hay análisis cargados.')); return; }
    // 16-dic: hoy y mañana; la NFL y la NCAAF (una jornada por semana) muestran la semana cuando se eligen solas
    const semanal = famDe(dep) === 'Americano';
    const delDep = JA.juegos.filter((g) => enDep(g.deporte) && (semanal || diaDe(g) <= mananaDia() || g.id === fueraDia));
    anotar('analisis', delDep);
    const fA = FOTOS[ayerDia()], deAyerF = (fA && fA.juegos ? Object.values(fA.juegos).map((f) => f.g) : (AH && AH.juegos) || [])
      .filter((g) => diaDe(g) === ayerDia() && enDep(g.deporte));
    CUENTAS.analisis = [...CUENTAS.analisis.filter((x) => x.dia !== ayerDia()), ...deAyerF.map((g) => ({ dia: ayerDia(), liga: g.liga, foto: 1 }))];
    if (fDia === 'ayer') { pintarAyer(caja); return; }
    if (fDia === 'vivo') { pintarEnVivo(caja); return; }
    $('#an-nota').textContent = /^Actualizado \d/.test(actTxt(JA.generado)) ? '' : actTxt(JA.generado);   // la hora de hoy ya está arriba
    if (dep === 'MLB') { fueraDeTemporada(caja); return; }
    if (!delDep.length) {
      const v = el('div', 'vacio f-vacio'); v.append(el('span', '', `Todavía no hay juegos${dep === 'Todos' ? '' : ` de ${nomDep()}`} con cuota para hoy ni mañana.`));
      const b = el('button', 'f-btn', 'Ver posiciones'); b.type = 'button'; b.addEventListener('click', () => mostrar('posiciones')); v.append(b); caja.append(v);
      return;
    }
    const xs = delDep.filter((g) => pasaF(g));
    if (!xs.length) { vacioFiltro(caja, fDia === 'manana' ? `Todavía no hay cuotas${dep === 'Todos' ? '' : ` de ${nomDep()}`} para mañana${fLiga ? ` en ${fLiga}` : ''}.` : `No hay juegos${conFiltro()}.`, delDep); return; }
    // rachas de 5 o más de los juegos por jugar (con el filtro de día y liga): toca una para abrir su juego
    const conRacha = xs.filter((g) => !yaEmpezoG(g) && (g.rachas || []).length)
      .flatMap((g) => g.rachas.map((r) => ({ g, r }))).sort((a, b) => b.r.n - a.r.n || new Date(a.g.inicio) - new Date(b.g.inicio));
    if (conRacha.length) {
      const d = el('details', 'an-grupo an-liga-g an-rachas-lista'), sr = el('summary', 'an-grupo-cab');
      sr.append(el('span', 'lg-nom', 'Rachas de 5 o más'), el('span', 'an-n', String(conRacha.length))); d.append(sr);
      const lista = el('div', 'pk-lista');
      const TOPE_R = 8;
      for (const [i, { g, r }] of conRacha.entries()) {
        const f = el('div', 'pk-fila mh-clic');
        f.tabIndex = 0;
        const iz = el('div', '');
        const t1 = el('div', 'pk-f1');
        t1.append(el('span', 'an-racha ' + (r.signo > 0 ? 'pos' : 'neg'), `${r.signo > 0 ? '▲' : '▼'}${r.n}`), document.createTextNode(` ${r.eq}: ${r.n} ${r.tipo}`));
        const rival = r.eq === g.local ? `en casa contra ${g.visita}` : `de visita contra ${g.local}`;
        iz.append(t1, el('div', 'pk-f2', `${rival} · ${g.liga} · ${g.sin_hora ? F.dia(String(g.inicio).slice(0, 10)) : hora_(g.inicio)}`));
        f.append(iz);
        f.addEventListener('click', () => abrirJuego(g.id));
        f.addEventListener('keydown', (e) => { if (e.key === 'Enter') abrirJuego(g.id); });
        if (i >= TOPE_R) f.hidden = true;
        lista.append(f);
      }
      d.append(lista);
      if (conRacha.length > TOPE_R) {
        const b = el('button', 'mas-btn', `Ver todas (${conRacha.length})`);
        b.type = 'button';
        b.addEventListener('click', () => { lista.querySelectorAll('.pk-fila[hidden]').forEach((x) => { x.hidden = false; }); b.remove(); });
        d.append(b);
      }
      caja.append(d);
    }
    // cada día uno debajo del otro (hoy primero) y, dentro del día, por liga; las ligas con algo para apostar van arriba
    // 21-dic (Andrés): pasada la medianoche, los de ayer que siguen en juego van arriba, a la vista
    const deAyer = xs.filter((g) => enCurso(g) || (g.en_juego && diaDe(g) < hoy() && !finalAH(g))).sort((a, b) => new Date(a.inicio) - new Date(b.inicio));
    if (deAyer.length) {
      const cab = el('h2', 'an-dia');
      cab.append(el('span', '', 'En juego'), el('span', 'an-dia-n', `${deAyer.length} juego${deAyer.length === 1 ? '' : 's'}`));
      caja.append(cab);
      const grupo = el('section', 'an-grupo');
      for (const g of deAyer) grupo.append(filaJuego(g));
      caja.append(grupo);
    }
    for (const [dia, todosDia] of porDia(xs.filter((g) => !deAyer.includes(g)))) {
      // los que ya empezaron o terminaron van aparte, abajo y plegados: arriba solo lo que se puede apostar
      const delDia = todosDia.filter((g) => !yaEmpezoG(g));
      const jugadosDia = todosDia.filter((g) => yaEmpezoG(g));
      const cabDia = el('h2', 'an-dia');
      cabDia.append(el('span', '', etqDia(dia)),
        el('span', 'an-dia-n', `${delDia.length} por jugar${delDia.some((g) => g.apostar) ? ` · ${delDia.filter((g) => g.apostar).length} para apostar` : ''}${jugadosDia.length ? ` · ${jugadosDia.length} ya empezaron` : ''}`));
      caja.append(cabDia);
      if (!delDia.length) caja.append(el('p', 'vacio', 'No queda ningún juego por empezar este día.'));
      const gs = porLiga(delDia);
      for (const [liga, ys] of gs) caja.append(grupoLiga(liga, ys, (g) => filaJuego(g), gs.length > 1 && xs.length > PLEGAR, dia));
      if (jugadosDia.length) {
        const dj = el('details', 'an-grupo an-liga-g an-jugados');
        const sj = el('summary', 'an-grupo-cab'); sj.append(el('span', 'lg-nom', 'Ya empezaron o terminaron'), el('span', 'an-n', String(jugadosDia.length))); dj.append(sj);
        for (const g of [...jugadosDia].sort((a, b) => new Date(a.inicio) - new Date(b.inicio))) dj.append(filaJuego(g));
        caja.append(dj);
      }
    }
  };
  let fueraDia = '';   // un juego de más allá de mañana que se abrió desde un pick: Análisis lo incluye aunque no sea de su lista
  const abrirJuego = (id) => {
    const g = (JA && JA.juegos ? JA.juegos : []).find((x) => x.id === id);
    if (!g) return;
    const lejos_ = diaDe(g) > mananaDia() && famDe(dep) !== 'Americano' && fueraDia !== id;   // 1-ene (Andrés): «Ver el análisis» de un juego del domingo no abría nada
    if (lejos_) fueraDia = id;
    if (lejos_ || !pasaF(g) || !enDep(g.deporte)) {   // el filtro lo esconde: se ajusta para que se vea
      const d = diaDe(g);
      fDia = d === hoy() ? 'hoy' : d === mananaDia() ? 'manana' : 'todos';
      fDiaTocado = true;
      if (!pasaLiga(g.liga)) fLiga = '';
      if (!enDep(g.deporte)) { dep = 'Todos'; pintar(); } else repintarFiltrables();
    }
    mostrar('analisis');
    for (const q of document.querySelectorAll('#an-juegos .an-liga-g')) if (q.ids && q.ids.includes(id)) { q.llenar(); q.open = true; }
    const d = [...document.querySelectorAll('#an-juegos .an-juego')].find((x) => x.dataset.id === id);
    if (!d) return;
    if (d.closest('details.an-jugados')) d.closest('details.an-jugados').open = true;
    d.open = true;
    // lejos (más de dos pantallas), salta directo: un desplazamiento suave tan largo solo hace esperar
    const lejos = Math.abs(d.getBoundingClientRect().top) > 2 * window.innerHeight;
    d.scrollIntoView({ behavior: lejos ? 'instant' : 'smooth', block: 'start' });
    // mientras baja, los escudos de arriba cargan (o fallan) y mueven el juego: se corrige al final si quedó bajo la barra
    // o muy abajo, salvo que la persona ya haya movido la página por su cuenta
    let tocado = false;
    const yo = () => { tocado = true; };
    for (const ev of ['wheel', 'touchstart', 'keydown']) window.addEventListener(ev, yo, { once: true, passive: true });
    for (const t of [700, 1500]) {
      setTimeout(() => {
        if (tocado || !d.open || !d.isConnected) return;
        const alto = ($('.indice') || {}).offsetHeight || 0;
        const r = d.getBoundingClientRect().top;
        if (r < alto || r > alto + 60) window.scrollTo({ top: Math.max(0, r + window.scrollY - alto - 12), behavior: 'instant' });
      }, t);
    }
  };

  const notaCab = (sel, texto) => { const p = $(sel); p.textContent = texto; p.hidden = !texto; };   // cabecera de la pestaña: una línea
  // ---------------------------------------------------------------- Pestaña Bajas
  // «Actualizado 11:56», o con la fecha si no es de hoy (así se nota cuando un dato se quedó viejo)
  const actTxt = (gen) => (!gen ? '' : String(gen).slice(0, 10) === hoy() ? `Actualizado ${h12(String(gen).slice(11, 16))}` : `Actualizado el ${F.dia(String(gen).slice(0, 10) + 'T12:00-04:00')}, ${h12(String(gen).slice(11, 16))} (sin datos nuevos)`);
  const pintarBajas = () => {
    const caja = $('#bj-cuerpo');
    caja.replaceChildren();
    if (!JG || !JG.juegos) { caja.append(el('p', 'vacio', 'Todavía no hay datos de bajas.')); return; }
    notaCab('#bj-nota', actTxt(JG.generado));
    const ahora = new Date();
    const peso = (x) => ['l', 'v'].reduce((s2, k) => s2 + x[k].bajas.filter((b) => b.sev === 'alta').length * 10 + x[k].bajas.filter((b) => b.sev === 'media').length, 0);
    const conBajas = JG.juegos.filter((x) => enDep(x.deporte) && new Date(x.inicio) > new Date(ahora - 3 * 3600e3) && peso(x) > 0);
    anotar('bajas', conBajas);
    const xs = conBajas.filter((x) => pasaF(x));
    // lo que toca un pick va primero; después por hora
    const conPk = (x) => {
      const g = (JA && JA.juegos || []).find((y) => y.local === x.local && y.visita === x.visita);
      return pickDe(g) || (g && g.mejor && g.mejor.freno_baja) ? 1 : 0;   // también el pick que se frenó por la baja
    };
    const orden = (a, b) => conPk(b) - conPk(a) || new Date(a.inicio) - new Date(b.inicio);
    const graves = xs.filter((x) => peso(x) >= 10).sort(orden);
    const otras = xs.filter((x) => peso(x) > 0 && peso(x) < 10).sort(orden);
    const tarjeta = (x, abierta) => {
      const d = el('details', 'bj-juego' + (abierta ? ' grave' : ''));
      d.open = abierta;
      const s2 = el('summary', 'bj-cab');
      s2.append(el('span', 'an-hora', new Date(x.inicio).toLocaleString('es-VE', { weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'America/Caracas' })));
      const cen = el('span', 'mk-cen');
      const g = (JA && JA.juegos || []).find((y) => y.local === x.local && y.visita === x.visita);
      const res = ['l', 'v'].flatMap((k) => x[k].bajas.filter((b) => b.sev === 'alta').map((b) => `${b.nombre} (${b.estado.toLowerCase()})`));
      const ojo = ['l', 'v'].flatMap((k) => x[k].bajas.filter((b) => b.sev === 'media').map((b) => `${b.nombre} (${b.estado.toLowerCase()})`));
      const mp = el('span', 'mk-partido'); mp.append(marcaLiga(x.liga), partidoConEscudos(x.visita, x.local));
      cen.append(mp,
        el('span', 'mk-det', (res.length ? res : ojo).slice(0, 3).join(' · ') + ((res.length ? res : ojo).length > 3 ? ` y ${(res.length ? res : ojo).length - 3} más` : '')));
      s2.append(cen);
      const et = el('span', 'mk-etqs');
      const tp = pickDe(g);
      if (g && g.mejor && g.mejor.freno_baja) et.append(el('span', 'mk-etq neg', 'Pick frenado'));
      else if (tp === 'Pick') et.append(el('span', 'mk-etq pos', 'Hay pick'));
      else if (tp) et.append(el('span', 'mk-etq ' + (tp === 'Pick CTF' ? 'mh-dale' : 'mh-bata'), tp));
      s2.append(et);
      d.append(s2);
      d.addEventListener('toggle', () => {
        if (d.open && d.childElementCount === 1) { const bb = bloqueBajas(x); if (bb) d.append(bb); }
      });
      if (abierta) { const bb = bloqueBajas(x); if (bb) d.append(bb); }
      return d;
    };
    if (graves.length) {
      caja.append(el('h3', 'pk-tit', `Bajas graves · ${graves.length} juegos`));
      const gr = el('div', 'an-grupo');
      for (const x of graves) gr.append(tarjeta(x, false));
      caja.append(gr);
    }
    if (otras.length) {
      caja.append(el('h3', 'pk-tit', `Otras bajas · ${otras.length} juegos`));
      const gr = el('div', 'an-grupo');
      for (const x of otras) gr.append(tarjeta(x, false));
      caja.append(gr);
    }
    if (!graves.length && !otras.length) {
      if (conBajas.length) vacioFiltro(caja, `Sin bajas de peso${conFiltro()}.`, conBajas);
      else caja.append(el('p', 'vacio', 'Sin bajas de peso en los juegos de hoy y mañana de este deporte.'));
    }
  };

  // ---------------------------------------------------------------- Historial del motor (desde el 26-nov)
  const DEP_ORDEN = ['NBA', 'NFL', 'NCAAF', 'NCAAB', 'NHL', 'Fútbol', ...BEIS];
  let mhTope = 40;
  // ---------------------------------------------------------------- Historial del motor: lista de todos los juegos
  let mhFiltro = 'todos';   // todos | pick | sin
  let mhLiga = '';          // '' = todas
  let mhDia = '';           // '' = todos, si no AAAA-MM-DD (Caracas)
  const DIA_MEMO = new Map();
  const diaCcs = (iso) => { let d = DIA_MEMO.get(iso); if (!d) { const t = new Date(iso); d = Number.isNaN(+t) ? 'Invalid Date' : FMT_DIA.format(t); DIA_MEMO.set(iso, d); } return d; };
  // 19-dic (Andrés): casa del pick. TriunfoBet = se podía jugar allá (desde el 19-dic se marca al salir); Otras = informativo
  let mhCasa = '';          // '' | tb | otras
  const casaDe = (x) => (x.partido && x.casa ? (x.casa === 'TriunfoBet' ? 'tb' : 'otras') : x.primero ? (x.en_tb ? 'tb' : 'otras') : x.apostar && x.mejor ? (x.mejor.casa === 'TriunfoBet' ? 'tb' : 'otras') : null);
  const pasaCasa = (x) => { if (!mhCasa) return true; const c = casaDe(x); return c == null || c === mhCasa; };
  const uPD = (h) => (mhCasa === 'tb' && h.unidades_tb != null ? h.unidades_tb : h.unidades || 0);   // con TriunfoBet, a su cuota
  const mhPasa = (x) => (!mhLiga || x.liga === mhLiga) && (!mhDia || diaCcs(x.inicio) === mhDia) && pasaCasa(x);
  // tipo de mercado de un pick: Side (ganador, 1X2, hándicap), Totales (más/menos) o Props (jugadores). Vale en Picks e Historial.
  let fMer = '';            // '' | side | tot | prop
  const MERCADOS = [['', 'Todo'], ['side', 'Side'], ['tot', 'Totales'], ['prop', 'Props']];
  const merDe = (x) => {
    const m = ((x && (x.meta || (x.mejor && x.mejor.meta))) || {}).m;
    return /tot$/.test(m || '') || m === 'ambos' || m === 'tt' ? 'tot' : m === 'prop' ? 'prop' : m ? 'side' : null;   // «ambos marcan» va con los goles
  };
  const pasaMer = (x) => !fMer || merDe(x) === fMer;
  // botones de mercado (los mismos en Picks e Historial); «cuenta» dice cuántos hay de cada uno
  const botonesMer = (cont, cuenta, alCambiar) => {
    cont.replaceChildren();
    for (const [v, t] of MERCADOS) {
      const b = el('button', '', `${t}${cuenta ? ` (${cuenta(v)})` : ''}`);
      b.type = 'button';
      b.setAttribute('aria-pressed', String(fMer === v));
      b.addEventListener('click', () => { if (fMer !== v) { fMer = v; alCambiar(); } });
      cont.append(b);
    }
  };
  // historial: hasta mañana (los juegos de la semana de la NFL que ya tienen foto no llenan los días futuros)
  const enHistorial = (x) => diaCcs(x.inicio) <= mananaDia();
  const filtrosMH = (caja) => {
    const base = (AH.juegos || []).filter((x) => enDep(x.deporte) && enHistorial(x));
    const caj = el('div', 'mh-filtros');
    const sel = (etq, opciones, valor, cambiar) => {
      const l = el('label', 'mh-sel');
      l.append(el('span', '', etq));
      const s2 = el('select');
      for (const [v, t] of opciones) { const o = el('option', '', t); o.value = v; if (v === valor) o.selected = true; s2.append(o); }
      s2.addEventListener('change', () => { cambiar(s2.value); mhTope = 40; pintarMotorHist(); });
      l.append(s2);
      return l;
    };
    const cuenta = (f) => base.filter(f).length;
    const ligas = [...new Set(base.map((x) => x.liga))].sort((a, b) => cuenta((x) => x.liga === b) - cuenta((x) => x.liga === a));
    if (mhLiga && !ligas.includes(mhLiga)) mhLiga = '';
    const dias = [...new Set(base.map((x) => diaCcs(x.inicio)))].sort().reverse();
    if (mhDia && !dias.includes(mhDia)) mhDia = '';
    caj.append(sel('Liga', [['', `Todas (${base.length})`], ...ligas.map((lg) => [lg, `${bandera(lg)} ${lg} (${cuenta((x) => x.liga === lg)})`])], mhLiga, (v) => { mhLiga = v; }),
      sel('Día', [['', 'Todos los días'], ...dias.map((d2) => [d2, `${F.dia(d2 + 'T12:00-04:00')} (${cuenta((x) => diaCcs(x.inicio) === d2)})`])], mhDia, (v) => { mhDia = v; }));
    caj.append(sel('Mercado', MERCADOS.map(([v, t]) => [v, v ? t : 'Todos (Side, Totales y Props)']), fMer, (v) => { fMer = v; }));
    caj.append(sel('Casa', [['', 'Todas'], ['tb', 'Solo TriunfoBet'], ['otras', 'Otras casas (informativo)']], mhCasa, (v) => { mhCasa = v; }));
    if (mhLiga || mhDia || fMer || mhCasa) {
      const b = el('button', 'mh-limpiar', 'Quitar filtros'); b.type = 'button';
      b.addEventListener('click', () => { mhLiga = ''; mhDia = ''; fMer = ''; mhCasa = ''; mhTope = 40; pintarMotorHist(); });
      caj.append(b);
    }
    caja.append(caj);

  };
  let mhEstado = 'jugados'; // jugados | pendientes
  const resultadoPick = (x) => {
    // califica el pick de la foto con el marcador: 'G', 'P' o 'N' (push)
    const m = x.mejor; if (!m || !m.meta || !x.res) return null;
    const [gl, gv] = x.res; const me = m.meta;
    let d;
    if (me.m === 'ml' && x.gano === 'e') return 'N';   // empate en la NFL: se devuelve
    if (me.m === 'ml' || me.m === '1x2') return me.lado === x.gano ? 'G' : 'P';
    if (x.prorroga) return 'N'; // fútbol con prórroga: el total y el hándicap a los 90' no se saben
    if (me.m === 'hcp') { d = gl - gv + me.linea; d = me.lado === 'l' ? d : -d; }
    else if (me.m === 'tot') d = (gl + gv - me.linea) * (me.lado === 'o' ? 1 : -1);
    else return null;
    return d > 0 ? 'G' : d < 0 ? 'P' : 'N';
  };
  const probs = (x, p) => (x.tres ? p : [p[0], 1 - p[0]]);
  // Los tipos son excluyentes: un juego con Pick CTF o Batacazo (vigente o ya jugado) no cuenta como «Pick»
  // desde el 5-dic: Dorado y CTF van antes que el Pick; Batacazo y Props son solo informativos y no le quitan el juego a nadie
  const CAT_FUERTE = new Set(['oro', 'dale']);
  // 19-dic: un pick que llegó al teléfono cuenta aunque después se caiga (el aviso dice «si ya la tomaste, mantenla»)
  const cuentaPD = (h) => h.estado !== 'retirado' || !!h.avisado;
  // 19-dic (Andrés): en el rendimiento cuentan TODOS los Pick CTF y Dorado, también los que se cayeron sin aviso
  // (los toma igual). Los informativos (Batacazo, Props) que se cayeron siguen sin contar.
  const cuentaRend = (h) => cuentaPD(h) || CAT_FUERTE.has(catDe(h));
  const juegosPD = () => new Set([...(PD && PD.hist ? Object.values(PD.hist) : []).filter((h) => cuentaPD(h) && h.juego && CAT_FUERTE.has(h.cat)).map((h) => h.juego),
    ...(PD && PD.ahora ? PD.ahora : []).filter((x) => x.juego && CAT_FUERTE.has(x.cat)).map((x) => x.juego)]);
  // para el récord: el juego con un CTF/Dorado (aunque se haya caído sin aviso) no suma además su Pick verde
  const juegosRend = () => new Set([...juegosPD(), ...(PD && PD.hist ? Object.values(PD.hist) : []).filter((h) => cuentaRend(h) && h.juego && CAT_FUERTE.has(catDe(h))).map((h) => h.juego)]);
  // 25-dic: el Pick (cuota corta) sale de su registro, el mismo en Picks e Historial, también los que se cayeron
  const pickReg = () => { const pdJ = juegosRend(); return (JA && JA.picks ? JA.picks : []).filter((x) => !pdJ.has(x.juego)); };
  const pickPorJuego = () => { const o = {}; for (const x of pickReg()) (o[x.juego] = o[x.juego] || []).push(x); return o; };
  const RG = { GANADO: 'G', PERDIDO: 'P', PUSH: 'E', NULO: 'E' };
  // Pick CTF y Batacazo por tarjeta de juego (los retirados antes del juego no cuentan)
  const pdDeJuego = () => {
    const o = {};
    for (const h of PD && PD.hist ? Object.values(PD.hist) : []) {
      if (!h.juego || !cuentaPD(h)) continue;
      (o[h.juego] = o[h.juego] || []).push(h);
    }
    return o;
  };
  const listaMH = (caja) => {
    const base = (AH.juegos || []).filter((x) => enDep(x.deporte) && mhPasa(x) && enHistorial(x));
    const jugados = base.filter((x) => x.res);
    const hace6 = Date.now() - 6 * 3600e3;   // sin marcador y empezado hace rato = sin resultado todavía: no es «por jugarse»
    const pend = base.filter((x) => !x.res && new Date(x.inicio) > hace6).sort((a, b) => a.inicio.localeCompare(b.inicio));
    const fuente = mhEstado === 'jugados' ? jugados : pend;
    const pkJ = pickPorJuego();
    const conPick = (x) => !!pkJ[x.id];
    const pdDe = pdDeJuego();
    const conCat = (x, k) => (pdDe[x.id] || []).some((h) => h.cat === k);
    const valR = (x) => (x.res && x.mejor ? resultadoPick(x) : null);
    const FILTRO = { todos: () => true, oro: (x) => conCat(x, 'oro'), pick: conPick, dale: (x) => conCat(x, 'dale'), bata: (x) => conCat(x, 'bata'), sin: (x) => !conPick(x) && !(pdDe[x.id] || []).length,
      valg: (x) => valR(x) === 'G', valp: (x) => valR(x) === 'P' };
    if (!FILTRO[mhFiltro]) mhFiltro = 'todos';
    const lista = fuente.filter(FILTRO[mhFiltro]);
    const tl = el('h3', 'pk-tit', mhLiga ? `Juegos evaluados · ${mhLiga}` : 'Juegos evaluados por el motor');
    tl.id = 'mh-lista-tit';
    caja.append(tl);
    const seg = el('div', 'pj-seg mh-seg');
    for (const [v, t] of [['jugados', `Jugados (${jugados.length})`], ['pendientes', `Por jugarse (${pend.length})`]]) {
      const b = el('button', '', t); b.type = 'button'; b.setAttribute('aria-pressed', String(v === mhEstado));
      b.addEventListener('click', () => { mhEstado = v; mhTope = 40; pintarMotorHist(); });
      seg.append(b);
    }
    caja.append(seg);
    const chips = el('div', 'chips');
    const n = (k) => fuente.filter(FILTRO[k]).length;
    for (const [v, t] of [['todos', `Todos (${fuente.length})`], ['oro', `Dorado (${n('oro')})`], ['dale', `Pick CTF (${n('dale')})`], ['pick', `Pick (${n('pick')})`], ['bata', `Batacazo (${n('bata')})`], ['sin', `Sin pick (${n('sin')})`], ['valg', `Mejor valor ganó (${n('valg')})`], ['valp', `Mejor valor perdió (${n('valp')})`]]
      .filter(([v2]) => (v2 !== 'oro' || n('oro')) && (!['valg', 'valp'].includes(v2) || mhEstado === 'jugados'))) {
      const b = el('button', '', t); b.type = 'button'; b.setAttribute('aria-pressed', String(v === mhFiltro));
      b.addEventListener('click', () => { mhFiltro = v; mhTope = 40; pintarMotorHist(); });
      chips.append(b);
    }
    caja.append(chips);
    // resumen del filtro
    if (mhEstado === 'jugados' && lista.length) {
      const fav = (x) => { const p = probs(x, x.pf || []); const i = p.indexOf(Math.max(...p)); return (x.tres ? ['l', 'e', 'v'] : ['l', 'v'])[i]; };
      const ac = lista.filter((x) => fav(x) === x.gano).length;
      let txt = `Favorito del pronóstico: acertó ${ac} de ${lista.length} (${pct0(ac / lista.length)}).`;
      const pk = lista.flatMap((x) => pkJ[x.id] || []).filter((y) => RG[y.resultado]);
      if (pk.length) {
        const g = pk.filter((y) => y.resultado === 'GANADO').length, pp = pk.filter((y) => y.resultado === 'PERDIDO').length;
        const u = pk.reduce((s2, y) => s2 + (y.unidades || 0), 0);
        txt += ` Picks (aparte: suelen ir al que paga más, no al favorito): ${g} ganados, ${pp} perdidos, ${F.u(u)} u.`;
      }
      // la opción de más valor de cada juego (se apostara o no), 1 u a su cuota
      const mv = lista.map((x) => [x, valR(x)]).filter(([, r]) => r);
      if (mv.length) {
        const g2 = mv.filter(([, r]) => r === 'G').length, p2 = mv.filter(([, r]) => r === 'P').length;
        const u2 = mv.reduce((a, [x, r]) => a + (r === 'G' ? x.mejor.cuota - 1 : r === 'P' ? -1 : 0), 0);
        txt += ` Mejor valor del análisis: ${g2}-${p2}, ${F.u(u2)} u (1 u a cada uno, se apostara o no).`;
      }
      caja.append(el('p', 'mh-resumen', txt));
    }
    const box = el('div', 'pk-lista');
    if (!lista.length) box.append(el('p', 'vacio', mhEstado === 'jugados' ? 'No hay juegos jugados con este filtro.' : 'No hay juegos por jugarse con este filtro.'));
    for (const x of lista.slice(0, mhTope)) {
      const d = el('details', 'mh-juego');
      const s2 = el('summary', 'pk-fila');
      const iz = el('div', '');
      const lados = x.tres ? ['l', 'e', 'v'] : ['l', 'v'];
      const pf = probs(x, x.pf || []);
      const favk = lados[pf.indexOf(Math.max(...pf))];
      const nomk = { l: x.local, v: x.visita, e: 'Empate' }[favk];
      // con pick, la etiqueta es SOLO el resultado del pick (suele ir al no favorito, por el valor);
      // sin pick, la etiqueta dice si el favorito del pronóstico acertó
      const r = conPick(x) ? resultadoPick(x) : null;
      const favTxt = x.res ? (favk === 'e' ? (x.gano === 'e' ? 'hubo empate, como decía' : 'no hubo empate') : `${favk === x.gano ? 'ganó' : x.gano === 'e' ? 'empató' : 'perdió'}`) : '';
      iz.append(linea('pk-f1', duelo(x, '', x.res)),
        el('div', 'pk-f2', `${F.dia(x.inicio)} · ${x.liga || x.deporte}`),
        el('div', 'pk-f2', conPick(x) ? `Pick: ${x.mejor.apuesta} · favorito ${nomk} ${pct0(Math.max(...pf))}${favTxt ? ` (${favTxt})` : ''}`
          : `Favorito ${nomk} ${pct0(Math.max(...pf))}${favTxt ? ` (${favTxt})` : ''}`));
      const de = el('div', 'pk-de mh-etqs');
      for (const h of pdDe[x.id] || []) {
        const nm = { oro: 'Dorado', dale: 'CTF', bata: 'Batacazo', prop: 'Props' }[catDe(h)] || h.cat;
        const rr = h.resultado;
        de.append(el('span', 'mk-etq mh-' + h.cat + ' ' + (rr === 'GANADO' ? 'pos' : rr === 'PERDIDO' ? 'neg' : ''),
          rr === 'GANADO' ? `${nm} ganado` : rr === 'PERDIDO' ? `${nm} perdido` : rr === 'PUSH' || rr === 'NULO' ? `${nm} nulo` : `${nm} por jugar`));
      }
      if (conPick(x)) {
        de.append(el('span', 'mk-etq ' + (r === 'G' ? 'pos' : r === 'P' ? 'neg' : ''), r === 'G' ? 'Pick ganado' : r === 'P' ? 'Pick perdido' : r === 'N' ? 'Pick nulo' : 'Pick por jugar'));
      } else if (x.res) {
        de.append(el('span', 'mk-etq ' + (favk === x.gano ? 'pos' : 'neg'), favk === x.gano ? 'Favorito acertó' : 'Favorito falló'));
      }
      const qa = queAcerto(x);
      if (qa) {
        if (qa.mot != null) de.append(el('span', 'mk-etq ' + (qa.mot ? 'pos' : 'neg'), qa.mot ? 'Motor acertó' : 'Motor falló'));
        if (!conPick(x) && qa.val && qa.val !== 'N') de.append(el('span', 'mk-etq ' + (qa.val === 'G' ? 'pos' : 'neg'), qa.val === 'G' ? 'Mejor valor ganó' : 'Mejor valor perdió'));
      }
      s2.append(iz, de);
      d.append(s2);
      // detalle: quién gana según cada fuente
      const det = el('div', 'mh-det');
      const t = el('table', 'pj-tabla');
      const th = el('tr'); th.append(el('th', '', ''));
      const nombres = { l: x.local, e: 'Empate', v: x.visita };
      for (const k2 of lados) th.append(el('th', 'n', nombres[k2]));   // mismo orden que el marcador: local, visita
      const thead = el('thead'); thead.append(th); t.append(thead);
      const tb = el('tbody');
      const fila = (nom, p) => { if (!p) return; const tr = el('tr'); tr.append(el('td', '', nom)); for (const v of probs(x, p)) tr.append(el('td', 'n', pct0(v))); tb.append(tr); };
      fila('Mercado', x.pm);
      for (const [nm, p] of x.mot || []) fila(nm, p);
      fila('Pronóstico final', x.pf);
      t.append(tb); det.append(t);
      const extra = [];
      if (x.marc) extra.push(`Marcador esperado ${nf(1).format(x.marc[0])} – ${nf(1).format(x.marc[1])}`);
      if (x.xg) extra.push(`Goles esperados ${nf(2).format(x.xg[0])} – ${nf(2).format(x.xg[1])}`);
      if (x.tot_linea != null && x.tot_esp != null) extra.push(`Total esperado ${nf(1).format(x.tot_esp)} (línea ${nf(1).format(x.tot_linea)})`);
      if (extra.length) det.append(el('p', 'mh-extra', extra.join(' · ')));
      if (x.mejor) {
        det.append(el('p', 'mh-extra' + (conPick(x) ? ' fuerte' : ''), `${conPick(x) ? 'Pick' : 'Mejor valor (no se apostó)'}: ${x.mejor.apuesta} a ${x.mejor.cuota.toFixed(2)}${x.mejor.casa ? ' en ' + x.mejor.casa : ''} · prob. ${pct0(x.mejor.p)} · valor ${F.pcts(x.mejor.ev)}${conPick(x) && r ? ' · ' + ({ G: 'ganado', P: 'perdido', N: 'nulo' })[r] : ''}`));
      }
      for (const h of pdDe[x.id] || []) {
        const fr = fotoRec(h);
        det.append(el('p', 'mh-extra fuerte', `${NOM_CAT[catDe(h)] || h.cat} (${TIPO_PD[h.tipo].toLowerCase()}): ${h.apuesta} a ${fr.cuota.toFixed(2)} en ${h.casa} · prob. ${pct0(fr.p)} · valor ${F.pcts(fr.ev)}${h.unidades != null ? ` · ${F.u(h.unidades)} u` : ''}`));
        // TriunfoBet: la cuota al aparecer el pick y la última antes del juego (desde el 18-dic)
        if (h.tb_primero && h.tb && h.casa !== 'TriunfoBet') det.append(el('p', 'mh-extra', `TriunfoBet: ${h.tb_primero.cuota.toFixed(2)} al aparecer → ${h.tb.cuota.toFixed(2)} al final${h.tb.misma_linea === false ? ` (${h.tb.apuesta})` : ''}`));
      }
      if (qa) {
        const mp = motorP(x);
        const nomL = (k3) => ({ l: x.local, v: x.visita, e: 'empate' })[k3];
        const ok = (b) => (b ? '✓' : '✗');
        const ls = [];
        if (qa.mer != null) ls.push(`${ok(qa.mer)} ${esBei(x.deporte) ? 'TriunfoBet' : 'Pinnacle'}: ${nomL(favDe(x, x.pm))}`);
        if (qa.mot != null) ls.push(`${ok(qa.mot)} Motor: ${nomL(favDe(x, mp))}`);
        if (qa.tot != null) ls.push(`${ok(qa.tot)} Total según el motor: ${qa.totDijo}`);
        if (qa.hcp != null) ls.push(`${ok(qa.hcp)} Hándicap según el motor: ${qa.hcpDijo}`);
        if (qa.val) ls.push(`${qa.val === 'N' ? '·' : ok(qa.val === 'G')} Mejor valor: ${x.mejor.apuesta}${qa.val === 'N' ? ' (nulo)' : ` (${F.u(qa.valU)} u)`}`);
        if (ls.length) {
          const bq = el('div', 'mh-acerto-j');
          bq.append(el('b', '', 'Qué acertó el análisis'));
          const ul = el('ul', '');
          for (const t2 of ls) ul.append(el('li', t2.startsWith('✓') ? 'pos' : t2.startsWith('✗') ? 'neg' : '', t2));
          bq.append(ul);
          det.append(bq);
        }
      }
      det.append(el('p', 'mh-extra', `Foto tomada ${new Date(x.t).toLocaleString('es-VE', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'America/Caracas' })}, antes del juego.`));
      d.append(det);
      box.append(d);
    }
    caja.append(box);
    if (lista.length > mhTope) {
      const b = el('button', 'mas-btn', 'Ver más juegos'); b.type = 'button';
      b.addEventListener('click', () => { mhTope += 60; pintarMotorHist(); });
      caja.append(b);
    }
  };

  // ---------------------------------------------------------------- Historial del motor: cuadros por deporte y liga
  const ladosDe = (x) => (x.tres ? ['l', 'e', 'v'] : ['l', 'v']);
  const favDe = (x, p) => { if (!p || !p.length) return null; const q = probs(x, p); return ladosDe(x)[q.indexOf(Math.max(...q))]; };
  const motorP = (x) => {
    const ms = (x.mot || []).map((m) => m[1]).filter((p) => p && p.length === (x.pm || x.pf || []).length);
    if (!ms.length) return null;
    return ms[0].map((_, i) => ms.reduce((s2, p) => s2 + p[i], 0) / ms.length);
  };
  // qué acertó el análisis de un juego jugado: favorito de Pinnacle, favorito del motor, total y hándicap según el motor
  // (su marcador esperado contra la línea) y la opción de más valor (1 u a su cuota, se apostara o no)
  const queAcerto = (x) => {
    if (!x.res) return null;
    const o = { mer: null, mot: null, tot: null, hcp: null, val: null, valU: 0 };
    if (x.pm) o.mer = favDe(x, x.pm) === x.gano;
    const mp = motorP(x);
    if (mp) o.mot = favDe(x, mp) === x.gano;
    const [gl, gv] = x.res;
    const t = x.tot || (x.tot_linea != null ? { linea: x.tot_linea, esp: x.tot_esp } : null);
    if (!x.prorroga && t && t.linea != null && t.esp != null && t.esp !== t.linea && gl + gv !== t.linea) {
      o.tot = (t.esp > t.linea) === (gl + gv > t.linea);
      o.totDijo = t.esp > t.linea ? 'alta' : 'baja';
    }
    if (!x.prorroga && x.hcp != null && x.marc) {
      const dm = x.marc[0] - x.marc[1] + x.hcp, dr = gl - gv + x.hcp;
      if (dm !== 0 && dr !== 0) { o.hcp = (dm > 0) === (dr > 0); o.hcpDijo = dm > 0 ? x.local : x.visita; }
    }
    if (x.mejor) {
      o.val = resultadoPick(x);
      o.valU = o.val === 'G' ? x.mejor.cuota - 1 : o.val === 'P' ? -1 : 0;
    }
    return o;
  };
  // cuadro «¿Qué acertó el análisis?» con los juegos jugados del filtro
  const cuadroAcerto = (jf) => {
    const qs = jf.filter((x) => x.res).map((x) => [x, queAcerto(x)]).filter(([, q]) => q);
    if (!qs.length) return null;
    const caja = el('section', 'mh-acerto');
    caja.append(el('h3', 'pk-tit', '¿Qué acertó el análisis?'));
    caja.append(el('p', 'nota', `${qs.length} juegos`));
    const t = el('table', 'pj-tabla');
    const th = el('tr');
    for (const [h, cl] of [['Qué decía', ''], ['Acertó', 'n'], ['%', 'n'], ['Unidades', 'n']]) th.append(el('th', cl, h));
    const thead = el('thead'); thead.append(th); t.append(thead);
    const tb = el('tbody');
    const fila = (nom, ys, conU = false) => {
      const val = ys.filter((y) => y != null);
      if (!val.length) return;
      const ok = val.filter((y) => y === true || y === 'G').length;
      const malo = val.filter((y) => y === false || y === 'P').length;
      const tr = el('tr');
      tr.append(el('td', '', nom), el('td', 'n', `${ok} de ${ok + malo}`), el('td', 'n', ok + malo ? pct0(ok / (ok + malo)) : '—'), el('td', 'n', ''));
      tb.append(tr);
      return tr;
    };
    fila('Favorito de Pinnacle (mercado)', qs.map(([, q]) => q.mer));
    fila('Favorito del motor', qs.map(([, q]) => q.mot));
    fila('Total según el motor (alta o baja)', qs.map(([, q]) => q.tot));
    fila('Hándicap según el motor', qs.map(([, q]) => q.hcp));
    const filaU = (nom, sel) => {
      const ys = qs.filter(([x, q]) => q.val && sel(x));
      if (!ys.length) return;
      const g = ys.filter(([, q]) => q.val === 'G').length, pp = ys.filter(([, q]) => q.val === 'P').length;
      const u = ys.reduce((a, [, q]) => a + q.valU, 0);
      const tr = el('tr', nom.startsWith('·') ? 'mh-liga' : '');
      tr.append(el('td', '', nom), el('td', 'n', `${g} de ${g + pp}`), el('td', 'n', g + pp ? pct0(g / (g + pp)) : '—'), el('td', 'n ' + signo(u), `${F.u(u)} u`));
      tb.append(tr);
    };
    const mk = (x) => (x.mejor.meta || {}).m;
    filaU('Mejor valor (todas)', () => true);
    filaU('· a ganador (1X2 / ML)', (x) => ['ml', '1x2'].includes(mk(x)));
    filaU('· hándicap', (x) => mk(x) === 'hcp');
    filaU('· totales', (x) => mk(x) === 'tot');
    filaU('· con 3 % de valor o más', (x) => x.mejor.ev >= 0.03);
    filaU('· con menos de 3 %', (x) => x.mejor.ev < 0.03);
    t.append(tb);
    caja.append(t);
    return caja;
  };
  // otros mercados (doble oportunidad, ambos anotan, córners, tarjetas, total por equipo…): prueba en vivo sin dinero
  const cuadroOtrosMercados = () => {
    const fs = Object.values((MXH && MXH.filas) || {}).filter((f) => enDep(f.deporte) && (!mhDia || diaCcs(f.inicio) === mhDia));
    if (!fs.length) return null;
    const NOM = { dc: 'Doble oportunidad', btts: 'Ambos anotan', corners: 'Córners', tarjetas: 'Tarjetas', tt: 'Total por equipo',
      h1tot: 'Total 1.ª mitad', h1hcp: 'Hándicap 1.ª mitad', p1tot: 'Total 1.er periodo', p1ml: 'Ganador 1.er periodo' };
    const caja = el('section', 'mh-acerto');
    caja.append(el('h3', 'pk-tit', 'Otros mercados: prueba en vivo'));
    const t = el('table', 'pj-tabla');
    const th = el('tr');
    for (const [h, cl] of [['Mercado', ''], ['Récord', 'n'], ['Unidades', 'n'], ['Rend.', 'n'], ['Pend.', 'n']]) th.append(el('th', cl, h));
    const thead = el('thead'); thead.append(th); t.append(thead);
    const tb = el('tbody');
    const fila = (nom, xs, cl = '') => {
      const j = xs.filter((f) => ['GANADO', 'PERDIDO', 'NULO'].includes(f.resultado));
      const g = j.filter((f) => f.resultado === 'GANADO').length, p = j.filter((f) => f.resultado === 'PERDIDO').length;
      const u = j.reduce((a, f) => a + (f.unidades || 0), 0);
      const tr = el('tr', cl);
      tr.append(el('td', '', nom), el('td', 'n', `${g}-${p}`), el('td', 'n ' + signo(u), j.length ? `${F.u(u)} u` : '—'),
        el('td', 'n ' + signo(u), j.length ? F.pcts(u / j.length) : '—'), el('td', 'n', String(xs.filter((f) => f.resultado === 'PENDIENTE').length)));
      tb.append(tr);
    };
    for (const k of Object.keys(NOM)) { const xs = fs.filter((f) => f.mercado === k); if (xs.length) fila(NOM[k], xs); }
    fila('Total', fs, 'mh-total');
    t.append(tb);
    caja.append(t);
    return caja;
  };
  const statsGrupo = (xs) => {
    const pkJ = pickPorJuego();
    const o = { n: xs.length, fin: 0, nm: 0, mer: 0, nmo: 0, mot: 0, pk: 0, g: 0, p: 0, u: 0 };
    for (const x of xs) {
      if (favDe(x, x.pf) === x.gano) o.fin += 1;
      if (x.pm) { o.nm += 1; if (favDe(x, x.pm) === x.gano) o.mer += 1; }
      const mp = motorP(x);
      if (mp) { o.nmo += 1; if (favDe(x, mp) === x.gano) o.mot += 1; }
      for (const y of pkJ[x.id] || []) {
        const r = RG[y.resultado];
        if (r && pasaMer(y)) { o.pk += 1; if (r === 'G') o.g += 1; else if (r === 'P') o.p += 1; o.u += y.unidades || 0; }
      }
    }
    return o;
  };
  // todas las apuestas calificadas (CTF, Pick, Batacazo) con su día de Caracas, con los filtros de deporte, liga y día
  // 20-dic: la misma apuesta como CTF y Dorado es UNA sola apuesta: en el saldo y el cuadro por día cuenta la del CTF
  const dobleOro = (h) => h.cat === 'oro' && PD && PD.hist && (() => { const p = PD.hist[String(h.id).replace(/\|oro$/, '')]; return p && cuentaRend(p); })();
  const apuestasCalificadas = () => {
    const out = [];
    for (const h of PD && PD.hist ? Object.values(PD.hist) : []) {
      if (!cuentaRend(h) || dobleOro(h) || !['GANADO', 'PERDIDO', 'PUSH', 'NULO'].includes(h.resultado)) continue;
      if (!enDep(h.deporte) || !mhPasa(h) || !pasaMer(h)) continue;
      out.push({ dia: diaCcs(h.inicio), tipo: catDe(h), r: h.resultado === 'GANADO' ? 'G' : h.resultado === 'PERDIDO' ? 'P' : 'E', u: uPD(h) });
    }
    for (const x of pickReg()) {
      if (!RG[x.resultado] || !enDep(x.deporte) || !mhPasa(x) || !pasaMer(x)) continue;
      out.push({ dia: x.sin_hora ? String(x.inicio).slice(0, 10) : diaCcs(x.inicio), tipo: 'pick', r: RG[x.resultado], u: x.unidades || 0 });
    }
    return out;
  };
  const cuadroPorDia = (caja) => {
    const xs = apuestasCalificadas();
    caja.append(el('h3', 'pk-tit', 'Por día'));
    if (!xs.length) { caja.append(el('p', 'vacio', 'Todavía no hay apuestas calificadas con estos filtros.')); return; }
    const t = el('table', 'mh-tabla mh-apretada'); const th = el('thead'); const tr0 = el('tr');
    for (const [h, cl] of [['Día', ''], ['Dorado', 'n'], ['CTF', 'n'], ['Pick', 'n'], ['Total', 'n'], ['Unidades', 'n']]) tr0.append(el('th', cl, h));
    th.append(tr0); t.append(th);
    const tb = el('tbody');
    const celda = (ys) => {
      if (!ys.length) return el('td', 'n', '—');
      const g = ys.filter((y) => y.r === 'G').length, p = ys.filter((y) => y.r === 'P').length;
      const u = ys.reduce((a, y) => a + y.u, 0);
      const td = el('td', 'n');
      td.append(el('div', '', `${g}-${p}`), el('div', 'mh-sub ' + signo(u), F.u(u)));
      return td;
    };
    const fila = (nom, ys, cl = '') => {
      const tr = el('tr', cl);
      const cu = ys.filter((y) => y.tipo === 'dale' || y.tipo === 'pick');
      const u = cu.reduce((a, y) => a + y.u, 0);
      const g = cu.filter((y) => y.r === 'G').length, p = cu.filter((y) => y.r === 'P').length;
      tr.append(el('td', '', nom), celda(ys.filter((y) => y.tipo === 'oro')), celda(ys.filter((y) => y.tipo === 'dale')), celda(ys.filter((y) => y.tipo === 'pick')),
        el('td', 'n', cu.length ? `${g}-${p}` : '—'), el('td', 'n ' + (cu.length ? signo(u) : ''), cu.length ? F.u(u) : '—'));
      tb.append(tr);
    };
    const xsDia = xs.filter((y) => ['oro', 'dale', 'pick'].includes(y.tipo));
    if (!xsDia.length) { caja.append(el('p', 'vacio', 'Todavía no hay Dorado, Pick CTF ni Pick calificados con estos filtros.')); return; }
    for (const d of [...new Set(xsDia.map((y) => y.dia))].sort().reverse()) fila(F.dia(d), xsDia.filter((y) => y.dia === d));
    fila('Total', xsDia, 'mh-total');
    t.append(tb);
    const cj = el('div', 'caja mh-caja'); cj.append(t); caja.append(cj);
  };
  // cuadro 1: récord por tipo de pick (Pick CTF por fuente, Pick y Batacazo), con los filtros de liga y día
  let mhTipoSel = null;   // tipo de pick abierto en el cuadro 1
  // 18-dic: cartera de prueba automática: 1 u en cada Pick CTF y Dorado avisado al teléfono, a la cuota del aviso,
  // aunque después se haya caído (lo que habría pasado apostando todo lo que llega, sin perder ninguno)
  const cartera = (caja) => {
    // 19-dic (Andrés: «unifícalo»): los mismos Pick CTF y Dorado del récord, avisados o no, también los caídos
    const xs = Object.values((PD && PD.hist) || {}).filter((h) => cuentaRend(h) && CAT_FUERTE.has(catDe(h)) && !dobleOro(h)
      && enDep(h.deporte) && mhPasa(h) && pasaMer(h) && ['GANADO', 'PERDIDO', 'PUSH', 'NULO'].includes(h.resultado))
      .sort((a, b) => String(a.inicio).localeCompare(String(b.inicio)));
    caja.append(el('h3', 'pk-tit', 'Cartera de prueba'));
    if (!xs.length) { caja.append(el('p', 'vacio', 'Todavía no hay Pick CTF ni Dorado con resultado.')); return; }
    const uni = uPD;   // la misma cuenta del récord
    let acu = 0, pico = 0, caida = 0;
    const serie = xs.map((h) => { acu += uni(h); pico = Math.max(pico, acu); caida = Math.min(caida, acu - pico); return acu; });
    const g = xs.filter((h) => h.resultado === 'GANADO').length, p = xs.filter((h) => h.resultado === 'PERDIDO').length;
    const sc = xs.filter((h) => h.estado === 'retirado'), us = (ys) => ys.reduce((a, h) => a + uni(h), 0);
    const k = el('div', 'mh-kpis');
    const kp = (t, v, n, c) => { const d = el('div', 'mh-kpi ' + (c || '')); d.append(el('span', '', t), el('b', '', v), el('small', '', n)); k.append(d); };
    kp('Saldo', `${F.u(acu)} u`, `${xs.length} picks · ${g}-${p} · ${F.pcts(acu / xs.length)}`, acu >= 0 ? 'pos' : 'neg');
    kp('Los que se cayeron', `${F.u(us(sc))} u`, `${sc.length} picks`, us(sc) >= 0 ? 'pos' : 'neg');
    kp('Peor racha', `${F.u(caida)} u`, 'caída desde el punto más alto', 'neg');
    caja.append(k);
    // línea del saldo, pick por pick
    const W = 320, Hh = 90, mn = Math.min(0, ...serie), mx = Math.max(0, ...serie), sy = (v) => Hh - 6 - ((v - mn) / ((mx - mn) || 1)) * (Hh - 12);
    const pts = serie.map((v, i) => `${(i / Math.max(1, serie.length - 1)) * W},${sy(v).toFixed(1)}`).join(' ');
    const svg = `<svg viewBox="0 0 ${W} ${Hh}" class="cartera-svg" role="img" aria-label="Saldo de la cartera de prueba"><line x1="0" x2="${W}" y1="${sy(0)}" y2="${sy(0)}" stroke="#444" stroke-dasharray="3 3"/><polyline fill="none" stroke="${acu >= 0 ? '#22c55e' : '#ef4444'}" stroke-width="2" points="${pts}"/></svg>`;
    const d = el('div', 'cartera-graf'); d.innerHTML = svg; caja.append(d);
    const antes = xs.filter((h) => diaCcs(h.inicio) < '2026-12-08'), desde = xs.filter((h) => diaCcs(h.inicio) >= '2026-12-08');
    const rec = (ys) => `${ys.filter((h) => h.resultado === 'GANADO').length}-${ys.filter((h) => h.resultado === 'PERDIDO').length}`;
    caja.append(el('p', 'nota', `Sin avisos, hasta el 7-dic: ${rec(antes)}, ${F.u(us(antes))} u · Con avisos: ${rec(desde)}, ${F.u(us(desde))} u`));
  };
  // 21-dic (auditoría): ¿la ventaja es de verdad o es suerte? Se compara el valor que mostraba el pick al salir con lo que
  // valía contra el cierre real de Pinnacle, separado entre TriunfoBet (donde se juega) y las otras casas
  const CONFIRMA_DESDE = '2026-12-25T02:00';   // doble lectura con DraftKings (25-dic)
  const casaSalio = (h) => (h.primero && h.primero.casa) || h.casa;   // la casa de la cuota que cuenta, no la que paga más ahora
  const ventajaReal = (caja) => {
    let xs = Object.values((PD && PD.hist) || {}).filter((h) => cuentaRend(h) && CAT_FUERTE.has(catDe(h)) && !dobleOro(h) && h.tipo === 'precio'
      && enDep(h.deporte) && mhPasa(h) && pasaMer(h) && ['GANADO', 'PERDIDO', 'PUSH'].includes(h.resultado));
    const sinC = xs.filter((h) => h.clv == null).length;
    xs = xs.filter((h) => h.clv != null);
    if (xs.length < 10) return;
    caja.append(el('h3', 'pk-tit', '¿La ventaja es de verdad?'));
    const t = el('table', 'mh-tabla mh-apretada'); const th = el('thead'); const tr0 = el('tr');
    for (const [h, cl] of [['Cuota de', ''], ['Picks', 'n'], ['Al salir', 'n'], ['Al cierre', 'n'], ['Esperado', 'n'], ['Salió', 'n']]) tr0.append(el('th', cl, h));
    th.append(tr0); t.append(th);
    const tb = el('tbody');
    const med = (ys, f) => ys.reduce((a, h) => a + f(h), 0) / ys.length;
    const calc = (ys) => ({ n: ys.length, ev: med(ys, (h) => (h.primero || h).ev), cl: med(ys, (h) => h.clv), esp: ys.reduce((a, h) => a + h.clv, 0), u: ys.reduce((a, h) => a + (h.unidades || 0), 0) });
    const fila = (nom, ys, cl = '') => {
      if (!ys.length) return null;
      const c = calc(ys);
      const tr = el('tr', cl);
      tr.append(el('td', '', nom), el('td', 'n', String(c.n)), el('td', 'n', F.pcts(c.ev)), el('td', 'n ' + signo(c.cl), F.pcts(c.cl)),
        el('td', 'n', `${F.u(c.esp)} u`), el('td', 'n ' + signo(c.u), `${F.u(c.u)} u`));
      tb.append(tr);
      return c;
    };
    const esTB = (h) => casaSalio(h) === 'TriunfoBet';
    const O = fila('Otras casas', xs.filter((h) => !esTB(h)));
    const T = fila('TriunfoBet, hasta el 24-dic', xs.filter((h) => esTB(h) && h.primero.t < CONFIRMA_DESDE));
    const N = fila('TriunfoBet, con doble lectura', xs.filter((h) => esTB(h) && h.primero.t >= CONFIRMA_DESDE));
    const Z = fila('Total', xs, 'mh-total');
    t.append(tb);
    const cj = el('div', 'caja mh-caja'); cj.append(t); caja.append(cj);
    const fr = [];
    if (Z) fr.push(`Esperado: ${F.u(Z.esp)} u · Real: ${F.u(Z.u)} u. Casi toda la diferencia es ${Z.u >= Z.esp ? 'buena' : 'mala'} suerte.`);
    if (sinC) fr.push(`${xs.length} comprobados con un precio posterior de Pinnacle · ${sinC} sin comprobar, fuera del cuadro.`);
    // las que el filtro dejó fuera: lo que valían al cierre
    const sf = Object.values((PD && PD.senales) || {}).filter((x) => !x.ok && x.clv != null && enDep(x.deporte));
    if (sf.length >= 5) fr.push(`TriunfoBet sin confirmar (no salieron): ${sf.length}, valían ${F.pcts(med(sf, (x) => x.clv))} al cierre.`);
    fr.forEach((x, i) => caja.append(el('p', i ? 'nota' : 'an-desc-lect', x)));
    // lo que cobra TriunfoBet (su margen contra el precio justo de Pinnacle) en los juegos de ahora
    const M = {};
    for (const g of (JA && JA.juegos) || []) {
      if (!g.tb || g.tb.ref !== 'Pinnacle' || g.en_juego) continue;
      for (const o of g.tb.op || []) {
        if (o.cmp !== '=' || o.ev == null || !['ml', 'hcp', 'tot'].includes(o.m)) continue;
        const k = `${g.deporte}|${o.m}`; (M[k] = M[k] || []).push(o.ev);
      }
    }
    const NM = { ml: 'ganador', hcp: 'hándicap', tot: 'total' };
    const ls = Object.entries(M).filter(([, v]) => v.length >= 6).map(([k, v]) => { const [d, m] = k.split('|'); return [`${d} · ${d === 'Fútbol' && m === 'ml' ? '1X2' : NM[m]}`, -v.reduce((a, x) => a + x, 0) / v.length]; }).sort((a, b) => a[1] - b[1]);
    if (ls.length) {
      const d = el('details', 'nota-mas nota-h');
      d.append(el('summary', '', 'Lo que cobra TriunfoBet hoy, por mercado'));
      const t2 = el('table', 'mh-tabla');
      for (const [n, v] of ls) { const tr = el('tr'); tr.append(el('td', '', n), el('td', 'n', pct1(v))); t2.append(tr); }
      d.append(t2);
      caja.append(d);
    }
  };
  const volteado = (m) => String(m);   // los picks guardan local-visita y desde el 26-dic la página también escribe primero el local
  const cuadroTipos = (caja, picksJug) => {
    picksJug = picksJug.filter(pasaMer);
    const pd = (PD && PD.hist ? Object.values(PD.hist) : []).filter((h) => cuentaRend(h) && enDep(h.deporte) && mhPasa(h) && pasaMer(h));
    const liq = (xs) => xs.filter((h) => ['GANADO', 'PERDIDO', 'PUSH', 'NULO'].includes(h.resultado));
    const fila = (nom, xs, sub) => {
      const l = liq(xs);
      const g = l.filter((h) => h.resultado === 'GANADO').length, p = l.filter((h) => h.resultado === 'PERDIDO').length;
      const u = l.reduce((s2, h) => s2 + uPD(h), 0);
      const c = l.filter((h) => h.clv != null);
      return { nom, sub, n: xs.length, l: l.length, g, p, u, clv: c.length ? c.reduce((s2, h) => s2 + h.clv, 0) / c.length : null };
    };
    const OR = pd.filter((h) => h.cat === 'oro');
    const filas = [{ ...fila('Pick dorado (en prueba)', OR), clave: 'oro', xs: OR }];
    const D = pd.filter((h) => catDe(h) === 'dale');
    const abiertoCTF = String(mhTipoSel || '').startsWith('dale');
    filas.push({ ...fila('Pick CTF', D), clave: 'dale', xs: D, desplegable: true });
    // el desglose por fuente (precio, viento) solo se ve al tocar Pick CTF
    if (abiertoCTF) for (const t of ['precio', 'viento', 'mercado']) { const xs = D.filter((h) => h.tipo === t); if (xs.length) filas.push({ ...fila(`· ${TIPO_PD[t].toLowerCase()}`, xs, true), clave: 'dale:' + t, xs }); }
    // los que se cayeron sin aviso ya están sumados arriba; aquí se ven aparte
    const CSA = D.filter((h) => !cuentaPD(h));
    if (abiertoCTF && CSA.length) filas.push({ ...fila('· de esos, caídos sin aviso', CSA, true), clave: 'dale:caidos', xs: CSA, caidos: true });
    // Pick: de su registro (el mismo de la pestaña Picks)
    filas.push({ ...fila('Pick', picksJug), clv: null, clave: 'pick' });
    const BT = pd.filter((h) => h.cat === 'bata');
    filas.push({ ...fila('Batacazo (informativo)', BT), clave: 'bata', xs: BT });
    const PR_ = pd.filter((h) => catDe(h) === 'prop');
    if (PR_.length) filas.push({ ...fila('Props (informativo)', PR_), clave: 'prop', xs: PR_ });
    // 20-dic: la LVBP con abridores tiene récord propio (se avisa desde 5 %); el resto de «en prueba», aparte
    for (const d of BEIS) {
      const LA_ = pd.filter((h) => h.tipo === 'abridor' && h.deporte === d);
      if (d === 'LVBP' ? enDep(d) : LA_.length || dep === d) filas.push({ ...fila(`${d} con abridores (en prueba)`, LA_), clave: d.toLowerCase(), xs: LA_ });
    }
    const EP_ = pd.filter((h) => h.cat === 'prueba' && h.tipo !== 'abridor');
    if (EP_.length) filas.push({ ...fila('En prueba (informativo)', EP_), clave: 'prueba', xs: EP_ });
    // los que se cayeron antes del juego: no cuentan, pero se muestra qué habría pasado (solo el neto)
    // 19-dic: separados y con su lista. Los CTF y Dorados caídos sin aviso son todos del 29-nov al 7-dic (antes de que
    // existieran los avisos; desde entonces cada uno se avisa al salir). Los informativos nunca se avisan.
    const CAi = (PD && PD.hist ? Object.values(PD.hist) : []).filter((h) => !cuentaRend(h) && enDep(h.deporte) && mhPasa(h) && pasaMer(h));
    if (CAi.length) filas.push({ ...fila('Informativos que se cayeron', CAi), clave: 'caidos-info', xs: CAi, caidos: true });
    caja.append(el('h3', 'pk-tit', `Por tipo de pick${fMer ? ` · ${MERCADOS.find(([v]) => v === fMer)[1]}` : ''}`));
    const t = el('table', 'mh-tabla mh-apretada'); const th = el('thead'); const tr0 = el('tr');
    for (const [h, cl] of [['Tipo', ''], ['Picks', 'n'], ['Récord', 'n'], ['Unidades', 'n'], ['Rend.', 'n'], ['Cierre', 'n']]) tr0.append(el('th', cl, h));
    th.append(tr0); t.append(th);
    const tb = el('tbody');
    for (const f of filas) {
      const tr = el('tr', (f.sub ? 'mh-liga' : 'mh-tipo-' + String(f.clave).split(':')[0]) + (f.caidos ? ' mh-caidos' : '') + ' mh-clic' + (mhTipoSel === f.clave ? ' mh-sel' : ''));
      tr.tabIndex = 0;
      tr.setAttribute('aria-expanded', String(f.desplegable ? abiertoCTF : mhTipoSel === f.clave));
      const abrir = () => { mhTipoSel = mhTipoSel === f.clave || (f.clave === 'dale' && abiertoCTF) ? null : f.clave; pintarMotorHist(); const d = document.getElementById('mh-tipo-lista'); if (d) d.scrollIntoView({ behavior: 'smooth', block: 'start' }); };
      tr.addEventListener('click', abrir);
      tr.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); abrir(); } });
      tr.append(el('td', '', f.desplegable ? `${abiertoCTF ? '▾' : '▸'} ${f.nom}` : f.nom), el('td', 'n', f.l < f.n ? `${f.l}/${f.n}` : String(f.n)), el('td', 'n', f.l ? `${f.g}-${f.p}` : '—'),
        el('td', 'n ' + (f.l ? signo(f.u) : ''), f.l ? F.u(f.u) : '—'), el('td', 'n ' + (f.l ? signo(f.u) : ''), f.l ? F.pcts(f.u / f.l) : '—'),
        el('td', 'n ' + (f.clv != null ? signo(f.clv) : ''), f.clv != null ? F.pcts(f.clv) : '—'));
      tb.append(tr);
    }
    t.append(tb);
    const cj = el('div', 'caja mh-caja'); cj.append(t); caja.append(cj);
    // detalle: las apuestas del tipo que se tocó
    const sel = mhTipoSel == null ? null : filas.find((f) => f.clave != null && f.clave === mhTipoSel);
    if (!sel) { caja.append(el('p', 'nota', 'Toca un tipo para ver sus apuestas')); return; }
    const box = el('div', 'mh-tipo-lista'); box.id = 'mh-tipo-lista';
    const RES = { GANADO: 'Ganado', PERDIDO: 'Perdido', PUSH: 'Nulo', NULO: 'Nulo' };
    const filaAp = (dia, partido, apuesta, cuota, r, u, id) => {
      const f2 = el('div', 'pk-fila' + (id ? ' mh-clic' : ''));
      const iz = el('div', '');
      iz.append(el('div', 'pk-f1', `${apuesta} · ${cuota.toFixed(2)}`), linea('pk-f2', `${F.dia(dia)} · `, partido));
      const de = el('div', 'pk-de');
      de.append(el('div', r === 'Ganado' ? 'pos' : r === 'Perdido' ? 'neg' : '', r), el('div', 'pk-f2 ' + (u == null ? '' : signo(u)), u == null ? '' : `${F.u(u)} u`));
      f2.append(iz, de);
      if (id) { f2.tabIndex = 0; f2.addEventListener('click', () => abrirJuego(id)); f2.addEventListener('keydown', (e) => { if (e.key === 'Enter') abrirJuego(id); }); }
      box.append(f2);
    };
    let n = 0;
    if (sel.clave === 'pick') {
      box.append(el('h3', 'pk-tit', `Apuestas · Pick (${picksJug.length})`));
      for (const x of [...picksJug].sort((a, b) => String(b.inicio).localeCompare(String(a.inicio)))) {
        const marc = x.marcador ? ` · ${volteado(x.marcador)}` : '';
        filaAp(x.sin_hora ? String(x.inicio).slice(0, 10) : diaCcs(x.inicio), duelo(x, `${marc}${x.estado === 'retirado' ? ' · se cayó' : ''}`), x.apuesta, x.cuota,
          RES[x.resultado] || 'Pendiente', x.unidades, x.juego);
        n++;
      }
    } else {
      box.append(el('h3', 'pk-tit', `Apuestas · ${sel.nom.replace('· ', 'Pick CTF · ')} (${sel.xs.length})`));
      for (const h of [...sel.xs].sort((a, b) => String(b.inicio).localeCompare(String(a.inicio)))) {
        const marc = h.marcador ? ` · ${volteado(h.marcador)}` : h.real != null ? ` · hizo ${h.real}` : '';
        const cayo = h.estado !== 'retirado' ? '' : h.avisado ? ' · se cayó tras el aviso' : ` · se cayó${h.motivo ? ': ' + h.motivo : ''}`;
        const ap = sel.clave === 'caidos-info' ? `${NOM_CAT[catDe(h)] || ''}: ${h.apuesta}` : h.apuesta;
        filaAp(diaCcs(h.inicio), duelo(h, `${marc}${cayo}`), ap, h.primero.cuota,
          RES[h.resultado] || (h.estado === 'vivo' ? 'Por jugar' : 'Pendiente'), h.unidades, juegoDePD(h));
        n++;
      }
    }
    if (!n) box.append(el('p', 'vacio', 'No hay apuestas de este tipo con estos filtros.'));
    caja.append(box);
  };
  const tablasResumen = (caja, parte = 'picks') => {
    const jug = (AH.juegos || []).filter((x) => x.res && enDep(x.deporte) && mhPasa(x));
    if (!jug.length) { if (parte === 'picks') { cuadroTipos(caja, []); cuadroPorDia(caja); } caja.append(el('p', 'vacio', 'No hay juegos jugados con estos filtros.')); return; }
    // filas: cada deporte; el fútbol se abre por liga
    const grupos = [];
    for (const d2 of DEP_ORDEN) {
      const xs = jug.filter((x) => x.deporte === d2);
      if (!xs.length) continue;
      if (d2 === 'Fútbol') {
        grupos.push({ nom: 'Fútbol (todas)', xs, total: true });
        const ligas = [...new Set(xs.map((x) => x.liga))];
        ligas.sort((a2, b2) => xs.filter((x) => x.liga === b2).length - xs.filter((x) => x.liga === a2).length);
        for (const lg of ligas) grupos.push({ nom: `${bandera(lg)} ${lg.split(' · ').pop()}`, xs: xs.filter((x) => x.liga === lg), liga: true, clave: lg });
      } else {
        const ls = [...new Set(xs.map((x) => x.liga))];
        grupos.push({ nom: d2, xs, clave: ls.length === 1 ? ls[0] : null });
      }
    }
    if (varias()) grupos.push({ nom: 'Total', xs: jug, total: true });
    const pctT = (a2, n) => (n ? pct0(a2 / n) : '—');
    const cuadro = (titulo, nota, filtro, cols) => {
      caja.append(el('h3', 'pk-tit', titulo));
      const t = el('table', 'mh-tabla'); const th = el('thead'); const tr0 = el('tr');
      tr0.append(el('th', '', dep === 'Fútbol' ? 'Liga' : 'Deporte / liga'));
      for (const [h] of cols) tr0.append(el('th', 'n', h));
      th.append(tr0); t.append(th);
      const tb = el('tbody');
      let filas = 0;
      for (const g of grupos) {
        const xs = g.xs.filter(filtro);
        if (!xs.length) continue;
        const o = statsGrupo(xs);
        const tr = el('tr', (g.total ? 'mh-total' : g.liga ? 'mh-liga' : '') + (g.clave ? ' mh-clic' : ''));
        const td0 = el('td', '', g.nom);
        tr.append(td0);
        if (g.clave) {
          // toca la liga: la lista de abajo queda con esa liga (y el día que ya esté elegido)
          tr.tabIndex = 0;
          tr.setAttribute('role', 'button');
          tr.title = 'Ver los juegos de esta liga';
          const ir = () => {
            mhLiga = g.clave; mhTope = 40; mhSec = 'juegos'; pintarMotorHist();
            const dest = $('#mh-lista-tit');
            if (dest) dest.scrollIntoView({ behavior: 'smooth', block: 'start' });
          };
          tr.addEventListener('click', ir);
          tr.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); ir(); } });
        }
        for (const [, f, cl] of cols) tr.append(el('td', 'n ' + (cl ? cl(o) : ''), f(o)));
        tb.append(tr); filas += 1;
      }
      if (!filas) { const tr = el('tr'); const td = el('td', 'vacio', 'Todavía sin juegos calificados.'); td.colSpan = cols.length + 1; tr.append(td); tb.append(tr); }
      t.append(tb);
      const cj = el('div', 'caja mh-caja'); cj.append(t); caja.append(cj);
    };
    // si el mercado o el motor no estaban en todos los juegos, se dice en cuántos (entre paréntesis)
    const pctN = (a2, n, tot) => (n ? `${pct0(a2 / n)}${n < tot ? ` (${n})` : ''}` : '—');
    const colsAciertos = [['Juegos', (o) => String(o.n)], ['Final', (o) => pctT(o.fin, o.n)], ['Mercado', (o) => pctN(o.mer, o.nm, o.n)], ['Motor', (o) => pctN(o.mot, o.nmo, o.n)]];
    const colsPicks = [['Picks', (o) => String(o.pk)], ['Récord', (o) => `${o.g}-${o.p}`], ['Unidades', (o) => F.u(o.u), (o) => signo(o.u)],
      ['Rend.', (o) => (o.pk ? F.pcts(o.u / o.pk) : '—'), (o) => signo(o.u)]];
    const pkJ = pickPorJuego();
    const conPick = (x) => !!pkJ[x.id];
    if (parte === 'picks') { cartera(caja); ventajaReal(caja); cuadroTipos(caja, pickReg().filter((x) => enDep(x.deporte) && mhPasa(x))); cuadroPorDia(caja); return; }
    cuadro('Pick por liga', 'Solo el Pick verde (cuota menor a 1.70).', (x) => (pkJ[x.id] || []).some(pasaMer), colsPicks);
    cuadro('Favorito acertado por liga', 'Juegos sin pick · entre paréntesis, en cuántos hubo dato.', (x) => !conPick(x), colsAciertos);
    cuadro('Todos los juegos', '', () => true, [...colsAciertos, ['Picks', (o) => (o.pk ? `${o.g}-${o.p}` : '—')], ['Unid.', (o) => (o.pk ? F.u(o.u) : '—'), (o) => (o.pk ? signo(o.u) : '')]]);
  };

  // ---------------------------------------------------------------- Historial de altas y bajas (props y totales)
  let alLiga = '';
  let alDia = '';
  let alTope = 40;
  const pintarAltas = (caja) => {
    notaCab('#mh-nota', '');
    const C = PRS ? PRS.cols : [];
    const I = Object.fromEntries(C.map((c, i) => [c, i]));
    const filasP = (PRS ? PRS.filas : []).filter((r) => enDep(r[I.deporte]));
    // alta o baja del partido (puntos, goles, carreras): del historial de juegos
    const totDe = (x) => {
      const t = x.tot || {};
      return { linea: t.linea != null ? t.linea : x.tot_linea, p: t.p_alta != null ? t.p_alta : x.p_over, esp: t.esp != null ? t.esp : x.tot_esp, fuente: t.fuente };
    };
    const tots = (AH && AH.juegos ? AH.juegos : []).filter((x) => x.res && enDep(x.deporte)
      && (totDe(x).linea != null || totDe(x).esp != null));
    const ligas = [...new Set([...filasP.map((r) => r[I.liga]), ...tots.map((x) => x.liga)])].sort();
    const dias = [...new Set([...filasP.map((r) => r[I.dia]), ...tots.map((x) => diaCcs(x.inicio))])].sort().reverse();
    if (alLiga && !ligas.includes(alLiga)) alLiga = '';
    if (alDia && !dias.includes(alDia)) alDia = '';
    const fb = el('div', 'mh-filtros');
    const sel = (etq, ops, val, set) => {
      const l = el('label', 'mh-sel'); l.append(el('span', '', etq));
      const s2 = el('select');
      for (const [v, t] of ops) { const o = el('option', '', t); o.value = v; if (v === val) o.selected = true; s2.append(o); }
      s2.addEventListener('change', () => { set(s2.value); alTope = 40; pintarMotorHist(); });
      l.append(s2); return l;
    };
    fb.append(sel('Liga', [['', 'Todas'], ...ligas.map((lg) => [lg, `${bandera(lg)} ${lg}`])], alLiga, (v) => { alLiga = v; }),
      sel('Día', [['', 'Todos los días'], ...dias.map((d2) => [d2, F.dia(d2 + 'T12:00-04:00')])], alDia, (v) => { alDia = v; }));
    caja.append(fb);
    const pasaR = (r) => (!alLiga || r[I.liga] === alLiga) && (!alDia || r[I.dia] === alDia);
    const pasaT = (x) => (!alLiga || x.liga === alLiga) && (!alDia || diaCcs(x.inicio) === alDia);
    const P = filasP.filter(pasaR);
    const T2 = tots.filter(pasaT);
    const vacioP = !P.length;
    const sumar = (rs) => {
      const o = { n: 0, ok: 0, sp: 0, n6: 0, ok6: 0 };
      for (const r of rs) { o.n += r[I.n]; o.ok += r[I.ok]; o.sp += r[I.sum_p]; if (r[I.tramo] >= 6) { o.n6 += r[I.n]; o.ok6 += r[I.ok]; } }
      return o;
    };
    const tabla = (titulo, nota, grupos, cols) => {
      if (!grupos.length) return;
      if (titulo) caja.append(el('h3', 'pk-tit', titulo));
      const t = el('table', 'mh-tabla'); const th = el('thead'); const tr0 = el('tr');
      tr0.append(el('th', '', ''));
      for (const [h] of cols) tr0.append(el('th', 'n', h));
      th.append(tr0); t.append(th);
      const tb = el('tbody');
      for (const g of grupos) {
        const tr = el('tr', g.cl || '');
        tr.append(el('td', '', g.nom));
        for (const [, f, cl] of cols) tr.append(el('td', 'n ' + (cl ? cl(g.o) : ''), f(g.o)));
        tb.append(tr);
      }
      t.append(tb);
      const cj = el('div', 'caja mh-caja'); cj.append(t); caja.append(cj);
    };
    const pc = (a2, n) => (n ? pct0(a2 / n) : '—');
    const colorAc = (o) => (!o.n ? '' : o.ok / o.n >= o.sp / o.n - 0.03 ? 'pos' : 'neg');
    const cols = [['Líneas', (o) => nf(0).format(o.n)], ['Acertó', (o) => pc(o.ok, o.n), colorAc], ['Decía', (o) => pc(o.sp, o.n)],
      ['Con 60 %+', (o) => (o.n6 ? `${pc(o.ok6, o.n6)} (${o.n6})` : '—')]];
    // ---- 1 · alta o baja del partido (lo principal)
    const UNI = { NBA: 'puntos', NCAAB: 'puntos', NFL: 'puntos', NCAAF: 'puntos', 'Fútbol': 'goles', LVBP: 'carreras', LIDOM: 'carreras', LMP: 'carreras', NHL: 'goles' };
    const totJ = T2.filter((x) => !x.prorroga).map((x) => {
      const t = totDe(x); const real = x.res[0] + x.res[1];
      const conLinea = t.linea != null && t.p != null && real !== t.linea;
      const alta = conLinea ? t.p >= 0.5 : null;
      return { x, t, real, conLinea, alta, pl: conLinea ? (alta ? t.p : 1 - t.p) : null, ok: conLinea ? (real > t.linea) === alta : null };
    });
    if (totJ.length) {
      caja.append(el('h3', 'pk-tit', 'Altas y bajas del partido'));
      const grupos = [];
      const g1 = (nom, xs, cl) => {
        const c = xs.filter((y) => y.conLinea);
        const e = xs.filter((y) => y.t.esp != null);
        grupos.push({ nom, cl, o: { n: xs.length, nl: c.length, ok: c.filter((y) => y.ok).length, sp: c.reduce((a2, y) => a2 + y.pl, 0),
          n6: c.filter((y) => y.pl >= 0.6).length, ok6: c.filter((y) => y.pl >= 0.6 && y.ok).length,
          alt: c.filter((y) => y.real > y.t.linea).length, err: e.length ? e.reduce((a2, y) => a2 + Math.abs(y.t.esp - y.real), 0) / e.length : null, ne: e.length } });
      };
      for (const d2 of DEP_ORDEN) {
        const xs = totJ.filter((y) => y.x.deporte === d2);
        if (!xs.length) continue;
        if (d2 === 'Fútbol') {
          g1('Fútbol (todas)', xs, 'mh-total');
          const ls = [...new Set(xs.map((y) => y.x.liga))].sort((a2, b2) => xs.filter((y) => y.x.liga === b2).length - xs.filter((y) => y.x.liga === a2).length);
          for (const lg of ls) g1(`${bandera(lg)} ${lg.split(' · ').pop()}`, xs.filter((y) => y.x.liga === lg), 'mh-liga');
        } else g1(d2, xs);
      }
      const pc2 = (a2, n) => (n ? pct0(a2 / n) : '—');
      tabla('', '', grupos, [['Juegos', (o) => String(o.n)], ['Con línea', (o) => String(o.nl)], ['Acertó', (o) => pc2(o.ok, o.nl), (o) => (!o.nl ? '' : o.ok / o.nl >= o.sp / o.nl - 0.03 ? 'pos' : 'neg')],
        ['Decía', (o) => pc2(o.sp, o.nl)], ['Con 60 %+', (o) => (o.n6 ? `${pc2(o.ok6, o.n6)} (${o.n6})` : '—')], ['Salió alta', (o) => pc2(o.alt, o.nl)],
        ['Error', (o) => (o.err == null ? '—' : nf(1).format(o.err))]]);
      // lista de juegos
      const box = el('div', 'pk-lista');
      const orden = [...totJ].sort((a2, b2) => b2.x.inicio.localeCompare(a2.x.inicio));
      for (const y of orden.slice(0, alTope)) {
        const { x, t, real } = y;
        const fila = el('div', 'pk-fila');
        const iz = el('div', '');
        iz.append(linea('pk-f1', duelo(x, '', x.res)),
          el('div', 'pk-f2', `${F.dia(x.inicio)} · ${x.liga || x.deporte} · total ${nf(0).format(real)} ${UNI[x.deporte] || ''}`),
          el('div', 'pk-f2', [t.linea != null ? `Línea ${nf(1).format(t.linea)}${t.fuente === 'mercado' ? ' (mercado)' : ''}` : 'Sin línea',
            t.esp != null ? `esperaba ${nf(1).format(t.esp)}` : '', y.conLinea ? `decía ${y.alta ? 'Alta' : 'Baja'} ${pct0(y.pl)}` : ''].filter(Boolean).join(' · ')));
        const de = el('div', 'pk-de mh-etqs');
        if (y.conLinea) de.append(el('span', 'mk-etq ' + (y.ok ? 'pos' : 'neg'), `${real > t.linea ? 'Alta' : 'Baja'} ${y.ok ? '✓' : '✗'}`));
        else if (t.linea != null && real === t.linea) de.append(el('span', 'mk-etq', 'Empate con la línea'));
        else if (t.esp != null) de.append(el('span', 'mk-etq', `${real > t.esp ? '+' : ''}${nf(1).format(real - t.esp)} vs lo esperado`));
        fila.append(iz, de);
        box.append(fila);
      }
      caja.append(box);
      if (orden.length > alTope) {
        const b = el('button', 'mas-btn', 'Ver más juegos'); b.type = 'button';
        b.addEventListener('click', () => { alTope += 60; pintarMotorHist(); });
        caja.append(b);
      }
    }
    caja.append(el('h3', 'pk-tit mh-sep', 'Apuestas por jugador'));
    // 1 · por deporte / liga (jugadores)
    const PJ = P.filter((r) => r[I.tipo] === 'j');
    const porGrupo = (rs, clave) => {
      const out = [];
      for (const d2 of DEP_ORDEN) {
        const xs = rs.filter((r) => r[I.deporte] === d2);
        if (!xs.length) continue;
        if (d2 === 'Fútbol') {
          out.push({ nom: 'Fútbol (todas)', o: sumar(xs), cl: 'mh-total' });
          for (const lg of [...new Set(xs.map((r) => r[I.liga]))]) out.push({ nom: `${bandera(lg)} ${lg.split(' · ').pop()}`, o: sumar(xs.filter((r) => r[I.liga] === lg)), cl: 'mh-liga' });
        } else out.push({ nom: d2, o: sumar(xs) });
      }
      if (out.length > 1 && clave) out.push({ nom: 'Total', o: sumar(rs), cl: 'mh-total' });
      return out;
    };
    if (vacioP) caja.append(el('p', 'vacio', 'Las líneas por jugador se guardan desde el 28-nov en la noche: se califican unas 3 horas después de terminar cada juego.'));
    tabla('', '«Acertó»: cuántas veces pasó el lado (Más o Menos) que el modelo veía más probable. «Decía»: la probabilidad promedio que le daba. Si «Acertó» se parece a «Decía», las probabilidades son honestas.',
      porGrupo(PJ, true), cols);
    // 2 · por estadística
    const est = [];
    for (const d2 of DEP_ORDEN) {
      const xs = PJ.filter((r) => r[I.deporte] === d2);
      for (const k2 of [...new Set(xs.map((r) => r[I.k]))]) est.push({ nom: `${varias() ? d2 + ' · ' : ''}${CORTO[k2] || k2}`, o: sumar(xs.filter((r) => r[I.k] === k2)) });
    }
    tabla('Por estadística', '', est, cols);
    // detalle del día
    const diaDet = alDia || (PRS && PRS.dias ? [...PRS.dias].reverse().find((d2) => filasP.some((r) => r[I.dia] === d2)) : '');
    if (!diaDet) return;
    caja.append(el('h3', 'pk-tit', `Por jugador: detalle del ${F.dia(diaDet + 'T12:00-04:00')}`));
    const box = el('div', 'pk-lista');
    caja.append(box);
    const pintarDia = (doc) => {
      box.replaceChildren();
      const js = Object.values(doc.juegos || {}).filter((g) => g.estado === 'final' && enDep(g.deporte) && (!alLiga || g.liga === alLiga))
        .sort((a2, b2) => a2.inicio.localeCompare(b2.inicio));
      if (!js.length) { box.append(el('p', 'vacio', 'Sin juegos calificados ese día con estos filtros.')); return; }
      for (const g of js) {
        const filas = g.f.filter((f) => f[6] != null).map((f) => {
          const [lado, , nom, k2, media, lineas, real] = f;
          const [linea, pm] = lineas.reduce((a2, b2) => (Math.abs(b2[1] - 0.5) < Math.abs(a2[1] - 0.5) ? b2 : a2));
          const mas = pm >= 0.5;
          return { lado, nom, k2, media, linea, p: mas ? pm : 1 - pm, mas, real, ok: real !== linea && (real > linea) === mas };
        });
        if (!filas.length) continue;
        const ac = filas.filter((f) => f.ok).length;
        const d = el('details', 'mh-juego');
        const s2 = el('summary', 'pk-fila');
        const iz = el('div', '');
        iz.append(linea('pk-f1', duelo(g)), el('div', 'pk-f2', `${g.liga} · ${filas.length} líneas`));
        const de = el('div', 'pk-de mh-etqs');
        de.append(el('span', 'mk-etq ' + (ac / filas.length >= 0.5 ? 'pos' : 'neg'), `${ac} de ${filas.length}`));
        s2.append(iz, de); d.append(s2);
        const t = el('table', 'pj-tabla mh-al');
        const th = el('tr'); for (const h of ['', 'Línea', 'Decía', 'Pasó']) th.append(el('th', h ? 'n' : '', h));
        const thead = el('thead'); thead.append(th); t.append(thead);
        const tb = el('tbody');
        for (const f of filas) {
          const tr = el('tr');
          const td0 = el('td', ''); td0.append(el('b', '', f.lado === 'eq' ? (CORTO[f.k2] || f.k2) : f.nom), el('span', 'mh-al-k', f.lado === 'eq' ? 'del partido' : (CORTO[f.k2] || f.k2)));
          tr.append(td0, el('td', 'n', nf(1).format(f.linea)), el('td', 'n', `${f.mas ? 'Más' : 'Menos'} ${pct0(f.p)}`), el('td', 'n ' + (f.ok ? 'pos' : 'neg'), `${fmtN(f.real, f.k2)} ${f.ok ? '✓' : '✗'}`));
          tb.append(tr);
        }
        t.append(tb);
        const det = el('div', 'mh-det'); det.append(t); d.append(det);
        box.append(d);
      }
      if (!box.children.length) box.append(el('p', 'vacio', 'Sin líneas calificadas ese día con estos filtros.'));
    };
    if (PDIA[diaDet]) pintarDia(PDIA[diaDet]);
    else {
      box.append(el('p', 'vacio', 'Cargando el detalle…'));
      leerJSON(`datos/props/${diaDet}.json`).then((doc) => { PDIA[diaDet] = doc; pintarDia(doc); })
        .catch(() => { box.replaceChildren(el('p', 'vacio', 'No se pudo cargar el detalle de ese día.')); });
    }
  };

  // 21-dic (Andrés): ¿se da lo que dice el mercado? Movimientos de la línea (de la apertura a la última foto antes del juego)
  // y su resultado (datos/mercado_historial.json, lo llena mercado_historial.py)
  let MH_ = null, mhmFuerte = true, mhmTope = 40;
  const nLin = (x) => String(x).replace('-', '−');
  // resultado de cada movimiento de un juego: ok = true/false, null = push o sin jugar
  const movsDe = (r) => {
    const out = [], fin = r.r && !r.x, dif = fin ? r.r[0] - r.r[1] : null, sum = fin ? r.r[0] + r.r[1] : null;
    const lado = (v) => (!fin || v === 0 ? null : v > 0);
    const nom = (k) => (k === 'l' ? r.l : k === 'v' ? r.v : 'el empate');
    const deL = (k, ln) => { const x = k === 'l' ? ln : -ln; return x === 0 ? 'parejo' : (x > 0 ? '+' : '−') + Math.abs(x); };
    if (r.g) out.push({ k: 'g', f: r.g[3], a: r.g[1], c: r.g[2], ok: fin ? { l: dif > 0, v: dif < 0, e: dif === 0 }[r.g[0]] : null, eq: r.g[0], t: `Ganador: se fue con ${nom(r.g[0])}, ${pct0(r.g[1])} → ${pct0(r.g[2])}` });
    if (r.h) { const s = r.h[0] === 'l' ? 1 : -1; out.push({ k: 'h', f: r.h[3], oka: lado((dif + r.h[1]) * s), ok: lado((dif + r.h[2]) * s), eq: r.h[0], t: `Hándicap: hacia ${nom(r.h[0])}, ${deL(r.h[0], r.h[1])} → ${deL(r.h[0], r.h[2])}` }); }
    if (r.t) { const s = r.t[0] === 'o' ? 1 : -1; out.push({ k: 't', f: r.t[3], sube: s > 0, oka: lado((sum - r.t[1]) * s), ok: lado((sum - r.t[2]) * s), t: `Total: ${s > 0 ? 'subió' : 'bajó'} de ${r.t[1]} a ${r.t[2]} (hacia el ${s > 0 ? 'Más' : 'Menos'})` }); }
    for (const [m, l2, ln, din, bol] of r.dk || []) {
      const s = l2 === 'l' || l2 === 'o' ? 1 : -1;
      out.push({ k: m === 'h' ? 'dh' : 'dt', f: 1, ok: lado(((m === 'h' ? dif : sum) + (m === 'h' ? ln : -ln)) * s), eq: m === 'h' ? l2 : null,
        t: `Dinero fuerte: ${m === 'h' ? `${nom(l2)} ${deL(l2, ln)}` : `${l2 === 'o' ? 'Más' : 'Menos'} de ${ln}`} (${din} % del dinero, ${bol} % de los boletos)` });
    }
    return out;
  };
  // 24-dic: registro del «Recomendado por el dinero» (dinero.json): lo de después del 24-dic y lo que dio al medir la regla
  const histDinero = (caja) => {
    const xs = DIN && DIN.hist ? Object.values(DIN.hist).filter((h) => enDep(h.d)) : [];
    if (!xs.length) return;
    caja.append(el('h3', 'pk-tit', 'Recomendado por el dinero (en prueba)'));
    const cu = (f) => { const v = xs.filter((h) => h.r && f(h)); return { g: v.filter((h) => h.r === 'G').length, p: v.filter((h) => h.r === 'P').length, u: v.reduce((a, h) => a + h.u, 0) }; };
    const t = el('table', 'mh-tabla mh-apretada'), th = el('thead'), tr0 = el('tr'), tb = el('tbody');
    ['', 'Desde 24-dic', 'Unid.', '21 al 23-dic', 'Unid.'].forEach((h, i) => tr0.append(el('th', i ? 'n' : '', h))); th.append(tr0); t.append(th);
    for (const [n, m] of [['Hándicap', 'hcp'], ['Total', 'tot'], ['Todo', '']]) {
      const tr = el('tr'); tr.append(el('td', '', n));
      for (const bf of [false, true]) {
        const o = cu((h) => !!h.bf === bf && (!m || h.m === m)), hay = o.g + o.p > 0;
        tr.append(el('td', 'n', hay ? `${o.g}-${o.p}` : '—'), el('td', 'n ' + (!hay ? '' : o.u > 0 ? 'pos' : o.u < 0 ? 'neg' : ''), hay ? F.u(o.u) : '—'));
      }
      tb.append(tr);
    }
    t.append(tb); const cj = el('div', 'caja mh-caja'); cj.append(t); caja.append(cj);
    caja.append(el('p', 'nota', 'Del 21 al 23-dic se escogió la regla: lo que cuenta es lo de después. Unidades a la cuota de DraftKings.'));
    const de = el('details', 'din-lista'); de.append(el('summary', '', `Ver las ${xs.length}`));
    for (const h of xs) {
      const q = el('p', 'mhm-m'), ic = el('i', h.r === 'G' ? 'si' : h.r === 'P' ? 'no' : '', h.r === 'G' ? '✓' : h.r === 'P' ? '✗' : h.r ? '=' : '·');
      ic.setAttribute('aria-label', h.r === 'G' ? 'Se dio' : h.r === 'P' ? 'No se dio' : h.r ? 'No cuenta' : 'Pendiente');
      q.append(ic, linea('mhm-t', `${h.apuesta} (${F.am(h.am)}) · `, duelo(h, ` · ${h.res ? `${h.res[0]}-${h.res[1]}` : `${F.dia(h.inicio)} ${hhmm(h.inicio)}`}`)));
      de.append(q);
    }
    caja.append(de);
  };
  const pintarMercadoHist = (caja) => {
    if (!MH_) {
      caja.append(el('p', 'vacio', 'Cargando el historial del mercado…'));
      leerJSON('datos/mercado_historial.json').then((d) => { MH_ = d; if (mhVista === 'mercado') pintarMotorHist(); })
        .catch(() => { caja.lastChild.textContent = 'No se pudo cargar el historial del mercado.'; });
      return;
    }
    const todos = Object.values(MH_.juegos).filter((r) => enDep(r.d)).map((r) => ({ r, m: movsDe(r) }));
    notaCab('#mh-nota', `Desde el ${F.dia(MH_.desde + 'T12:00-04:00')} · actualizado ${h12(MH_.generado.slice(11, 16))}`);
    histDinero(caja);
    const sb = el('div', 'chips mh-secs'); sb.setAttribute('role', 'group'); sb.setAttribute('aria-label', 'Qué movimientos se cuentan');
    for (const [v, t] of [[true, 'Movimientos fuertes'], [false, 'Todos']]) {
      const b = el('button', '', t); b.type = 'button'; b.setAttribute('aria-pressed', String(v === mhmFuerte));
      b.addEventListener('click', () => { mhmFuerte = v; mhmTope = 40; pintarMotorHist(); }); sb.append(b);
    }
    caja.append(sb);
    const vale = (m) => !mhmFuerte || m.f;
    const M = todos.flatMap(({ r, m }) => m.filter(vale).map((x) => ({ ...x, d: r.d, x90: r.x })));
    const pc = (xs, c = 'ok') => { const v = xs.filter((x) => x[c] != null); return { n: v.length, g: v.filter((x) => x[c]).length }; };
    const T = (o) => (o.n ? pct0(o.g / o.n) : '—');
    const tabla = (titulo, nota, cab, filas) => {
      if (!filas.length) return;
      caja.append(el('h3', 'pk-tit', titulo)); if (nota) caja.append(el('p', 'nota', nota));
      const t = el('table', 'mh-tabla mh-apretada'), th = el('thead'), tr0 = el('tr'), tb = el('tbody');
      cab.forEach((h, i) => tr0.append(el('th', i ? 'n' : '', h))); th.append(tr0); t.append(th);
      for (const f of filas) { const tr = el('tr'); f.forEach((c, i) => tr.append(el('td', i ? 'n ' + ((c && c.cl) || '') : '', c && c.v != null ? c.v : c))); tb.append(tr); }
      t.append(tb); const cj = el('div', 'caja mh-caja'); cj.append(t); caja.append(cj);
    };
    // verde o rojo solo con 100 o más juegos y lejos de lo que hace falta para ganar a −110 (52,4 %)
    const col = (o) => ({ v: T(o), cl: o.n >= 100 && o.g / o.n >= 0.524 + 1.6 * Math.sqrt(0.25 / o.n) ? 'pos' : '' });
    const G = M.filter((x) => x.k === 'g' && x.ok != null), L = M.filter((x) => x.k === 'h' || x.k === 't');
    const med = (xs, c) => (xs.length ? xs.reduce((a, x) => a + x[c], 0) / xs.length : 0);
    const la = pc(L, 'oka'), lc = pc(L);
    if (lc.n < 1 && !G.length) caja.append(el('p', 'vacio', 'Todavía no hay movimientos calificados de este deporte.'));
    else {
      const fr = [];
      if (lc.n >= 30) fr.push(`Hándicap y total: se dio ${T(la)} con la apertura y ${T(lc)} con la última línea.`);
      if (G.length >= 30) fr.push(`Ganador: ganó ${T(pc(G))}; su cuota final decía ${pct0(med(G, 'c'))}.`);
      if (!fr.length) fr.push('Todavía son pocos juegos para sacar conclusiones.');
      fr.forEach((x, i) => caja.append(el('p', i ? 'nota' : 'an-desc-lect', x)));
    }
    const sel = (k, f) => M.filter((x) => x.k === k && (!f || f(x)));
    const fl = (n, xs, sinA) => { const c = pc(xs); return c.n ? [n, String(c.n), sinA ? '—' : col(pc(xs, 'oka')), col(c)] : null; };
    tabla('Hándicap y total: ¿se dio?', 'A −110 hace falta 52,4 %', ['Movimiento', 'Juegos', 'Con la apertura', 'Con la última'],
      [fl('Hándicap', sel('h')), fl('Total', sel('t')), fl('· el total subió', sel('t', (x) => x.sube)), fl('· el total bajó', sel('t', (x) => !x.sube)),
        fl('Dinero fuerte · hándicap', sel('dh'), true), fl('Dinero fuerte · total', sel('dt'), true)].filter(Boolean));
    const porDep = (f) => DEP_ORDEN.map((d) => f(d)).filter(Boolean);
    const gan = (n, xs) => (xs.length ? [n, String(xs.length), T(pc(xs)), pct0(med(xs, 'a')), pct0(med(xs, 'c'))] : null);
    tabla('Ganador: ¿ganó el equipo al que se fue?', '', ['', 'Juegos', 'Ganó', 'Abrió en', 'Cerró en'],
      varias() ? [gan('Todos', G), ...porDep((d) => gan(d, G.filter((x) => x.d === d)))].filter(Boolean) : [gan(dep, G)].filter(Boolean));
    if (varias()) tabla('Por deporte, con la última línea', '', ['', 'Hándicap', 'Juegos', 'Total', 'Juegos'], porDep((d) => {
      const h = pc(sel('h', (x) => x.d === d)), t = pc(sel('t', (x) => x.d === d)); return h.n || t.n ? [d, col(h), String(h.n), col(t), String(t.n)] : null; }));
    // la lista: primero lo de hoy sin terminar, después lo jugado
    const conM = todos.map(({ r, m }) => ({ r, m: m.filter(vale) })).filter((x) => x.m.length);
    const ahora = Date.now(), dia = (r) => diaCcs(r.i);
    const fila = ({ r, m }) => {
      const d = el('div', 'mhm-j'), cab = el('div', 'mhm-cab');
      const p = el('span', 'mk-partido'); p.append(marcaLiga(r.lg), partidoConEscudos(r.v, r.l));
      cab.append(p, el('b', 'mhm-res', r.r ? `${r.r[0]}-${r.r[1]}` : Date.parse(r.i) <= ahora ? 'En juego' : hhmm(r.i))); d.append(cab);
      for (const x of m) {
        const q = el('p', 'mhm-m' + (x.f ? ' fuerte' : ''));
        const ic = el('i', x.ok == null ? '' : x.ok ? 'si' : 'no', x.ok == null ? (r.r ? '=' : '·') : x.ok ? '✓' : '✗');
        ic.setAttribute('aria-label', x.ok == null ? (r.r ? 'No cuenta' : 'Pendiente') : x.ok ? 'Se dio' : 'No se dio');
        q.append(ic, el('span', '', x.t + (x.oka != null && x.oka !== x.ok ? (x.oka ? ' · con la apertura sí' : ' · con la apertura no') : ''))); d.append(q);
      }
      return d;
    };
    const lista = (tit, xs) => { if (!xs.length) return; caja.append(el('h3', 'pk-tit', tit)); const g = el('div', 'an-grupo mhm-l'); for (const x of xs) g.append(fila(x)); caja.append(g); };
    lista('Hoy, sin terminar', conM.filter((x) => !x.r.r && dia(x.r) === hoy()).sort((a, b) => (a.r.i < b.r.i ? -1 : 1)));
    const jug = conM.filter((x) => x.r.r), ver = jug.slice(0, mhmTope);
    let ult = null, ac = [];
    const cierra = () => { if (ac.length) { const o = pc(ac.flatMap((x) => x.m)); lista(`${F.dia(ult + 'T12:00-04:00')} · ${o.g} de ${o.n} se dieron`, ac); } };
    for (const x of ver) { const d = dia(x.r); if (d !== ult) { cierra(); ult = d; ac = []; } ac.push(x); }
    cierra();
    if (jug.length > mhmTope) { const b = el('button', 'mhm-mas', `Ver más (${jug.length - mhmTope})`); b.type = 'button'; b.addEventListener('click', () => { mhmTope += 60; const y = window.scrollY; pintarMotorHist(); window.scrollTo(0, y); }); caja.append(b); }
  };

  const pintarMotorHist = () => {
    const caja = $('#mh-cuerpo');
    caja.replaceChildren();
    const vs = el('div', 'pj-seg mh-vista');
    for (const [v, t] of [['juegos', 'Juegos y picks'], ['mercado', 'Mercado'], ['altas', 'Altas y bajas']]) {
      const b = el('button', '', t); b.type = 'button'; b.setAttribute('aria-pressed', String(v === mhVista));
      b.addEventListener('click', () => { mhVista = v; pintarMotorHist(); });
      vs.append(b);
    }
    caja.append(vs);
    if (mhVista === 'altas') { pintarAltas(caja); return; }
    if (mhVista === 'mercado') { pintarMercadoHist(caja); return; }
    if (!AH || !AH.resumen) { caja.append(el('p', 'vacio', 'El historial del motor se está armando.')); return; }
    const R = dep === 'Todos' ? AH.resumen.todos : FAMILIA[dep] ? { n: FAMILIA[dep].reduce((s, d) => s + ((AH.resumen.deportes[d] || {}).n || 0), 0) } : AH.resumen.deportes[dep];
    const juegos = (AH.juegos || []).filter((x) => x.res && enDep(x.deporte));
    notaCab('#mh-nota', `Desde el ${F.dia(AH.desde)} · actualizado ${h12(AH.generado.slice(11, 16))}`);
    if (!R || !R.n) {
      caja.append(el('p', 'vacio', 'Todavía no hay juegos calificados de este deporte.'));
      return;
    }
    {
      const w = el('details', 'mh-fil'), sm = el('summary', 'an-grupo-cab'), cu = el('div', 'mh-fil-c'); filtrosMH(cu);
      const pon = [...cu.querySelectorAll('select')].filter((x) => x.selectedIndex > 0).map((x) => x.selectedOptions[0].textContent.replace(/ \(\d+\)$/, ''));
      sm.append(el('span', 'lg-nom', pon.length ? `Filtros: ${pon.join(', ')}` : 'Filtrar por liga, día, mercado o casa'));
      w.append(sm, cu); w.open = pintarMotorHist.fil || matchMedia('(min-width: 760px)').matches;
      w.addEventListener('toggle', () => { pintarMotorHist.fil = w.open; }); caja.append(w);
    }
    // secciones del historial: una a la vez
    const sb = el('div', 'chips mh-secs');
    sb.setAttribute('role', 'group'); sb.setAttribute('aria-label', 'Parte del historial');
    for (const [v, t] of [['picks', 'Picks'], ['ligas', 'Por liga'], ['juegos', 'Juegos'], ['acierto', '¿Qué acertó?']]) {
      const b = el('button', '', t); b.type = 'button'; b.setAttribute('aria-pressed', String(v === mhSec));
      b.addEventListener('click', () => { mhSec = v; pintarMotorHist(); });
      sb.append(b);
    }
    caja.append(sb);
    if (mhSec === 'picks' || mhSec === 'ligas') { tablasResumen(caja, mhSec); return; }
    const jf = juegos.filter(mhPasa);
    if (mhSec === 'acierto') {
      const qa = cuadroAcerto(jf);
      if (qa) caja.append(qa);
      const om = cuadroOtrosMercados();
      if (om) caja.append(om);
      if (!qa && !om) caja.append(el('p', 'vacio', 'Sin juegos jugados con estos filtros.'));
      return;
    }
    caja.append(el('h3', 'pk-tit', mhDia ? `Totales del ${F.dia(mhDia + 'T12:00-04:00')}` : 'Totales'));
    // KPIs (con los filtros de liga y día)
    const k = el('div', 'mh-kpis');
    const kpi = (t, v, d, cl = '') => { const b = el('div', 'mh-kpi ' + cl); b.append(el('span', 'mh-k-t', t), el('b', '', v), el('span', 'mh-k-d', d)); k.append(b); };
    const ap = apuestasCalificadas().filter((y) => y.tipo === 'dale' || y.tipo === 'pick');
    if (ap.length) {
      const g = ap.filter((y) => y.r === 'G').length, p = ap.filter((y) => y.r === 'P').length, u = ap.reduce((a, y) => a + y.u, 0);
      kpi('Picks que cuentan (CTF + Pick)', `${g}-${p}`, `${F.u(u)} u · rendimiento ${F.pcts(u / ap.length)} · ${ap.length} calificados`, u >= 0 ? 'pos' : 'neg');
    } else kpi('Picks', 'Sin resultados', 'todavía no hay picks calificados');
    if (jf.length) {
      const o = statsGrupo(jf);
      kpi('Aciertos del favorito', pct0(o.fin / o.n), `${o.n} juegos · mercado ${o.nm ? pct0(o.mer / o.nm) : '—'} · motor ${o.nmo ? pct0(o.mot / o.nmo) : '—'}`);
      // error de probabilidad (Brier) en los juegos con mercado y motor
      let bm = 0, bo = 0, nb = 0;
      for (const x of jf) {
        const mp = motorP(x);
        if (!x.pm || !mp) continue;
        const L = ladosDe(x), qm = probs(x, x.pm), qo = probs(x, mp);
        bm += L.reduce((a, l2, i) => a + (qm[i] - (l2 === x.gano ? 1 : 0)) ** 2, 0);
        bo += L.reduce((a, l2, i) => a + (qo[i] - (l2 === x.gano ? 1 : 0)) ** 2, 0);
        nb += 1;
      }
      if (nb) {
        const dif = (bm - bo) / bm;
        kpi('Motor contra mercado', dif >= 0 ? `motor ${F.pcts(dif, 0)}` : `mercado ${F.pcts(-dif, 0)}`,
          `error de probabilidad en ${nb} juegos: ${dif >= 0 ? 'el motor acertó mejor' : 'el mercado acertó mejor'} (Brier ${nf(3).format(bo / nb)} vs ${nf(3).format(bm / nb)})`, dif >= 0 ? 'pos' : 'neg');
      }
    } else kpi('Juegos', 'Sin resultados', 'no hay juegos jugados con estos filtros');
    if (R.margen && !mhDia && !mhLiga) kpi('Error del margen', `${nf(1).format(R.margen.motor)} pts`, `motor · la línea de la casa ${nf(1).format(R.margen.linea)} pts (${R.margen.n} juegos)`, R.margen.motor <= R.margen.linea ? 'pos' : 'neg');
    caja.append(k);
    listaMH(caja);
    // calibración
    const cal = (dep !== 'Todos' && R.calibracion) ? R.calibracion : null;
    if (cal && cal.length) {
      caja.append(el('h3', 'pk-tit', '¿Sus probabilidades son confiables?'));
      const g = el('div', 'mh-cal');
      for (const b of cal) {
        const f = el('div', 'mh-cal-f');
        f.append(el('span', 'mh-cal-t', `Decía ${pct0(b.de)}–${pct0(b.a)}`));
        const barra = el('span', 'mh-cal-b');
        const p1 = el('i', 'mh-cal-p'); p1.style.width = `${b.p * 100}%`;
        const p2 = el('i', 'mh-cal-r'); p2.style.width = `${b.real * 100}%`;
        barra.append(p1, p2);
        f.append(barra, el('span', 'mh-cal-v', `${pct0(b.p)} → pasó ${pct0(b.real)} (${b.n})`));
        g.append(f);
      }
      caja.append(g);
      caja.append(el('p', 'nota', 'Barra clara: lo que decía · de color: lo que pasó.'));
    }
    // picks por nivel
    const niv = AH.resumen.niveles || {};
    if (dep === 'Todos' && Object.values(niv).some((x) => x.n)) {
      caja.append(el('h3', 'pk-tit', 'Picks por nivel'));
      const ul = el('div', 'mh-kpis');
      for (const [n2, x] of Object.entries(niv)) {
        if (!x.n) continue;
        const b = el('div', 'mh-kpi ' + (x.unidades > 0 ? 'pos' : x.unidades < 0 ? 'neg' : ''));
        b.append(el('span', 'mh-k-t', n2), el('b', '', x.liquidados ? `${x.ganados}-${x.perdidos}` : `${x.n} pend.`),
          el('span', 'mh-k-d', x.liquidados ? `${F.u(x.unidades)} u · cuota media ${nf(2).format(x.cuota_media)} · esperado ${F.u(x.esperado)} u` : 'sin resultados'));
        ul.append(b);
      }
      caja.append(ul);
    }
  };

  // ---------------------------------------------------------------- Pestaña Mercado
  const UMBRAL_TOT = { NBA: 3, NCAAB: 3, NFL: 2, NCAAF: 2.5, NHL: 0.5, 'Fútbol': 0.5, LVBP: 1, LIDOM: 1, LMP: 1 };
  const juegoMK = (j) => (JA && JA.juegos || []).find((x) => x.local === (j.n_local || j.local) && x.visita === (j.n_visita || j.visita)) || null;
  const pickDe = (g) => {
    if (!g) return null;
    const pd = (PD && PD.ahora ? PD.ahora : []).find((x) => x.juego === g.id);
    const pds = (PD && PD.ahora ? PD.ahora : []).filter((x) => x.juego === g.id);
    const fuerte = ['oro', 'dale'].map((k) => pds.find((x) => x.cat === k)).find(Boolean);
    if (fuerte) return NOM_CAT[fuerte.cat];
    if (g.apostar) return 'Pick';
    return pd ? NOM_CAT[pd.cat] : null;
  };
  const filaMercado = (j, detalle) => {
    const f = el('details', 'mk-fila');
    const s = el('summary', 'mk-row');
    const g = (JA && JA.juegos || []).find((x) => x.local === (j.n_local || j.local) && x.visita === (j.n_visita || j.visita));
    s.append(el('span', 'an-hora', new Date(j.inicio).toLocaleString('es-VE', { weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'America/Caracas' })));
    const cen = el('span', 'mk-cen');
    const mp = el('span', 'mk-partido'); mp.append(marcaLiga(j.liga), partidoConEscudos(j.n_visita || j.visita, j.n_local || j.local));
    cen.append(mp, el('span', 'mk-det', detalle));
    s.append(cen);
    const etq = [];
    if (j.volteo) etq.push(['Cambió el favorito', 'alerta']);
    if (j.reciente) etq.push(['Se mueve ahora', 'ahora']);
    const tp = pickDe(g);
    if (tp === 'Pick') {
      const cm = mercadoConPick(g, j);
      etq.push([cm === 'en contra' ? 'Pick en contra' : cm === 'a favor' ? 'Pick a favor' : 'Hay pick', cm === 'en contra' ? 'neg' : 'pos']);
    } else if (tp) etq.push([tp, tp === 'Pick CTF' ? 'mh-dale' : 'mh-bata']);
    const ch = el('span', 'mk-etqs');
    for (const [t, c] of etq) ch.append(el('span', 'mk-etq ' + c, t));
    s.append(ch);
    f.append(s);
    f.addEventListener('toggle', () => { if (f.open && f.childElementCount === 1) f.append(bloqueMercado(j, g && g.apostar ? g : null)); });
    return f;
  };
  const pintarMercado = () => {
    const caja = $('#mk-cuerpo');
    caja.replaceChildren();
    if (!MK || !MK.juegos) { caja.append(el('p', 'vacio', 'Todavía no hay datos del mercado.')); return; }
    const ahora = new Date();
    const xs0 = MK.juegos.filter((j) => enDep(j.deporte) && new Date(j.inicio) > ahora);
    // en la cuenta del filtro entra lo que se lista (lo que se movió), no todos los juegos
    anotar('mercado', xs0.filter((j) => (j.fuerte && j.hacia) || j.reciente || (j.dtot && Math.abs(j.dtot) >= (UMBRAL_TOT[j.deporte] || 99)) || (j.apertura_propia && j.total && j.po0 != null)));
    const xs = xs0.filter((j) => pasaF(j));
    notaCab('#mk-nota', actTxt(MK.generado));
    const seccion = (titulo, nota, lista, detalle) => {
      if (!lista.length) return;
      caja.append(el('h3', 'pk-tit', `${titulo} · ${lista.length}`));
      if (nota) caja.append(el('p', 'nota', nota));
      const g = el('div', 'an-grupo');
      // lo que toca un pick va primero
      for (const j of [...lista].sort((a, b) => (pickDe(juegoMK(b)) ? 1 : 0) - (pickDe(juegoMK(a)) ? 1 : 0))) g.append(filaMercado(j, detalle(j)));
      caja.append(g);
    };
    const conDir = (j) => `Se fue con ${nomLado(j, j.hacia)}${j.p0 && j.p ? `: ${pct0(j.p0[j.hacia])} → ${pct0(j.p[j.hacia])}` : ''}${j.dhcp ? ` · hándicap ${hcpTxt(j.hcp0)} → ${hcpTxt(j.hcp)}` : ''}`;
    const fuertes = xs.filter((j) => j.fuerte && j.hacia).sort((a, b) => (b.dp || 0) - (a.dp || 0));
    seccion('Movimientos fuertes', 'Desde la apertura', fuertes, conDir);
    const ahoraMov = xs.filter((j) => j.reciente).sort((a, b) => Math.abs(b.d3h) - Math.abs(a.d3h));
    seccion('Se está moviendo ahora', 'Últimas 3 horas', ahoraMov,
      (j) => `${Math.round(Math.abs(j.d3h) * 100)} pts hacia ${j.d3h > 0 ? nomLado(j, 'l') : nomLado(j, 'v')} en 3 horas`);
    // LVBP (TriunfoBet): también cuenta que la línea siga igual pero el precio de la alta se mueva 3 puntos o más
    const totPrecio = (j) => j.apertura_propia && j.total && !j.dtot && j.po0 != null && j.po != null;
    const tots = xs.filter((j) => (j.dtot && Math.abs(j.dtot) >= (UMBRAL_TOT[j.deporte] || 99)) || totPrecio(j))
      .sort((a, b) => Math.abs(b.dtot || 0) - Math.abs(a.dtot || 0));
    seccion('Totales que se movieron', '', tots,
      (j) => (totPrecio(j) ? `Total ${j.tot}: la alta pasó de ${pct0(j.po0)} a ${pct0(j.po)}` : `Total ${j.tot0} → ${j.tot} (${j.dtot > 0 ? 'sube' : 'baja'} ${Math.abs(j.dtot)})`));
    if (!fuertes.length && !ahoraMov.length && !tots.length) {
      if ((CUENTAS.mercado || []).length) vacioFiltro(caja, `Nada se movió con fuerza${conFiltro()}.`, xs0.filter((j) => (j.fuerte && j.hacia) || j.reciente));
      else caja.append(el('p', 'vacio', 'Nada se ha movido con fuerza en los juegos de hoy y mañana de este deporte.'));
    }
    const resto = xs.filter((j) => !j.fuerte && !j.reciente);
  };

  // ---------------------------------------------------------------- Picks
  const cuotaTxt = (d) => `${d.toFixed(2)} (${F.am(decAm(d))})`;
  let MXH = null;            // prueba en vivo de otros mercados (datos/mercados_extra_hist.json)
  let PD = null;             // Pick dorado, Pick CTF, Batacazo y Props (datos/pick_dale.json)
  let pkCat = 'dale';        // resultados: oro | dale | pick | bata | prop
  const TIPO_PD = { precio: 'Precio', viento: 'Viento', jugador: 'Jugador', abridor: 'Con abridores', mercado: 'Otro mercado' };
  const NOM_CAT = { oro: 'Pick dorado', dale: 'Pick CTF', pick: 'Pick', bata: 'Batacazo', prop: 'Props', prueba: 'En prueba' };
  const catDe = (h) => (h.tipo === 'jugador' ? 'prop' : h.cat);   // los props viejos venían como CTF
  const tipoEtq = (x) => (x.tipo === 'jugador' ? 'Jugador · informativo' : TIPO_PD[x.tipo] || x.tipo);
  // la foto que vale en el récord: el Dorado se toma en la última corrida antes del juego; lo demás, al aparecer
  const fotoRec = (h) => (h.cat === 'oro' && h.ultimo ? h.ultimo : h.primero || h);
  const pdLista = () => (PD && PD.hist ? Object.values(PD.hist) : []);
  // tarjeta de juego para un pick de jugador (no trae id de tarjeta): por equipos y día
  const juegoDePD = (x) => {
    if (x.juego) return x.juego;
    const g = (JA && JA.juegos ? JA.juegos : []).find((c) => c.local === x.local && c.visita === x.visita && String(c.inicio).slice(0, 10) === String(x.inicio).slice(0, 10));
    return g ? g.id : null;
  };
  // lo que se espera que acierte: para que un mal día no confunda
  const esperado = (p) => {
    return `Gana unas ${Math.round(p * 100)} de cada 100 veces${p < 0.5 ? ': perder varias seguidas es normal' : ''}.`;
  };
  // avisos en contra (mercado moviéndose al otro lado, depende del clima, etc.): van en rojo y siempre a la vista
  const esAlerta = (t) => /^ojo|en contra|al otro lado|si el viento baja|por confirmar|pierde la mayoría|no lo ve/i.test(t);
  const cifrasPick = (cuota, casa, p, ev, minEv = 0.03) => {
    const cifras = el('dl', 'pk-cifras');
    const par = (k, v, cl = '') => { const w = el('div', cl); w.append(el('dt', '', k), el('dd', '', v)); cifras.append(w); };
    par(`Cuota en ${casa}`, cuotaTxt(cuota));
    par('Tómala hasta', cuotaTxt((1 + minEv) / p));
    par('Probabilidad', F.pct(p));
    par('Valor', F.pcts(ev), 'pos');
    return cifras;
  };
  // pie de la tarjeta: «Por qué» (plegado) y el botón al análisis del juego
  let nPq = 0;
  const pieTarjeta = (c, razones, extra, id) => {
    const pie = el('div', 'pk-pie');
    let panel = null;
    if (razones.length || extra.length) {
      panel = el('div', 'pk-mas');
      panel.id = `pk-pq-${++nPq}`;
      panel.hidden = true;
      if (razones.length) { const ul = el('ul', 'pk-porque'); for (const t of razones) ul.append(el('li', '', t)); panel.append(ul); }
      for (const t of extra) panel.append(el('p', 'pk-razon', t));
      const b = el('button', 'pk-ver pk-pq', 'Por qué');
      b.type = 'button';
      b.setAttribute('aria-expanded', 'false');
      b.setAttribute('aria-controls', panel.id);
      b.addEventListener('click', () => { panel.hidden = !panel.hidden; b.setAttribute('aria-expanded', String(!panel.hidden)); });
      pie.append(b);
    }
    if (id && (JA && JA.juegos ? JA.juegos : []).some((g) => g.id === id)) {
      const b = el('button', 'pk-ver', 'Ver el análisis');
      b.type = 'button';
      b.addEventListener('click', () => abrirJuego(id));
      pie.append(b);
    }
    if (pie.childElementCount) c.append(pie);
    if (panel) c.append(panel);
  };
  const cabTarjeta = (c, x) => {
    const cab = el('div', 'pk-cab');
    const lg = el('span', 'pk-liga'); lg.append(marcaLiga(x.liga), document.createTextNode(x.liga));
    cab.append(lg, el('span', '', x.sin_hora ? F.dia(String(x.inicio).slice(0, 10)) : hora_(x.inicio)));
    c.append(cab);
  };
  // datos de la tarjeta en atributos data-*: para que CENTROBET AUTO (el simulador) pueda leer la pantalla sin adivinar
  const marcarPick = (c, x, cat, juego, url) => {
    const m = x.meta || {};
    const d = { ref: x.id || `${juego}|${x.apuesta}`, juego, cat, deporte: x.deporte, liga: x.liga, inicio: x.inicio, sinHora: x.sin_hora ? '1' : '', local: x.local,
      visita: x.visita, m: m.m, lado: m.lado, linea: m.linea, cuota: x.cuota, casa: x.casa, p: x.p, urlTb: url };
    for (const [k, v] of Object.entries(d)) if (v != null && v !== '') c.dataset[k] = v;
  };
  const cuandoV = (t) => `${new Date(t).toLocaleDateString('es-VE', { weekday: 'long', timeZone: 'America/Caracas' })} a las ${horaAli(t)}`;
  const tarjetaPD = (x) => {
    const c = el('article', 'pk pk-' + x.cat);
    if (x.tipo !== 'jugador') marcarPick(c, x, x.cat, x.juego, x.url_tb);
    const gx = (JA && JA.juegos || []).find((g) => g.id === juegoDePD(x));
    if (gx) { c.classList.add('con-cartel'); c.append(cartel(gx, true)); }
    cabTarjeta(c, x);
    const pt = el('div', 'pk-partido');
    pt.append(partidoConEscudos(x.visita, x.local), document.createTextNode(' '), el('span', 'pk-tipo', tipoEtq(x)));
    c.append(pt);
    c.append(el('div', 'pk-sel', selDK(x.apuesta)));
    if (x.por_confirmar) c.append(el('p', 'pk-conf', `Todavía no la juegues: el viento se confirma el ${cuandoV(x.por_confirmar)}. Te aviso si sigue o si se cae.`));
    c.append(cifrasPick(x.cuota, x.casa, x.p, x.ev, x.cat === 'oro' ? 0.06 : 0.03));
    if (x.por_confirmar) c.querySelectorAll('.pk-cifras .pos dt').forEach((q) => { q.textContent = 'Valor si hay viento'; });
    if (x.tipo !== 'jugador') {
      const o = x.tb || tbDe((JA && JA.juegos || []).find((g) => g.id === x.juego), x.meta);
      c.append(x.casa === 'TriunfoBet' ? lineaTBpropia(x.deporte, x.tipo) : lineaTB(o));
      if (['dale', 'oro'].includes(x.cat)) marcaRef(c, jugableTB(x.casa, o, x.en_tb));
    }
    c.append(el('p', 'pk-espera', esperado(x.p)));
    { const la = lineaAli(gx); if (la) c.append(la); }
    const shp = x.dk && x.dk.sharp;
    if (shp) c.append(el('p', 'an-dk-aviso ' + (shp.con ? 'con' : 'contra'), `${shp.con ? '🔎 Dinero fuerte en DraftKings con este lado' : '⚠️ Dinero fuerte en DraftKings con el otro lado'}: ${MER_DK[shp.mer]} ${selDK(shp.sel)}, ${shp.dinero} % del dinero con ${shp.boletos} % de los boletos.`));
    const pq = x.por_que || [];
    const al = pq.filter(esAlerta);
    if (al.length) { const ul = el('ul', 'pk-porque pk-alertas'); for (const t of al) ul.append(el('li', 'pk-alerta', t)); c.append(ul); }
    const extra = x.cat === 'oro' ? ['Cuenta la cuota de la última corrida antes del juego; si a esa hora ya no llega a 6 %, se cae y no cuenta.']
      : x.primero && Math.abs(x.primero.cuota - x.cuota) >= 0.01
        ? [`Apareció a ${x.primero.cuota.toFixed(2)} (${h12(x.primero.t.slice(11, 16))}); ese es el precio que cuenta en el récord.`] : [];
    pieTarjeta(c, pq.filter((t) => !esAlerta(t)), extra, juegoDePD(x));
    return c;
  };
  // Pick (el de siempre: motor + mercado)
  const tarjetaVerde = (g) => {
    const m = g.mejor;
    const c = el('article', 'pk');
    marcarPick(c, { ...m, id: null, deporte: g.deporte, liga: g.liga, inicio: g.inicio, sin_hora: g.sin_hora, local: g.local, visita: g.visita }, 'pick', g.id, g.tb && g.tb.url);
    cabTarjeta(c, g);
    const pt = el('div', 'pk-partido'); pt.append(partidoConEscudos(g.visita, g.local)); c.append(pt);
    c.append(el('div', 'pk-sel', selDK(m.apuesta)));
    c.append(cifrasPick(m.cuota, m.casa, m.p, m.ev));
    c.append(m.casa === 'TriunfoBet' ? lineaTBpropia(g.deporte) : lineaTB(tbDe(g, m.meta)));
    marcaRef(c, jugableTB(m.casa, tbDe(g, m.meta)));
    c.append(el('p', 'pk-espera', esperado(m.p)));
    const bg = g.bajas_graves || {};
    const lb = [...(bg.l || []).map((t) => `${g.local}: ${t}`), ...(bg.v || []).map((t) => `${g.visita}: ${t}`)];
    if (lb.length) c.append(el('p', 'pk-bajas', `Bajas: ${lb.slice(0, 2).join(' · ')}`));
    { const la = lineaAli(g); if (la) c.append(la); }
    const mk = g.doble ? null : mercadoDe(g.local, g.visita);
    const cm = mercadoConPick(g, mk);
    if (cm) c.append(el('p', 'pk-mercado ' + (cm === 'a favor' ? 'pos' : 'neg'), cm === 'a favor'
      ? `Mercado a favor: se fue con ${nomLado(mk, mk.hacia)} desde la apertura.`
      : `Mercado en contra: se fue con ${nomLado(mk, mk.hacia)} desde la apertura.`));
    pieTarjeta(c, [], g.razon ? [g.razon] : [], g.id);
    return c;
  };
  const explicacion = (resumen, puntos) => {
    const d = el('details', 'pk-expl');
    d.append(el('summary', '', resumen));
    const ul = el('ul', '');
    for (const t of puntos) ul.append(el('li', '', t));
    d.append(ul);
    return d;
  };
  // picks que todavía se pueden apostar, por sección (un juego va en una sola sección)
  const picksVivos = () => {
    const ahora = new Date();
    const delDep = (x) => enDep(x.deporte);
    const yaEmpezo = (g) => (g.sin_hora ? new Date(String(g.inicio).slice(0, 10) + 'T23:59:00-04:00') : new Date(g.inicio)) < ahora;
    const porHora = (a, b) => new Date(a.inicio) - new Date(b.inicio);
    const vivos = (PD && PD.ahora ? PD.ahora : []).filter((x) => delDep(x) && !yaEmpezo(x));
    const pdJ = juegosPD();
    const verdes = (JA && JA.juegos ? JA.juegos : []).filter((g) => g.apostar && g.mejor && delDep(g) && !yaEmpezo(g) && !pdJ.has(g.id)
      && jugableTB(g.mejor.casa, tbDe(g, g.mejor.meta)));
    // un juego va en una sola sección: Dorado > CTF > Pick > Batacazo (los props van aparte)
    // 19-dic (Andrés): solo se muestran los Dorado, CTF y Pick que se juegan en TriunfoBet; los de otras casas se quitan
    const gj = (id) => (JA && JA.juegos || []).find((g) => g.id === id);
    const enTB = (x) => jugableTB(x.casa, x.tb || tbDe(gj(x.juego), x.meta), x.en_tb);
    const oro = vivos.filter((x) => x.cat === 'oro' && enTB(x)).sort(porHora);
    const oroJ = new Set(oro.map((x) => x.juego));
    const verdesJ = new Set(verdes.map((g) => g.id));
    return { oro, dale: vivos.filter((x) => x.cat === 'dale' && x.tipo !== 'jugador' && !oroJ.has(x.juego) && enTB(x)).sort(porHora),
      bata: vivos.filter((x) => x.cat === 'bata' && !verdesJ.has(x.juego) && !pdJ.has(x.juego)).sort(porHora),
      prop: vivos.filter((x) => x.cat === 'prop' || (x.tipo === 'jugador' && x.cat === 'dale')).sort(porHora),
      prueba: vivos.filter((x) => x.cat === 'prueba').sort(porHora),
      // 19-dic: los CTF y Dorado de otras casas van como informativos (se miden igual en el historial)
      otras: vivos.filter((x) => ['oro', 'dale'].includes(x.cat) && x.tipo !== 'jugador' && !enTB(x) && !oroJ.has(x.juego)).sort(porHora),
      verdes: verdes.sort(porHora), pdJ, delDep, yaEmpezo };
  };
  // una sección de picks: título, explicación plegada y tarjetas (por día cuando se ven todos los días)
  const seccionPicks = (cont, titulo, sub, como, base, tarjeta, vacio) => {
    cont.replaceChildren();
    const xs = base.filter((x) => pasaF(x));
    cont.classList.toggle('pk-sec-vacia', !xs.length);
    if (!xs.length) {
      // sin nada que mostrar: una sola línea (título y estado), sin bloques vacíos
      const f = el('div', 'pk-vacia');
      f.append(el('b', 'pk-vacia-t', titulo), el('span', '', base.length ? `nada${conFiltro()}` : vacio));
      cont.append(f);
      if (base.length) vacioFiltro(cont, '', base);
      return;
    }
    cont.append(el('h2', 'pk-tit', `${titulo} · ${xs.length}`));
    if (sub) cont.append(el('p', 'pk-sub', sub));
    if (como) cont.append(como);
    for (const [d, ys] of porDia(xs)) {
      if (fDia === 'todos') { const h = el('h3', 'pk-dia'); h.append(el('span', '', etqDia(d)), el('span', 'pk-dia-n', String(ys.length))); cont.append(h); }
      const gd = el('div', 'pk-rejilla');
      const cards = ys.map((x) => tarjeta(x));   // 19-dic: primero los que se juegan en TriunfoBet
      for (const k of [...cards].sort((a, b) => a.classList.contains('pk-ref') - b.classList.contains('pk-ref'))) gd.append(k);
      cont.append(gd);
    }
  };
  // 25-dic (auditoría): lo que TriunfoBet muestra con valor y todavía no pasa la doble lectura, con lo que le falta
  const porConfirmar = (cont) => {
    cont.replaceChildren();
    const xs = ((PD && PD.espera) || []).filter((x) => enDep(x.deporte) && new Date(x.inicio) > new Date() && pasaF(x) && pasaMer(x));
    if (!xs.length) return;
    cont.append(el('h2', 'pk-tit', `En TriunfoBet, por confirmar · ${xs.length}`));
    const lista = el('div', 'pk-lista');
    for (const x of xs) {
      const f = el('div', 'pk-fila mh-clic'), iz = el('div', ''), de = el('div', 'pk-de');
      iz.append(el('div', 'pk-f1', `${x.apuesta} · ${cuotaTxt(x.cuota)}`), linea('pk-f2', duelo(x, ` · ${x.sin_hora ? F.dia(String(x.inicio).slice(0, 10)) : hora_(x.inicio)}`)),
        el('div', / no lo ve/.test(x.falta) ? 'pk-motivo' : 'pk-f2', x.falta.charAt(0).toUpperCase() + x.falta.slice(1)));
      de.append(el('div', '', F.pcts(x.ev)), el('div', 'pk-f2', 's/Pinnacle'));
      f.append(iz, de); f.tabIndex = 0;
      f.addEventListener('click', () => abrirJuego(x.juego));
      f.addEventListener('keydown', (e) => { if (e.key === 'Enter') abrirJuego(x.juego); });
      lista.append(f);
    }
    cont.append(lista);
  };
  // MLB fuera de temporada: una tarjeta con su logo en vez de secciones vacías
  const fueraDeTemporada = (cont) => {
    cont.replaceChildren();
    cont.classList.remove('pk-sec-vacia');
    const c = el('div', 'fuera-temp');
    const u = LG && LG.ligas ? LG.ligas.MLB : null;   // sobre placa blanca: la versión clara
    if (u) { const i = escudoImg(u, 'fuera-logo'); i.addEventListener('error', () => i.remove()); c.append(i); }
    const t = el('div', 'fuera-txt');
    t.append(el('b', '', 'MLB vuelve con la temporada 2027'), el('span', '', 'Sin juegos por ahora. Los picks de 2026 están en Historial.'));
    c.append(t);
    cont.append(c);
  };
  let pkDias = 3;            // resultados: cuántos días se muestran
  const pintarPicks = () => {
    const ahora = new Date();
    if (PD && PD.generado) $('#pk-oro').parentElement.dataset.generado = PD.generado;
    const vivosP = picksVivos();
    const { pdJ, delDep, yaEmpezo } = vivosP;
    // botones Side / Totales / Props (cuentan lo que pasa el filtro de día y liga)
    const todosVivos = [...vivosP.oro, ...vivosP.dale, ...vivosP.verdes, ...vivosP.bata, ...vivosP.prop, ...vivosP.prueba, ...vivosP.otras];
    botonesMer($('#pk-mer'), (v) => todosVivos.filter((x) => pasaF(x) && (!v || merDe(x) === v)).length, () => { seguro(pintarPicks); seguro(pintarMotorHist); });
    const oro = vivosP.oro.filter(pasaMer), dale = vivosP.dale.filter(pasaMer), bata = vivosP.bata.filter(pasaMer), verdes = vivosP.verdes.filter(pasaMer),
      prop = vivosP.prop.filter(pasaMer), prueba = vivosP.prueba.filter(pasaMer), otras = vivosP.otras.filter(pasaMer);
    anotar('picks', [...oro, ...dale, ...verdes, ...bata, ...prop, ...prueba, ...otras]);
    $('#pk-saltos').replaceChildren();   // los saltos ya no hacen falta: las secciones vacías ocupan una línea
    altoBarra();
    if (dep === 'MLB') { fueraDeTemporada($('#pk-oro')); for (const id of ['#pk-dale', '#pk-ahora', '#pk-espera', '#pk-precio', '#pk-info', '#pk-caidos']) $(id).replaceChildren(); }
    else {
      seccionPicks($('#pk-oro'), 'Pick dorado', '', null, oro, tarjetaPD, 'ninguno ahora');
      seccionPicks($('#pk-dale'), 'Pick CTF', '', null, dale, tarjetaPD, 'ninguno ahora');
      seccionPicks($('#pk-ahora'), 'Pick', '', null, verdes, tarjetaVerde, 'ninguno ahora');
      porConfirmar($('#pk-espera'));
      $('#pk-precio').replaceChildren();   // «Solo por precio» (reglas viejas del vigilante) se quitó el 13-dic
      // informativos: no se apuestan; cada grupo plegado con su cuenta
      const ci = $('#pk-info');
      ci.replaceChildren();
      const grupos = [['Otras casas', '', otras, 'otras'], ['Batacazo', '', bata, 'bata'], ['Props', '', prop, 'prop'],
        ['En prueba', 'NCAAB y béisbol de invierno', prueba, 'prueba']].map(([t, sub, xs, k]) => [t, sub, xs.filter((x) => pasaF(x)), k]).filter(([, , xs]) => xs.length);
      if (grupos.length) {
        ci.append(el('h2', 'pk-tit pk-info-tit', 'Informativos'));
        ci.append(el('p', 'pk-sub pk-info-sub', 'No se apuestan'));
        for (const [t, sub, xs, k] of grupos) {
          const d = el('details', 'pk-grupo pk-g-' + k);
          d.open = true;   // 19-dic (Andrés): los informativos se ven desplegados de una vez
          const sm = el('summary', '');
          sm.append(el('b', '', `${t} · ${xs.length}`), el('span', '', sub));
          d.append(sm);
          for (const [dia, ys] of porDia(xs)) {
            if (fDia === 'todos') { const h = el('h3', 'pk-dia'); h.append(el('span', '', etqDia(dia)), el('span', 'pk-dia-n', String(ys.length))); d.append(h); }
            const gd = el('div', 'pk-rejilla');
            for (const x of ys) gd.append(tarjetaPD(x));
            d.append(gd);
          }
          ci.append(d);
        }
      }
    }
    // 26-dic: Dorado, CTF y Pick vacíos a la vez ocupan una sola fila
    { const vs = ['#pk-oro', '#pk-dale', '#pk-ahora'].map((q) => $(q)), vac = dep !== 'MLB' && vs.every((x) => x.classList.contains('pk-sec-vacia')) && !vs.some((x) => x.querySelector('.f-vacio'));
      for (const x of vs) x.classList.toggle('junta', vac); }
    // 3b. los que eran pick (CTF o Batacazo) y se cayeron antes de empezar, con la razón
    const cc = $('#pk-caidos');
    cc.replaceChildren();
    const hoyC = hoy();
    const verdesC = (JA && JA.picks ? JA.picks : []).filter((x) => x.estado === 'retirado').map((x) => ({ ...x, cat: 'pick', tipo: 'precio' }));
    const caidos = [...pdLista(), ...verdesC].filter((h) => h.estado === 'retirado' && delDep(h) && diaDe(h) >= hoyC && pasaF(h) && pasaMer(h))
      .sort((a, b) => String(b.retirado_t || '').localeCompare(String(a.retirado_t || '')) || new Date(a.inicio) - new Date(b.inicio));
    if (caidos.length && dep !== 'MLB') {
      const d = el('details', 'pk-expl pk-caidos');
      d.open = true;   // 19-dic (Andrés): se ve desplegado de una vez
      d.append(el('summary', '', `Se cayeron antes del juego · ${caidos.length}`));
      const lista = el('div', 'pk-lista');
      for (const h of caidos) {
        const f = el('div', 'pk-fila pk-caido');
        const iz = el('div', '');
        iz.append(el('div', 'pk-f1', `${h.apuesta} · era ${NOM_CAT[catDe(h)] || h.cat} a ${fotoRec(h).cuota.toFixed(2)}`),
          linea('pk-f2', duelo(h, ` · ${h.sin_hora ? F.dia(String(h.inicio).slice(0, 10)) : hora_(h.inicio)}`)),
          el('div', 'pk-motivo', String(h.motivo || 'dejó de cumplir').replace(/^./, (c) => c.toUpperCase())));
        const de = el('div', 'pk-de');
        de.append(el('div', 'pk-f2', h.retirado_t ? `se cayó ${h12(h.retirado_t.slice(11, 16))}` : 'se cayó'));
        f.append(iz, de);
        const id = juegoDePD(h);
        if (id && (JA && JA.juegos ? JA.juegos : []).some((g) => g.id === id)) {
          f.classList.add('mh-clic'); f.tabIndex = 0;
          f.addEventListener('click', () => abrirJuego(id));
          f.addEventListener('keydown', (e) => { if (e.key === 'Enter') abrirJuego(id); });
        }
        lista.append(f);
      }
      d.append(lista);
      cc.append(d);
    }
    // 4. resultados: lo ya jugado, por día (el más reciente arriba). Vale la liga elegida; el día no (son todas las fechas).
    const H = pickReg().filter((x) => delDep(x) && pasaLiga(x.liga) && pasaMer(x));
    const PDh = pdLista().filter((x) => delDep(x) && pasaLiga(x.liga) && pasaMer(x));
    const deCat = (k) => PDh.filter((x) => catDe(x) === k && cuentaRend(x) && (x.resultado !== 'PENDIENTE' || yaEmpezo(x)));   // 25-dic: la misma cuenta de Historial
    const RES_TXT = { GANADO: 'Ganado', PERDIDO: 'Perdido', PUSH: 'Nulo', NULO: 'Nulo', PENDIENTE: 'En espera' };
    // cada apuesta en el mismo formato: { inicio, sin_hora, f1, f2, r, u, liq, gano, clv, ev }
    const jugadosPick = H.filter((x) => x.resultado !== 'PENDIENTE' || yaEmpezo(x)).map((x) => ({
      inicio: x.inicio, sin_hora: x.sin_hora, f1: `${x.apuesta} · ${x.cuota.toFixed(2)} en ${x.casa}`,
      f2: [x.estado === 'retirado' ? 'Se cayó · ' : '', duelo(x, x.marcador ? ' · ' + volteado(x.marcador) : '')],
      r: x.resultado, u: x.unidades, clv: null }));
    const jugadosPD = (k) => deCat(k).filter((x) => x.estado !== 'vivo').map((x) => ({
      inicio: x.inicio, sin_hora: x.sin_hora, f1: `${x.apuesta} · ${fotoRec(x).cuota.toFixed(2)} en ${fotoRec(x).casa || x.casa}`,
      f2: [`${TIPO_PD[x.tipo]}${x.estado === 'retirado' ? ' · se cayó' : ''} · `, duelo(x, x.marcador ? ' · ' + volteado(x.marcador) : x.real != null ? ` · hizo ${x.real}` : '')],
      r: x.resultado, u: x.unidades, clv: x.clv }));
    const LISTAS = { oro: jugadosPD('oro'), dale: jugadosPD('dale'), pick: jugadosPick, bata: jugadosPD('bata'), prop: jugadosPD('prop'), prueba: jugadosPD('prueba') };
    const ch = $('#pk-res-chips');
    ch.replaceChildren();
    if (!LISTAS[pkCat]) pkCat = 'dale';
    for (const [v, t] of [['oro', 'Dorado'], ['dale', 'Pick CTF'], ['pick', 'Pick'], ['bata', 'Batacazo'], ['prop', 'Props'], ['prueba', 'En prueba']]) {
      if (v === 'prueba' && !LISTAS.prueba.length) continue;
      const b = el('button', '', `${t} (${LISTAS[v].length})`); b.type = 'button'; b.setAttribute('aria-pressed', String(v === pkCat));
      b.addEventListener('click', () => { pkCat = v; pkDias = 3; pintarPicks(); });
      ch.append(b);
    }
    const nom = { oro: 'Pick dorado', dale: 'Pick CTF', pick: 'Pick', bata: 'Batacazo', prop: 'Props', prueba: 'En prueba' }[pkCat];
    const xs = LISTAS[pkCat];
    const liq = xs.filter((x) => ['GANADO', 'PERDIDO', 'PUSH', 'NULO'].includes(x.r));
    const g_ = liq.filter((x) => x.r === 'GANADO').length, p_ = liq.filter((x) => x.r === 'PERDIDO').length, e_ = liq.length - g_ - p_;
    const u = liq.reduce((s, x) => s + (x.u || 0), 0);
    const cl = liq.filter((x) => x.clv != null);
    $('#pk-res-nota').textContent = `Desde el ${pkCat === 'pick' ? '26-nov' : pkCat === 'oro' ? '5-dic' : pkCat === 'prueba' ? '13-dic' : '29-nov'}${fLiga ? ` · ${ligaCorta(fLiga)}` : ''}${fMer ? ` · ${MERCADOS.find(([v]) => v === fMer)[1]}` : ''} · 1 u por pick, ${pkCat === 'oro' ? 'a la cuota de la última corrida' : 'a la cuota del aviso'}${['bata', 'prop', 'prueba'].includes(pkCat) ? ' · informativo' : ''}`;
    const kp = $('#pk-kpis');
    kp.replaceChildren();
    if (liq.length) {
      for (const [k, v, c] of [['Récord', `${g_}-${p_}${e_ ? `-${e_}` : ''}`, ''], ['Unidades', F.u(u), signo(u)], ['Rendimiento', F.pcts(u / liq.length), signo(u)],
        [cl.length ? `Al cierre (${cl.length})` : 'Al cierre', cl.length ? F.pcts(cl.reduce((s, x) => s + x.clv, 0) / cl.length) : '—', cl.length ? signo(Math.round(cl.reduce((s, x) => s + x.clv, 0) / cl.length * 1000)) : '']]) {
        const t = el('div', 'pk-kpi');
        t.append(el('b', c, v), el('span', '', k));
        kp.append(t);
      }
    }
    const esperando = xs.length - liq.length;
    const cae = (x) => x.estado === 'retirado' && RG[x.resultado], ret = (pkCat === 'pick' ? H : PDh.filter((x) => catDe(x) === pkCat)).filter(cae).length;
    const partes = [];
    if (!liq.length) partes.push(`${nom}: todavía sin jugadas calificadas.`);
    if (esperando) partes.push(`${esperando} esperando resultado`);
    if (ret) partes.push(`${ret} se cayeron antes del juego${['bata', 'prop', 'prueba'].includes(pkCat) ? ' (no cuentan)' : ' y también cuentan'}`);
    const meta = pkCat === 'oro' ? 30 : 100;
    if (pkCat !== 'pick' && liq.length && liq.length < meta) partes.push(`muestra chica (${liq.length} de ${meta})`);
    $('#pk-record').textContent = partes.join(' · ');
    const lh = $('#pk-hist');
    lh.replaceChildren();
    const dias = porDia(xs, true);
    for (const [d, ys] of dias.slice(0, pkDias)) {
      const lq = ys.filter((x) => ['GANADO', 'PERDIDO', 'PUSH', 'NULO'].includes(x.r));
      const ud = lq.reduce((s, x) => s + (x.u || 0), 0);
      const h = el('h3', 'pk-dia');
      h.append(el('span', '', etqDia(d)), el('span', 'pk-dia-n ' + (lq.length ? signo(ud) : ''), lq.length
        ? `${lq.filter((x) => x.r === 'GANADO').length}-${lq.filter((x) => x.r === 'PERDIDO').length} · ${F.u(ud)} u` : 'esperando'));
      lh.append(h);
      const lista = el('div', 'pk-lista');
      for (const x of ys.sort((a, b) => new Date(a.inicio) - new Date(b.inicio))) {
        const f = el('div', 'pk-fila');
        const iz = el('div', '');
        iz.append(el('div', 'pk-f1', x.f1), linea('pk-f2', ...x.f2));
        const de = el('div', 'pk-de');
        const rt = RES_TXT[x.r] || x.r;
        de.append(el('div', x.r === 'GANADO' ? 'pos' : x.r === 'PERDIDO' ? 'neg' : '', rt), el('div', 'pk-f2 ' + signo(x.u), x.u == null ? '' : `${F.u(x.u)} u`));
        f.append(iz, de);
        lista.append(f);
      }
      lh.append(lista);
    }
    if (!xs.length) lh.append(el('p', 'vacio', `Sin ${nom} jugados todavía${fLiga ? ` en ${fLiga}` : ''}.`));
    const mas = $('#pk-mas');
    mas.hidden = dias.length <= pkDias;
    mas.textContent = `Ver días anteriores (${dias.length - pkDias})`;
  };
  // la cabecera: cuántos picks hay hoy (o mañana, si hoy ya no queda nada) y botones a cada sección
  const pintarPortada = () => {
    const pt = $('#portada');
    pt.replaceChildren();
    if (dep === 'MLB') return;   // la cabecera ya dice que está en stand-by
    const { oro, dale, verdes } = picksVivos();
    const cuenta = (d) => ({ oro: oro.filter((x) => diaDe(x) === d).length, dale: dale.filter((x) => diaDe(x) === d).length, pick: verdes.filter((x) => diaDe(x) === d).length });
    const tot = (c) => c.oro + c.dale + c.pick;
    const h = hoy(), m = mananaDia();
    const cm = cuenta(m);
    let dia = h, c = cuenta(h);
    if (!tot(c) && tot(cm)) { dia = m; c = cm; }
    const nombre = dep === 'Todos' ? '' : ` de ${nomDep()}`;
    // 19-dic: cuántos se juegan en TriunfoBet (la casa de Andrés); los demás son referencia
    const gj = (id) => (JA && JA.juegos || []).find((g) => g.id === id);
    const enTB = [...oro, ...dale].filter((x) => diaDe(x) === dia && jugableTB(x.casa, x.tb || tbDe(gj(x.juego), x.meta), x.en_tb)).length
      + verdes.filter((g) => diaDe(g) === dia && jugableTB(g.mejor.casa, tbDe(g, g.mejor.meta))).length;
    $('#titular').textContent = tot(c) ? `${dia === h ? 'Hoy' : 'Mañana'}: ${enTB} pick${enTB === 1 ? '' : 's'} en TriunfoBet${nombre}` : `Hoy no hay picks por jugar${nombre}`;
    for (const [k, t, dest] of [['oro', 'Dorado', '#pk-oro'], ['dale', 'Pick CTF', '#pk-dale'], ['pick', 'Pick', '#pk-ahora']]) {
      if (k === 'oro' && !c.oro) continue;   // el Dorado (en prueba) solo sale cuando hay
      const b = el('button', 'pt-chip pt-' + k + (c[k] ? '' : ' cero'));
      b.type = 'button';
      b.append(el('span', '', t), el('b', '', String(c[k])));
      b.addEventListener('click', () => {
        fDia = dia === h ? 'hoy' : 'manana';
        fDiaTocado = true;
        fLiga = '';
        mostrar('picks');
        repintarFiltrables();
        const d = $(dest);
        if (d) d.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
      pt.append(b);
    }
    if (!tot(c)) pt.replaceChildren();   // sin picks ya lo dice el título
    const jj = (JA && JA.juegos ? JA.juegos : []).filter((g) => enDep(g.deporte) && !yaEmpezoG(g) && diaDe(g) === dia).length;
    const act = PD && PD.generado ? PD.generado.slice(11, 16) : JA && JA.generado ? JA.generado.slice(11, 16) : '';
    $('#act').textContent = act ? `Actualizado ${h12(act)}` : '';
    $('#bajada').textContent = `${jj} juego${jj === 1 ? '' : 's'} por jugar ${dia === h ? 'hoy' : 'mañana'}${dia === h && tot(cm) ? ` · mañana, ${tot(cm)} pick${tot(cm) === 1 ? '' : 's'} más` : ''}`;
  };

  // ---------------------------------------------------------------- ¿Está todo al día? (27-dic, revisor.py)
  // El revisor compara lo publicado con las ligas cada ~15 min y deja el estado en la rama «estado»; aquí es un punto junto a «Actualizado»
  let SALUD = null;
  const pintarSalud = () => {
    const b = $('#salud'), s = SALUD, viejo = s && Date.now() - Date.parse(s.generado) > 60 * 60e3;
    if (!b) return;
    const e = !s ? '' : viejo || !s.ok ? 'mal' : 'ok', t = !s ? 'Sin datos del control' : viejo ? 'El control está parado' : s.ok ? 'Todo al día' : 'Corrigiendo una falla';
    b.dataset.e = e; b.setAttribute('aria-label', `${$('#act').textContent}. ${t}`);
    const d = $('#salud-d'); if (!d) return;
    const caja = el('div', 'sal'), cab = el('div', 'sal-cab'), x = el('button', 'sal-x', 'Cerrar'); x.type = 'button'; x.addEventListener('click', () => d.close());
    cab.append(el('h2', '', t), x); caja.append(cab);
    if (s) {
      caja.append(el('p', 'nota', `Comparado con las ligas a las ${h12(s.generado.slice(11, 16))}`));
      const ul = el('ul', 'sal-l');
      for (const p of s.puntos) {
        const li = el('li'), q = s.fallas.filter((f) => f.k === p.k && (f.firme || p.e !== 'mal'));
        li.dataset.e = p.e; const w = el('span', '');
        w.append(el('b', '', p.n)); for (const z of q.length ? q.slice(0, 3).map((f) => f.txt) : [p.t]) w.append(el('small', '', z));
        li.append(el('i', '', p.e === 'ok' ? '✓' : '!'), w); ul.append(li);
      }
      caja.append(ul);
      const n = (s.hechas || []).length; if (n) caja.append(el('p', 'nota', `${n} falla${n === 1 ? '' : 's'} corregida${n === 1 ? '' : 's'} en 7 días`));
    }
    d.replaceChildren(caja);
  };
  const traerSalud = () => pedir(`https://raw.githubusercontent.com/AndresJCC33/centro-mando-web/estado/salud.json?t=${Math.floor(Date.now() / 120e3)}`).then((s) => { SALUD = s && s.puntos ? s : null; }).catch(() => {}).then(() => seguro(pintarSalud));
  const arrancarSalud = () => {
    const d = el('dialog', ''); d.id = 'salud-d'; document.body.append(d);
    d.addEventListener('click', (e) => { if (e.target === d) d.close(); });
    $('#salud').addEventListener('click', () => { pintarSalud(); d.showModal(); });
    traerSalud(); setInterval(() => { if (!document.hidden) traerSalud(); }, 5 * 60e3);
  };

  // ---------------------------------------------------------------- Ficha del jugador (27-dic, Andrés: «que le dé click y me traiga las
  // estadísticas de la temporada y de los últimos juegos»). Se pide al tocar, directo a ESPN o a la liga: siempre es lo último publicado.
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
  // quién es: su número de ficha sale de la alineación, de sus líneas o, si no, del plantel del equipo
  const nomF = (n) => clavJ(n).replace(/ /g, '');
  const buscarNom = (xs, n) => {   // el mismo nombre; si no, el único con igual inicial y apellido
    const y = xs.find(([a]) => nomF(a) === nomF(n)); if (y) return y;
    const c = (a) => { const w = clavJ(a).split(' '); return w.length > 1 ? w[0][0] + ' ' + w.slice(1).join(' ') : a; }, z = xs.filter(([a]) => c(a) === c(n)), v = xs.filter(([a]) => nomF(apeAli(a)) === nomF(n)); return z.length === 1 ? z[0] : v.length === 1 ? v[0] : null;
  };
  const plantelF = (ruta, tid) => {
    const k = `${ruta}|${tid}`, L = ruta in LIGA_BEI, y = anioLV();
    if (!PLANT[k]) PLANT[k] = (L ? pedir(`https://statsapi.mlb.com/api/v1/teams/${tid}/roster?rosterType=fullSeason&season=${y}`, 12000).then((j) => (j.roster || []).map((a) => [a.person.fullName, a.person.id, (a.position || {}).abbreviation, a.jerseyNumber]))
      : pedirEspn(`${ruta}/teams/${tid}/roster`, 12000).then((j) => (j.athletes || []).flatMap((x) => (x.items ? x.items : x.position && typeof x.position === 'string' ? [] : [x])).map((a) => [a.displayName, a.id, (a.position || {}).abbreviation, a.jersey]))).catch((e) => { delete PLANT[k]; throw e; });
    return PLANT[k];
  };
  const anioLV = () => { const d = new Date(); return d.getFullYear() - (d.getMonth() < 8 ? 1 : 0); };
  const equipoF = (g, k) => {   // [ruta, número del equipo]: de los datos del día o, si no están, del marcador de ESPN
    const x = g.tl ? g : jugadoresDe(g.local, g.visita);
    if (x && x.ruta && x['t' + k]) return Promise.resolve([x.ruta, x['t' + k]]);
    const r = refVivo(g.id); if (!r || r.ruta === 'mlb') return Promise.reject(new Error('sin equipo'));
    return pedirEspn(`${r.ruta}/scoreboard/${r.ev}`).then((j) => { const c = ((j.competitions || [])[0] || {}).competitors || [], q = c.find((z) => z.homeAway === ((k === 'l') !== !!r.inv ? 'home' : 'away')); return [r.ruta, q.team.id]; });
  };
  const rutaF = (g) => { const x = g.ruta ? g : jugadoresDe(g.local, g.visita), r = refVivo(g.id); return esBei(g.deporte) ? g.deporte.toLowerCase() : (x && x.ruta) || (r && r.ruta) || ''; };
  const quienEs = (F) => {
    const ruta = rutaF(F.g), a = aliDe(F.g) || {}, jx = F.g.tl ? F.g : jugadoresDe(F.g.local, F.g.visita);
    if (F.id && ruta) return Promise.resolve([ruta, F.id]);
    const ya = [...['c', 'f', 'c2'].flatMap((q) => ((a[F.k] || {})[q] || [])).filter((j) => j[6]).map((j) => [j[1], j[6], j[0], j[3]]), ...((((jx || {})[F.k] || {}).props) || []).filter((p) => p.pid).map((p) => [p.jugador, p.pid, p.pos])], y = ruta && buscarNom(ya, F.n);
    if (y) { F.n = y[0]; F.pos = F.pos || y[2]; F.num = F.num || y[3]; return Promise.resolve([ruta, y[1]]); }
    return equipoF(F.g, F.k).then(([r, t]) => plantelF(r, t).then((xs) => { const z = buscarNom(xs, F.n); if (!z) throw new Error('sin ficha'); F.n = z[0]; F.pos = F.pos || z[2]; F.num = F.num || z[3]; return [r, z[1]]; }));
  };
  const traerFicha = (F) => quienEs(F).then(([ruta, id]) => {
    const k = `${ruta}|${id}`; if (FJ[k] && Date.now() - FJ[k].t < 5 * 60e3) return FJ[k].d;
    const dep = ruta.split('/')[0], u = `${FICHA_ESPN}${ruta}/athletes/${id}/`;
    const p = dep in LIGA_BEI ? pedir(`https://statsapi.mlb.com/api/v1/people/${id}?hydrate=stats(group=[hitting,pitching],type=[season,gameLog],season=${anioLV()},sportId=17,gameType=[R,F,D,L,W])`, 14000).then((j) => fichaLVBP(j, F.pos, dep))
      : Promise.all([pedir(u + 'overview', 14000).catch((e) => { if (e.message === '404') return null; throw e; }), dep === 'soccer' ? null : pedir(u + 'gamelog', 14000).catch(() => null)]).then(([o, l]) => fichaEspn(ruta, o, l));
    return p.then((d) => { FJ[k] = { t: Date.now(), d }; return d; });
  });
  const cabFicha = (F, d) => {
    const c = el('div', 'fj-cab'), t = el('div'), q = F.k === 'l' ? F.g.local : F.g.visita, pos = F.pos && !/^(\d|SUB$|Portero$|Abridor$)/.test(F.pos) ? F.pos : (d || {}).pos || F.pos, x = el('button', 'sal-x', 'Cerrar');
    const num = F.num || (d || {}).num, sub = el('p', 'fj-sub'); sub.append(conEscudo(q, nomCorto(F.g, q))); for (const z of [pos && !/^\d/.test(pos) ? posTxt(F.g.deporte, pos.replace(/\d$/, '')) : '', num ? `n.º ${num}` : '']) if (z) sub.append(el('span', '', z));
    t.append(el('h2', '', F.n), sub); x.type = 'button'; x.addEventListener('click', () => $('#ficha-d').close()); c.append(t, x); return c;
  };
  const MES3 = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
  const diaF = (t) => { const [, m, d] = new Date(t).toLocaleDateString('en-CA', { timeZone: 'America/Caracas' }).split('-'); return `${+d} ${MES3[m - 1]}`; };
  const tablaFicha = (F, d) => {
    const li = d.cols.map(([, , k]) => (k && ((tbDeJug(F.g.id, F.k, F.n) || {})[k] || [])[0]) ?? null), hayL = li.some((x) => x != null), N = (v) => (/^-?\d+(\.\d+)?$/.test(v || '') ? +v : null);
    const t = el('table', 'fj-t'), h = el('tr'), cab = el('thead'), b = el('tbody'); h.append(el('th', '', 'Rival'), ...d.cols.map((c) => el('th', '', c[1]))); cab.append(h);
    if (hayL) { const r = el('tr', 'fj-li'), q = el('td'); q.append(logoTB(), document.createTextNode('Línea')); r.append(q, ...li.map((x) => el('td', '', x == null ? '' : x.toFixed(1)))); cab.append(r); }
    for (const x of d.filas) {
      const r = el('tr'), q = el('td'), w = el('b', '', x.rival); w.title = x.largo; q.append(w); if (x.casa) q.append(casita());
      q.append(el('small', '', [diaF(x.t), x.res].filter(Boolean).join(' · ')));
      r.append(q, ...x.v.map((v, i) => { const n = N(v); return el('td', li[i] != null && n != null ? (n > li[i] ? 'si' : 'no') : '', v == null ? '–' : v); })); b.append(r);
    }
    const n = d.filas.length;
    if (n > 2) {
      const pie = (nom, f) => { const ys = d.cols.map((_, i) => { const y = d.filas.map((x) => N(x.v[i])).filter((v) => v != null); return y.length ? f(y, i) : ''; }); if (ys.some(Boolean)) { const r = el('tr', 'fj-pie'); r.append(el('td', '', nom), ...ys.map((y) => el('td', '', y))); b.append(r); } };
      const S = (i) => /^(\.|%$|Largo$)/.test(d.cols[i][1]);
      pie('Promedio', (y, i) => (S(i) || d.cols[i][0] === 'inningsPitched' ? '' : (y.reduce((a, c) => a + c, 0) / y.length).toFixed(1)));
      if (hayL) pie('Pasó la línea', (y, i) => (li[i] == null ? '' : `${y.filter((v) => v > li[i]).length} de ${y.length}`));
    }
    t.append(cab, b); return t;
  };
  const pintarFicha = (F, d, mal) => {
    const D = $('#ficha-d'), caja = el('div', 'sal fj'); caja.append(cabFicha(F, d));
    const jx = F.g.tl ? F.g : jugadoresDe(F.g.local, F.g.visita), bj = ((((jx || {})[F.k] || {}).bajas) || []).find((b) => nomF(b.nombre) === nomF(F.n));
    if (bj) caja.append(el('p', 'fj-baja ' + bj.sev, bj.estado));
    if (mal) {
      const p = el('p', 'fj-vacio', mal === 'sin' ? 'La fuente no publica estadísticas de este jugador.' : 'La fuente no respondió.'); caja.append(p);
      if (mal !== 'sin') { const b = el('button', 'fj-otra', 'Intentar de nuevo'); b.type = 'button'; b.addEventListener('click', () => abrirFicha(F)); caja.append(b); }
    } else if (!d) { const e = el('div', 'fj-esp'); e.setAttribute('role', 'status'); e.setAttribute('aria-label', 'Buscando sus números'); for (let i = 0; i < 9; i++) e.append(el('i')); caja.append(e); } else {
      const ruta = rutaF(F.g), hoy = anioF(ruta.split('/')[0]), vieja = d.anio && d.anio !== hoy && !/^(soccer|lvbp|lidom|lmp)/.test(ruta);
      if (d.chicos.length) {
        const s = el('section'), g1 = el('dl', 'fj-g'), g2 = el('dl', 'fj-c');
        s.append(el('h3', '', vieja ? `Temporada ${d.anio}: en esta no ha jugado` : d.anio ? `Temporada ${d.anio}` : 'Esta temporada'));
        d.chicos.forEach(([n, v], i) => { const q = el('div'); q.append(el('dd', '', v), el('dt', '', n)); (i < 4 ? g1 : g2).append(q); });
        s.append(g1); if (g2.childElementCount) s.append(g2); caja.append(s);
      }
      if (d.otras.length) { const ul = el('ul', 'fj-o'); for (const [n, v] of d.otras) { const li = el('li'); li.append(el('b', '', n), el('span', '', v)); ul.append(li); } caja.append(ul); }
      if (d.filas.length) { const s = el('section'); s.append(el('h3', '', d.filas.length > 1 ? `Últimos ${d.filas.length} juegos` : 'Su último juego'), tablaFicha(F, d)); caja.append(s); }
      if (!d.chicos.length && !d.filas.length) caja.append(el('p', 'fj-vacio', 'Todavía no ha jugado esta temporada.'));
      caja.append(el('p', 'nota', d.nota));
    }
    D.replaceChildren(caja);
  };
  let fichaYa = 0;
  const abrirFicha = (F) => {
    const D = $('#ficha-d'), n = ++fichaYa, vigente = () => n === fichaYa && D.open; pintarFicha(F); if (!D.open) D.showModal(); D.scrollTop = 0;
    traerFicha(F).then((d) => { if (vigente()) pintarFicha(F, d, d ? '' : 'sin'); }).catch((e) => { if (vigente()) pintarFicha(F, null, /sin (ficha|equipo)|404/.test(e.message) ? 'sin' : 'red'); });
  };
  const arrancarFicha = () => {
    const D = el('dialog', 'hoja'); D.id = 'ficha-d'; document.body.append(D);
    D.addEventListener('click', (e) => { if (e.target === D) D.close(); }); D.addEventListener('close', () => { fichaYa++; });
    const va = (e) => { const n = e.target.closest && e.target.closest('.jf'); if (!n || !n.ficha) return; e.preventDefault(); e.stopPropagation(); abrirFicha({ ...n.ficha }); };
    document.addEventListener('click', va, true); document.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') va(e); }, true);
  };

  // ---------------------------------------------------------------- Precios (vigilante)
  let PR = null;
  let preTope = 20;
  const DEP_LIGA = (l) => l.deporte;
  const ligasPrecio = () => (PR && Array.isArray(PR.ligas) ? PR.ligas : []).filter((l) => enDep(DEP_LIGA(l)));
  const hora = (iso) => {
    const d = new Date(iso);
    return Number.isNaN(+d) ? iso : d.toLocaleString('es-VE', { weekday: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZone: 'America/Caracas' }).replace(AMPM, '\u00a0$1m');
  };
  const TIPO_PRE = { 'PICK CONFIABLE': 'Pick confiable', 'VALOR PROBADO': 'Valor probado', 'VALOR SIN CONFIANZA': 'Valor sin confianza' };
  const APOSTABLE = new Set(['PICK CONFIABLE', 'VALOR PROBADO']);
  const minimaDe = (l) => (l.tipo === 'VALOR PROBADO' && l.minima_vp != null ? l.minima_vp : l.minima ?? l.minima_jel);
  const pintarPrecios = () => {
    const ls = ligasPrecio();
    const ahora = new Date();
    const todos = ls.flatMap((l) => l.partidos.map((p) => ({ ...p, liga: l.nombre, dep_: l.deporte }))).filter((p) => new Date(p.inicio) > ahora);
    anotar('precios', todos);
    const partidos = todos.filter((p) => pasaF(p)).sort((a, b) => new Date(a.inicio) - new Date(b.inicio));
    $('#pre-nota').textContent = !PR ? 'El vigilante todavía no ha corrido.' : !ls.length ? 'El vigilante no sigue ligas de este deporte.' :
      `Cuotas tomadas el ${hora(PR.generado)} · ${partidos.length} partido${partidos.length === 1 ? '' : 's'}${conFiltro()}.`;
    const picks = $('#pre-picks');
    picks.replaceChildren();
    const lados = partidos.flatMap((p) => p.lados.filter((l) => l.tipo).map((l) => ({ ...l, p_: p })));
    const conf = lados.filter((l) => l.tipo === 'PICK CONFIABLE');
    const vpr = lados.filter((l) => l.tipo === 'VALOR PROBADO');
    const val = lados.filter((l) => l.tipo === 'VALOR SIN CONFIANZA');
    // cada grupo como lista (antes era un párrafo corrido)
    const listaLados = (titulo, xs, abierta, nota) => {
      const d = el('details', 'pk-expl pre-lista');
      d.open = abierta;
      d.append(el('summary', '', `${titulo} · ${xs.length}`));
      if (nota) d.append(el('p', 'nota', nota));
      const lista = el('div', 'pk-lista');
      for (const l of [...xs].sort((a, b) => new Date(a.p_.inicio) - new Date(b.p_.inicio))) {
        const f = el('div', 'pk-fila');
        const iz = el('div', '');
        iz.append(el('div', 'pk-f1', `${l.nombre} · ${F.am(l.mejor)} en ${l.casa}`), el('div', 'pk-f2', `${l.p_.local} vs ${l.p_.visita} · ${hora(l.p_.inicio)}`));
        const de = el('div', 'pk-de');
        de.append(el('div', 'pos', F.pcts(l.ventaja)), el('div', 'pk-f2', `prob. ${F.pct(l.p)}`));
        f.append(iz, de);
        lista.append(f);
      }
      d.append(lista);
      return d;
    };
    if (conf.length) picks.append(listaLados('Picks confiables por precio', conf, true));
    else picks.append(el('p', 'resumen', 'Picks confiables por precio: ninguno ahora mismo.'));
    if (vpr.length) picks.append(listaLados('Valor probado', vpr, true, '25–45 % de probabilidad y 3 % o más de ventaja.'));
    if (val.length) picks.append(listaLados('Con valor pero sin confianza', val, false, 'Menos de 45 % de probabilidad: no se apuestan.'));
    const caja = $('#pre-juegos');
    caja.replaceChildren();
    if (!partidos.length && todos.length) vacioFiltro(caja, `No hay partidos con precio${conFiltro()}.`, todos);
    for (const p of partidos.slice(0, preTope)) {
      const c = el('article', 'juego');
      if (p.lados.some((l) => APOSTABLE.has(l.tipo))) c.dataset.estado = 'pick';
      c.append(el('div', 'liga', `${p.liga} · ${hora(p.inicio)}`));
      c.append(el('div', 'partido', `${p.local} vs ${p.visita}`));
      const t = el('table', 'mini');
      const thd = el('thead');
      const th = el('tr');
      for (const h of ['', 'Prob.', 'Justa', 'Cuota mín.', 'Casa']) th.append(el('th', h ? 'n' : '', h));
      thd.append(th);
      t.append(thd);
      const tb = el('tbody');
      for (const l of p.lados) {
        const tr = el('tr');
        tr.append(el('td', '', l.nombre));
        tr.append(el('td', 'n', F.pct(l.p)));
        tr.append(el('td', 'n', F.am(l.justa)));
        tr.append(el('td', 'n cuota', F.am(l.minima ?? l.minima_jel)));
        tr.append(el('td', 'n ' + (l.tipo ? 'pos' : ''), l.mejor == null ? '—' : F.am(l.mejor)));
        tb.append(tr);
      }
      t.append(tb);
      c.append(t);
      const fav = [...p.lados].sort((a, b) => b.p - a.p)[0];
      if (fav) c.append(el('div', 'detalle', `Pronóstico: ${fav.nombre === 'Empate' ? 'empate' : 'gana ' + fav.nombre} (${F.pct(fav.p)}).`));
      const mv = movimientoTxt(p.local, p.visita);
      if (mv) c.append(el('div', 'detalle an-mov ' + mv.c, mv.t));
      for (const l of p.lados.filter((x) => x.tipo)) c.append(el('div', 'detalle ' + (APOSTABLE.has(l.tipo) ? 'pos' : 'neg'), `${TIPO_PRE[l.tipo]}: ${l.nombre} ${F.am(l.mejor)} en ${l.casa}, ventaja ${F.pcts(l.ventaja)}${APOSTABLE.has(l.tipo) ? `; tómalo a ${F.am(minimaDe(l))} o mejor` : ' (batacazo: no se apuesta)'}.`));
      const an = p.dep_ === 'Fútbol' ? analisisFutbol(p.local, p.visita) : null;
      if (an) c.append(an);
      caja.append(c);
    }
    const mas = $('#pre-mas');
    mas.hidden = partidos.length <= preTope;
    // historial
    const hist = (PR && PR.picks ? PR.picks : []).filter((x) => enDep(x.deporte)).filter((x) => pasaLiga(x.liga));
    const reales = hist.filter((x) => x.tipo === 'PICK CONFIABLE');
    const probados = hist.filter((x) => x.tipo === 'VALOR PROBADO');
    // resumen en una tabla chica (antes era un párrafo de cifras)
    const rp = $('#pre-resumen');
    rp.replaceChildren();
    if (!hist.length) rp.append(el('p', 'vacio', fLiga ? `Sin picks guardados en ${fLiga}.` : 'Todavía no hay picks guardados.'));
    else {
      const t = el('table', 'mh-tabla');
      const th = el('thead'); const tr0 = el('tr');
      for (const [h, cl] of [['Tipo', ''], ['Picks', 'n'], ['Récord', 'n'], ['Unidades', 'n'], ['CLV medio', 'n']]) tr0.append(el('th', cl, h));
      th.append(tr0); t.append(th);
      const tb = el('tbody');
      for (const [nom, xs] of [['Confiables', reales], ['Valor probado', probados], ['Todos (con simulados)', hist]]) {
        const liq = xs.filter((x) => x.resultado === 'GANADO' || x.resultado === 'PERDIDO');
        const u = liq.reduce((s2, x) => s2 + (x.unidades || 0), 0);
        const clv = xs.filter((x) => x.clv != null);
        const cm = clv.length ? clv.reduce((s2, x) => s2 + x.clv, 0) / clv.length : null;
        const tr = el('tr');
        tr.append(el('td', '', nom), el('td', 'n', String(xs.length)), el('td', 'n', `${liq.filter((x) => x.resultado === 'GANADO').length}-${liq.filter((x) => x.resultado === 'PERDIDO').length}`),
          el('td', 'n ' + signo(u), F.u(u)), el('td', 'n ' + (cm == null ? '' : signo(cm)), F.pcts(cm)));
        tb.append(tr);
      }
      t.append(tb);
      const cj = el('div', 'caja mh-caja'); cj.append(t); rp.append(cj);
    }
    llenar('#pre-hist', hist.slice(0, 60).map((x) => ({ celdas: [
      F.dia(x.fecha), `${x.partido}${x.marcador ? ' (' + x.marcador + ')' : ''}`, `${x.seleccion} · ${x.casa}`, F.am(x.cuota),
      { t: F.pcts(x.ventaja), c: 'n pos' }, { t: F.pcts(x.clv), c: 'n ' + signo(x.clv) },
      { t: x.resultado === 'PENDIENTE' ? 'Pendiente' : x.resultado === 'GANADO' ? 'Ganado' : 'Perdido', c: x.resultado === 'GANADO' ? 'pos' : x.resultado === 'PERDIDO' ? 'neg' : '' },
      TIPO_PRE[x.tipo] || x.tipo] })), fLiga ? `Sin picks guardados en ${fLiga}.` : 'Sin picks guardados todavía.');
  };
  // lados de la cartelera de los motores que pagan más que el precio justo (con el filtro de día y liga)
  const pintarCarteleraPrecio = () => {
    const ligaDeFila = (r) => (r.deporte === 'Fútbol' ? r.competicion : r.deporte);
    const dias = fDia === 'todos' ? [hoy(), mananaDia()] : [diaSel()];
    const lados = deDep(T.precio || []).filter((r) => dias.includes(r.fecha) && r.p_ref != null && r.ventaja > 0
      && (!fLiga || ligaDeFila(r) === fLiga || ligaDeFila(r) === ligaCorta(fLiga)))
      .sort((a, b) => Number(b.confiable) - Number(a.confiable) || b.ventaja - a.ventaja).slice(0, 8);
    llenar('#hoy-precio', lados.map((r) => ({ celdas: [r.partido, `${r.mercado} ${r.seleccion}`, { t: F.am(r.cuota_am), c: 'n' }, { t: F.pcts(r.ventaja), c: 'n ' + signo(r.ventaja) }, r.casa_ref || '—'] })),
      `Ningún lado de la cartelera paga más que el precio justo${conFiltro()}.`);
  };
  const pintarVigilanteHoy = () => {
    const caja = $('#hoy-vigilante');
    caja.replaceChildren();
    const ls = ligasPrecio();
    const conf = ls.flatMap((l) => l.partidos.filter((p) => new Date(p.inicio) > new Date()).flatMap((p) => p.lados.filter((x) => APOSTABLE.has(x.tipo)).map((x) => ({ ...x, p_: p, liga: l.nombre }))));
    if (!conf.length) {
      if (SOLO_PRECIO.has(dep)) caja.append(el('p', 'sin-pick', `Ahora mismo no hay pick confiable ni de valor probado en ${nomDep()}. Todos los juegos y cuotas están en la pestaña Precios.`));
      return;
    }
    caja.append(el('h3', '', 'Picks por precio (vigilante)'));
    for (const l of conf) {
      const c = el('article', 'pick');
      c.append(el('div', 'liga', `${l.liga} · ${hora(l.p_.inicio)}`));
      c.append(el('div', 'partido', `${l.p_.local} vs ${l.p_.visita}`));
      c.append(el('div', 'detalle pos', `${TIPO_PRE[l.tipo]} · ${l.nombre}: tómalo solo a ${F.am(minimaDe(l))} o mejor (prob. ${F.pct(l.p)}; ${l.casa} paga ${F.am(l.mejor)}).`));
      caja.append(c);
    }
  };

  // ---------------------------------------------------------------- Filtro de día y liga (barra fija bajo las pestañas)
  // ---------------------------------------------------------------- Radar (1-ene, Andrés: «quitemos el simulador y pongamos una pestaña que agregue valor»)
  // Lo que antes pedía abrir juego por juego: qué está cerca de ser pick en TriunfoBet y desde qué cuota, qué señala el dinero, qué línea se movió y quién falta.
  const rdVer = {};   // las secciones que ya se abrieron completas
  const amDesde = (d) => (d >= 2 ? `+${Math.ceil((d - 1) * 100 - 1e-6)}` : `-${Math.floor(100 / (d - 1) + 1e-6)}`);   // redondeada en contra: a esa cuota ya hay 3 %
  // solo la misma línea que Pinnacle («=»): con otra línea el valor sale inflado. Una por juego, como los picks
  const rdCerca = (g, ya) => {
    if (!g.tb || g.deporte === 'NCAAB' || ya.has(g.id)) return null;   // NCAAB está en prueba: no sale como pick
    const bg = g.bajas_graves || {};
    return g.tb.op.filter((o) => o.cmp === '=' && !o.viejo && o.ev != null && o.ev >= -0.03 && o.ev <= 0.15 && o.cuota >= 1.7 && o.cuota <= 4
      && !(g.deporte === 'NHL' && o.m === 'tot') && !(bg[o.lado] || []).length).sort((a, b) => b.ev - a.ev)[0] || null;
  };
  const rdMov = (g) => {
    const j = g.doble ? null : mercadoDe(g.local, g.visita), k = j && j.hacia;
    if (!k || j.estado !== 'pre' || !j.p0 || j.p0[k] == null || !(j.dp >= 0.015) || !(Math.abs(j.d3h || 0) >= 0.01)) return null;
    return { j, k, a: j.p0[k], b: j.p[k], f: Math.abs(j.d3h) };
  };
  const rdFaltan = (g) => {
    const o = aliDe(g) || {}, out = [];
    for (const [k, q] of LADOS) {
      const x = o[k], of = x && x.est === 'oficial' && g.deporte !== 'NHL', graves = ((g.bajas_graves || {})[k] || []).filter((t) => !/no jugó/.test(t)).map((t) => t.replace(/ \([^)]*\): .*$/, ''));
      const xs = of ? x.falta || [] : graves;
      if (xs.length) out.push({ k, q, of, xs });
    }
    return out.length ? out : null;
  };
  // 1-ene (Andrés): parley recomendado con las cuotas de TriunfoBet (parley.py). No es pick: no avisa ni cuenta en el historial
  // 1-ene, 17:31 (Andrés: «ordenemos eso»): una sola lista, de mayor a menor por probabilidad o por paga, también los juegos de cada ticket
  let parOrd = 'prob'; try { if (localStorage.getItem('parley-orden') === 'paga') parOrd = 'paga'; } catch (e) { /* queda en probabilidad */ }
  const porOrden = (a, b) => (parOrd === 'paga' ? b.cuota - a.cuota || b.p - a.p : b.p - a.p || b.cuota - a.cuota);
  const estParley = (ms) => (ms.includes('P') ? 'Perdido' : ms.every((m) => m === 'G' || m === 'N') ? 'Ganado' : 'En juego');
  const marcaParley = (x) => {   // en un ticket que ya empezó, cómo va cada juego
    if (x.r) return x.r;
    const v = VIVO[x.juego]; if (!v || v.estado === 'pre') return '';
    const va = vaApuesta(x.meta, v), q = x.meta; if (va == null) return '';
    if (v.fin) return va > 0 ? 'G' : va < 0 ? 'P' : 'N';
    if (q.m === 'tot') return (v.l + v.v > q.linea) ? (q.lado === 'o' ? 'G' : 'P') : 'van';   // las altas y bajas solo se deciden antes si ya se pasó la línea
    if (q.m === 'ambos') return v.l > 0 && v.v > 0 ? (q.lado === 'si' ? 'G' : 'P') : q.lado === 'si' ? 'gol' : 'va';
    return va > 0 ? 'va' : va < 0 ? 'no' : 'em';
  };
  const ticketParley = (k, emp) => {
    const t = el('article', `par-tk por-${parOrd}${emp ? ' emp' : ''}`), cab = el('div', 'par-cab'), jg = [...k.juegos].sort(porOrden), ms = emp ? jg.map(marcaParley) : [], est = emp ? estParley(ms) : '';
    const iz = el('span', 'par-p'), de = el('span', 'rd-c'); iz.append(el('b', '', pct0(k.p)), el('small', '', emp ? 'al empezar' : 'de salir'));
    de.append(el('b', '', amTB(k.cuota)), el('small', '', k.cuota.toFixed(2))); cab.append(iz); if (est) cab.append(el('span', 'par-e' + (est === 'Ganado' ? ' pos' : est === 'Perdido' ? ' neg' : ''), est));
    cab.append(de); t.append(cab); if (k.cambio && !emp) t.append(el('p', 'par-cam', `Cambió. ${k.cambio}.`));
    jg.forEach((x, i) => {
      const b = el('button', 'rd-f'), z = el('span', 'rd-i'), a = el('b', 'rd-t'), j = el('span', 'rd-j'), m = ms[i], v = VIVO[x.juego]; b.type = 'button';
      a.append(conSello(x, selDK(x.apuesta), x.meta.m === 'ambos' ? 'lv' : x.meta.lado)); j.append(`${nomCorto(x, x.local)} `, casita(), ` – ${nomCorto(x, x.visita)}, ${v && v.estado !== 'pre' && m ? `${v.l}-${v.v}${v.fin ? '' : ` ${v.corto}`}` : x.marcador || horaAli(x.inicio)}`);
      z.append(a, j); if (!emp) z.append(el('span', 'rd-s', `Mercado ${pct0(x.p)}, motor ${pct0(x.mot)}`));
      const d = el('span', 'rd-c'); d.append(el('b', '', amTB(x.cuota)), el('small', '', x.cuota.toFixed(2)));
      if (m) d.append(el('em', { G: 'pos', P: 'neg', va: 'pos', no: 'neg' }[m] || '', { G: 'ganó', P: 'perdió', N: 'se anula', va: 'va bien', no: 'va abajo', em: 'empatado', van: `van ${v ? v.l + v.v : ''}`, gol: !v || (!v.l && !v.v) ? 'faltan los dos' : `falta ${nomCorto(x, v.l ? x.visita : x.local)}` }[m]));
      b.append(z, d); b.addEventListener('click', () => abrirJuego(x.juego)); t.append(b);
    });
    if (emp) return t;
    const pie = el('dl', 'par-pie'); for (const [n, v] of [['Con 10 cobras', nf(2).format(10 * k.cuota)], ['Cuota justa', (1 / k.p).toFixed(2)]]) { const c = el('div'); c.append(el('dt', '', n), el('dd', '', v)); pie.append(c); }
    t.append(pie); return t;
  };
  const pintarParley = (c) => {
    if (!PAR || !PAR.dias || fLiga) return;
    const dia = fDia === 'todos' ? Object.keys(PAR.dias).sort().find((d) => d >= hoy() && PAR.dias[d][dep]) : diaSel(), arranco = (k) => k.juegos.some((x) => new Date(x.inicio) <= new Date());
    const ks = ((PAR.dias[dia] || {})[dep] || []).filter((k) => !arranco(k)), nuevos = dep === 'Todos' ? ((PAR.dias[hoy()] || {}).Todos || []).filter(arranco) : [];
    const emp = dep !== 'Todos' || fDia === 'manana' ? [] : [...(PAR.empezados || []).filter((k) => k.dia === hoy() || k.juegos.some((x) => !x.r && VIVO[x.juego] && !VIVO[x.juego].fin)), ...nuevos];
    if (!ks.length && !emp.length) return;
    const s = el('section', 'rd-sec'), h = el('h2', 'par-h', 'Parley'), sel = el('div', 'f-dia par-ord'); h.append(logoTB()); sel.setAttribute('role', 'group'); sel.setAttribute('aria-label', 'Ordenar por');
    for (const [k, n] of [['prob', 'Probabilidad'], ['paga', 'Paga']]) {
      const b = el('button', '', n); b.type = 'button'; b.setAttribute('aria-pressed', String(parOrd === k));
      b.addEventListener('click', () => { parOrd = k; try { localStorage.setItem('parley-orden', k); } catch (e) { /* solo esta vez */ } pintarRadar(); }); sel.append(b);
    }
    h.append(sel); s.append(h);
    s.append(el('p', 'rd-nota', `${!ks.length ? (dep === 'Todos' && fDia !== 'manana' ? 'Para hoy no queda otro que cumpla. ' : '') : `Cuotas de TriunfoBet${dia === hoy() ? '' : ` para ${dia === mananaDia() ? 'mañana' : `el ${etqDia(dia).toLowerCase()}`}`}, a las ${horaAli(ks[0].act)}. `}No cuenta en el historial.`));
    const grupo = (xs, e) => { const r = el('div', 'par-l'); for (const k of xs) r.append(ticketParley(k, e)); s.append(r); }, peso = (k) => ({ 'En juego': 0, Ganado: 1, Perdido: 2 }[estParley(k.juegos.map(marcaParley))]);
    if (ks.length) grupo([...ks].sort(porOrden), false);
    if (emp.length) { s.append(el('h3', 'par-sub', 'Ya empezaron')); grupo([...emp].sort((a, b) => peso(a) - peso(b) || porOrden(a, b)), true); }   // los decididos, al final
    c.append(s);
  };
  const pintarRadar = () => {
    const c = $('#rd-cuerpo'); if (!c || !JA) return;
    const js = JA.juegos.filter((g) => enDep(g.deporte) && !yaEmpezoG(g)), t0 = (g) => +new Date(g.inicio);
    const pv = picksVivos(), ya = new Set([...pv.oro, ...pv.dale].map((x) => x.juego).concat(pv.verdes.map((g) => g.id)));
    const H = new Map(), pon = (k, g, x) => { if (x) { if (!H.has(k)) H.set(k, []); H.get(k).push({ g, x }); } };
    for (const g of js) {
      pon('cerca', g, rdCerca(g, ya)); pon('mov', g, rdMov(g)); pon('falta', g, rdFaltan(g));
      for (const x of ((DIN && DIN.rec && DIN.rec[g.id]) || {}).si || []) pon('din', g, x);
    }
    const con = new Set([...H.values()].flat().map((y) => y.g)); anotar('radar', [...con]);
    const ver = (k) => (H.get(k) || []).filter((y) => pasaF(y.g));
    c.replaceChildren();
    seguro(pintarParley, c);
    const fila = (g, tit, sub, der, cl = '') => {
      const b = el('button', 'rd-f ' + cl), iz = el('span', 'rd-i'); b.type = 'button';
      const t = el('b', 'rd-t'); t.append(tit); iz.append(t);
      const d = el('span', 'rd-j'); d.append(`${nomCorto(g, g.local)} `, casita(), ` – ${nomCorto(g, g.visita)}, ${horaCorta(g).replace(/ (?=[ap]m$)/, '\u00a0')}`); iz.append(d);
      for (const s of sub) if (s) iz.append(typeof s === 'string' ? el('span', 'rd-s', s) : s);
      b.append(iz); if (der) b.append(der);
      b.addEventListener('click', () => abrirJuego(g.id)); return b;
    };
    const cuota = (o, abajo) => { const d = el('span', 'rd-c'); d.append(el('b', '', amTB(o.cuota)), el('small', '', o.cuota.toFixed(2))); if (abajo) d.append(abajo); return d; };
    const sec = (k, tit, nota, ys, arma, tope = 6) => {
      if (!ys.length) return;
      const s = el('section', 'rd-sec'), h = el('h2', '', tit); h.append(el('span', 'rd-n', String(ys.length))); s.append(h); if (nota) s.append(el('p', 'rd-nota', nota));
      const l = el('div', 'rd-l'); for (const y of rdVer[k] ? ys : ys.slice(0, tope)) l.append(arma(y.g, y.x)); s.append(l);
      if (!rdVer[k] && ys.length > tope) { const b = el('button', 'f-btn', `Ver ${ys.length - tope} más`); b.type = 'button'; b.addEventListener('click', () => { rdVer[k] = 1; pintarRadar(); }); s.append(b); }
      c.append(s);
    };
    sec('cerca', 'Cerca de ser pick', 'En TriunfoBet. Todavía no se juegan: falta que la cuota suba. Si llega, te aviso.', ver('cerca').sort((a, b) => b.x.ev - a.x.ev), (g, o) => {
      const listo = o.ev >= 0.03, d = el('span', 'rd-m'), i = el('i'); i.style.width = `${Math.max(6, Math.min(100, (o.ev + 0.03) / 0.06 * 100))}%`; d.append(i);
      return fila(g, conSello(g, selDK(o.apuesta), o.lado), [], cuota(o, el('em', '', listo ? 'por confirmar' : `pick desde ${amDesde(o.cuota * 1.03 / (1 + o.ev))}`)), listo ? 'listo' : '').appendChild(d).parentNode;
    });
    const R = DIN && DIN.resumen && DIN.resumen.vivo && recBD(DIN.resumen.vivo.todo);
    sec('din', 'Por el dinero', `Más dinero que boletos, y la línea lo siguió. En prueba${R ? `, récord ${R}` : ''}.`, ver('din').sort((a, b) => t0(a.g) - t0(b.g)), (g, x) => {
      const o = tbDe(g, { m: x.m, lado: x.lado, linea: x.linea });
      return fila(g, conSello(g, x.apuesta, x.lado), [`${x.din} % del dinero, ${x.bol} % de los boletos. Línea: ${x.de}\u00a0→\u00a0${x.a}`], o && o.misma_linea && !o.viejo ? cuota(o) : null);
    });
    sec('mov', 'Se está moviendo', 'Cuota de DraftKings desde que abrió, con cambios en las últimas 3 horas.', ver('mov').sort((a, b) => b.x.f - a.x.f), (g, x) => {
      const { j, k } = x, d = el('span', 'rd-c uno'), o = k === 'e' ? null : tbDe(g, { m: 'ml', lado: k }); d.append(el('b', '', pct0(x.b)), el('small', '', `abrió en ${pct0(x.a)}`));
      const l = j.hcp != null && j.hcp0 != null && j.hcp !== j.hcp0 && !g.tres ? `Hándicap de ${nomCorto(g, g.local)}: ${hcpTxt(j.hcp0)}\u00a0→\u00a0${hcpTxt(j.hcp)}` : '', tt = j.tot != null && j.tot0 != null && j.tot !== j.tot0 ? `Total: ${j.tot0}\u00a0→\u00a0${j.tot}` : '';
      return fila(g, conSello(g, k === 'e' ? 'Empate' : nomCorto(g, g[k === 'l' ? 'local' : 'visita']), k), [[l, tt].filter(Boolean).join('. '), o && !o.viejo ? `TriunfoBet paga ${amTB(o.cuota)} (${o.cuota.toFixed(2)})` : ''], d);
    });
    sec('viento', 'Esperando el viento', 'Con viento de 10 a 19 mph la baja de la NFL acierta 56 %. Se confirma 6 horas antes del juego; si sigue, sale como pick.', ((PD && PD.vientos) || []).map((v) => ({ v, g: JA.juegos.find((q) => q.id === v.juego) })).filter((y) => y.g && enDep(y.g.deporte) && !yaEmpezoG(y.g) && pasaF(y.g)).map((y) => ({ g: y.g, x: y.v })), (g, x) => {
      const o = tbDe(g, x.meta), d = o && o.cuota ? cuota(o) : null; if (d && o.misma_linea === false) d.append(el('em', 'rd-gris', `en ${o.linea}`));
      return fila(g, conSello(g, `Menos de ${x.meta.linea}`, 'u'), [`Viento de ${x.mph} mph. Se confirma el ${cuandoV(x.confirma)}`], d);
    });
    sec('falta', 'Quién falta', 'Titulares fuera de la alineación oficial y bajas importantes.', ver('falta').sort((a, b) => b.x.some((y) => y.of) - a.x.some((y) => y.of) || t0(a.g) - t0(b.g)), (g, x) => {
      const b = el('button', 'rd-f'), iz = el('span', 'rd-i'); b.type = 'button'; const d = el('span', 'rd-j'); d.append(`${nomCorto(g, g.local)} `, casita(), ` – ${nomCorto(g, g.visita)}, ${horaCorta(g).replace(/ (?=[ap]m$)/, '\u00a0')}`); iz.append(d);
      for (const y of x) { const p = el('span', 'rd-b'); p.append(conEscudo(g[y.q], nomCorto(g, g[y.q])), document.createTextNode(` ${y.of ? 'sale sin' : 'sin'} ${y.xs.slice(0, 3).join(', ')}${y.xs.length > 3 ? ` y ${y.xs.length - 3} más` : ''}`)); iz.append(p); }
      b.append(iz); b.addEventListener('click', () => abrirJuego(g.id)); return b;
    });
    if (!c.childElementCount) vacioFiltro(c, `Nada que destacar${dep === 'Todos' ? '' : ` de ${nomDep()}`}${conFiltro()}.`, [...con]);
  };

  // Un solo filtro para Picks, Análisis, Mercado, Bajas y Precios: se elige una vez y vale en todas.
  let fDia = 'hoy';          // ayer y vivo (solo en Análisis) | hoy | manana | todos
  let fDiaTocado = false;    // mientras no se toque, el día sigue a la cabecera: hoy, o mañana si hoy ya no queda pick
  let fLiga = '';            // '' = todas
  const FILTRABLES = new Set(['picks', 'analisis', 'radar', 'mercado', 'bajas', 'precios']);
  const CUENTAS = {};        // pestaña -> [{ dia, liga }] de lo que tiene (con el deporte de arriba, antes del filtro)
  const mananaDia = () => new Date(Date.parse(hoy() + 'T12:00:00Z') + 864e5).toISOString().slice(0, 10);
  const ayerDia = () => new Date(Date.parse(hoy() + 'T12:00:00Z') - 864e5).toISOString().slice(0, 10);
  const diaDe = (x) => (x.sin_hora || /^\d{4}-\d{2}-\d{2}$/.test(String(x.inicio)) ? String(x.inicio).slice(0, 10) : diaCcs(x.inicio));
  const diaSel = () => (fDia === 'hoy' ? hoy() : fDia === 'manana' ? mananaDia() : fDia === 'ayer' ? ayerDia() : '');
  // 21-dic: después de medianoche, «Hoy» sigue mostrando los juegos de ayer que están en juego
  const pasaDia = (x) => fDia === 'vivo' ? enCurso(x) : fDia === 'todos' || diaDe(x) === diaSel() || (fDia === 'hoy' && x.en_juego && diaDe(x) < hoy() && !finalAH(x));
  const pasaLiga = (liga) => !fLiga || liga === fLiga;
  const pasaF = (x, liga = x.liga) => pasaDia(x) && pasaLiga(liga);
  const anotar = (tab, xs, ligaDe = (x) => x.liga) => { CUENTAS[tab] = xs.map((x) => ({ dia: diaDe(x), liga: ligaDe(x) })); };
  const EEUU = new Set(['NBA', 'NCAAB', 'NFL', 'NCAAF', 'NHL', 'MLB']);
  const paisDe = (l) => (l.includes(' · ') ? l.split(' · ')[0] : EEUU.has(l) ? 'Estados Unidos' : l === 'LVBP' ? 'Venezuela' : l === 'LIDOM' ? 'República Dominicana' : l === 'LMP' ? 'México'
    : /Champions|Europa League|Conference/.test(l) ? 'Europa (UEFA)' : l);
  const ligaCorta = (l) => (l.includes(' · ') ? l.split(' · ').slice(1).join(' · ') : l);
  const conFiltro = () => `${fDia === 'todos' ? '' : fDia === 'hoy' ? ' para hoy' : fDia === 'ayer' ? ' de ayer' : fDia === 'vivo' ? ' en vivo' : ' para mañana'}${fLiga ? ` en ${fLiga}` : ''}`;
  // el día que se muestra si nadie lo ha elegido: el mismo de la cabecera
  const diaAuto = () => {
    const { dale, bata, verdes } = picksVivos();
    const xs = [...dale, ...bata, ...verdes];
    if (xs.some((x) => diaDe(x) === hoy())) return 'hoy';
    // 26-dic: si hoy quedan juegos, abre en hoy; solo pasa a mañana por un pick que se pueda jugar en TriunfoBet, no por uno informativo
    if ((JA && JA.juegos ? JA.juegos : []).some((g) => enDep(g.deporte) && diaDe(g) === hoy() && !finalAH(g))
      && !xs.some((x) => diaDe(x) === mananaDia() && jugableTB(x.casa, x.tb, x.en_tb))) return 'hoy';
    if (xs.some((x) => diaDe(x) === mananaDia())) return 'manana';
    // 15-dic: un deporte sin juegos hoy ni mañana (la NFL entre semana) muestra los próximos días
    const js = (JA && JA.juegos ? JA.juegos : []).filter((g) => enDep(g.deporte));
    if (dep !== 'Todos' && js.length && !js.some((g) => [hoy(), mananaDia()].includes(diaDe(g)))) return 'todos';
    return 'hoy';
  };
  const elegirDia = (v) => { fDia = v; fDiaTocado = true; repintarFiltrables(); };
  const etqDia = (d) => {
    const rel = d === hoy() ? 'Hoy' : d === mananaDia() ? 'Mañana' : d === ayerDia() ? 'Ayer' : '';
    const f = new Date(d + 'T12:00:00Z').toLocaleDateString('es-VE', { weekday: rel ? 'short' : 'long', day: 'numeric', month: 'short', timeZone: 'UTC' })
      .replace(',', '').replace(/\.$/, '').replace(/\. /, ' ');
    return rel ? `${rel} · ${f}` : f.charAt(0).toUpperCase() + f.slice(1);
  };
  const porDia = (xs, desc = false) => {
    const m = new Map();
    for (const x of xs) { const d = diaDe(x); if (!m.has(d)) m.set(d, []); m.get(d).push(x); }
    return [...m.entries()].sort((a, b) => (desc ? b[0].localeCompare(a[0]) : a[0].localeCompare(b[0])));
  };
  // lista vacía por el filtro: se dice y se ofrece ver más
  const vacioFiltro = (cont, texto, base = [], ligaDe = (x) => x.liga) => {
    const p = el('div', 'vacio f-vacio');
    p.append(el('span', '', texto));
    if (fDia !== 'todos') {
      // primero el otro día (lo más probable: mañana), después todos
      const otro = fDia === 'hoy' ? mananaDia() : hoy();
      const nOtro = base.filter((x) => pasaLiga(ligaDe(x)) && diaDe(x) === otro).length;
      const nTodos = base.filter((x) => pasaLiga(ligaDe(x))).length;
      if (nOtro) {
        const b = el('button', 'f-btn', `Ver ${fDia === 'hoy' ? 'mañana' : 'hoy'} (${nOtro})`); b.type = 'button';
        b.addEventListener('click', () => elegirDia(fDia === 'hoy' ? 'manana' : 'hoy'));
        p.append(b);
      }
      if (nTodos > nOtro) {
        const b = el('button', 'f-btn', `Ver todos los días (${nTodos})`); b.type = 'button';
        b.addEventListener('click', () => elegirDia('todos'));
        p.append(b);
      }
    }
    if (fLiga) {
      const n = base.filter((x) => pasaDia(x)).length;
      const b = el('button', 'f-btn', n ? `Ver todas las ligas (${n})` : 'Quitar la liga'); b.type = 'button';
      b.addEventListener('click', () => { fLiga = ''; repintarFiltrables(); });
      p.append(b);
    }
    cont.append(p);
  };
  // 24-dic (Andrés): «En vivo» al lado de «Todos»: los juegos en curso (y los que acaban de terminar), con el deporte y la liga elegidos
  const enVivoF = () => juegosEnCurso().filter((g) => enDep(g.deporte) && pasaLiga(g.liga) && (VIVO[g.id] || {}).estado !== 'pre');
  const pintarMas = (d) => {   // debajo de cada equipo: quién gana ahora, el balón y cómo va el pick
    const c = d.querySelector('.viv-mas'), x = VIVO[d.dataset.id], g = c && JA.juegos.find((q) => q.id === d.dataset.id);
    if (!g || !x) return;
    c.replaceChildren();
    if (x.wp && !x.fin) {
      const p = el('span', 'viv-ah'), b = el('i'), [cl, cv] = coloresDe(g);
      b.style.background = `linear-gradient(90deg, ${cl} ${100 * x.wp[0]}%, ${cv} ${100 * x.wp[0]}%)`;
      p.append(el('span', '', 'Ahora'), el('b', '', pct0(x.wp[0])), b, el('b', '', pct0(x.wp[1]))); c.append(p);
    }
    const t = x.fin ? '' : x.sit || (x.down && x.corto !== 'Descanso' ? `${x.bal ? `Balón ${nomCorto(g, x.bal === 'l' ? g.local : g.visita)}, ` : ''}${x.down[0]}.º y ${x.gol ? 'gol' : x.down[1]}` : '');
    if (t) { const p = el('span', 'viv-sit', t); if (x.roja) p.append(el('b', '', ' · zona roja')); c.append(p); }
    for (const h of picksDe(g.id)) c.append(lineaPick(h, x));
  };
  const horaVivo = () => { const t = Math.max(0, ...enVivoF().map((g) => (VIVO[g.id] || {}).t || 0)); return t ? `Marcador de las ${new Date(t).toLocaleTimeString('es-VE', { hour: 'numeric', minute: '2-digit', second: '2-digit', timeZone: 'America/Caracas' }).replace(AMPM, '\u00a0$1m')}` : ''; };
  const pintarEnVivo = (caja) => {
    const xs = enVivoF();
    $('#an-nota').textContent = horaVivo();
    if (!xs.length) {
      const v = el('div', 'vacio f-vacio'); v.append(el('span', '', `Nada en vivo ahora${dep === 'Todos' ? '' : ` de ${nomDep()}`}${fLiga ? ` en ${ligaCorta(fLiga)}` : ''}.`));
      const pr = JA.juegos.filter((g) => !g.sin_hora && !yaEmpezoG(g) && enDep(g.deporte) && pasaLiga(g.liga)).sort((a, b) => new Date(a.inicio) - new Date(b.inicio))[0];
      caja.append(v);
      if (pr) { const b = el('button', 'f-btn', 'Ver el próximo juego'); b.type = 'button'; b.addEventListener('click', () => abrirJuego(pr.id)); v.append(b); v.append(el('span', 'viv-prox', `${nomCorto(pr, pr.local)} – ${nomCorto(pr, pr.visita)}, ${diaDe(pr) === hoy() ? horaAli(pr.inicio) : diaDe(pr) === mananaDia() ? `mañana ${horaAli(pr.inicio)}` : hora_(pr.inicio)}`)); }
      return;
    }
    const grupo = (ys, cab) => {
      const s = el('section', 'an-grupo'), k = el('div', 'an-cols'); if (cab) s.append(cab);
      k.append(el('span', '', 'Marcador'), el('span', '', 'Antes')); s.append(k);
      for (const g of ys) { const d = filaJuego(g); d.firstElementChild.append(el('span', 'viv-mas')); { const cp = seguro(campana, g); if (cp) d.firstElementChild.append(cp); } seguro(ponVivo, d); seguro(pintarMas, d); s.append(d); }
      caja.append(s);
    };
    const van = xs.filter((g) => !(VIVO[g.id] || {}).fin), fin = xs.filter((g) => (VIVO[g.id] || {}).fin), con = (g) => !!picksDe(g.id).length;
    for (const [liga, ys] of porLiga(van).sort((a, b) => b[1].some(con) - a[1].some(con))) {   // con pick primero; después, el mismo orden de los otros días
      const cab = el('h3', 'an-grupo-cab'), [pais, nl] = liga.includes(' · ') ? liga.split(' · ') : ['', liga], nm = el('span', 'lg-nom', nl); if (pais) nm.append(el('small', '', pais));
      cab.append(marcaLiga(liga), nm, el('span', 'an-n', String(ys.length)));
      grupo(ys.sort((a, b) => con(b) - con(a)), cab);
    }
    if (fin.length) { const h = el('h2', 'an-dia'); h.append(el('span', '', 'Recién terminados')); caja.append(h); grupo(fin); }
  };
  const pintarFiltros = () => {
    const bar = $('#filtros');
    if (!bar) return;
    const xs = CUENTAS[tabActual];
    bar.hidden = !FILTRABLES.has(tabActual) || !xs;
    if (bar.hidden) { altoBarra(); return; }
    const n = (d) => xs.filter((x) => (d ? x.dia === d : !x.foto) && pasaLiga(x.liga)).length;
    const seg = $('#f-dia');
    seg.replaceChildren();
    for (const [v, t, d] of [...(tabActual === 'analisis' ? [['ayer', 'Ayer', ayerDia()]] : []), ['hoy', 'Hoy', hoy()], ['manana', 'Mañana', mananaDia()], ['todos', 'Todos', ''], ...(tabActual === 'analisis' ? [['vivo', 'En vivo', null]] : [])]) {
      const b = el('button', d === null ? 'f-vivo' : '');
      b.type = 'button';
      const k = d === null ? enVivoF().filter((g) => !(VIVO[g.id] || {}).fin).length : n(d);
      if (d === null) { if (k) b.append(el('i', 'viv-punto')); b.append(el('span', '', t)); if (k) b.append(el('span', 'f-n', String(k))); } else b.append(el('span', '', t), el('span', 'f-n', String(k)));
      b.setAttribute('aria-pressed', String(fDia === v));
      b.setAttribute('aria-label', `${t}: ${k}`);
      b.addEventListener('click', () => { if (fDia !== v) elegirDia(v); else fDiaTocado = true; });
      seg.append(b);
    }
    const sel = $('#f-liga');
    const delDia = fDia === 'vivo' ? juegosEnCurso().filter((g) => enDep(g.deporte) && (VIVO[g.id] || {}).estado !== 'pre') : xs.filter((x) => (fDia === 'todos' ? !x.foto : x.dia === diaSel()));
    const cuenta = new Map();
    for (const x of delDia) cuenta.set(x.liga, (cuenta.get(x.liga) || 0) + 1);
    if (fLiga && !cuenta.has(fLiga)) cuenta.set(fLiga, 0);   // la elegida queda a la vista aunque aquí no tenga nada
    sel.replaceChildren(new Option('Ligas', ''));
    const grupos = new Map();
    for (const l of cuenta.keys()) { const p = paisDe(l); if (!grupos.has(p)) grupos.set(p, []); grupos.get(p).push(l); }
    for (const p of [...grupos.keys()].sort((a, b) => a.localeCompare(b, 'es'))) {
      const og = document.createElement('optgroup');
      og.label = `${bandera(grupos.get(p)[0])} ${p}`.trim();
      for (const l of grupos.get(p).sort((a, b) => a.localeCompare(b, 'es'))) og.append(new Option(`${bandera(l)} ${ligaCorta(l)} (${cuenta.get(l)})`.trim(), l));
      sel.append(og);
    }
    sel.value = fLiga;
    sel.classList.toggle('activo', !!fLiga);
    sel.hidden = !['Todos', 'Fútbol'].includes(dep);   // en los demás, las ligas van arriba
    altoBarra();
  };
  const altoBarra = () => {
    const sal = $('#pk-saltos');
    if (sal) sal.hidden = tabActual !== 'picks' || !sal.childElementCount;
    const n = $('.indice');
    if (n) { document.documentElement.style.setProperty('--alto-barra', `${n.offsetHeight + 12}px`); document.documentElement.style.setProperty('--alto-fijo', `${n.offsetHeight}px`); }
  };
  // dónde empieza el contenido (justo debajo de la cabecera)
  const topeContenido = () => { const c = $('header.cancha'); return c ? c.offsetTop + c.offsetHeight : 0; };
  // al cambiar el filtro se repinta lo que filtra y, si ya se había bajado, se vuelve al inicio de la pestaña
  const repintarFiltrables = () => {
    seguro(pintarFranja);
    preTope = 20;
    for (const f of [pintarAnalisis, pintarPicks, pintarRadar, pintarPrecios, pintarCarteleraPrecio, pintarFondoLiga]) seguro(f);
    pintarFiltros();
    if (window.scrollY > topeContenido()) window.scrollTo({ top: topeContenido() });
  };
  $('#ir-guia').addEventListener('click', () => { mostrar('mas'); window.scrollTo({ top: 0 }); });
  $('#f-liga').addEventListener('change', (e) => { fLiga = e.target.value; repintarFiltrables(); });
  $('#pk-mas').addEventListener('click', () => { pkDias += 5; seguro(pintarPicks); });

  // ---------------------------------------------------------------- Pestañas
  // 24-dic (Andrés): arriba quedan Picks, Análisis, Posiciones e Historial; 1-ene: Radar en vez del Simulador. Mercado y Bajas ya están dentro de cada juego;
  // la Guía se abre desde el pie.
  const PESTANAS = ['picks', 'analisis', 'radar', 'posiciones', 'historial', 'mas'];
  const tabVisible = () => true;   // 13-dic: «Precios» (reglas viejas del vigilante) salió de la barra
  let tabActual = 'picks';
  const ajustarTabs = () => {
    document.querySelectorAll('.pestanas button').forEach((b) => { b.hidden = !tabVisible(b.dataset.tab); });
    if (!tabVisible(tabActual)) mostrar('analisis');
  };
  const mostrar = (tab) => {
    if (['mercado', 'bajas'].includes(tab)) tab = 'analisis';   // enlaces viejos
    if (!PESTANAS.includes(tab) || !tabVisible(tab)) tab = 'picks';
    tabActual = tab;
    document.body.dataset.tab = tab; $('#sec-tit').textContent = { analisis: 'Análisis', radar: 'Radar', posiciones: 'Posiciones', historial: 'Historial', mas: 'Guía' }[tab] || '';
    seguro(pintarBarraDep);
    if (tab === 'posiciones') seguro(pintarTablas);
    if (tab === 'radar') seguro(pintarRadar);
    if (JA) seguro(pintarFranja);
    if (['ayer', 'vivo'].includes(fDia) && tab !== 'analisis' && FILTRABLES.has(tab)) { fDia = 'hoy'; repintarFiltrables(); }   // «Ayer» y «En vivo» solo existen en Análisis
    document.querySelectorAll('main > section[data-tab]').forEach((s) => s.classList.toggle('fuera', s.dataset.tab !== tab));
    document.querySelectorAll('.pestanas button').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.tab === tab)));
    if (location.hash.slice(1) !== tab) history.replaceState(null, '', '#' + tab);
    const bt = document.querySelector(`.pestanas button[data-tab="${tab}"]`);
    const fila = bt && bt.parentElement;
    if (fila && fila.scrollWidth > fila.clientWidth) fila.scrollLeft += bt.getBoundingClientRect().left - fila.getBoundingClientRect().left - (fila.clientWidth - bt.offsetWidth) / 2;
    pintarFiltros();
  };
  // cada sección vuelve a donde se dejó; tocar la que ya está abierta sube al inicio
  const DONDE = {};
  document.querySelectorAll('.pestanas button').forEach((b) => b.addEventListener('click', () => {
    const t = b.dataset.tab;
    if (t === tabActual) { window.scrollTo({ top: 0, behavior: 'smooth' }); return; }
    DONDE[tabActual] = window.scrollY;
    mostrar(t);
    window.scrollTo({ top: DONDE[t] || 0, behavior: 'instant' });
  }));
  // 19-dic: lupa para buscar un juego por equipo o liga (todos los días que tiene el análisis); al tocarlo se abre su análisis
  const sinAcento = (t) => String(t || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const pintarBusqueda = () => {
    const q = sinAcento($('#buscar').value).trim();
    const ul = $('#busq-res');
    ul.replaceChildren();
    if (q.length < 2) return;
    const pals = q.split(/\s+/);
    const xs = (JA && JA.juegos ? JA.juegos : []).filter((g) => {
      const t = sinAcento(`${g.local} ${g.visita} ${g.liga} ${g.deporte}`);
      return pals.every((w) => t.includes(w));
    }).sort((a, b) => new Date(a.inicio) - new Date(b.inicio)).slice(0, 15);
    if (!xs.length) { ul.append(el('li', 'busq-vacio', 'No hay juegos de hoy ni de los próximos días con ese nombre.')); return; }
    for (const g of xs) {
      const li = el('li', '');
      const bt = el('button', 'busq-it');
      bt.type = 'button';
      const pk = g.apostar ? ' · Pick' : '';
      const be = el('span', 'busq-eq'); be.append(duelo(g)); bt.append(be, el('span', 'busq-meta', `${hora(g.inicio)} · ${g.liga}${g.en_juego ? ' · en juego' : ''}${pk}`));
      bt.addEventListener('click', () => { cerrarBusqueda(); abrirJuego(g.id); });
      li.append(bt);
      ul.append(li);
    }
  };
  const cerrarBusqueda = () => { $('#buscador').hidden = true; $('#lupa').setAttribute('aria-expanded', 'false'); altoBarra(); };
  $('#lupa').addEventListener('click', () => {
    const b = $('#buscador');
    b.hidden = !b.hidden;
    $('#lupa').setAttribute('aria-expanded', String(!b.hidden));
    if (!b.hidden) { $('#buscar').value = ''; pintarBusqueda(); $('#buscar').focus({ preventScroll: true }); }
    altoBarra();
  });
  $('#buscar').addEventListener('input', pintarBusqueda);
  $('#buscar').addEventListener('keydown', (e) => {
    if (e.key === 'Escape') cerrarBusqueda();
    if (e.key === 'Enter') { const p = $('#busq-res .busq-it'); if (p) p.click(); }
  });
  try { localStorage.removeItem('avisos'); localStorage.removeItem('campana'); } catch (e) { /* nada que limpiar */ }
  if (/^#avisos=/.test(location.hash)) history.replaceState(null, '', '#analisis');
  mostrar(location.hash.slice(1));
  leerCampanas();


  // ---------------------------------------------------------------- Cómo trabaja el motor (por deporte)
  const FUERZA = ['Líneas de cierre', 'Aprende la fuerza de cada equipo de las cuotas con que cerraron sus juegos anteriores: dicen más que el marcador, que tiene mucho azar.'];
  const MOTOR = {
    Todos: { t: 'Cómo trabaja el motor', p: [
      ['Historia', 'Baja los resultados y las estadísticas de cada temporada de cada liga.'],
      ['Plantillas del día', 'Revisa quién juega: alineaciones, abridores y reporte de lesiones.'],
      ['Simulación', 'Juega cada partido miles de veces y de ahí saca la probabilidad de cada resultado, de los totales y de los marcadores.'],
      ['Opinión', 'Su probabilidad se muestra en cada análisis junto a la de Pinnacle. El pick no lo decide el motor: Pinnacle pronostica mejor, así que manda el precio.']],
      n: 'Toca un deporte arriba para ver cómo trabaja su motor.' },
    NBA: { t: 'Cómo trabaja el motor de la NBA', p: [
      ['Jugada por jugada', 'Baja el play-by-play oficial de nba.com de toda la temporada y arma, posesión por posesión, el ritmo y la eficiencia de cada equipo y de cada quinteto.'],
      ['Plantillas y lesiones', 'Usa las plantillas oficiales del día y el reporte de lesiones de la NBA: si falta un jugador clave, el equipo se recalcula sin él.'],
      FUERZA,
      ['Simulación', 'Juega el partido miles de veces y saca la probabilidad de ganar, de cubrir el hándicap y del total de puntos.'],
      ['Opinión', 'Su probabilidad se muestra en cada análisis; el pick lo decide el valor contra Pinnacle (3 a 15 %).']] },
    LVBP: { t: 'Cómo trabaja el motor de la LVBP', p: [
      ['Cada jugador', 'Mide a cada bateador y lanzador en ponches, boletos, jonrones, extrabases y sencillos: lo que hizo en invierno y en verano (Grandes Ligas, ligas menores y Liga Mexicana), cada nivel con su traducción.'],
      ['El juego', 'Junta los nueve de la alineación, los ponches y boletos del abridor y los del bullpen de las últimas semanas, y los convierte en la probabilidad de ganar y en carreras, con el efecto de cada estadio.'],
      ['Probado', 'Es el método de esta liga desde el 1-ene-2027: en los mismos 1.291 juegos acertó 57,0 % y el anterior 54,6 %. En 188 juegos de esta temporada quedó más cerca de lo que pasó que el cierre de bet365, 1xBet y Kalshi.'],
      ['Pick en prueba', 'Pinnacle no publica la LVBP: con los dos abridores confirmados, el motor se junta con el precio de TriunfoBet y avisa desde 5 % de valor.']] },
    LIDOM: { t: 'Cómo trabaja el motor de la LIDOM', p: [
      ['Cada jugador', 'Mide a cada bateador y lanzador en ponches, boletos, jonrones, extrabases y sencillos: lo que hizo en invierno y en verano (Grandes Ligas, ligas menores y Liga Mexicana), cada nivel con su traducción.'],
      ['El juego', 'Junta los nueve de la alineación, los ponches y boletos del abridor y los del bullpen de las últimas semanas, y los convierte en la probabilidad de ganar y en carreras.'],
      ['Probado', 'En 145 juegos de esta temporada con cuotas de bet365, 1xBet y Kalshi, sus porcentajes quedaron más cerca de lo que pasó que los del cierre. El total de carreras no le gana a la línea: se muestra, pero no da picks.'],
      ['Pick en prueba', 'Pinnacle no publica esta liga: con los dos abridores confirmados, el motor se junta con el precio de TriunfoBet y avisa desde 5 % de valor.']] },
    LMP: { t: 'Cómo trabaja el motor de la Liga Mexicana del Pacífico', p: [
      ['Cada jugador', 'Mide a cada bateador y lanzador en ponches, boletos, jonrones, extrabases y sencillos: lo que hizo en invierno y en verano (Grandes Ligas, ligas menores y Liga Mexicana), cada nivel con su traducción.'],
      ['El juego', 'Junta los nueve de la alineación, los ponches y boletos del abridor y los del bullpen de las últimas semanas, y los convierte en la probabilidad de ganar y en carreras, con el efecto de cada estadio.'],
      ['Probado', 'En 319 juegos de esta temporada con cuotas de bet365, 1xBet y Kalshi, sus porcentajes quedaron más cerca de lo que pasó que los del cierre, y en los totales también.'],
      ['Pick en prueba', 'Pinnacle no publica esta liga: con los dos abridores confirmados, el motor se junta con el precio de TriunfoBet y avisa desde 5 % de valor.']] },
    'Fútbol': { t: 'Cómo trabaja el motor de fútbol', p: [
      ['Historia', 'Baja los resultados de las ligas europeas (football-data) y de la Champions, y mide la fuerza de ataque y de defensa de cada equipo.'],
      ['Goles esperados', 'Calcula cuántos goles debería marcar cada equipo en ese partido, según su fuerza y si juega en casa.'],
      FUERZA,
      ['Simulación', 'Juega cada partido 200 000 veces: probabilidad de local, empate y visita, de más o menos goles, de que anoten los dos y los marcadores más repetidos.'],
      ['Opinión', 'Su pronóstico se muestra junto al de Pinnacle; el pick lo decide el valor contra Pinnacle (3 a 15 %).']] },
    NCAAB: { t: 'Cómo trabaja el motor de la NCAAB', p: [
      ['Posesiones', 'Con las cajas de ESPN de cada juego cuenta las posesiones y mide los puntos por cada 100 posesiones que anota y que permite cada equipo, ajustados por rival, y su ritmo.'],
      ['Temporada anterior', 'Al inicio del año parte del rating de la temporada pasada y lo va soltando a medida que hay juegos; las palizas se recortan para que no inflen a nadie.'],
      FUERZA,
      ['Simulación', 'Juega el partido 20 000 veces con el ritmo y la eficiencia de los dos (con prórroga si empatan) y saca la probabilidad de ganar y el marcador proyectado.'],
      ['Opinión', 'Desde el 5-dic la probabilidad final es la de Pinnacle y el motor queda como opinión. Desde el 13-dic los picks de NCAAB están en prueba: en vivo no mostraron ventaja.']],
      n: 'Con pocos juegos el motor se equivoca más que el mercado: diferencias grandes al inicio de la temporada no son valor.' },
    NHL: { t: 'Cómo trabaja el motor de la NHL', p: [
      ['Tiros y goles', 'Con esta temporada y la anterior mide cuántos tiros a puerta genera y permite cada equipo, y cuántos goles, ajustado por rival (los juegos recientes pesan más).'],
      ['Porteros', 'Toma el portero probable de cada equipo (el que más juegos empezó últimamente; en el segundo de dos días seguidos, el suplente) y su % de atajadas, ajustado a la media de la liga. Goles esperados = tiros esperados x (1 − atajadas del portero rival).'],
      FUERZA,
      ['Simulación', 'Juega el partido 20 000 veces: tiempo regular y, si empatan, prórroga 3 contra 3 y shootout. De ahí salen la probabilidad de ganar, de la prórroga, de ganar por 2 o más (−1.5) y los marcadores más repetidos.'],
      ['Precio', 'El pick lo decide el valor contra Pinnacle sin margen (3 a 15 %). Los totales no se comparan: las casas europeas los dan a 60 minutos y Pinnacle cuenta la prórroga.'],
      ['En prueba', 'Con tiros y porteros el motor mejoró en el backtest 2016-2023 (log-loss de 0,671 a 0,667), pero el cierre sigue un poco mejor (0,662): decide el precio y el motor se mide aparte hasta demostrar que suma.']] },
    NFL: { t: 'Cómo trabaja el motor de la NFL', p: [
      ['EPA', 'Con cada jugada de nflverse mide cuántos puntos esperados gana o pierde cada ataque y cada defensa por jugada, ajustado por rival, sin los minutos de la basura.'],
      ['Puntos', 'Suma los puntos a favor y en contra ajustados por rival y la ventaja de local.'],
      ['Mariscal', 'Mide a cada QB por EPA por jugada de pase (los que tienen poco historial parten como suplentes). Si el titular del juego es mejor o peor que quien venía lanzando, ajusta el margen.'],
      FUERZA,
      ['Simulación', 'El margen y el total salen de miles de juegos reales con un margen esperado parecido, así respeta los números clave (3, 7, 10).'],
      ['En prueba', 'En el backtest 2014-2026 su error medio fue 10,28 puntos (10,33 sin el ajuste del mariscal) contra 9,92 del cierre: decide el precio y el motor se mide aparte.']],
      n: 'El titular sale del calendario de nflverse; lesiones del resto del equipo todavía no entran.' },
    NCAAF: { t: 'Cómo trabaja el motor de la NCAAF', p: [
      ['Puntos', 'Con todos los marcadores de la temporada (y la anterior como punto de partida) calcula cuánto anota y cuánto permite cada equipo, ajustado por la fuerza de cada rival y la ventaja de local.'],
      ['Elo', 'Lo combina con el Elo de CFBD de cada equipo antes del juego. Juntos fallan el margen por 15,95 puntos de media (2023-2026), parecido al cierre de las casas.'],
      FUERZA,
      ['Simulación', 'Juega el partido 200.000 veces con ese margen y ese total para sacar ganador, hándicap y total.'],
      ['Precio', 'El pick lo decide el valor contra el precio justo de Pinnacle (3 a 15 %); el motor no se exige.']],
      n: 'Sábado es la jornada grande: los juegos salen desde el jueves. El motor no sabe de lesiones.' },
    MLB: { t: 'Cómo trabaja el motor de MLB', p: [
      ['Statcast', 'Baja cada lanzamiento de la temporada: velocidad de bate, ángulo y velocidad de salida, giro de la bola. Con eso mide la calidad real del contacto (xwOBA), la tendencia al jonrón y al ponche de cada bateador y lanzador.'],
      ['Duelos', 'Cruza cada bateador con cada lanzador con un Log5 jerárquico (liga, equipo, jugador) y ajusta por estadio y clima.'],
      ['Bullpen y salida del abridor', 'Estima en qué entrada sale el abridor y quién del bullpen entra, relevista por relevista.'],
      ['Simulación', 'Juega cada juego más de 10 000 veces y saca la probabilidad de ganar, del total de carreras y del run line.'],
      ['Filtros', 'Pick confiable solo con valor esperado positivo y confianza suficiente. El V3 quedó como motor principal; el PRO V5 y el V5 base quedan como referencia.']],
      n: 'En stand-by hasta la temporada 2027. Aquí queda el historial de 2026.' },
  };
  const pintarComoMotor = () => {
    const m = MOTOR[dep] || MOTOR.Todos;
    $('#motor-titulo').textContent = m.t;
    const ol = $('#motor-pasos');
    ol.replaceChildren();
    for (const [t, d] of m.p) {
      const li = el('li');
      li.append(el('b', '', t + '. '), document.createTextNode(d));
      ol.append(li);
    }
    $('#motor-nota').textContent = m.n || '';
    $('#motor-nota').hidden = !m.n;
  };

  const pintar = () => {
    document.body.dataset.dep = (FAMILIA[dep] || [dep])[0]; document.body.classList.toggle('dep-varias', !!FAMILIA[dep]);
    seguro(pintarFranja);
    seguro(pintarTablas);
    ajustarTabs();
    $('#hoy-bloque-picks').hidden = dep === 'MLB';
    $('#hoy-picks').hidden = SOLO_PRECIO.has(dep);
    $('#hoy-bloque-motor').hidden = dep === 'MLB';
    $('#hoy-pend').closest('.caja').hidden = SOLO_PRECIO.has(dep);
    $('#hoy-pend').closest('.caja').previousElementSibling.hidden = SOLO_PRECIO.has(dep);
    $('#motor').hidden = SOLO_PRECIO.has(dep);
    $('#explorar').hidden = SOLO_PRECIO.has(dep);
    seguro(pintarComoMotor);
    seguro(pintarBarraDep);
    if (!fDiaTocado) seguro(() => { fDia = diaAuto(); });
    const dia = seguro(pintarCabecera);
    seguro(pintarHoy, dia);
    for (const f of [pintarFutbol, pintarPrecios, pintarVigilanteHoy, pintarResultados, pintarHistorial, pintarAnalisis, pintarPicks, pintarRadar,
      pintarMotorHist, pintarLigas, pintarRendimiento, pintarMotor, pintarExplorar]) seguro(f);
    // una liga elegida que no existe en el deporte nuevo se suelta
    if (fLiga && !Object.values(CUENTAS).some((xs) => xs.some((x) => x.liga === fLiga))) {
      fLiga = '';
      for (const f of [pintarAnalisis, pintarPicks, pintarRadar, pintarPrecios]) seguro(f);
    }
    seguro(pintarCarteleraPrecio);
    seguro(pintarPortada);
    seguro(pintarFondoLiga);
    pintarFiltros();
  };

  document.querySelectorAll('.deportes button').forEach((b) => b.addEventListener('click', () => elegirDep(b.dataset.dep)));
  $('#res-dia').addEventListener('change', () => pintarResultados());
  $('#his-tipo').addEventListener('change', () => { hisTopeP = 50; hisTopeJ = 50; pintarHistorial(); });
  $('#his-mes').addEventListener('change', () => { hisTopeP = 50; hisTopeJ = 50; pintarHistorial(); });
  $('#his-mas-p').addEventListener('click', () => { hisTopeP += 50; pintarHistorial(); });
  $('#his-mas-j').addEventListener('click', () => { hisTopeJ += 50; pintarHistorial(); });
  $('#pre-mas').addEventListener('click', () => { preTope += 20; pintarPrecios(); });
  $('#lig-sel').addEventListener('change', () => pintarLigas());
  let ancho = window.innerWidth;
  window.addEventListener('resize', () => { if (D && window.innerWidth !== ancho) { ancho = window.innerWidth; pintarRendimiento(); } });


  // ---------------------------------------------------------------- Marcador en vivo (24-dic, Andrés)
  // ESPN (y statsapi.mlb.com para la LVBP), directo desde el teléfono: gratis, sin créditos. Se actualiza solo mientras la página
  // está a la vista: el marcador cada 15 s y las estadísticas de la tarjeta abierta cada 30 s.
  let VE = null;             // qué evento es cada juego (datos/vivo_enlaces.json)
  const VIVO = {};           // id -> { l, v, estado, corto, largo, fin, finT, ls, sit }
  const VDET = {};           // id -> { t, d } estadísticas ya bajadas
  const ESPN_H = ['https://site.api.espn.com/apis/site/v2/sports/', 'https://site.web.api.espn.com/apis/site/v2/sports/'];   // la misma información en dos direcciones
  let espnH = 0;
  const refVivo = (id) => {
    const r = VE && VE.juegos ? VE.juegos[id] : null;
    if (!r) return null;
    const inv = r[0] === '!', p = (inv ? r.slice(1) : r).split('/');
    return { inv, ev: p.pop(), ruta: p.join('/'), dep: p[0], liga: p[1] || '' };
  };
  const finalAH = (g) => (AH && AH.juegos ? AH.juegos.some((x) => x.id === g.id && x.res) : false);
  const enCurso = (g) => {
    if (!g || !refVivo(g.id) || finalAH(g)) return false;
    const t = Date.now() - new Date(g.inicio), v = VIVO[g.id];
    if (g.sin_hora && !(v && v.estado !== 'pre')) return false;   // sin hora conocida, manda el marcador
    return t > 0 && t < (v && v.estado === 'in' && Date.now() - v.t < 40 * 60e3 ? 9 : 6) * 3600e3 && !(v && v.fin && Date.now() - v.finT > 30 * 60e3);
  };
  const terminoG = (g) => !!g && !(g.sin_hora && !(VIVO[g.id] || {}).fin) && !!refVivo(g.id) && !enCurso(g) && (finalAH(g) || !!(VIVO[g.id] || {}).fin || Date.now() - new Date(g.inicio) > 6 * 3600e3);
  const juegosEnCurso = () => (JA && JA.juegos ? JA.juegos : []).filter(enCurso).sort((a, b) => new Date(a.inicio) - new Date(b.inicio));
  const ORD_P = ['', '1.er', '2.º', '3.er', '4.º', '5.º'];
  // el tiempo: [corto, largo] según el deporte
  const relojVivo = (s, r) => {
    const n = s.period || 0, c = s.displayClock || '', t = (s.type && s.type.name) || '';
    if (t === 'STATUS_HALFTIME') return ['Descanso', 'Descanso'];
    if (/DELAY|RAIN/.test(t)) return ['Demorado', 'Demorado'];
    if (r.dep === 'soccer') return [c || 'En juego', `${n > 2 ? 'Prórroga' : n === 2 ? '2.º tiempo' : '1.er tiempo'} · ${c}`];
    const cero = /^0?:?0?0(\.0)?$/.test(c.replace('0:00', '0')) || t === 'STATUS_END_PERIOD';
    const [reg, let_, nom] = r.dep === 'hockey' ? [3, 'P', 'periodo'] : r.liga === 'mens-college-basketball' ? [2, 'T', 'tiempo'] : [4, 'C', 'cuarto'];
    const x = n > reg ? `TE${n - reg > 1 ? n - reg : ''}` : `${let_}${n}`, y = n > reg ? 'Tiempo extra' : `${ORD_P[n] || n + '.º'} ${nom}`;
    return cero ? [`Fin ${x}`, `Fin del ${y}`] : [`${x} ${c}`, `${y} · ${c}`];
  };
  const fracJugada = (s, r) => {   // qué parte del juego va (baloncesto, sin tiempo extra)
    if (r.dep !== 'basketball' || !s.period) return null;
    const [n, m] = r.liga === 'mens-college-basketball' ? [2, 20] : [4, 12];
    return s.period > n ? null : ((s.period - 1) * m + m - (s.clock || 0) / 60) / (n * m);
  };
  const wpDe = (q, r, s) => {   // probabilidad de ganar ahora según ESPN: [local, visita]
    const p = (q.lastPlay || {}).probability;
    if (!p || p.homeWinPercentage == null || s.type.state !== 'in') return null;
    return r.inv ? [p.awayWinPercentage, p.homeWinPercentage] : [p.homeWinPercentage, p.awayWinPercentage];
  };
  // 26-dic (Andrés: «tiene rato buscando marcador»): una consulta colgada dejaba a todos sin marcador. Ahora cada una se corta a los 8 s,
  // cada juego se pinta por su cuenta y, si ESPN no responde, sale el respaldo que publica marcadores.py en el mismo sitio de la página.
  const pedir = (u, ms = 8000) => {
    const c = new AbortController(), t = setTimeout(() => c.abort(), ms);
    return fetch(u, { signal: c.signal, cache: /statsapi.*(feed\/live|gamePk=)/.test(u) ? 'no-store' : 'default' }).then((x) => { if (!x.ok) throw new Error(x.status); return x.json(); }).finally(() => clearTimeout(t));
  };
  // 26-dic: si una dirección de ESPN no responde se prueba la otra, y se sigue con la que respondió
  const pedirEspn = (p, ms = 6000) => { const h = espnH; return pedir(ESPN_H[h] + p, ms).catch(() => pedir(ESPN_H[1 - h] + p, ms).then((j) => { espnH = 1 - h; return j; })); };
  const F_ET = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York', year: 'numeric', month: '2-digit', day: '2-digit' });
  const LISTAS = {};   // «liga|día» -> { t, p }
  // varios juegos de una liga van en un solo pedido (un sábado eran decenas por minuto); el que no venga en la lista se pide solo
  const leerEnLista = (r, inicio) => {
    const d = F_ET.format(new Date(inicio)).replace(/\D/g, ''), k = `${r.ruta}|${d}`, y = LISTAS[k], gr = { 'college-football': '&groups=80', 'mens-college-basketball': '&groups=50' }[r.liga] || '';
    if (!y || Date.now() - y.t > 8e3) LISTAS[k] = { t: Date.now(), p: pedirEspn(`${r.ruta}/scoreboard?dates=${d}&limit=300${gr}`) };
    return LISTAS[k].p.then((j) => {
      const e = (j.events || []).find((q) => String(q.id) === String(r.ev)), x = e ? deMarcador(r, { competitions: e.competitions, status: e.status }) : null;
      return x && !x.susp ? x : leerMarcador(r);
    });
  };
  const leerMarcador = (r) => (r.ruta === 'mlb' ? pedir(`https://statsapi.mlb.com/api/v1/schedule?gamePk=${r.ev}&hydrate=linescore`) : pedirEspn(`${r.ruta}/scoreboard/${r.ev}`)).then((j) => {
    const x = deMarcador(r, j);
    // a ratos ESPN sigue diciendo «suspendido» de un juego que ya se reanudó (26-dic): manda el resumen del juego
    return x.susp && r.ruta !== 'mlb' ? pedirEspn(`${r.ruta}/summary?event=${r.ev}`, 15000).then((q) => deMarcador(r, q.header)).catch(() => x) : x;
  });
  // por dónde va el juego (periodo × 1000 + minutos del periodo): ESPN contesta a ratos con lo de hace 45 minutos (27-dic: Arezzo pasó del
  // 50' y 1-1 al 38' y 0-0). Un marcador no retrocede: decide el resumen del juego y, si tampoco avanza, se queda el que había (hasta 15 min)
  const avance = (s) => {
    const t = s.type || {}, c = String(s.displayClock || ''), nom = t.name || '', n = (s.period || (nom === 'STATUS_SECOND_HALF' ? 2 : 1)) * 1000;
    if (t.state !== 'in') return t.state === 'post' ? 1e6 : -1;
    if (/HALFTIME|END/.test(nom)) return n + 200;
    if (!c || c.includes("'")) return n + (c.match(/\d+/g) || []).slice(0, 2).reduce((a, b) => a + +b, 0);
    const m = c.match(/(\d+):(\d+)/);
    return n + 60 - (m ? +m[1] + m[2] / 60 : (parseFloat(c) || 0) / 60);
  };
  const atras = (a, x) => !!a && a.estado === 'in' && a.av != null && x.av < a.av - 3;
  const sinAtras = (id, r, x) => {
    const a = VIVO[id];
    if (!atras(a, x)) return x;
    return pedirEspn(`${r.ruta}/summary?event=${r.ev}`, 15000).then((q) => deMarcador(r, q.header)).catch(() => x)
      .then((y) => { if (atras(a, y) && Date.now() - a.t < 15 * 60e3) throw new Error('respuesta vieja'); return y; });
  };
  // un juego pospuesto vuelve con dos fechas y la vieja («Postponed») viene primero: vale la última que no se pospuso (27-dic, Caribes–Bravos)
  const juegoMLB = (j) => { const xs = j.dates.flatMap((d) => d.games || []); return xs.filter((g) => !/postpon/i.test((g.status || {}).detailedState || '')).pop() || xs.pop(); };
  const deMarcador = (r, j) => {
    if (r.ruta === 'mlb') {
      const g = juegoMLB(j), q = g.linescore || {}, e = /^(Warmup|Pre-Game|Delayed Start)/.test(g.status.detailedState || '') ? 'Preview' : g.status.abstractGameState, t = q.teams || {};
      const n = q.currentInning, me = q.inningState === 'Middle' || q.inningState === 'End', alta = q.isTopInning;
      const o = { estado: e === 'Final' ? 'post' : e === 'Live' ? 'in' : 'pre', susp: e === 'Final' && /postpon|suspend|cancel/i.test(g.status.detailedState || ''), l: +g.teams.home.score || 0, v: +g.teams.away.score || 0,
        corto: n ? `${me ? 'Fin' : alta ? '▲' : '▼'} ${n}` : 'En juego', largo: n ? `${me ? 'Entre innings' : alta ? 'Alta' : 'Baja'} del ${n}.º` : 'En juego',
        ls: (q.innings || []).map((i) => [i.home.runs, i.away.runs]), sit: e === 'Live' && q.outs != null && !me ? `${q.outs} out${q.outs === 1 ? '' : 's'}` : '' };   // los outs, en letras, para las listas
      if (g.venue) o.pq = g.venue.name;
      if (e === 'Live' && !o.susp) { o.jd = deJugada(r, q); if (o.jd && !me) o.mini = { bas: o.jd.bas, o: o.jd.o }; }
      if (t.home) o.est = [['Hits', t.home.hits, t.away.hits], ['Errores', t.home.errors, t.away.errors], ['Dejados en base', t.home.leftOnBase, t.away.leftOnBase]];
      return o;
    }
      const c = j.competitions[0], s = c.status || j.status, cs = c.competitors || [];
      let [L, V] = ['home', 'away'].map((k) => cs.find((x) => x.homeAway === k));
      if (r.inv) [L, V] = [V, L];
      const n = Math.max((L.linescores || []).length, (V.linescores || []).length);
      const [corto, largo] = relojVivo(s, r);
      const q = c.situation || {}, bal = q.possession ? (String(L.id) === String(q.possession) ? 'l' : String(V.id) === String(q.possession) ? 'v' : '') : '';
      return { estado: s.type.state, susp: s.type.state === 'post' && !s.type.completed, l: +L.score || 0, v: +V.score || 0, corto, largo, bal, down: q.down > 0 ? [q.down, q.distance] : null, roja: !!q.isRedZone, frac: fracJugada(s, r), gol: /goal/i.test(q.shortDownDistanceText || ''), wp: wpDe(q, r, s),
        ls: Array.from({ length: n }, (_, i) => [L, V].map((x) => ((x.linescores || [])[i] || {}).value)), idL: String(L.id), av: avance(s), pro: /^soccer/.test(r.ruta) && /AET|PEN/.test((s.type || {}).name || '') };
  };
  let MV = null, mvT = 0, mvP = Promise.resolve();    // datos/marcadores.json
  const anotarVivo = (id, x, t) => {
    const a = VIVO[id];
    x.t = t || Date.now(); x.fin = x.estado === 'post';
    if (x.fin) { x.corto = x.susp ? 'Suspendido' : 'Final'; x.finT = a && a.fin && !a.susp === !x.susp ? a.finT : x.t; }
    VIVO[id] = x;
  };
  const usarRespaldo = (id) => {   // solo si es más nuevo que lo que hay; uno en juego de hace más de 40 min ya no dice nada
    const r = refVivo(id), m = r && MV && MV.juegos ? MV.juegos[`${r.ruta}/${r.ev}`] : null, v = VIVO[id];
    if (!m || (v && v.t >= m.t * 1000)) return false;
    let x; try { x = deMarcador(r, m.j); } catch (e) { return false; }
    if (x.estado === 'pre' || atras(v, x) || (x.estado === 'in' && Date.now() - m.t * 1000 > 40 * 60e3)) return false;
    if (x.estado === 'in') { const h = hhmm(new Date(m.t * 1000).toISOString()); x.resp = h; }   // la hora se dice solo dentro del juego
    anotarVivo(id, x, m.t * 1000);
    return true;
  };
  const traerRespaldo = () => {
    if (Date.now() - mvT < 60e3) return mvP;
    mvT = Date.now();
    mvP = pedir(`datos/marcadores.json?t=${Math.floor(mvT / 60e3)}`).then((d) => { MV = d; }).catch(() => {});
    return mvP;
  };
  // cómo va una apuesta con el marcador de ahora: > 0 va ganando, < 0 va perdiendo
  const vaApuesta = (m, x) => {
    const d = x.l - x.v;
    if (!m || x.susp) return null;
    if (m.m === 'ml' || m.m === '1x2') return m.lado === 'l' ? d : m.lado === 'v' ? -d : d === 0 ? 1 : -1;
    if (m.m === 'tt') return ((m.eq === 'l' ? x.l : x.v) - m.linea) * (m.lado === 'o' ? 1 : -1);
    if (m.m === 'ambos') return (x.l > 0 && x.v > 0) === (m.lado === 'si') ? 1 : -1;
    if (m.m === 'dnb') return m.lado === 'l' ? d : -d;
    if (m.m === 'dc') return { le: d >= 0, ev: d <= 0, lv: d !== 0 }[m.lado] ? 1 : -1;
    if (m.m === 'hcp' && m.linea != null) return (d + m.linea) * (m.lado === 'l' ? 1 : -1);
    if (m.m === 'tot' && m.linea != null) return (x.l + x.v - m.linea) * (m.lado === 'o' ? 1 : -1);
    return null;
  };
  const picksCentro = (id) => (PD && PD.hist ? Object.values(PD.hist) : []).filter((h) => h.juego === id && h.estado !== 'retirado' && CAT_FUERTE.has(catDe(h)) && jugableTB(h.casa, h.tb, h.en_tb));
  const picksDe = (id) => {   // los del Centro y los que él puso, sin repetir
    const n = (h) => `${h.meta && h.meta.m === '1x2' ? 'ml' : (h.meta || {}).m}|${(h.meta || {}).lado}|${(h.meta || {}).linea ?? ''}`, c = picksCentro(id), ya = new Set(c.map(n));
    return [...c, ...CAMP.mias.filter((h) => h.juego === id && !ya.has(n(h)))];
  };
  const NOM2 = /(Trail Blazers|Blue Jackets|Maple Leafs|Golden Knights|Red Wings|Red Sox|White Sox)$/;
  const nomCorto = (g, n) => {
    const a = apodo(g, n);
    if (a !== n) return a;
    if (['NBA', 'NFL', 'NHL'].includes(g.deporte)) return (n.match(NOM2) || [])[1] || n.split(' ').pop();
    if (esBei(g.deporte)) return /La Guaira/.test(n) ? 'La Guaira' : n.split(' ')[0];
    if (['NCAAF', 'NCAAB'].includes(g.deporte)) return n.split(' ').slice(0, -1).join(' ').replace(/ (Green|Tar|Fighting|Thundering|Golden|Black|Blue|Red|Nittany|Crimson|Yellow|Horned|Scarlet|Sun|Demon|Mean|Big|Rainbow|Screaming|Purple|Runnin'|Ragin'|Running|Flying)$/, (m) => (/Bowling/.test(n) ? m : '')) || n;
    return n;
  };
  const lineaPick = (h, x) => {
    const va = vaApuesta(h.meta, x), tot = h.meta && ['tot', 'tt'].includes(h.meta.m), amb = h.meta && h.meta.m === 'ambos';
    const t = va == null || x.estado === 'pre' ? '' : x.fin ? (va > 0 ? 'ganó' : va < 0 ? 'perdió' : 'nulo') : tot ? `van ${h.meta.m === 'tt' ? (h.meta.eq === 'l' ? x.l : x.v) : x.l + x.v}` : amb ? `${x.l}-${x.v}` : va > 0 ? 'va ganando' : va < 0 ? 'va perdiendo' : 'empatado';
    const p = el('span', 'viv-pick' + ((tot || amb) && !x.fin ? '' : va > 0 ? ' pos' : va < 0 ? ' neg' : ''));
    let ap = h.apuesta;
    for (const n of [h.local, h.visita]) if (ap.startsWith(n)) ap = nomCorto(h, n) + ap.slice(n.length);
    p.append(el('b', '', ap.replace(/^Over /, 'Más de ').replace(/^Under |^Baja (?=\d)/, 'Menos de ').replace(/^Alta (?=\d)/, 'Más de ')), document.createTextNode(t ? ` · ${t}` : ''));
    return p;
  };
  // la franja de arriba: los juegos en curso, en cualquier pestaña; al tocar uno se abre su análisis
  const pintarFranja = () => {
    const c = $('#vivo');
    if (!c) return;
    const xs = juegosEnCurso().filter((g) => enDep(g.deporte) && pasaLiga(g.liga) && VIVO[g.id] && VIVO[g.id].estado !== 'pre');
    c.hidden = !xs.length || tabActual === 'radar' || (fDia === 'vivo' && tabActual === 'analisis');   // en «En vivo» ya está la lista; Radar es lo que falta por jugarse
    const cx = (c.querySelector('.viv-fila') || {}).scrollLeft || 0;
    c.replaceChildren();
    if (!xs.length) return;
    const n = xs.filter((g) => !VIVO[g.id].fin).length;
    const t = el('h2', 'viv-tit'); t.append(el('i', 'viv-punto' + (n ? '' : ' no')), document.createTextNode(n ? 'En vivo' : 'Recién terminados')); c.append(t);
    const f = el('div', 'viv-fila');
    xs.sort((a, b) => !!VIVO[a.id].fin - !!VIVO[b.id].fin || !!picksDe(b.id).length - !!picksDe(a.id).length);
    for (const g of xs) {
      const x = VIVO[g.id], b = el('button', 'viv-j' + (x.fin ? ' fin' : x.resp ? ' resp' : '')); b.type = 'button';
      const [cl, cv] = coloresDe(g); b.style.setProperty('--cl', cl); b.style.setProperty('--cv', cv);
      const h = el('span', 'viv-h'); { const m = marcaLiga(g.liga); if (m.tagName === 'IMG') m.loading = 'eager'; h.append(m); } if (x.mini && !x.fin && !x.resp) h.append(miniBases(x.mini)); h.append(el('b', '', x.corto)); b.append(h);
      for (const [k, nom] of [['l', g.local], ['v', g.visita]]) {
        const w = el('span', 'viv-eq' + (x.fin && x[k] < x[k === 'l' ? 'v' : 'l'] ? ' menos' : '')), e = escudoEq(nom); if (e) w.append(e);
        w.append(el('span', 'viv-n', nomCorto(g, nom)));
        if (x.bal === k && !x.fin) w.append(el('i', 'viv-bal', '●'));
        w.append(el('b', '', String(x[k]))); b.append(w);
      }
      for (const p of picksDe(g.id).slice(0, 2)) b.append(lineaPick(p, x));
      b.addEventListener('click', () => abrirJuego(g.id));
      f.append(b);
    }
    c.append(f);
    f.scrollLeft = cx;
  };
  // el marcador en la fila del juego y en el cartel de su tarjeta
  const deHistorial = (id) => { const f = finalDe(id); return f ? { l: f.res[0], v: f.res[1], estado: 'post', fin: true, corto: 'Final' } : null; };
  const ponVivo = (raiz) => {
    const x = VIVO[raiz.dataset.id || raiz.dataset.viv] || deHistorial(raiz.dataset.id || raiz.dataset.viv);
    if (x && x.estado === 'pre' && raiz.classList.contains('an-juego')) {   // pasó su hora y la liga no lo ha arrancado (27-dic, segundo juego de Caribes–Bravos)
      const q = [...raiz.firstElementChild.querySelectorAll('.an-chip')].find((c) => /^(Ya empezó|Suspendido)/.test(c.textContent)); if (q) { q.textContent = 'Por empezar'; for (const m of raiz.firstElementChild.querySelectorAll('.an-marc')) m.remove(); }
    }
    if (!x || x.estado === 'pre') return;
    if (raiz.dataset.foto) {   // «Ayer»: si ya dice el final no hay nada que poner; si acaba de terminar, el día se vuelve a armar con su «se dio»
      if (raiz.classList.contains('an-juego') && [...raiz.firstElementChild.querySelectorAll('.an-chip')].some((q) => /^Final/.test(q.textContent))) return;
      if (x.fin && !x.susp && !document.querySelector('#an-juegos .an-juego[open]')) { clearTimeout(ponVivo.t); ponVivo.t = setTimeout(() => { if (fDia === 'ayer') seguro(pintarAnalisis); }, 300); return; }
    }
    if (raiz.classList.contains('an-juego')) {
      const s = raiz.firstElementChild, eqs = s.querySelectorAll('.an-equipos > span');
      raiz.classList.toggle('envivo', !x.fin);
      if (x.fin) for (const b of raiz.querySelectorAll('.an-camp:not(.ia-b)')) b.remove();   // ya terminó: no hay qué avisar
      [x.l, x.v].forEach((n, i) => {
        if (!eqs[i]) return;
        let m = eqs[i].querySelector('.an-marc');
        if (!m) { eqs[i].querySelectorAll('.an-racha').forEach((r) => r.remove()); m = el('b', 'an-marc'); const p = eqs[i].querySelector('.an-p'); if (p) p.before(m); else eqs[i].append(m); }
        m.textContent = n;
      });
      let ch = s.querySelector('.an-chip-viv');
      if (!ch) {
        const v = [...s.querySelectorAll('.an-chip')].find((q) => /^(Ya empezó|Por empezar)/.test(q.textContent));
        if (!v && x.fin && [...s.querySelectorAll('.an-chip')].some((q) => /^Final/.test(q.textContent))) return;   // ya dice el final
        ch = el('span', 'an-chip an-chip-viv'); if (v) { ch.title = v.textContent; v.replaceWith(ch); } else s.append(ch);
      }
      ch.textContent = x.corto; ch.classList.toggle('fin', !!x.fin || !!x.resp);
      if (x.mini && !x.fin && !x.resp) ch.append(miniBases(x.mini));
    } else {
      const h = raiz.querySelector('.cartel-c > b'); if (h) { h.textContent = x.corto; h.classList.toggle('viv-r', !x.fin && !x.resp); const v = raiz.querySelector('.cartel-c > .mb'); if (v) v.remove(); if (x.mini && !x.fin && !x.resp) h.after(miniBases(x.mini)); }
      const ps = raiz.querySelectorAll('.cartel-p > div');
      [x.l, x.v].forEach((n, i) => { if (!ps[i]) return; let b = ps[i].querySelector('b'); if (!b) { b = el('b', ''); ps[i].prepend(b); } b.textContent = n; });
    }
  };

  // <campos en vivo> ------------------------------------------------- 27-dic (Andrés: «algo alusivo al estadio home club» y «lo mismo con NBA»)
  // Este bloque lo usa también el reloj: reloj.py lo copia de aquí. Solo arma dibujos y textos; no toca la página.
  // Medidas (izquierda, centro, derecha, en pies): Valencia, Maracay y Porlamar las publica la liga; las demás, Wikipedia. El paisaje es el de cada ciudad.
  const PARQUES = {
    'Estadio Jose Bernardo Perez': ['Estadio José Bernardo Pérez', 'Valencia', 347, 385, 347, 'cerros'], 'Estadio Jose Perez Colmenares': ['Estadio José Pérez Colmenares', 'Maracay', 348, 395, 348, 'pittier'],
    'Estadio Nueva Esparta': ['Estadio Nueva Esparta', 'Porlamar', 330, 406, 330, 'isla'], 'Estadio Universitario': ['Estadio Universitario', 'Caracas', 347, 385, 347, 'avila'],
    'Monumental Simon Bolivar': ['Monumental Simón Bolívar', 'Caracas', 341, 405, 330, 'avila'], 'Estadio Alfonso Carrasquel': ['Estadio Alfonso «Chico» Carrasquel', 'Puerto La Cruz', 325, 400, 325, 'mar'],
    'Estadio Luis Aparicio': ['Estadio Luis Aparicio El Grande', 'Maracaibo', 325, 365, 325, 'puente'], 'Estadio Antonio Herrera Gutierrez': ['Estadio Antonio Herrera Gutiérrez', 'Barquisimeto', 328, 407, 336, 'ocaso'],
    // LIDOM y LMP (1-ene): las medidas que publica MLB y, donde faltan, Wikipedia o Baseball-Reference; null: nadie las publica, no se escriben
    'Estadio Quisqueya Juan Marichal': ['Estadio Quisqueya Juan Marichal', 'Santo Domingo', 335, 411, 335, 'caribe'], 'Estadio Cibao': ['Estadio Cibao', 'Santiago', 335, 385, 335, 'monumento'],
    'Estadio Tetelo Vargas': ['Estadio Tetelo Vargas', 'San Pedro de Macorís', 330, 385, 330, 'caribe'], 'Estadio Francisco Micheli': ['Estadio Francisco Micheli', 'La Romana', 330, 390, 330, 'caribe'],
    'Estadio Julian Javier': ['Estadio Julián Javier', 'San Francisco de Macorís', 330, 385, 330, 'cerros'], 'Estadio Nido de los Aguilas': ['El Nido de los Águilas', 'Mexicali', 330, 400, 330, 'desierto'],
    'Estadio Panamericano de los Charros': ['Estadio Panamericano', 'Zapopan', 330, 415, 325, 'agave'], 'Coloso del Pacifico': ['Coloso del Pacífico', 'Tepic', 325, 400, 325, 'agave'],
    'Chevron Park': ['Chevron Park', 'Los Mochis', null, null, null, 'siembra'], 'Estadio Manuel Ciclon Echeverria': ['Estadio Manuel «Ciclón» Echeverría', 'Navojoa', 328, 400, 328, 'desierto'],
    'Estadio Fernando Valenzuela': ['Estadio Fernando Valenzuela', 'Hermosillo', 325, 400, 325, 'desierto'], 'Estadio Juan Ley Fong': ['Estadio Juan Ley Fong', 'Culiacán', 322, 410, 322, 'siembra'],
    'Estadio Teodoro Mariscal': ['Estadio Teodoro Mariscal', 'Mazatlán', 325, 400, 325, 'faro'], 'Estadio de los Yaquis': ['Estadio de los Yaquis', 'Ciudad Obregón', 325, 400, 325, 'desierto'],
    'Kuroda Park': ['Kuroda Park', 'Guasave', null, null, null, 'siembra'],
  };
  const CIELOS = { avila: ['#0a1630', '#27466b'], cerros: ['#0b1430', '#33406e'], pittier: ['#08182a', '#2a5360'], isla: ['#0c1a3a', '#c2698a'], mar: ['#071a33', '#2c6f8f'], puente: ['#0d1230', '#5b4a86'], ocaso: ['#3a1747', '#f08a3c'], caribe: ['#062338', '#2f93a3'], monumento: ['#101a44', '#7a5a9a'], desierto: ['#2c1440', '#ee7b46'], faro: ['#0a1f44', '#d98a6a'], agave: ['#1b1546', '#a8588a'], siembra: ['#0e2038', '#c99a52'] };
  const PAISAJES = {
    avila: '<path fill="#1f4a50" d="M0 66V44Q34 26 70 31T138 17Q176 7 214 19T288 25T360 41V66Z"/><path fill="#163639" d="M0 66V54Q50 40 96 47T190 37T284 43T360 53V66Z"/><path fill="#ffe9a8" d="M175 7h3v5h-3z"/><path fill="#0c1622" d="M2 66v-8h11v8zM16 66v-14h7v14zM26 66v-9h7v9zM39 66v-9h7v9zM47 66v-14h7v14zM60 66v-15h7v15zM73 66v-11h9v11zM88 66v-15h7v15zM98 66v-11h14v11zM113 66v-15h7v15zM126 66v-10h14v10zM143 66v-11h9v11zM158 66v-14h7v14zM168 66v-7h14v7zM188 66v-6h7v6zM201 66v-6h11v6zM215 66v-9h7v9zM225 66v-7h14v7zM242 66v-12h9v12zM254 66v-9h14v9zM269 66v-6h9v6zM279 66v-12h9v12zM289 66v-13h7v13zM297 66v-16h14v16zM312 66v-8h14v8zM327 66v-15h7v15zM340 66v-7h7v7zM353 66v-11h11v11z"/><path fill="#ffd98a" d="M9 63h1.5v1.5h-1.5zM4 63h1.5v1.5h-1.5zM18 63h1.5v1.5h-1.5zM17 57h1.5v1.5h-1.5zM27 59h1.5v1.5h-1.5zM30 63h1.5v1.5h-1.5zM40 59h1.5v1.5h-1.5zM43 63h1.5v1.5h-1.5zM49 59h1.5v1.5h-1.5zM51 61h1.5v1.5h-1.5zM63 55h1.5v1.5h-1.5zM62 62h1.5v1.5h-1.5zM74 59h1.5v1.5h-1.5zM79 63h1.5v1.5h-1.5zM90 56h1.5v1.5h-1.5zM92 58h1.5v1.5h-1.5zM103 62h1.5v1.5h-1.5zM101 58h1.5v1.5h-1.5zM116 55h1.5v1.5h-1.5zM117 58h1.5v1.5h-1.5zM136 63h1.5v1.5h-1.5zM128 59h1.5v1.5h-1.5zM145 60h1.5v1.5h-1.5zM147 63h1.5v1.5h-1.5zM161 58h1.5v1.5h-1.5zM161 54h1.5v1.5h-1.5zM170 62h1.5v1.5h-1.5zM176 61h1.5v1.5h-1.5zM191 62h1.5v1.5h-1.5zM191 62h1.5v1.5h-1.5zM209 62h1.5v1.5h-1.5zM204 63h1.5v1.5h-1.5zM218 62h1.5v1.5h-1.5zM217 60h1.5v1.5h-1.5zM228 62h1.5v1.5h-1.5zM232 61h1.5v1.5h-1.5zM247 59h1.5v1.5h-1.5zM248 57h1.5v1.5h-1.5zM257 63h1.5v1.5h-1.5zM257 62h1.5v1.5h-1.5zM273 63h1.5v1.5h-1.5zM272 62h1.5v1.5h-1.5zM284 58h1.5v1.5h-1.5zM284 58h1.5v1.5h-1.5zM293 57h1.5v1.5h-1.5zM293 57h1.5v1.5h-1.5zM304 63h1.5v1.5h-1.5zM301 62h1.5v1.5h-1.5zM314 61h1.5v1.5h-1.5zM322 63h1.5v1.5h-1.5zM329 55h1.5v1.5h-1.5zM328 58h1.5v1.5h-1.5zM342 61h1.5v1.5h-1.5zM344 63h1.5v1.5h-1.5zM359 60h1.5v1.5h-1.5zM355 63h1.5v1.5h-1.5z"/>',
    cerros: '<path fill="#2a3d6b" d="M0 66V50Q44 30 92 43T180 34T268 42T360 32V66Z"/><path fill="#1a294d" d="M0 66V57Q60 47 130 55T250 50T360 56V66Z"/>',
    pittier: '<path fill="#1f5358" d="M0 66V40L38 22 66 34 104 13 142 32 186 17 226 35 262 19 302 33 334 21 360 34V66Z"/><path fill="#0f2b30" d="M0 66V54Q70 40 140 51T280 46T360 53V66Z"/>',
    isla: '<path fill="#4a3560" d="M52 58Q84 14 112 40 138 12 172 58Z"/><path fill="#2a5a7a" d="M0 56H360V68H0Z"/><path stroke="#0c1622" stroke-width="2.2" fill="none" d="M300 66Q304 46 297 32M330 66Q327 50 333 38"/><path fill="#0c1622" d="M297 32q-15-8-20 3 11-6 20-3-3-14-15-13 10 4 15 13 5-13 17-10-11 2-17 10 14-4 18 8-7-9-18-8ZM333 38q-12-6-16 3 9-5 16-3-2-11-12-10 8 3 12 10 4-10 13-8-8 2-13 8 11-3 14 6-5-7-14-6Z"/>',
    mar: '<circle cx="286" cy="22" r="9" fill="#fff3cf"/><path fill="#134463" d="M0 50H360V68H0Z"/><path fill="#0f3148" d="M18 51Q46 30 78 41T132 51ZM176 51Q204 38 230 44T272 51Z"/><path fill="#fff3cf" opacity=".5" d="M274 53h24v1.500h-24zM279 57h14v1.500h-14zM270 61h30v1.500h-30z"/>',
    puente: '<path fill="none" stroke="#e9e2ff" stroke-width="1.3" opacity=".75" d="M322 3 314 16 320 17 309 33"/><path fill="#33406f" d="M0 55H360V68H0Z"/><path stroke="#c9cfe6" stroke-width="2" d="M0 50H360"/><path stroke="#c9cfe6" stroke-width="2.4" fill="none" d="M56 60 62 30 68 60M118 60 124 30 130 60M180 60 186 30 192 60M242 60 248 30 254 60M304 60 310 30 316 60"/><path stroke="#c9cfe6" stroke-width=".8" fill="none" d="M62 31 40 50M62 31 84 50M124 31 102 50M124 31 146 50M186 31 164 50M186 31 208 50M248 31 226 50M248 31 270 50M310 31 288 50M310 31 332 50"/>',
    ocaso: '<circle cx="98" cy="46" r="17" fill="#ffd27a"/><path fill="#5a2347" d="M0 66V52Q60 42 120 49T250 44T360 50V66Z"/><path fill="#2c1230" d="M262 66 264.5 12 267 9 269.5 12 272 66Z"/><path fill="#3c1838" d="M0 66V60Q90 53 180 59T360 57V66Z"/>',
    caribe: '<circle cx="84" cy="20" r="8" fill="#fff3cf"/><path fill="#0e4a5e" d="M0 51H360V68H0Z"/><path fill="#fff3cf" opacity=".45" d="M73 54h22v1.500h-22zM77 58h14v1.500h-14zM68 62h32v1.500h-32z"/><path fill="#0a3344" d="M150 52q40-9 84-2t66 2Z"/><path stroke="#071a1f" stroke-width="2.3" fill="none" d="M22 67Q25 48 18 35"/><path fill="#071a1f" d="M18 35q-15-8-20 3 11-6 20-3-3-14-15-13 10 4 15 13 5-13 17-10-11 2-17 10 14-4 18 8-7-9-18-8Z"/><path stroke="#071a1f" stroke-width="2.3" fill="none" d="M300 67Q303 48 296 35"/><path fill="#071a1f" d="M296 35q-15-8-20 3 11-6 20-3-3-14-15-13 10 4 15 13 5-13 17-10-11 2-17 10 14-4 18 8-7-9-18-8Z"/><path stroke="#071a1f" stroke-width="2.3" fill="none" d="M336 67Q333 48 340 35"/><path fill="#071a1f" d="M340 35q-15-8-20 3 11-6 20-3-3-14-15-13 10 4 15 13 5-13 17-10-11 2-17 10 14-4 18 8-7-9-18-8Z"/>',
    monumento: '<path fill="#2c3a72" d="M0 66V46L52 30 96 42 150 22 214 40 268 26 322 42 360 34V66Z"/><path fill="#18224a" d="M0 66V56Q70 40 138 48T262 46T360 56V66Z"/><path fill="#f1ead8" d="M268 50h34v-4h-34zM272 46h26v-5h-26zM279 41h12V12h-12zM282 12h6V6h-6z"/><path fill="#c9bd9f" d="M287 12h4v29h-4z"/><path fill="#f1ead8" d="M284 6l1-5 1 5z"/>',
    desierto: '<circle cx="252" cy="44" r="15" fill="#ffd08a"/><path fill="#6b2f4a" d="M0 66V46H34L40 30H92L100 46H150V66ZM206 66V50H236L242 36H300L308 50H360V66Z"/><path fill="#3a1a35" d="M0 66V58Q80 50 170 57T360 55V66Z"/><path fill="none" stroke="#1c0f22" stroke-width="5" stroke-linecap="round" d="M66 67V30"/><path fill="none" stroke="#1c0f22" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round" d="M57 42v9h9M75 38v9h-9"/><path fill="none" stroke="#1c0f22" stroke-width="5" stroke-linecap="round" d="M176 67V40"/><path fill="none" stroke="#1c0f22" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round" d="M167 49v9h9M185 45v9h-9"/><path fill="none" stroke="#1c0f22" stroke-width="5" stroke-linecap="round" d="M322 67V26"/><path fill="none" stroke="#1c0f22" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round" d="M313 39v9h9M331 35v9h-9"/>',
    faro: '<path fill="#12385c" d="M0 50H360V68H0Z"/><path fill="#0d2340" d="M206 52Q222 26 256 18 288 24 306 52Z"/><path fill="#fff" d="M252 18V8h8v10z"/><path fill="#ffd23f" d="M253 4h6v4h-6z"/><path fill="#ffe9a8" opacity=".35" d="M253 6 150 0V16ZM259 6 360 0V16Z"/><path fill="#0d2340" d="M34 52q16-15 36-13t32 13ZM112 52q10-8 22-7t18 7Z"/><path fill="#ffd9a0" opacity=".5" d="M20 56h40v1.500h-40zM120 60h50v1.500h-50zM320 57h30v1.500h-30z"/>',
    agave: '<path fill="#4a3472" d="M0 66V52L74 46 124 22 138 21 192 46 360 52V66Z"/><path fill="#d8cdea" d="M118 25 124 22 138 21 146 25 138 28 132 25 126 29Z"/><path fill="#2a2052" d="M0 66V58Q90 48 190 55T360 53V66Z"/><path fill="#16202f" d="M28 67l-15-13 11 8-9-17 9 14-1-20 5 19 5-19-1 20 9-14-9 17 11-8Z"/><path fill="#16202f" d="M82 67l-15-13 11 8-9-17 9 14-1-20 5 19 5-19-1 20 9-14-9 17 11-8Z"/><path fill="#16202f" d="M214 67l-15-13 11 8-9-17 9 14-1-20 5 19 5-19-1 20 9-14-9 17 11-8Z"/><path fill="#16202f" d="M262 67l-15-13 11 8-9-17 9 14-1-20 5 19 5-19-1 20 9-14-9 17 11-8Z"/><path fill="#16202f" d="M330 67l-15-13 11 8-9-17 9 14-1-20 5 19 5-19-1 20 9-14-9 17 11-8Z"/>',
    siembra: '<circle cx="92" cy="45" r="13" fill="#ffe0a0"/><path fill="#274a3c" d="M0 66V52Q60 44 130 50T262 44T360 51V66Z"/><path fill="#16382b" d="M0 56H360V68H0Z"/><path stroke="#3f7a4e" stroke-width="1.5" d="M180 55 20 68M180 55 70 68M180 55 120 68M180 55 165 68M180 55 200 68M180 55 245 68M180 55 295 68M180 55 345 68"/><path fill="#0e2a20" d="M286 56V38h10v18zM299 56V32h10v24zM312 56V38h10v18zM284 38q7-7 14 0zM297 32q7-7 14 0zM310 38q7-7 14 0z"/>',
  };
  // de pies en el terreno (el plato es 0,0) a la pantalla, vistos desde atrás del plato
  const enP = (x, y) => { const k = 1 / (y + 200); return [180 + 300 * x * k, 15 + 38000 * k]; };
  const camino = (ps) => 'M' + ps.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join('L') + 'Z';
  const etiq = (t, x, y, a) => {   // el apellido en una etiqueta; a: hacia dónde crece
    const n = String(t).replace(/[<&]/g, ''), w = Math.min(n.length * 7 + 13, a === 'middle' ? 110 : 88), x0 = a === 'start' ? x : a === 'end' ? x - w : x - w / 2;
    return `<g class="quien"><rect x="${x0.toFixed(1)}" y="${y - 9}" width="${w}" height="18" rx="9" fill="#06090d" opacity=".86"/><text x="${(x0 + w / 2).toFixed(1)}" y="${y + 4.3}" text-anchor="middle" fill="#fff" font-size="12.5" font-weight="700"${n.length * 7 + 13 > w ? ` textLength="${w - 12}" lengthAdjust="spacingAndGlyphs"` : ''}>${n}</text></g>`;
  };
  let nCampo = 0;
  // bas: el apellido de quien está en 1.ª, 2.ª y 3.ª (o vacío); c: color del local; pq: nombre del parque; logo: escudo del local
  const dibujoEstadio = ({ bas, c, pq, logo, chico }) => {
    const q = PARQUES[pq] || ['', '', null, null, null, 'cerros'], es = q[5], [L, C, R] = q[2] ? q.slice(2, 5) : [330, 400, 330], id = 'ce' + ++nCampo, cerca = [], G = Math.PI / 180;
    for (let a = -45; a <= 45; a += 5) { const l = a < 0 ? L : R, r = l + (C - l) * Math.cos(2 * a * G); cerca.push([r * Math.sin(a * G), r * Math.cos(a * G)]); }
    const pie = cerca.map(([x, y]) => enP(x, y)), top = pie.map(([x, y]) => [x, y - 15]), seg = cerca.map(([x, y]) => enP(x * 0.955, y * 0.955)), casa = enP(0, -6);
    const arena = [enP(0, -14)]; for (let a = -180; a <= 180; a += 6) { const x = 95 * Math.sin(a * G), y = 60.5 + 95 * Math.cos(a * G); if (y > Math.abs(x) - 7) arena.push(enP(x, y)); }
    const cuadro = [[0, 12], [52, 63.6], [0, 115], [-52, 63.6]].map(([x, y]) => enP(x, y)), B = [[63.6, 63.6], [0, 127.3], [-63.6, 63.6]].map(([x, y]) => enP(x, y)), P0 = enP(0, 0), M = enP(0, 60.5);
    const franjas = [160, 220, 280, 340].map((y) => camino([enP(-400, y), enP(-400, y + 30), enP(400, y + 30), enP(400, y)])).join('');
    const luz = (x, y) => `<path stroke="#8e98a8" stroke-width="1.6" d="M${x} ${y + 9}V72"/><rect x="${x - 9}" y="${y}" width="18" height="9" rx="1.5" fill="#fffbe6"/><ellipse cx="${x}" cy="${y + 5}" rx="26" ry="17" fill="url(#${id}l)"/>`;
    const [cs, ce, cd] = [top[1], top[9], top[17]], num = (t, p, dx) => `<text x="${(p[0] + dx).toFixed(1)}" y="${(p[1] + 11.4).toFixed(1)}" text-anchor="middle" fill="#fff" font-size="10.5" font-weight="800" stroke="#05070a" stroke-opacity=".55" stroke-width="2.4" paint-order="stroke">${t}</text>`;
    const Z = chico ? 1.4 : 1, base = (p, si) => { const [x, y] = p; return `${si ? `<ellipse cx="${x}" cy="${y}" rx="21" ry="12.5" fill="#ffb020" opacity=".32"/>` : ''}<path d="M${x} ${y - 7.5 * Z}l${12 * Z} ${7.5 * Z}-${12 * Z} ${7.5 * Z}-${12 * Z}-${7.5 * Z}Z" fill="${si ? '#ffb020' : '#0a0d12'}" fill-opacity="${si ? 1 : 0.55}" stroke="#fff" stroke-width="${si ? 2.2 : 1.7}"/>`; };
    return `<svg class="est" viewBox="${chico ? '24 0 312 222' : '0 0 360 226'}" role="img"><defs><linearGradient id="${id}s" x2="0" y2="1"><stop stop-color="${CIELOS[es][0]}"/><stop offset="1" stop-color="${CIELOS[es][1]}"/></linearGradient><radialGradient id="${id}l"><stop stop-color="#fff8d6" stop-opacity=".55"/><stop offset="1" stop-color="#fff8d6" stop-opacity="0"/></radialGradient>
      <pattern id="${id}g" width="9" height="7" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.3" fill="${c}"/><circle cx="6.5" cy="5.2" r="1.3" fill="#cfd5df" opacity=".55"/></pattern><clipPath id="${id}t"><path d="${camino([[0, 226], [0, 150], ...pie, [360, 150], [360, 226]])}"/></clipPath></defs>
      <rect width="360" height="72" fill="url(#${id}s)"/>${PAISAJES[es]}${luz(34, 20)}${luz(326, 20)}${luz(122, 12)}${luz(238, 12)}
      <path fill="#1a1f29" d="M0 226V70Q180 34 360 70V226Z"/><path fill="url(#${id}g)" opacity=".85" d="M0 150V74Q180 38 360 74V150Z"/>
      <path fill="#175235" d="M0 226V150L${pie[0].map((v) => v.toFixed(1)).join(' ')} ${pie.map((p) => p.map((v) => v.toFixed(1)).join(' ')).join('L')} 360 150V226Z"/>
      <g clip-path="url(#${id}t)"><path fill="#7a4b2a" d="${camino([...pie, ...seg.slice().reverse()])}"/><path fill="#1d6240" d="${franjas}"/></g>
      ${logo ? `<image href="${String(logo).replace(/"/g, '')}" x="162" y="${(ce[1] + 17).toFixed(1)}" width="36" height="22" preserveAspectRatio="none" opacity=".92" onerror="this.remove()"/>` : ''}
      <path fill="${c}" stroke="#ffd23f" stroke-width="1.4" d="${camino([...top, ...pie.slice().reverse()])}"/>${chico || !q[2] ? '' : num(L, cs, 5) + num(C, ce, 0) + num(R, cd, -5)}
      <path fill="#8a5531" d="${camino(arena)}"/><path fill="#1f6943" d="${camino(cuadro)}"/><ellipse cx="180" cy="${casa[1].toFixed(1)}" rx="25" ry="10.5" fill="#8a5531"/>
      <path fill="none" stroke="#fff" stroke-width="1.6" opacity=".85" d="M${pie[0].map((v) => v.toFixed(1)).join(' ')} ${P0.map((v) => v.toFixed(1)).join(' ')} ${pie[18].map((v) => v.toFixed(1)).join(' ')}"/><ellipse cx="${M[0]}" cy="${M[1].toFixed(1)}" rx="13" ry="5.5" fill="#9b6238"/><path stroke="#fff" stroke-width="2" d="M176.500 ${M[1].toFixed(1)}h7"/>
      ${B.map((p, i) => base(p, bas[i])).join('')}<path fill="#fff" d="M173 ${(P0[1] - 3).toFixed(1)}h14v5l-7 5-7-5Z"/>${chico ? '' : [['start', 15, 3], ['middle', 0, -18], ['end', -15, 3]].map(([an, dx, dy], i) => (bas[i] ? etiq(bas[i], B[i][0] + dx, B[i][1] + dy, an) : '')).join('')}</svg>`;
  };
  // ---- baloncesto
  const tiroBas = (p) => (p.shootingPlay || /shot|dunk|lay ?up/i.test((p.type || {}).text || '')) && !/free ?throw/i.test((p.type || {}).text || '') && !/^block/i.test((p.type || {}).text || '') && (p.coordinate || {}).x > -100;
  const jugadaBas = (p) => {   // la jugada, en español; '' si no vale la pena decirla
    const t = String((p.type || {}).text || '').replace(/\s+/g, ' '), x = p.text || '';
    if (/free ?throw/i.test(t)) return `${p.scoringPlay ? 'anota' : 'falla'} tiro libre`;
    if (/^block/i.test(t)) return 'pone un tapón';
    if (p.shootingPlay || /shot|dunk|lay ?up/i.test(t)) { const q = p.pointsAttempted === 3 || /three point/i.test(x) ? 'triple' : /dunk/i.test(t) ? 'clavada' : /lay ?up|finger roll/i.test(t) ? 'bandeja' : /hook/i.test(t) ? 'gancho' : /^tip/i.test(t) ? 'palmeo' : 'tiro de dos'; return / blocks /.test(x) ? `${q}, taponado` : `${p.scoringPlay ? 'anota' : 'falla'} ${q}`; }
    if (/rebound/i.test(t)) return /dead ?ball/i.test(t) ? '' : /offensive/i.test(t) ? 'rebote en ataque' : 'rebote';
    if (/offensive foul turnover|review|challenge/i.test(t)) return '';
    if (/steal/i.test(t)) return 'roba el balón';
    if (/turnover|travel|back court|goaltending/i.test(t)) return /defensive/i.test(t) ? '' : 'pierde el balón';
    if (/technical/i.test(t)) return 'falta técnica'; if (/flagrant/i.test(t)) return 'falta flagrante';
    if (/offensive (foul|charge)/i.test(t)) return 'falta en ataque'; if (/foul/i.test(t)) return 'falta';
    return /time ?out/i.test(t) && !/official|tv/i.test(t) ? 'pide tiempo' : '';
  };
  // del resumen de ESPN → tiros, quiénes están en cancha, faltas, racha y últimas jugadas
  const deCancha = (r, j) => {
    const cs = (((j.header || {}).competitions || [])[0] || {}).competitors || [], idL = String((cs.find((x) => x.homeAway === (r.inv ? 'away' : 'home')) || {}).id || ''), lado = (id) => (String(id) === idL ? 'l' : 'v');
    const pl = j.plays || [], N = {}, S = {}, F = { l: new Set(), v: new Set() }; if (!pl.length || !idL) return null;
    for (const t of (j.boxscore || {}).players || []) for (const s of (t.statistics || []).slice(0, 1)) {
      const L = s.labels || s.names || [], k = lado((t.team || {}).id);
      for (const a of s.athletes || []) { const v = (q) => (a.stats || [])[L.indexOf(q)]; N[a.athlete.id] = a.athlete.displayName; S[a.athlete.id] = [v('PTS') || '0', v('PF') || '0']; if (a.starter) F[k].add(String(a.athlete.id)); }
    }
    let cambios = 0, raros = 0;
    for (const p of pl) if (/^substitution$/i.test((p.type || {}).text || '') && (p.participants || []).length > 1) {
      const [i, o] = p.participants.map((q) => String((q.athlete || {}).id)), f = F[lado((p.team || {}).id)]; cambios++; if (!f.has(o) || f.has(i)) raros++; f.delete(o); f.add(i);
    }
    const per = Math.max(...pl.map((p) => (p.period || {}).number || 0)), quien = (p) => String((((p.participants || [])[0] || {}).athlete || {}).id || '');
    const o = { per, gym: ((j.gameInfo || {}).venue || {}).shortName || ((j.gameInfo || {}).venue || {}).fullName || '', uni: r.liga === 'mens-college-basketball',
      tiros: pl.filter(tiroBas).map((p) => ({ k: lado((p.team || {}).id), x: p.coordinate.x, y: p.coordinate.y, ok: !!p.scoringPlay, q: (p.period || {}).number, id: quien(p), n: N[quien(p)] || '', t: jugadaBas(p) })), F: {}, cinco: null, racha: null };
    if (cambios && raros <= 2 && F.l.size === 5 && F.v.size === 5) { o.cinco = {}; for (const k of 'lv') o.cinco[k] = [...F[k]].map((id) => ({ id, n: N[id] || '', p: S[id] ? +S[id][0] : 0, f: S[id] ? +S[id][1] : 0 })).sort((a, b) => b.p - a.p); }
    for (const c of cs) if (c.fouls) o.F[lado(c.id)] = { f: c.fouls.teamFoulsCurrent, bono: c.fouls.foulsToGive === 0, t: c.timeoutsRemaining, b: !!c.possession };
    { let k = '', n = 0; for (const p of pl.filter((q) => q.scoringPlay && q.scoreValue > 0).reverse()) { const q = lado((p.team || {}).id); if (!k) k = q; if (q !== k) break; n += p.scoreValue; } if (n >= 7) o.racha = [k, n]; }
    o.jug = pl.slice(-26).reverse().map((p) => ({ k: lado((p.team || {}).id), id: quien(p), n: N[quien(p)] || '', t: jugadaBas(p), c: (p.clock || {}).displayValue || '' })).filter((p) => p.t && (p.n || /tiempo/.test(p.t))).slice(0, 4);
    return o;
  };
  // la cancha del local vista desde arriba: el local ataca a la izquierda y el visitante a la derecha
  const dibujoCancha = (o, { cl, cv, nl, logo, fin, chico }) => {
    const s = 3.53, X0 = 14, Y0 = 13, W = 94 * s, H = 50 * s, id = 'cc' + ++nCampo, ar = 5.25 * s, cy = Y0 + H / 2, R3 = (o.uni ? 22.15 : 23.75) * s, esq = (o.uni ? 21.65 : 22) * s, dx = Math.sqrt(R3 * R3 - esq * esq), limpio = (t) => String(t || '').replace(/[<&]/g, '');
    const lado = (m) => { const x = (v) => (m ? X0 + W - v : X0 + v).toFixed(1), g = m ? 0 : 1; return `<rect x="${m ? X0 + W - 19 * s : X0}" y="${(cy - 8 * s).toFixed(1)}" width="${19 * s}" height="${16 * s}" fill="${cl}" fill-opacity=".82"/><path d="M${x(19 * s)} ${(cy - 6 * s).toFixed(1)}A${6 * s} ${6 * s} 0 0 ${g} ${x(19 * s)} ${(cy + 6 * s).toFixed(1)}M${x(0)} ${(cy - esq).toFixed(1)}H${x(ar + dx)}A${R3.toFixed(1)} ${R3.toFixed(1)} 0 0 ${g} ${x(ar + dx)} ${(cy + esq).toFixed(1)}H${x(0)}M${x(4 * s)} ${(cy - 3 * s).toFixed(1)}V${(cy + 3 * s).toFixed(1)}M${x(0)} ${(cy - 8 * s).toFixed(1)}H${x(19 * s)}V${(cy + 8 * s).toFixed(1)}H${x(0)}"/><circle cx="${x(ar)}" cy="${cy}" r="${0.95 * s}" stroke="#ff7a2f" stroke-width="1.8"/>`; };
    const xs = (fin ? o.tiros : o.tiros.filter((t) => t.q === o.per)), u = xs[xs.length - 1], pos = (t) => { const a = ar + Math.min(Math.max(t.y, -4.6), 40) * s; return t.k === 'l' ? [X0 + a, Y0 + t.x * s] : [X0 + W - a, Y0 + (50 - t.x) * s]; };
    const marca = (t) => { const [x, y] = pos(t).map((v) => +v.toFixed(1)), c = t.k === 'l' ? cl : cv, r = (fin ? 3.2 : 4.3) * (chico ? 1.45 : 1); return t.ok ? `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}" stroke="#fff" stroke-width="1.5"/>` : `<path d="M${x - r + 0.8} ${y - r + 0.8}l${2 * r - 1.6} ${2 * r - 1.6}m0-${(2 * r - 1.6).toFixed(1)}l-${(2 * r - 1.6).toFixed(1)} ${(2 * r - 1.6).toFixed(1)}" stroke="#15100a" stroke-width="3.4" stroke-linecap="round"/><path d="M${x - r + 0.8} ${y - r + 0.8}l${2 * r - 1.6} ${2 * r - 1.6}m0-${(2 * r - 1.6).toFixed(1)}l-${(2 * r - 1.6).toFixed(1)} ${(2 * r - 1.6).toFixed(1)}" stroke="#f3e9da" stroke-width="1.7" stroke-linecap="round"/>`; };
    let ult = ''; if (u && !fin) {   // el último, marcado
       const [x, y] = pos(u), arriba = y > cy; ult = `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="8.5" fill="none" stroke="#ffb020" stroke-width="2.4"/>` + (u.n && !chico ? etiq(apeAli(u.n), Math.min(Math.max(x, 60), 300), y + (arriba ? -20 : 20), 'middle') : ''); }
    return `<svg class="est" viewBox="${chico ? '6 5 348 193' : '0 0 360 212'}" role="img"><defs><pattern id="${id}" width="26" height="200" patternUnits="userSpaceOnUse"><rect width="26" height="200" fill="#a9773f"/><path fill="#9d6d38" d="M0 0h6.500v200H0zM13 0h6.500v200H13z"/><path stroke="#8a5e2e" stroke-width=".5" d="M6.500 0v200M13 0v200M19.500 0v200M0 60h6.500M13 120h6.500M6.500 160H13M19.500 30H26"/></pattern></defs>
      <rect width="360" height="212" rx="9" fill="${cl}"/><rect width="360" height="212" rx="9" fill="#05070a" opacity=".5"/><rect x="${X0}" y="${Y0}" width="${W}" height="${H}" fill="url(#${id})"/>
      ${chico ? '' : `<text x="180" y="204" text-anchor="middle" fill="#fff" font-size="11.5" font-weight="800" letter-spacing="1.2">${limpio(o.gym)}</text>${[[9.5, -90], [350.5, 90]].map(([x, a]) => `<text transform="translate(${x} ${cy}) rotate(${a})" text-anchor="middle" fill="#fff" opacity=".85" font-size="9" font-weight="800" letter-spacing="1.5">${limpio(nl)}</text>`).join('')}`}
      ${logo ? `<image href="${String(logo).replace(/"/g, '')}" x="112" y="${cy - 68}" width="136" height="136" opacity=".3" onerror="this.remove()"/>` : ''}
      <g fill="none" stroke="#fff" stroke-width="1.5" stroke-opacity=".9">${lado(0)}${lado(1)}<rect x="${X0}" y="${Y0}" width="${W}" height="${H}"/><path d="M180 ${Y0}v${H}"/><circle cx="180" cy="${cy}" r="${6 * s}"/></g>
      ${xs.map(marca).join('')}${ult}</svg>`;
  };
  // </campos en vivo>
  // NBA y universitario en vivo: la cancha del local con los tiros del cuarto, las faltas, quiénes están jugando y las últimas jugadas
  const PARQUE_DE = { Magallanes: 'Estadio Jose Bernardo Perez', Aragua: 'Estadio Jose Perez Colmenares', Margarita: 'Estadio Nueva Esparta', Guaira: 'Estadio Universitario', Caracas: 'Monumental Simon Bolivar', Anzoategui: 'Estadio Alfonso Carrasquel', Zulia: 'Estadio Luis Aparicio', Lara: 'Estadio Antonio Herrera Gutierrez',
    Licey: 'Estadio Quisqueya Juan Marichal', Escogido: 'Estadio Quisqueya Juan Marichal', Cibaenas: 'Estadio Cibao', Orientales: 'Estadio Tetelo Vargas', Este: 'Estadio Francisco Micheli', Cibao: 'Estadio Julian Javier',
    Mexicali: 'Estadio Nido de los Aguilas', Jalisco: 'Estadio Panamericano de los Charros', Nayarit: 'Coloso del Pacifico', Mochis: 'Chevron Park', Navojoa: 'Estadio Manuel Ciclon Echeverria', Hermosillo: 'Estadio Fernando Valenzuela', Culiacan: 'Estadio Juan Ley Fong', Mazatlan: 'Estadio Teodoro Mariscal', Obregon: 'Estadio de los Yaquis', Guasave: 'Kuroda Park' };   // por la última palabra: Tigres, Leones y Águilas hay en varias ligas
  const logoDe = (n) => (escudoEq(n) || {}).src || '';
  const bloqueCancha = (g, x, o) => {
    const c = el('div', 'dj bk'); if (!o) return c;
    const fin = x.fin && !x.susp, [cl, cv] = coloresDe(g), eq = (k) => g[k === 'l' ? 'local' : 'visita'], per = fin ? 'Todo el juego' : o.per > (o.uni ? 2 : 4) ? 'Tiempo extra' : `${o.per}.${o.uni ? 'ª mitad' : o.per === 1 || o.per === 3 ? 'er cuarto' : 'º cuarto'}`;
    const d = el('div', 'dj-d'); d.innerHTML = dibujoCancha(o, { cl, cv, nl: nomCorto(g, g.local), logo: logoDe(g.local), fin }); d.firstElementChild.setAttribute('aria-label', `Cancha de ${o.gym || nomCorto(g, g.local)} con los tiros: ${per}`); c.append(d);
    { const q = d.querySelector('.quien'), u = o.tiros[o.tiros.length - 1]; if (q && u) jf(q, g, u.k, u.n, u.id); }
    if (fin) return c;
    if (o.F.l && o.F.v && o.F.l.f != null) {
      const t = el('div', 'bk-f'), lado = (k) => { const w = el('span', 'dj-c f' + (o.F[k].bono ? ' o' : '')), n = o.F[k].f, e = escudoEq(eq(k)); if (e) { e.className = 'mini-esc'; w.append(e); } const q = el('span'); if (o.uni) q.append(el('b', '', String(n))); else for (let i = 0; i < 5; i++) q.append(el('i', i < n ? 'si' : '')); w.append(q); w.setAttribute('role', 'img'); w.setAttribute('aria-label', `${nomCorto(g, eq(k))}: ${n} faltas${o.F[k].bono ? ', el rival lanza libres' : ''}`); return w; };
      t.append(lado('l'), el('small', '', 'Faltas'), lado('v')); c.append(t);
    }
    if (o.racha) c.append(el('p', 'bk-r', `Racha de ${o.racha[1]}–0 para ${nomCorto(g, eq(o.racha[0]))}`));
    const u = o.jug[0]; if (u) c.append(ultimaJ(g, u.k, u.n || nomCorto(g, eq(u.k)), u.t, u.c, u.n && u.id));
    return c;
  };
  // una sola línea: qué acaba de pasar
  const ultimaJ = (g, k, n, t, cuando, id) => {
    const p = el('p', 'dj-l'), e = escudoEq(k === 'l' ? g.local : g.visita), w = el('span'); if (e) { e.className = 'mini-esc'; p.append(e); }
    w.append(id ? jf(el('b', '', n), g, k, n, id) : el('b', '', n), ` ${t}`); p.append(w); if (cuando) p.append(el('small', '', cuando)); return p;
  };
  const cincoCancha = (g, o) => {
    if (!o || !o.cinco) return null;
    const s = el('section', 'an-bloque'), w = el('div', 'bk-c'); s.append(el('h4', '', 'En cancha'), w);
    for (const k of 'lv') {
      const n = g[k === 'l' ? 'local' : 'visita'], ul = el('ul'), h = el('li', 'h'); h.append(conEscudo(n, nomCorto(g, n))); ul.append(h);
      for (const j of o.cinco[k]) { const li = el('li'); li.append(jf(el('b', '', apeAli(j.n)), g, k, j.n, j.id)); if (j.f >= 4) li.append(el('small', j.f >= 5 ? 'mal' : 'ojo', `${j.f} faltas`)); li.append(el('span', '', String(j.p))); ul.append(li); }
      w.append(ul);
    }
    return s;
  };
  const tirosCancha = (g, o) => {
    if (!o) return null;
    const s = el('section', 'an-bloque cc-sec'), xs = o.tiros.filter((t) => t.q === o.per), n = (k, f) => xs.filter((q) => q.k === k && f(q)).length, de = (k, f) => `${n(k, (q) => q.ok && f(q))} de ${n(k, f)}`, si = () => true, tr = (q) => /triple/.test(q.t);
    s.append(el('h4', '', o.per > (o.uni ? 2 : 4) ? 'Tiros en el extra' : `Tiros ${o.uni ? `de la ${o.per}.ª mitad` : `del ${o.per}.${o.per === 1 || o.per === 3 ? 'er' : 'º'} cuarto`}`), cabCara(g));
    for (const [et, f] of [['De campo', si], ['Triples', tr]]) s.append(caraACara(et, de('l', f), de('v', f)));
    if (o.F.l && o.F.v && o.F.l.t != null) s.append(caraACara('Tiempos que quedan', String(o.F.l.t), String(o.F.v.t)));
    return s;
  };

  // ---------------------------------------------------------------- LVBP en vivo: el diamante (27-dic, Andrés: «cuántos outs van, si hay hombre en
  // bases, quién está bateando»). La liga publica lanzamiento por lanzamiento; con el juego abierto se le pregunta cada 10 s.
  const CAMPOS_JUG = 'gameData,status,abstractGameState,detailedState,runs,errors,leftOnBase,innings,num,liveData,plays,allPlays,currentPlay,result,event,about,isComplete,halfInning,inning,matchup,batter,pitcher,id,fullName,count,balls,strikes,outs,playEvents,details,description,isPitch,linescore,currentInning,inningState,isTopInning,offense,first,second,third,onDeck,inHole,defense,boxscore,teams,home,away,players,person,stats,batting,pitching,hits,atBats,strikeOuts,numberOfPitches,seasonStats,avg,era';
  const LANZ_LVBP = { Ball: 'bola', 'Ball In Dirt': 'bola al piso', Pitchout: 'bola abierta', 'Called Strike': 'strike cantado', 'Swinging Strike': 'strike, le hizo swing', 'Swinging Strike (Blocked)': 'strike, le hizo swing', 'Missed Bunt': 'strike, falló el toque',
    Foul: 'foul', 'Foul Tip': 'foul tip', 'Foul Bunt': 'foul de toque', 'Hit By Pitch': 'golpeado' };
  const JUGADA = {};
  const perJ = (p) => (p && p.id ? { id: String(p.id), n: p.fullName } : null);
  // de lo que publica la liga (con o sin el detalle de cada turno) → lo que se dibuja; entre innings, los que vienen a batear
  const deJugada = (r, q, L) => {
    const of = q.offense || {}, de = q.defense || {}, me = q.inningState === 'Middle' || q.inningState === 'End', alta = me ? q.inningState === 'End' : !!q.isTopInning;
    if (!q.currentInning || !of.batter) return null;
    const c = ((L || {}).plays || {}).currentPlay, cerrado = !me && !!c && !!(c.about || {}).isComplete, T = ((L || {}).boxscore || {}).teams || {};
    const J = (p) => { const k = p && 'ID' + p.id, x = p && (((T.home || {}).players || {})[k] || ((T.away || {}).players || {})[k]); return x || {}; };
    const bat = (p) => { const x = J(p), b = (x.stats || {}).batting || {}, a = ((x.seasonStats || {}).batting || {}).avg; return p && { ...perJ(p), d: [b.atBats != null ? (b.atBats ? `${b.hits} de ${b.atBats} hoy` : 'Primer turno') : '', a && !/-/.test(a) ? a : ''].filter(Boolean).join(' · ') }; };
    const lan = (p) => { const x = J(p), b = (x.stats || {}).pitching || {}, a = ((x.seasonStats || {}).pitching || {}).era; return p && { ...perJ(p), d: [b.numberOfPitches != null ? `${b.numberOfPitches} lanz.` : '', b.strikeOuts ? `${b.strikeOuts} K` : '', a && !/-/.test(a) ? `${a} EFE` : ''].filter(Boolean).join(' · ') }; };
    const fila = [of.batter, of.onDeck, of.inHole].filter(Boolean).slice(cerrado ? 1 : 0), ev = (c && !cerrado && !me ? c.playEvents || [] : []).filter((e) => e.isPitch).pop();
    return { me, inn: q.currentInning + (q.inningState === 'End' ? 1 : 0), lado: alta === !!r.inv ? 'l' : 'v', viene: cerrado || me, bas: me ? [null, null, null] : [of.first, of.second, of.third].map(perJ), b: cerrado || me ? 0 : q.balls || 0, s: cerrado || me ? 0 : q.strikes || 0, o: me ? 0 : q.outs || 0,
      bat: bat(fila[0]), sig: fila.slice(1).map(perJ), lan: lan(de.pitcher), ult: (ev && LANZ_LVBP[(ev.details || {}).description]) || '',
      jug: (((L || {}).plays || {}).allPlays || []).filter((p) => (p.about || {}).isComplete && EV_LVBP[(p.result || {}).event]).slice(-6).reverse().map((p) => ({ ...perJ((p.matchup || {}).batter), e: EV_LVBP[p.result.event], cu: `${p.about.halfInning === 'top' ? '↑' : '↓'}${p.about.inning}` })) };
  };
  const textoBases = (bas) => { const q = bas.map((x, i) => (x ? `${i + 1}.ª` : '')).filter(Boolean); return q.length === 3 ? 'Bases llenas' : q.length ? `Corredor${q.length > 1 ? 'es' : ''} en ${q.join(' y ')}` : 'Bases vacías'; };
  const ROMBO = (x, y, r, si) => `<path d="M${x} ${y - r} ${x + r} ${y} ${x} ${y + r} ${x - r} ${y}Z"${si ? ' class="si"' : ''}/>`;
  const miniBases = (m) => {   // para las filas: las bases y los outs en chiquito
    const i = el('span', 'mb'); i.setAttribute('role', 'img'); i.setAttribute('aria-label', `${textoBases(m.bas)}, ${m.o} out${m.o === 1 ? '' : 's'}`);
    i.innerHTML = `<svg viewBox="0 0 34 26">${ROMBO(17, 7, 5.6, m.bas[1])}${ROMBO(9, 15, 5.6, m.bas[2])}${ROMBO(25, 15, 5.6, m.bas[0])}<circle cx="12.5" cy="23.3" r="2.2"${m.o > 0 ? ' class="si"' : ''}/><circle cx="21.5" cy="23.3" r="2.2"${m.o > 1 ? ' class="si"' : ''}/></svg>`;
    return i;
  };
  const puntosJ = (t, n, max, c, voz) => { const s = el('span', 'dj-c ' + c), w = el('span'); s.append(el('b', '', t)); for (let i = 0; i < max; i++) w.append(el('i', i < n ? 'si' : '')); w.setAttribute('role', 'img'); w.setAttribute('aria-label', `${n} ${voz}`); s.append(w); return s; };
  const bloqueJugada = (g) => {
    const x = VIVO[g.id], y = JUGADA[g.id], J = y && y.d && Date.now() - y.ok < 45e3 ? y.d : (x || {}).jd, c = el('div', 'dj'); c.dataset.j = g.id;
    if (!x || x.fin || x.estado !== 'in' || !J) return c;
    const otro = J.lado === 'l' ? 'v' : 'l', eq = (k) => g[k === 'l' ? 'local' : 'visita'];
    const pq = PARQUES[x.pq] ? x.pq : PARQUE_DE[g.local.normalize('NFD').replace(/[\u0300-\u036f]/g, '').split(' ').pop()], d = el('div', 'dj-d');
    d.innerHTML = dibujoEstadio({ bas: J.bas.map((p) => (p ? apeAli(p.n) : '')), c: coloresDe(g)[0], pq, logo: logoDe(g.local) }); d.firstElementChild.setAttribute('aria-label', textoBases(J.bas));
    { let i = 0; for (const p of J.bas) if (p) jf(d.querySelectorAll('.quien')[i++], g, J.lado, p.n, p.id); }
    d.classList.toggle('me', J.me); c.append(d);
    if (PARQUES[pq]) c.append(el('p', 'dj-p', `${PARQUES[pq][0]}, ${PARQUES[pq][1]}`));
    const k = el('div', 'dj-k'); k.append(puntosJ('B', J.b, 3, 'b', 'bolas'), puntosJ('S', J.s, 2, 's', 'strikes'), puntosJ('Outs', J.o, 2, 'o', 'outs')); c.append(k);
    const v = el('div', 'dj-v'), quien = (et, p, lado) => { const w = el('div'); if (!p) return w; const n = jf(el('b', '', apeAli(p.n)), g, lado, p.n, p.id), e = escudoEq(eq(lado)), q = el('span'); if (e) { e.className = 'mini-esc'; q.append(e); } q.append(n); w.append(el('small', '', et), q, el('small', 'd', p.d.split(' · ')[0])); return w; };
    v.append(quien(J.me ? `Abre el ${J.inn}.º` : J.viene ? 'Viene a batear' : 'Batea', J.bat, J.lado), quien('Lanza', J.lan, otro)); c.append(v);
    const u = (J.jug || [])[0]; if (u) c.append(ultimaJ(g, u.cu[0] === '↑' === !(refVivo(g.id) || {}).inv ? 'v' : 'l', u.n, u.e, u.cu, u.id));
    return c;
  };
  const jugadasLVBP = (g) => {
    const J = ((JUGADA[g.id] || {}).d || {}).jug || []; if (!J.length) return null;
    const s = el('section', 'an-bloque'), ul = el('ul', 'dj-u'); s.append(el('h4', '', 'Lo último'), ul);
    for (const q of J) { const li = el('li'); li.append(el('small', '', q.cu), el('b', '', q.n), el('span', '', q.e)); ul.append(li); }
    return s;
  };
  const tocJugada = () => {
    if (document.hidden) return;
    for (const c of document.querySelectorAll('.viv-panel')) {
      const id = c.dataset.viv, r = refVivo(id), x = VIVO[id], y = JUGADA[id] || (JUGADA[id] = { t: 0, ok: 0 });
      if (!aLaVista(c) || !r || r.ruta !== 'mlb' || !x || x.fin || x.estado !== 'in' || y.va || Date.now() - y.t < 9e3) continue;
      y.t = Date.now(); y.va = true;
      pedir(`https://statsapi.mlb.com/api/v1.1/game/${r.ev}/feed/live?fields=${CAMPOS_JUG}`, 9000).then((j) => {
        // el marcador, los outs y el diamante salen de la misma lectura: así nunca se contradicen
        const q = j.liveData.linescore || {}, d = deJugada(r, q, j.liveData), T = q.teams || {}; if (!d || !T.home) return;
        const m = deMarcador(r, { dates: [{ games: [{ status: j.gameData.status || {}, teams: { home: { score: T.home.runs }, away: { score: T.away.runs } }, linescore: q }] }] });
        if (m.estado === 'pre' || T.home.runs == null) return;
        m.pq = (VIVO[id] || {}).pq; if (!m.ls.length) m.ls = (VIVO[id] || {}).ls || [];   // la tabla por inning no se pierde si una lectura llega incompleta
        y.d = d; y.ok = Date.now(); anotarVivo(id, m); pintarVivos();
      }).catch(() => {}).then(() => { y.va = false; });
    }
  };
  setInterval(() => seguro(tocJugada), 5e3);

  // ---- pestaña «En vivo» de la tarjeta: puntos por periodo, probabilidad de ahora, anotaciones, estadísticas y líderes
  const EST_V = {
    basketball: [['fieldGoalsMade-fieldGoalsAttempted', 'Tiros de campo'], ['fieldGoalPct', 'Campo (%)'], ['threePointFieldGoalsMade-threePointFieldGoalsAttempted', 'Triples'], ['freeThrowsMade-freeThrowsAttempted', 'Tiros libres'],
      ['totalRebounds', 'Rebotes'], ['assists', 'Asistencias'], ['turnovers', 'Pérdidas'], ['steals', 'Robos'], ['blocks', 'Tapones'], ['pointsInPaint', 'Puntos en la pintura'], ['fastBreakPoints', 'Puntos de contragolpe'], ['fouls', 'Faltas']],
    football: [['totalYards', 'Yardas totales'], ['netPassingYards', 'Yardas por pase'], ['rushingYards', 'Yardas por tierra'], ['firstDowns', 'Primeros downs'], ['thirdDownEff', '3er intento'], ['turnovers', 'Balones perdidos'],
      ['sacksYardsLost', 'Capturas permitidas'], ['totalPenaltiesYards', 'Castigos y yardas'], ['possessionTime', 'Posesión']],
    hockey: [['shotsTotal', 'Tiros al arco'], ['hits', 'Golpes'], ['blockedShots', 'Tiros bloqueados'], ['faceoffPercent', 'Saques ganados (%)'], ['powerPlayGoals', 'Goles con ventaja'], ['takeaways', 'Robos'], ['giveaways', 'Pérdidas'], ['penaltyMinutes', 'Minutos de castigo']],
    soccer: [['possessionPct', 'Posesión (%)'], ['totalShots', 'Tiros'], ['shotsOnTarget', 'Al arco'], ['wonCorners', 'Córners'], ['foulsCommitted', 'Faltas'], ['yellowCards', 'Amarillas'], ['redCards', 'Rojas'], ['offsides', 'Fuera de juego'], ['saves', 'Atajadas'], ['accuratePasses', 'Pases buenos'], ['blockedShots', 'Tiros bloqueados']],
  };
  const JUG_FED = { passing: ['Pase', [['C/ATT', ''], ['YDS', 'yds'], ['TD', 'TD'], ['INT', 'int']]], rushing: ['Tierra', [['CAR', 'acarreos'], ['YDS', 'yds'], ['TD', 'TD']]], receiving: ['Recepción', [['REC', 'rec'], ['YDS', 'yds'], ['TD', 'TD']]] };
  const ANOTA = [[/two.?point|2pt/i, 'Conversión de 2'], [/safety/i, 'Safety'], [/field goal/i, 'Gol de campo'], [/passing touchdown|pass.*touchdown/i, 'Touchdown por pase'], [/rushing touchdown/i, 'Touchdown por tierra'],
    [/interception/i, 'Touchdown de intercepción'], [/fumble/i, 'Touchdown de balón suelto'], [/kick.*touchdown|punt.*touchdown|return.*touchdown/i, 'Touchdown de regreso'], [/touchdown/i, 'Touchdown']];
  // LVBP: quién trajo cada carrera, los lanzadores que deciden y los que más batearon
  const EV_LVBP = { Single: 'sencillo', Double: 'doble', Triple: 'triple', 'Home Run': 'jonrón', Walk: 'base por bolas', 'Intent Walk': 'base intencional', 'Hit By Pitch': 'golpeado', 'Sac Fly': 'elevado de sacrificio', 'Sac Bunt': 'toque de sacrificio',
    Strikeout: 'ponche', Flyout: 'elevado', Lineout: 'línea', 'Pop Out': 'elevado al cuadro', 'Double Play': 'doble play', 'Strikeout Double Play': 'ponche y doble play', 'Sac Fly Double Play': 'elevado de sacrificio y doble play', 'Triple Play': 'triple play', 'Bunt Groundout': 'toque, out', 'Bunt Pop Out': 'toque elevado, out',
    'Catcher Interference': 'interferencia del receptor', 'Runner Out': 'out en las bases', 'Caught Stealing 2B': 'out robando segunda', 'Caught Stealing 3B': 'out robando tercera', 'Caught Stealing Home': 'out robando el plato', 'Pickoff 1B': 'sorprendido en primera', 'Pickoff 2B': 'sorprendido en segunda', 'Pickoff 3B': 'sorprendido en tercera',
    'Pickoff Caught Stealing 2B': 'out robando segunda', 'Pickoff Caught Stealing 3B': 'out robando tercera', 'Pickoff Caught Stealing Home': 'out robando el plato',
    Groundout: 'rodado', Forceout: 'rodado', 'Fielders Choice': 'jugada de selección', 'Fielders Choice Out': 'jugada de selección', 'Field Error': 'error', 'Grounded Into DP': 'doble play', 'Wild Pitch': 'lanzamiento desviado', 'Passed Ball': 'pasbol', Balk: 'balk' };
  const deDetalleLVBP = (r, j) => {
    const g = juegoMLB(j), o = { an: [], jug: { l: [], v: [] }, dec: [] };
    for (const p of g.scoringPlays || []) {
      const q = p.result || {}, a = p.about || {}, alta = a.halfInning === 'top', m = [q.homeScore, q.awayScore];
      o.an.push({ cu: `${alta ? '↑' : '↓'}${a.inning}`, lado: alta === r.inv ? 'l' : 'v', t: ((p.matchup || {}).batter || {}).fullName || 'Carrera', sub: EV_LVBP[q.event] || '', m: q.homeScore == null ? null : r.inv ? m.reverse() : m });
    }
    for (const [k, n] of [['winner', 'Ganó'], ['loser', 'Perdió'], ['save', 'Salvó']]) if ((g.decisions || {})[k]) o.dec.push([n, g.decisions[k].fullName]);
    for (const [k, c] of Object.entries(j.caja || {})) {
      const xs = o.jug[(k === 'home') === !r.inv ? 'l' : 'v'];
      for (const [n, h, ab, hr, ci] of c.bat || []) if (h) xs.push([n, [`${ab}-${h}`, hr ? `${hr} HR` : '', ci ? `${ci} CI` : ''].filter(Boolean).join(' · '), 'Turnos y hits, jonrones, carreras impulsadas']);
      for (const [n, ip, er, k_] of (c.pit || []).slice(0, 2)) xs.push([n, `${ip} IL · ${er} CL · ${k_} K`, 'Innings lanzados, carreras limpias, ponches']);
    }
    return o;
  };
  // 26-dic (Andrés: «no vi quién metió el gol, la posesión, las tarjetas»): el detalle de ESPN pesa medio mega y con poca señal no llegaba.
  // detalle.py publica uno de pocos KB: en un juego terminado basta con ese; en vivo sale primero y el de ESPN lo reemplaza.
  const leerDetalle = (r, fin, alLlegar) => {
    const propio = pedir(`datos/detalle/${`${r.ruta}/${r.ev}`.replace(/\//g, '-')}.json?t=${Math.floor(Date.now() / 60e3)}`).then((q) => { const d = deDetalle(r, q.j); d.t = q.t * 1000; d.fin = !!q.fin; return d; });
    const espn = () => (r.ruta === 'mlb' ? pedir(`https://statsapi.mlb.com/api/v1/schedule?gamePk=${r.ev}&hydrate=linescore,decisions,scoringplays`) : pedirEspn(`${r.ruta}/summary?event=${r.ev}`, 15000)).then((j) => deDetalle(r, j));
    if (fin) return propio.catch(() => null).then((d) => (d && d.fin ? d : espn().catch((e) => { if (d) return d; throw e; })));
    propio.then(alLlegar).catch(() => {});
    return espn().then((d) => (r.ruta === 'mlb' ? propio.catch(() => ({})).then((q) => { d.jug = q.jug || d.jug; return d; }) : d)).catch(() => propio);
  };
  const deDetalle = (r, j) => {
    if (r.ruta === 'mlb') return deDetalleLVBP(r, j);
    const cs = (((j.header || {}).competitions || [])[0] || {}).competitors || [];
    const idL = String((cs.find((x) => x.homeAway === (r.inv ? 'away' : 'home')) || {}).id || '');
    const ladoDe = (id) => (id == null ? '' : String(id) === idL ? 'l' : 'v');
    const o = { nom: {}, eqJ: {}, est: [], jug: { l: [], v: [] }, box: { l: [], v: [] }, an: [] }, bx = j.boxscore || {};
    const T = {}; for (const t of bx.teams || []) T[ladoDe((t.team || {}).id)] = Object.fromEntries((t.statistics || []).map((s) => [s.name, s.displayValue]));
    if (T.l && T.v) for (const [k, n] of EST_V[r.dep] || []) if (T.l[k] != null || T.v[k] != null) o.est.push([n, T.l[k], T.v[k]].map((x) => (typeof x === 'string' ? x.trim() : x)));
    for (const t of bx.players || []) {
      const xs = o.jug[ladoDe((t.team || {}).id)] || [];
      for (const s of t.statistics || []) {
        const L = s.labels || s.names || [], v = (a, k) => (a.stats || [])[L.indexOf(k)], ats = (s.athletes || []).filter((a) => (a.stats || []).length);
        const nom = (a) => a.athlete.shortName || a.athlete.displayName;
        if (r.dep === 'basketball') for (const a of ats) { const z = (k) => parseFloat(v(a, k)) || 0; (o.box[ladoDe((t.team || {}).id)] || []).push({ id: String(a.athlete.id), n: nom(a), min: z('MIN'), pts: z('PTS'), reb: z('REB'), ast: z('AST'), tpm: z('3PT') }); }
        if (r.dep === 'basketball') for (const a of [...ats].sort((a, b) => v(b, 'PTS') - v(a, 'PTS')).slice(0, 4)) xs.push([nom(a), `${v(a, 'PTS')} pts · ${v(a, 'REB')} reb · ${v(a, 'AST')} ast`, '', a.athlete.id]);
        else if (r.dep === 'football' && JUG_FED[s.name]) {
          const [q, ks] = JUG_FED[s.name];
          for (const a of [...ats].sort((a, b) => v(b, 'YDS') - v(a, 'YDS')).slice(0, s.name === 'passing' ? 1 : 2)) xs.push([nom(a), ks.map(([k, u]) => (v(a, k) == null ? '' : `${v(a, k)}${u ? ' ' + u : ''}`)).filter(Boolean).join(' · '), q, a.athlete.id]);
        } else if (r.dep === 'hockey' && /forwards|defenses/.test(s.name)) for (const a of ats) if (+v(a, 'G') + +v(a, 'A') > 0) xs.push([nom(a), [[+v(a, 'G'), 'gol', 'goles'], [+v(a, 'A'), 'asistencia', 'asistencias']].filter((z) => z[0]).map((z) => `${z[0]} ${z[0] === 1 ? z[1] : z[2]}`).join(' · '), '', a.athlete.id]);
      }
    }
    const per = (p) => (p ? (r.dep === 'hockey' ? `P${p}` : `C${p}`) : '');
    const quien = (p) => ((((p.participants || [])[0] || {}).athlete || {}).displayName) || '';
    const S = r.dep === 'football' ? j.scoringPlays : r.dep === 'hockey' ? (j.plays || []).filter((p) => p.scoringPlay) : [];
    const pid = (p) => String((((p.participants || [])[0] || {}).athlete || {}).id || '');
    const pn = (p) => (p.participants || []).map((q) => (q.athlete || {}).displayName).filter(Boolean);
    for (const p of S || []) {
      const tt = (p.type || {}).text || '', c = (p.clock || {}).displayValue || '', F_ = r.dep === 'football', q = F_ && (p.text || '').match(/^(.+?)\s+(\d+) Yd(?: pass from ([^(]+))?/i);
      const que = F_ ? (ANOTA.find(([re]) => re.test(tt)) || [0, 'Anotación'])[1] : '';
      o.an.push({ cu: `${per((p.period || {}).number)} ${c}`, lado: ladoDe((p.team || {}).id), t: F_ ? (q ? q[1] : que) : quien(p) || 'Gol', id: F_ ? '' : pid(p),
        sub: F_ ? (q ? `${que}, ${q[2]} yarda${q[2] === '1' ? '' : 's'}${q[3] ? `, de ${q[3].trim()}` : ''}` : '') : pn(p).length > 1 ? `Asist.: ${pn(p).slice(1, 3).join(', ')}` : '',
        m: p.homeScore != null ? (r.inv ? [p.awayScore, p.homeScore] : [p.homeScore, p.awayScore]) : null });
    }
    if (r.dep === 'soccer') {
      const m = [0, 0]; o.tar = []; o.cam = [];
      for (const p of j.keyEvents || []) {
        const tt = (p.type || {}).text || '', cu = (p.clock || {}).displayValue || '', lado = ladoDe((p.team || {}).id), n = pn(p);
        if (/card/i.test(tt)) o.tar.push({ cu, lado, c: /red/i.test(tt) ? 'r' : 'a', t: n[0] || 'Tarjeta', id: pid(p) });
        else if (/substitution/i.test(tt)) { if (n[0]) o.cam.push({ cu, lado, c: 'c', t: n[0], id: pid(p), sub: n[1] ? `por ${n[1]}` : '' }); } else if (p.scoringPlay && !p.shootout && lado) {
          m[lado === 'l' ? 0 : 1]++; const pro = /own goal/i.test(tt);
          o.an.push({ cu, lado, t: (n[0] || 'Gol') + (pro ? ' (en contra)' : /penalty/i.test(tt) ? ' (penal)' : ''), id: pro ? '' : pid(p), sub: !pro && n[1] ? `Asist.: ${n[1]}` : '', m: [...m] });
        }
      }
      for (const e of o.est) if (e[0] === 'Posesión (%)') for (const i of [1, 2]) if (!Number.isNaN(parseFloat(e[i]))) e[i] = String(Math.round(parseFloat(e[i])));
    }
    // el punto extra viene como otra anotación con la misma hora: se queda una sola, con el marcador final
    if (r.dep === 'football') o.an = o.an.filter((a, i) => { const q = o.an[i + 1]; return !(q && q.cu === a.cu && q.lado === a.lado); });
    if (r.dep === 'basketball') o.can = seguro(deCancha, r, j);
    // cada jugador con lo que lleva: se cruza con sus líneas por el id de ESPN
    o.lleva = {};
    for (const t of bx.players || []) for (const s of t.statistics || []) {
      const L = s.labels || s.names || [];
      for (const a of s.athletes || []) {
        o.nom[a.athlete.id] = a.athlete.displayName; o.eqJ[a.athlete.id] = ladoDe((t.team || {}).id);
        const v = (k) => { const q = (a.stats || [])[L.indexOf(k)]; return q == null || q === '' ? null : parseFloat(q); }, z = o.lleva[a.athlete.id] || (o.lleva[a.athlete.id] = {});
        const n = r.dep === 'basketball' ? { pts: v('PTS'), reb: v('REB'), ast: v('AST'), tpm: v('3PT'), pra: v('PTS') == null ? null : v('PTS') + v('REB') + v('AST') }
          : r.dep === 'hockey' ? { sog: v('S') == null ? v('SOG') : v('S'), hpts: v('G') == null ? null : v('G') + v('A'), sv: v('SV') }
            : s.name === 'passing' ? { pass_yds: v('YDS'), pass_td: v('TD') } : s.name === 'rushing' ? { rush_yds: v('YDS') } : s.name === 'receiving' ? { rec_yds: v('YDS'), rec: v('REC') } : {};
        for (const [k, q] of Object.entries(n)) if (q != null) z[k] = q;
      }
    }
    for (const t of j.rosters || []) for (const a of t.roster || []) {
      const v = (k) => { const q = (a.stats || []).find((e) => e.name === k); return q ? +q.value : null; }, z = {};
      for (const [k, q] of [['tiros', 'totalShots'], ['arco', 'shotsOnTarget'], ['faltas', 'foulsCommitted']]) if (v(q) != null) z[k] = v(q);
      if (Object.keys(z).length) o.lleva[a.athlete.id] = z;
    }
    const W = (j.winprobability || []).filter((x) => x.homeWinPercentage != null).map((x) => (r.inv ? 1 - x.homeWinPercentage - (x.tiePercentage || 0) : x.homeWinPercentage));
    if (W.length > 8) { const n = Math.min(W.length, 120); o.curva = Array.from({ length: n }, (_, i) => W[Math.round(i * (W.length - 1) / (n - 1))]); }
    const w = (j.winprobability || []).slice(-1)[0];
    if (w && w.homeWinPercentage != null) { const h = w.homeWinPercentage, e = w.tiePercentage || 0; o.wp = r.inv ? 1 - h - e : h; }
    return o;
  };
  // baloncesto: a dónde llega el total si siguen anotando igual (desde que pasa un cuarto del juego)
  const ritmoVivo = (g, x, r) => {
    if (r.dep !== 'basketball' || x.fin || x.frac == null || x.frac < 0.25 || x.frac >= 1) return null;
    const m = (g.tb && g.tb.op || []).find((o) => o.m === 'tot' && o.linea != null) || (g.tot ? { linea: g.tot.linea } : null);
    if (!m || m.linea == null) return null;
    const p = el('p', 'viv-ritmo'), t = Math.round((x.l + x.v) / x.frac);
    p.append(el('span', '', 'Total a este ritmo'), el('b', t > m.linea ? 'mas' : 'menos', String(t)), el('span', '', `línea ${nf(1).format(m.linea)}`));
    return p;
  };
  const curvaVivo = (g, W) => {
    const [cl, cv] = coloresDe(g), an = 300, al = 74, X = (i) => (i * an / (W.length - 1)).toFixed(1), Y = (p) => ((1 - p) * al).toFixed(1);
    const c = el('div', 'viv-curva'), pts = W.map((p, i) => `${X(i)},${Y(p)}`).join(' ');
    c.style.setProperty('--cl', cl); c.style.setProperty('--cv', cv);
    c.innerHTML = `<svg viewBox="0 0 ${an} ${al}" preserveAspectRatio="none" role="img" aria-label="Probabilidad de ganar durante el juego"><line x1="0" x2="${an}" y1="${al / 2}" y2="${al / 2}"/><polyline points="${pts}"/></svg>`;
    const a = el('span', 'a'), b = el('span', 'b'); a.append(conEscudo(g.local, ' ')); b.append(conEscudo(g.visita, ' ')); c.append(a, b);
    return c;
  };
  // los jugadores clave: lo que llevan contra su línea de antes del juego
  const JGF = {}, VG = {};   // de cada juego: sus líneas de antes de empezar (de la foto del día) y su ficha
  const jgDe = (g) => {
    const x = jugadoresDe(g.local, g.visita);
    if (x && (!x.inicio || Math.abs(new Date(x.inicio) - new Date(g.inicio)) < 12 * 3600e3) && ['l', 'v'].some((k) => ((x[k] || {}).props || []).length)) JGF[g.id] = x;
    return JGF[g.id] || null;
  };
  const lineaCerca = (st) => st.lineas.reduce((a, b) => (Math.abs(b.p_mas - 0.5) < Math.abs(a.p_mas - 0.5) ? b : a)).linea;
  // baloncesto: todos los que jugaron; debajo de cada número, su línea de antes del juego (verde si la pasó)
  const tablaJug = (g, box, fin, nom) => {
    if (!box || !box.l.length && !box.v.length) return null;
    const jx = jgDe(g), tb = usaTB(g), s = el('section', 'an-bloque'); let hay = false;
    s.append(el('h4', '', 'Puntos por jugador'));
    for (const [k, q] of LADOS) {
      if (!box[k].length) continue;
      const P = new Map((((jx || {})[k] || {}).props || []).map((p) => [String(p.pid), p]));
      const t = el('table', 'viv-box'), h = el('tr'); t.append(h);
      ['', 'Min', 'Pts', 'Reb', 'Ast', '3P'].forEach((x) => h.append(el('th', '', x)));
      h.firstChild.append(conEscudo(g[q], nomCorto(g, g[q])));
      for (const j of [...box[k]].sort((a, b) => b.pts - a.pts || b.min - a.min)) {
        const tr = el('tr'), p = P.get(j.id), T_ = tb ? tbDeJug(g.id, k, (nom || {})[j.id] || j.n) : null, q0 = el('td'); q0.append(jf(el('span', '', j.n), g, k, (nom || {})[j.id] || j.n, j.id)); tr.append(q0, el('td', 'm', String(j.min)));
        for (const e of ['pts', 'reb', 'ast', 'tpm']) {
          const td = el('td', e === 'pts' ? 'p' : '', String(j[e])), st = !tb && p && p.stats.find((x) => x.k === e && x.lineas.length), li = tb ? ((T_ || {})[e] || [])[0] : st ? lineaCerca(st) : null;
          if (li != null) { hay = true; if (j[e] > li) td.classList.add('si'); else if (fin) td.classList.add('no'); td.append(el('small', '', nf(1).format(li))); }
          tr.append(td);
        }
        t.append(tr);
      }
      s.append(t);
    }
    if (hay) s.append(el('p', 'nota', `Número pequeño: su línea ${tb ? 'en TriunfoBet' : 'del motor'} antes del juego. ${fin ? 'Verde, la pasó; rojo, no.' : 'Verde, ya la pasó.'}`));
    return s;
  };
  // de quién son las líneas: las de TriunfoBet si las hay, o las del motor
  let jugFuente = 'tb';
  const NOM_ST = { pts: 'puntos', reb: 'rebotes', ast: 'asistencias', tpm: 'triples', pra: 'pts+reb+ast', pass_yds: 'yardas de pase', pass_td: 'TD de pase', rush_yds: 'yardas por tierra', rec_yds: 'yardas de recepción', rec: 'recepciones' };
  const hayTB = (g) => ['l', 'v'].some((k) => tbJug(g.id, k).length);
  const usaTB = (g) => hayTB(g) && (jugFuente === 'tb' || !jgDe(g));
  const elegirFuente = (g) => {
    if (!hayTB(g) || !jgDe(g)) return null;
    const c = el('div', 'pj-seg viv-fu');
    for (const [k, n] of [['tb', 'TriunfoBet'], ['mo', 'Motor']]) { const b = el('button', '', n); b.type = 'button'; b.setAttribute('aria-pressed', String((k === 'tb') === usaTB(g))); b.addEventListener('click', () => { jugFuente = k; repintarViv(g.id); }); c.append(b); }
    return c;
  };
  const lineasVivo = (g, lleva, fin, nom, eqJ) => {
    const tb = usaTB(g), jx = tb ? {} : jgDe(g);
    if (!jx || !lleva) return null;
    const s = el('section', 'an-bloque'); s.append(el('h4', '', 'Jugadores contra su línea')); { const f = elegirFuente(g); if (f) s.append(f); }
    const base = s.childElementCount;
    for (const [k, q] of LADOS) {
      const xs = [];
      for (const p of (jx[k] || {}).props || []) {
        const z = lleva[p.pid]; if (!z) continue;
        const st = p.stats.find((e) => z[e.k] != null && e.lineas.length); if (!st) continue;
        xs.push({ n: p.jugador, id: p.pid, e: st, li: lineaCerca(st), v: z[st.k], c: p.clave });
      }
      if (tb) for (const id of Object.keys(nom || {}).filter((i) => lleva[i] && eqJ[i] === k)) {
        const n = nom[id], st = tbDeJug(g.id, k, n); if (!st) continue;
        const e = Object.keys(NOM_ST).find((q_) => st[q_] && lleva[id][q_] != null); if (e) xs.push({ n, id, e: { nombre: NOM_ST[e] }, li: st[e][0], v: lleva[id][e], c: false });
      }
      xs.sort((a, b) => (b.c ? 1 : 0) - (a.c ? 1 : 0) || b.v / b.li - a.v / a.li);
      if (!xs.length) continue;
      const ul = el('ul', 'viv-lj'); s.append(conEscudo(g[q], nomCorto(g, g[q])), ul);
      for (const j of xs.slice(0, fin ? 8 : 4)) {
        const l = el('li', j.v > j.li ? 'si' : ''), b = el('i'); b.style.setProperty('--p', `${Math.min(100, 100 * j.v / j.li).toFixed(0)}%`);
        const t = el('span', 'n'); t.append(jf(el('b', '', j.n), g, k, j.n, j.id), el('small', '', j.e.nombre.toLowerCase()));
        const v = el('span', 'v'); v.append(el('b', '', nf(0).format(j.v)), document.createTextNode(` / ${nf(1).format(j.li)}`)); if (fin) v.append(marcaOk(j.v === j.li ? null : j.v > j.li, true));
        l.append(t, v, b); ul.append(l);
      }
    }
    if (s.childElementCount <= base) return null;
    s.append(el('p', 'nota', tb ? `Línea: la de TriunfoBet a las ${hhmm(TJ.juegos[g.id].t)}, antes del juego` : 'Línea: la del motor antes del juego'));
    return s;
  };
  let vivSeg = 'a';
  const pintarDetalle = (caja, g) => {
    const x = VIVO[g.id], d = (VDET[g.id] || {}).d || {}, r = refVivo(g.id);
    caja.replaceChildren();
    if (!x || x.estado === 'pre') { caja.append(el('p', 'nota', x ? 'Todavía no arranca.' : (VDET[g.id] || {}).mal > 1 ? 'El marcador no responde. Se sigue intentando solo.' : 'Buscando el marcador…'));
      if (!x && (VDET[g.id] || {}).mal > 1) { const b = el('button', 'f-btn', 'Probar ahora'); b.type = 'button'; b.addEventListener('click', () => { VDET[g.id].mal = 0; mvT = 0; pintarDetalle(caja, g); tocVivo(true); detallesVivo(); }); caja.append(b); }
      return;
    }
    { const t = caja.closest('.an-card'), b = t && t.querySelector('.an-tab[data-k="viv"]'), w = b && [...b.querySelectorAll('*'), b].reverse().find((q) => [...q.childNodes].some((n) => n.nodeType === 3 && /^\s*(En vivo|Final|Suspendido)\s*$/.test(n.nodeValue))); if (w) for (const n of w.childNodes) if (n.nodeType === 3 && n.nodeValue.trim()) n.nodeValue = x.fin ? x.corto : 'En vivo'; }
    const cerro = x.fin && !x.susp;
    // 27-dic (Andrés: «es mucha información, vamos a hacerlo más amigable»): con dibujo en vivo, al abrir sale solo lo de ahora; lo demás, a un toque
    const partes = x.fin ? null : r.ruta === 'mlb' ? (x.jd ? [['a', 'Ahora'], ['j', 'Jugadas'], ['n', 'Números']] : null) : r.dep === 'basketball' && d.can ? [['a', 'Ahora'], ['p', 'Jugadores'], ['n', 'Números']] : null;
    const ver = partes && partes.some(([k]) => k === vivSeg) ? vivSeg : 'a', pon = (n, k) => { if (n && (!partes || ver === k)) caja.append(n); };
    if (partes) { const q = el('div', 'pj-seg an-seg'); for (const [k, n] of partes) { const b = el('button', '', n); b.type = 'button'; b.setAttribute('aria-pressed', String(k === ver)); b.addEventListener('click', () => { vivSeg = k; repintarViv(g.id); }); q.append(b); } caja.append(q); }
    const s0 = el('section', 'an-bloque viv-b');
    const cab = el('div', 'viv-cab'); cab.append(el('i', 'viv-punto' + (x.fin ? ' no' : '')), el('b', '', x.fin ? x.corto : x.largo));
    const sit = x.down && !x.fin ? `${x.down[0]}.º y ${x.down[1]}${x.bal ? ` · balón de ${nomCorto(g, x.bal === 'l' ? g.local : g.visita)}` : ''}${x.roja ? ' · zona roja' : ''}` : x.sit || '';
    if (sit && !x.jd) cab.append(el('span', '', sit));   // con el diamante a la vista, los outs van en sus puntos
    s0.append(cab); if (r.ruta === 'mlb' && !x.fin) { s0.append(bloqueJugada(g)); setTimeout(() => seguro(tocJugada), 30); }
    if (r.dep === 'basketball' && d.can) s0.append(bloqueCancha(g, x, d.can));
    if (x.ls && x.ls.length) {
      const t = el('table', 'viv-ls'), n = Math.max(x.ls.length, r.dep === 'hockey' ? 3 : r.liga === 'mens-college-basketball' ? 2 : r.ruta === 'mlb' ? 9 : 4), h = el('tr'), reg = r.dep === 'hockey' ? 3 : r.liga === 'mens-college-basketball' ? 2 : r.ruta === 'mlb' ? 99 : 4;
      h.append(el('th')); for (let i = 1; i <= n; i++) h.append(el('th', '', i > reg ? 'TE' : String(i))); h.append(el('th', 'tot', 'T')); t.append(h);
      [['l', g.local, 0], ['v', g.visita, 1]].forEach(([k, nom, i]) => {
        const tr = el('tr'), td = el('td'); const e = escudoEq(nom); if (e) { e.className = 'mini-esc'; td.append(e); } else td.append(el('span', '', nomCorto(g, nom))); tr.append(td);
        for (let q = 0; q < n; q++) { const v = (x.ls[q] || [])[i]; tr.append(el('td', '', v == null ? '–' : String(v))); }
        tr.append(el('td', 'tot', String(x[k]))); t.append(tr);
      });
      if (partes) { const q = el('section', 'an-bloque'); q.append(el('h4', '', r.ruta === 'mlb' ? 'Por inning' : r.liga === 'mens-college-basketball' ? 'Por mitad' : 'Por cuarto'), t); pon(q, 'n'); } else s0.append(t);
    }
    if (partes && d.wp != null) { const f = el('div', 'an-fila viv-g'); f.append(el('span', 'an-et', 'Gana'), barraApilada([[d.wp, C_LOC, pct0(d.wp)], [1 - d.wp, C_VIS, pct0(1 - d.wp)]], 26)); s0.append(f); }
    for (const h of picksDe(g.id)) s0.append(lineaPick(h, x));
    const rt = ritmoVivo(g, x, r); if (rt) s0.append(rt);
    pon(s0, 'a'); if (partes && r.dep === 'basketball') { pon(cincoCancha(g, d.can), 'p'); pon(tirosCancha(g, d.can), 'n'); } if (partes && r.ruta === 'mlb') pon(jugadasLVBP(g), 'j');
    if (d.wp != null && !x.fin) {
      const s = el('section', 'an-bloque'); s.append(el('h4', '', '¿Quién gana ahora?'));
      const fin = ((g.fuentes || []).find((f) => f.n === 'FINAL') || {}).p;
      const fila = (n, p) => { const f = el('div', 'an-fila'); f.append(el('span', 'an-et', n), barraApilada([[p, C_LOC, pct0(p)], [1 - p, C_VIS, pct0(1 - p)]], 26)); s.append(f); };
      s.append(cabCara(g)); if (fin && fin.length === 1) fila('Antes', fin[0]); fila('Ahora', d.wp); if (d.curva) s.append(curvaVivo(g, d.curva)); s.append(el('p', 'nota', 'Ahora: modelo en vivo de ESPN')); pon(s, 'n');
    }
    // fútbol, hockey y béisbol: primero quién anotó y las estadísticas; después, los jugadores contra su línea
    const est = (d.est || []).length ? d.est : x.est;
    const bEst = () => {
      if (!est || !est.length) return;
      const s = el('section', 'an-bloque cc-sec'); s.append(el('h4', '', 'Estadísticas del juego'), cabCara(g));
      for (const [n, a, b] of est) s.append(caraACara(n, a, b)); pon(s, 'n');
    };
    const lineaT = (a) => {   // el local a la izquierda y el visitante a la derecha
      const li = el('li', a.lado), w = el('span', 'viv-t'); w.append(a.id ? jf(el('span', '', a.t), g, a.lado, a.t.replace(/ \((penal|en contra)\)$/, ''), a.id) : a.t); if (a.sub) w.append(el('small', '', a.sub));
      li.append(el('span', 'viv-cu', a.cu)); if (a.c) li.append(el('i', 'viv-k ' + a.c)); else { const e = escudoEq(a.lado === 'l' ? g.local : g.visita); if (e) { e.className = 'mini-esc'; li.append(e); } }
      li.append(w); if (a.m) li.append(el('b', '', `${a.m[0]} – ${a.m[1]}`)); return li;
    };
    const bLinea = (tit, xs, plegado) => {
      if (!xs || !xs.length) return;
      const s = el(plegado ? 'details' : 'section', 'an-bloque' + (plegado ? ' viv-mas' : '')), ul = el('ul', 'viv-an viv-lt'); s.append(plegado ? el('summary', '', `${tit} (${xs.length})`) : el('h4', '', tit)); xs.forEach((a) => ul.append(lineaT(a))); s.append(ul); pon(s, 'j');
    };
    const antes = r.dep !== 'basketball' && r.dep !== 'football';
    if (antes) {
      bLinea(r.ruta === 'mlb' ? 'Carreras' : 'Goles', d.an);
      if ((d.dec || []).length) { const s = el('section', 'an-bloque'), ul = el('ul', 'viv-ju'); s.append(el('h4', '', 'Lanzadores')); for (const [n, t] of d.dec) { const li = el('li'); li.append(el('b', '', t), el('span', '', n)); ul.append(li); } s.append(ul); pon(s, 'j'); }
      bEst(); bLinea('Tarjetas', d.tar); bLinea('Cambios', d.cam, true);
      const D_ = VDET[g.id] || {};
      if (!D_.d) pon(el('p', 'nota', D_.malD ? 'Goles y estadísticas: la fuente no responde. Se sigue intentando solo.' : 'Cargando goles y estadísticas…'), 'j');
      else if (cerro && r.dep === 'soccer' && x.l + x.v > (d.an || []).length) caja.append(el('p', 'nota', 'ESPN no publicó todos los goleadores de este juego.'));
    }
    const lj = lineasVivo(g, d.lleva, cerro, d.nom, d.eqJ); pon(lj, 'p');
    const tj = r.dep === 'basketball' ? tablaJug(g, d.box, cerro, d.nom) : null; pon(tj, 'p');
    if (!antes) { bLinea('Anotaciones', d.an); bEst(); }
    const J = d.jug || {};
    if (!tj && ((J.l || []).length || (J.v || []).length)) {
      const s = el('section', 'an-bloque'); s.append(el('h4', '', 'Los que más destacan'));
      for (const [k, nom] of [['l', g.local], ['v', g.visita]]) {
        if (!J[k].length) continue;
        s.append(conEscudo(nom, nomCorto(g, nom))); const ul = el('ul', 'viv-ju');
        for (const [n, t, q, id] of J[k]) { const li = el('li'); li.append(id ? jf(el('b', '', n), g, k, (d.nom || {})[id] || n, String(id)) : el('b', '', n), el('span', '', t)); if (q) li.title = q; ul.append(li); }
        s.append(ul);
      }
      pon(s, partes && r.ruta === 'mlb' ? 'n' : 'p');
    }
    if (partes && ver !== 'a' && caja.childElementCount === 1) caja.append(el('p', 'nota', ver === 'j' ? 'Todavía no hay jugadas.' : 'Cargando…'));
    caja.append(el('p', 'nota', cerro ? 'Terminó.' : x.susp ? 'No terminó. Si sigue, se actualiza solo.' : x.resp || Date.now() - x.t > 90e3 ? `Marcador de las ${x.resp || hhmm(new Date(x.t).toISOString())}. Se sigue intentando.` : `Se actualiza solo · ${new Date(x.t).toLocaleTimeString('es-VE', { hour: 'numeric', minute: '2-digit', second: '2-digit', timeZone: 'America/Caracas' }).replace(AMPM, '\u00a0$1m')}`));
  };
  const cajaVivo = (g) => { const c = el('div', 'viv-panel'); c.dataset.viv = g.id; VG[g.id] = g; jgDe(g); if (!VDET[g.id]) VDET[g.id] = { t: 0, d: null }; if (!VIVO[g.id]) VDET[g.id].mal = 0; pintarDetalle(c, g); lineasDeHoy(g); setTimeout(detallesVivo, 60); return c; };
  const repintarViv = (id) => { for (const q of document.querySelectorAll('.viv-panel')) if (q.dataset.viv === id && VG[id]) seguro(pintarDetalle, q, VG[id]); };
  // un juego de hoy que ya empezó sale de jugadores.json: sus líneas quedan en la foto del día
  const fotoHoy = (g) => ((FOTOS[diaDe(g)] || {}).juegos || {})[g.id] || null;
  const DIA_P = {};    // día -> { t, p }: el archivo del día se pide una vez por minuto como mucho, lo usen cuantos lo usen
  const traerFotoHoy = (g) => {
    const dia = diaDe(g), y = DIA_P[dia];
    if (fotoHoy(g)) return Promise.resolve(fotoHoy(g));
    if (!y || Date.now() - y.t > 60e3) DIA_P[dia] = { t: Date.now(), p: leerJSON(`datos/dias/${dia}.json`).then((j) => { FOTOS[dia] = j; }).catch(() => { DIA_P[dia].t = 0; }) };
    return DIA_P[dia].p.then(() => fotoHoy(g));
  };
  const lineasDeHoy = (g) => {
    if (JGF[g.id]) return;
    const f = fotoHoy(g);
    if (f) { JGF[g.id] = f.jg || null; return; }
    traerFotoHoy(g).then((q) => { if (q && q.jg) { JGF[g.id] = q.jg; repintarViv(g.id); } });
  };
  // juego terminado: el marcador se pide una sola vez (los que están en curso los trae tocVivo)
  const traerFinal = (id) => {
    const D_ = VDET[id], r = refVivo(id);
    if (!r || !D_ || D_.pide || VIVO[id]) return;
    D_.pide = true;
    leerMarcador(r).then((x) => { anotarVivo(id, x); x.finT = 0; })
      .catch(() => { D_.mal = (D_.mal || 0) + 1; return traerRespaldo().then(() => usarRespaldo(id)); })
      .then(() => { D_.pide = false; repintarViv(id); if (VIVO[id]) detallesVivo(); else setTimeout(detallesVivo, Math.min(30, 3 * D_.mal) * 1000); });
  };
  // «Ayer»: a todo juego sin final se le pregunta directo a la liga (cada minuto), esté o no en la lista de los que siguen en juego.
  // 27-dic: Águilas–Leones pasó de 4 horas, salió de esa lista y nadie volvió a preguntar cómo quedó
  const SINF = {};
  const pedirSinFinal = () => {
    if (fDia !== 'ayer' || document.hidden || !VE || !FOTOS[ayerDia()] || !FOTOS[ayerDia()].juegos) return;
    const viv = new Set(juegosEnCurso().map((g) => g.id));
    for (const { g } of Object.values(FOTOS[ayerDia()].juegos)) {
      const id = g.id, r = refVivo(id);
      if (!r || finalDe(id) || viv.has(id) || VPIDE.has(id) || Date.now() - (SINF[id] || 0) < 60e3) continue;
      SINF[id] = Date.now(); VPIDE.add(id);
      leerMarcador(r).then((x) => anotarVivo(id, x)).catch(() => traerRespaldo().then(() => usarRespaldo(id))).then(() => { VPIDE.delete(id); pintarVivos(); });
    }
  };
  const aLaVista = (n) => !!n.offsetParent && !n.closest('details:not([open])');
  const detallesVivo = () => {
    for (const c of document.querySelectorAll('.viv-panel')) {
      const id = c.dataset.viv, r = refVivo(id), x = VIVO[id], D_ = VDET[id];
      if (!x && aLaVista(c) && VG[id] && !enCurso(VG[id])) { traerFinal(id); continue; }
      if (!r || !D_ || !aLaVista(c) || !x || x.estado === 'pre' || D_.fin || Date.now() - D_.t < (r.dep === 'basketball' ? 13e3 : 28e3)) continue;   // la cancha se mueve jugada a jugada
      D_.t = Date.now();
const llega = (d) => { if (D_.d && D_.d.can && !d.can) d.can = D_.d.can; D_.d = d; D_.malD = 0; repintarViv(id); };
      leerDetalle(r, x.fin && !x.susp, (d) => { if (!D_.d) llega(d); }).then((d) => { D_.fin = x.fin && !x.susp; llega(d); })
        .catch(() => { D_.malD = (D_.malD || 0) + 1; D_.t = Date.now() - 28e3 + Math.min(27, 4 * D_.malD) * 1000; repintarViv(id); setTimeout(detallesVivo, Math.min(28, 4 * D_.malD + 1) * 1000); });
    }
  };
  let vivoAnt = '', vivoUlt = 0;
  const tocVivo = (ya) => {
    if (document.hidden || !JA || !VE) return;
    const xs = juegosEnCurso(), activos = JA.juegos.filter((g) => {   // un suspendido puede seguir (Rotherham–Rochdale, 26-dic): se mira cada 2 min
      const v = VIVO[g.id];
      return v && v.susp ? !finalAH(g) && Date.now() - new Date(g.inicio) < 6 * 3600e3 && Date.now() - v.t > 12e4 : enCurso(g) && !(v && v.fin);
    });
    const ids = xs.map((g) => g.id).join();
    if (ids !== vivoAnt) {   // empezó o terminó alguno con la página abierta: pasa solo a «En juego»
      const antes = vivoAnt; vivoAnt = ids;
      if (antes !== '' || ids) { if (fDia !== 'ayer' && !document.querySelector('#an-juegos .an-juego[open]')) seguro(pintarAnalisis); }
    }
    if (!activos.length) { seguro(pintarFranja); return; }
    // el que todavía no tiene marcador se pide cada 5 s las primeras veces
    if (!ya && Date.now() - vivoUlt < (activos.some((g) => !VIVO[g.id] && (VMAL[g.id] || 0) < 5) ? 4e3 : activos.length > 12 ? 40e3 : 14e3)) return;
    vivoUlt = Date.now();
    const porLiga = {}; for (const g of activos) { const r = refVivo(g.id); porLiga[r.ruta] = (porLiga[r.ruta] || 0) + 1; }
    for (const g of activos) {
      const id = g.id, r = refVivo(id);
      if (JUGADA[id] && Date.now() - (JUGADA[id].ok || 0) < 12e3) continue;   // con el juego abierto ya se lee lanzamiento por lanzamiento
      if (VPIDE.has(id)) continue;   // la anterior sigue en camino; se corta sola a los 8 s
      VPIDE.add(id);
      (r.ruta !== 'mlb' && porLiga[r.ruta] > 1 ? leerEnLista(r, g.inicio) : leerMarcador(r)).then((x) => sinAtras(id, r, x)).then((x) => { VMAL[id] = 0; anotarVivo(id, x); }).catch(() => {
        VMAL[id] = (VMAL[id] || 0) + 1; if (VDET[id]) VDET[id].mal = VMAL[id];
        return traerRespaldo().then(() => usarRespaldo(id));
      }).then(() => { VPIDE.delete(id); pintarVivos(); });
    }
  };
  const VPIDE = new Set(), VMAL = {};
  let pintaT = 0;
  const pintarVivos = () => {   // cada marcador se pinta al llegar, sin esperar a los demás (juntos si llegan a la vez)
    if (pintaT) return;
    pintaT = setTimeout(() => {
      pintaT = 0;
      const xs = juegosEnCurso();
      seguro(pintarFranja);
      // si uno arrancó o terminó, cambian la lista de «En vivo» y su número
      const fm = xs.map((g) => `${g.id}${(VIVO[g.id] || {}).estado}`).join();
      if (fm !== tocVivo.fm) { tocVivo.fm = fm; seguro(pintarFiltros); if (fDia === 'vivo' && !document.querySelector('#an-juegos .an-juego[open]')) seguro(pintarAnalisis); }
      for (const d of document.querySelectorAll('.an-juego[data-id], .cartel[data-viv]')) seguro(ponVivo, d);
      if (tabActual === 'radar' && PAR && (PAR.empezados || []).length) seguro(pintarRadar);   // el parley que ya empezó
      if (fDia === 'vivo') { $('#an-nota').textContent = horaVivo(); for (const d of document.querySelectorAll('#an-juegos .an-juego')) seguro(pintarMas, d); }
      for (const c of document.querySelectorAll('.viv-panel')) { const g = JA.juegos.find((q) => q.id === c.dataset.viv); if (g && aLaVista(c)) seguro(pintarDetalle, c, g); }
      detallesVivo();
    }, 120);
  };
  // la página recuerda cuándo cargó: si vuelve de estar dormida más de 15 min, se recarga; si sigue abierta y hay cuotas nuevas, avisa
  const cargada = Date.now();
  // 24-dic: Andrés siguió viendo la versión anterior porque la app se quedó abierta. Si index.html ya pide otro app.js, al volver a la
  // página se recarga sola; si la está usando, sale el botón. Una sola recarga por versión.
  const miVersion = ((document.querySelector('script[src*="app.js"]') || {}).src || '').split('v=')[1] || '';
  let verT = 0;
  const revisarVersion = (volvio) => {
    if (document.hidden || !miVersion || Date.now() - verT < 45e3) return;
    verT = Date.now();
    fetch(`index.html?t=${verT}`, { cache: 'no-store' }).then((r) => (r.ok ? r.text() : '')).then((t) => {
      const v = (t.match(/app\.js\?v=(\w+)/) || [])[1];
      if (!v || v === miVersion) return;
      let ya = ''; try { ya = sessionStorage.getItem('version'); } catch (e) { /* sin memoria */ }
      if (volvio && ya !== v) { try { sessionStorage.setItem('version', v); } catch (e) { return; } location.reload(); return; }
      let b = $('#hay-nuevo');
      if (!b) { b = el('button', 'hay-nuevo'); b.id = 'hay-nuevo'; b.type = 'button'; b.addEventListener('click', () => location.reload()); document.body.append(b); }
      b.textContent = 'Hay una versión nueva · Actualizar';
    }).catch(() => {});
  };
  const revisarNuevo = () => {
    revisarVersion(false);
    if (document.hidden || !VE) return;
    leerJSON('datos/vivo_enlaces.json').then((d) => {
      if (!d || !d.juegos) return;
      if (d.generado > VE.generado && !$('#hay-nuevo')) {
        const b = el('button', 'hay-nuevo', 'Hay cuotas nuevas · Actualizar'); b.id = 'hay-nuevo'; b.type = 'button';
        b.addEventListener('click', () => location.reload()); document.body.append(b);
      }
      VE = { generado: VE.generado, juegos: { ...VE.juegos, ...d.juegos } };
    }).catch(() => {});
  };
  const arrancarVivo = () => {
    seguro(arrancarSalud); seguro(arrancarFicha);
    const enlaces = (n) => (VE ? Promise.resolve(VE) : leerJSON('datos/vivo_enlaces.json')).then((d) => {
      VE = d; tocVivo(true);
      traerRespaldo().then(() => { if ((JA && JA.juegos ? JA.juegos : []).filter((g) => yaEmpezoG(g) && !finalAH(g) && usarRespaldo(g.id)).length) { tocVivo(true); pintarVivos(); } pedirSinFinal(); if (fDia === 'ayer') seguro(pintarAnalisis); });   // lo último publicado sale de una vez y el de ahora lo reemplaza
    }).catch(() => { if (n < 5) setTimeout(enlaces, 4000, n + 1); });
    enlaces(0);
    leerJSON('datos/tb_jugadores.json').then((d) => { TJ = d; for (const id of Object.keys(VG)) repintarViv(id); }).catch(() => {});
    setInterval(tocVivo, 5000);
    setInterval(pedirSinFinal, 15e3);
    setInterval(revisarNuevo, 5 * 60e3);
    document.addEventListener('visibilitychange', () => { if (document.hidden) return; if (Date.now() - cargada > 15 * 60e3) location.reload(); else { tocVivo(true); revisarVersion(true); } });
  };

  const leer = leerJSON;
  Promise.all([leer('datos/vitrina.json'), leer('datos/posiciones.json').catch(() => ({ ligas: [] })), leer('datos/futbol_dia.json').catch(() => null), leer('datos/precios.json').catch(() => null), leer('datos/analisis.json').catch(() => null), leer('datos/motores_eeuu.json').catch(() => null), leer('datos/juegos_analisis.json').catch(() => null), leer('datos/mercado.json').catch(() => null),
    leer('datos/jugadores.json').catch(() => null), leer('datos/analisis_historial.json').catch(() => null), leer('datos/props_resumen.json').catch(() => null), leer('datos/clima.json').catch(() => null), leer('datos/pick_dale.json').catch(() => null), leer('datos/logos.json').catch(() => null),
    leer('datos/mercados_extra_hist.json').catch(() => null), leer('datos/lvbp_abridores.json').catch(() => null),
    leer('datos/dk_splits.json').catch(() => null), leer('datos/descanso.json').catch(() => null), leer('datos/espn_extra.json').catch(() => null), leer('datos/colores.json').catch(() => null), leer('datos/tabla.json').catch(() => null), leer('datos/dinero.json').catch(() => null), leer('datos/alineaciones.json').catch(() => null), leer('datos/vivo_enlaces.json').catch(() => null), leer('datos/parley.json').catch(() => null), leer('datos/tb_extra.json').catch(() => null)])
    .then(([doc, pos, fut, pre, an, me, ja, mk, jg, ah, prs, cl, pd, lg, mxh, la, dks, dsc, exx, cols, tab, din, ali, ve, par, tbx]) => {
      VE = ve;   // antes de pintar: si no, el juego abierto de primero salía sin «En vivo»
      ALI = ali;
      PAR = par;
      TBX = tbx;
      TAB = tab;
      DIN = din;
      MXH = mxh;
      LA = la;
      DKS = dks;
      DSC = dsc;
      EXX = exx;
      COL = cols;
      PD = pd;
      LG = lg;
      PRS = prs;
      CL = cl;
      JA = ja;
      MK = mk;
      JG = jg;
      AH = ah;
      AN = an;
      ME = me;
      FUT = fut;
      PR = pre;
      D = doc;
      P = pos && Array.isArray(pos.ligas) ? pos : { ligas: [] };
      for (const n of ['picks', 'modelo', 'motores', 'previa', 'precio', 'juegos', 'filtros']) T[n] = tabla(n);
      $('#pie-fecha').textContent = `Datos del ${doc.generado}`;
      pintar();
      arrancarVivo();
    })
    .catch((e) => {
      $('#titular').textContent = 'No se pudieron cargar los datos';
      const a = $('#error');
      a.hidden = false;
      a.textContent = `No se pudo leer el archivo de datos (${e.message}). Recarga la página en unos minutos.`;
    });
})();

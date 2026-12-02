// Centro de Mando, página pública. Lee datos/vitrina.json (lo escribe el hub después de cada corrida).
(() => {
  const $ = (s) => document.querySelector(s);
  const nf = (d) => new Intl.NumberFormat('es-VE', { minimumFractionDigits: d, maximumFractionDigits: d });
  const F = {
    u: (v) => (v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + nf(2).format(Math.abs(v))),
    pct: (v, d = 0) => (v == null ? '—' : nf(d).format(v * 100) + ' %'),
    pcts: (v, d = 1) => (v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + nf(d).format(Math.abs(v) * 100) + ' %'),
    am: (v) => (v == null || v === '' ? '—' : (v > 0 ? '+' : '−') + Math.abs(Math.round(v))),
    ll: (v) => (v == null ? '—' : nf(3).format(v)),
    dia: (f) => {
      const d = new Date(String(f).slice(0, 10) + 'T12:00:00Z');
      return Number.isNaN(+d) ? String(f) : d.toLocaleDateString('es-VE', { day: 'numeric', month: 'short', timeZone: 'UTC' });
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
  const deDep = (filas) => (dep === 'Todos' ? filas : filas.filter((r) => r.deporte === dep));
  const hoy = () => new Date().toLocaleDateString('en-CA', { timeZone: 'America/Caracas' });
  const menos = (f, n) => new Date(Date.parse(f + 'T12:00:00Z') - n * 86400000).toISOString().slice(0, 10);
  const corto = (r, eq) => (r.deporte === 'LVBP' ? String(eq || '').split(' ')[0] : String(eq || ''));
  const final = (r) => {
    if (!r.marcador) return '—';
    const p = String(r.marcador).split('-');
    if (p.length !== 2 || !(r.deporte === 'NBA' || r.deporte === 'LVBP') || !r.visitante) return String(r.marcador);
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
  const el = (tag, clase, texto) => { const e = document.createElement(tag); if (clase) e.className = clase; if (texto != null) e.textContent = texto; return e; };

  // ---------- Cabecera ----------
  const pintarCabecera = () => {
    const previa = deDep(T.previa);
    const fechas = [...new Set(previa.map((r) => r.fecha))].sort();
    const dia = hoy();   // solo la jornada de hoy: lo de días anteriores vive en Resultados
    const delDia = previa.filter((r) => r.fecha === dia);
    const conf = delDia.filter((r) => r.confiable).length;
    const cuando = dia === hoy() ? 'Hoy' : dia ? `El ${F.dia(dia)}` : 'Hoy';
    const nombre = dep === 'Todos' ? '' : ` de ${dep}`;
    $('#titular').textContent = !delDia.length ? `Todavía no hay juegos${nombre} de hoy cargados` : conf ? `${cuando}: ${conf} pick${conf === 1 ? '' : 's'} confiable${conf === 1 ? '' : 's'}${nombre}` : `${cuando} no hay pick confiable${nombre}`;
    const liq = deDep(T.picks).filter((p) => p.tipo === 'PICK' && LIQ.has(p.resultado));
    const u = liq.reduce((s, p) => s + (p.unidades || 0), 0);
    $('#bajada').textContent = `${delDia.length} juego${delDia.length === 1 ? '' : 's'} evaluado${delDia.length === 1 ? '' : 's'} por el motor.` + (liq.length ? ` En la temporada, los picks reales${nombre} llevan ${F.u(u)} unidades en ${liq.length} apuestas.` : ` Todavía no hay picks reales${nombre} liquidados.`);
    if (dep === 'MLB') {
      $('#titular').textContent = 'MLB en stand-by hasta 2027';
      $('#bajada').textContent = 'No hay juegos hasta la próxima temporada. El historial de 2026 está en la pestaña Historial.';
    } else if (SOLO_PRECIO.has(dep)) {
      const vp = (PR && PR.picks ? PR.picks : []).filter((x) => x.deporte === dep && String(x.inicio || '').slice(0, 10) === dia);
      const c = vp.filter((x) => APOSTABLE.has(x.tipo)).length;
      const jj = ligasPrecio().reduce((s, l) => s + l.partidos.filter((p) => String(p.inicio || '').slice(0, 10) === dia).length, 0);
      $('#titular').textContent = c ? `Hoy: ${c} pick${c === 1 ? '' : 's'} confiable${c === 1 ? '' : 's'} de ${dep}` : jj ? `Hoy no hay pick confiable de ${dep}` : `Hoy no hay juegos de ${dep} con cuotas`;
      $('#bajada').textContent = `${jj} juego${jj === 1 ? '' : 's'} vigilado${jj === 1 ? '' : 's'} hoy contra el precio justo de Pinnacle. Detalle en la pestaña Precios.`;
    }
    return dia;
  };
  const SOLO_PRECIO = new Set(['NCAAB', 'NHL', 'NFL', 'NCAAF']);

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
      if (!n) caja.append(el('p', 'vacio', `Hoy no hay juegos de ${dep} con cuotas.`));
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
    const lados = deDep(T.precio).filter((r) => r.fecha === dia && r.p_ref != null && r.ventaja != null).sort((a, b) => Number(b.confiable) - Number(a.confiable) || b.ventaja - a.ventaja).slice(0, 8);
    llenar('#hoy-precio', lados.map((r) => ({ celdas: [r.partido, `${r.mercado} ${r.seleccion}`, { t: F.am(r.cuota_am), c: 'n' }, { t: F.pcts(r.ventaja), c: 'n ' + signo(r.ventaja) }, r.casa_ref || '—'] })), 'Ningún lado con casa de referencia hoy (la LVBP no tiene).');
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
    const picks = deDep(T.picks);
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
    const pos = P.ligas.filter((l) => dep === 'Todos' || l.deporte === dep).map((l) => l.liga);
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
  const analisisLVBP = (local, visita) => {
    const L = AN && AN.lvbp && AN.lvbp[local];
    const V = AN && AN.lvbp && AN.lvbp[visita];
    if (!L || !V) return null;
    const filas = LV_ST.map(([k, t]) => {
      const pl = proy(L[k], V[k + '_c']);
      const pv = proy(V[k], L[k + '_c']);
      return [t, n1(pl), n1(pv), n1(pl != null && pv != null ? pl + pv : null)];
    });
    return plegable('Análisis: carreras, hits, jonrones, ponches y boletos',
      tablaAn(['Proyección', corto({ deporte: 'LVBP' }, local), corto({ deporte: 'LVBP' }, visita), 'Juego'], filas),
      el('p', 'detalle', `Total de carreras promedio en sus juegos: ${corto({ deporte: 'LVBP' }, local)} ${n1(L.total_prom)}, ${corto({ deporte: 'LVBP' }, visita)} ${n1(V.total_prom)}. Últimos 5: ${forma(L.ultimos)}; ${forma(V.ultimos)}.`),
      el('p', 'nota', 'Temporada en curso, cajas oficiales de la LVBP. La proyección es el promedio entre lo que hace cada equipo y lo que permite su rival.'));
  };
  const analisisDe = (deporte, local, visita) => (deporte === 'Fútbol' ? analisisFutbol(local, visita) : deporte === 'NBA' ? analisisNBA(local, visita) : deporte === 'LVBP' ? analisisLVBP(local, visita) : null);


  // ---------------------------------------------------------------- Historial
  let hisTopeP = 50;
  let hisTopeJ = 50;
  const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
  const nomMes = (m) => `${MESES[Number(m.slice(5, 7)) - 1]} ${m.slice(0, 4)}`;
  const pintarHistorial = () => {
    const soloPrecio = SOLO_PRECIO.has(dep);
    $('#his-titulo').textContent = dep === 'Todos' ? 'Historial de todos los deportes' : `Historial de ${dep}`;
    // picks del hub y, para los deportes solo de precio, los del vigilante
    let todos = deDep(T.picks).map((p) => ({ fecha: String(p.fecha).slice(0, 10), partido: p.partido, sel: `${p.mercado === 'Moneyline' ? '' : p.mercado + ' '}${p.seleccion}`, cuota: p.cuota_am, resultado: p.resultado, u: p.unidades, real: p.tipo === 'PICK', motor: p.motor }));
    const vig = (PR && PR.picks ? PR.picks : []).filter((x) => dep === 'Todos' || x.deporte === dep)
      .map((x) => ({ fecha: String(x.inicio || x.fecha).slice(0, 10), partido: x.partido, sel: x.seleccion, cuota: x.cuota, resultado: x.resultado, u: x.unidades, real: APOSTABLE.has(x.tipo), motor: `${TIPO_PRE[x.tipo] || 'Vigilante'} · ${x.liga}` }));
    todos = todos.concat(vig).sort((a, b) => b.fecha.localeCompare(a.fecha));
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
    const deME = (ME && ME.historial ? ME.historial : []).filter((x) => x.marcador && (dep === 'Todos' || x.deporte === dep))
      .map((x) => ({ fecha: x.fecha, partido: x.partido, marcador: x.marcador, p_mod: x.gano_local ? x.p_motor : 1 - x.p_motor, fav_ok: (x.p_motor >= 0.5) === x.gano_local ? 1 : 0 }));
    const js = deDep(T.juegos).filter((j) => j.origen === 'real').concat(deME).filter((j) => sel.value === 'todos' || String(j.fecha).startsWith(sel.value)).sort((a, b) => String(b.fecha).localeCompare(a.fecha));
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
    const ds = dep === 'Todos' ? [...SOLO_PRECIO] : [dep];
    let n = 0;
    for (const d of ds) {
      for (const j of juegosME(d).filter((x) => String(x.inicio).slice(0, 10) === dia)) { caja.append(tarjetaME(d, j)); n += 1; }
    }
    return n;
  };

  // ---------------------------------------------------------------- Análisis a fondo por juego
  let JA = null;
  let anDia = null;
  const C_LOC = '#3b74d6', C_VIS = '#e0485a', C_EMP = '#6f7689';
  const NS = 'http://www.w3.org/2000/svg';
  const svgEl = (tag, at) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); return e; };

  // ---------------------------------------------------------------- Jugadores y bajas (ESPN, gratis)
  let JG = null;
  let AH = null;
  let PRS = null;
  let CL = null;             // clima por juego            // resumen del historial de altas y bajas (props)
  const PDIA = {};           // detalle por día, se baja al abrirlo
  let mhVista = 'juegos';    // juegos | altas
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
      LB: 'Apoyador', CB: 'Esquinero', S: 'Profundo', DE: 'Ala defensiva', DT: 'Tackle defensivo', FB: 'Fullback', T: 'Tackle', G: 'Guardia', C: 'Centro' },
    NHL: { C: 'Centro', LW: 'Ala izq.', RW: 'Ala der.', W: 'Ala', D: 'Defensa', G: 'Portero', F: 'Delantero' },
    LVBP: { C: 'Receptor', '1B': 'Primera base', '2B': 'Segunda base', '3B': 'Tercera base', SS: 'Campocorto', LF: 'Jardín izq.', CF: 'Jardín central',
      RF: 'Jardín der.', DH: 'Bateador designado', P: 'Lanzador', OF: 'Jardinero', IF: 'Infielder', Abridor: 'Abridor' },
  };
  POS.NCAAB = POS.NBA; POS.NCAAF = POS.NFL;
  const posTxt = (dep, p) => (p ? ((POS[dep] || {})[p] || p) : '');
  const filaBaja = (b, dep) => {
    const li = el('li', 'bj-item bj-' + b.sev);
    const top = el('div', 'bj-top');
    const nom = el('div', 'bj-nom');
    nom.append(el('b', '', b.nombre), el('span', 'bj-pos', posTxt(dep, b.pos)));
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
  const listaBajas = (bajas, dep) => {
    const ul = el('ul', 'bj-lista');
    const fuertes = bajas.filter((b) => b.sev !== 'baja');
    const menores = bajas.filter((b) => b.sev === 'baja');
    for (const b of fuertes.slice(0, 6)) ul.append(filaBaja(b, dep));
    const resto = [...fuertes.slice(6), ...menores];
    if (resto.length) {
      const li = el('li', 'bj-resto');
      const d = el('details');
      d.append(el('summary', '', `${resto.length} ${resto.length === 1 ? 'baja menor' : 'bajas menores'}`));
      const ul2 = el('ul', 'bj-lista');
      for (const b of resto.slice(0, 10)) ul2.append(filaBaja(b, dep));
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
      const c = el('div', 'bj-eq');
      const bs = x[k].bajas;
      const g = bs.filter((b) => b.sev === 'alta').length;
      const m = bs.filter((b) => b.sev === 'media').length;
      const cab = el('div', 'bj-eq-cab');
      cab.append(el('b', '', nombre), el('span', 'bj-resumen ' + (g ? 'alta' : m ? 'media' : 'ok'),
        g ? `${g} ${g === 1 ? 'grave' : 'graves'}` : m ? `${m} a tener en cuenta` : x[k].partidos ? 'Sin bajas importantes' : 'Sin datos'));
      c.append(cab);
      if (x[k].alineacion) c.append(el('p', 'bj-ali', '✓ Alineación oficial publicada'));
      if (bs.length) c.append(listaBajas(bs, dep));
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
  const GRUPO_J = { NBA: 'NBA', NCAAB: 'NCAAB', NHL: 'NHL', NFL: 'AMER', NCAAF: 'AMER', 'Fútbol': 'Fútbol', LVBP: 'LVBP' };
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
      tr.append(td0, el('td', 'n pj-proy', fmtN(st.media, k)), el('td', 'n', nf(1).format(c.linea)),
        celdaLado(c.p_mas, c.justa_mas, c.p_mas >= 0.5), celdaLado(1 - c.p_mas, c.justa_menos, c.p_mas < 0.5));
      const det = el('tr', 'pj-row-det');
      det.hidden = true;
      const tdd = el('td'); tdd.colSpan = 5;
      tdd.append(detalleLineas(st, k, f.nota));
      det.append(tdd);
      const abrir = () => { det.hidden = !det.hidden; tr.setAttribute('aria-expanded', String(!det.hidden)); tr.classList.toggle('abierta', !det.hidden); };
      tr.addEventListener('click', abrir);
      tr.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); abrir(); } });
      tb.append(tr, det);
    }
    t.append(tb);
    return t;
  };
  const bloqueJugadores = (x, dep) => {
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
        const b = el('button', '', nombre);
        b.type = 'button';
        b.setAttribute('aria-pressed', String(k === vista));
        b.addEventListener('click', () => { vista = k; pintar(); });
        seg.append(b);
      }
      cuerpo.append(seg);
      if (dep === 'LVBP') {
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
          return st ? { nombre: p.jugador, sub: [posTxt(dep, p.pos), p.nota && /solo vale|confirma/.test(p.nota) ? p.nota.split(' · ').pop() : ''].filter(Boolean).join(' · '), st, nota: p.nota } : null;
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
  const titularMercado = (j) => {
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
        li.append(el('span', '', nomLado(j, k) === 'el empate' ? 'Empate' : nomLado(j, k)),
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
      li.append(el('span', '', 'Total'), el('span', 'n', j.tot0 != null && j.tot0 !== j.tot ? `${j.tot0} → ${j.tot}` : String(j.tot)),
        el('span', 'n ' + (j.total || ''), j.total === 'sube' ? '↑' : j.total === 'baja' ? '↓' : '='));
      ul.append(li);
    }
    b.append(ul);
    const notas = [];
    if (j.volteo) notas.push('Cambió el favorito desde la apertura.');
    if (j.reciente) notas.push(`En las últimas 3 horas se movió ${Math.round(Math.abs(j.d3h) * 100)} pts hacia ${j.d3h > 0 ? nomLado(j, 'l') : nomLado(j, 'v')}.`);
    if (g && g.apostar) {
      const c = mercadoConPick(g, j);
      if (c) notas.push(c === 'a favor' ? `El mercado va a favor del pick (${g.mejor.apuesta}): buena señal.` : `Ojo: el mercado va en contra del pick (${g.mejor.apuesta}).`);
    }
    for (const n of notas) b.append(el('p', 'mk-nota', n));
    b.append(el('p', 'an-ley', `Líneas de ${j.casa || 'DraftKings'} vía ESPN. Una línea se mueve por dinero fuerte o por noticias (lesiones, alineaciones).`));
    return b;
  };
  const pct0 = (p) => `${Math.round(p * 100)} %`;
  const barraApilada = (partes, alto = 34) => {
    const b = el('div', 'an-apilada');
    b.style.height = alto + 'px';
    for (const [p, color, txt] of partes) {
      if (p <= 0) continue;
      const s = el('span', '', p >= 0.3 ? (txt || pct0(p)) : p >= 0.1 ? pct0(p) : '');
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
      s.append(svgEl('rect', { x: sx(x) + 0.5, y: H - h, width: Math.max(1, ancho - 1), height: h, fill: linea != null && x + (xs[1] - xs[0] || 1) / 2 > linea ? C_LOC : C_VIS, opacity: 0.88 }));
    }
    if (linea != null) s.append(svgEl('line', { x1: sx(linea), x2: sx(linea), y1: 0, y2: H, stroke: '#f2f4f8', 'stroke-dasharray': '4 3', 'stroke-width': 1.5 }));
    const marcas = paso0 === 1 && hist.length <= 31 ? hist.map((h) => h[0] + 0.5) : [0, 1, 2, 3, 4].map((k) => min + ((max - min) * k) / 4);
    for (const x of marcas) {
      const t = svgEl('text', { x: sx(x), y: H + 14, 'text-anchor': 'middle', class: 'an-eje' });
      t.textContent = Math.round(x);
      s.append(t);
    }
    return s;
  };
  const tablaDatos = (d) => {
    const t = el('table', 'mini an');
    const th = el('thead'); const tr = el('tr');
    d.cab.forEach((h, i) => tr.append(el('th', i ? 'n' : '', h)));
    th.append(tr); t.append(th);
    const tb = el('tbody');
    for (const f of d.filas) { const r = el('tr'); f.forEach((v, i) => r.append(el('td', i ? 'n' : '', v == null ? '—' : String(v)))); tb.append(r); }
    t.append(tb);
    const caja = el('div', 'caja'); caja.append(t);
    return [el('h5', '', d.t), caja];
  };
  // clima a la hora del juego (datos/clima.json): solo deportes al aire libre
  const bloqueClima = (g) => {
    const c = CL && CL.juegos ? CL.juegos[`${g.deporte}|${g.local}|${g.visita}|${g.inicio.slice(0, 10)}`] : null;
    const alAire = ['NFL', 'NCAAF', 'Fútbol', 'LVBP'].includes(g.deporte);
    if (!c && !alAire) return null;
    const sec = el('section', 'an-bloque cl-sec');
    sec.append(el('h4', '', 'Clima a la hora del juego'));
    if (!c) {   // deporte al aire libre sin pronóstico: se dice, no se esconde
      sec.append(el('p', 'cl-techo', 'Todavía sin pronóstico para este juego: sale hasta 50 h antes y se revisa cada hora.'));
      return sec;
    }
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

  const tarjetaAnalisis = (g) => {
    const a = el('article', 'an-card');
    const hora = g.sin_hora ? 'hora por confirmar' : hora_(g.inicio);
    const sub = g.tres ? `Favorito: ${g.favorito} ${pct0(g.p_fav)} · ${g.sub}` : `Favorito: ${g.favorito} ${pct0(g.p_fav)} · Marcador medio ${g.cod[0]} ${Math.round(g.marcador[0])} – ${Math.round(g.marcador[1])} ${g.cod[1]} · Total esperado ${nf(1).format(g.total_esp)}`;
    a.append(el('p', 'an-sub', sub));
    const m = g.mejor;
    if (m) {
      const v = el('p', 'an-veredicto ' + (g.apostar ? 'si' : 'no'), g.apostar
        ? `Apuesta con valor: ${m.apuesta} en ${m.casa} a ${m.cuota.toFixed(2)} (valor ${F.pcts(m.ev)})`
        : `Mejor valor esperado: ${m.apuesta} en ${m.casa} a ${m.cuota.toFixed(2)} (${F.pcts(m.ev)})${g.razon ? ` · ${g.razon}` : ''}`);
      a.append(v);
    }
    if (!m && g.aviso) a.append(el('p', 'an-veredicto no', g.aviso));
    const grid = el('div', 'an-grid');
    // 1. quién gana
    const q = el('section', 'an-bloque');
    q.append(el('h4', '', '¿Quién gana?'));
    for (const f of g.fuentes) {
      const fila = el('div', 'an-fila' + (f.n === 'FINAL' ? ' final' : ''));
      fila.append(el('span', 'an-et', f.n));
      const partes = f.p.length === 3
        ? [[f.p[0], C_LOC, `${pct0(f.p[0])}`], [f.p[1], C_EMP, `E ${pct0(f.p[1])}`], [f.p[2], C_VIS, `${pct0(f.p[2])}`]]
        : [[f.p[0], C_LOC, `${g.cod ? g.cod[0] : ''} ${pct0(f.p[0])}`], [1 - f.p[0], C_VIS, `${g.cod ? g.cod[1] : ''} ${pct0(1 - f.p[0])}`]];
      fila.append(barraApilada(partes, f.n === 'FINAL' ? 30 : 24));
      q.append(fila);
    }
    if (g.tres) q.append(el('p', 'an-ley', `Azul ${g.local} · gris empate · rojo ${g.visita}`));
    grid.append(q);
    const mk = mercadoDe(g.local, g.visita);
    const mv = movimientoTxt(g.local, g.visita);
    if (mk || mv) {
      const sm = el('section', 'an-bloque mk-sec');
      sm.append(el('h4', '', '¿A dónde va el mercado?'));
      if (mk) sm.append(bloqueMercado(mk, g));
      if (mv) sm.append(el('p', 'an-mov ' + mv.c, 'Pinnacle: ' + mv.t));
      grid.append(sm);
    }
    // 2. hándicap (NBA/NFL) o goles (fútbol)
    const h = el('section', 'an-bloque');
    if (g.hcp) {
      h.append(el('h4', '', `Hándicap ${g.cod[0]} ${g.hcp.linea > 0 ? '+' : ''}${g.hcp.linea}: cómo termina el margen`));
      const col = { v: C_VIS, l: C_LOC, lc: '#8fb0e8', vc: '#f0a0aa', push: C_EMP };
      h.append(barraApilada(g.hcp.tramos.map((t) => [t.p, col[t.c]]), 40));
      const ul = el('ul', 'an-leyenda');
      for (const t of g.hcp.tramos) { const li = el('li', '', `${t.n}: ${pct0(t.p)}`); li.style.setProperty('--c', col[t.c]); ul.append(li); }
      h.append(ul);
    } else if (g.tres && g.extras && g.extras.o25 != null) {
      const x = g.extras;
      h.append(el('h4', '', 'Goles'));
      for (const [t, p] of [['Más de 1.5', x.o15], ['Más de 2.5', x.o25], ['Más de 3.5', x.o35], ['Ambos anotan', x.ambos]]) {
        const fila = el('div', 'an-fila');
        fila.append(el('span', 'an-et', t));
        fila.append(barraApilada([[p, C_LOC, `sí ${pct0(p)}`], [1 - p, C_VIS, `no ${pct0(1 - p)}`]], 22));
        h.append(fila);
      }
      h.append(el('p', 'an-ley', 'Marcadores más probables: ' + x.marcadores.map((m2) => `${m2[0]} (${pct0(m2[1])})`).join(' · ')));
    } else {
      h.append(el('h4', '', 'Hándicap'));
      h.append(el('p', 'nota', 'Sin línea de hándicap cargada para este juego.'));
    }
    grid.append(h);
    // 3. total
    const t = el('section', 'an-bloque');
    if (g.tres && g.goles) {
      t.append(el('h4', '', 'Goles totales del partido (motor)'));
      t.append(histograma(g.goles, 2.5, 'goles'));
      t.append(el('p', 'an-ley', `Rojo: 2 goles o menos (${pct0(1 - g.extras.o25)}) · azul: 3 o más (${pct0(g.extras.o25)})`));
    } else if (g.total && g.total.hist) {
      t.append(el('h4', '', g.total.linea ? `Total de puntos: línea ${g.total.linea}` : 'Total de puntos'));
      t.append(histograma(g.total.hist, g.total.linea, 'puntos'));
      if (g.total.linea) {
        const r = el('p', 'an-ou');
        r.append(el('b', 'u', `UNDER ${pct0(g.total.under)}`), el('b', 'o', `OVER ${pct0(g.total.over)}`));
        t.append(r);
      }
    }
    grid.append(t);
    // 4. valor esperado
    const ve = el('section', 'an-bloque');
    ve.append(el('h4', '', 'Valor esperado (línea verde = mínimo 3 % para apostar)'));
    const lim = Math.max(0.08, ...g.valor.map((x) => Math.abs(x.ev)));
    for (const x of g.valor) {
      const fila = el('div', 'an-ev');
      fila.append(el('span', 'an-et', `${x.apuesta} · ${x.casa} ${x.cuota.toFixed(2)}`));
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
    grid.append(ve);
    a.append(grid);
    const ul = el('ul', 'an-pocas');
    for (const l of g.pocas) ul.append(el('li', '', l));
    const pocas = el('div', 'an-resumen');
    pocas.append(el('h4', '', 'En pocas palabras'), ul);
    a.append(pocas);
    const cl = bloqueClima(g);
    if (cl) a.append(cl);
    const jx = jugadoresDe(g.local, g.visita);
    if (jx) {
      const bb = bloqueBajas(jx);
      if (bb) a.append(bb);
      const bj = bloqueJugadores(jx, g.deporte);
      if (bj) a.append(bj);
    }
    if (g.datos && g.datos.length) {
      const d = el('details', 'analisis');
      d.append(el('summary', '', 'Datos de los equipos'));
      for (const x of g.datos) d.append(...tablaDatos(x));
      a.append(d);
    }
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
  const movimientoTxt = (local, visita) => {
    const p = movimientoDe(local, visita);
    if (!p) return null;
    const ls = p.lados.filter((l) => l.mov != null);
    if (!ls.length) return null;
    const desde = new Date(p.desde).toLocaleString('es-VE', { weekday: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'America/Caracas' });
    const top = [...ls].sort((a, b) => b.mov - a.mov)[0];
    if (top.mov < 0.015) return { t: `Mercado estable: Pinnacle casi no ha movido la línea (desde el ${desde})`, c: '' };
    return { t: `El mercado se mueve hacia ${top.nombre}: Pinnacle lo subió de ${pct0(top.p_apertura)} a ${pct0(top.p)} (desde el ${desde})`, c: 'sube' };
  };
  const hora_ = (iso) => new Date(iso).toLocaleString('es-VE', { weekday: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZone: 'America/Caracas' });
  const BANDERA = { 'Inglaterra': '🏴󠁧󠁢󠁥󠁮󠁧󠁿', 'España': '🇪🇸', 'Alemania': '🇩🇪', 'Italia': '🇮🇹', 'Francia': '🇫🇷', 'Países Bajos': '🇳🇱',
    'Grecia': '🇬🇷', 'Bélgica': '🇧🇪', 'Austria': '🇦🇹', 'Dinamarca': '🇩🇰', 'Argentina': '🇦🇷', 'Brasil': '🇧🇷', 'México': '🇲🇽', 'Japón': '🇯🇵',
    'Turquía': '🇹🇷', 'Portugal': '🇵🇹', 'Escocia': '🏴󠁧󠁢󠁳󠁣󠁴󠁿', 'Suiza': '🇨🇭', 'Polonia': '🇵🇱', 'Arabia Saudita': '🇸🇦',
    'Champions League': '🇪🇺', 'Europa League': '🇪🇺', 'Conference League': '🇪🇺', NFL: '🇺🇸', NBA: '🇺🇸', NCAAB: '🇺🇸', NCAAF: '🇺🇸', NHL: '🇺🇸', LVBP: '🇻🇪' };
  const bandera = (liga) => BANDERA[liga.split(' · ')[0]] || BANDERA[liga] || '';
  const yaEmpezoG = (g) => g.en_juego || (g.sin_hora ? new Date(String(g.inicio).slice(0, 10) + 'T23:59:00-04:00') : new Date(g.inicio)) < new Date();
  const filaJuego = (g) => {
    const d = el('details', 'an-juego' + (g.apostar ? ' verde' : ''));
    d.dataset.id = g.id;
    const s = el('summary', 'an-row');
    s.append(el('span', 'an-hora', g.sin_hora ? '—' : new Date(g.inicio).toLocaleTimeString('es-VE', { hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'America/Caracas' })));
    const eq = el('span', 'an-equipos');
    eq.append(el('span', g.favorito === g.local ? 'fav' : '', g.local), el('span', g.favorito === g.visita ? 'fav' : '', g.visita));
    s.append(eq);
    s.append(el('span', 'an-pfav', `${g.favorito === 'Empate' ? 'E ' : ''}${pct0(g.p_fav)}`));
    // la etiqueta dice en qué sección de Picks está el juego (CTF, Batacazo o Pick): un juego va en una sola
    const empezo = yaEmpezoG(g);
    const enPD = (PD && PD.ahora ? PD.ahora : []).find((x) => x.juego === g.id)
      || (PD && PD.hist ? Object.values(PD.hist) : []).find((h) => h.juego === g.id && h.estado !== 'retirado');
    const nomPD = enPD ? (enPD.cat === 'dale' ? 'Pick CTF' : 'Batacazo') : g.apostar ? 'Pick' : '';
    const rh = AH && AH.juegos ? AH.juegos.find((x) => x.id === g.id && x.res) : null;
    if (empezo && rh) s.append(el('span', 'an-chip', `Final ${rh.res[0]}-${rh.res[1]}${rh.prorroga ? ' (prórroga)' : ''}${nomPD ? ` · era ${nomPD}` : ''}`));
    else if (empezo) s.append(el('span', 'an-chip', nomPD ? `Ya empezó · era ${nomPD}` : 'Ya empezó'));
    else if (enPD) s.append(el('span', 'an-chip si an-' + enPD.cat, `${nomPD} · ${F.pcts(enPD.ev)}`));
    else s.append(el('span', 'an-chip ' + (g.apostar ? 'si' : g.mejor ? '' : 'nada'), g.apostar ? `Pick · ${F.pcts(g.mejor.ev)}` : g.mejor ? `Valor ${F.pcts(g.mejor.ev)}` : 'Sin cuotas'));
    d.append(s);
    d.addEventListener('toggle', () => {
      if (d.open && d.childElementCount === 1) d.append(tarjetaAnalisis(g));
    });
    return d;
  };
  let anLiga = '';   // filtro de liga en Análisis (fútbol)
  const pintarAnalisis = () => {
    const caja = $('#an-juegos');
    caja.replaceChildren();
    $('#an-dias').replaceChildren();
    if (!JA || !JA.juegos) { caja.append(el('p', 'vacio', 'Todavía no hay análisis cargados.')); return; }
    const delDep = JA.juegos.filter((g) => dep === 'Todos' || g.deporte === dep);
    // filtro por día (Ayer / Hoy / Mañana): arranca en hoy para no tener que bajar
    const fd = $('#an-dias');
    const diasAn = [...new Set(delDep.map((g) => String(g.inicio).slice(0, 10)))].sort();
    const ayer = new Date(Date.parse(hoy() + 'T12:00:00Z') - 864e5).toISOString().slice(0, 10);
    const mananaD = new Date(Date.parse(hoy() + 'T12:00:00Z') + 864e5).toISOString().slice(0, 10);
    const nomDia = (d) => (d === hoy() ? 'Hoy' : d === ayer ? 'Ayer' : d === mananaD ? 'Mañana' : F.dia(d));
    if (anDia === null || (anDia && !diasAn.includes(anDia))) anDia = diasAn.includes(hoy()) ? hoy() : (diasAn.find((d) => d > hoy()) || '');
    if (diasAn.length > 1) {
      const ch = el('div', 'chips an-dias-ch');
      ch.setAttribute('role', 'group'); ch.setAttribute('aria-label', 'Día');
      for (const [v, t] of [...diasAn.map((d) => [d, `${nomDia(d)} (${delDep.filter((g) => String(g.inicio).slice(0, 10) === d).length})`]), ['', 'Todos']]) {
        const b = el('button', '', t); b.type = 'button'; b.setAttribute('aria-pressed', String(anDia === v));
        b.addEventListener('click', () => { anDia = v; pintarAnalisis(); });
        ch.append(b);
      }
      fd.append(ch);
    }
    const todos = anDia ? delDep.filter((g) => String(g.inicio).slice(0, 10) === anDia) : delDep;
    // filtro por liga (fútbol: son muchas)
    if (dep === 'Fútbol') {
      const cuenta = new Map();
      for (const g of todos) cuenta.set(g.liga, (cuenta.get(g.liga) || 0) + 1);
      if (anLiga && !cuenta.has(anLiga)) anLiga = '';
      const lab = el('label', 'an-liga');
      lab.append(el('span', '', 'Liga'));
      const sel = document.createElement('select');
      sel.append(new Option(`Todas (${todos.length})`, ''));
      const verdesPor = (l) => todos.filter((g) => g.liga === l && g.apostar).length;
      for (const l of [...cuenta.keys()].sort((a, b) => (verdesPor(b) > 0) - (verdesPor(a) > 0) || a.localeCompare(b, 'es'))) {
        const v = verdesPor(l);
        sel.append(new Option(`${bandera(l)} ${l} (${cuenta.get(l)}${v ? ` · ${v} para apostar` : ''})`, l));
      }
      sel.value = anLiga;
      sel.addEventListener('change', () => { anLiga = sel.value; pintarAnalisis(); });
      lab.append(sel);
      fd.append(lab);
      if (anLiga) {
        const q = el('button', 'an-quitar', 'Quitar filtro');
        q.type = 'button';
        q.addEventListener('click', () => { anLiga = ''; pintarAnalisis(); });
        fd.append(q);
      }
    }
    const xs = dep === 'Fútbol' && anLiga ? todos.filter((g) => g.liga === anLiga) : todos;
    $('#an-nota').textContent = `Actualizado ${JA.generado.slice(11, 16)}. Toca un juego para ver su análisis. La etiqueta dice en qué sección de Picks está cada juego (Pick CTF, Pick o Batacazo): un juego va en una sola.`;
    if (!xs.length) {
      caja.append(el('p', 'vacio', ['NBA', 'NFL', 'Fútbol', 'LVBP', 'NCAAB', 'NCAAF', 'Todos'].includes(dep)
        ? 'No hay juegos analizados de este deporte para hoy ni mañana. Los de NBA y LVBP aparecen cuando corren sus motores con la cartelera (desde las 10:30 am).'
        : 'El análisis por juego está disponible para NBA, NFL, NCAAF, NCAAB, LVBP y fútbol.'));
      $('#titular').textContent = 'Sin juegos analizados';
      $('#bajada').textContent = '';
      return;
    }
    // todos los días, uno debajo del otro (hoy primero), y dentro de cada día por liga
    const dias = [...new Set(xs.map((g) => String(g.inicio).slice(0, 10)))].sort();
    const manana = new Date(Date.parse(hoy() + 'T12:00:00Z') + 864e5).toISOString().slice(0, 10);
    for (const dia of dias) {
      const todosDia = xs.filter((g) => String(g.inicio).slice(0, 10) === dia);
      // los que ya empezaron o terminaron van aparte, abajo y plegados: arriba solo lo que se puede apostar
      const delDia = todosDia.filter((g) => !yaEmpezoG(g));
      const jugadosDia = todosDia.filter((g) => yaEmpezoG(g));
      const cabDia = el('h2', 'an-dia');
      cabDia.append(el('span', '', nomDia(dia)),
        el('span', 'an-dia-n', `${delDia.length} por jugar${delDia.some((g) => g.apostar) ? ` · ${delDia.filter((g) => g.apostar).length} para apostar` : ''}${jugadosDia.length ? ` · ${jugadosDia.length} ya empezaron` : ''}`));
      caja.append(cabDia);
      if (!delDia.length) caja.append(el('p', 'vacio', 'No queda ningún juego por empezar este día.'));
      const ligas = new Map();
      for (const g of delDia) { if (!ligas.has(g.liga)) ligas.set(g.liga, []); ligas.get(g.liga).push(g); }
      const orden = [...ligas.keys()].sort((a, b) => (ligas.get(b).some((g) => g.apostar) - ligas.get(a).some((g) => g.apostar)) || a.localeCompare(b, 'es'));
      for (const liga of orden) {
        const grupo = el('section', 'an-grupo');
        const cab = el('h3', 'an-grupo-cab');
        cab.append(el('span', 'an-bandera', bandera(liga)), el('span', '', liga), el('span', 'an-n', String(ligas.get(liga).length)));
        grupo.append(cab);
        for (const g of ligas.get(liga)) grupo.append(filaJuego(g));
        caja.append(grupo);
      }
      if (jugadosDia.length) {
        const dj = el('details', 'an-jugados');
        dj.append(el('summary', '', `Ya empezaron o terminaron · ${jugadosDia.length}`));
        for (const g of [...jugadosDia].sort((a, b) => String(a.inicio).localeCompare(String(b.inicio)))) dj.append(filaJuego(g));
        caja.append(dj);
      }
    }
    const verdes = xs.filter((g) => g.apostar);
    $('#titular').textContent = `${xs.filter((g) => !yaEmpezoG(g)).length} juegos por jugar analizados`;
    // resumen: cada pick con su juego y la sección de Picks donde está (solo los que todavía se pueden apostar)
    const ahoraA = new Date();
    const porJugar = (g) => !g.en_juego && (g.sin_hora ? new Date(String(g.inicio).slice(0, 10) + 'T23:59:00-04:00') : new Date(g.inicio)) > ahoraA;
    const vivosPDa = (PD && PD.ahora ? PD.ahora : []).filter((x) => (dep === 'Todos' || x.deporte === dep) && xs.some((g) => g.id === x.juego) && porJugar(x));
    const idsPDa = new Set(vivosPDa.map((x) => x.juego));
    const soloPick = xs.filter((g) => g.apostar && porJugar(g) && !idsPDa.has(g.id));
    const txt = (x) => `${x.apuesta} (${x.visita} @ ${x.local})`;
    const partes = [];
    const ctfA = vivosPDa.filter((x) => x.cat === 'dale'), btA = vivosPDa.filter((x) => x.cat === 'bata');
    if (ctfA.length) partes.push(`Pick CTF: ${ctfA.map(txt).join(', ')}`);
    if (soloPick.length) partes.push(`Pick: ${soloPick.map((g) => txt({ apuesta: g.mejor.apuesta, local: g.local, visita: g.visita })).join(', ')}`);
    if (btA.length) partes.push(`Batacazo: ${btA.map(txt).join(', ')}`);
    $('#bajada').textContent = partes.length ? `${partes.join('. ')}. Están en la pestaña Picks.`
      : anDia && anDia < hoy() ? 'Estos juegos ya se jugaron: los resultados de sus picks están en Historial.'
        : 'Nada por jugar llega todavía a 3 % de valor con el respaldo del motor.';
  };
  const abrirJuego = (id) => {
    mostrar('analisis');
    let d = [...document.querySelectorAll('#an-juegos .an-juego')].find((x) => x.dataset.id === id);
    if (!d && (anLiga || anDia)) {   // los filtros lo esconden: se quitan
      anLiga = '';
      anDia = '';
      pintarAnalisis();
      d = [...document.querySelectorAll('#an-juegos .an-juego')].find((x) => x.dataset.id === id);
    }
    if (d && d.closest('details.an-jugados')) d.closest('details.an-jugados').open = true;
    if (!d) return;
    d.open = true;
    d.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  // ---------------------------------------------------------------- Pestaña Bajas
  const pintarBajas = () => {
    const caja = $('#bj-cuerpo');
    caja.replaceChildren();
    if (!JG || !JG.juegos) { caja.append(el('p', 'vacio', 'Todavía no hay datos de bajas.')); return; }
    $('#bj-nota').textContent = `Actualizado ${JG.generado.slice(11, 16)} · se revisa cada hora. NBA, NFL y NHL con su reporte de lesiones; NCAAF, NCAAB y fútbol con los jugadores clave que no jugaron sus últimos partidos, las alineaciones confirmadas (fútbol, desde 3 h antes) y titulares de noticias; la LVBP con los titulares que no jugaron sus últimos juegos (boxscores oficiales; en béisbol un bateador no frena un pick).`;
    const ahora = new Date();
    const xs = JG.juegos.filter((x) => (dep === 'Todos' || x.deporte === dep) && new Date(x.inicio) > new Date(ahora - 3 * 3600e3));
    const peso = (x) => ['l', 'v'].reduce((s2, k) => s2 + x[k].bajas.filter((b) => b.sev === 'alta').length * 10 + x[k].bajas.filter((b) => b.sev === 'media').length, 0);
    const graves = xs.filter((x) => peso(x) >= 10).sort((a, b) => a.inicio.localeCompare(b.inicio));
    const otras = xs.filter((x) => peso(x) > 0 && peso(x) < 10).sort((a, b) => a.inicio.localeCompare(b.inicio));
    const tarjeta = (x, abierta) => {
      const d = el('details', 'bj-juego' + (abierta ? ' grave' : ''));
      d.open = abierta;
      const s2 = el('summary', 'bj-cab');
      s2.append(el('span', 'an-hora', new Date(x.inicio).toLocaleString('es-VE', { weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'America/Caracas' })));
      const cen = el('span', 'mk-cen');
      const g = (JA && JA.juegos || []).find((y) => y.local === x.local && y.visita === x.visita);
      const res = ['l', 'v'].flatMap((k) => x[k].bajas.filter((b) => b.sev === 'alta').map((b) => `${b.nombre} (${b.estado.toLowerCase()})`));
      const ojo = ['l', 'v'].flatMap((k) => x[k].bajas.filter((b) => b.sev === 'media').map((b) => `${b.nombre} (${b.estado.toLowerCase()})`));
      cen.append(el('span', 'mk-partido', `${bandera(x.liga)} ${x.visita} @ ${x.local}`),
        el('span', 'mk-det', (res.length ? res : ojo).slice(0, 3).join(' · ') + ((res.length ? res : ojo).length > 3 ? ` y ${(res.length ? res : ojo).length - 3} más` : '')));
      s2.append(cen);
      const et = el('span', 'mk-etqs');
      if (g && g.mejor && g.mejor.freno_baja) et.append(el('span', 'mk-etq neg', 'Pick frenado'));
      else if (g && g.apostar) et.append(el('span', 'mk-etq pos', 'Hay pick'));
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
      caja.append(el('p', 'nota', 'Jugadores clave fuera, mariscales que no jugaron el último partido o titulares ausentes en sus últimos 2. Si el pick va con ese equipo y el motor lo ve mejor que el mercado, el pick se frena.'));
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
    if (!graves.length && !otras.length) caja.append(el('p', 'vacio', 'Sin bajas de peso en los juegos de hoy y mañana de este deporte.'));
  };

  // ---------------------------------------------------------------- Historial del motor (desde el 26-nov)
  const DEP_ORDEN = ['NBA', 'NFL', 'NCAAF', 'NCAAB', 'NHL', 'Fútbol', 'LVBP'];
  let mhTope = 40;
  // ---------------------------------------------------------------- Historial del motor: lista de todos los juegos
  let mhFiltro = 'todos';   // todos | pick | sin
  let mhLiga = '';          // '' = todas
  let mhDia = '';           // '' = todos, si no AAAA-MM-DD (Caracas)
  const diaCcs = (iso) => new Date(iso).toLocaleDateString('en-CA', { timeZone: 'America/Caracas' });
  const mhPasa = (x) => (!mhLiga || x.liga === mhLiga) && (!mhDia || diaCcs(x.inicio) === mhDia);
  const filtrosMH = (caja) => {
    const base = (AH.juegos || []).filter((x) => dep === 'Todos' || x.deporte === dep);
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
    if (mhLiga || mhDia) {
      const b = el('button', 'mh-limpiar', 'Quitar filtros'); b.type = 'button';
      b.addEventListener('click', () => { mhLiga = ''; mhDia = ''; mhTope = 40; pintarMotorHist(); });
      caj.append(b);
    }
    caja.append(caj);
    caja.append(el('p', 'nota', (mhLiga || mhDia) ? 'Los cuadros y la lista usan el filtro; los «Totales» son de todo el historial. Toca una liga en los cuadros para ver sus juegos.' : 'Toca una liga en los cuadros para ver sus juegos.'));
  };
  let mhEstado = 'jugados'; // jugados | pendientes
  const resultadoPick = (x) => {
    // califica el pick de la foto con el marcador: 'G', 'P' o 'N' (push)
    const m = x.mejor; if (!m || !m.meta || !x.res) return null;
    const [gl, gv] = x.res; const me = m.meta;
    let d;
    if (me.m === 'ml' || me.m === '1x2') return me.lado === x.gano ? 'G' : 'P';
    if (x.prorroga) return 'N'; // fútbol con prórroga: el total y el hándicap a los 90' no se saben
    if (me.m === 'hcp') { d = gl - gv + me.linea; d = me.lado === 'l' ? d : -d; }
    else if (me.m === 'tot') d = (gl + gv - me.linea) * (me.lado === 'o' ? 1 : -1);
    else return null;
    return d > 0 ? 'G' : d < 0 ? 'P' : 'N';
  };
  const probs = (x, p) => (x.tres ? p : [p[0], 1 - p[0]]);
  // Los tipos son excluyentes: un juego con Pick CTF o Batacazo (vigente o ya jugado) no cuenta como «Pick»
  const juegosPD = () => new Set([...(PD && PD.hist ? Object.values(PD.hist) : []).filter((h) => h.estado !== 'retirado' && h.juego).map((h) => h.juego),
    ...(PD && PD.ahora ? PD.ahora : []).filter((x) => x.juego).map((x) => x.juego)]);
  // Pick CTF y Batacazo por tarjeta de juego (los retirados antes del juego no cuentan)
  const pdDeJuego = () => {
    const o = {};
    for (const h of PD && PD.hist ? Object.values(PD.hist) : []) {
      if (!h.juego || h.estado === 'retirado') continue;
      (o[h.juego] = o[h.juego] || []).push(h);
    }
    return o;
  };
  const listaMH = (caja) => {
    const base = (AH.juegos || []).filter((x) => (dep === 'Todos' || x.deporte === dep) && mhPasa(x));
    const jugados = base.filter((x) => x.res);
    const hace6 = Date.now() - 6 * 3600e3;   // sin marcador y empezado hace rato = sin resultado todavía: no es «por jugarse»
    const pend = base.filter((x) => !x.res && new Date(x.inicio) > hace6).sort((a, b) => a.inicio.localeCompare(b.inicio));
    const fuente = mhEstado === 'jugados' ? jugados : pend;
    const pdJ = juegosPD();
    const conPick = (x) => x.apostar && x.mejor && !pdJ.has(x.id);
    const pdDe = pdDeJuego();
    const conCat = (x, k) => (pdDe[x.id] || []).some((h) => h.cat === k);
    const FILTRO = { todos: () => true, pick: conPick, dale: (x) => conCat(x, 'dale'), bata: (x) => conCat(x, 'bata'), sin: (x) => !conPick(x) && !(pdDe[x.id] || []).length };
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
    for (const [v, t] of [['todos', `Todos (${fuente.length})`], ['dale', `Pick CTF (${n('dale')})`], ['pick', `Pick (${n('pick')})`], ['bata', `Batacazo (${n('bata')})`], ['sin', `Sin pick (${n('sin')})`]]) {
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
      const pk = lista.filter(conPick).map((x) => [x, resultadoPick(x)]).filter(([, r]) => r);
      if (pk.length) {
        const g = pk.filter(([, r]) => r === 'G').length, pp = pk.filter(([, r]) => r === 'P').length;
        const u = pk.reduce((s2, [x, r]) => s2 + (r === 'G' ? x.mejor.cuota - 1 : r === 'P' ? -1 : 0), 0);
        txt += ` Picks (aparte: suelen ir al que paga más, no al favorito): ${g} ganados, ${pp} perdidos, ${F.u(u)} u.`;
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
      iz.append(el('div', 'pk-f1', x.res ? `${x.visita} ${x.res[1]} – ${x.res[0]} ${x.local}` : `${x.visita} @ ${x.local}`),
        el('div', 'pk-f2', `${F.dia(x.inicio)} · ${x.liga || x.deporte}`),
        el('div', 'pk-f2', conPick(x) ? `Pick: ${x.mejor.apuesta} · favorito ${nomk} ${pct0(Math.max(...pf))}${favTxt ? ` (${favTxt})` : ''}`
          : `Favorito ${nomk} ${pct0(Math.max(...pf))}${favTxt ? ` (${favTxt})` : ''}`));
      const de = el('div', 'pk-de mh-etqs');
      for (const h of pdDe[x.id] || []) {
        const nm = h.cat === 'dale' ? 'CTF' : 'Batacazo';
        const rr = h.resultado;
        de.append(el('span', 'mk-etq mh-' + h.cat + ' ' + (rr === 'GANADO' ? 'pos' : rr === 'PERDIDO' ? 'neg' : ''),
          rr === 'GANADO' ? `${nm} ganado` : rr === 'PERDIDO' ? `${nm} perdido` : rr === 'PUSH' || rr === 'NULO' ? `${nm} nulo` : `${nm} por jugar`));
      }
      if (conPick(x)) {
        de.append(el('span', 'mk-etq ' + (r === 'G' ? 'pos' : r === 'P' ? 'neg' : ''), r === 'G' ? 'Pick ganado' : r === 'P' ? 'Pick perdido' : r === 'N' ? 'Pick nulo' : 'Pick por jugar'));
      } else if (x.res) {
        de.append(el('span', 'mk-etq ' + (favk === x.gano ? 'pos' : 'neg'), favk === x.gano ? 'Favorito acertó' : 'Favorito falló'));
      }
      s2.append(iz, de);
      d.append(s2);
      // detalle: quién gana según cada fuente
      const det = el('div', 'mh-det');
      const t = el('table', 'pj-tabla');
      const th = el('tr'); th.append(el('th', '', ''));
      const nombres = { l: x.local, e: 'Empate', v: x.visita };
      for (const k2 of [...lados].reverse()) th.append(el('th', 'n', nombres[k2]));   // mismo orden que el marcador: visita, local
      const thead = el('thead'); thead.append(th); t.append(thead);
      const tb = el('tbody');
      const fila = (nom, p) => { if (!p) return; const tr = el('tr'); tr.append(el('td', '', nom)); for (const v of [...probs(x, p)].reverse()) tr.append(el('td', 'n', pct0(v))); tb.append(tr); };
      fila('Mercado', x.pm);
      for (const [nm, p] of x.mot || []) fila(nm, p);
      fila('Pronóstico final', x.pf);
      t.append(tb); det.append(t);
      const extra = [];
      if (x.marc) extra.push(`Marcador esperado ${nf(1).format(x.marc[1])} – ${nf(1).format(x.marc[0])}`);
      if (x.xg) extra.push(`Goles esperados ${nf(2).format(x.xg[1])} – ${nf(2).format(x.xg[0])}`);
      if (x.tot_linea != null && x.tot_esp != null) extra.push(`Total esperado ${nf(1).format(x.tot_esp)} (línea ${nf(1).format(x.tot_linea)})`);
      if (extra.length) det.append(el('p', 'mh-extra', extra.join(' · ')));
      if (x.mejor) {
        det.append(el('p', 'mh-extra' + (conPick(x) ? ' fuerte' : ''), `${conPick(x) ? 'Pick' : 'Mejor valor (no se apostó)'}: ${x.mejor.apuesta} a ${x.mejor.cuota.toFixed(2)}${x.mejor.casa ? ' en ' + x.mejor.casa : ''} · prob. ${pct0(x.mejor.p)} · valor ${F.pcts(x.mejor.ev)}${conPick(x) && r ? ' · ' + ({ G: 'ganado', P: 'perdido', N: 'nulo' })[r] : ''}`));
      }
      for (const h of pdDe[x.id] || []) {
        det.append(el('p', 'mh-extra fuerte', `${h.cat === 'dale' ? 'Pick CTF' : 'Batacazo'} (${TIPO_PD[h.tipo].toLowerCase()}): ${h.apuesta} a ${h.primero.cuota.toFixed(2)} en ${h.casa} · prob. ${pct0(h.primero.p)} · valor ${F.pcts(h.primero.ev)}${h.unidades != null ? ` · ${F.u(h.unidades)} u` : ''}`));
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
  const statsGrupo = (xs) => {
    const pdJ = juegosPD();
    const o = { n: xs.length, fin: 0, nm: 0, mer: 0, nmo: 0, mot: 0, pk: 0, g: 0, p: 0, u: 0 };
    for (const x of xs) {
      if (favDe(x, x.pf) === x.gano) o.fin += 1;
      if (x.pm) { o.nm += 1; if (favDe(x, x.pm) === x.gano) o.mer += 1; }
      const mp = motorP(x);
      if (mp) { o.nmo += 1; if (favDe(x, mp) === x.gano) o.mot += 1; }
      if (x.apostar && x.mejor && !pdJ.has(x.id)) {
        const r = resultadoPick(x);
        if (r) { o.pk += 1; if (r === 'G') { o.g += 1; o.u += x.mejor.cuota - 1; } else if (r === 'P') { o.p += 1; o.u -= 1; } }
      }
    }
    return o;
  };
  // todas las apuestas calificadas (CTF, Pick, Batacazo) con su día de Caracas, con los filtros de deporte, liga y día
  const apuestasCalificadas = () => {
    const pdJ = juegosPD();
    const out = [];
    for (const h of PD && PD.hist ? Object.values(PD.hist) : []) {
      if (h.estado === 'retirado' || !['GANADO', 'PERDIDO', 'PUSH', 'NULO'].includes(h.resultado)) continue;
      if (!(dep === 'Todos' || h.deporte === dep) || !mhPasa(h)) continue;
      out.push({ dia: diaCcs(h.inicio), tipo: h.cat, r: h.resultado === 'GANADO' ? 'G' : h.resultado === 'PERDIDO' ? 'P' : 'E', u: h.unidades || 0 });
    }
    for (const x of AH && AH.juegos ? AH.juegos : []) {
      if (!x.res || !x.apostar || !x.mejor || pdJ.has(x.id) || !(dep === 'Todos' || x.deporte === dep) || !mhPasa(x)) continue;
      const r = resultadoPick(x);
      if (!r) continue;
      out.push({ dia: x.sin_hora ? String(x.inicio).slice(0, 10) : diaCcs(x.inicio), tipo: 'pick', r, u: r === 'G' ? x.mejor.cuota - 1 : r === 'P' ? -1 : 0 });
    }
    return out;
  };
  const cuadroPorDia = (caja) => {
    const xs = apuestasCalificadas();
    caja.append(el('h3', 'pk-tit', '2 · Por día'));
    caja.append(el('p', 'nota', 'Récord y unidades de cada día (hora de Caracas), con 1 unidad por apuesta. Cada apuesta cuenta en un solo tipo.'));
    if (!xs.length) { caja.append(el('p', 'vacio', 'Todavía no hay apuestas calificadas con estos filtros.')); return; }
    const t = el('table', 'mh-tabla'); const th = el('thead'); const tr0 = el('tr');
    for (const [h, cl] of [['Día', ''], ['CTF', 'n'], ['Pick', 'n'], ['Batacazo', 'n'], ['Total', 'n'], ['Unidades', 'n']]) tr0.append(el('th', cl, h));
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
      const u = ys.reduce((a, y) => a + y.u, 0);
      const g = ys.filter((y) => y.r === 'G').length, p = ys.filter((y) => y.r === 'P').length;
      tr.append(el('td', '', nom), celda(ys.filter((y) => y.tipo === 'dale')), celda(ys.filter((y) => y.tipo === 'pick')), celda(ys.filter((y) => y.tipo === 'bata')),
        el('td', 'n', `${g}-${p}`), el('td', 'n ' + signo(u), F.u(u)));
      tb.append(tr);
    };
    for (const d of [...new Set(xs.map((y) => y.dia))].sort().reverse()) fila(F.dia(d), xs.filter((y) => y.dia === d));
    fila('Total', xs, 'mh-total');
    t.append(tb);
    const cj = el('div', 'caja mh-caja'); cj.append(t); caja.append(cj);
  };
  // cuadro 1: récord por tipo de pick (Pick CTF por fuente, Pick y Batacazo), con los filtros de liga y día
  let mhTipoSel = null;   // tipo de pick abierto en el cuadro 1
  const cuadroTipos = (caja, picksJug) => {
    const pd = (PD && PD.hist ? Object.values(PD.hist) : []).filter((h) => h.estado !== 'retirado' && (dep === 'Todos' || h.deporte === dep) && mhPasa(h));
    const liq = (xs) => xs.filter((h) => ['GANADO', 'PERDIDO', 'PUSH', 'NULO'].includes(h.resultado));
    const fila = (nom, xs, sub) => {
      const l = liq(xs);
      const g = l.filter((h) => h.resultado === 'GANADO').length, p = l.filter((h) => h.resultado === 'PERDIDO').length;
      const u = l.reduce((s2, h) => s2 + (h.unidades || 0), 0);
      const c = l.filter((h) => h.clv != null);
      return { nom, sub, n: xs.length, l: l.length, g, p, u, clv: c.length ? c.reduce((s2, h) => s2 + h.clv, 0) / c.length : null };
    };
    const D = pd.filter((h) => h.cat === 'dale');
    const abiertoCTF = String(mhTipoSel || '').startsWith('dale');
    const filas = [{ ...fila('Pick CTF', D), clave: 'dale', xs: D, desplegable: true }];
    // el desglose por fuente (precio, viento, jugador) solo se ve al tocar Pick CTF
    if (abiertoCTF) for (const t of ['precio', 'viento', 'jugador']) { const xs = D.filter((h) => h.tipo === t); if (xs.length) filas.push({ ...fila(`· ${TIPO_PD[t].toLowerCase()}`, xs, true), clave: 'dale:' + t, xs }); }
    // Pick: del historial del motor (mismo cálculo que el cuadro 2)
    const rp = picksJug.map((x) => [x, resultadoPick(x)]).filter(([, r]) => r);
    const gP = rp.filter(([, r]) => r === 'G').length, pP = rp.filter(([, r]) => r === 'P').length;
    const uP = rp.reduce((s2, [x, r]) => s2 + (r === 'G' ? x.mejor.cuota - 1 : r === 'P' ? -1 : 0), 0);
    filas.push({ nom: 'Pick', n: picksJug.length, l: rp.length, g: gP, p: pP, u: uP, clv: null, clave: 'pick' });
    const BT = pd.filter((h) => h.cat === 'bata');
    filas.push({ ...fila('Batacazo', BT), clave: 'bata', xs: BT });
    // los que se cayeron antes del juego: no cuentan, pero se muestra qué habría pasado (solo el neto)
    const CA = (PD && PD.hist ? Object.values(PD.hist) : []).filter((h) => h.estado === 'retirado' && (dep === 'Todos' || h.deporte === dep) && mhPasa(h));
    if (CA.length) filas.push({ ...fila('Caídos (no cuentan)', CA), clave: null, caidos: true });
    caja.append(el('h3', 'pk-tit', '1 · Por tipo de pick'));
    caja.append(el('p', 'nota', 'Una unidad por pick, con la cuota a la que apareció. «Cierre»: cuánto mejor fue esa cuota que el precio justo de Pinnacle justo antes del juego (positivo = se tomó buen precio). Pick CTF y Batacazo se registran desde el 29 de noviembre. «Caídos»: picks sugeridos que se retiraron antes del juego; no cuentan, se muestra qué habría pasado con la cuota a la que aparecieron.'));
    const t = el('table', 'mh-tabla'); const th = el('thead'); const tr0 = el('tr');
    for (const [h, cl] of [['Tipo', ''], ['Picks', 'n'], ['Récord', 'n'], ['Unidades', 'n'], ['Rend.', 'n'], ['Cierre', 'n']]) tr0.append(el('th', cl, h));
    th.append(tr0); t.append(th);
    const tb = el('tbody');
    for (const f of filas) {
      if (f.caidos) {
        const tr = el('tr', 'mh-caidos');
        tr.append(el('td', '', f.nom), el('td', 'n', f.l < f.n ? `${f.l}/${f.n}` : String(f.n)), el('td', 'n', f.l ? `${f.g}-${f.p}` : '—'),
          el('td', 'n', f.l ? F.u(f.u) : '—'), el('td', 'n', f.l ? F.pcts(f.u / f.l) : '—'), el('td', 'n', '—'));
        tb.append(tr);
        continue;
      }
      const tr = el('tr', (f.sub ? 'mh-liga' : 'mh-tipo-' + (f.nom === 'Pick CTF' ? 'dale' : f.nom === 'Batacazo' ? 'bata' : 'pick')) + ' mh-clic' + (mhTipoSel === f.clave ? ' mh-sel' : ''));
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
    const sel = filas.find((f) => f.clave === mhTipoSel);
    if (!sel) { caja.append(el('p', 'nota', 'Toca un tipo para ver sus apuestas una por una.')); return; }
    const box = el('div', 'mh-tipo-lista'); box.id = 'mh-tipo-lista';
    const RES = { GANADO: 'Ganado', PERDIDO: 'Perdido', PUSH: 'Nulo', NULO: 'Nulo' };
    const filaAp = (dia, partido, apuesta, cuota, r, u, id) => {
      const f2 = el('div', 'pk-fila' + (id ? ' mh-clic' : ''));
      const iz = el('div', '');
      iz.append(el('div', 'pk-f1', `${apuesta} · ${cuota.toFixed(2)}`), el('div', 'pk-f2', `${F.dia(dia)} · ${partido}`));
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
        const r = resultadoPick(x);
        const m = x.mejor;
        const marc = x.res ? ` · ${x.res[1]}-${x.res[0]}` : '';
        filaAp(x.sin_hora ? String(x.inicio).slice(0, 10) : diaCcs(x.inicio), `${x.visita} @ ${x.local}${marc}`, m.apuesta, m.cuota,
          r === 'G' ? 'Ganado' : r === 'P' ? 'Perdido' : r === 'E' ? 'Nulo' : 'Pendiente', r === 'G' ? m.cuota - 1 : r === 'P' ? -1 : r === 'E' ? 0 : null, x.id);
        n++;
      }
    } else {
      box.append(el('h3', 'pk-tit', `Apuestas · ${sel.nom.replace('· ', 'Pick CTF · ')} (${sel.xs.length})`));
      for (const h of [...sel.xs].sort((a, b) => String(b.inicio).localeCompare(String(a.inicio)))) {
        const marc = h.marcador ? ` · ${h.marcador.split('-').reverse().join('-')}` : h.real != null ? ` · hizo ${h.real}` : '';
        filaAp(diaCcs(h.inicio), `${h.visita} @ ${h.local}${marc}`, h.apuesta, h.primero.cuota,
          RES[h.resultado] || (h.estado === 'vivo' ? 'Por jugar' : 'Pendiente'), h.unidades, juegoDePD(h));
        n++;
      }
    }
    if (!n) box.append(el('p', 'vacio', 'No hay apuestas de este tipo con estos filtros.'));
    caja.append(box);
  };
  const tablasResumen = (caja) => {
    const jug = (AH.juegos || []).filter((x) => x.res && (dep === 'Todos' || x.deporte === dep) && mhPasa(x));
    if (!jug.length) { cuadroTipos(caja, []); cuadroPorDia(caja); caja.append(el('p', 'vacio', 'No hay juegos jugados con estos filtros.')); return; }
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
    if (dep === 'Todos') grupos.push({ nom: 'Total', xs: jug, total: true });
    const pctT = (a2, n) => (n ? pct0(a2 / n) : '—');
    const cuadro = (titulo, nota, filtro, cols) => {
      caja.append(el('h3', 'pk-tit', titulo));
      if (nota) caja.append(el('p', 'nota', nota));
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
            mhLiga = g.clave; mhTope = 40; pintarMotorHist();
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
    const pdJ = juegosPD();
    const conPick = (x) => x.apostar && x.mejor && !pdJ.has(x.id);
    cuadroTipos(caja, jug.filter(conPick));
    cuadroPorDia(caja);
    cuadro('3 · Picks', 'Solo los juegos donde hubo pick (apuesta verde) que no fueron Pick CTF ni Batacazo. Unidades a 1 u por pick con la cuota del momento.', conPick, colsPicks);
    cuadro('4 · Solo análisis del motor', 'Juegos que el motor evaluó sin dar pick. «Final», «Mercado» y «Motor»: cuántas veces acertó el favorito de cada uno. Entre paréntesis, en cuántos juegos hubo dato (algunas ligas solo tienen precio, sin motor).', (x) => !conPick(x), colsAciertos);
    cuadro('5 · Todos juntos', 'Los dos anteriores sumados.', () => true, [...colsAciertos, ['Picks', (o) => (o.pk ? `${o.g}-${o.p}` : '—')], ['Unid.', (o) => (o.pk ? F.u(o.u) : '—'), (o) => (o.pk ? signo(o.u) : '')]]);
  };

  // ---------------------------------------------------------------- Historial de altas y bajas (props y totales)
  let alLiga = '';
  let alDia = '';
  let alTope = 40;
  const pintarAltas = (caja) => {
    $('#mh-nota').textContent = 'Altas y bajas del partido (puntos, goles, carreras) y de las apuestas por jugador: todo se guarda antes del juego y se califica con el resultado.';
    const C = PRS ? PRS.cols : [];
    const I = Object.fromEntries(C.map((c, i) => [c, i]));
    const filasP = (PRS ? PRS.filas : []).filter((r) => dep === 'Todos' || r[I.deporte] === dep);
    // alta o baja del partido (puntos, goles, carreras): del historial de juegos
    const totDe = (x) => {
      const t = x.tot || {};
      return { linea: t.linea != null ? t.linea : x.tot_linea, p: t.p_alta != null ? t.p_alta : x.p_over, esp: t.esp != null ? t.esp : x.tot_esp, fuente: t.fuente };
    };
    const tots = (AH && AH.juegos ? AH.juegos : []).filter((x) => x.res && (dep === 'Todos' || x.deporte === dep)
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
      if (nota) caja.append(el('p', 'nota', nota));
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
    const UNI = { NBA: 'puntos', NCAAB: 'puntos', NFL: 'puntos', NCAAF: 'puntos', 'Fútbol': 'goles', LVBP: 'carreras', NHL: 'goles' };
    const totJ = T2.filter((x) => !x.prorroga).map((x) => {
      const t = totDe(x); const real = x.res[0] + x.res[1];
      const conLinea = t.linea != null && t.p != null && real !== t.linea;
      const alta = conLinea ? t.p >= 0.5 : null;
      return { x, t, real, conLinea, alta, pl: conLinea ? (alta ? t.p : 1 - t.p) : null, ok: conLinea ? (real > t.linea) === alta : null };
    });
    if (totJ.length) {
      caja.append(el('h3', 'pk-tit', 'Altas y bajas del partido'));
      caja.append(el('p', 'nota', `Para cada juego: la línea de total (${'puntos, goles o carreras'}) de la casa o del mercado, lo que esperaba el motor y si iba Alta o Baja. «Acertó»: cuántas veces pasó el lado que el motor veía más probable; «Decía»: la probabilidad promedio que le daba. «Error»: cuánto se alejó en promedio el total esperado del real.`));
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
        iz.append(el('div', 'pk-f1', `${x.visita} ${x.res[1]} – ${x.res[0]} ${x.local}`),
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
      for (const k2 of [...new Set(xs.map((r) => r[I.k]))]) est.push({ nom: `${dep === 'Todos' ? d2 + ' · ' : ''}${CORTO[k2] || k2}`, o: sumar(xs.filter((r) => r[I.k] === k2)) });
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
      const js = Object.values(doc.juegos || {}).filter((g) => g.estado === 'final' && (dep === 'Todos' || g.deporte === dep) && (!alLiga || g.liga === alLiga))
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
        iz.append(el('div', 'pk-f1', `${g.visita} @ ${g.local}`), el('div', 'pk-f2', `${g.liga} · ${filas.length} líneas`));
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

  const pintarMotorHist = () => {
    const caja = $('#mh-cuerpo');
    caja.replaceChildren();
    const vs = el('div', 'pj-seg mh-vista');
    for (const [v, t] of [['juegos', 'Juegos y picks'], ['altas', 'Altas y bajas']]) {
      const b = el('button', '', t); b.type = 'button'; b.setAttribute('aria-pressed', String(v === mhVista));
      b.addEventListener('click', () => { mhVista = v; pintarMotorHist(); });
      vs.append(b);
    }
    caja.append(vs);
    if (mhVista === 'altas') { pintarAltas(caja); return; }
    if (!AH || !AH.resumen) { caja.append(el('p', 'vacio', 'El historial del motor se está armando.')); return; }
    const R = dep === 'Todos' ? AH.resumen.todos : AH.resumen.deportes[dep];
    const juegos = (AH.juegos || []).filter((x) => x.res && (dep === 'Todos' || x.deporte === dep));
    $('#mh-nota').textContent = `Desde el ${F.dia(AH.desde)} (la plataforma nueva). Cada juego se guarda con lo que decían el mercado, los motores y el final ANTES de empezar, y se califica con el marcador final. Actualizado ${AH.generado.slice(11, 16)}.`;
    if (!R || !R.n) {
      caja.append(el('p', 'vacio', 'Todavía no hay juegos calificados de este deporte.'));
      return;
    }
    filtrosMH(caja);
    // primero los cuadros por deporte y liga (picks, solo análisis, todos)
    tablasResumen(caja);
    caja.append(el('h3', 'pk-tit', mhDia ? `Totales del ${F.dia(mhDia + 'T12:00-04:00')}` : 'Totales'));
    // días a la mano para los totales (mismo filtro de día que arriba)
    const diasT = [...new Set((AH.juegos || []).filter((x) => x.res && (dep === 'Todos' || x.deporte === dep)).map((x) => diaCcs(x.inicio)))].sort().reverse();
    const chT = el('div', 'chips mh-dias-tot');
    chT.setAttribute('role', 'group'); chT.setAttribute('aria-label', 'Día de los totales');
    for (const [v, t] of [['', 'Todos'], ...diasT.map((d2) => [d2, F.dia(d2 + 'T12:00-04:00')])]) {
      const b = el('button', '', t); b.type = 'button'; b.setAttribute('aria-pressed', String(mhDia === v));
      b.addEventListener('click', () => { mhDia = v; mhTope = 40; pintarMotorHist(); const h = [...document.querySelectorAll('#mh-cuerpo h3.pk-tit, h3.pk-tit')].find((x) => x.textContent.startsWith('Totales')); if (h) h.scrollIntoView({ block: 'start' }); });
      chT.append(b);
    }
    caja.append(chT);
    // KPIs (con los filtros de liga y día)
    const jf = juegos.filter(mhPasa);
    const k = el('div', 'mh-kpis');
    const kpi = (t, v, d, cl = '') => { const b = el('div', 'mh-kpi ' + cl); b.append(el('span', 'mh-k-t', t), el('b', '', v), el('span', 'mh-k-d', d)); k.append(b); };
    const ap = apuestasCalificadas();
    if (ap.length) {
      const g = ap.filter((y) => y.r === 'G').length, p = ap.filter((y) => y.r === 'P').length, u = ap.reduce((a, y) => a + y.u, 0);
      kpi('Todas las apuestas (CTF + Pick + Batacazo)', `${g}-${p}`, `${F.u(u)} u · rendimiento ${F.pcts(u / ap.length)} · ${ap.length} calificadas`, u >= 0 ? 'pos' : 'neg');
    } else kpi('Apuestas', 'Sin resultados', 'todavía no hay apuestas calificadas');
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
      caja.append(el('p', 'nota', 'Barra clara: lo que decía el pronóstico final para su favorito. Barra de color: lo que pasó. Si se parecen, las probabilidades son honestas.'));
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
  const UMBRAL_TOT = { NBA: 3, NCAAB: 3, NFL: 2, NCAAF: 2.5, NHL: 0.5, 'Fútbol': 0.5 };
  const filaMercado = (j, detalle) => {
    const f = el('details', 'mk-fila');
    const s = el('summary', 'mk-row');
    const g = (JA && JA.juegos || []).find((x) => x.local === (j.n_local || j.local) && x.visita === (j.n_visita || j.visita));
    s.append(el('span', 'an-hora', new Date(j.inicio).toLocaleString('es-VE', { weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'America/Caracas' })));
    const cen = el('span', 'mk-cen');
    cen.append(el('span', 'mk-partido', `${bandera(j.liga)} ${j.n_visita || j.visita} @ ${j.n_local || j.local}`), el('span', 'mk-det', detalle));
    s.append(cen);
    const etq = [];
    if (j.volteo) etq.push(['Cambió el favorito', 'alerta']);
    if (j.reciente) etq.push(['Se mueve ahora', 'ahora']);
    if (g && g.apostar) {
      const cm = mercadoConPick(g, j);
      etq.push([cm === 'en contra' ? 'Pick en contra' : cm === 'a favor' ? 'Pick a favor' : 'Hay pick', cm === 'en contra' ? 'neg' : 'pos']);
    }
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
    const xs = MK.juegos.filter((j) => (dep === 'Todos' || j.deporte === dep) && new Date(j.inicio) > ahora);
    $('#mk-nota').textContent = `Actualizado ${MK.generado.slice(11, 16)} · se revisa cada media hora. Líneas de DraftKings (vía ESPN): apertura contra ahora, y nuestras fotos para lo que se mueve en las últimas 3 horas.`;
    const seccion = (titulo, nota, lista, detalle) => {
      if (!lista.length) return;
      caja.append(el('h3', 'pk-tit', `${titulo} · ${lista.length}`));
      if (nota) caja.append(el('p', 'nota', nota));
      const g = el('div', 'an-grupo');
      for (const j of lista) g.append(filaMercado(j, detalle(j)));
      caja.append(g);
    };
    const conDir = (j) => `Se fue con ${nomLado(j, j.hacia)}${j.p0 && j.p ? `: ${pct0(j.p0[j.hacia])} → ${pct0(j.p[j.hacia])}` : ''}${j.dhcp ? ` · hándicap ${hcpTxt(j.hcp0)} → ${hcpTxt(j.hcp)}` : ''}`;
    const fuertes = xs.filter((j) => j.fuerte && j.hacia).sort((a, b) => (b.dp || 0) - (a.dp || 0));
    seccion('Movimientos fuertes', 'Donde más se movió la línea desde que abrió: cambió el favorito, 4 puntos o más de probabilidad o un salto grande del hándicap. Es la mejor pista gratis de dónde entró el dinero fuerte (o una noticia).', fuertes, conDir);
    const ahoraMov = xs.filter((j) => j.reciente).sort((a, b) => Math.abs(b.d3h) - Math.abs(a.d3h));
    seccion('Se está moviendo ahora', 'Cambios de 2 puntos o más en las últimas 3 horas, según nuestras fotos de cada media hora.', ahoraMov,
      (j) => `${Math.round(Math.abs(j.d3h) * 100)} pts hacia ${j.d3h > 0 ? nomLado(j, 'l') : nomLado(j, 'v')} en 3 horas`);
    const tots = xs.filter((j) => j.dtot && Math.abs(j.dtot) >= (UMBRAL_TOT[j.deporte] || 99)).sort((a, b) => Math.abs(b.dtot) - Math.abs(a.dtot));
    seccion('Totales que se movieron', 'El total sube cuando el mercado espera más puntos o goles (y baja con lesiones de anotadores, clima o ritmo lento).', tots,
      (j) => `Total ${j.tot0} → ${j.tot} (${j.dtot > 0 ? 'sube' : 'baja'} ${Math.abs(j.dtot)})`);
    if (!fuertes.length && !ahoraMov.length && !tots.length) caja.append(el('p', 'vacio', 'Nada se ha movido con fuerza en los juegos de hoy y mañana de este deporte.'));
    const resto = xs.filter((j) => !j.fuerte && !j.reciente);
    if (resto.length) caja.append(el('p', 'nota', `${resto.length} juegos más sin movimientos fuertes (su detalle está en la tarjeta de Análisis de cada juego).`));
  };

  // ---------------------------------------------------------------- Picks
  const cuotaTxt = (d) => `${d.toFixed(2)} (${F.am(decAm(d))})`;
  let PD = null;             // Pick CTF y Batacazo (datos/pick_dale.json)
  let pkCat = 'dale';        // resultados: dale | pick | bata
  const TIPO_PD = { precio: 'Precio', viento: 'Viento', jugador: 'Jugador' };
  const tipoEtq = (x) => (x.tipo === 'jugador' ? 'Jugador · en prueba' : TIPO_PD[x.tipo] || x.tipo);
  const pdLista = () => (PD && PD.hist ? Object.values(PD.hist) : []);
  // tarjeta de juego para un pick de jugador (no trae id de tarjeta): por equipos y día
  const juegoDePD = (x) => {
    if (x.juego) return x.juego;
    const g = (JA && JA.juegos ? JA.juegos : []).find((c) => c.local === x.local && c.visita === x.visita && String(c.inicio).slice(0, 10) === String(x.inicio).slice(0, 10));
    return g ? g.id : null;
  };
  // lo que se espera que acierte: para que un mal día no confunda
  const esperado = (p) => {
    const n = Math.max(1, Math.min(9, Math.round(p * 10)));
    return `Se espera que gane unas ${n} de cada 10 veces${p < 0.5 ? ': perder varias seguidas es normal' : ''}.`;
  };
  const tarjetaPD = (x) => {
    const c = el('article', 'pk pk-' + x.cat);
    const cab = el('div', 'pk-cab');
    cab.append(el('span', '', `${bandera(x.liga)} ${x.liga}`), el('span', '', x.sin_hora ? F.dia(String(x.inicio).slice(0, 10)) : hora_(x.inicio)));
    c.append(cab);
    const pt = el('div', 'pk-partido');
    pt.append(document.createTextNode(`${x.visita} @ ${x.local} `), el('span', 'pk-tipo', tipoEtq(x)));
    c.append(pt);
    c.append(el('div', 'pk-sel', x.apuesta));
    const cifras = el('dl', 'pk-cifras');
    const par = (k, v, cl = '') => { const w = el('div', cl); w.append(el('dt', '', k), el('dd', '', v)); cifras.append(w); };
    par('Cuota', `${cuotaTxt(x.cuota)} · ${x.casa}`);
    par('Tómala hasta', cuotaTxt(1.03 / x.p));
    par('Probabilidad', F.pct(x.p));
    par('Valor', F.pcts(x.ev), 'pos');
    c.append(cifras);
    c.append(el('p', 'pk-espera', esperado(x.p)));
    const ul = el('ul', 'pk-porque');
    // avisos en contra (mercado moviéndose al otro lado, depende del clima, etc.) en rojo
    const esAlerta = (t) => /^ojo|en contra|al otro lado|si el viento baja|pierde la mayoría|no lo ve/i.test(t);
    for (const t of x.por_que || []) ul.append(el('li', esAlerta(t) ? 'pk-alerta' : '', t));
    c.append(ul);
    if (x.primero && Math.abs(x.primero.cuota - x.cuota) >= 0.01) {
      c.append(el('p', 'pk-razon', `Apareció a ${x.primero.cuota.toFixed(2)} (${x.primero.t.slice(11, 16)}); ese es el precio que cuenta en el récord.`));
    }
    const id = juegoDePD(x);
    if (id) {
      const b = el('button', 'pk-ver', 'Ver el análisis del juego');
      b.type = 'button';
      b.addEventListener('click', () => abrirJuego(id));
      c.append(b);
    }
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
  const pintarPicks = () => {
    const ahora = new Date();
    const delDep = (x) => dep === 'Todos' || x.deporte === dep;
    const yaEmpezo = (g) => (g.sin_hora ? new Date(String(g.inicio).slice(0, 10) + 'T23:59:00-04:00') : new Date(g.inicio)) < ahora;
    const vivosPD = (PD && PD.ahora ? PD.ahora : []).filter((x) => delDep(x) && !yaEmpezo(x));
    const dale = vivosPD.filter((x) => x.cat === 'dale');
    const bata = vivosPD.filter((x) => x.cat === 'bata');
    const pdJ = juegosPD();
    const verdes = (JA && JA.juegos ? JA.juegos : []).filter((g) => g.apostar && g.mejor && delDep(g) && !yaEmpezo(g) && !pdJ.has(g.id));
    // saltos rápidos a cada sección
    const sal = $('#pk-saltos');
    sal.replaceChildren();
    for (const [dest, t, n] of [['pk-dale', 'Pick CTF', dale.length], ['pk-ahora', 'Pick', verdes.length], ['pk-bata', 'Batacazo', bata.length]]) {
      const a = el('a', 'pk-salto pk-salto-' + dest.slice(3), `${t} · ${n}`);
      a.href = '#' + dest;
      sal.append(a);
    }
    // 1. Pick CTF
    const cd = $('#pk-dale');
    cd.replaceChildren();
    cd.append(el('h2', 'pk-tit', dale.length ? `Pick CTF · ${dale.length}` : 'Pick CTF'), el('p', 'pk-sub', 'Cumple todos los filtros'));
    cd.append(explicacion('Cuotas de 1.70 a 4.00 (nada de favoritos a −500) donde la ventaja sale de algo que la casa no está viendo. Cómo se eligen:', [
      'Precio: una casa paga entre 3 y 6 % más que el precio justo de Pinnacle y el motor no dice lo contrario (ni hay bajas graves de ese lado). Más de 6 % casi siempre es un dato malo, no una ventaja: queda fuera. Se toma al primer precio; si Pinnacle se mueve más de 1 punto en contra, se retira y no cuenta.',
      'Viento (NFL): estadio abierto con viento pronosticado de 10 a 19 mph → baja del total. Desde 2010: 953 juegos, la baja acertó 55,9 % (+8,9 % con la cuota de cierre).',
      'Jugador (en prueba): solo puntos y puntos + rebotes + asistencias (en asistencias, rebotes y triples DraftKings acertó más que nosotros). Nuestra probabilidad contra las líneas «X o más» de DraftKings (8 a 20 % de valor), con el jugador sin bajas y con mercado normal de más/menos. Como mucho 1 por juego y 6 en total.',
      'Prueba con los datos de la página (26 al 29 de noviembre): por precio, 29 apuestas, 41 % de acierto, +5,1 u; con valor de 3 a 6 %, 19 apuestas y +6,7 u. Pagan en promedio 3.0: se acierta menos de la mitad y un día de 0 de 4 pasa 1 de cada 6 días. No se juzga antes de unas 100 jugadas: el récord de abajo dirá.',
    ]));
    const gd = el('div', 'pk-rejilla');
    if (!dale.length) gd.append(el('p', 'vacio', 'Nada cumple ahora mismo. Se revisa cada hora.'));
    for (const x of dale) gd.append(tarjetaPD(x));
    cd.append(gd);
    // 2. Pick (el de siempre: motor + mercado)
    const caja = $('#pk-ahora');
    caja.replaceChildren();
    caja.append(el('h2', 'pk-tit', verdes.length ? `Pick · ${verdes.length}` : 'Pick'));
    caja.append(el('p', 'nota pk-expl-c', 'El pick de siempre: al menos 3 % de valor contra el precio justo y el respaldo del motor del juego. Si el mismo juego ya es Pick CTF o Batacazo, sale solo allá.'));
    if (!verdes.length) caja.append(el('p', 'vacio', 'Ningún juego llega ahora a 3 % de valor con el respaldo del motor. Se revisa cada hora.'));
    for (const g of verdes) {
      const m = g.mejor;
      const c = el('article', 'pk');
      const cab = el('div', 'pk-cab');
      cab.append(el('span', '', `${bandera(g.liga)} ${g.liga}`), el('span', '', g.sin_hora ? F.dia(String(g.inicio).slice(0, 10)) : hora_(g.inicio)));
      c.append(cab);
      const pt = el('div', 'pk-partido', `${g.visita} @ ${g.local} `);
      c.append(pt);
      c.append(el('div', 'pk-sel', m.apuesta));
      const cifras = el('dl', 'pk-cifras');
      const par = (k, v, cl = '') => { const w = el('div', cl); w.append(el('dt', '', k), el('dd', '', v)); cifras.append(w); };
      par('Cuota', `${cuotaTxt(m.cuota)} · ${m.casa}`);
      par('Tómala hasta', cuotaTxt(1.03 / m.p));
      par('Probabilidad', F.pct(m.p));
      par('Valor', F.pcts(m.ev), 'pos');
      c.append(cifras);
      c.append(el('p', 'pk-espera', esperado(m.p)));
      if (g.razon) c.append(el('p', 'pk-razon', g.razon));
      const bg = g.bajas_graves || {};
      const lb = [...(bg.l || []).map((t) => `${g.local}: ${t}`), ...(bg.v || []).map((t) => `${g.visita}: ${t}`)];
      if (lb.length) c.append(el('p', 'pk-bajas', `Bajas: ${lb.slice(0, 2).join(' · ')}`));
      const mk = mercadoDe(g.local, g.visita);
      const cm = mercadoConPick(g, mk);
      if (cm) c.append(el('p', 'pk-mercado ' + (cm === 'a favor' ? 'pos' : 'neg'), cm === 'a favor'
        ? `Mercado a favor: se fue con ${nomLado(mk, mk.hacia)} desde la apertura.`
        : `Mercado en contra: se fue con ${nomLado(mk, mk.hacia)} desde la apertura.`));
      const b = el('button', 'pk-ver', 'Ver el análisis del juego');
      b.type = 'button';
      b.addEventListener('click', () => abrirJuego(g.id));
      c.append(b);
      caja.append(c);
    }
    // 2b. solo por precio (vigilante), plegado
    const cp = $('#pk-precio');
    cp.replaceChildren();
    const tomados = new Set(verdes.map((g) => `${g.local}|${g.visita}`));
    const porPrecio = ligasPrecio().flatMap((l) => l.partidos.filter((p) => new Date(p.inicio) > ahora && !tomados.has(`${p.local}|${p.visita}`))
      .flatMap((p) => p.lados.filter((x) => APOSTABLE.has(x.tipo)).map((x) => ({ ...x, p_: p, liga: l.nombre }))));
    if (porPrecio.length) {
      const d = el('details', 'pk-expl pk-solo');
      d.append(el('summary', '', `Solo por precio · ${porPrecio.length}: el motor no los respalda (o no tiene modelo para esa liga). Más cautela.`));
      const lista = el('div', 'pk-lista');
      for (const l of porPrecio.sort((a, b) => a.p_.inicio.localeCompare(b.p_.inicio))) {
        const f = el('div', 'pk-fila');
        const iz = el('div', '');
        iz.append(el('div', 'pk-f1', `${l.nombre} · ${F.am(l.mejor)} en ${l.casa}`), el('div', 'pk-f2', `${l.p_.local} vs ${l.p_.visita} · ${l.liga} · ${hora(l.p_.inicio)}`));
        const de = el('div', 'pk-de');
        de.append(el('div', 'pos', F.pcts(l.ventaja)), el('div', 'pk-f2', `hasta ${F.am(minimaDe(l))} · ${F.pct(l.p)}`));
        f.append(iz, de);
        lista.append(f);
      }
      d.append(lista);
      cp.append(d);
    }
    // 3. Batacazo
    const cb = $('#pk-bata');
    cb.replaceChildren();
    cb.append(el('h2', 'pk-tit', bata.length ? `Batacazo · ${bata.length}` : 'Batacazo'));
    cb.append(explicacion('Cuota mayor a 4.00 con al menos 3 % de valor sobre Pinnacle. Pegan poco pero pagan mucho: apuesta chica.', [
      'Mismas reglas de precio que el Pick CTF (motor que no contradice, sin bajas graves de ese lado, se toma al primer precio).',
      'Ganan entre 1 de cada 4 y 1 de cada 8: habrá rachas largas sin acertar. Por eso va aparte y con poco dinero.',
      'Prueba con los datos de la página (26 al 29 de noviembre): 17 apuestas, +13,3 u, con muy pocos aciertos. Todavía no se sabe si es ventaja o suerte: el récord de abajo lo dirá.',
    ]));
    const gb = el('div', 'pk-rejilla');
    if (!bata.length) gb.append(el('p', 'vacio', 'Ningún batacazo con valor ahora mismo.'));
    for (const x of bata) gb.append(tarjetaPD(x));
    cb.append(gb);
    // 3b. los que eran pick (CTF o Batacazo) y se cayeron antes de empezar, con la razón
    const cc = $('#pk-caidos');
    cc.replaceChildren();
    const hoyC = hoy();
    const caidos = pdLista().filter((h) => h.estado === 'retirado' && delDep(h) && diaCcs(h.inicio) >= hoyC)
      .sort((a, b) => String(b.retirado_t || '').localeCompare(String(a.retirado_t || '')) || String(a.inicio).localeCompare(String(b.inicio)));
    if (caidos.length) {
      const d = el('details', 'pk-expl pk-caidos');
      d.append(el('summary', '', `Ya no son picks · ${caidos.length}: eran Pick CTF o Batacazo y se cayeron antes del juego (no cuentan en el récord).`));
      const lista = el('div', 'pk-lista');
      for (const h of caidos) {
        const f = el('div', 'pk-fila pk-caido');
        const iz = el('div', '');
        iz.append(el('div', 'pk-f1', `${h.apuesta} · era ${h.cat === 'dale' ? 'Pick CTF' : 'Batacazo'} a ${h.primero.cuota.toFixed(2)}`),
          el('div', 'pk-f2', `${h.visita} @ ${h.local} · ${h.sin_hora ? F.dia(String(h.inicio).slice(0, 10)) : hora_(h.inicio)}`),
          el('div', 'pk-motivo', `Por qué: ${h.motivo || 'dejó de cumplir'}`));
        const de = el('div', 'pk-de');
        de.append(el('div', 'pk-f2', h.retirado_t ? `se cayó ${h.retirado_t.slice(11, 16)}` : 'se cayó'));
        f.append(iz, de);
        const id = juegoDePD(h);
        if (id) { f.classList.add('mh-clic'); f.tabIndex = 0; f.addEventListener('click', () => abrirJuego(id)); }
        lista.append(f);
      }
      d.append(lista);
      cc.append(d);
    }
    // 4. resultados por tipo
    const H = (JA && JA.picks ? JA.picks : []).filter((x) => delDep(x) && !pdJ.has(x.juego));
    const PDh = pdLista().filter(delDep);
    const deCat = (k) => PDh.filter((x) => x.cat === k);
    const ch = $('#pk-res-chips');
    ch.replaceChildren();
    for (const [v, t, n] of [['dale', 'Pick CTF', deCat('dale').filter((x) => x.estado !== 'retirado').length], ['pick', 'Pick', H.length], ['bata', 'Batacazo', deCat('bata').filter((x) => x.estado !== 'retirado').length]]) {
      const b = el('button', '', `${t} (${n})`); b.type = 'button'; b.setAttribute('aria-pressed', String(v === pkCat));
      b.addEventListener('click', () => { pkCat = v; pintarPicks(); });
      ch.append(b);
    }
    const RES_TXT = { GANADO: 'Ganado', PERDIDO: 'Perdido', PUSH: 'Nulo', NULO: 'Nulo', PENDIENTE: 'Pendiente' };
    const lh = $('#pk-hist');
    lh.replaceChildren();
    const fila = (f1, f2, r, u, extra) => {
      const f = el('div', 'pk-fila');
      const iz = el('div', '');
      iz.append(el('div', 'pk-f1', f1), el('div', 'pk-f2', f2));
      const de = el('div', 'pk-de');
      const cl = r === 'Ganado' ? 'pos' : r === 'Perdido' ? 'neg' : '';
      de.append(el('div', cl, r), el('div', 'pk-f2 ' + (extra || ''), u));
      f.append(iz, de);
      lh.append(f);
    };
    if (pkCat === 'pick') {
      const liq = H.filter((x) => ['GANADO', 'PERDIDO', 'PUSH'].includes(x.resultado));
      const g_ = liq.filter((x) => x.resultado === 'GANADO').length;
      const p_ = liq.filter((x) => x.resultado === 'PERDIDO').length;
      const e_ = liq.filter((x) => x.resultado === 'PUSH').length;
      const u = liq.reduce((s, x) => s + (x.unidades || 0), 0);
      $('#pk-record').textContent = liq.length
        ? `${g_} ganado${g_ === 1 ? '' : 's'}, ${p_} perdido${p_ === 1 ? '' : 's'}${e_ ? `, ${e_} nulos` : ''} · ${F.u(u)} unidades apostando 1 por pick · rendimiento ${F.pcts(u / liq.length)}. ${H.length - liq.length} esperando resultado.`
        : H.length ? `${H.length} pick${H.length === 1 ? '' : 's'} guardado${H.length === 1 ? '' : 's'}, esperando resultado. El registro empezó el 26 de noviembre.` : 'Todavía no hay picks guardados. El registro empezó el 26 de noviembre.';
      if (!H.length) lh.append(el('p', 'vacio', 'Sin picks guardados todavía.'));
      for (const x of H.slice(0, 100)) {
        fila(`${x.apuesta} · ${x.cuota.toFixed(2)} en ${x.casa}`, `${F.dia(String(x.inicio).slice(0, 10))} · ${x.partido}${x.marcador ? ' · ' + x.marcador.split('-').reverse().join('-') : ''}`,
          RES_TXT[x.resultado] || x.resultado, x.unidades == null ? `valor ${F.pcts(x.ev)}` : `${F.u(x.unidades)} u`, signo(x.unidades));
      }
    } else {
      const xs = deCat(pkCat).sort((a, b) => b.inicio.localeCompare(a.inicio));
      const cuentan = xs.filter((x) => x.estado !== 'retirado');
      const liq = cuentan.filter((x) => ['GANADO', 'PERDIDO', 'PUSH', 'NULO'].includes(x.resultado));
      const g_ = liq.filter((x) => x.resultado === 'GANADO').length;
      const p_ = liq.filter((x) => x.resultado === 'PERDIDO').length;
      const u = liq.reduce((s, x) => s + (x.unidades || 0), 0);
      const cl = liq.filter((x) => x.clv != null);
      const ret = xs.length - cuentan.length;
      const nom = pkCat === 'dale' ? 'Pick CTF' : 'Batacazo';
      $('#pk-record').textContent = (liq.length
        ? `${g_} ganado${g_ === 1 ? '' : 's'}, ${p_} perdido${p_ === 1 ? '' : 's'} · ${F.u(u)} u apostando 1 por pick · rendimiento ${F.pcts(u / liq.length)}${cl.length ? ` · le ganó al cierre por ${F.pcts(cl.reduce((s, x) => s + x.clv, 0) / cl.length)} en promedio` : ''}. ${cuentan.length - liq.length} por jugar o esperando resultado.`
        : `${nom}: ${cuentan.length ? `${cuentan.length} guardado${cuentan.length === 1 ? '' : 's'}, esperando resultado.` : 'nada guardado todavía.'} El registro empezó el 29 de noviembre.`)
        + (ret ? ` ${ret} retirado${ret === 1 ? '' : 's'} antes del juego (no cuentan).` : '') + (liq.length < 100 ? ` Muestra chica (${liq.length} de 100): todavía no dice si la regla funciona.` : '');
      if (!xs.length) lh.append(el('p', 'vacio', `Sin ${nom} guardados todavía.`));
      for (const x of xs.slice(0, 100)) {
        const r = x.estado === 'retirado' ? 'Retirado' : x.resultado === 'PENDIENTE' ? (x.estado === 'vivo' ? 'Por jugar' : 'Pendiente') : RES_TXT[x.resultado] || x.resultado;
        const marc = x.marcador ? ' · ' + x.marcador.split('-').reverse().join('-') : x.real != null ? ` · hizo ${x.real}` : '';
        fila(`${x.apuesta} · ${x.primero.cuota.toFixed(2)} en ${x.casa}`, `${F.dia(String(x.inicio).slice(0, 10))} · ${TIPO_PD[x.tipo]} · ${x.visita} @ ${x.local}${marc}`,
          r, x.unidades == null ? `valor ${F.pcts(x.primero.ev)}` : `${F.u(x.unidades)} u`, signo(x.unidades));
      }
    }
    $('#pk-nota').textContent = JA ? `Actualizado ${(PD && PD.generado ? PD.generado : JA.generado).slice(11, 16)}. Cada pick se guarda antes de que empiece el juego, con la cuota de ese momento, y se califica solo cuando hay marcador.` : '';
  };

  // ---------------------------------------------------------------- Precios (vigilante)
  let PR = null;
  let preLiga = 'Todas';
  let preTope = 20;
  const DEP_LIGA = (l) => l.deporte;
  const ligasPrecio = () => (PR && Array.isArray(PR.ligas) ? PR.ligas : []).filter((l) => dep === 'Todos' || DEP_LIGA(l) === dep);
  const hora = (iso) => {
    const d = new Date(iso);
    return Number.isNaN(+d) ? iso : d.toLocaleString('es-VE', { weekday: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZone: 'America/Caracas' });
  };
  const TIPO_PRE = { 'PICK CONFIABLE': 'Pick confiable', 'VALOR PROBADO': 'Valor probado', 'VALOR SIN CONFIANZA': 'Valor sin confianza' };
  const APOSTABLE = new Set(['PICK CONFIABLE', 'VALOR PROBADO']);
  const minimaDe = (l) => (l.tipo === 'VALOR PROBADO' && l.minima_vp != null ? l.minima_vp : l.minima ?? l.minima_jel);
  const pintarPrecios = () => {
    const ls = ligasPrecio();
    const chips = $('#pre-ligas');
    chips.replaceChildren();
    if (!ls.some((l) => l.nombre === preLiga)) preLiga = 'Todas';
    for (const nom of ['Todas', ...ls.map((l) => l.nombre)]) {
      const b = el('button', '', nom);
      b.type = 'button';
      b.setAttribute('aria-pressed', String(nom === preLiga));
      b.addEventListener('click', () => { preLiga = nom; preTope = 20; pintarPrecios(); });
      chips.append(b);
    }
    const vis = ls.filter((l) => preLiga === 'Todas' || l.nombre === preLiga);
    const ahora = new Date();
    const partidos = vis.flatMap((l) => l.partidos.map((p) => ({ ...p, liga: l.nombre, dep_: l.deporte }))).filter((p) => new Date(p.inicio) > ahora);
    partidos.sort((a, b) => a.inicio.localeCompare(b.inicio));
    $('#pre-nota').textContent = !PR ? 'El vigilante todavía no ha corrido.' : !ls.length ? 'El vigilante no sigue ligas de este deporte.' :
      `Cuotas tomadas el ${hora(PR.generado)} (se actualizan una vez al día, 9:40 am). ${partidos.length} partidos en los próximos días.`;
    const picks = $('#pre-picks');
    picks.replaceChildren();
    const lados = partidos.flatMap((p) => p.lados.filter((l) => l.tipo).map((l) => ({ ...l, p_: p })));
    const conf = lados.filter((l) => l.tipo === 'PICK CONFIABLE');
    const vpr = lados.filter((l) => l.tipo === 'VALOR PROBADO');
    const val = lados.filter((l) => l.tipo === 'VALOR SIN CONFIANZA');
    const txt = (l) => `${l.nombre} ${F.am(l.mejor)} en ${l.casa} (${l.p_.local} vs ${l.p_.visita}, prob. ${F.pct(l.p)}, ventaja ${F.pcts(l.ventaja)})`;
    picks.append(el('p', 'resumen', conf.length ? `Picks confiables: ${conf.map(txt).join('; ')}.` : 'Picks confiables por precio: ninguno ahora mismo.'));
    if (vpr.length) picks.append(el('p', 'resumen', `Valor probado (25–45 % de probabilidad y 3 % o más de ventaja): ${vpr.map(txt).join('; ')}.`));
    if (val.length) picks.append(el('p', 'nota', `Con valor pero sin confianza (menos de 45 %, no se apuestan): ${val.map((l) => `${l.nombre} ${F.am(l.mejor)}, prob. ${F.pct(l.p)}`).join('; ')}.`));
    const caja = $('#pre-juegos');
    caja.replaceChildren();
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
    const hist = (PR && PR.picks ? PR.picks : []).filter((x) => dep === 'Todos' || x.deporte === dep).filter((x) => preLiga === 'Todas' || x.liga === preLiga);
    const reales = hist.filter((x) => x.tipo === 'PICK CONFIABLE');
    const probados = hist.filter((x) => x.tipo === 'VALOR PROBADO');
    const resumen = (xs) => {
      const liq = xs.filter((x) => x.resultado === 'GANADO' || x.resultado === 'PERDIDO');
      const u = liq.reduce((s, x) => s + (x.unidades || 0), 0);
      const clv = xs.filter((x) => x.clv != null);
      const cm = clv.length ? clv.reduce((s, x) => s + x.clv, 0) / clv.length : null;
      return `${xs.length} picks, ${liq.filter((x) => x.resultado === 'GANADO').length}-${liq.filter((x) => x.resultado === 'PERDIDO').length}, ${F.u(u)} u, CLV medio ${F.pcts(cm)}`;
    };
    $('#pre-resumen').textContent = hist.length ? `Confiables: ${resumen(reales)}. Valor probado: ${resumen(probados)}. Todos (incluye valor sin confianza, simulados): ${resumen(hist)}.` : 'Todavía no hay picks guardados.';
    llenar('#pre-hist', hist.slice(0, 60).map((x) => ({ celdas: [
      F.dia(x.fecha), `${x.partido}${x.marcador ? ' (' + x.marcador + ')' : ''}`, `${x.seleccion} · ${x.casa}`, F.am(x.cuota),
      { t: F.pcts(x.ventaja), c: 'n pos' }, { t: F.pcts(x.clv), c: 'n ' + signo(x.clv) },
      { t: x.resultado === 'PENDIENTE' ? 'Pendiente' : x.resultado === 'GANADO' ? 'Ganado' : 'Perdido', c: x.resultado === 'GANADO' ? 'pos' : x.resultado === 'PERDIDO' ? 'neg' : '' },
      TIPO_PRE[x.tipo] || x.tipo] })), 'Sin picks guardados todavía.');
  };
  const pintarVigilanteHoy = () => {
    const caja = $('#hoy-vigilante');
    caja.replaceChildren();
    const ls = ligasPrecio();
    const conf = ls.flatMap((l) => l.partidos.filter((p) => new Date(p.inicio) > new Date()).flatMap((p) => p.lados.filter((x) => APOSTABLE.has(x.tipo)).map((x) => ({ ...x, p_: p, liga: l.nombre }))));
    if (!conf.length) {
      if (SOLO_PRECIO.has(dep)) caja.append(el('p', 'sin-pick', `Ahora mismo no hay pick confiable ni de valor probado en ${dep}. Todos los juegos y cuotas están en la pestaña Precios.`));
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

  // ---------------------------------------------------------------- Pestañas
  const PESTANAS = ['picks', 'mercado', 'bajas', 'analisis', 'precios', 'historial', 'mas'];
  const tabVisible = (tab) => (tab === 'precios' ? !['MLB', 'LVBP'].includes(dep) : true);
  let tabActual = 'picks';
  const ajustarTabs = () => {
    document.querySelectorAll('.pestanas button').forEach((b) => { b.hidden = !tabVisible(b.dataset.tab); });
    if (!tabVisible(tabActual)) mostrar('analisis');
  };
  const mostrar = (tab) => {
    if (!PESTANAS.includes(tab) || !tabVisible(tab)) tab = 'picks';
    tabActual = tab;
    document.querySelectorAll('main > section[data-tab]').forEach((s) => s.classList.toggle('fuera', s.dataset.tab !== tab));
    document.querySelectorAll('.pestanas button').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.tab === tab)));
    if (location.hash.slice(1) !== tab) history.replaceState(null, '', '#' + tab);
  };
  document.querySelectorAll('.pestanas button').forEach((b) => b.addEventListener('click', () => { mostrar(b.dataset.tab); window.scrollTo({ top: document.querySelector('.indice').offsetTop, behavior: 'smooth' }); }));
  mostrar(location.hash.slice(1));


  // ---------------------------------------------------------------- Cómo trabaja el motor (por deporte)
  const MOTOR = {
    Todos: { t: 'Cómo trabaja el motor', p: [
      ['Historia', 'Baja los resultados y las estadísticas de cada temporada de cada liga.'],
      ['Plantillas del día', 'Revisa quién juega: alineaciones, abridores y reporte de lesiones.'],
      ['Simulación', 'Juega cada partido miles de veces y de ahí saca la probabilidad de cada resultado, de los totales y de los marcadores.'],
      ['Precio', 'Compara esa probabilidad con la cuota y con el precio justo de Pinnacle. Solo marca pick confiable cuando la cuota paga más de lo que vale y pasa todos los filtros.']],
      n: 'Toca un deporte arriba para ver cómo trabaja su motor.' },
    NBA: { t: 'Cómo trabaja el motor de la NBA', p: [
      ['Jugada por jugada', 'Baja el play-by-play oficial de nba.com de toda la temporada y arma, posesión por posesión, el ritmo y la eficiencia de cada equipo y de cada quinteto.'],
      ['Plantillas y lesiones', 'Usa las plantillas oficiales del día y el reporte de lesiones de la NBA: si falta un jugador clave, el equipo se recalcula sin él.'],
      ['Simulación', 'Juega el partido miles de veces y saca la probabilidad de ganar, de cubrir el hándicap y del total de puntos.'],
      ['Precio contra Pinnacle', 'Pick confiable solo si la cuota paga al menos 4 % más que el precio justo de Pinnacle, el motor está de acuerdo y la línea no pasa de +250.']] },
    LVBP: { t: 'Cómo trabaja el motor de la LVBP', p: [
      ['Turno por turno', 'Baja del calendario oficial cada juego de la temporada y arma el perfil de cada bateador y lanzador: ponches, boletos, sencillos, dobles, jonrones y outs.'],
      ['Abridores', 'Toma los abridores anunciados. Sin abridor anunciado usa uno promedio y no da pick.'],
      ['Simulación', 'Juega el partido turno al bate por turno al bate miles de veces y saca la probabilidad de ganar, del total de carreras y del run line.'],
      ['Filtros', 'Confianza de 56 % o más y valor esperado de 2 % o más. Como la LVBP no tiene casa de referencia, hoy sus señales van como simuladas.']] },
    'Fútbol': { t: 'Cómo trabaja el motor de fútbol', p: [
      ['Historia', 'Baja los resultados de las ligas europeas (football-data) y de la Champions, y mide la fuerza de ataque y de defensa de cada equipo.'],
      ['Goles esperados', 'Calcula cuántos goles debería marcar cada equipo en ese partido, según su fuerza y si juega en casa.'],
      ['Simulación', 'Juega cada partido 200 000 veces: probabilidad de local, empate y visita, de más o menos goles, de que anoten los dos y los marcadores más repetidos.'],
      ['Precio', 'Mezcla su probabilidad con el mercado y la compara con Pinnacle. Pick confiable: valor de 2 % o más y probabilidad de 45 % o más.']] },
    NCAAB: { t: 'Cómo trabaja el motor de la NCAAB', p: [
      ['Posesiones', 'Con las cajas de ESPN de cada juego cuenta las posesiones y mide los puntos por cada 100 posesiones que anota y que permite cada equipo, ajustados por rival, y su ritmo.'],
      ['Temporada anterior', 'Al inicio del año parte del rating de la temporada pasada y lo va soltando a medida que hay juegos; las palizas se recortan para que no inflen a nadie.'],
      ['Simulación', 'Juega el partido 20 000 veces con el ritmo y la eficiencia de los dos (con prórroga si empatan) y saca la probabilidad de ganar y el marcador proyectado.'],
      ['Mezcla con el mercado', 'En el backtest 2016-2021 el motor quedó muy cerca del cierre (error medio del margen 8,7 contra 8,6 con 15 juegos o más) y mezclado al 10 % lo iguala o lo mejora apenas. Por eso la probabilidad final es 90 % Pinnacle y 10 % motor, y solo cuando los dos equipos llevan 4 juegos o más.']],
      n: 'Con pocos juegos el motor se equivoca más que el mercado: diferencias grandes al inicio de la temporada no son valor.' },
    NHL: { t: 'Cómo trabaja el motor de la NHL', p: [
      ['Tiros y goles', 'Con esta temporada y la anterior mide cuántos tiros a puerta genera y permite cada equipo, y cuántos goles, ajustado por rival (los juegos recientes pesan más).'],
      ['Porteros', 'Toma el portero probable de cada equipo (el que más juegos empezó últimamente; en el segundo de dos días seguidos, el suplente) y su % de atajadas, ajustado a la media de la liga. Goles esperados = tiros esperados x (1 − atajadas del portero rival).'],
      ['Simulación', 'Juega el partido 20 000 veces: tiempo regular y, si empatan, prórroga 3 contra 3 y shootout. De ahí salen la probabilidad de ganar, de la prórroga, de ganar por 2 o más (−1.5) y los marcadores más repetidos.'],
      ['Precio', 'Compara con Pinnacle sin margen y con más de 20 casas: pick confiable con 4 % o más de ventaja y 45 % o más de probabilidad; valor probado con 3 % o más entre 25 % y 45 %.'],
      ['En prueba', 'Con tiros y porteros el motor mejoró en el backtest 2016-2023 (log-loss de 0,671 a 0,667), pero el cierre sigue un poco mejor (0,662): decide el precio y el motor se mide aparte hasta demostrar que suma.']] },
    NFL: { t: 'Cómo trabaja el motor de la NFL', p: [
      ['EPA', 'Con cada jugada de nflverse mide cuántos puntos esperados gana o pierde cada ataque y cada defensa por jugada, ajustado por rival, sin los minutos de la basura.'],
      ['Puntos', 'Suma los puntos a favor y en contra ajustados por rival y la ventaja de local.'],
      ['Mariscal', 'Mide a cada QB por EPA por jugada de pase (los que tienen poco historial parten como suplentes). Si el titular del juego es mejor o peor que quien venía lanzando, ajusta el margen.'],
      ['Simulación', 'El margen y el total salen de miles de juegos reales con un margen esperado parecido, así respeta los números clave (3, 7, 10).'],
      ['En prueba', 'En el backtest 2014-2026 su error medio fue 10,28 puntos (10,33 sin el ajuste del mariscal) contra 9,92 del cierre: decide el precio y el motor se mide aparte.']],
      n: 'El titular sale del calendario de nflverse; lesiones del resto del equipo todavía no entran.' },
    NCAAF: { t: 'Cómo trabaja el motor de la NCAAF', p: [
      ['Puntos', 'Con todos los marcadores de la temporada (y la anterior como punto de partida) calcula cuánto anota y cuánto permite cada equipo, ajustado por la fuerza de cada rival y la ventaja de local.'],
      ['Elo', 'Lo combina con el Elo de CFBD de cada equipo antes del juego. Juntos fallan el margen por 15,95 puntos de media (2023-2026), parecido al cierre de las casas.'],
      ['Simulación', 'Juega el partido 200.000 veces con ese margen y ese total para sacar ganador, hándicap y total.'],
      ['Precio', 'Valor contra el precio justo de Pinnacle. Si el motor se aparta más de 10 puntos del mercado no respalda la apuesta: casi siempre es una lesión (sobre todo del mariscal) que el motor no ve.']],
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
    document.body.dataset.dep = dep;
    ajustarTabs();
    $('#hoy-bloque-picks').hidden = dep === 'MLB';
    $('#hoy-picks').hidden = SOLO_PRECIO.has(dep);
    $('#hoy-bloque-motor').hidden = dep === 'MLB';
    $('#hoy-pend').closest('.caja').hidden = SOLO_PRECIO.has(dep);
    $('#hoy-pend').closest('.caja').previousElementSibling.hidden = SOLO_PRECIO.has(dep);
    $('#motor').hidden = SOLO_PRECIO.has(dep);
    $('#explorar').hidden = SOLO_PRECIO.has(dep);
    document.querySelectorAll('.deportes button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.dep === dep)));
    // cada sección por separado: si un dato raro rompe una, las demás siguen funcionando
    const seguro = (f, ...a) => { try { return f(...a); } catch (e) { console.error(f.name, e); return undefined; } };
    seguro(pintarComoMotor);
    const dia = seguro(pintarCabecera);
    seguro(pintarHoy, dia);
    for (const f of [pintarFutbol, pintarPrecios, pintarVigilanteHoy, pintarResultados, pintarHistorial, pintarAnalisis, pintarPicks,
      pintarMercado, pintarBajas, pintarMotorHist, pintarLigas, pintarRendimiento, pintarMotor, pintarExplorar]) seguro(f);
  };

  document.querySelectorAll('.deportes button').forEach((b) => b.addEventListener('click', () => { dep = b.dataset.dep; pintar(); }));
  $('#res-dia').addEventListener('change', () => pintarResultados());
  $('#his-tipo').addEventListener('change', () => { hisTopeP = 50; hisTopeJ = 50; pintarHistorial(); });
  $('#his-mes').addEventListener('change', () => { hisTopeP = 50; hisTopeJ = 50; pintarHistorial(); });
  $('#his-mas-p').addEventListener('click', () => { hisTopeP += 50; pintarHistorial(); });
  $('#his-mas-j').addEventListener('click', () => { hisTopeJ += 50; pintarHistorial(); });
  $('#pre-mas').addEventListener('click', () => { preTope += 20; pintarPrecios(); });
  $('#lig-sel').addEventListener('change', () => pintarLigas());
  let ancho = window.innerWidth;
  window.addEventListener('resize', () => { if (D && window.innerWidth !== ancho) { ancho = window.innerWidth; pintarRendimiento(); } });

  const leer = leerJSON;
  Promise.all([leer('datos/vitrina.json'), leer('datos/posiciones.json').catch(() => ({ ligas: [] })), leer('datos/futbol_dia.json').catch(() => null), leer('datos/precios.json').catch(() => null), leer('datos/analisis.json').catch(() => null), leer('datos/motores_eeuu.json').catch(() => null), leer('datos/juegos_analisis.json').catch(() => null), leer('datos/mercado.json').catch(() => null),
    leer('datos/jugadores.json').catch(() => null), leer('datos/analisis_historial.json').catch(() => null), leer('datos/props_resumen.json').catch(() => null), leer('datos/clima.json').catch(() => null), leer('datos/pick_dale.json').catch(() => null)])
    .then(([doc, pos, fut, pre, an, me, ja, mk, jg, ah, prs, cl, pd]) => {
      PD = pd;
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
      $('#pie-fecha').textContent = `Datos del ${doc.generado} (hora de Caracas). Se actualizan solos después de cada corrida de los motores.`;
      pintar();
    })
    .catch((e) => {
      $('#titular').textContent = 'No se pudieron cargar los datos';
      const a = $('#error');
      a.hidden = false;
      a.textContent = `No se pudo leer el archivo de datos (${e.message}). Recarga la página en unos minutos.`;
    });
})();

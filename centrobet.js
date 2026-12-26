/* Panel de CENTROBET AUTO: lee el resumen que deja el bot en cada vuelta. Solo muestra; no manda nada. */
(() => {
  'use strict';
  const REPO = 'AndresJCC33/centro-mando-web';
  const local = ['localhost', '127.0.0.1'].includes(location.hostname);
  const FUENTE = local ? 'centrobet_auto/datos/estado.json' : `https://raw.githubusercontent.com/${REPO}/centrobet-datos/estado.json`;
  const $ = (s) => document.querySelector(s);
  const el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
  const n2 = (x) => Number(x).toLocaleString('es-VE', { minimumFractionDigits: 0, maximumFractionDigits: 2 });
  const sg = (x) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${n2(Math.abs(x))}`;
  const pc = (x, s) => (x == null ? 'sin datos' : `${s && x > 0 ? '+' : x < 0 ? '−' : ''}${Math.abs(x * 100).toLocaleString('es-VE', { maximumFractionDigits: 1 })} %`);
  const cl = (x) => (x > 0 ? 'pos' : x < 0 ? 'neg' : '');
  const Z = 'America/Caracas';
  const hora = (t) => new Date(t).toLocaleTimeString('es-VE', { hour: 'numeric', minute: '2-digit', timeZone: Z }).replace(/\s?([ap])\.\s?m\./i, ' $1m');
  const diaClave = (t) => new Date(t).toLocaleDateString('en-CA', { timeZone: Z });
  const dia = (t) => {
    const k = diaClave(t), h = new Date();
    if (k === diaClave(h)) return 'hoy';
    if (k === diaClave(new Date(h.getTime() + 864e5))) return 'mañana';
    if (k === diaClave(new Date(h.getTime() - 864e5))) return 'ayer';
    return new Date(t).toLocaleDateString('es-VE', { weekday: 'short', day: 'numeric', month: 'short', timeZone: Z });
  };
  const CAT = { oro: 'Dorado', dale: 'Pick CTF', pick: 'Pick', bata: 'Batacazo', prueba: 'En prueba' };
  const BOT = { ACTIVO: 'Activo', PAUSADO: 'En pausa', PAUSA_DIA: 'En pausa hasta mañana', DETENIDO: 'Detenido' };
  const RES = { GANADA: 'Ganada', PERDIDA: 'Perdida', DEVUELTA: 'Devuelta', ANULADA: 'Anulada' };
  const vacio = (t) => el('p', 'cb-nota', t);

  const cabecera = (D) => {
    const s = $('#saldo'), neto = D.total - D.inicial;
    s.replaceChildren(el('b', '', n2(D.total)), el('span', '', 'créditos'), el('span', cl(neto), neto ? sg(neto) : 'sin cambios'));
    const min = (Date.now() - new Date(D.ciclo ? D.ciclo.inicio : D.generado)) / 6e4;
    const caido = min > 90;
    const e = $('#estado');
    e.replaceChildren(el('span', 'cb-bot ' + (caido ? 'SIN' : D.bot.estado), caido ? 'Sin revisar hace rato' : BOT[D.bot.estado]));
    if (D.bot.estado !== 'ACTIVO' && D.bot.motivo) e.append(el('span', '', D.bot.motivo));
    e.append(el('span', '', min < 1 ? 'revisó hace un momento' : min < 90 ? `revisó hace ${Math.round(min)} min` : `última vez ${dia(D.ciclo.inicio)}, ${hora(D.ciclo.inicio)}`));
    if (D.ciclo && D.ciclo.error) e.append(el('span', 'neg', D.ciclo.error));
    $('#pie-fecha').textContent = `Ronda ${D.ronda}, empezó con ${n2(D.inicial)} créditos. ${n2(D.ciclos)} ${D.ciclos === 1 ? 'revisión' : 'revisiones'}.`;
  };

  // el local primero, con su casita (igual que en el resto de la página)
  const partido = (p, cola = '') => {
    const e = el('p', 'duelo'), c = el('span', 'casita'); c.title = 'Local'; c.setAttribute('role', 'img'); c.setAttribute('aria-label', 'local');
    c.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3.5 11.5 12 4l8.5 7.5M6 9.8V20h12V9.8M10 20v-5.5h4V20"/></svg>';
    e.append(p.local, c, ` vs ${p.visita}${cola}`); return e;
  };
  const cuando = (p) => `${dia(p.inicio)}${p.sin_hora ? '' : ', ' + hora(p.inicio)}`;
  const filaOp = (o) => {
    const li = el('li', 'cb-op'), a = el('div'), b = el('div', 'cb-der');
    a.append(el('strong', '', o.tipo === 'combinada' ? `Combinada de ${o.piernas.length}` : o.apuesta));
    if (o.tipo === 'combinada') for (const p of o.piernas) a.append(el('p', '', `${p.apuesta} a ${p.cuota.toFixed(2)}${p.estado !== 'ABIERTA' ? ` (${RES[p.estado].toLowerCase()})` : ''}`));
    else {
      const p = o.piernas[0];
      a.append(partido(p, p.marcador ? `, ${p.marcador}` : ''), el('p', '', `${CAT[p.cat] || p.cat}, ${p.deporte}${o.estado === 'ABIERTA' ? `, ${cuando(p)}` : ''}`));
    }
    if (o.estado === 'ABIERTA') b.append(el('b', '', o.cuota.toFixed(2)), el('small', '', `${n2(o.monto)} créditos`));
    else b.append(el('b', cl(o.neto), sg(o.neto)), el('small', '', `${RES[o.estado]} a ${o.cuota.toFixed(2)}`));
    if (o.nota === 'reconstruida') a.append(el('p', '', 'Reconstruida'));
    li.append(a, b);
    return li;
  };
  const filaRec = (r) => {
    const li = el('li', 'cb-op'), a = el('div'), b = el('div', 'cb-der');
    a.append(el('strong', '', r.apuesta), partido(r), el('p', '', `${CAT[r.cat] || r.cat}, ${r.deporte}, ${cuando(r)}`));
    b.append(el('b', '', r.cuota_tb ? r.cuota_tb.toFixed(2) : '—'), el('small', '', `pick a ${r.cuota_origen ? r.cuota_origen.toFixed(2) : '—'}`));
    li.append(a, b);
    if (r.motivo) li.append(el('p', 'cb-ancho cb-motivo', r.motivo));
    if (r.controles && r.controles.length) {
      const d = el('details'), u = el('ul', 'cb-ctl');
      d.append(el('summary', '', 'Qué se comprobó'));
      for (const c of r.controles) u.append(el('li', c.ok ? '' : 'no', `${c.control}: ${c.detalle}`));
      d.append(u); li.append(d);
    }
    return li;
  };
  const lista = (xs, f) => { const u = el('ul', 'cb-lista'); for (const x of xs) u.append(f(x)); return u; };
  const cfg = (D, k) => (D.config.find((c) => c.clave === k) || {}).valor;

  const ahora = (D) => {
    const s = $('#ahora'); s.replaceChildren();
    const ab = D.operaciones.filter((o) => o.estado === 'ABIERTA').sort((a, b) => new Date(a.piernas[0].inicio) - new Date(b.piernas[0].inicio));
    s.append(el('h2', '', `En juego: ${ab.length}`));
    if (ab.length) s.append(lista(ab, filaOp));
    else s.append(vacio(D.bot.estado === 'ACTIVO' ? 'Nada abierto. Cuando salga un pick que TriunfoBet pague bien, aparece aquí solo.' : 'Nada abierto y el bot no está operando.'));
    const esp = D.recomendaciones.filter((r) => ['NUEVA', 'EN_ESPERA'].includes(r.estado));
    s.append(el('h2', '', `En espera: ${esp.length}`), vacio('Picks que todavía no pasan los controles. Se revisan otra vez en cada vuelta hasta que empiece el partido.'));
    if (esp.length) s.append(lista(esp, filaRec));
    s.append(el('h2', '', 'Topes de hoy'));
    const t = el('div', 'cb-topes');
    for (const [q, v, m] of [['Operaciones', D.hoy.operaciones, cfg(D, 'limites.operaciones_dia')], ['Créditos', D.hoy.creditos, cfg(D, 'limites.creditos_dia')],
      ['En juego', D.en_juego, Math.floor(D.total * cfg(D, 'limites.exposicion_pct') / 100)], ['Pérdida del día', Math.max(0, -D.neto_dia), cfg(D, 'paradas.perdida_dia')]]) {
      const c = el('div', 'cb-tope'), l = el('div'), b = el('div', 'cb-barra'), i = el('i');
      l.append(el('span', '', q), el('b', '', m ? `${n2(v)} de ${n2(m)}` : `${n2(v)}, sin tope`));
      i.style.width = `${m ? Math.min(100, v / m * 100) : 0}%`; b.append(i); c.append(l, b); t.append(c);
    }
    s.append(t);
    const des = D.recomendaciones.filter((r) => ['DESCARTADA', 'RETIRADA'].includes(r.estado)).slice(0, 12);
    if (des.length) s.append(el('h2', '', 'No se operaron'), lista(des, filaRec));
  };

  const historial = (D) => {
    const s = $('#historial'); s.replaceChildren(el('h2', '', 'Operaciones terminadas'));
    const xs = D.operaciones.filter((o) => o.estado !== 'ABIERTA');
    if (!xs.length) { s.append(vacio('Todavía no termina ninguna.')); return; }
    const rec = D.operaciones.filter((o) => o.nota === 'reconstruida').length;
    if (rec) s.append(vacio(`${rec} operaciones son reconstruidas: lo que el bot habría hecho desde el 18 de diciembre con los picks y las cuotas de TriunfoBet publicados a cada hora. En vivo trabaja desde el 22.`));
    const g = new Map();
    for (const o of xs) { const k = o.liquidada.slice(0, 10); if (!g.has(k)) g.set(k, []); g.get(k).push(o); }
    for (const [, os] of g) {
      const neto = os.reduce((a, o) => a + o.neto, 0), h = el('h3', 'cb-dia');
      const gn = os.filter((o) => o.estado === 'GANADA').length, pd = os.filter((o) => o.estado === 'PERDIDA').length;
      h.append(el('span', '', `${dia(os[0].liquidada).replace(/^./, (c) => c.toUpperCase())}, ${gn}-${pd}`), el('span', cl(neto), sg(Math.round(neto * 100) / 100)));
      s.append(h, lista(os, filaOp));
    }
  };

  const curva = (c) => {
    const W = Math.max(320, Math.min(720, $('main').clientWidth)), H = 210, L = 8, R = 62, T = 18, B = 14, ns = 'http://www.w3.org/2000/svg';
    const mk = (t, a, x) => { const e = document.createElementNS(ns, t); for (const [k, v] of Object.entries(a)) e.setAttribute(k, v); if (x != null) e.textContent = x; return e; };
    const ys = c.map((p) => p.total), ini = ys[0], lo = Math.min(...ys), hi = Math.max(...ys), al = Math.max(hi - lo, ini * 0.02), a = lo - al * 0.08, b = lo + al * 1.08;
    const X = (i) => L + (W - L - R) * i / Math.max(1, c.length - 1), Y = (v) => T + (H - T - B) * (1 - (v - a) / (b - a));
    const fin = ys[ys.length - 1], col = fin >= ini ? 'var(--gana)' : 'var(--pierde)';
    const s = mk('svg', { viewBox: `0 0 ${W} ${H}`, class: 'cb-curva', role: 'img', 'aria-label': `De ${n2(ini)} a ${n2(fin)} créditos en ${c.length - 1} operaciones` });
    s.append(mk('line', { x1: L, x2: W - R, y1: Y(ini), y2: Y(ini), stroke: 'var(--tinta-suave)', 'stroke-dasharray': '3 5', 'stroke-width': 1 }));
    if (Math.abs(Y(ini) - Y(fin)) > 18) s.append(mk('text', { x: W - R + 8, y: Y(ini) + 4 }, n2(ini)));
    s.append(mk('polyline', { points: ys.map((v, i) => `${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join(' '), fill: 'none', stroke: col, 'stroke-width': 2.5, 'stroke-linejoin': 'round' }));
    s.append(mk('circle', { cx: X(c.length - 1), cy: Y(fin), r: 4.5, fill: col }), mk('text', { x: W - R + 8, y: Y(fin) + 5, class: 'fin' }, n2(fin)));
    return s;
  };
  const tabla = (t, xs) => {
    const w = el('table', 'cb-tabla'), h = el('tr');
    for (const c of [t, 'G-P', 'Neto', 'Rinde']) h.append(el('th', '', c));
    w.append(h);
    for (const x of xs) {
      const r = el('tr');
      r.append(el('td', '', x.grupo), el('td', '', `${x.ganadas}-${x.perdidas}`), el('td', cl(x.neto), sg(x.neto)), el('td', '', x.rendimiento == null ? '—' : pc(x.rendimiento, 1)));
      w.append(r);
    }
    return w;
  };
  const rendimiento = (D) => {
    const s = $('#rendimiento'), E = D.estadisticas, r = E.resumen; s.replaceChildren(el('h2', '', 'Créditos por operación'));
    const n = r.ganadas + r.perdidas;
    if (!n) { s.append(vacio('Aparece cuando termine la primera operación.')); return; }
    s.append(curva(E.curva));
    if (n < 100) s.append(vacio(`Van ${n} operaciones. Con menos de 100, el resultado todavía puede ser suerte.`));
    const k = el('dl', 'cb-kpis');
    const kpi = (t, v, sub, c) => { const d = el('div'), dd = el('dd', c || '', v); if (sub) dd.append(el('small', '', sub)); d.append(el('dt', '', t), dd); k.append(d); };
    kpi('Récord', `${r.ganadas}-${r.perdidas}`, r.devueltas ? `${r.devueltas} devueltas` : '');
    kpi('Rendimiento', pc(r.rendimiento, 1), `${sg(r.neto)} sobre ${n2(r.apostado)}`, cl(r.neto));
    kpi('Acierto', pc(r.acierto), r.esperado ? `se esperaba ${pc(r.esperado)}` : '');
    kpi('Contra el cierre', pc(r.contra_cierre, 1), 'cuota tomada contra la última antes del partido', cl(r.contra_cierre));
    kpi('Mayor caída', pc(r.caida_maxima), 'desde el punto más alto');
    s.append(k, tabla('Pick', E.por_categoria), el('h2', '', 'Por deporte'), tabla('Deporte', E.por_deporte), el('h2', '', 'Por mercado'), tabla('Mercado', E.por_mercado));
    if (E.por_tipo.length > 1) s.append(el('h2', '', 'Simples y combinadas'), tabla('Tipo', E.por_tipo));
  };

  const ajustes = (D) => {
    const s = $('#ajustes'); s.replaceChildren(el('h2', '', 'Pausar, reanudar o cambiar'));
    const a = el('a', 'cb-boton', 'Abrir el control'); a.href = `https://github.com/${REPO}/actions/workflows/centrobet.yml`; a.target = '_blank'; a.rel = 'noopener';
    const ol = el('ol', 'cb-pasos');
    for (const t of ['Entra con tu cuenta de GitHub y toca «Run workflow».', 'Elige qué hacer: revisar, pausar, reanudar, cambiar o reiniciar.', 'Para cambiar, escribe el nombre que sale abajo y su valor. Ejemplo: limites.operaciones_dia=10', 'Toca el botón verde. En uno o dos minutos se ve aquí.']) ol.append(el('li', '', t));
    s.append(a, ol, el('h2', '', 'Ajustes'));
    const d = el('dl', 'cb-cfg');
    for (const c of D.config) { const f = el('div'), t = el('dt', '', c.que); t.append(el('code', '', c.clave)); f.append(t, el('dd', '', Array.isArray(c.valor) ? c.valor.join(', ') : c.valor === true ? 'sí' : c.valor === false ? 'no' : typeof c.valor === 'number' ? n2(c.valor) : c.valor)); d.append(f); }
    s.append(d, el('h2', '', 'Registro'));
    const u = el('ul', 'cb-reg');
    for (const x of D.registro) { const li = el('li'), t = el('time', '', `${dia(x.cuando) === 'hoy' ? '' : x.cuando.slice(8, 10) + '/' + x.cuando.slice(5, 7) + ' '}${x.cuando.slice(11, 16)}`); li.append(t, el('span', x.nivel === 'info' ? '' : 'aviso2', x.texto)); u.append(li); }
    s.append(u);
  };

  const abrir = (t) => {
    if (!document.querySelector(`#tabs button[data-t="${t}"]`)) t = 'ahora';
    document.querySelectorAll('#tabs button').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.t === t)));
    document.querySelectorAll('main > section').forEach((x) => { x.hidden = x.dataset.t !== t; });
  };
  document.querySelectorAll('#tabs button').forEach((b) => b.addEventListener('click', () => { history.replaceState(null, '', '#' + b.dataset.t); abrir(b.dataset.t); }));
  abrir(location.hash.slice(1));

  let D = null;
  const cargar = async () => {
    try {
      const r = await fetch(`${FUENTE}?t=${Math.floor(Date.now() / 6e4)}`, { cache: 'no-store' });
      if (!r.ok) throw new Error(r.status);
      const abiertos = new Set([...document.querySelectorAll('details[open]')].map((x) => x.parentElement.innerText.slice(0, 60)));
      D = await r.json();
      for (const f of [cabecera, ahora, historial, rendimiento, ajustes]) f(D);
      document.querySelectorAll('main details').forEach((x) => { if (abiertos.has(x.parentElement.innerText.slice(0, 60))) x.open = true; });
      $('#error').hidden = true;
    } catch (e) {
      $('#error').hidden = false;
      $('#error').textContent = D ? 'No se pudo actualizar; se ve lo último que llegó.' : 'Todavía no hay datos del simulador, o no hay conexión. Se intenta otra vez en un minuto.';
    }
  };
  cargar();
  setInterval(() => { if (!document.hidden) cargar(); }, 60000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) cargar(); });
})();

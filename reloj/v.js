(function(){var D=document,BB=['https://site.api.espn.com/apis/site/v2/sports/','https://site.web.api.espn.com/apis/site/v2/sports/'],HB=0,LS={},M='https://statsapi.mlb.com/api/v1/schedule?hydrate=linescore&gamePk=',Z=D.querySelector('.s4'),tic=0,U={},G=+D.documentElement.dataset.g||0,TV=0,CT=0;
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

function L(k){try{return sessionStorage.getItem(k)}catch(e){}}function S(k,v){try{sessionStorage.setItem(k,v)}catch(e){}}
function A(x,s){return[].slice.call((x||D).querySelectorAll(s))}function vx(n,si){if(n)n.classList.toggle('vx',si)}
['p','f','t','d'].forEach(function(k){var e=L(k)&&D.getElementById(L(k));if(e&&e.name==k)e.checked=true});
D.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[href*="u.html#"]'),q=D.querySelector('.i[name=q]:checked');if(a){S('y',location.pathname+' '+scrollY);S('q',location.pathname+' '+(q?q.id:''))}});
(function(){var q=(L('q')||'').split(' '),e=q[0]==location.pathname&&q[1]&&D.getElementById(q[1]);if(e)e.checked=true;S('q','')})();
if(location.hash){var hh=D.getElementById('t-'+location.hash.slice(1));if(hh)hh.checked=true}
D.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('.vo');if(a&&D.referrer.indexOf(location.origin)==0&&history.length>1){e.preventDefault();history.back()}});
D.addEventListener('change',function(e){if(e.target.className=='i'){S(e.target.name,e.target.id);var b=e.target.name=='t'&&D.querySelector('.tb');if(b)scrollTo(0,Math.min(scrollY,b.offsetTop-4));else scrollTo(0,0);cuenta();vivo()}});
function reloj(s,d){var n=s.period||0,c=s.displayClock||'',t=s.type||{};if(t.name=='STATUS_HALFTIME')return'Medio';if(d[0]=='soccer')return c||'En juego';if(c=='0:00'||c=='0.0')c='fin';
if(d[0]=='hockey')return(n>3?'TE':'P'+n)+' '+c;if(d[1]=='mens-college-basketball')return(n>2?'TE':n+'T')+' '+c;return(n>4?'TE':'C'+n)+' '+c}
// por dónde va (periodo × 1000 + minutos): ESPN contesta a ratos con lo de hace 45 min y un marcador no retrocede (27-dic)
var AV={};function avz(s,d){var t=s.type||{},c=String(s.displayClock||''),m=t.name||'',n=(s.period||(m=='STATUS_SECOND_HALF'?2:1))*1e3,p;if(t.state!='in')return t.state=='post'?1e6:-1;if(/HALFTIME|END/.test(m))return n+200;
if(d[0]=='soccer'){p=c.split('+');return n+(parseInt(p[0])||0)+(parseInt(p[1])||0)}p=c.split(':');return n+60-(p[1]?+p[0]+p[1]/60:(parseFloat(c)||0)/60)}
function vieja(e,o){var q=AV[e];if(q&&q[0]<1e6&&o.av<q[0]-3&&Date.now()-q[1]<9e5)return true;if(o.av!=null)AV[e]=[o.av,Date.now()];return false}
function espn(j,e){var d=e.split('/'),c=(j.competitions||[])[0]||{},s=c.status||j.status||{},t=s.type||{},q=c.situation||{},P=(q.lastPlay||{}).probability,o={st:t.state,ok:t.completed,ls:[],av:avz(s,d)},h,a;
(c.competitors||[]).forEach(function(x){if(x.homeAway=='home')h=x;else a=x});if(!h||!a)return o;o.h=+h.score;o.a=+a.score;o.x=reloj(s,d);
if(t.state=='in'){if(P&&P.homeWinPercentage!=null){o.ph=P.homeWinPercentage;o.pa=P.awayWinPercentage}
if(d[0]=='football'&&q.down>0&&t.name!='STATUS_HALFTIME'){o.b=q.possession==h.id?'h':q.possession==a.id?'a':'';o.dn=q.down+'.º y '+(/goal/i.test(q.shortDownDistanceText||'')?'gol':q.distance);o.rz=q.isRedZone}}
var x=h.linescores||[],y=a.linescores||[],r=d[0]=='hockey'?3:d[0]=='soccer'||d[1]=='mens-college-basketball'?2:4;
for(var i=0;i<Math.max(x.length,y.length);i++)o.ls.push([i<r?i+1:'TE',(x[i]||{}).value,(y[i]||{}).value]);return o}
function juegoMLB(j){var x=[];j.dates.forEach(function(d){x=x.concat(d.games||[])});var y=x.filter(function(g){return!/postpon/i.test((g.status||{}).detailedState||'')});return y.pop()||x.pop()}
// quién batea: 'h' el local, 'a' el visitante. En el cambio de inning ya cuenta el que viene (29-dic)
function batea(g,q){var t=(q.offense||{}).team,h=((g.teams.home||{}).team||{}).id;return t&&t.id&&h?(t.id==h?'h':'a'):q.inningState=='Middle'||q.inningState!='End'&&!q.isTopInning?'h':'a'}
function mlb(j){var g=juegoMLB(j),q=g.linescore||{},e=/^(Warmup|Pre-Game|Delayed Start)/.test(g.status.detailedState)?'Preview':g.status.abstractGameState,n=q.currentInning,m=q.inningState=='Middle'||q.inningState=='End',t=q.teams||{},h=t.home||{},a=t.away||{};
return{st:e=='Final'?'post':e=='Live'?'in':'pre',ok:!/postpon|suspend|cancel/i.test(g.status.detailedState||''),h:+g.teams.home.score||0,a:+g.teams.away.score||0,x:n?(m?'Fin ':q.isTopInning?'▲ ':'▼ ')+n:'En juego',
nt:e=='Live'&&q.outs!=null&&!m?q.outs+(q.outs==1?' out':' outs'):'',ls:h.hits==null?[]:[['H',h.hits,a.hits],['E',h.errors,a.errors]],dj:e=='Live'&&(q.offense||{}).batter?{m:m,b:m?[]:[q.offense.first,q.offense.second,q.offense.third],o:q.outs||0,c:(q.balls||0)+'-'+(q.strikes||0),q:(g.venue||{}).name,t:q.offense.batter,p:(q.defense||{}).pitcher,k:batea(g,q)}:0}}
// LVBP: el diamante con las bases (27-dic). En las tarjetas va chiquito; en la ficha, grande y con quién batea y quién lanza
function ro(x,y,r,si){return'<path d="M'+x+' '+(y-r)+'l'+r+' '+r+'-'+r+' '+r+'-'+r+'-'+r+'z"'+(si?' class="si"':'')+'/>'}
function apeAli(n){var w=String(n||'').replace(/ (Jr\.?|Sr\.?|II|III|IV)$/,'').split(' ');return w.length>1?w.slice(1).join(' '):w[0]}
function color(n,k){return getComputedStyle(n.querySelector('.m')).getPropertyValue(k).trim()}function escudo(n){return(n.querySelector('.m img.l')||{}).src||''}
// NBA y universitario: la cancha del local con los tiros del cuarto, solo en la ficha del juego y cada 20 s
function cancha(n,e){var E=n.querySelector('.ve'),t=E&&E.querySelector('.vt');if(!t||D.hidden||Date.now()-CT<19e3)return;CT=Date.now();pe(e.replace('scoreboard/','summary?event=')).then(function(j){
var o=deCancha({inv:!!n.dataset.i,liga:e.split('/')[1]},j),c=E.querySelector('.cj'),f=!n.classList.contains('vv'),X;if(!o)return;if(!c){c=D.createElement('div');c.className='cj';E.insertBefore(c,t)}
var N=A(n,'.w span').map(function(x){return x.textContent});c.innerHTML=dibujoCancha(o,{cl:color(n,'--l'),cv:color(n,'--v'),nl:'',logo:escudo(n),fin:f,chico:true});X=f?o.tiros:o.tiros.filter(function(x){return x.q==o.per});
function fi(a,m,b){var p=D.createElement('p');p.className='c3';[a,m,b].forEach(function(x,i){var q=D.createElement(i==1?'small':'b');if(x&&x.nodeType)q.appendChild(x);else q.textContent=x;p.appendChild(q)});c.appendChild(p)}
function de(k,tr){var y=X.filter(function(x){return x.k==k&&(!tr||/triple/.test(x.t))});return y.filter(function(x){return x.ok}).length+' de '+y.length}
if(f){fi(de('l'),'Tiros',de('v'));fi(de('l',1),'Triples',de('v',1));return}
if(o.F.l&&o.F.v&&o.F.l.f!=null&&!o.uni){var pf=['l','v'].map(function(k){var s=D.createElement('span'),i,y;s.className='cu_ '+(o.F[k].bono?'o_':'s_');s.setAttribute('role','img');s.setAttribute('aria-label',o.F[k].f+' faltas');for(i=0;i<5;i++){y=D.createElement('i');if(i<o.F[k].f)y.className='ll';s.appendChild(y)}return s});fi(pf[0],'Faltas',pf[1])}
o.jug.slice(0,1).forEach(function(q){var p=D.createElement('p'),b=D.createElement('b');p.className='ju_';b.textContent=q.n?apeAli(q.n):N[q.k=='l'?0:1];p.appendChild(b);p.appendChild(D.createTextNode(' '+q.t));c.appendChild(p)});
// quiénes están jugando: a un toque, para que la ficha no salga cargada
if(o.cinco){var g=D.createElement('details'),h=D.createElement('summary'),y=c;g.className='pl';g.open=n.ab5;h.textContent='En cancha';g.appendChild(h);g.addEventListener('toggle',function(){n.ab5=g.open});y.appendChild(g);c=g;o.cinco.l.forEach(function(a,i){var b=o.cinco.v[i];fi(apeAli(a.n)+' '+a.p,'',apeAli(b.n)+' '+b.p)})}}).catch(function(){CT=0})}
function ape(p){return p?p.fullName.split(' ').slice(1).join(' ')||p.fullName:''}
// 29-dic (Andrés: «no se logra ver qué equipo está lanzando o bateando»): cada nombre va con el escudo y el color de su equipo, y todo lo de
// ahora cabe en una pantalla: una fila por equipo (carreras y quién batea o lanza) y debajo el cuadro con la cuenta al lado
function img(n,k){var x=n.querySelector('.m img.'+k),y=D.createElement('img');y.alt='';if(x)y.src=x.src;return y}
function fila(n,k,a,b,si){var p=D.createElement('p'),c=D.createElement('em'),q=D.createElement('span'),r=D.createElement('b'),x=D.createElement('small');p.className='tq '+k+(si?' ba_':'');p.appendChild(img(n,k));c.textContent=A(n,'.q b')[k=='l'?0:1].textContent;p.appendChild(c);
x.textContent=a;r.textContent=b;q.appendChild(x);q.appendChild(r);p.appendChild(q);return p}
function dia(d,J,big,n){d.textContent='';var b=J.b,w=D.createElement(big?'div':'span'),ba=(J.k=='h')!=!!n.dataset.i?'l':'v',e;w.className=big?'dg':'dm_';
if(!big){e=D.createElement('span');e.className='bq';e.appendChild(img(n,ba));e.appendChild(D.createTextNode((J.m?'viene ':'')+ape(J.t)));if(!J.m){w.innerHTML='<svg viewBox="0 0 34 21">'+ro(17,6.5,5.6,b[1])+ro(9,14,5.6,b[2])+ro(25,14,5.6,b[0])+'</svg>';d.appendChild(w);d.appendChild(D.createTextNode(J.o+(J.o==1?' out':' outs')))}d.appendChild(e);return}
w.innerHTML=dibujoEstadio({bas:[0,1,2].map(function(i){return ape(b[i])}),c:color(n,'--l'),pq:J.q,logo:'',chico:true});w.firstChild.setAttribute('viewBox','86 114 188 102');['l','v'].forEach(function(k){var t=k==ba;d.appendChild(fila(n,k,t?(J.m?'Viene':'Batea'):'Lanza',ape(t?J.t:J.p),t))});d.appendChild(w);
var u=D.createElement('div'),B=J.c.split('-');u.className='cu_ cv_';if(J.m){u.className='cv_ mt';u.textContent='Cambio de inning'}else[['B',+B[0],3,'b_','bolas'],['S',+B[1],2,'s_','strikes'],['O',J.o,2,'o_','outs']].forEach(function(x){var e=D.createElement('span'),k;e.className=x[3];e.textContent=x[0];e.setAttribute('role','img');e.setAttribute('aria-label',x[1]+' '+x[4]);for(k=0;k<x[2];k++){var y=D.createElement('i');if(k<x[1])y.className='ll';e.appendChild(y)}u.appendChild(e)});w.appendChild(u);

e=['1.ª','2.ª','3.ª'].map(function(x,i){return b[i]?x+' '+ape(b[i]):''}).filter(Boolean).join(' · ');if(e){var p=D.createElement('p');p.className='eb';p.textContent='En base: '+e;d.appendChild(p)}}
function va(n,l,v){var m=n.dataset.m,s=n.dataset.s,x=parseFloat(n.dataset.n);if(m=='ml'||m=='1x2')return s=='l'?l-v:s=='v'?v-l:l==v?1:-1;
if(m=='hcp')return(l-v+x)*(s=='l'?1:-1);if(m=='tot')return(l+v-x)*(s=='o'?1:-1);return null}
function como(n,l,v,f,ok){var g=va(n,l,v);if(g===null||f&&!ok)return'';if(f)return g>0?'ganado':g<0?'perdido':'nulo';return n.dataset.m=='tot'?'van '+(l+v):g>0?'va ganando':g<0?'va perdiendo':'empatado'}
function pc(x){return Math.round(x*100)+' %'}
function pinta(n,o){var z=Z&&Z.contains(n),i=!!n.dataset.i,l=i?o.a:o.h,v=i?o.h:o.a;if(o.st=='pre'){if(z)vx(n,true);else{var t0=n.querySelector('.t');if(t0&&t0.textContent=='En juego')t0.textContent='Por empezar'}}if(!o.st||o.st=='pre'||isNaN(l)||isNaN(v))return;
var f=o.st=='post',ok=f&&o.ok;n.fin=ok;n.si=!f;n.classList.toggle('at',!!o.at);n.classList.toggle('vv',!f);n.classList.toggle('cien',l>99||v>99);vx(n,false);n.querySelector('.t').textContent=f?(ok?'Final':'Suspendido'):o.x;
if(n.classList.contains('j')){var q=n.querySelectorAll('.q b');q[0].textContent=l;q[1].textContent=v;if(ok&&l!=v)n.querySelector('.m').classList.add(l>v?'gl':'gv');debajo(n,o,i,l,v,f,ok)}
else{var g=va(n,l,v),r=como(n,l,v,f,ok);n.querySelector('.rs').textContent=l+' – '+v+'\n'+r;if(ok&&g<0)n.classList.add('p');n.classList.add('vv')}
if(z&&f&&!n.closest('.vf')){var w=D.createElement('div');w.dataset.l=n.closest('.bl').dataset.l;w.appendChild(n);Z.querySelector('.vf').appendChild(w)}}
function debajo(n,o,i,l,v,f,ok){var E=n.querySelector('.ve');if(!E)return;vx(E,false);var b=E.querySelector('.vb'),d=E.querySelector('.vd'),t=E.querySelector('.vt'),N=A(n,'.w span').map(function(x){return x.textContent});
if(b){vx(b,f||o.ph==null&&b.firstChild.textContent!='Ahora');if(o.ph!=null){var p=i?o.pa:o.ph,q=i?o.ph:o.pa,c=b.children;c[0].textContent='Ahora';c[1].textContent=pc(p);c[3].textContent=pc(q);c[2].style.setProperty('--a',p*100+'%');c[2].style.setProperty('--b',100-q*100+'%')}}
d.classList.toggle('dj_',!f&&!!o.dj);if(t){var y=D.querySelector('.ar small');if(y.dia==null)y.dia=y.textContent;y.className=!f&&o.dj?'in_'+(o.at?' at':''):'';y.textContent=!f&&o.dj?o.x.replace('Fin ','Fin del ')+(/\d/.test(o.x)?'.º':''):y.dia}if(!f&&o.dj)dia(d,o.dj,!!t,n);else d.textContent=f?'':o.nt||(o.dn?(o.b?'Balón '+N[(o.b=='h')==i?1:0]+', ':'')+o.dn:'');if(!f&&o.rz&&o.dn){var r=D.createElement('b');r.textContent=' · zona roja';d.appendChild(r)}
if(t&&o.ls.length){t.textContent='';[['',0],[N[0],i?2:1],[N[1],i?1:2]].forEach(function(x,k){var R=t.insertRow(),K=function(y){var e=D.createElement(k?'td':'th');e.textContent=y==null?'–':y;R.appendChild(e)};K(x[0]);o.ls.forEach(function(y){K(y[x[1]])});K(k?k==1?l:v:o.nt==null?'T':'C')})}
A(E,'.vp').forEach(function(x){var g=va(x,l,v);x.lastChild.textContent=como(x,l,v,f,ok);var c=f||x.dataset.m!='tot'?0:x.dataset.s=='o'?1:-1;x.classList.toggle('si',g>0&&c>=0);x.classList.toggle('no',g<0&&c<=0)})}
// una consulta colgada se corta a los 8 s; si ESPN no responde, sale el respaldo de marcadores.py (26-dic)
var VT={},RP,RT=0;function pide(u){var c=new AbortController(),t=setTimeout(function(){c.abort()},8e3);return fetch(u,{signal:c.signal,cache:u.indexOf('gamePk=')>0?'no-store':'default'}).then(function(r){if(!r.ok)throw 0;return r.json()}).finally(function(){clearTimeout(t)})}
function pe(p){var h=HB;return pide(BB[h]+p).catch(function(){return pide(BB[1-h]+p).then(function(j){HB=1-h;return j})})}
// varios juegos de una liga, en un solo pedido; el que no venga en la lista se pide solo
function lee(e,t,C){var q=e.split('/scoreboard/'),r=q[0],d,k;if(!(C[r]>1))return pe(e);d=new Date(t*1e3).toLocaleDateString('en-CA',{timeZone:'America/New_York'}).split('-').join('');k=r+d;
if(!LS[k]||Date.now()-LS[k].t>8e3)LS[k]={t:Date.now(),p:pe(r+'/scoreboard?dates='+d+'&limit=300'+(/college-football/.test(r)?'&groups=80':/mens-college/.test(r)?'&groups=50':''))};
return LS[k].p.then(function(j){return(j.events||[]).filter(function(x){return x.id==q[1]})[0]||pe(e)})}
function resp(){if(!RP||Date.now()-RT>6e4){RT=Date.now();RP=pide(location.pathname.replace(/\/(r|reloj)\/.*$/,'/datos/marcadores.json')+'?'+Math.floor(RT/6e4))}return RP}
function edad(){return G?Date.now()/1e3-G:0}
function nuevo(){if(edad()<900||D.hidden||Date.now()-TV<6e4)return;TV=Date.now();var p=location.pathname;
fetch(p.replace(/\/(r|reloj)\/.*$/,'/r/v.txt')+'?'+TV,{cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.text()}).then(function(t){t=+t;var n=(L('n')||'').split(' ');
if(t>G+60&&!(n[0]==t&&TV-n[1]<3e5)){S('n',t+' '+TV);S('y',p+' '+scrollY);var u=p+'?'+t;if(p.indexOf('/j/')<0)location.replace(u+location.hash);else fetch(u,{cache:'no-store'}).then(function(r){location.replace(r.ok?u+location.hash:p.replace(/\/(r|reloj)\/.*$/,'/r/?'+t))})}else copia(5400)}).catch(function(){copia(2700)})}
function copia(s){var e=D.querySelector('.cv');if(edad()<s){if(e)e.remove();return}if(e)return;var d=new Date(G*1e3),h=new Date();e=D.createElement('p');e.className='cv';
e.textContent='Datos de '+(d.toDateString()==h.toDateString()?'las ':d.toDateString()==new Date(h-864e5).toDateString()?'ayer, ':d.getDate()+'/'+(d.getMonth()+1)+', ')+(d.getHours()%12||12)+':'+('0'+d.getMinutes()).slice(-2)+(d.getHours()<12?' am':' pm');
e.onclick=function(){location.replace(location.pathname+'?'+Date.now()+location.hash)};var m=D.querySelector('main');m.insertBefore(e,m.firstChild)}
function cuenta(){if(!Z)return;var F=D.querySelector('.i[name=f]:checked').id.slice(2),n=0,m=0,G={},P={},ter=[],a=Date.now()/1e3,vj=edad()>2400;
A(Z,'.bl').forEach(function(b){if(vj)A(b,'.lv:not(.vx)').forEach(function(x){if(!x.si)vx(x,true)});var q=A(b,'.lv:not(.vx)'),k=q.filter(function(x){return x.si}).length,c=b.dataset.l;vx(b,!q.length);n+=k;if(k){P[c]=1;c.split(' ').forEach(function(x){G[x]=(G[x]||0)+k})}if(F=='todas'||(' '+c+' ').indexOf(' '+F+' ')>=0)m+=q.length});
A(Z,'.vf>div').forEach(function(d){ter.push(d.dataset.l)});var h=Z.querySelector('.vf h2');vx(h,!ter.length);h.dataset.l=ter.join(' ');
A(Z,'.fi label').forEach(function(x){var c=x.htmlFor.slice(2),s=x.querySelector('small');if(s){s.textContent=G[c]||'';x.classList.toggle('ce',!G[c])}});
vx(Z.querySelector('.fi'),F=='todas'&&Object.keys(P).length<2);vx(Z.querySelector('.vm'),m>0);vx(Z.querySelector('.vh'),!m);A(Z,'.px').forEach(function(x){vx(x,x.dataset.t<a)});D.querySelector('.vn').textContent=n||''}
function vivo(){if(D.hidden)return;var a=Date.now()/1e3,E={};A(D,'[data-e]').forEach(function(n){var t=a-n.dataset.t;if(!n.fin&&t>0&&t<21600&&(n.offsetParent||Z&&Z.contains(n)&&(!n.ya||D.getElementById('p4').checked)))(E[n.dataset.e]=E[n.dataset.e]||[]).push(n)});
var K=Object.keys(E),H=innerHeight,W={};K.forEach(function(e){W[e]=(U[e]||0)-(E[e].some(function(n){var r=n.offsetParent&&n.getBoundingClientRect();return r&&r.bottom>-H&&r.top<2*H})?1e13:0)});
var C={};K.forEach(function(e){var r=e.split('/scoreboard/')[0];C[r]=(C[r]||0)+1});K.sort(function(x,y){return W[x]-W[y]}).slice(0,tic?24:90).forEach(function(e){U[e]=Date.now();var b=e.slice(0,4)=='mlb/';(b?pide(M+e.slice(4)):lee(e,+E[e][0].dataset.t,C)).then(function(j){var o=b?mlb(j):espn(j,e);if(vieja(e,o))throw 0;VT[e]=Date.now()/1e3;E[e].forEach(function(n){n.ya=1;pinta(n,o);if(o.st!='pre'&&/^basketball/.test(e))cancha(n,e)});cuenta();
var h=Z&&Z.querySelector('.vh'),d=new Date();if(h)h.textContent=D.querySelector('.vn').textContent?'Marcador de las '+(d.getHours()%12||12)+':'+('0'+d.getMinutes()).slice(-2)+':'+('0'+d.getSeconds()).slice(-2):''}).catch(function(){resp().then(function(R){var m=(R.juegos||{})[e.replace('scoreboard/','')];if(!m||VT[e]>=m.t)return;var o=b?mlb(m.j):espn(m.j,e),d=new Date(m.t*1e3);if(o.st!='post'&&(o.st!='in'||Date.now()/1e3-m.t>2400)||vieja(e,o))return;
o.at=o.st=='in';VT[e]=m.t;E[e].forEach(function(n){n.ya=1;pinta(n,o)});cuenta()}).catch(function(){})})})}
D.addEventListener('visibilitychange',function(){if(!D.hidden){vivo();nuevo()}});['pageshow','focus','touchstart'].forEach(function(x){addEventListener(x,nuevo,{passive:true})});
var y=(L('y')||'').split(' ');if(y[1]>0&&y[0]==location.pathname)setTimeout(function(){scrollTo(0,+y[1])},60);S('y','');
var K=A(D,'.lg'),ab=(L('o')||'').split(',');K.forEach(function(d,i){d.k=(d.closest('section')||{}).className+i;if(ab.indexOf(d.k)>=0)d.open=true;d.addEventListener('toggle',function(){S('o',K.filter(function(x){return x.open}).map(function(x){return x.k}).join(','))})});cuenta();vivo();nuevo();
// ficha de un juego que ya empezó: quién anotó, tarjetas y estadísticas (datos/detalle, 26-dic)
var X=D.getElementById('dt'),XT=0;function N(p,t,c,x){var n=D.createElement(t);if(c)n.className=c;if(x!=null)n.textContent=x;p.appendChild(n);return n}
function deta(){if(!X||D.hidden||X.fin||Date.now()/1e3<+X.dataset.i||Date.now()-XT<12e4)return;XT=Date.now();
pide('../../datos/detalle/'+X.dataset.d+'.json?'+Math.floor(XT/6e4)).then(function(o){var w=o.w,b=/^mlb/.test(X.dataset.d),k;X.textContent='';X.fin=o.fin;
function caja(t){var s=N(X,'div','b');N(s,'h2','',t);return s}
if(w.an.length){k=caja(b?'Carreras':/^soccer|^hockey/.test(X.dataset.d)?'Goles':'Anotaciones');w.an.forEach(function(a){var p=N(k,'p','g1 '+a[1]),n;N(p,'small','',a[0]);N(p,'i',a[1]);n=N(p,'span','',a[2]);if(a[3])N(n,'em','',a[3]);if(a[4]&&a[4][0]!=null)N(p,'b','',a[4][0]+'–'+a[4][1])})}
if(w.jug.length){k=caja(b?'Lanzadores':'Los que más anotaron');w.jug.forEach(function(a){var p=N(k,'p','g1 '),n;if(a[2])N(p,'i',a[2]);n=N(p,'span','',b?a[1]:a[0]);N(n,'em','',b?a[0]:a[1])})}
if(w.est.length){k=caja('Estadísticas');w.est.forEach(function(a){var e=N(k,'div','e1'),p=N(e,'p',''),x=parseFloat(a[1])||0,y=parseFloat(a[2])||0,q;N(p,'b','',a[1]);N(p,'span','',a[0]);N(p,'b','',a[2]);if(x+y>0){q=N(e,'div','');N(q,'u','').style.flex=x+' 1 0';N(q,'u','').style.flex=y+' 1 0'}})}
if(w.tar.length){k=caja('Tarjetas');w.tar.forEach(function(a){var p=N(k,'p','g1 '+a[1]);N(p,'small','',a[0]);N(p,'i',a[2]);N(p,'span','',a[3])})}
if(!o.fin&&X.firstChild){var d=new Date(o.t*1e3);N(X,'p','nt','Goles y estadísticas hasta las '+(d.getHours()%12||12)+':'+('0'+d.getMinutes()).slice(-2))}}).catch(function(){})}deta();D.addEventListener('visibilitychange',deta);
setInterval(function(){tic++;nuevo();deta();var p=D.getElementById('p4');if(tic%3==0||!Z||p&&p.checked)vivo()},2e4);if(!Z&&D.querySelector('[data-e^="mlb/"]'))setTimeout(function(){setInterval(vivo,2e4)},1e4)})()

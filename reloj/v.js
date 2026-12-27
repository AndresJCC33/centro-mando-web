(function(){var D=document,BB=['https://site.api.espn.com/apis/site/v2/sports/','https://site.web.api.espn.com/apis/site/v2/sports/'],HB=0,LS={},M='https://statsapi.mlb.com/api/v1/schedule?hydrate=linescore&gamePk=',Z=D.querySelector('.s4'),tic=0,U={},G=+D.documentElement.dataset.g||0,TV=0;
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
function mlb(j){var g=j.dates[0].games[0],q=g.linescore||{},e=/^(Warmup|Pre-Game|Delayed Start)/.test(g.status.detailedState)?'Preview':g.status.abstractGameState,n=q.currentInning,m=q.inningState=='Middle'||q.inningState=='End',t=q.teams||{},h=t.home||{},a=t.away||{};
return{st:e=='Final'?'post':e=='Live'?'in':'pre',ok:!/postpon|suspend|cancel/i.test(g.status.detailedState||''),h:+g.teams.home.score||0,a:+g.teams.away.score||0,x:n?(m?'Fin ':q.isTopInning?'▲ ':'▼ ')+n:'En juego',
nt:e=='Live'&&q.outs!=null&&!m?q.outs+(q.outs==1?' out':' outs'):'',ls:h.hits==null?[]:[['H',h.hits,a.hits],['E',h.errors,a.errors]],dj:e=='Live'&&(q.offense||{}).batter?{m:m,b:m?[]:[q.offense.first,q.offense.second,q.offense.third],o:q.outs||0,c:(q.balls||0)+'-'+(q.strikes||0),t:q.offense.batter,p:(q.defense||{}).pitcher}:0}}
// LVBP: el diamante con las bases (27-dic). En las tarjetas va chiquito; en la ficha, grande y con quién batea y quién lanza
function ro(x,y,r,si){return'<path d="M'+x+' '+(y-r)+'l'+r+' '+r+'-'+r+' '+r+'-'+r+'-'+r+'z"'+(si?' class="si"':'')+'/>'}
function ape(p){return p?p.fullName.split(' ').slice(1).join(' ')||p.fullName:''}
function dia(d,J,big){d.textContent='';var b=J.b,w=D.createElement(big?'div':'span'),t;w.className=big?'dg':'dm_';if(!big){if(J.m)return;w.innerHTML='<svg viewBox="0 0 34 21">'+ro(17,6.5,5.6,b[1])+ro(9,14,5.6,b[2])+ro(25,14,5.6,b[0])+'</svg>';d.appendChild(w);d.appendChild(D.createTextNode(J.o+(J.o==1?' out':' outs')));return}
w.innerHTML='<svg viewBox="0 0 170 88"><path class="ps" d="M85 86 6 38Q85-34 164 38Z"/><path class="ti" d="M85 85 38 48Q85 2 132 48Z"/><path class="cu" d="M85 74 54 49 85 24 116 49Z"/>'+ro(116,49,9,b[0])+ro(85,24,9,b[1])+ro(54,49,9,b[2])+'<text x="128" y="64"></text><text x="85" y="11" text-anchor="middle"></text><text x="42" y="64" text-anchor="end"></text></svg>';
t=w.querySelectorAll('text');for(var i=0;i<3;i++)t[i].textContent=ape(b[i]);d.appendChild(w);if(!J.m){var u=D.createElement('span'),B=J.c.split('-');u.className='cu_';[['B',+B[0],3,'b_','bolas'],['S',+B[1],2,'s_','strikes'],['Outs',J.o,2,'o_','outs']].forEach(function(x){var e=D.createElement('span'),k;e.className=x[3];e.textContent=x[0];e.setAttribute('role','img');e.setAttribute('aria-label',x[1]+' '+x[4]);for(k=0;k<x[2];k++){var y=D.createElement('i');if(k<x[1])y.className='ll';e.appendChild(y)}u.appendChild(e)});d.appendChild(u)}[[J.m?'Viene':'Batea',ape(J.t)],['Lanza',ape(J.p)]].forEach(function(x){if(!x||!x[1])return;var p=D.createElement('span'),q=D.createElement('b');p.className='dl_';p.textContent=x[0];q.textContent=x[1];p.appendChild(q);d.appendChild(p)})}
function va(n,l,v){var m=n.dataset.m,s=n.dataset.s,x=parseFloat(n.dataset.n);if(m=='ml'||m=='1x2')return s=='l'?l-v:s=='v'?v-l:l==v?1:-1;
if(m=='hcp')return(l-v+x)*(s=='l'?1:-1);if(m=='tot')return(l+v-x)*(s=='o'?1:-1);return null}
function como(n,l,v,f,ok){var g=va(n,l,v);if(g===null||f&&!ok)return'';if(f)return g>0?'ganado':g<0?'perdido':'nulo';return n.dataset.m=='tot'?'van '+(l+v):g>0?'va ganando':g<0?'va perdiendo':'empatado'}
function pc(x){return Math.round(x*100)+' %'}
function pinta(n,o){var z=Z&&Z.contains(n),i=!!n.dataset.i,l=i?o.a:o.h,v=i?o.h:o.a;if(o.st=='pre'&&z)vx(n,true);if(!o.st||o.st=='pre'||isNaN(l)||isNaN(v))return;
var f=o.st=='post',ok=f&&o.ok;n.fin=ok;n.si=!f;n.classList.toggle('at',!!o.at);n.classList.toggle('vv',!f);vx(n,false);n.querySelector('.t').textContent=f?(ok?'Final':'Suspendido'):o.x;
if(n.classList.contains('j')){var q=n.querySelectorAll('.q b');q[0].textContent=l;q[1].textContent=v;if(ok&&l!=v)n.querySelector('.m').classList.add(l>v?'gl':'gv');debajo(n,o,i,l,v,f,ok)}
else{var g=va(n,l,v),r=como(n,l,v,f,ok);n.querySelector('.rs').textContent=l+' – '+v+'\n'+r;if(ok&&g<0)n.classList.add('p');n.classList.add('vv')}
if(z&&f&&!n.closest('.vf')){var w=D.createElement('div');w.dataset.l=n.closest('.bl').dataset.l;w.appendChild(n);Z.querySelector('.vf').appendChild(w)}}
function debajo(n,o,i,l,v,f,ok){var E=n.querySelector('.ve');if(!E)return;vx(E,false);var b=E.querySelector('.vb'),d=E.querySelector('.vd'),t=E.querySelector('.vt'),N=A(n,'.w span').map(function(x){return x.textContent});
if(b){vx(b,f);if(o.ph!=null){var p=i?o.pa:o.ph,q=i?o.ph:o.pa,c=b.children;c[0].textContent='Ahora';c[1].textContent=pc(p);c[3].textContent=pc(q);c[2].style.setProperty('--a',p*100+'%');c[2].style.setProperty('--b',100-q*100+'%')}}
d.classList.toggle('dj_',!f&&!!o.dj);if(!f&&o.dj)dia(d,o.dj,!!t);else d.textContent=f?'':o.nt||(o.dn?(o.b?'Balón '+N[(o.b=='h')==i?1:0]+', ':'')+o.dn:'');if(!f&&o.rz&&o.dn){var r=D.createElement('b');r.textContent=' · zona roja';d.appendChild(r)}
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
function cuenta(){if(!Z)return;var F=D.querySelector('.i[name=f]:checked').id.slice(2),n=0,m=0,G={},ter=[],a=Date.now()/1e3,vj=edad()>2400;
A(Z,'.bl').forEach(function(b){if(vj)A(b,'.lv:not(.vx)').forEach(function(x){if(!x.si)vx(x,true)});var q=A(b,'.lv:not(.vx)'),k=q.filter(function(x){return x.si}).length,c=b.dataset.l;vx(b,!q.length);n+=k;if(k)G[c]=(G[c]||0)+k;if(F=='todas'||F==c)m+=q.length});
A(Z,'.vf>div').forEach(function(d){ter.push(d.dataset.l)});var h=Z.querySelector('.vf h2');vx(h,!ter.length);h.dataset.l=ter.join(' ');
A(Z,'.fi label').forEach(function(x){var c=x.htmlFor.slice(2),s=x.querySelector('small');if(s){s.textContent=G[c]||'';x.classList.toggle('ce',!G[c])}});
vx(Z.querySelector('.fi'),F=='todas'&&Object.keys(G).length<2);vx(Z.querySelector('.vm'),m>0);vx(Z.querySelector('.vh'),!m);A(Z,'.px').forEach(function(x){vx(x,x.dataset.t<a)});D.querySelector('.vn').textContent=n||''}
function vivo(){if(D.hidden)return;var a=Date.now()/1e3,E={};A(D,'[data-e]').forEach(function(n){var t=a-n.dataset.t;if(!n.fin&&t>0&&t<21600&&(n.offsetParent||Z&&Z.contains(n)&&(!n.ya||D.getElementById('p4').checked)))(E[n.dataset.e]=E[n.dataset.e]||[]).push(n)});
var K=Object.keys(E),H=innerHeight,W={};K.forEach(function(e){W[e]=(U[e]||0)-(E[e].some(function(n){var r=n.offsetParent&&n.getBoundingClientRect();return r&&r.bottom>-H&&r.top<2*H})?1e13:0)});
var C={};K.forEach(function(e){var r=e.split('/scoreboard/')[0];C[r]=(C[r]||0)+1});K.sort(function(x,y){return W[x]-W[y]}).slice(0,tic?24:90).forEach(function(e){U[e]=Date.now();var b=e.slice(0,4)=='mlb/';(b?pide(M+e.slice(4)):lee(e,+E[e][0].dataset.t,C)).then(function(j){var o=b?mlb(j):espn(j,e);if(vieja(e,o))throw 0;VT[e]=Date.now()/1e3;E[e].forEach(function(n){n.ya=1;pinta(n,o)});cuenta();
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
setInterval(function(){tic++;nuevo();deta();var p=D.getElementById('p4');if(tic%3==0||!Z||p&&p.checked)vivo()},2e4)})()

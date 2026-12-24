(function(){var D=document,T0=Date.now(),B='https://site.api.espn.com/apis/site/v2/sports/';
function L(k){try{return sessionStorage.getItem(k)}catch(e){}}function S(k,v){try{sessionStorage.setItem(k,v)}catch(e){}}
['p','f','t'].forEach(function(k){var e=L(k)&&D.getElementById(L(k));if(e&&e.name==k)e.checked=true});
if(location.hash){var hh=D.getElementById('t-'+location.hash.slice(1));if(hh)hh.checked=true}
D.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('.vo');if(a&&D.referrer.indexOf(location.origin)==0&&history.length>1){e.preventDefault();history.back()}});
D.addEventListener('change',function(e){if(e.target.className=='i'){S(e.target.name,e.target.id);var b=e.target.name=='t'&&D.querySelector('.tb');if(b)scrollTo(0,Math.min(scrollY,b.offsetTop-4));else scrollTo(0,0);vivo()}});
function reloj(s,d){var n=s.period||0,c=s.displayClock||'',t=s.type||{};if(t.name=='STATUS_HALFTIME')return'Medio';if(d[0]=='soccer')return c||'En juego';
if(d[0]=='hockey')return(n>3?'TE':'P'+n)+' '+c;if(d[1]=='mens-college-basketball')return(n>2?'TE':n+'T')+' '+c;return(n>4?'TE':'C'+n)+' '+c}
function va(n,l,v){var m=n.dataset.m,s=n.dataset.s,x=parseFloat(n.dataset.n);if(m=='ml'||m=='1x2')return s=='l'?l-v:s=='v'?v-l:l==v?1:-1;
if(m=='hcp')return(l-v+x)*(s=='l'?1:-1);if(m=='tot')return(l+v-x)*(s=='o'?1:-1);return null}
function pinta(n,j){var c=(j.competitions||[])[0]||{},s=c.status||j.status||{},t=s.type||{},l,v;if(!t.state||t.state=='pre')return;
(c.competitors||[]).forEach(function(q){if((q.homeAway=='home')!=!!n.dataset.i)l=+q.score;else v=+q.score});if(isNaN(l)||isNaN(v))return;
var f=t.state=='post',ok=f&&t.completed,h=f?(ok?'Final':'Suspendido'):reloj(s,n.dataset.e.split('/'));n.fin=f;n.classList.toggle('vv',!f);n.querySelector('.t').textContent=h;
if(n.classList.contains('j')){var q=n.querySelectorAll('.q b');q[0].textContent=l;q[1].textContent=v;if(ok&&l!=v)n.querySelector('.m').classList.add(l>v?'gl':'gv')}
else{var g=va(n,l,v),r=l+' – '+v+'\n';if(ok&&g!==null)r+=g>0?'ganado':g<0?'perdido':'nulo';else if(!f&&g!==null)r+=n.dataset.m=='tot'?'van '+(l+v):g>0?'va ganando':g<0?'va perdiendo':'empatado';n.querySelector('.rs').textContent=r;if(ok&&g<0)n.classList.add('p');n.classList.add('vv')}}
function vivo(){if(D.hidden)return;var a=Date.now()/1e3,E={};[].forEach.call(D.querySelectorAll('[data-e]'),function(n){var t=a-n.dataset.t;if(!n.fin&&t>0&&t<21600&&n.offsetParent)(E[n.dataset.e]=E[n.dataset.e]||[]).push(n)});
Object.keys(E).slice(0,20).forEach(function(e){fetch(B+e).then(function(r){return r.json()}).then(function(j){E[e].forEach(function(n){pinta(n,j)})}).catch(function(){})})}
D.addEventListener('visibilitychange',function(){if(!D.hidden){if(Date.now()-T0>9e5)location.reload();else vivo()}});vivo();setInterval(vivo,6e4)})()

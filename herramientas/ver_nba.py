import subprocess,sys
subprocess.run(['git','clone','-q','--depth','1','https://github.com/AndresJCC33/medidor-cloudbet','/tmp/mc'],check=True); sys.path.insert(0,'/tmp/mc')
import finales as F
for e in F.bajar(F.ESPN+'basketball/nba/scoreboard?dates=20261223')['events'][:5]:
    o=F.leer('basketball/nba/'+e['id']); q={x['homeAway']:x['team']['displayName'] for x in e['competitions'][0]['competitors']}
    print('SON',e['shortName'],e['status']['type']['shortDetail'],o['fase'],o['l'],o['v'],F.se_dio('ml','l',None,'NBA',o),F.mensaje(dict(deporte='NBA',liga='NBA',local=q['home'],visita=q['away']),o,[],''))
import urllib.request,re
u=lambda x:urllib.request.urlopen('https://andresjcc33.github.io/centro-mando-web/'+x).read().decode()
print('SON pagina',re.findall(r'app\.js\?v=\w+',u('index.html')),'CAMP.fin' in u('app.js?v=20261225b'))

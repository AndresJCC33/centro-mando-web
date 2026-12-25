import subprocess,sys,json,urllib.request
subprocess.run(['git','clone','-q','--depth','1','https://github.com/AndresJCC33/medidor-cloudbet','/tmp/mc'],check=True); sys.path.insert(0,'/tmp/mc')
import finales as F
j=F.bajar(F.ESPN+'basketball/nba/scoreboard/401909097'); print('SON knicks',j.get('date'),j.get('name'),F.leer('basketball/nba/401909097'))
d=F.bajar(F.ESPN+'basketball/nba/scoreboard?dates=20261223')
for e in d['events'][:6]:
    o=F.leer('basketball/nba/'+e['id']); print('SON',e['shortName'],e['status']['type']['shortDetail'],o,F.se_dio('ml','L',None,'NBA',o),F.mensaje(dict(deporte='NBA',local=e['competitions'][0]['competitors'][0]['team']['displayName'],visita=e['competitions'][0]['competitors'][1]['team']['displayName']),o,[],'')[0])

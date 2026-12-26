import json,gzip,base64,urllib.request,datetime as dt
from concurrent.futures import ThreadPoolExecutor
UA={'User-Agent':'Mozilla/5.0'}; B='https://site.api.espn.com/apis/site/v2/sports/'
ve=json.load(open('datos/vivo_enlaces.json'))['juegos']; ja=json.load(open('datos/juegos_analisis.json'))['juegos']; now=dt.datetime.now(dt.timezone.utc)
xs=[ve[g['id']].lstrip('!') for g in ja if g['id'] in ve and 0<(now-dt.datetime.fromisoformat(g['inicio'])).total_seconds()<4*3600 and not ve[g['id']].startswith('mlb')]
def b(u):
    try: return u,json.loads(urllib.request.urlopen(urllib.request.Request(B+u,headers=UA),timeout=20).read())
    except Exception as e: return u,{'ERR':str(e)}
us=[]
for i,x in enumerate(xs):
    r,e=x.rsplit('/',1); us.append(f'{r}/scoreboard/{e}')
    if i%6==0: us.append(f'{r}/summary?event={e}')
with ThreadPoolExecutor(8) as ex: o=dict(ex.map(b,us))
for k,j in o.items():
    if 'summary' in k:
        for q in list(j):
            if q not in ('header','boxscore','leaders','plays','scoringPlays','keyEvents','winprobability','rosters','details','commentary'): j.pop(q)
        j.pop('commentary',None)
print('SON',len(xs),len(us),[k for k,j in o.items() if 'ERR' in j][:5]); print('CRU 00',base64.b64encode(gzip.compress(json.dumps(o).encode())).decode())

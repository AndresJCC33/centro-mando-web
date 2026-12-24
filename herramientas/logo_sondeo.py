import re,html,urllib.request
s=open('reloj/index.html',encoding='utf-8').read()
us=[html.unescape(u) for u in re.findall(r'<img class="\w[^"]*" src="([^"]+)"',s)]
for u in dict.fromkeys(us):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=20); b=r.read(); print('LOGO',r.status,len(b),r.headers.get('content-type'),u[-60:])
    except Exception as e: print('LOGO MAL',e,u)

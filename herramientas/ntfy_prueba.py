import uuid,subprocess
T="cmj"+uuid.uuid4().hex[:24]
UA="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"
def c(n,srv,*h):
    r=subprocess.run(["curl","-s","-i","-m","15","-X","POST","-d","prueba "+n,*sum((["-H",x] for x in h),[]),f"https://{srv}/{T}"],capture_output=True,text=True).stdout
    print("SON",srv,n,"|"," ".join(l for l in r.replace("\r","").split("\n") if l.startswith("HTTP") or "allow-origin" in l.lower() or "server" in l.lower()),"|",r.split("\r\n\r\n")[-1][:260].replace("\n"," ").replace(T,"T"))
G="https://andresjcc33.github.io"
c("sin nada","ntfy.sh"); c("ua","ntfy.sh","User-Agent: "+UA); c("origin","ntfy.sh","Origin: "+G); c("referer","ntfy.sh","Referer: "+G+"/centro-mando-web/"); c("todo","ntfy.sh","User-Agent: "+UA,"Origin: "+G,"Referer: "+G+"/"); c("otro origin","ntfy.sh","Origin: https://example.org")

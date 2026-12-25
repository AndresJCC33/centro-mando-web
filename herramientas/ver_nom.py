import base64, gzip, json
from lineas_eeuu import LIGAS, equipos
N = {d: equipos(d) for d in LIGAS}
print("SON", {d: len(v) for d, v in N.items()})
b = base64.b64encode(gzip.compress(json.dumps(N).encode())).decode()
for i in range(0, len(b), 3000):
    print("CRU nom", b[i:i+3000])

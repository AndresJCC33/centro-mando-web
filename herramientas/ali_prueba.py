import alineaciones as A, base64, gzip
A.correr()
print("ALI", base64.b64encode(gzip.compress(open(A.SALIDA,"rb").read())).decode())
print("FOR", base64.b64encode(gzip.compress(open(A.CACHE,"rb").read())).decode())

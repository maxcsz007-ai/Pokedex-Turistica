import argparse, os, time
from pathlib import Path
import qrcode
from app import CATALOGO, firma

p=argparse.ArgumentParser(description="Generador de QR para el responsable del sitio")
p.add_argument("destino", choices=[x for x,d in CATALOGO.items() if d["medalla"]])
p.add_argument("--horas",type=int,default=24)
args=p.parse_args()
key=os.environ.get("POKEDEX_QR_SECRET","")
if len(key)<32 or not 1<=args.horas<=168:
    p.error("Configura POKEDEX_QR_SECRET (32+ caracteres) y usa de 1 a 168 horas.")
exp=str(int(time.time()+args.horas*3600))
codigo=f"{args.destino}.{exp}.{firma(args.destino,exp,key)}"
path=Path(f"QR_{args.destino}.png")
qrcode.make(codigo).save(path)
print("Código de visita:",codigo)
print("QR guardado:",path)

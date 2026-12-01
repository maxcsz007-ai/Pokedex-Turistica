import os

# Configuración de TensorFlow para Render (CPU).
# Se respeta la configuración de Environment si ya existe.
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
os.environ.setdefault("TF_NUM_INTRAOP_THREADS", "1")
os.environ.setdefault("TF_NUM_INTEROP_THREADS", "1")

import json, sqlite3, secrets, hashlib, hmac, time, io, warnings
from pathlib import Path
from contextlib import closing
from functools import lru_cache
from datetime import datetime, timezone
from fastapi import FastAPI, UploadFile, File, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from PIL import Image, ImageOps, UnidentifiedImageError

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / "clases.json").read_text(encoding="utf-8"))
CATALOGO = json.loads((ROOT / "destinos.json").read_text(encoding="utf-8"))
DB = Path(os.environ.get("POKEDEX_DB", str(ROOT / "pasaportes.db")))
MAX_BYTES = 10 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 20_000_000
app = FastAPI(title="Pokédex turística de Tlaxcala", version="1.0")
origins = [x.strip() for x in os.environ.get("CORS_ORIGINS", "").split(",") if x.strip()]
if origins:
    app.add_middleware(CORSMiddleware, allow_origins=origins,
                       allow_methods=["GET","POST"], allow_headers=["Authorization","Content-Type"])
auth = HTTPBearer(auto_error=False)

def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.executescript("""
    CREATE TABLE IF NOT EXISTS pasaportes(id TEXT PRIMARY KEY, token_hash TEXT UNIQUE NOT NULL);
    CREATE TABLE IF NOT EXISTS visitas(pasaporte TEXT NOT NULL REFERENCES pasaportes(id),
       destino TEXT NOT NULL, fecha TEXT NOT NULL, PRIMARY KEY(pasaporte,destino));
    """)
    return con

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def user(cred: HTTPAuthorizationCredentials = Depends(auth)):
    if not cred or len(cred.credentials)>200:
        raise HTTPException(401,"Se requiere el token del pasaporte")
    with closing(connect()) as con:
        row = con.execute("SELECT id FROM pasaportes WHERE token_hash=?", (digest(cred.credentials),)).fetchone()
    if not row:
        raise HTTPException(401,"Pasaporte no válido")
    return row["id"]

def ficha(id):
    if id not in CATALOGO:
        raise HTTPException(404,"Destino no registrado")
    d = dict(CATALOGO[id])
    d["reconocible_por_imagen"] = id in CONFIG["clases"]
    d["medalla_disponible"] = bool(d["medalla"])
    return d

def recomendaciones(id):
    return [ficha(x) for x in ficha(id)["recomendaciones"]]

@lru_cache(maxsize=1)
def modelo():
    import tensorflow as tf
    return tf.keras.models.load_model(ROOT / "modelo_pokedex.keras", compile=False)

def predice(im):
    import tensorflow as tf
    import numpy as np
    arr = tf.image.resize(np.asarray(im), CONFIG["tamano_imagen"], method="bilinear", antialias=True)
    pred = modelo()(tf.expand_dims(tf.cast(arr, tf.float32), 0), training=False)
    return np.asarray(pred)[0].tolist()

@app.get("/")
def inicio():
    return {"servicio":"Pokédex turística", "version":"1.0", "documentacion":"/docs",
            "advertencia":"Prototipo; el umbral no está calibrado para lugares desconocidos."}

@app.get("/destinos")
def destinos():
    return [ficha(x) for x in CATALOGO]

@app.get("/destinos/{destino}")
def destino(destino: str):
    return {"destino":ficha(destino), "recomendaciones":recomendaciones(destino),
            "criterio":"Selección editorial por región; no mide afluencia ni distancia en tiempo real."}

@app.get("/evaluacion")
def evaluacion():
    return json.loads((ROOT / "metricas.json").read_text(encoding="utf-8"))

@app.post("/reconocer")
def reconocer(imagen: UploadFile = File(...)):
    data = imagen.file.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:
        raise HTTPException(413,"Imagen superior a 10 MB")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as original:
                if original.format not in ("JPEG","PNG","WEBP"):
                    raise ValueError("Formato no admitido")
                im = ImageOps.exif_transpose(original).convert("RGB")
    except (ValueError, OSError, UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(400,"Imagen inválida o demasiado grande")
    probs = predice(im)
    indices = sorted(range(len(probs)),key=lambda i:probs[i],reverse=True)
    top = [{"clase":CONFIG["clases"][i],"puntuacion":float(probs[i])} for i in indices[:3]]
    mejor = top[0]
    umbral = CONFIG["umbral"]
    aceptado = mejor["puntuacion"] >= umbral
    id = mejor["clase"] if aceptado else CONFIG["etiqueta_rechazo"]
    return {"resultado":id,"puntuacion":mejor["puntuacion"],"umbral":umbral,
            "top3":top,"destino":ficha(id) if aceptado else None,
            "recomendaciones":recomendaciones(id) if aceptado else [],
            "advertencia":"Puntuación del modelo, no probabilidad calibrada. No acredita una visita.",
            "criterio_recomendaciones":"Selección editorial por región; sin medición de afluencia."}

@app.post("/pasaportes",status_code=201)
def crear_pasaporte():
    token = secrets.token_urlsafe(32)
    id = secrets.token_hex(16)
    with closing(connect()) as con, con:
        con.execute("INSERT INTO pasaportes VALUES (?,?)",(id,digest(token)))
    return {"pasaporte":id,"token":token,"aviso":"Guarda el token; funciona como contraseña."}

@app.get("/pasaporte")
def pasaporte(id: str = Depends(user)):
    with closing(connect()) as con:
        rows = con.execute("SELECT destino,fecha FROM visitas WHERE pasaporte=? ORDER BY fecha",(id,)).fetchall()
    visitas = [{"destino":ficha(r["destino"]), "fecha":r["fecha"]} for r in rows]
    return {"pasaporte":id,"total_medallas":len(visitas),
            "puntos":100*len(visitas),"visitas":visitas,
            "logros":["Primer descubrimiento"]*(len(visitas)>=1)+["Explorador de Tlaxcala"]*(len(visitas)>=3)}

def firma(destino, vencimiento, key):
    return hmac.new(key.encode(),f"{destino}.{vencimiento}".encode(),hashlib.sha256).hexdigest()

def clave():
    key = os.environ.get("POKEDEX_QR_SECRET","")
    if len(key)<32:
        raise HTTPException(503,"Configura POKEDEX_QR_SECRET (mínimo 32 caracteres)")
    return key

class Visita(BaseModel):
    codigo: str

@app.post("/visitas")
def registrar_visita(datos: Visita,id: str = Depends(user)):
    if len(datos.codigo)>300:
        raise HTTPException(400,"Código inválido")
    try:
        dest, exp, sig = datos.codigo.strip().split(".")
        venc = int(exp)
    except ValueError:
        raise HTTPException(400,"Código inválido")
    d = ficha(dest)
    if not d["medalla"]:
        raise HTTPException(400,"No hay medalla para este destino")
    if venc<=time.time() or not hmac.compare_digest(sig,firma(dest,exp,clave())):
        raise HTTPException(400,"Código inválido o vencido")
    with closing(connect()) as con, con:
        cur = con.execute("INSERT OR IGNORE INTO visitas VALUES (?,?,?)",
                 (id,dest,datetime.now(timezone.utc).isoformat()))
        nueva = cur.rowcount==1
    return {"nueva_medalla":nueva,"medalla":d["medalla"],"destino":d["nombre"],
            "puntos_nuevos":100 if nueva else 0,
            "aviso":"Registro con código de visita; no es prueba infalible de presencia física."}

# API Pokédex turística v1
Proyecto independiente del modelo predictivo. Incluye el modelo original, configuración, métricas, catálogo y pasaportes SQLite.

## Prueba local (PowerShell)
Descomprime y abre la carpeta que contiene app.py. Usa Python compatible con TensorFlow 2.21.0 (por ejemplo 3.11).
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
$env:POKEDEX_QR_SECRET = "PEGA_AQUI_LA_CLAVE_GENERADA"
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```
Abre http://127.0.0.1:8000/docs.
- POST /reconocer: Try it out, selecciona una imagen y Execute.
- POST /pasaportes: crea un pasaporte y copia el token. Pulsa Authorize y pega solo el token (sin Bearer).
- GET /pasaporte: consulta medallas y puntos.
- POST /visitas: introduce el código generado por el responsable de un sitio en el JSON {"codigo":"..."}.
- GET /destinos y GET /destinos/{destino}: fichas y alternativas.
- GET /evaluacion: métricas originales.

## Generar código para prueba
Abre otra terminal, configura la misma clave secreta (no compartir ni subir a GitHub) y ejecuta:
```powershell
$env:POKEDEX_QR_SECRET = "MISMA_CLAVE"
.\.venv\Scripts\python.exe generar_codigo.py tizatlan
```
Copia el código de salida a POST /visitas. Repite el registro para comprobar que no se duplican medallas.
El código de demostración NO certifica una visita física. En producción, un responsable autorizado debe emitirlo en el lugar y no publicarlo; es compartible hasta que venza. Se requiere autorización de los recintos, rotación de códigos, controles de abuso y autenticación/recuperación de cuentas antes de uso público. No se recopila GPS ni se guardan imágenes de turistas.

## Límites
- 5 clases y umbral original 0.75 no calibrado; pueden existir falsos positivos con lugares desconocidos.
- Recomendaciones editoriales por región, no distancias calculadas ni afluencia demostrada. Confirmar horarios y acceso en las fuentes. Las calificaciones/reseñas no están disponibles, no se inventan.
- Medallas solo para 9 destinos alternativos; no requieren entrenar la CNN.
- SQLite local; para un despliegue se requiere almacenamiento persistente (POKEDEX_DB), gestión de secretos, límites de peticiones y HTTPS. CORS_ORIGINS puede configurarse con orígenes exactos separados por comas.
- TensorFlow necesita recursos; no se garantiza que el servicio gratuito de Render soporte el modelo. Esta versión no está desplegada.
- Los datos de visita se guardan en SQLite. El token se guarda solo como hash; si se pierde no hay recuperación en este prototipo.

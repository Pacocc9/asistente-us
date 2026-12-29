# Se construye desde la raíz del repo (contexto "."), porque necesita backend/ y chroma_db/
FROM python:3.12-slim

# El código espera esta estructura: /app/backend (código) y /app/chroma_db (índice)
WORKDIR /app/backend

# Primero solo requirements.txt: si no cambia, Docker reutiliza esta capa y no reinstala todo
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Descargamos el modelo ONNX y su tokenizador al construir la imagen, no en cada arranque
RUN python -c "from huggingface_hub import hf_hub_download as bajar; \
m = 'intfloat/multilingual-e5-small'; bajar(m, 'sentencepiece.bpe.model'); bajar(m, 'onnx/model_qint8_avx512_vnni.onnx')"
# Ya está dentro de la imagen: al arrancar no hace falta conectarse a Hugging Face
ENV HF_HUB_OFFLINE=1

COPY chroma_db /app/chroma_db
COPY backend .

EXPOSE 8000
# Render indica el puerto en la variable PORT; en local se usa el 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

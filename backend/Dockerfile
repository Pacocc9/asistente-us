FROM python:3.12-slim

# El código espera esta estructura: /app/backend (código) y /app/chroma_db (índice)
WORKDIR /app/backend

# PyTorch solo para CPU: la versión normal trae CUDA (unos 2 GB) y no hay GPU
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

# Primero solo requirements.txt: si no cambia, Docker reutiliza esta capa y no reinstala todo
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Descargamos el modelo de embeddings al construir la imagen, no en cada arranque
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('intfloat/multilingual-e5-small')"
# Ya está dentro de la imagen: al arrancar no hace falta conectarse a Hugging Face
ENV HF_HUB_OFFLINE=1

COPY . .

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
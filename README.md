# AsistenteUS

Asistente con IA que responde dudas sobre los **proyectos docentes** y la **normativa de evaluación** de las asignaturas de la Universidad de Sevilla, citando siempre la fuente exacta (asignatura, apartado y curso académico).

> Proyecto personal en desarrollo. Primera versión (MVP): grados de la ETSII.

## Cómo funciona (RAG)

1. **Ingesta:** se descargan los proyectos docentes en PDF, se extrae el texto y se trocea por apartados.
2. **Embeddings:** cada fragmento se convierte en un vector con `sentence-transformers` y se guarda en Chroma.
3. **Pregunta:** la pregunta del estudiante se convierte en vector y se buscan los fragmentos más parecidos.
4. **Respuesta:** un modelo de lenguaje (Groq, Llama 3.3 70B) responde usando solo esos fragmentos y cita la fuente.

## Stack

| Pieza | Elección |
| --- | --- |
| Backend | Python 3.12 + FastAPI |
| PDFs | requests + PyMuPDF |
| Embeddings | sentence-transformers (`intfloat/multilingual-e5-small`) |
| Base vectorial | Chroma |
| Modelo de lenguaje | Groq (Llama 3.3 70B), intercambiable |
| Frontend | React + Vite |
| Calidad | pytest, Docker, GitHub Actions |

## Estructura

```
backend/
  app/      API FastAPI
  rag/      ingesta, embeddings, búsqueda y llamada al LLM
  tests/    tests con pytest
frontend/   chat en React + Vite
data/raw/   PDFs descargados (no se suben a Git)
```

## Puesta en marcha (Windows)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy ..\.env.example ..\.env   # y pon tu GROQ_API_KEY
pytest
```

## Hoja de ruta

Ver los [hitos](../../milestones) y el tablero del proyecto.

- **Semana 1:** RAG mínimo en la terminal
- **Semana 2:** todos los documentos de la ETSII y respuestas fiables
- **Semana 3:** API y web de chat
- **Semana 4:** Docker, CI, despliegue y prueba con compañeros

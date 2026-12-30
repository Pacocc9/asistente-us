# AsistenteUS

[![CI](https://github.com/Pacocc9/asistente-us/actions/workflows/ci.yml/badge.svg)](https://github.com/Pacocc9/asistente-us/actions/workflows/ci.yml)

Asistente con IA que responde dudas sobre los **proyectos docentes** y la **normativa de evaluación** de la Universidad de Sevilla, **citando siempre la fuente exacta**: asignatura, apartado, página y curso académico.

**Pruébalo:** https://asistente-us-phi.vercel.app
(la primera pregunta puede tardar aproximadamente 1 minuto si el servidor gratuito estaba dormido)

![Captura del chat](docs/captura.png)

> Proyecto personal. Primera versión: las 45 asignaturas del Grado en Ingeniería Informática – Ingeniería del Software (ETSII) y la normativa general de la US. No es una herramienta oficial de la Universidad de Sevilla: comprueba siempre la fuente citada.

## El problema

Cada asignatura tiene su proyecto docente en PDF, con criterios de evaluación distintos (notas mínimas, partes que se guardan entre convocatorias, requisitos de asistencia…), y por encima está la normativa general de la US. Encontrar la respuesta a "¿qué nota mínima necesito en el examen?" significa abrir y leer varios PDFs.

## Cómo funciona (RAG)

```mermaid
flowchart LR
    subgraph Preparación ["Preparación (en local)"]
        PDF[PDFs de proyectos docentes<br/>y normativa] --> T[Troceo por apartados<br/>y artículos]
        T --> E1[Embeddings E5<br/>ONNX]
        E1 --> DB[(Chroma)]
    end
    subgraph Consulta ["Consulta (en producción)"]
        U[Estudiante] --> W[Web React<br/>Vercel]
        W -->|POST /preguntar| API[API FastAPI<br/>Render]
        API --> E2[Embedding de<br/>la pregunta]
        E2 --> B{Búsqueda}
        DB --> B
        B -->|fragmentos de la asignatura<br/>+ normativa general| LLM[LLM en Groq]
        LLM -->|respuesta con fuente| W
    end
```

1. **Ingesta:** se extrae el texto de cada PDF con PyMuPDF, se limpian cabeceras y pies repetidos y se trocea por los apartados de la plantilla de la US (la normativa, por artículos).
2. **Embeddings:** cada trozo se convierte en un vector con `intfloat/multilingual-e5-small` y se guarda en Chroma junto con sus metadatos (asignatura, siglas, apartado, página, curso).
3. **Búsqueda:** si la pregunta nombra una asignatura (o se elige en el selector), solo se buscan trozos de esa asignatura. La normativa general se busca aparte para que no quede tapada por las 45 asignaturas.
4. **Respuesta:** el modelo de lenguaje responde **solo** con esos fragmentos, aclara falsas premisas ("no hay primer parcial") y termina con la fuente. Si no está en los documentos, lo dice.

## Decisiones técnicas

| Decisión | Por qué |
| --- | --- |
| **ONNX Runtime en vez de PyTorch** para los embeddings | El plan gratuito de Render tiene 512 MB de RAM. Con el mismo modelo E5 cuantizado a 8 bits, la imagen pasa de 2,8 GB a 1,3 GB y la API usa ~370 MB. Los vectores coinciden al 99,6 % con el original. |
| **Tokenizador SentencePiece** en vez de `tokenizer.json` | Cargar `tokenizer.json` ocupaba 280 MB de RAM; el `.bpe.model` original, 5 MB. |
| **Búsqueda separada** para la normativa | Con 45 asignaturas hablando de convocatorias, los pocos artículos de la normativa nunca llegaban al modelo. |
| **Filtro por asignatura** (siglas o nombre en la pregunta) | "Primer parcial de PGPI" traía trozos de asignaturas que sí tienen parciales. |
| **Siglas en el texto indexado** | El modelo de embeddings no sabía que "PGPI" es "Planificación y Gestión de Proyectos Informáticos". |
| **LLM detrás de una interfaz** (`ModeloLenguaje`) | Cambiar de proveedor es escribir otra clase. Ya hubo que cambiar de modelo cuando Groq retiró Llama 3.3. |
| **Descarga manual de los PDFs** | El `robots.txt` de la web de la US no permite descargas automáticas. |

## Evaluación

`backend/rag/evaluar.py` pasa **23 preguntas con respuesta comprobada a mano** en los PDFs y mide por separado:

- **Búsqueda** (¿llega al modelo el trozo de la asignatura correcta?): **23/23**
- **Respuesta** (¿contiene los datos clave?): **21-22/23**, según la ejecución

Los fallos de respuesta cambian entre ejecuciones con los mismos fragmentos: es la redacción del LLM, no la búsqueda. Las preguntas se usaron también para ajustar el sistema, así que el resultado es optimista.

## Stack

| Pieza | Tecnología |
| --- | --- |
| Backend | Python 3.12, FastAPI, Pydantic |
| PDFs | PyMuPDF |
| Embeddings | `intfloat/multilingual-e5-small` con ONNX Runtime |
| Base vectorial | Chroma |
| Modelo de lenguaje | Groq (`openai/gpt-oss-120b`), intercambiable |
| Frontend | React + Vite, react-markdown |
| Calidad | pytest (44 tests), ESLint, GitHub Actions |
| Despliegue | Docker, Render (API), Vercel (web) |

## Ejecutarlo en local

Necesitas una clave gratuita de [Groq](https://console.groq.com).

**Con Docker** (lo más rápido):

```bash
cp .env.example .env        # y pon tu GROQ_API_KEY
docker compose up --build
```

Web en http://localhost:5173 y API en http://localhost:8000/docs.

**Sin Docker:**

```bash
cp .env.example .env            # en Windows: copy .env.example .env  (y pon tu GROQ_API_KEY)

# Backend
cd backend
python -m venv .venv
.venv\Scripts\activate          # en Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend (otra terminal)
cd frontend
npm install
npm run dev
```

**Reindexar** (con los PDFs en `data/raw` y `data/normativa`, que no se suben a Git):

```bash
cd backend
python -m rag.organizar          # renombra y valida los PDFs descargados
python -m rag.indice indexar
python -m rag.evaluar
```

## Tests y CI

```bash
cd backend
pytest -v
```

Los tests no necesitan Groq, Chroma ni los PDFs: usan un LLM falso, una colección falsa y PDFs generados en el propio test. En cada PR, GitHub Actions ejecuta tres trabajos en paralelo: tests del backend, lint y build del frontend, y construcción de las imágenes Docker.

## Estructura

```
backend/
  app/          API FastAPI (/preguntar, /asignaturas, /salud)
  rag/          ingesta, embeddings, índice, búsqueda, LLM y evaluación
  tests/        tests con pytest
  evaluacion/   preguntas de evaluación y resultados
frontend/       chat en React + Vite
chroma_db/      índice ya calculado (lo usa el despliegue)
data/           PDFs (no se suben a Git)
```

## Qué he aprendido

- **RAG de verdad es más búsqueda que LLM:** casi todos los fallos venían de que el trozo correcto no llegaba al modelo, no de que el modelo razonara mal.
- **Medir antes de cambiar:** de 7 fallos en la evaluación, 4 eran de la métrica, no del sistema. Y con un LLM, una sola ejecución no es una medida exacta.
- **Las restricciones mandan:** que Hugging Face dejara de ser gratis para Docker obligó a quitar PyTorch y medir la memoria pieza a pieza, y el resultado es una imagen la mitad de grande.
- **Organización:** issues, hitos semanales, PRs con revisión y CI desde el primer día.

## Hoja de ruta

- [x] Semana 1: RAG mínimo en la terminal
- [x] Semana 2: los 45 proyectos docentes y la normativa, con evaluación
- [x] Semana 3: API y web de chat con selector de asignatura y tests
- [x] Semana 4: Docker, CI y despliegue
- [ ] Probarlo con compañeros y recoger sus preguntas para la evaluación
- [ ] Pedir permiso a la ETSII para ampliarlo a otros grados

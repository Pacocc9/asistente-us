"""API del asistente: recibe una pregunta y devuelve la respuesta con sus fuentes."""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from rag.indice import modelo, asignaturas
from rag.responder import responder 


@asynccontextmanager
async def lifespan(app: FastAPI):
    modelo()  # cargamos el modelo de embeddings al arrancar, no en la primera pregunta
    yield


app = FastAPI(title="AsistenteUS", version="0.1.0", lifespan=lifespan)

# El frontend de Vite corre en otro puerto (5173): sin esto el navegador bloquea las peticiones
app.add_middleware(
    CORSMiddleware,
    # En producción se añade la URL de Vercel con la variable CORS_ORIGINS (separadas por comas)
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


class Pregunta(BaseModel):
    pregunta: str = Field(min_length=3, max_length=500, examples=["¿Cómo se evalúa?"])
    siglas: str | None = Field(default=None, examples=["IISSI1"])  # asignatura elegida en el selector


class Asignatura(BaseModel):
    siglas: str
    asignatura: str


class Fuente(BaseModel):
    asignatura: str | None
    siglas: str | None
    apartado: str
    pagina: int
    curso: str | None


class Respuesta(BaseModel):
    respuesta: str
    fuentes: list[Fuente]


@app.get("/salud")
def salud() -> dict:
    return {"estado": "ok"}

@app.get("/asignaturas", response_model=list[Asignatura])
def listar_asignaturas() -> list[dict]:
    return asignaturas()

@app.post("/preguntar", response_model=Respuesta)
def preguntar(datos: Pregunta) -> Respuesta:
    if datos.siglas and datos.siglas not in {a["siglas"] for a in asignaturas()}:
        raise HTTPException(status_code=422, detail=f"Asignatura desconocida: {datos.siglas}")
    try:
        texto, fragmentos = responder(datos.pregunta, siglas=datos.siglas)
    except Exception as error:  # por ejemplo, Groq caído o sin cuota
        raise HTTPException(status_code=503, detail=f"No se pudo generar la respuesta: {error}")

    # Documentos consultados, sin repetir (varios trozos pueden venir del mismo apartado)
    fuentes, vistas = [], set()
    for f in fragmentos:
        clave = (f.get("siglas"), f["apartado"], f["pagina"])
        if clave not in vistas:
            vistas.add(clave)
            fuentes.append(Fuente(
                asignatura=f.get("asignatura"), siglas=f.get("siglas"),
                apartado=f["apartado"], pagina=f["pagina"], curso=f.get("curso_academico"),
            ))
    return Respuesta(respuesta=texto, fuentes=fuentes)
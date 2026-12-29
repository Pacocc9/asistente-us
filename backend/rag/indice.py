"""Índice: calcula los embeddings de los fragmentos y los guarda en Chroma."""
import re
import sys
import unicodedata
from functools import cache
from pathlib import Path

import chromadb

from rag.embeddings import Embeddings
from rag.organizar import datos_del_nombre

RUTA_DB = Path(__file__).resolve().parents[2] / "chroma_db"
RUTA_PDFS = Path(__file__).resolve().parents[2] / "data" / "raw"
RUTA_NORMATIVA = Path(__file__).resolve().parents[2] / "data" / "normativa"
NORMATIVAS = {
    "normativa-evaluacion.pdf": "Normativa reguladora de la evaluación y calificación de las asignaturas (US)",
    "normas-permanencia.pdf": "Normas de permanencia de los estudiantes (US)",
}
MAX_CARACTERES = 1000  # el modelo solo lee ~512 tokens; más texto se perdería
SOLAPE_PALABRAS = 30  # cada trozo repite el final del anterior para no cortar ideas


@cache
def modelo() -> Embeddings:
    return Embeddings()


def coleccion():
    cliente = chromadb.PersistentClient(path=str(RUTA_DB))
    return cliente.get_or_create_collection(
        "proyectos_docentes", metadata={"hnsw:space": "cosine"}
    )


def dividir(texto: str) -> list[str]:
    """Parte un texto largo en trozos de como mucho MAX_CARACTERES, con solape."""
    trozos, actual = [], []
    for palabra in texto.split():
        if actual and len(" ".join(actual)) + 1 + len(palabra) > MAX_CARACTERES:
            trozos.append(" ".join(actual))
            actual = actual[-SOLAPE_PALABRAS:]
        actual.append(palabra)
    if actual:
        trozos.append(" ".join(actual))
    return trozos


def indexar(carpeta: Path = RUTA_PDFS) -> None:
        # Se importa aquí y no arriba: la API no indexa, y así no carga PyMuPDF (~30 MB de RAM)
    from rag.ingesta import trocear_normativa, trocear_pdf
    ids, textos, metadatos = [], [], []
    for pdf in sorted(carpeta.glob("*.pdf")):
        for i, fragmento in enumerate(trocear_pdf(pdf)):
            datos = {k: v for k, v in fragmento.items() if k != "texto" and v is not None}
            datos.update(datos_del_nombre(pdf.name))
            datos["siglas"] = pdf.stem.split("_")[1].upper()
            for n, trozo in enumerate(dividir(fragmento["texto"])):
                ids.append(f"{pdf.stem}-{i}-{n}")
                textos.append(trozo)
                metadatos.append(datos)

    # Normativa general de la US: se aplica a todas las asignaturas
    for archivo, titulo in NORMATIVAS.items():
        ruta = RUTA_NORMATIVA / archivo
        if not ruta.exists():
            print(f"⚠️  Falta {ruta}")
            continue
        for i, fragmento in enumerate(trocear_normativa(ruta, titulo)):
            datos = {k: v for k, v in fragmento.items() if k != "texto"}
            datos["siglas"] = "NORMATIVA US"
            for n, trozo in enumerate(dividir(fragmento["texto"])):
                ids.append(f"{ruta.stem}-{i}-{n}")
                textos.append(trozo)
                metadatos.append(datos)

    # Al texto le añadimos asignatura y apartado: así "nota mínima de Criptografía"
    # se parece más al trozo de evaluación de Criptografía. E5 pide el prefijo "passage: ".
    entradas = [
        f"passage: {m.get('asignatura', '')} ({m['siglas']}) - {m['apartado']}: {t}"
        for t, m in zip(textos, metadatos)
    ]
    vectores = modelo().encode(entradas, normalize_embeddings=True, show_progress_bar=True)
    coleccion().upsert(
        ids=ids, documents=textos, embeddings=vectores.tolist(), metadatas=metadatos
    )
    print(f"Indexados {len(ids)} trozos de {len(list(carpeta.glob('*.pdf')))} PDFs")


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


@cache
def catalogo() -> dict[str, str]:
    """Patrón de búsqueda -> siglas, para cada asignatura indexada.

    Para IISSI1 acepta "iissi1", "iissi 1" e "iissi-1"; también el nombre completo.
    """
    patrones = {}
    for meta in coleccion().get(include=["metadatas"])["metadatas"]:
        siglas = meta.get("siglas")
        if not siglas or siglas == "NORMATIVA US":
            continue
        letras_numero = re.fullmatch(r"([a-z]+)-?(\d+)", siglas.lower())
        if letras_numero:
            patron = rf"\b{letras_numero[1]}[\s-]?{letras_numero[2]}\b"
        else:
            patron = rf"\b{re.escape(siglas.lower())}\b"
        patrones[patron] = siglas
        patrones[rf"\b{re.escape(normalizar(meta['asignatura']))}\b"] = siglas
    return patrones


def asignaturas_en(pregunta: str) -> list[str]:
    """Siglas de las asignaturas que nombra la pregunta (por siglas o por nombre)."""
    q = normalizar(pregunta)
    return sorted({siglas for patron, siglas in catalogo().items() if re.search(patron, q)})

@cache
def asignaturas() -> list[dict]:
    """Asignaturas indexadas (sin la normativa), ordenadas por nombre: para el selector de la web."""
    nombres = {}
    for meta in coleccion().get(include=["metadatas"])["metadatas"]:
        siglas = meta.get("siglas")
        if siglas and siglas != "NORMATIVA US":
            nombres[siglas] = meta["asignatura"]
    return sorted(
        ({"siglas": s, "asignatura": a} for s, a in nombres.items()),
        key=lambda x: normalizar(x["asignatura"]),
    )

def buscar(pregunta: str, k: int = 4, k_normativa: int = 6, siglas: str | None = None) -> list[dict]:
    """Busca k trozos de proyectos docentes y, aparte, k_normativa trozos de la normativa.
    Se busca por separado porque, si no, los trozos de 45 asignaturas que hablan de
    convocatorias tapan a los pocos trozos de la normativa general. Si la pregunta
    nombra una asignatura, solo se buscan trozos de esa asignatura.
    """
    vector = modelo().encode(f"query: {pregunta}", normalize_embeddings=True).tolist()

    def consulta(n: int, filtro: dict) -> list[dict]:
        r = coleccion().query(query_embeddings=[vector], n_results=n, where=filtro)
        return [
            {**meta, "texto": texto, "distancia": distancia}
            for texto, meta, distancia in zip(
                r["documents"][0], r["metadatas"][0], r["distances"][0]
            )
        ]

    nombradas = [siglas] if siglas else asignaturas_en(pregunta)
    if nombradas:
        # Con el filtro solo compiten trozos de esa asignatura: pedimos más para no
        # perder el que tiene el dato (por ejemplo, el final de un apartado largo).
        filtro = {"siglas": {"$in": nombradas}}
        k = max(k, 8)
    else:
        filtro = {"siglas": {"$ne": "NORMATIVA US"}}
    return consulta(k, filtro) + consulta(k_normativa, {"siglas": "NORMATIVA US"})


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "indexar":
        indexar()
    elif len(sys.argv) > 2 and sys.argv[1] == "buscar":
        for res in buscar(sys.argv[2]):
            print(f"\n[{res['distancia']:.3f}] {res.get('asignatura')} · {res['apartado']} · p.{res['pagina']}")
            print("   ", res["texto"][:250], "...")
    else:
        print('Uso: python -m rag.indice indexar | python -m rag.indice buscar "pregunta"')

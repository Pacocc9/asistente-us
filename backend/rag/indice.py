"""Índice: calcula los embeddings de los fragmentos y los guarda en Chroma."""
import sys
from functools import cache
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

from rag.ingesta import trocear_normativa,trocear_pdf
from rag.organizar import datos_del_nombre

MODELO = "intfloat/multilingual-e5-small"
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
def modelo() -> SentenceTransformer:
    return SentenceTransformer(MODELO)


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
    ids, textos, metadatos = [], [], []
    for pdf in sorted(carpeta.glob("*.pdf")):
        for i, fragmento in enumerate(trocear_pdf(pdf)):
            datos = {k: v for k, v in fragmento.items() if k != "texto" and v is not None}
            datos.update(datos_del_nombre(pdf.name))            
            datos["siglas"] = pdf.stem.split("_")[1].upper()  # "2050035_pgpi_g1..." -> "PGPI"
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


def buscar(pregunta: str, k: int = 4) -> list[dict]:
    vector = modelo().encode(f"query: {pregunta}", normalize_embeddings=True)
    r = coleccion().query(query_embeddings=[vector.tolist()], n_results=k)
    return [
        {**meta, "texto": texto, "distancia": distancia}
        for texto, meta, distancia in zip(
            r["documents"][0], r["metadatas"][0], r["distances"][0]
        )
    ]


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "indexar":
        indexar()
    elif len(sys.argv) > 2 and sys.argv[1] == "buscar":
        for res in buscar(sys.argv[2]):
            print(f"\n[{res['distancia']:.3f}] {res.get('asignatura')} · {res['apartado']} · p.{res['pagina']}")
            print("   ", res["texto"][:250], "...")
    else:
        print('Uso: python -m rag.indice indexar | python -m rag.indice buscar "pregunta"')
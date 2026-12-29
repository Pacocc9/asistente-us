"""Tests del índice que no necesitan el modelo de embeddings ni la base de datos real."""
import pytest

from rag import indice


def test_dividir_respeta_el_maximo_y_solapa():
    texto = " ".join(f"palabra{i}" for i in range(500))
    trozos = indice.dividir(texto)

    assert len(trozos) > 1
    assert all(len(t) <= indice.MAX_CARACTERES for t in trozos)
    # el segundo trozo empieza repitiendo el final del primero
    ultimas = trozos[0].split()[-indice.SOLAPE_PALABRAS:]
    assert trozos[1].split()[:indice.SOLAPE_PALABRAS] == ultimas


def test_dividir_texto_corto():
    assert indice.dividir("Examen final 60 %") == ["Examen final 60 %"]


def test_normalizar():
    assert indice.normalizar("Introducción a la PROGRAMACIÓN") == "introduccion a la programacion"


class ColeccionFalsa:
    """Imita a la colección de Chroma: solo hace falta get() con metadatos."""
    def get(self, include):
        return {"metadatas": [
            {"siglas": "IISSI1", "asignatura": "Introducción a la Ingeniería del Software y los Sistemas de Información I"},
            {"siglas": "PGPI", "asignatura": "Planificación y Gestión de Proyectos Informáticos"},
            {"siglas": "PGPI", "asignatura": "Planificación y Gestión de Proyectos Informáticos"},
            {"siglas": "NORMATIVA US", "asignatura": "Normativa reguladora de la evaluación"},
        ]}


@pytest.fixture
def coleccion_falsa(monkeypatch):
    monkeypatch.setattr(indice, "coleccion", lambda: ColeccionFalsa())
    # catalogo() y asignaturas() guardan el resultado en caché: hay que vaciarla
    indice.catalogo.cache_clear()
    indice.asignaturas.cache_clear()
    yield
    indice.catalogo.cache_clear()
    indice.asignaturas.cache_clear()


@pytest.mark.parametrize("pregunta, esperado", [
    ("¿Cómo se evalúa IISSI 1?", ["IISSI1"]),
    ("¿y en iissi-1?", ["IISSI1"]),
    ("nota mínima en pgpi", ["PGPI"]),
    ("¿Cómo se evalúa Planificación y Gestión de Proyectos Informáticos?", ["PGPI"]),
    ("¿Cuántas convocatorias tengo?", []),
])
def test_asignaturas_en(coleccion_falsa, pregunta, esperado):
    assert indice.asignaturas_en(pregunta) == esperado


def test_asignaturas_sin_normativa_ni_repetidas(coleccion_falsa):
    assert [a["siglas"] for a in indice.asignaturas()] == ["IISSI1", "PGPI"]

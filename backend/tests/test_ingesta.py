"""Tests de la ingesta: limpieza de ruido, metadatos y troceo por apartados."""
import pymupdf
import pytest

from rag.ingesta import ARTICULO, es_ruido, leer_metadatos, trocear_normativa, trocear_pdf


@pytest.mark.parametrize("linea", [
    "PROYECTO DOCENTE",
    "CURSO 2026-27",
    "Última modificación 15/07/2026",
    "Página 3 de 8",
    "Grupo 1 (1)",
    "Grp 2 (2)",
    "Clases Teóricas Planificación Grupo 1 (1)",
    "Planificación y Gestión de Proyectos Informáticos",  # el nombre de la asignatura
])
def test_es_ruido_detecta_cabeceras_y_pies(linea):
    assert es_ruido(linea, "Planificación y Gestión de Proyectos Informáticos")


@pytest.mark.parametrize("linea", [
    "La nota final será 0,7 x PRÁCTICO + 0,3 x TEÓRICO",
    "Página web de la asignatura en la Enseñanza Virtual",
    "Clases de teoría los lunes",
])
def test_es_ruido_no_quita_contenido(linea):
    assert not es_ruido(linea, "Planificación y Gestión de Proyectos Informáticos")


def test_leer_metadatos():
    texto = "PROYECTO DOCENTE\nSistemas Operativos\nCURSO 2026-27\nCódigo asignatura: 2050012\nGrp 1 de Clases Teóricas"
    datos = leer_metadatos(texto)
    assert datos["asignatura"] == "Sistemas Operativos"
    assert datos["curso_academico"] == "2026-27"
    assert datos["codigo"] == "2050012"
    assert datos["grupo"] == "1"


@pytest.mark.parametrize("linea, es_articulo", [
    ("Artículo 22. Convocatorias", True),
    ("Artículo 4. Número de convocatorias", True),
    ("Disposición adicional primera. Calendario", True),
    ("el artículo 8.2 establece que", False),  # una cita dentro del texto no corta
    ("Artículo 8.2 de la normativa", False),
])
def test_articulo_solo_reconoce_titulos(linea, es_articulo):
    assert bool(ARTICULO.match(linea)) == es_articulo


def crear_pdf(ruta, paginas: list[list[str]]):
    """Crea un PDF de prueba con una línea de texto por elemento."""
    documento = pymupdf.open()
    for lineas in paginas:
        pagina = documento.new_page()
        for i, linea in enumerate(lineas):
            pagina.insert_text((50, 60 + 16 * i), linea, fontsize=10)
    documento.save(ruta)


def test_trocear_pdf_por_apartados(tmp_path):
    ruta = tmp_path / "prueba.pdf"
    crear_pdf(ruta, [
        ["PROYECTO DOCENTE", "Sistemas Operativos", "CURSO 2026-27",
         "Objetivos y resultados del aprendizaje", "Aprender a programar procesos."],
        ["PROYECTO DOCENTE", "Sistemas Operativos", "Página 2 de 2",
         "Sistemas y criterios de evaluación y calificación", "Examen final: 60 %.", "Prácticas: 40 %."],
    ])

    fragmentos = trocear_pdf(ruta)
    por_apartado = {f["apartado"]: f for f in fragmentos}

    assert set(por_apartado) == {"Objetivos y resultados del aprendizaje",
                                 "Sistemas y criterios de evaluación y calificación"}
    evaluacion = por_apartado["Sistemas y criterios de evaluación y calificación"]
    assert evaluacion["pagina"] == 2
    assert evaluacion["texto"] == "Examen final: 60 %. Prácticas: 40 %."  # sin cabeceras ni pies
    assert evaluacion["asignatura"] == "Sistemas Operativos"


def test_trocear_normativa_por_articulos(tmp_path):
    ruta = tmp_path / "normativa.pdf"
    crear_pdf(ruta, [["Artículo 4. Número de convocatorias", "Se dispone de seis convocatorias.",
                      "Artículo 22. Convocatorias", "Según el artículo 8.2 hay tres por curso."]])

    fragmentos = trocear_normativa(ruta, "Normativa de prueba")

    assert [f["apartado"] for f in fragmentos] == ["Artículo 4. Número de convocatorias",
                                                   "Artículo 22. Convocatorias"]
    assert "artículo 8.2" in fragmentos[1]["texto"]

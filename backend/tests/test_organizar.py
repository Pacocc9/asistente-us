"""Tests de los datos que se sacan del nombre de los PDFs."""
from rag.organizar import datos_del_nombre, siglas_de


def test_datos_del_nombre_de_la_us():
    assert datos_del_nombre("Proyecto_2050008_2026-27_1.pdf") == {
        "codigo": "2050008", "curso_academico": "2026-27", "grupo": "1"}


def test_datos_del_nombre_organizado():
    assert datos_del_nombre("2050035_pgpi_g2_2026-27.pdf") == {
        "codigo": "2050035", "grupo": "2", "curso_academico": "2026-27"}


def test_datos_del_nombre_desconocido():
    assert datos_del_nombre("apuntes.pdf") == {}


def test_siglas_de():
    assert siglas_de("Planificación y Gestión de Proyectos Informáticos") == "pgpi"
    assert siglas_de("Cálculo") == "calculo"

"""Tests de la API con TestClient: el RAG se sustituye por funciones falsas."""
import pytest
from fastapi.testclient import TestClient

from app import main

ASIGNATURAS = [{"siglas": "SO", "asignatura": "Sistemas Operativos"}]
FRAGMENTO = {"asignatura": "Sistemas Operativos", "siglas": "SO", "apartado": "Evaluación",
             "pagina": 5, "curso_academico": "2026-27", "texto": "..."}


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setattr(main, "asignaturas", lambda: ASIGNATURAS)
    monkeypatch.setattr(main, "responder", lambda pregunta, siglas=None: ("Respuesta", [FRAGMENTO, FRAGMENTO]))
    # Sin "with": no se ejecuta el lifespan, así no se carga el modelo de embeddings
    return TestClient(main.app)


def test_salud(cliente):
    assert cliente.get("/salud").json() == {"estado": "ok"}


def test_asignaturas(cliente):
    assert cliente.get("/asignaturas").json() == ASIGNATURAS


def test_preguntar_devuelve_respuesta_y_fuentes_sin_repetir(cliente):
    r = cliente.post("/preguntar", json={"pregunta": "¿Cómo se evalúa SO?"})
    assert r.status_code == 200
    datos = r.json()
    assert datos["respuesta"] == "Respuesta"
    assert datos["fuentes"] == [{"asignatura": "Sistemas Operativos", "siglas": "SO",
                                 "apartado": "Evaluación", "pagina": 5, "curso": "2026-27"}]


@pytest.mark.parametrize("cuerpo", [
    {"pregunta": "x"},                              # demasiado corta
    {"pregunta": "a" * 501},                        # demasiado larga
    {},                                             # sin pregunta
    {"pregunta": "¿Cómo se evalúa?", "siglas": "NOEXISTE"},  # asignatura desconocida
])
def test_preguntar_rechaza_entradas_invalidas(cliente, cuerpo):
    assert cliente.post("/preguntar", json=cuerpo).status_code == 422


def test_preguntar_si_falla_el_modelo_devuelve_503(cliente, monkeypatch):
    def falla(pregunta, siglas=None):
        raise RuntimeError("Groq no responde")

    monkeypatch.setattr(main, "responder", falla)
    r = cliente.post("/preguntar", json={"pregunta": "¿Cómo se evalúa SO?"})
    assert r.status_code == 503
    assert "Groq no responde" in r.json()["detail"]

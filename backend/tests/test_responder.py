"""Tests del RAG completo con un modelo de lenguaje falso (sin llamar a Groq)."""
from rag import responder as modulo

FRAGMENTO = {"asignatura": "Sistemas Operativos", "siglas": "SO", "apartado": "Sistemas y criterios de evaluación y calificación",
             "pagina": 5, "curso_academico": "2026-27", "texto": "Examen final: 60 %."}


class LLMFalso:
    """Guarda lo que recibe y devuelve una respuesta fija."""
    def generar(self, sistema, usuario):
        self.sistema, self.usuario = sistema, usuario
        return "El examen vale un 60 %."


def test_construir_contexto():
    contexto = modulo.construir_contexto([FRAGMENTO])
    assert "[Fragmento 1]" in contexto
    assert "Sistemas Operativos (SO)" in contexto
    assert "Página: 5" in contexto
    assert "Examen final: 60 %." in contexto


def test_responder_pasa_fragmentos_y_pregunta(monkeypatch):
    monkeypatch.setattr(modulo, "buscar", lambda pregunta, k, siglas=None: [FRAGMENTO])
    llm = LLMFalso()

    respuesta, fragmentos = modulo.responder("¿Cuánto vale el examen de SO?", llm=llm)

    assert respuesta == "El examen vale un 60 %."
    assert fragmentos == [FRAGMENTO]
    assert "Examen final: 60 %." in llm.usuario
    assert llm.usuario.endswith("Pregunta: ¿Cuánto vale el examen de SO?")


def test_responder_con_selector_filtra_e_informa_al_modelo(monkeypatch):
    recibido = {}

    def buscar_falso(pregunta, k, siglas=None):
        recibido["siglas"] = siglas
        return [FRAGMENTO]

    monkeypatch.setattr(modulo, "buscar", buscar_falso)
    llm = LLMFalso()

    modulo.responder("¿Cómo se evalúa?", llm=llm, siglas="SO")

    assert recibido["siglas"] == "SO"
    assert "[Asignatura: SO] ¿Cómo se evalúa?" in llm.usuario

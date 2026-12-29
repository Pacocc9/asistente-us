"""RAG completo: busca los fragmentos relevantes y le pide al modelo que responda con ellos."""
import sys

from rag.indice import buscar
from rag.llm import GroqLLM, ModeloLenguaje

SISTEMA = """Eres un asistente para estudiantes de la Universidad de Sevilla que responde dudas sobre los proyectos docentes de las asignaturas.

Reglas:
- Responde SOLO con la información de los fragmentos que se te proporcionan. No uses conocimiento propio.
- Usa solo fragmentos de la asignatura por la que se pregunta y de la normativa general de la US, que se aplica a todas; ignora los de otras asignaturas.
- Si los fragmentos no contienen la respuesta, dilo claramente y no inventes nada.
- Si respondes con información de los fragmentos, termina con la fuente: (Fuente: proyecto docente de <asignatura>, apartado "<apartado>", pág. <página>, curso <curso>). Si no hay respuesta, no pongas fuente. Usa siempre exactamente ese formato, con paréntesis.
- Responde en español, de forma breve y clara.
- Da el contexto necesario para no confundir: sobre cuántos puntos se califica cada parte y qué otras condiciones hacen falta para aprobar.
- Si la pregunta da por hecho algo que no aparece en los fragmentos (por ejemplo, un "primer parcial" que la asignatura no tiene), acláralo y después responde a la duda de fondo con lo que sí dicen los fragmentos."""

def construir_contexto(fragmentos: list[dict]) -> str:
    return "\n\n".join(
        f"[Fragmento {i}] Asignatura: {f.get('asignatura')} ({f.get('siglas')}) | "
        f"Apartado: {f['apartado']} | Página: {f['pagina']} | Curso: {f.get('curso_academico')}\n"
        f"{f['texto']}"
        for i, f in enumerate(fragmentos, start=1)
    )


def responder(
    pregunta: str, llm: ModeloLenguaje | None = None, k: int = 5, siglas: str | None = None
) -> tuple[str, list[dict]]:
    fragmentos = buscar(pregunta, k, siglas=siglas)
    # Si la asignatura viene del selector, la pregunta puede no nombrarla ("¿cómo se evalúa?"):
    # se la decimos al modelo para que sepa de qué asignatura hablar.
    if siglas:
        pregunta = f"[Asignatura: {siglas}] {pregunta}"
    usuario = f"Fragmentos:\n\n{construir_contexto(fragmentos)}\n\nPregunta: {pregunta}"
    llm = llm or GroqLLM()
    return llm.generar(SISTEMA, usuario), fragmentos


if __name__ == "__main__":
    respuesta, _ = responder(" ".join(sys.argv[1:]))
    print("\n" + respuesta)
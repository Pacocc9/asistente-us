"""Evalúa el asistente con un conjunto de preguntas cuya respuesta correcta conocemos.

Mide dos cosas por separado:
- Búsqueda: ¿llega al modelo algún trozo de la asignatura correcta?
- Respuesta: ¿contiene los datos clave? (o, si no hay respuesta, ¿evita inventar y citar?)
"""
import json
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

from rag.indice import buscar
from rag.responder import responder

RUTA_PREGUNTAS = Path(__file__).resolve().parents[1] / "evaluacion" / "preguntas.json"
RUTA_RESULTADOS = Path(__file__).resolve().parents[1] / "evaluacion" / "resultados"


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes y con espacios simples, para comparar sin manías."""
    texto = unicodedata.normalize("NFD", texto.lower())
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    return " ".join(texto.replace("\u202f", " ").replace("\u2011", "-").split())


def evaluar(ruta: Path = RUTA_PREGUNTAS, pausa: float = 2.0) -> None:
    casos = json.loads(ruta.read_text(encoding="utf-8"))
    resultados, aciertos_busqueda, aciertos_respuesta = [], 0, 0

    for i, caso in enumerate(casos, start=1):
        fragmentos = buscar(caso["pregunta"])
        siglas_encontradas = {f.get("siglas") for f in fragmentos}
        ok_busqueda = caso["siglas"] is None or caso["siglas"] in siglas_encontradas

        respuesta, _ = responder(caso["pregunta"])
        r = normalizar(respuesta)
        if caso.get("sin_respuesta"):
            faltan = ["(no debería citar fuente)"] if "(fuente:" in r else []
        else:
            # Cada dato puede ser un texto o una lista de alternativas: ["0,8", "0.8", "80 %"]
            faltan = [
                d for d in caso["debe_contener"]
                if not any(normalizar(alt) in r for alt in (d if isinstance(d, list) else [d]))
            ]
        ok_respuesta = not faltan

        aciertos_busqueda += ok_busqueda
        aciertos_respuesta += ok_respuesta
        print(f"{'✅' if ok_respuesta else '❌'} {i:>2}. {caso['pregunta']}")
        if not ok_busqueda:
            print(f"      búsqueda: no llegó {caso['siglas']} (llegó {sorted(s for s in siglas_encontradas if s)})")
        if faltan:
            print(f"      faltan: {faltan}")
        resultados.append({
            **caso, "respuesta": respuesta, "ok_busqueda": ok_busqueda, "faltan": faltan,
            "fragmentos": [f"{f.get('siglas')} · {f['apartado']} · p.{f['pagina']}" for f in fragmentos],
        })
        time.sleep(pausa)  # para no pasarnos del límite gratuito de Groq

    n = len(casos)
    print(f"\nBúsqueda:  {aciertos_busqueda}/{n} ({100 * aciertos_busqueda / n:.0f} %)")
    print(f"Respuesta: {aciertos_respuesta}/{n} ({100 * aciertos_respuesta / n:.0f} %)")

    RUTA_RESULTADOS.mkdir(exist_ok=True)
    salida = RUTA_RESULTADOS / f"{datetime.now():%Y-%m-%d_%H-%M}.json"
    salida.write_text(json.dumps(resultados, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Detalle guardado en {salida}")


if __name__ == "__main__":
    evaluar(Path(sys.argv[1]) if len(sys.argv) > 1 else RUTA_PREGUNTAS)

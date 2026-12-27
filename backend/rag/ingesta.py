"""Ingesta: extrae el texto de un proyecto docente en PDF y lo trocea por apartados."""
import re
import sys
from pathlib import Path

import pymupdf

# Apartados que tienen los proyectos docentes de la US, en orden
APARTADOS = [
    "Datos básicos de la asignatura",
    "Objetivos y resultados del aprendizaje",
    "Contenidos o bloques temáticos",
    "Relación detallada y ordenación temporal de los contenidos",
    "Actividades formativas y horas lectivas",
    "Sistemas y criterios de evaluación y calificación",
    "Metodología de enseñanza-aprendizaje",
    "Horarios del grupo del proyecto docente",
    "Calendario de exámenes",
    "Tribunales específicos de evaluación y apelación",
    "Sistemas y criterios de evaluación y calificación del grupo",
    "Bibliografía recomendada",
    "Información adicional",
]


def es_ruido(linea: str, asignatura: str | None) -> bool:
    """Cabeceras y pies que se repiten en cada página y no aportan nada."""
    linea = linea.strip()
    return bool(
        linea == "PROYECTO DOCENTE"
        or linea == asignatura
        or re.fullmatch(r"CURSO \d{4}-\d{2}", linea)
        or re.fullmatch(r"Última modificación \d{2}/\d{2}/\d{4}", linea)
        or re.fullmatch(r"Página \d+ de \d+", linea)
        or re.fullmatch(r"(Grupo|Grp) \d+ \(\d+\)", linea)
        # "Clases Teóricas X Grupo 1 (1)", "Grp de Clases Teórico-prácticas de X (1)"...
        or (linea.startswith(("Clases ", "Grp ")) and re.search(r"\(\d+\)$", linea))
    )


def normalizar(linea: str) -> str:
    """Quita numeración ('6.'), espacios y mayúsculas para comparar títulos."""
    linea = re.sub(r"^\s*\d+[.)]?\s*", "", linea)
    return linea.strip().rstrip(":").lower()


TITULOS = {normalizar(a): a for a in APARTADOS}


def leer_metadatos(texto: str) -> dict:
    """Busca los datos de cabecera: 'Nombre asignatura: ...', etc."""
    patrones = {
        "asignatura": r"(?-i:PROYECTO DOCENTE)\s*\n\s*(.+)",
        "codigo": r"C[oó]digo asig\w*:\s*(\d+)",
        "titulacion": r"Titulaci[oó]n:\s*(.+)",
        "curso_academico": r"CURSO\s+(\d{4}-\d{2})",
        "grupo": r"(?:Clases .+ Grupo|Grp) (\d+)",
    }
    datos = {}
    for clave, patron in patrones.items():
        encontrado = re.search(patron, texto, re.IGNORECASE)
        datos[clave] = encontrado.group(1).strip() if encontrado else None
    return datos


def trocear_pdf(ruta: Path) -> list[dict]:
    """Devuelve una lista de fragmentos, uno por apartado, con su página."""
    documento = pymupdf.open(ruta)
    texto_completo = "\n".join(pagina.get_text() for pagina in documento)
    metadatos = leer_metadatos(texto_completo)

    fragmentos = []
    actual = {"apartado": "Cabecera", "pagina": 1, "lineas": []}
    for num_pagina, pagina in enumerate(documento, start=1):
        for linea in pagina.get_text().splitlines():
            titulo = TITULOS.get(normalizar(linea))
            if titulo:  # empieza un apartado nuevo
                fragmentos.append(actual)
                actual = {"apartado": titulo, "pagina": num_pagina, "lineas": []}
            elif linea.strip() and not es_ruido(linea, metadatos["asignatura"]):
                actual["lineas"].append(linea.strip())
    fragmentos.append(actual)

    return [
        {
            **metadatos,
            "archivo": ruta.name,
            "apartado": f["apartado"],
            "pagina": f["pagina"],
            "texto": " ".join(f["lineas"]),
        }
        for f in fragmentos
        if f["lineas"]
    ]


if __name__ == "__main__":
    carpeta = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("../data/raw")
    for pdf in sorted(carpeta.glob("*.pdf")):
        fragmentos = trocear_pdf(pdf)
        print(f"\n=== {pdf.name}: {fragmentos[0]['asignatura']} ({fragmentos[0]['curso_academico']})")
        for f in fragmentos:
            print(f"  p.{f['pagina']:<3} {f['apartado']:<55} {len(f['texto']):>6} caracteres")


ARTICULO = re.compile(r"^(Art[íi]culo \d+\.\s+[A-ZÁÉÍÓÚ].*|Disposici[oó]n (adicional|transitoria|final|derogatoria) .+)$")


def trocear_normativa(ruta: Path, titulo: str) -> list[dict]:
    """Trocea una normativa de la US por artículos ('Artículo 22. Convocatorias...')."""
    documento = pymupdf.open(ruta)
    fragmentos = []
    actual = {"apartado": "Preámbulo", "pagina": 1, "lineas": []}
    for num_pagina, pagina in enumerate(documento, start=1):
        for linea in pagina.get_text().splitlines():
            linea = linea.strip()
            if ARTICULO.match(linea):
                fragmentos.append(actual)
                actual = {"apartado": linea, "pagina": num_pagina, "lineas": []}
            elif linea:
                actual["lineas"].append(linea)
    fragmentos.append(actual)
    return [
        {
            "asignatura": titulo,
            "archivo": ruta.name,
            "apartado": f["apartado"],
            "pagina": f["pagina"],
            "texto": " ".join(f["lineas"]),
        }
        for f in fragmentos
        if f["lineas"]
    ]

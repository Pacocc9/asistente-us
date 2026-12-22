"""Ordena y valida los proyectos docentes descargados a mano en data/raw.

Lee los datos de cada PDF (código, asignatura, grupo y curso), lo renombra al formato
codigo_siglas_gN_curso.pdf y avisa de duplicados o de PDFs sin evaluación del grupo.
"""
import re
import unicodedata
from pathlib import Path

from rag.ingesta import trocear_pdf

RUTA_PDFS = Path(__file__).resolve().parents[2] / "data" / "raw"
PALABRAS_VACIAS = {"de", "del", "la", "las", "el", "los", "y", "e", "a", "en", "para", "con"}

# Siglas que la gente usa y que no salen de las iniciales. Añade aquí las que haga falta.
SIGLAS_MANUALES = {
    "2050001": "fp",          # Fundamentos de Programación
    "2050002": "cin",         # Cálculo Infinitesimal y Numérico
    "2050003": "ced",         # Circuitos Electrónicos Digitales
    "2050004": "fisica",      # Fundamentos Físicos de la Informática
    "2050005": "imd",         # Introducción a la Matemática Discreta
    "2050006": "ade",         # Administración de Empresas
    "2050007": "aln",         # Álgebra Lineal y Numérica
    "2050008": "estadistica", # Estadística
    "2050009": "edc",         # Estructura de Computadores
    "2050010": "adda",        # Análisis y Diseño de Datos y Algoritmos
    "2050012": "li",          # Lógica Informática
    "2050013": "rc",          # Redes de Computadores
    "2050014": "so",          # Sistemas Operativos
    "2050015": "ac",          # Arquitectura de Computadores
    "2050016": "aiss",        # Arquitectura e Integración de Sistemas Software
    "2050017": "md",          # Matemática Discreta
    "2050020": "ir",          # Ingeniería de Requisitos
    "2050021": "msn",         # Modelado y Simulación Numérica
    "2050022": "psm",         # Procesamiento de Señales Multimedia
    "2050023": "asr",         # Arquitectura y Servicios de Redes
    "2050024": "ia",          # Inteligencia Artificial
    "2050025": "mvg",         # Modelado y Visualización Gráfica
    "2050027": "aii",         # Acceso Inteligente a la Información
    "2050028": "aae",         # Ampliación de Administración de Empresas
    "2050029": "asc",         # Aplicaciones de Soft Computing
    "2050030": "cripto",      # Criptografía
    "2050031": "di",          # Derecho en la Informática
    "2050032": "egc",         # Evolución y Gestión de la Configuración
    "2050033": "gp",          # Gestión de la Producción
    "2050034": "mcg",         # Métodos Cuantitativos de Gestión
    "2050035": "pgpi",        # Planificación y Gestión de Proyectos Informáticos
    "2050036": "tis",         # Tecnología, Informática y Sociedad
    "2050037": "cbd",         # Complementos de Bases de Datos
    "2050038": "ec",          # Estadística Computacional
    "2050039": "ispp",        # Ingeniería del Software y Práctica Profesional
    "2050041": "os",          # Optimización de Sistemas
    "2050042": "pid",         # Procesamiento de Imágenes Digitales
    "2050043": "ssii",        # Seguridad en Sistemas Informáticos y en Internet
    "2050044": "teledeteccion",  # Teledetección
    "2050046": "iissi1",      # Introducción a la Ingeniería del Software y los Sistemas de Información I
    "2050047": "iissi2",      # Introducción a la Ingeniería del Software y los Sistemas de Información II
    "2050048": "dp1",         # Diseño y Pruebas I
    "2050049": "dp2",         # Diseño y Pruebas II
    "2050050": "psg1",        # Proceso Software y Gestión I
    "2050051": "psg2",        # Proceso Software y Gestión II
}


def sin_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def siglas_de(asignatura: str) -> str:
    """'Planificación y Gestión de Proyectos Informáticos' -> 'pgpi'."""
    palabras = [p for p in re.findall(r"\w+", sin_acentos(asignatura)) if p.lower() not in PALABRAS_VACIAS]
    if len(palabras) == 1:
        return palabras[0].lower()
    return "".join(p[0] if not re.fullmatch(r"[IVX]+", p) else p for p in palabras).lower()


def datos_del_nombre(nombre: str) -> dict:
    """Saca código, grupo y curso del nombre del archivo, que es más fiable que el texto.

    Entiende el nombre con el que descarga la US (Proyecto_2050008_2026-27_1.pdf)
    y el nuestro (2050008_siglas_g1_2026-27.pdf).
    """
    if m := re.fullmatch(r"Proyecto_(\d+)_(\d{4}-\d{2})_(\d+)\.pdf", nombre):
        return {"codigo": m[1], "curso_academico": m[2], "grupo": m[3]}
    if m := re.fullmatch(r"(\d+)_[^_]+_g(\d+)_(\d{4}-\d{2})\.pdf", nombre):
        return {"codigo": m[1], "grupo": m[2], "curso_academico": m[3]}
    return {}


def organizar(carpeta: Path = RUTA_PDFS) -> None:
    vistos = {}
    for pdf in sorted(carpeta.glob("*.pdf")):
        fragmentos = trocear_pdf(pdf)
        datos = {k: v for k, v in (fragmentos[0] if fragmentos else {}).items() if v}
        datos.update(datos_del_nombre(pdf.name))  # el nombre manda sobre el texto
        codigo, asignatura = datos.get("codigo"), datos.get("asignatura")
        grupo, curso = datos.get("grupo"), datos.get("curso_academico")
        if not (codigo and asignatura and grupo and curso):
            faltan = [k for k in ("codigo", "asignatura", "grupo", "curso_academico") if not datos.get(k)]
            print(f"⚠️  {pdf.name}: no encuentro {', '.join(faltan)}")
            continue

        siglas = SIGLAS_MANUALES.get(codigo) or siglas_de(asignatura)
        nombre = f"{codigo}_{siglas}_g{grupo}_{curso}.pdf"
        if nombre in vistos:
            print(f"⚠️  {pdf.name}: duplicado de {vistos[nombre]}, lo dejo sin tocar")
            continue
        vistos[nombre] = pdf.name

        apartados = {f["apartado"] for f in fragmentos}
        if "Sistemas y criterios de evaluación y calificación del grupo" not in apartados:
            print(f"⚠️  {nombre}: no tiene 'evaluación del grupo'; revisa si la plantilla es distinta")

        if pdf.name != nombre:
            pdf.rename(pdf.with_name(nombre))
            print(f"✏️  {pdf.name} -> {nombre} ({asignatura})")
        else:
            print(f"✅ {nombre} ({asignatura})")

    print(f"\n{len(vistos)} proyectos docentes listos en {carpeta}")


if __name__ == "__main__":
    organizar()
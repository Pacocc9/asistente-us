import sys
import pymupdf

documento = pymupdf.open(sys.argv[1])
for num_pagina, pagina in enumerate(documento, start=1):
    for bloque in pagina.get_text("dict")["blocks"]:
        for linea in bloque.get("lines", []):
            texto = "".join(s["text"] for s in linea["spans"]).strip()
            negrita = all(s["flags"] & 16 for s in linea["spans"] if s["text"].strip())
            if texto and negrita:
                print(f"p.{num_pagina}: {texto}")
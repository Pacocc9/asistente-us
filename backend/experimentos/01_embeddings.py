from sentence_transformers import SentenceTransformer, util

#1. Cargamos el modelo de embeddings(la primera vez se descarga, unos cientos de MB)
modelo = SentenceTransformer("intfloat/multilingual-e5-small")

frases = [
    "¿Qué pasa si supendo el examen final?",
    "Consecuencias de no superar la prueba final",
    "¿Cuál es la nota mínima para aprobar la asignatura?",
    "Se requiere al menos un 5 sobre 10 para superar la materia",
    "¿A qué hora abre la cafetería de la escuela?",
]

#2. Convertimos cada frase en un vector (este modelo pide el prefijo "query: ")
vectores = modelo.encode(["query: "+ f for f in frases], normalize_embeddings=True)
print("Cada frase es un vector de", vectores.shape[1], "números")
print("Primeros 5 números de la frase 1:", vectores[0][:5])
print()

#3. Comparamos todas las frases entre sí con la similitud del coseno 
similitudes = util.cos_sim(vectores, vectores)
for i in range(len(frases)):
    for j in range(i + 1, len(frases)):
        print(f"{similitudes[i][j]:.2f} {frases[i]} <-> {frases[j]}")
"""Embeddings con ONNX Runtime: el mismo modelo E5, pero sin PyTorch.

PyTorch + sentence-transformers ocupan ~2 GB de disco y no caben en los 512 MB de RAM
del plan gratuito de Render. Aquí cargamos la versión ONNX cuantizada a 8 bits que
publica el propio autor del modelo (118 MB) y hacemos a mano lo que hacía
sentence-transformers: tokenizar, pasar por el modelo y hacer la media de los tokens.
"""
import numpy as np
import onnxruntime as ort
import sentencepiece as spm
from huggingface_hub import hf_hub_download

MODELO = "intfloat/multilingual-e5-small"
ARCHIVO_ONNX = "onnx/model_qint8_avx512_vnni.onnx"  # cuantizado: vectores ~99,6 % iguales al original
MAX_TOKENS = 512
# Tokens especiales de XLM-RoBERTa (la base de E5 multilingüe)
INICIO, RELLENO, FIN, DESCONOCIDO = 0, 1, 2, 3


class Embeddings:
    def __init__(self, modelo: str = MODELO, archivo_onnx: str = ARCHIVO_ONNX):
        # Usamos el tokenizador SentencePiece original (5 MB) y no tokenizer.json,
        # que al cargarlo ocupa ~280 MB de RAM
        self.tokenizador = spm.SentencePieceProcessor(
            model_file=hf_hub_download(modelo, "sentencepiece.bpe.model")
        )
        opciones = ort.SessionOptions()
        opciones.enable_cpu_mem_arena = False  # menos memoria reservada de antemano
        opciones.intra_op_num_threads = 1  # Render da 0,1 CPU: más hilos solo gastan memoria
        self.sesion = ort.InferenceSession(
            hf_hub_download(modelo, archivo_onnx), opciones, providers=["CPUExecutionProvider"]
        )

    def tokens(self, texto: str) -> list[int]:
        """Ids como los de XLM-RoBERTa: SentencePiece desplazado en 1 y <s> ... </s>."""
        ids = [i + 1 if i else DESCONOCIDO for i in self.tokenizador.encode(texto)]
        return [INICIO, *ids[: MAX_TOKENS - 2], FIN]

    def _uno(self, texto: str) -> np.ndarray:
        ids = np.array([self.tokens(texto)], dtype=np.int64)
        mascara = np.ones_like(ids)
        salida = self.sesion.run(
            None, {"input_ids": ids, "attention_mask": mascara, "token_type_ids": np.zeros_like(ids)}
        )[0]
        return salida[0].mean(axis=0)  # media de los vectores de todos los tokens, como hace E5

    def encode(self, textos: str | list[str], normalize_embeddings: bool = True,
               show_progress_bar: bool = False) -> np.ndarray:
        """Misma forma de uso que SentenceTransformer.encode.

        Va de uno en uno y no por lotes a propósito: el modelo cuantizado calcula su
        escala con todo el lote, así que el mismo texto daría un vector algo distinto
        según con qué otros textos fuera. Uno a uno, indexar y preguntar dan lo mismo.
        """
        uno_solo = isinstance(textos, str)
        lista = [textos] if uno_solo else list(textos)
        vectores = []
        for n, texto in enumerate(lista, start=1):
            vectores.append(self._uno(texto))
            if show_progress_bar and n % 200 == 0:
                print(f"  {n}/{len(lista)} embeddings")
        vectores = np.array(vectores)
        if normalize_embeddings:
            vectores /= np.linalg.norm(vectores, axis=1, keepdims=True)
        return vectores[0] if uno_solo else vectores

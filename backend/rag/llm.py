"""Modelo de lenguaje. Todo el proyecto usa esta interfaz, así cambiar de proveedor es cambiar una clase."""
import os
from typing import Protocol

from dotenv import load_dotenv
from groq import Groq

load_dotenv()  # lee el .env de la raíz del proyecto


class ModeloLenguaje(Protocol):
    def generar(self, sistema: str, usuario: str) -> str: ...


class GroqLLM:
    def __init__(self, modelo: str | None = None):
        self.cliente = Groq(api_key=os.environ["GROQ_API_KEY"])
        self.modelo = modelo or os.getenv("LLM_MODEL", "openai/gpt-oss-120b")

    def generar(self, sistema: str, usuario: str) -> str:
        respuesta = self.cliente.chat.completions.create(
            model=self.modelo,
            messages=[
                {"role": "system", "content": sistema},
                {"role": "user", "content": usuario},
            ],
            temperature=0.2,  # poca creatividad: queremos respuestas fieles al texto
        )
        return respuesta.choices[0].message.content
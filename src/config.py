"""Configuración: todas las claves vienen de variables de entorno o de st.secrets."""
import os

from dotenv import load_dotenv

load_dotenv()
# El checkpointer solo deserializa tipos seguros (recomendación de LangGraph).
os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")

EMBEDDING_DIM = 768   # debe coincidir con vector(768) en supabase/schema.sql
CHUNK_SIZE = 900
CHUNK_OVERLAP = 150
TOP_K = 4
MAX_PREGUNTA = 2000
IDIOMAS = ["Inglés", "Francés", "Portugués", "Italiano"]
NIVELES = ["A1", "A2", "B1", "B2", "C1"]
MODOS = {"web": "🌐 Buscar en la web", "imagen": "🎨 Crear una imagen", "clima": "🌤 Ver el clima",
         "correo": "✉️ Enviarme por correo", "voz": "🔊 Pronunciar"}
BANDERAS = {"Inglés": "🇬🇧", "Francés": "🇫🇷", "Portugués": "🇧🇷", "Italiano": "🇮🇹"}
DESCRIPCION_NIVEL = {"A1": "Principiante", "A2": "Elemental", "B1": "Intermedio",
                     "B2": "Intermedio alto", "C1": "Avanzado"}


def get(nombre: str, defecto: str | None = None) -> str:
    valor = os.environ.get(nombre)
    if not valor:
        try:
            import streamlit as st

            valor = st.secrets.get(nombre)
        except Exception:
            valor = None
    valor = valor or defecto
    if not valor:
        raise RuntimeError(f"Falta la variable de entorno {nombre}")
    return valor


def opcional(nombre: str) -> str | None:
    """Variable que puede no existir (por ejemplo, las del correo)."""
    try:
        return get(nombre)
    except RuntimeError:
        return None


def modelo_chat() -> str:
    return get("GEMINI_MODEL", "gemini-3.5-flash-lite")


def modelo_imagen() -> str:
    return get("IMAGE_MODEL", "gemini-3.1-flash-image")


def modelo_voz() -> str:
    return get("TTS_MODEL", "gemini-3.8-flash-tts")


def embeddings():
    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    return GoogleGenerativeAIEmbeddings(
        model=get("EMBEDDING_MODEL", "gemini-embedding-001"),
        google_api_key=get("GOOGLE_API_KEY"),
    )

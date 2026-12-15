"""Carga documentos (PDF, TXT, MD o web), los divide y guarda sus embeddings en Supabase.

Uso:  python ingest.py                      (todo lo de ./documentos)
      python ingest.py --url https://...    (además, una página web)
"""
import argparse
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from supabase import create_client

from src import config

CARPETA = Path(__file__).with_name("documentos")


def leer_archivo(ruta: Path):
    """Devuelve pares (página, texto)."""
    if ruta.suffix.lower() == ".pdf":
        return [(i, p.extract_text() or "") for i, p in enumerate(PdfReader(ruta).pages, 1)]
    return [(None, ruta.read_text(encoding="utf-8"))]


def leer_web(url: str):
    r = requests.get(url, timeout=20)
    r.raise_for_status()
    sopa = BeautifulSoup(r.content, "html.parser")
    for etiqueta in sopa(["script", "style", "nav", "footer", "header"]):
        etiqueta.decompose()
    return [(None, sopa.get_text("\n", strip=True))]


def fragmentar(paginas):
    divisor = RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE,
        chunk_overlap=config.CHUNK_OVERLAP,
        separators=["\n## ", "\n\n", "\n", ". ", " ", ""],
    )
    trozos = [(pag, t) for pag, texto in paginas for t in divisor.split_text(texto)]
    return [{"pagina": pag, "fragmento": i, "contenido": t} for i, (pag, t) in enumerate(trozos, 1)]


def guardar(sb, modelo, fuente: str, filas: list[dict]):
    if not filas:
        print(f"  {fuente}: sin texto (¿PDF escaneado?), se omite")
        return
    vectores = []
    for i in range(0, len(filas), 20):
        vectores += modelo.embed_documents(
            [f["contenido"] for f in filas[i : i + 20]],
            task_type="RETRIEVAL_DOCUMENT",
            output_dimensionality=config.EMBEDDING_DIM,
        )
        if i + 20 < len(filas):
            time.sleep(15)  # respeta el límite del plan gratuito
    for fila, vector in zip(filas, vectores, strict=True):
        fila.update(fuente=fuente, embedding=vector)
    sb.table("documentos").delete().eq("fuente", fuente).execute()  # re-ejecutable
    sb.table("documentos").insert(filas).execute()
    print(f"  {fuente}: {len(filas)} fragmentos")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", action="append", default=[])
    args = parser.parse_args()

    sb = create_client(config.get("SUPABASE_URL"), config.get("SUPABASE_SECRET_KEY"))
    modelo = config.embeddings()
    vigentes = set()
    for ruta in sorted(CARPETA.iterdir()):
        if ruta.suffix.lower() in {".pdf", ".txt", ".md"}:
            guardar(sb, modelo, ruta.name, fragmentar(leer_archivo(ruta)))
            vigentes.add(ruta.name)
    for url in args.url:
        guardar(sb, modelo, url, fragmentar(leer_web(url)))
        vigentes.add(url)
    # Elimina los documentos antiguos que ya no están en ./documentos
    existentes = {f["fuente"] for f in sb.table("documentos").select("fuente").execute().data}
    for obsoleta in existentes - vigentes:
        sb.table("documentos").delete().eq("fuente", obsoleta).execute()
        print(f"  {obsoleta}: eliminado (ya no está en ./documentos)")
    print("Ingesta terminada.")


if __name__ == "__main__":
    main()

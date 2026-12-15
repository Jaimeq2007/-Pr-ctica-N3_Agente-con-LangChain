"""Prepara Supabase (tablas, vector store, memoria y permisos). Ejecutar una vez."""
from pathlib import Path

import psycopg

from src import config
from src.agent import crear_checkpointer

TABLAS_MEMORIA = ["checkpoints", "checkpoint_blobs", "checkpoint_writes", "checkpoint_migrations"]


def main():
    url = config.get("DATABASE_URL")
    sql = Path(__file__).with_name("supabase").joinpath("schema.sql").read_text(encoding="utf-8")
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(sql)

    saver = crear_checkpointer()
    saver.setup()
    saver.conn.close()

    # IMPORTANTE: sin RLS, las tablas de memoria quedarían expuestas por la API de Supabase.
    with psycopg.connect(url, autocommit=True) as conn:
        for tabla in TABLAS_MEMORIA:
            conn.execute(f"alter table public.{tabla} enable row level security")
            conn.execute(f"revoke all on public.{tabla} from anon, authenticated")
        conn.execute("notify pgrst, 'reload schema'")
    print("Supabase listo.")


if __name__ == "__main__":
    main()

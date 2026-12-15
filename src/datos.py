"""Usuarios y conversaciones con Supabase. RLS garantiza que cada quien ve lo suyo."""
from datetime import datetime, timezone

from supabase import Client, create_client

from src import config


def nuevo_cliente() -> Client:
    """Un cliente POR sesión de navegador: nunca se comparte entre usuarios."""
    return create_client(config.get("SUPABASE_URL"), config.get("SUPABASE_KEY"))


def listar(sb: Client) -> list[dict]:
    return (sb.table("conversaciones").select("id,titulo,idioma,nivel,updated_at")
            .order("updated_at", desc=True).execute().data)


def obtener(sb: Client, conv_id: str) -> dict | None:
    filas = sb.table("conversaciones").select("id,idioma,nivel").eq("id", conv_id).execute().data
    return filas[0] if filas else None


def es_propia(sb: Client, conv_id: str) -> bool:
    return obtener(sb, conv_id) is not None


def crear(sb: Client, titulo: str, idioma: str = "Inglés", nivel: str = "A1") -> str:
    fila = {"titulo": titulo[:60], "idioma": idioma, "nivel": nivel}
    return sb.table("conversaciones").insert(fila).execute().data[0]["id"]


def tocar(sb: Client, conv_id: str) -> None:
    ahora = datetime.now(timezone.utc).isoformat()
    sb.table("conversaciones").update({"updated_at": ahora}).eq("id", conv_id).execute()


def borrar(sb: Client, conv_id: str) -> None:
    sb.table("conversaciones").delete().eq("id", conv_id).execute()


def thread_id(user_id: str, conv_id: str) -> str:
    return f"{user_id}:{conv_id}"

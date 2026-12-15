"""Convierte el historial del checkpointer en turnos para la interfaz."""
import base64
import re

PERFIL = re.compile(r"^\[PERFIL\].*?\[/PERFIL\]\s*", re.S)
DOCUMENTO = re.compile(r'^<documento nombre="([^"]*)"')


def texto_de(mensaje) -> str:
    contenido = mensaje.content
    if isinstance(contenido, str):
        return contenido
    partes = []
    for bloque in contenido:
        if isinstance(bloque, str):
            partes.append(bloque)
        elif isinstance(bloque, dict) and bloque.get("type") == "text":
            partes.append(bloque.get("text", ""))
    return "".join(partes)


def sanear(texto: str) -> str:
    """Quita imágenes Markdown (vía típica para filtrar datos tras una inyección)."""
    return re.sub(r"!\[[^\]]*\]\s*(\([^)]*\)|\[[^\]]*\])", "[imagen bloqueada]", texto)


def _decodificar(b64: str) -> bytes:
    try:
        return base64.b64decode(b64)
    except Exception:
        return b""


def _turno_usuario(m) -> dict:
    bloques = ([{"type": "text", "text": m.content}] if isinstance(m.content, str)
               else [b if isinstance(b, dict) else {"type": "text", "text": str(b)} for b in m.content])
    turno = {"pregunta": "", "adjuntos": [], "respuesta": "", "fuentes": [], "web": [], "medios": [], "herramientas": []}
    for b in bloques:
        tipo = b.get("type")
        if tipo == "text":
            texto = b.get("text", "")
            doc = DOCUMENTO.match(texto)
            if doc:
                turno["adjuntos"].append({"tipo": "documento", "nombre": doc.group(1)})
            else:
                turno["pregunta"] += PERFIL.sub("", texto)
        elif tipo in ("image", "audio") and b.get("base64"):
            turno["adjuntos"].append({"tipo": "imagen" if tipo == "image" else "audio",
                                      "bytes": _decodificar(b["base64"]),
                                      "mime": b.get("mime_type", "")})
    return turno


def agrupar_turnos(mensajes) -> list[dict]:
    turnos: list[dict] = []
    for m in mensajes:
        if m.type == "human":
            turnos.append(_turno_usuario(m))
        elif not turnos:
            continue
        elif m.type == "tool":
            turnos[-1]["herramientas"].append(m.name)
            artefacto = getattr(m, "artifact", None)
            if isinstance(artefacto, list):
                for a in artefacto:
                    if not isinstance(a, dict):
                        continue
                    if a.get("tipo") == "fuente":
                        turnos[-1]["fuentes"].append(a)
                    elif a.get("tipo") == "web":
                        turnos[-1]["web"].append(a)
                    elif a.get("tipo") in ("imagen", "audio"):
                        turnos[-1]["medios"].append(
                            {**a, "bytes": _decodificar(a.get("b64", ""))})
        elif m.type == "ai":
            texto = texto_de(m)
            if texto:
                turnos[-1]["respuesta"] += sanear(texto)
    return turnos

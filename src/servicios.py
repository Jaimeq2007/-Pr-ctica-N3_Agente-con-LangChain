"""Servicios externos (sin dependencias de LangChain, para poder probarlos solos)."""
import base64
import io
import logging
import re
import smtplib
import threading
import time
import wave
import xml.etree.ElementTree as ET
from email.message import EmailMessage
from urllib.parse import quote

import requests

from src import config

log = logging.getLogger(__name__)

CODIGOS_DICCIONARIO = {"en", "es", "fr", "it", "pt-BR", "de"}
CODIGOS_TRADUCCION = {"es", "en", "fr", "pt", "it", "de"}
PALABRA = re.compile(r"[^\W\d_]+(?:['’\-][^\W\d_]+)*")
SVG_NS = "http://www.w3.org/2000/svg"


class ServicioError(Exception):
    """Error con un mensaje apto para mostrar al agente o al usuario."""


def _linea(texto: str, maximo: int) -> str:
    """Texto de una sola línea, sin caracteres que rompan Markdown."""
    limpio = " ".join(str(texto).split())[:maximo]
    return re.sub(r"[\[\]()<>]", "", limpio)


# ----------------------------------------------------------------------------- diccionario
def definir(palabra: str, idioma: str = "en") -> str:
    palabra = palabra.strip()
    if idioma not in CODIGOS_DICCIONARIO:
        raise ServicioError(f"Idioma no soportado. Usa uno de: {', '.join(sorted(CODIGOS_DICCIONARIO))}.")
    if len(palabra) > 40 or not PALABRA.fullmatch(palabra):
        raise ServicioError("Envía una sola palabra (solo letras, guion o apóstrofo).")
    r = requests.get(
        f"https://api.dictionaryapi.dev/api/v2/entries/{idioma}/{quote(palabra.lower())}", timeout=10
    )
    if r.status_code == 404:
        return f"No encontré '{palabra}' en el diccionario ({idioma})."
    r.raise_for_status()
    entradas = r.json()
    fonetica = next((p["text"] for e in entradas for p in e.get("phonetics", []) if p.get("text")), "")
    lineas = [f"Palabra: {palabra}" + (f"  Fonética: {fonetica}" if fonetica else "")]
    for significado in entradas[0].get("meanings", [])[:3]:
        lineas.append(f"({significado.get('partOfSpeech', '?')})")
        for d in significado.get("definitions", [])[:2]:
            lineas.append(f"- {d.get('definition', '')}")
            if d.get("example"):
                lineas.append(f"  Ejemplo: {d['example']}")
    lineas.append("Fuente: dictionaryapi.dev")
    return "\n".join(lineas)


# ----------------------------------------------------------------------------- traducción
def traducir(texto: str, origen: str, destino: str) -> str:
    texto = texto.strip()
    if origen not in CODIGOS_TRADUCCION or destino not in CODIGOS_TRADUCCION or origen == destino:
        raise ServicioError(f"Idiomas válidos: {', '.join(sorted(CODIGOS_TRADUCCION))} (origen y destino distintos).")
    if not texto or len(texto) > 450:
        raise ServicioError("El texto debe tener entre 1 y 450 caracteres.")
    r = requests.get(
        "https://api.mymemory.translated.net/get",
        params={"q": texto, "langpair": f"{origen}|{destino}"},
        timeout=10,
    )
    r.raise_for_status()
    datos = r.json()
    if str(datos.get("responseStatus")) != "200":
        raise ServicioError("El servicio de traducción rechazó la solicitud.")
    return f"{datos['responseData']['translatedText']}\n(Traducción automática, fuente: MyMemory)"


# ----------------------------------------------------------------------------- clima
def clima(ciudad: str) -> str:
    ciudad = " ".join(ciudad.split())[:80]
    if not ciudad:
        raise ServicioError("Falta el nombre de la ciudad.")
    geo = requests.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": ciudad, "count": 1, "language": "es"},
        timeout=10,
    )
    geo.raise_for_status()
    lugares = geo.json().get("results")
    if not lugares:
        return f"No encontré la ciudad '{ciudad}'."
    lugar = lugares[0]
    r = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lugar["latitude"],
            "longitude": lugar["longitude"],
            "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
            "forecast_days": 3,
            "timezone": "auto",
        },
        timeout=10,
    )
    r.raise_for_status()
    datos = r.json()
    c, d = datos["current"], datos["daily"]
    lineas = [f"Clima ahora en {lugar['name']}, {lugar.get('country', '')}: {c['temperature_2m']} °C, "
              f"humedad {c['relative_humidity_2m']} %, precipitación {c['precipitation']} mm, "
              f"viento {c['wind_speed_10m']} km/h."]
    for i, dia in enumerate(d["time"]):
        lineas.append(f"- {dia}: mínima {d['temperature_2m_min'][i]} °C, máxima {d['temperature_2m_max'][i]} °C, "
                      f"lluvia {d['precipitation_sum'][i]} mm")
    lineas.append("Fuente: Open-Meteo")
    return "\n".join(lineas)


# ----------------------------------------------------------------------------- búsqueda web
def _web_gemini(consulta: str) -> tuple[str, list[dict]]:
    from google import genai
    from google.genai import types

    cliente = genai.Client(api_key=config.get("GOOGLE_API_KEY"))
    r = cliente.models.generate_content(
        model=config.modelo_chat(),
        contents=consulta,
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())], temperature=0.2),
    )
    texto = (r.text or "").strip()
    meta = getattr(r.candidates[0], "grounding_metadata", None)
    fuentes = []
    for trozo in (getattr(meta, "grounding_chunks", None) or []):
        web = getattr(trozo, "web", None)
        if web and web.uri:
            fuentes.append({"titulo": web.title or web.uri, "url": web.uri})
    if not texto:
        raise RuntimeError("Respuesta vacía")
    return texto, fuentes


def _web_tavily(consulta: str) -> tuple[str, list[dict]]:
    clave = config.get("TAVILY_API_KEY")
    r = requests.post(
        "https://api.tavily.com/search",
        headers={"Authorization": f"Bearer {clave}"},
        json={"query": consulta, "max_results": 5},
        timeout=20,
    )
    r.raise_for_status()
    resultados = r.json().get("results", [])
    if not resultados:
        raise RuntimeError("Sin resultados")
    texto = "\n".join(f"- {x.get('title', '')}: {str(x.get('content', ''))[:400]}" for x in resultados)
    fuentes = [{"titulo": x.get("title") or x["url"], "url": x["url"]} for x in resultados if x.get("url")]
    return texto, fuentes


def buscar_web(consulta: str) -> tuple[str, list[dict]]:
    """Devuelve (texto, fuentes). Gemini con Google Search y, si falla, Tavily (opcional)."""
    consulta = " ".join(consulta.split())[:300]
    if not consulta:
        raise ServicioError("Falta la consulta de búsqueda.")
    metodos = [("Gemini", _web_gemini)]
    if config.opcional("TAVILY_API_KEY"):
        metodos.append(("Tavily", _web_tavily))
    for nombre, funcion in metodos:
        try:
            texto, fuentes = funcion(consulta)
        except Exception as e:
            log.warning("Búsqueda web con %s falló: %s", nombre, str(e)[:200])
            continue
        vistas, limpias = set(), []
        for f in fuentes:
            url = str(f["url"])
            if url.startswith("https://") and url not in vistas and len(limpias) < 5:
                vistas.add(url)
                limpias.append({"titulo": _linea(f["titulo"], 90) or "Fuente", "url": url})
        return texto.replace("<", "‹").replace(">", "›")[:4000], limpias
    raise ServicioError("No pude buscar en la web ahora (límite de uso o servicio no disponible).")


# ----------------------------------------------------------------------------- correo
_envios: dict[str, list[float]] = {}
_candado = threading.Lock()
MAX_CORREOS_POR_HORA = 5


def enviar_correo(destino: str, asunto: str, cuerpo: str) -> str:
    """Envía un correo de texto. El destino lo fija la aplicación (el propio usuario)."""
    usuario, clave = config.opcional("SMTP_USER"), config.opcional("SMTP_PASSWORD")
    if not usuario or not clave:
        raise ServicioError("El envío de correo no está configurado en este despliegue.")
    asunto = " ".join(asunto.split())[:120] or "Material de estudio"
    cuerpo = cuerpo.strip()[:5000]
    if not cuerpo:
        raise ServicioError("Falta el contenido del correo.")
    with _candado:
        ahora = time.time()
        recientes = [t for t in _envios.get(destino, []) if ahora - t < 3600]
        if len(recientes) >= MAX_CORREOS_POR_HORA:
            raise ServicioError("Alcanzaste el límite de correos por hora. Inténtalo más tarde.")
        _envios[destino] = recientes + [ahora]

    mensaje = EmailMessage()
    mensaje["From"] = f"Lingo <{usuario}>"
    mensaje["To"] = destino
    mensaje["Subject"] = f"[Lingo] {asunto}"
    mensaje.set_content(cuerpo + "\n\n--\nEnviado por Lingo, tu tutor de idiomas.")
    servidor = config.opcional("SMTP_HOST") or "smtp.gmail.com"
    puerto = int(config.opcional("SMTP_PORT") or 465)
    with smtplib.SMTP_SSL(servidor, puerto, timeout=20) as smtp:
        smtp.login(usuario, clave)
        smtp.send_message(mensaje)
    return f"Correo enviado a {destino}."


# ----------------------------------------------------------------------------- imágenes
SVG_ETIQUETAS = {"svg", "g", "rect", "circle", "ellipse", "line", "polyline", "polygon", "path",
                 "text", "tspan", "defs", "lineargradient", "radialgradient", "stop", "title", "desc"}
SVG_ATRIBUTOS = {"viewbox", "width", "height", "x", "y", "x1", "x2", "y1", "y2", "cx", "cy", "r", "rx",
                 "ry", "fx", "fy", "d", "points", "fill", "stroke", "stroke-width", "stroke-linecap",
                 "stroke-linejoin", "stroke-dasharray", "opacity", "fill-opacity", "stroke-opacity",
                 "transform", "offset", "stop-color", "stop-opacity", "id", "gradientunits",
                 "gradienttransform", "font-size", "font-family", "font-weight", "text-anchor",
                 "version", "preserveaspectratio", "fill-rule"}
_PELIGROSO = re.compile(r"javascript:|data:|https?:|//|url\((?!\s*#)", re.I)


def sanear_svg(texto: str) -> bytes:
    """Deja solo formas básicas: sin scripts, enlaces, imágenes ni estilos externos."""
    m = re.search(r"<svg\b.*</svg>", texto, re.S | re.I)
    if not m or len(m.group(0)) > 60000 or re.search(r"<!(DOCTYPE|ENTITY)", texto, re.I):
        raise ValueError("SVG no válido")
    raiz = ET.fromstring(m.group(0))

    def limpiar(nodo) -> bool:
        if nodo.tag.split("}")[-1].lower() not in SVG_ETIQUETAS:
            return False
        for atributo in list(nodo.attrib):
            nombre = atributo.split("}")[-1].lower()
            if nombre not in SVG_ATRIBUTOS or _PELIGROSO.search(nodo.attrib[atributo]):
                del nodo.attrib[atributo]
        for hijo in list(nodo):
            if not limpiar(hijo):
                nodo.remove(hijo)
        return True

    if raiz.tag.split("}")[-1].lower() != "svg" or not limpiar(raiz):
        raise ValueError("SVG no válido")
    ET.register_namespace("", SVG_NS)
    if "}" not in raiz.tag:
        raiz.set("xmlns", SVG_NS)
    if not raiz.get("viewBox") and not raiz.get("viewbox"):
        raiz.set("viewBox", "0 0 512 512")
    return ET.tostring(raiz, encoding="utf-8")


def _comprimir(datos: bytes) -> tuple[bytes, str]:
    """Reduce la imagen para que el historial no crezca demasiado."""
    try:
        from PIL import Image

        img = Image.open(io.BytesIO(datos))
        img.thumbnail((1024, 1024))
        salida = io.BytesIO()
        img.convert("RGB").save(salida, "JPEG", quality=85)
        return salida.getvalue(), "image/jpeg"
    except Exception:
        return datos, "image/png"


def _imagen_gemini(prompt: str) -> bytes:
    from google import genai
    from google.genai import types

    cliente = genai.Client(api_key=config.get("GOOGLE_API_KEY"))
    r = cliente.models.generate_content(
        model=config.modelo_imagen(),
        contents=prompt,
        config=types.GenerateContentConfig(response_modalities=["TEXT", "IMAGE"]),
    )
    for parte in r.candidates[0].content.parts:
        d = getattr(parte, "inline_data", None)
        if d and d.data:
            return base64.b64decode(d.data) if isinstance(d.data, str) else d.data
    raise RuntimeError("El modelo no devolvió ninguna imagen")


def _ilustracion_svg(descripcion: str) -> bytes:
    """Alternativa gratuita: el modelo de chat dibuja una ilustración vectorial sencilla."""
    from google import genai
    from google.genai import types

    cliente = genai.Client(api_key=config.get("GOOGLE_API_KEY"))
    r = cliente.models.generate_content(
        model=config.modelo_chat(),
        contents=("Dibuja con código SVG una ilustración sencilla, de estilo plano y colores sólidos y "
                  "agradables, de: " + descripcion + ".\nReglas: un único elemento <svg> con "
                  'viewBox="0 0 512 512" y fondo de color suave; usa solo rect, circle, ellipse, path, '
                  "polygon, line y g; sin texto, sin scripts, sin imágenes ni enlaces externos. "
                  "Responde SOLO con el código SVG."),
        config=types.GenerateContentConfig(temperature=0.7),
    )
    return sanear_svg(r.text or "")


def imagen(descripcion: str) -> tuple[bytes, str, str]:
    """Devuelve (bytes, mime, proveedor). Gemini imagen (de pago) o ilustración vectorial (gratis)."""
    descripcion = " ".join(descripcion.split())[:400]
    if not descripcion:
        raise ServicioError("Falta la descripción de la imagen.")
    prompt = ("Ilustración didáctica clara y sencilla para aprender vocabulario, "
              "sin texto ni letras dentro de la imagen: " + descripcion)
    try:
        datos, mime = _comprimir(_imagen_gemini(prompt))
        return datos, mime, "Gemini imagen"
    except Exception as e:
        log.warning("Generación de imagen con Gemini falló: %s", str(e)[:200])
    try:
        return _ilustracion_svg(descripcion), "image/svg+xml", "ilustración vectorial dibujada por Gemini"
    except Exception as e:
        log.warning("Ilustración vectorial falló: %s", str(e)[:200])
    raise ServicioError("No pude generar la imagen ahora. Describe la imagen con palabras.")


# ----------------------------------------------------------------------------- voz
def wav_desde_pcm(pcm: bytes, frecuencia: int = 24000) -> bytes:
    """Envuelve audio PCM de 16 bits, mono, en un contenedor WAV."""
    salida = io.BytesIO()
    with wave.open(salida, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(frecuencia)
        w.writeframes(pcm)
    return salida.getvalue()


def voz(texto: str) -> bytes:
    """Genera un WAV con la pronunciación del texto (el idioma se detecta solo)."""
    texto = " ".join(texto.split())[:300]
    if not texto:
        raise ServicioError("Falta el texto a pronunciar.")
    from google import genai

    cliente = genai.Client(api_key=config.get("GOOGLE_API_KEY"))
    intentos = [
        {"response_modalities": ["AUDIO"],
         "speech_config": {"voice_config": {"prebuilt_voice_config": {"voice_name": "Kore"}}}},
        {"response_modalities": ["AUDIO"]},
    ]
    for cfg in intentos:
        try:
            r = cliente.models.generate_content(model=config.modelo_voz(), contents=texto, config=cfg)
            d = r.candidates[0].content.parts[0].inline_data.data
            if isinstance(d, str):
                d = base64.b64decode(d)
            return d if d[:4] == b"RIFF" else wav_desde_pcm(d)
        except Exception as e:
            log.warning("Generación de voz falló: %s", str(e)[:200])
    raise ServicioError("No pude generar el audio ahora. Inténtalo en un minuto.")

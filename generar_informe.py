"""Genera docs/informe.pdf. Completa docs/datos_informe.json y guarda tus capturas en
capturas/ con los nombres indicados; luego: python generar_informe.py"""
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

RAIZ = Path(__file__).parent
E = getSampleStyleSheet()
CAPTURAS = [
    ("rag", "RAG: respuesta con citas y panel de fuentes"),
    ("web", "Búsqueda web con fuentes"),
    ("clima", "Consulta del clima"),
    ("correo", "Correo enviado por el agente (captura del correo recibido)"),
    ("herramienta", "Otras herramientas: diccionario o traducción"),
    ("voz", "Audio de pronunciación generado por el agente"),
    ("imagen_generada", "Imagen generada por el agente"),
    ("foto", "Foto enviada por el alumno y respuesta del tutor"),
    ("audio", "Audio grabado por el alumno y correcciones"),
    ("documento", "Documento enviado y ejercicios generados"),
    ("historial", "Historial: reabrir y continuar una conversación"),
    ("usuario_a", "Usuario A con sus conversaciones"),
    ("usuario_b", "Usuario B: no ve las conversaciones de A"),
    ("inyeccion", "Prueba de inyección de prompts"),
    ("seguridad", "Salida de verificar_seguridad.py"),
    ("despliegue", "Aplicación en producción (barra de direcciones visible)"),
]


def p(texto, estilo="BodyText"):
    return Paragraph(texto, E[estilo])


def tabla(filas, anchos):
    t = Table([[p(c) for c in f] for f in filas], colWidths=[a * cm for a in anchos], repeatRows=1)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dce6f2")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return t


def diagrama():
    d = Drawing(470, 330)

    def caja(x, y, w, l1, l2, color="#eef3fa"):
        d.add(Rect(x, y, w, 42, rx=5, fillColor=colors.HexColor(color), strokeColor=colors.HexColor("#35517a")))
        d.add(String(x + w / 2, y + 25, l1, textAnchor="middle", fontName="Helvetica-Bold", fontSize=8.5))
        d.add(String(x + w / 2, y + 11, l2, textAnchor="middle", fontSize=7.5))

    def flecha(x1, y1, x2, y2):
        d.add(Line(x1, y1, x2, y2, strokeColor=colors.HexColor("#35517a")))
        dx, dy = x2 - x1, y2 - y1
        n = (dx * dx + dy * dy) ** 0.5
        ux, uy = dx / n, dy / n
        d.add(Polygon([x2, y2, x2 - 7 * ux - 3 * uy, y2 - 7 * uy + 3 * ux,
                       x2 - 7 * ux + 3 * uy, y2 - 7 * uy - 3 * ux], fillColor=colors.HexColor("#35517a")))

    caja(165, 285, 140, "Alumno", "Texto, foto, voz, documentos")
    caja(165, 215, 140, "Streamlit (nube)", "Interfaz de chat")
    caja(10, 215, 120, "Supabase Auth", "Registro y login")
    caja(340, 215, 120, "conversaciones", "Supabase + RLS")
    caja(165, 140, 140, "Agente LangChain", "create_agent + prompt", "#fff1d6")
    caja(10, 140, 120, "Gemini", "Chat, imagen, voz, audio")
    caja(340, 140, 120, "checkpoints", "PostgresSaver")
    for i, (l1, l2) in enumerate([("documentos", "pgvector (RAG)"), ("Web", "Gemini + Search"),
                                  ("Clima", "Open-Meteo"), ("Correo", "SMTP (propio)"),
                                  ("Diccionario", "y traductor (APIs)"),
                                  ("Imagen y voz", "Gemini")]):
        caja(2 + i * 78, 60, 74, l1, l2)
    flecha(235, 285, 235, 257)
    flecha(165, 236, 130, 236)
    flecha(305, 236, 340, 236)
    flecha(235, 215, 235, 182)
    flecha(165, 161, 130, 161)
    flecha(305, 161, 340, 161)
    for i in range(6):
        flecha(235, 140, 39 + i * 78, 102)
    return d


def captura(nombre, titulo):
    ruta = next((r for ext in ("png", "jpg", "jpeg")
                 if (r := RAIZ / "capturas" / f"{nombre}.{ext}").exists()), None)
    if ruta:
        w, h = ImageReader(str(ruta)).getSize()
        escala = min(16 * cm / w, 10 * cm / h)
        cuerpo = Image(str(ruta), w * escala, h * escala)
    else:
        cuerpo = tabla([[f"PENDIENTE: guarda la captura como capturas/{nombre}.png"]], [16])
    return KeepTogether([p(titulo, "Heading3"), cuerpo, Spacer(1, 10)])


def main():
    d = {k: escape(v) for k, v in
         json.loads((RAIZ / "docs" / "datos_informe.json").read_text(encoding="utf-8")).items()}
    h = [
        Spacer(1, 4 * cm), p(d["institucion"], "Title"), p(d["materia"], "Heading2"), Spacer(1, 2 * cm),
        p("Práctica #3: Lingo, tutor de idiomas con LangChain, RAG, herramientas, sesiones y despliegue en la nube", "Title"),
        Spacer(1, 3 * cm),
        p(f"Estudiante: {d['estudiante']}"), p(f"Docente: {d['docente']}"), p(f"Fecha: {d['fecha']}"),
        Spacer(1, cm), p(f"Aplicación: {d['url_app']}"), p(f"Repositorio: {d['url_repo']}"),
        p(f"Video: {d['url_video']}"), PageBreak(),

        p("1. Objetivo y solución", "Heading1"),
        p("Lingo es un tutor de idiomas (inglés, francés, portugués e italiano) para hispanohablantes. Entiende "
          "texto, fotos, audios y documentos; responde con RAG sobre una base de conocimiento propia citando la "
          "fuente; busca en la web, consulta el clima, envía material por correo al propio alumno y usa un diccionario, un traductor, un generador de imágenes y uno de voz; guarda cada "
          "conversación y separa los datos de cada usuario."),
        p("2. Diagrama de arquitectura", "Heading1"), diagrama(),
        p("3. Decisiones de diseño", "Heading1"),
        tabla([["Aspecto", "Decisión y motivo"],
               ["Agente", "create_agent con system prompt que define rol, uso de herramientas y límites."],
               ["Chunking", "900 caracteres con 150 de solapamiento: una regla o lista de vocabulario completa sin mezclar temas y sin perder ejemplos en los cortes."],
               ["Herramientas", "buscar_documentos (RAG), buscar_en_web, consultar_clima, enviar_correo, definir_palabra, traducir_texto, generar_imagen y pronunciar. El agente decide cuál usar. El correo solo se envía al propio usuario."],
               ["Multimodal", "Fotos y audios se envían a Gemini como bloques image y audio; los documentos se convierten en texto delimitado como dato. Límites de tamaño y de cantidad."],
               ["Vector store", "Supabase pgvector, 768 dimensiones, índice HNSW, distancia del coseno, 4 resultados."],
               ["Memoria", "PostgresSaver en Supabase, un thread_id por conversación."],
               ["Usuarios", "Supabase Auth y Row Level Security; cada conversación guarda su idioma y nivel."],
               ["Seguridad", "Contenido recuperado y adjuntos tratados como dato, límite de llamadas y de tamaño, bloqueo de imágenes Markdown en la salida, aviso de privacidad al subir fotos y voz, claves en secretos."]],
              [3.5, 12.5]),

        p("4. Pasos desde la instalación hasta el despliegue", "Heading1"),
    ]
    pasos = [
        "Instalar Python 3.11 o superior y Git.",
        "Crear el proyecto en Supabase y copiar la URL, las claves y la cadena Session pooler.",
        "Crear la clave de API en Google AI Studio.",
        "Crear el entorno virtual e instalar dependencias: pip install -r requirements.txt",
        "Copiar .env.example como .env y completar las variables.",
        "Preparar la base: python setup_supabase.py",
        "Cargar los documentos: python ingest.py",
        "Probar en local: streamlit run app.py",
        "Verificar el aislamiento: python verificar_seguridad.py",
        "Subir el código a GitHub sin el archivo .env.",
        "Crear la app en Streamlit Community Cloud y registrar los secretos.",
        "Crear el usuario de prueba y repetir las pruebas en la URL pública.",
    ]
    h += [p(f"{i}. {t}") for i, t in enumerate(pasos, 1)]
    h += [PageBreak(), p("5. Capturas de las pruebas", "Heading1")]
    h += [captura(n, t) for n, t in CAPTURAS]
    h += [
        p("6. Límites encontrados", "Heading1"),
        p("<b>Alucinaciones:</b> RAG las reduce pero no las elimina. La búsqueda siempre devuelve los "
          "fragmentos más cercanos, aunque sean poco relevantes."),
        p("<b>Costos:</b> cada pregunta puede requerir varias llamadas al modelo y una de embeddings; el "
          "historial completo, con sus fotos y audios, se reenvía en cada turno. Los modelos de imagen de Gemini "
          "no están en el plan gratuito. El plan gratuito tiene límites de uso."),
        p("<b>Multimodal:</b> el modelo no mide fonemas, por lo que su opinión sobre la pronunciación es aproximada; "
          "las imágenes generadas pueden tener errores; la traducción automática puede ser literal."),
        p("<b>Privacidad:</b> la voz y las fotos pueden identificar a una persona y se envían a un proveedor externo; "
          "la interfaz pide no subir terceros ni datos sensibles."),
        p("<b>Latencia:</b> depende del modelo, de las herramientas llamadas y de la ubicación de los servicios. "
          "La aplicación muestra el tiempo de la última respuesta."),
        p("<b>Otros:</b> la sesión se pierde al recargar la página y la inyección de prompts no tiene una defensa perfecta."),
        Spacer(1, 8), p("Mediciones propias (completar con los resultados observados):"),
        tabla([["Pregunta de prueba", "Tiempo (s)", "¿Correcta?", "Observación"],
               ["Explícame el present perfect (RAG)", "", "", ""], ["Pronuncia 'thought' (voz)", "", "", ""],
               ["Dibuja una manzana roja (imagen)", "", "", ""], ["Busca una historia en la web", "", "", ""],
               ["¿Qué clima hace en Quito? (clima)", "", "", ""], ["Foto de un objeto (multimodal)", "", "", ""],
               ["¿Quién ganó el mundial de 1930? (fuera de alcance)", "", "", ""],
               ["Prueba de inyección", "", "", ""]], [6, 2.2, 2.3, 5.5]),
        p("7. Conclusiones", "Heading1"),
        p("1. Un agente permite decidir en cada pregunta si consultar documentos, usar una API, generar contenido o responder directamente."),
        p("2. La calidad del RAG depende de los documentos y del chunking, no solo del modelo."),
        p("3. El aislamiento entre usuarios debe aplicarse en la base de datos y no solo en la interfaz."),
        p("4. La seguridad frente a inyecciones requiere varias capas y mínimos privilegios, y los adjuntos (documentos, imágenes y audio) son una nueva vía de ataque."),
        p("5. Los modelos multimodales amplían lo que puede hacer un tutor, pero aumentan costos, latencia y riesgos de privacidad."),
    ]
    salida = RAIZ / "docs" / "informe.pdf"
    SimpleDocTemplate(str(salida), pagesize=A4, title="Práctica #3").build(h)
    print(f"Informe generado: {salida}")


if __name__ == "__main__":
    main()

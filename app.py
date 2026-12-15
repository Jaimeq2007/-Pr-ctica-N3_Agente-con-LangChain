"""Lingo: tutor de idiomas multimodal (Streamlit)."""
import base64
import html
import inspect
import logging
import time

import streamlit as st
from langchain_core.messages import HumanMessage

from src import adjuntos, config, datos
from src.agent import crear_agente, crear_checkpointer
from src.estilos import CSS
from src.mensajes import agrupar_turnos

log = logging.getLogger(__name__)
st.set_page_config(page_title="Lingo · tutor de idiomas", page_icon="🌎", layout="centered")
st.markdown(CSS, unsafe_allow_html=True)

SUGERENCIAS = {
    "Inglés": [("📘 Present perfect", "Explícame el present perfect con ejemplos"),
               ("🔊 Pronunciación", "Pronuncia la palabra 'thought' y explícame el sonido th"),
               ("🖼 Vocabulario visual", "Dibuja una manzana roja y enséñame el vocabulario"),
               ("🎯 Ejercicio", "Ponme un ejercicio corto para practicar")],
    "Francés": [("📘 Être y avoir", "Explícame los verbos être y avoir con ejemplos"),
                ("🔊 Pronunciación", "Pronuncia 'bonjour, comment allez-vous ?' y explícame la liaison"),
                ("🗣 Saludos", "Enséñame a presentarme en francés"),
                ("🎯 Ejercicio", "Ponme un ejercicio corto para practicar")],
    "Portugués": [("📘 Ser y estar", "Explícame la diferencia entre ser y estar en portugués"),
                  ("🔊 Pronunciación", "Pronuncia 'obrigado, tudo bem?' y explícame las vocales nasales"),
                  ("⚠️ Falsos amigos", "¿Qué falsos amigos hay entre portugués y español?"),
                  ("🎯 Ejercicio", "Ponme un ejercicio corto para practicar")],
    "Italiano": [("📘 Artículos", "Explícame los artículos en italiano"),
                 ("🔊 Pronunciación", "Pronuncia 'ciao, come stai?' y explícame la c y la g"),
                 ("🍕 En el restaurante", "Enséñame frases para pedir comida en italiano"),
                 ("🎯 Ejercicio", "Ponme un ejercicio corto para practicar")],
}
ACCIONES = [("🎯 Ejercicio", "Ponme un ejercicio corto sobre lo que acabamos de ver"),
            ("🔊 Pronunciar", "Pronuncia tu última frase en el idioma que aprendo"),
            ("🖼 Dibujar", "Dibuja una imagen que ilustre el vocabulario de esta conversación"),
            ("📝 Resumen", "Hazme un resumen con las 5 palabras o reglas clave de esta conversación")]


# La barra de mensaje con archivos y micrófono integrados existe en Streamlit recientes.
BARRA_MULTIMEDIA = "accept_audio" in inspect.signature(st.chat_input).parameters


@st.cache_resource
def checkpointer():
    return crear_checkpointer()


def pantalla_acceso(sb):
    st.markdown(
        '<div class="portada"><div class="logo">🌎 <span>Lingo</span></div>'
        "<p>Tu tutor de idiomas con IA. Escribe, habla, envía fotos o documentos "
        "y practica a tu ritmo.</p>"
        '<div class="banderas">🇬🇧 🇫🇷 🇧🇷 🇮🇹</div></div>',
        unsafe_allow_html=True,
    )
    with st.container(border=True):
        entrar, registro = st.tabs(["Iniciar sesión", "Crear cuenta"])
        with entrar, st.form("login", border=False):
            email = st.text_input("Correo", placeholder="tu@correo.com")
            clave = st.text_input("Contraseña", type="password")
            if st.form_submit_button("Entrar", type="primary", use_container_width=True):
                try:
                    r = sb.auth.sign_in_with_password({"email": email, "password": clave})
                except Exception:
                    log.warning("Inicio de sesión fallido")
                    st.error("No se pudo iniciar sesión. Revisa tus datos.")
                else:
                    st.session_state.user = {"id": r.user.id, "email": r.user.email}
                    st.rerun()
        with registro, st.form("registro", border=False):
            email = st.text_input("Correo", key="reg_email", placeholder="tu@correo.com")
            clave = st.text_input("Contraseña (mínimo 8 caracteres)", type="password", key="reg_clave")
            if st.form_submit_button("Crear mi cuenta", type="primary", use_container_width=True):
                if len(clave) < 8:
                    st.error("La contraseña debe tener al menos 8 caracteres.")
                else:
                    try:
                        r = sb.auth.sign_up({"email": email, "password": clave})
                    except Exception as e:
                        log.warning("Registro fallido", exc_info=True)
                        st.error(f"No se pudo crear la cuenta: {getattr(e, 'message', e)}")
                    else:
                        if r.session:
                            st.session_state.user = {"id": r.user.id, "email": r.user.email}
                            st.rerun()
                        st.info("Revisa tu correo para confirmar la cuenta y luego inicia sesión.")
    st.markdown('<p class="nota" style="text-align:center">Tus conversaciones son privadas: '
                "cada usuario ve solo las suyas.</p>", unsafe_allow_html=True)


def barra_lateral(sb, user):
    with st.sidebar:
        st.markdown('<div class="marca">🌎 <span>Lingo</span></div>', unsafe_allow_html=True)
        st.markdown(f'<div class="usuario">👤 {html.escape(user["email"])}</div>', unsafe_allow_html=True)

        st.markdown('<div class="seccion">Nueva conversación</div>', unsafe_allow_html=True)
        st.selectbox("Idioma", config.IDIOMAS, key="idioma_sel", label_visibility="collapsed",
                     format_func=lambda i: f"{config.BANDERAS[i]}  {i}")
        st.selectbox("Nivel", config.NIVELES, key="nivel_sel", label_visibility="collapsed",
                     format_func=lambda n: f"{n} · {config.DESCRIPCION_NIVEL[n]}")
        if st.button("➕ Nueva conversación", type="primary"):
            st.session_state.conv = None
            st.rerun()

        st.markdown('<div class="seccion">Historial</div>', unsafe_allow_html=True)
        conversaciones = datos.listar(sb)
        if not conversaciones:
            st.caption("Aún no tienes conversaciones.")
        for c in conversaciones:
            activa = c["id"] == st.session_state.get("conv")
            bandera = config.BANDERAS.get(c["idioma"], "🌎")
            abrir, eliminar = st.columns([6, 1])
            if abrir.button(f"{bandera} {c['titulo']}", key=c["id"],
                            type="primary" if activa else "secondary",
                            help=f"{c['idioma']} · {c['nivel']}"):
                st.session_state.conv = c["id"]
                st.rerun()
            if eliminar.button("🗑", key="del" + c["id"], help="Eliminar conversación"):
                checkpointer().delete_thread(datos.thread_id(user["id"], c["id"]))
                datos.borrar(sb, c["id"])
                if activa:
                    st.session_state.conv = None
                st.rerun()

        st.divider()
        if st.button("Cerrar sesión"):
            try:
                sb.auth.sign_out()
            except Exception:
                log.warning("No se pudo cerrar la sesión en el servidor")
            st.session_state.clear()
            st.rerun()


def mostrar_imagen(m):
    if m["mime"] == "image/svg+xml":  # SVG ya saneado, se muestra como <img> (no ejecuta scripts)
        b64 = base64.b64encode(m["bytes"]).decode()
        st.markdown(f'<img src="data:image/svg+xml;base64,{b64}" width="360" '
                    'style="border-radius:12px;border:1px solid rgba(128,128,128,.25)" alt="ilustración">',
                    unsafe_allow_html=True)
    else:
        st.image(m["bytes"], width=360)
    if m.get("descripcion"):
        st.caption(m["descripcion"])


def mostrar_turno(t):
    with st.chat_message("user"):
        st.text(t["pregunta"])
        for a in t["adjuntos"]:
            if a["tipo"] == "imagen" and a["bytes"]:
                st.image(a["bytes"], width=220)
            elif a["tipo"] == "audio" and a["bytes"]:
                st.audio(a["bytes"], format=a["mime"] or "audio/wav")
            elif a["tipo"] == "documento":
                st.caption(f"📄 {a['nombre']}")
    with st.chat_message("assistant", avatar="🌎"):
        st.markdown(t["respuesta"] or "_Sin respuesta. Vuelve a preguntar._")
        for m in t["medios"]:
            if not m["bytes"]:
                continue
            if m["tipo"] == "imagen":
                mostrar_imagen(m)
            else:
                st.caption(f"🔊 {m.get('texto', '')}")
                st.audio(m["bytes"], format=m["mime"])
        if t["herramientas"]:
            st.caption("🔧 " + " · ".join(sorted(set(t["herramientas"]))))
        if t["web"]:
            with st.expander(f"🌐 Fuentes web ({len(t['web'])})"):
                for w in t["web"]:
                    st.markdown(f"- [{w['titulo']}]({w['url']})")
        if t["fuentes"]:
            with st.expander(f"📚 Fuentes consultadas ({len(t['fuentes'])})"):
                for f in t["fuentes"]:
                    st.markdown(f"**{f['fuente']}**")
                    st.progress(max(0.0, min(1.0, float(f["similitud"]))),
                                text=f"Similitud {f['similitud']}")
                    st.caption(f["texto"][:400])


def bienvenida(idioma, nivel):
    st.markdown(
        f'<div class="hero"><h2>¿Qué practicamos hoy?</h2>'
        f"<p>Estás aprendiendo {html.escape(idioma)} (nivel {html.escape(nivel)}). "
        "Elige una idea o escribe lo que quieras.</p></div>",
        unsafe_allow_html=True,
    )
    sugerencias = SUGERENCIAS.get(idioma, SUGERENCIAS["Inglés"])
    for fila in (sugerencias[:2], sugerencias[2:]):
        columnas = st.columns(2)
        for col, (titulo, texto) in zip(columnas, fila, strict=True):
            if col.button(titulo, key="sug" + titulo, help=texto):
                st.session_state.pendiente = texto
                st.rerun()
    st.caption("💡 Usa el botón + de la barra para subir una foto, un documento o grabar tu voz, "
               "y el menú ＋ Herramientas para buscar en la web, crear una imagen o pedir un correo.")


def acciones_rapidas():
    columnas = st.columns(len(ACCIONES))
    for col, (titulo, texto) in zip(columnas, ACCIONES, strict=True):
        if col.button(titulo, key="acc" + titulo, help=texto):
            st.session_state.pendiente = texto
            st.rerun()


def selector_herramientas():
    """Menú "＋" como el de ChatGPT: activa una herramienta para el siguiente mensaje."""
    modo = st.session_state.get("modo")
    menu, activa = st.columns([2, 5])
    with menu, st.popover("＋ Herramientas"):
        for clave, etiqueta in config.MODOS.items():
            if st.button(etiqueta, key="modo" + clave):
                st.session_state.modo = clave
                st.rerun()
    with activa:
        if modo:
            if st.button(f"{config.MODOS[modo]}  ✕", key="quitar_modo", help="Quitar la herramienta"):
                st.session_state.modo = None
                st.rerun()


def leer_entrada(k):
    """Devuelve (texto, archivos, grabacion, foto) desde la barra de mensaje."""
    foto = None
    if BARRA_MULTIMEDIA:
        entrada = st.chat_input("Pregunta lo que quieras", accept_file="multiple", accept_audio=True,
                                max_chars=config.MAX_PREGUNTA)
        if entrada is None:
            return "", [], None, None
        if isinstance(entrada, str):
            return entrada, [], None, None
        return (getattr(entrada, "text", "") or "", list(getattr(entrada, "files", None) or []),
                getattr(entrada, "audio", None), None)
    # Streamlit antiguo: adjuntos en un panel aparte
    with st.expander("📎 Adjuntar foto, audio o documento"):
        t_archivo, t_voz, t_camara = st.tabs(["📁 Archivos", "🎙 Mi voz", "📷 Cámara"])
        with t_archivo:
            archivos = st.file_uploader(
                "Imágenes, audios (mp3, wav, ogg, flac, aac) o documentos (pdf, txt, md)",
                type=adjuntos.TIPOS, accept_multiple_files=True, key=f"up{k}")
        with t_voz:
            grabacion = st.audio_input("Graba una frase y pídeme que la corrija", key=f"mic{k}")
        with t_camara:
            if st.toggle("Activar la cámara", key=f"camt{k}"):
                foto = st.camera_input("Toma una foto de un objeto o un texto", key=f"cam{k}")
    texto = st.chat_input("Pregunta lo que quieras", max_chars=config.MAX_PREGUNTA) or ""
    return texto, list(archivos or []), grabacion, foto


def chat(sb, user):
    agente = crear_agente(sb, checkpointer(), user["email"])
    conv = st.session_state.get("conv")
    info = datos.obtener(sb, conv) if conv else None
    if conv and not info:  # no existe o no es del usuario
        conv = st.session_state.conv = None
    idioma = info["idioma"] if info else st.session_state.get("idioma_sel", config.IDIOMAS[0])
    nivel = info["nivel"] if info else st.session_state.get("nivel_sel", config.NIVELES[0])
    if idioma not in config.IDIOMAS:
        idioma = config.IDIOMAS[0]
    if nivel not in config.NIVELES:
        nivel = config.NIVELES[0]

    st.markdown(
        f'<div class="cabecera"><div class="bandera">{config.BANDERAS[idioma]}</div>'
        f'<div><div class="titulo">Lingo · {html.escape(idioma)}</div>'
        f'<div class="sub">{html.escape(config.DESCRIPCION_NIVEL[nivel])}</div></div>'
        f'<div class="insignia">{html.escape(nivel)}</div></div>',
        unsafe_allow_html=True,
    )

    if conv:
        cfg = {"configurable": {"thread_id": datos.thread_id(user["id"], conv)}}
        for turno in agrupar_turnos(agente.get_state(cfg).values.get("messages", [])):
            mostrar_turno(turno)
        acciones_rapidas()
    else:
        bienvenida(idioma, nivel)

    k = st.session_state.get("k", 0)
    if "latencia" in st.session_state:
        st.caption(f"⏱ Última respuesta: {st.session_state.latencia:.1f} s")
    selector_herramientas()
    st.caption("🔒 No subas fotos de otras personas, documentos de identidad ni datos sensibles. "
               "Lingo puede equivocarse: contrasta lo importante.")
    texto, archivos, grabacion, foto = leer_entrada(k)

    pregunta = texto.strip() or None
    if not pregunta and (archivos or grabacion or foto):
        pregunta = "Escucha mi audio y corrígeme." if grabacion else "Revisa lo que te envié."
    pregunta = pregunta or st.session_state.pop("pendiente", None)
    if not pregunta:
        return
    modo = st.session_state.get("modo")
    try:
        contenido = adjuntos.construir(pregunta, idioma, nivel, archivos, grabacion, foto, modo)
    except adjuntos.AdjuntoError as e:
        st.error(str(e))
        return

    if not conv:
        conv = st.session_state.conv = datos.crear(sb, pregunta, idioma, nivel)
    cfg = {"configurable": {"thread_id": datos.thread_id(user["id"], conv)}}
    st.chat_message("user").text(pregunta)
    try:
        inicio = time.perf_counter()
        with st.chat_message("assistant", avatar="🌎"), st.spinner("Lingo está pensando..."):
            agente.invoke({"messages": [HumanMessage(content=contenido)]}, cfg)
        st.session_state.latencia = time.perf_counter() - inicio
        datos.tocar(sb, conv)
    except Exception:
        log.exception("Fallo del agente")
        st.error("No pude responder (posible límite de la API). Espera un minuto e inténtalo.")
        return
    st.session_state.k = k + 1  # vacía los adjuntos del modo antiguo
    st.session_state.modo = None  # la herramienta elegida vale para un mensaje
    st.rerun()


def main():
    if "sb" not in st.session_state:
        st.session_state.sb = datos.nuevo_cliente()
    sb = st.session_state.sb
    user = st.session_state.get("user")
    if not user:
        pantalla_acceso(sb)
        return
    if not sb.auth.get_session():  # renueva el token o detecta que venció
        st.session_state.clear()
        st.rerun()
    barra_lateral(sb, user)
    chat(sb, user)


main()

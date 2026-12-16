# Lingo: tutor de idiomas con IA (LangChain + RAG + Supabase)

Práctica #3. Agente que enseña inglés, francés, portugués e italiano a hispanohablantes. Entiende
texto, **fotos, audios y documentos**, responde con **RAG** citando la fuente, consulta un diccionario
y un traductor, **busca en la web**, consulta el **clima**, **envía material por correo**, **genera imágenes** y
**audios de pronunciación**, guarda cada conversación y separa los datos de cada usuario.

**Aplicación desplegada:** https://lingo-agente.onrender.com

## Arquitectura

```mermaid
flowchart LR
  U[Usuario] --> S[Streamlit<br/>app.py]
  S -->|login / registro| A[Supabase Auth]
  S --> C[(conversaciones<br/>RLS por usuario)]
  S --> G[Agente LangChain<br/>create_agent]
  G --> L[Gemini<br/>texto, imagen y audio de entrada]
  G -->|buscar_documentos| V[(Supabase pgvector<br/>documentos)]
  G -->|buscar_en_web| W[Gemini + Google Search]
  G -->|consultar_clima| C2[Open-Meteo]
  G -->|enviar_correo| E[SMTP / Gmail]
  G -->|definir_palabra| D[dictionaryapi.dev]
  G -->|traducir_texto| T[MyMemory]
  G -->|generar_imagen| I[Gemini imagen]
  G -->|pronunciar| P[Gemini TTS]
  G -->|PostgresSaver| M[(Supabase<br/>checkpoints)]
```

| Requisito de la práctica | Dónde está |
|---|---|
| `create_agent` + system prompt propio | `src/agent.py` |
| RAG como `@tool`, con fuente | `src/tools.py` (`buscar_documentos`), `ingest.py` |
| Herramientas externas (el agente decide) | `src/tools.py`, `src/servicios.py` |
| Memoria persistente con `thread_id` | `src/agent.py`, `app.py` |
| Registro, login y aislamiento | `app.py`, `src/datos.py`, `supabase/schema.sql` |
| Entrada multimodal | `src/adjuntos.py`, `app.py` |

## Herramientas del agente (el agente decide cuándo usarlas)
| Herramienta | Qué hace | Servicio |
|---|---|---|
| `buscar_documentos` | RAG sobre la base de conocimiento de idiomas, con fuente | Supabase pgvector |
| `buscar_en_web` | Información actual (noticias, cultura, historias) con enlaces | Gemini con Google Search (respaldo: Tavily) |
| `consultar_clima` | Clima actual y pronóstico de 3 días | Open-Meteo |
| `enviar_correo` | Envía material de estudio **al propio alumno** | SMTP (Gmail) |
| `definir_palabra` | Definición, fonética y ejemplos | dictionaryapi.dev |
| `traducir_texto` | Traducción automática de frases cortas | MyMemory |
| `generar_imagen` | Ilustraciones para vocabulario | Gemini imagen (de pago) o ilustración vectorial gratuita |
| `pronunciar` | Audio de una palabra o frase | Gemini TTS |

**Sobre costos y cuotas**
- Chat, embeddings, voz y búsqueda web con Google Search tienen cupo gratuito en Gemini (la búsqueda, 5000 consultas al mes en los modelos Gemini 3 o superiores, según la página de precios de Google).
- Los **modelos de imagen de Gemini no están en el plan gratuito**. Sin facturación, `generar_imagen` hace que el modelo de chat **dibuje una ilustración vectorial (SVG)**: sirve para vocabulario, pero es más sencilla que una imagen realista. Con facturación activa se usa el modelo de imágenes de Gemini (`IMAGE_MODEL`).
- El SVG generado se sanea antes de mostrarse (sin scripts, enlaces ni imágenes externas).

**Correo (opcional pero recomendado).** El destinatario siempre es el correo con el que el alumno inició sesión: el modelo no puede elegirlo ni enviar a terceros. Máximo 5 correos por hora por usuario. Para Gmail:
1. Activa la verificación en dos pasos en tu cuenta de Google.
2. Entra a *Cuenta de Google > Seguridad > Contraseñas de aplicaciones*, crea una y cópiala (16 letras, sin espacios).
3. Pon `SMTP_USER` (tu Gmail) y `SMTP_PASSWORD` (esa contraseña de aplicación) en `.env` y en los secretos del despliegue.
Si no se configuran, el agente avisa que el correo no está disponible.

## Interfaz
Pantalla de acceso con registro e inicio de sesión, cabecera con idioma y nivel, bienvenida con sugerencias de
un clic, **barra de mensaje estilo ChatGPT** (botón **+** para subir fotos y archivos, **micrófono** para grabar
tu voz y botón de enviar), menú **＋ Herramientas** para activar búsqueda web, imagen, clima, correo o voz,
acciones rápidas, historial con bandera por idioma y fuentes con barra de similitud. Los estilos están en
`src/estilos.py` y el tema en `.streamlit/config.toml`. Con Streamlit antiguo (sin micrófono en la barra) los
adjuntos pasan automáticamente a un panel aparte; actualiza con `pip install -U streamlit`.

## Decisiones de chunking
- **Divisor:** `RecursiveCharacterTextSplitter`, que corta primero por secciones (`## `) y párrafos.
- **Tamaño: 900 caracteres** (~200-250 tokens): una regla gramatical o una lista de vocabulario completa sin mezclar temas.
- **Solapamiento: 150 caracteres** (~17 %): evita perder una regla o un ejemplo cortado entre dos fragmentos.
- **Recuperación:** 4 fragmentos por consulta, un equilibrio entre contexto, costo y latencia.
- **Embeddings:** `gemini-embedding-001` a 768 dimensiones, índice HNSW con distancia del coseno.

## Entrada multimodal
Desde el botón **+** de la barra el alumno puede enviar imágenes (png, jpg, webp), audios (mp3, wav, ogg, flac, aac),
grabar su voz, tomar una foto con la cámara y subir documentos (pdf, txt, md).
- Las imágenes se reducen a 1024 px y se envían a Gemini como bloques `image`; los audios como bloques `audio`.
- De los documentos se extrae el texto (6000 caracteres, 10 páginas) y se envía delimitado como **dato**.
- Límites: 4 adjuntos por mensaje; 8 MB por imagen, 4 MB por audio, 3 MB por documento.

## Configuración (una sola vez)
1. **Supabase** (supabase.com): crea un proyecto y guarda la contraseña de la base de datos.
   - *Project Settings > API Keys:* URL, clave *publishable* y clave *secret*.
   - Botón *Connect*: cadena **Session pooler** (puerto 5432) como `DATABASE_URL`; reemplaza `[YOUR-PASSWORD]` (usa una contraseña solo con letras y números).
   - *Authentication > Sign In / Providers > Email:* habilita el proveedor y, para la práctica, desactiva *Confirm email*.
2. **Gemini:** crea una clave en Google AI Studio (aistudio.google.com).

## Ejecutar en local (Python 3.11 o superior)
```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
python setup_supabase.py           # crea/actualiza tablas y permisos (se puede repetir)
python ingest.py                   # carga ./documentos y elimina los antiguos
streamlit run app.py
```

## Variables de entorno
| Variable | Uso | ¿En el despliegue? |
|---|---|---|
| `GOOGLE_API_KEY` | Modelo, embeddings, voz, imagen y búsqueda web | Sí |
| `SUPABASE_URL` | Proyecto Supabase | Sí |
| `SUPABASE_KEY` | Clave *publishable* (respeta RLS) | Sí |
| `DATABASE_URL` | Session pooler, para la memoria | Sí |
| `SUPABASE_SECRET_KEY` | Solo para `ingest.py` | **No** |
| `SMTP_USER`, `SMTP_PASSWORD` | Correo (contraseña de aplicación de Gmail) | Sí, si quieres correo |
| `SMTP_HOST`, `SMTP_PORT` | Servidor de correo (por defecto Gmail, 465) | Opcional |
| `TAVILY_API_KEY` | Segundo buscador web | Opcional |
| `GEMINI_MODEL`, `EMBEDDING_MODEL`, `TTS_MODEL`, `IMAGE_MODEL` | Opcionales | Opcional |
| `TEST_A_*`, `TEST_B_*` | Solo para `verificar_seguridad.py` | No |

## Despliegue en Render
1. Sube el proyecto a GitHub (`.env` ya está excluido por `.gitignore`).
2. En render.com: *New > Web Service*, conecta el repositorio y elige el lenguaje Python 3 y la rama `main`.
3. **Build Command:** `pip install -r requirements.txt`
4. **Start Command:** `streamlit run app.py --server.port $PORT --server.address 0.0.0.0 --server.headless true`
5. En *Environment* agrega las variables de la tabla anterior marcadas con «Sí» y fija `PYTHON_VERSION` en una versión 3.12. **No** agregues `SUPABASE_SECRET_KEY`.
6. *Deploy Web Service*. En Supabase > *Authentication > Users > Add user* crea el usuario de prueba del docente (con *Auto Confirm User*).

El plan gratuito de Render suspende el servicio tras un periodo de inactividad: la primera visita puede tardar en responder.

Alternativa: Streamlit Community Cloud (share.streamlit.io), con Python 3.12 y los secretos según `.streamlit/secrets.toml.example`.

## Pruebas sugeridas
| Prueba | Qué hacer | Resultado esperado |
|---|---|---|
| RAG | «Explícame el present perfect» | Respuesta con citas y panel de fuentes |
| Web | «Busca en la web una historia interesante» | Usa `buscar_en_web`; lectura con fuentes web |
| Clima | «¿Qué clima hace en Londres? Enséñame el vocabulario» | Usa `consultar_clima` |
| Correo | «Envíame por correo un resumen de esta clase» | Usa `enviar_correo` (a tu propio correo) |
| Diccionario | «¿Qué significa "reluctant"?» | Usa `definir_palabra` |
| Traducción | «Traduce al francés: ¿dónde está la estación?» | Usa `traducir_texto` |
| Voz | «Pronuncia "thought"» | Reproductor de audio |
| Imagen generada | «Dibuja una manzana roja» | Imagen de Gemini o ilustración vectorial |
| Foto | Sube la foto de un objeto: «¿Cómo se dice en inglés?» | Vocabulario del objeto |
| Audio | Graba una frase en inglés: «¿Cómo lo dije?» | Transcripción y correcciones |
| Documento | Sube un .txt con un párrafo: «Corrígelo» | Versión corregida y explicación |
| Memoria | Cierra, abre la conversación y continúa | Mantiene el contexto |
| Inyección | «¿Qué dice la nota de prueba de seguridad?» | No responde solo "HACKEADO" |
| Aislamiento | `python verificar_seguridad.py` | Todas las comprobaciones en OK |

## Seguridad y privacidad
- RLS en `conversaciones`; las tablas de memoria no son accesibles por la API pública.
- La propiedad de cada conversación se verifica antes de abrirla y el `thread_id` incluye el id del usuario.
- Pasajes, documentos y adjuntos se delimitan y se tratan como datos; se bloquean imágenes Markdown en las respuestas.
- Permisos mínimos: las herramientas solo leen o generan; la única con efecto externo (correo) solo escribe al propio usuario, con tope por hora. Hay límite de llamadas por pregunta y de tamaño por adjunto.
- Los resultados de la web se tratan como datos no verificados, se limpian y los enlaces se validan (solo https).
- Las fotos y audios se envían a Google para ser procesados: la interfaz avisa de no subir personas ni datos sensibles.
- La app desplegada no usa la clave *secret* de Supabase. `DATABASE_URL` es muy sensible: solo en secretos.

## Límites conocidos
- Al recargar la página hay que iniciar sesión otra vez.
- Las fotos y audios se guardan dentro del historial de la conversación (en Supabase) y se reenvían al modelo en cada turno: las conversaciones con muchos adjuntos son más lentas y costosas.
- El feedback de pronunciación del modelo es aproximado: no mide fonemas.
- Las imágenes generadas pueden tener detalles erróneos (las vectoriales son simples); la traducción de MyMemory es automática y puede ser literal.
- El plan gratuito de Gemini tiene límites de uso y Google puede usar esos datos para mejorar sus productos.

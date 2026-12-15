"""Estilos de la interfaz (CSS estático, sin datos de usuarios)."""

CSS = """
<style>
#MainMenu, footer {visibility: hidden;}
.block-container {max-width: 880px; padding-top: 1.5rem; padding-bottom: 6rem;}

/* Barra lateral */
[data-testid="stSidebar"] {border-right: 1px solid rgba(128,128,128,.2);}
[data-testid="stSidebar"] .stButton > button {
  width: 100%; justify-content: flex-start; text-align: left;
  border-radius: 10px; padding: .4rem .7rem; font-size: .9rem;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.marca {font-size: 1.6rem; font-weight: 800; letter-spacing: -.5px; margin-bottom: .1rem;}
.marca span {background: linear-gradient(90deg,#4F46E5,#EC4899); -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;}
.usuario {font-size: .8rem; opacity: .7; margin-bottom: .6rem; word-break: break-all;}
.seccion {font-size: .72rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
  opacity: .55; margin: 1rem 0 .3rem;}

/* Cabecera de la conversación */
.cabecera {display: flex; align-items: center; gap: .8rem; padding: .9rem 1.1rem; margin-bottom: 1rem;
  border-radius: 16px; color: #fff;
  background: linear-gradient(135deg,#4F46E5 0%,#7C3AED 55%,#EC4899 100%);}
.cabecera .bandera {font-size: 2rem; line-height: 1;}
.cabecera .titulo {font-size: 1.15rem; font-weight: 700; line-height: 1.2;}
.cabecera .sub {font-size: .8rem; opacity: .9;}
.insignia {margin-left: auto; padding: .2rem .7rem; border-radius: 999px; font-weight: 700;
  font-size: .8rem; background: rgba(255,255,255,.22);}

/* Mensajes */
[data-testid="stChatMessage"] {border-radius: 16px; padding: .8rem 1rem; margin-bottom: .5rem;
  border: 1px solid rgba(128,128,128,.15);}

/* Bienvenida */
.hero {text-align: center; padding: 1.2rem 0 .6rem;}
.hero h2 {margin-bottom: .2rem;}
.hero p {opacity: .75; margin: 0;}

/* Pantalla de acceso */
.portada {text-align: center; padding: 1.5rem 0 1rem;}
.portada .logo {font-size: 3.2rem; font-weight: 800; letter-spacing: -1px;}
.portada .logo span {background: linear-gradient(90deg,#4F46E5,#EC4899); -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;}
.portada p {opacity: .75; font-size: 1.05rem;}
.banderas {font-size: 1.8rem; letter-spacing: .4rem; margin-top: .4rem;}
.nota {font-size: .78rem; opacity: .65;}
</style>
"""

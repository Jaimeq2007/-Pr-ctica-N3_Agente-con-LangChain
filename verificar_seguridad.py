"""Comprueba el aislamiento entre usuarios. Sirve como evidencia para el informe."""
from postgrest.exceptions import APIError

from src import config, datos

TABLAS = ["documentos", "conversaciones", "checkpoints", "checkpoint_blobs", "checkpoint_writes"]


def filas_visibles(sb, tabla):
    try:
        return len(sb.table(tabla).select("*").limit(5).execute().data)
    except APIError as e:
        if e.code == "42501":  # permiso denegado: es lo esperado
            return 0
        raise  # cualquier otro error no cuenta como "seguro"


def entrar(letra):
    sb = datos.nuevo_cliente()
    sb.auth.sign_in_with_password({
        "email": config.get(f"TEST_{letra}_EMAIL"),
        "password": config.get(f"TEST_{letra}_PASSWORD"),
    })
    return sb


def revisar(nombre, ok):
    print(("OK    " if ok else "FALLA ") + nombre)
    return ok


def main():
    anon = datos.nuevo_cliente()
    res = [revisar(f"Sin sesión no se lee '{t}'", filas_visibles(anon, t) == 0) for t in TABLAS]

    a, b = entrar("A"), entrar("B")
    conv = datos.crear(a, "Prueba de aislamiento")
    try:
        res.append(revisar("A ve su conversación", datos.es_propia(a, conv)))
        res.append(revisar("B NO ve la conversación de A", not datos.es_propia(b, conv)))
        datos.borrar(b, conv)
        res.append(revisar("B NO puede borrar la de A", datos.es_propia(a, conv)))
        for t in TABLAS[2:]:
            res.append(revisar(f"Usuario con sesión no lee '{t}'", filas_visibles(a, t) == 0))
    finally:
        datos.borrar(a, conv)
    print(f"\n{sum(res)}/{len(res)} comprobaciones superadas")
    raise SystemExit(0 if all(res) else 1)


if __name__ == "__main__":
    main()

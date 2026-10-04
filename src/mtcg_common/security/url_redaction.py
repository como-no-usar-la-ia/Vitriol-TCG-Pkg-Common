"""Redacción de credenciales en URLs de conexión para logs.

Los strings de conexión (__REDACTADO_NATS_USER_PASS__//user:pass@host, postgresql://, redis://)
no deben aparecer nunca con credenciales en logs. Esta utilidad elimina
el userinfo conservando scheme, host, puerto, path y query.
"""

from urllib.parse import urlsplit, urlunsplit


def redact_url(url: str) -> str:
    """Devuelve la URL sin credenciales (userinfo), sin lanzar excepciones.

    Ejemplos:
        __REDACTADO_NATS_USER_PASS__//user:pass@nats:4222  ->  __REDACTADO_NATS_USER_PASS__//nats:4222
        postgres://user:pw@db:5432/m?x=1  ->  postgres://db:5432/m?x=1
        redis://:pw@redis:6379/0  ->  redis://redis:6379/0

    Entradas sin credenciales o malformadas se devuelven sin cambios.
    El userinfo se corta en el último '@' del netloc (soporta '@' en el
    password) y se preservan brackets de hosts IPv6.
    """
    parts = urlsplit(url)
    if "@" not in parts.netloc:
        return url
    _, _, hostport = parts.netloc.rpartition("@")
    return urlunsplit(parts._replace(netloc=hostport))

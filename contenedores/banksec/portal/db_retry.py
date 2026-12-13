"""Reintento de transacciones ante errores transitorios de MariaDB.

Códigos reintentables:
  * 1213  deadlock: InnoDB eligió esta transacción como víctima.
  * 1020  conflicto de instantánea (innodb_snapshot_isolation=ON).
En ambos casos la transacción se revierte completa, así que repetirla desde el
principio es seguro. NO se reintenta 1205 (lock wait timeout): ya esperó 10 s.

Uso: la vista se decora con @retry_on_transient_db_error() y, en su
``except Exception as exc``, hace:

    if will_retry(exc):
        rollback_quietly(connection)
        raise TransientDatabaseError() from exc

En el último intento ``will_retry`` devuelve False y la vista sigue su camino
normal de error (log + mensaje al usuario).
"""
import functools
import random
import time

import pymysql
from flask import current_app, g

RETRYABLE_ERROR_CODES = frozenset({1213, 1020})
DEFAULT_MAX_ATTEMPTS = 3


class TransientDatabaseError(Exception):
    """La transacción se revirtió por completo; se puede repetir."""


def is_transient_db_error(exc):
    return (
        isinstance(exc, pymysql.err.OperationalError)
        and bool(exc.args)
        and exc.args[0] in RETRYABLE_ERROR_CODES
    )


def will_retry(exc):
    """True si el error es transitorio y aún quedan intentos."""
    return is_transient_db_error(exc) and not g.get("db_retry_last", True)


def rollback_quietly(connection):
    if connection is None:
        return

    try:
        connection.rollback()
    except Exception:
        current_app.logger.exception(
            "No se pudo revertir la transacción antes de reintentar"
        )


def retry_on_transient_db_error(
    max_attempts=DEFAULT_MAX_ATTEMPTS, base_delay=0.05
):
    def decorator(view_function):
        @functools.wraps(view_function)
        def wrapper(*args, **kwargs):
            for attempt in range(1, max_attempts + 1):
                g.db_retry_last = attempt >= max_attempts

                try:
                    return view_function(*args, **kwargs)

                except TransientDatabaseError as exc:
                    current_app.logger.warning(
                        "Error transitorio de base de datos (%s); "
                        "reintento %s de %s",
                        getattr(exc.__cause__, "args", ("?",))[0],
                        attempt,
                        max_attempts - 1,
                    )
                    time.sleep(
                        base_delay * attempt + random.uniform(0, base_delay)
                    )

            # No debería alcanzarse: el último intento nunca lanza
            # TransientDatabaseError porque will_retry devuelve False.
            raise RuntimeError("Reintentos agotados sin respuesta")

        return wrapper

    return decorator

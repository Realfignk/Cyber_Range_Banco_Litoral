import json
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

from flask import request


password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)


# Hash ficticio con los MISMOS parámetros que los reales. Se verifica cuando el
# usuario no existe o no puede entrar, para que el tiempo de respuesta no
# revele qué usuarios existen.
DUMMY_HASH = password_hasher.hash(secrets.token_urlsafe(24))


def hash_password(password):
    return password_hasher.hash(password)


def verify_password(password_hash, password):
    try:
        return password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash):
    try:
        return password_hasher.check_needs_rehash(password_hash)
    except (VerificationError, InvalidHashError):
        return True


def get_client_ip():
    return request.remote_addr


def audit_event(
    cursor,
    accion,
    resultado,
    usuario_id=None,
    entidad=None,
    entidad_id=None,
    detalles=None,
):
    details_json = (
        json.dumps(detalles, ensure_ascii=False)
        if detalles is not None
        else None
    )

    cursor.execute(
        """
        INSERT INTO auditoria (
            usuario_id,
            accion,
            entidad,
            entidad_id,
            resultado,
            direccion_ip,
            agente_usuario,
            detalles
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            usuario_id,
            accion,
            entidad,
            str(entidad_id) if entidad_id is not None else None,
            resultado,
            get_client_ip(),
            request.headers.get("User-Agent", "")[:255],
            details_json,
        ),
    )

"""Bloqueos de filas mínimos para operaciones bancarias.

MariaDB no admite ``FOR UPDATE OF <tabla>``: un ``SELECT ... FOR UPDATE`` con
JOIN bloquea también las filas de las tablas unidas (por ejemplo la fila del
rol), y eso serializaba TODAS las operaciones de la aplicación.

Aquí se bloquea únicamente la fila que se va a modificar:
  * operador / cuenta / cliente: FOR UPDATE sobre su propia fila.
  * titular de una cuenta: bloqueo compartido (LOCK IN SHARE MODE). Varias
    operaciones del mismo titular conviven, pero una suspensión del usuario
    (UPDATE) espera a que termine la operación.
  * roles: tabla estática, se resuelve desde una caché en memoria.

IMPORTANTE (MariaDB >= 11.6 con innodb_snapshot_isolation=ON): una lectura
normal (SELECT sin bloqueo) dentro de la transacción crea la "instantánea"; si
después un FOR UPDATE toca una fila que otra transacción confirmó mientras
tanto, MariaDB responde error 1020 ("Record has changed since last read").
Por eso, dentro de una transacción que luego bloquea filas, NO se hacen
lecturas sin bloqueo: los roles se leen con una conexión aparte y se cachean.
"""
import threading

from database import db_connection

_role_codes = {}
_role_codes_lock = threading.Lock()


def _load_role_codes():
    """Lee roles con una conexión independiente (fuera de la transacción)."""
    connection = db_connection(autocommit=True)

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, codigo FROM roles")
            return {row["id"]: row["codigo"] for row in cursor.fetchall()}
    finally:
        connection.close()


def role_code(role_id):
    """Código del rol (p. ej. 'cliente') sin tocar la transacción en curso."""
    code = _role_codes.get(role_id)

    if code is None:
        with _role_codes_lock:
            _role_codes.update(_load_role_codes())
            code = _role_codes.get(role_id)

    return code


def lock_operator(cursor, user_id):
    """Bloquea la fila del usuario operador. Devuelve estado y rol_codigo."""
    cursor.execute(
        "SELECT u.estado, u.rol_id FROM usuarios u WHERE u.id = %s FOR UPDATE",
        (user_id,),
    )
    operator = cursor.fetchone()

    if operator is None:
        return None

    return {
        "estado": operator["estado"],
        "rol_codigo": role_code(operator["rol_id"]),
    }


def lock_account(cursor, account_id):
    """Bloquea la cuenta y lee (con bloqueo compartido) a su titular."""
    cursor.execute(
        """
        SELECT
            a.id,
            a.numero_cuenta,
            a.moneda,
            a.saldo,
            a.estado,
            a.cliente_id
        FROM cuentas a
        WHERE a.id = %s
        FOR UPDATE
        """,
        (account_id,),
    )
    account = cursor.fetchone()

    if account is None:
        return None

    cursor.execute(
        """
        SELECT
            c.estado AS cliente_estado,
            u.estado AS usuario_estado,
            u.rol_id
        FROM clientes c
        INNER JOIN usuarios u ON u.id = c.usuario_id
        WHERE c.id = %s
        LOCK IN SHARE MODE
        """,
        (account["cliente_id"],),
    )
    owner = cursor.fetchone()

    if owner is None:
        account.update(
            cliente_estado=None, usuario_estado=None, rol_codigo=None
        )
    else:
        account.update(
            cliente_estado=owner["cliente_estado"],
            usuario_estado=owner["usuario_estado"],
            rol_codigo=role_code(owner["rol_id"]),
        )

    return account


def lock_client(cursor, client_id):
    """Bloquea la fila del cliente; None si no existe o su usuario no es cliente."""
    cursor.execute(
        """
        SELECT
            c.id,
            c.codigo_cliente,
            c.estado AS estado_cliente,
            c.usuario_id
        FROM clientes c
        WHERE c.id = %s
        FOR UPDATE
        """,
        (client_id,),
    )
    client = cursor.fetchone()

    if client is None:
        return None

    cursor.execute(
        "SELECT u.estado, u.rol_id FROM usuarios u WHERE u.id = %s "
        "LOCK IN SHARE MODE",
        (client["usuario_id"],),
    )
    owner = cursor.fetchone()

    if owner is None or role_code(owner["rol_id"]) != "cliente":
        return None

    client["estado_usuario"] = owner["estado"]
    return client

"""Crea cuentas ficticias iniciales sin modificar cuentas ya existentes."""

import json
import sys

from database import get_db
from security import password_hasher, verify_password


accounts = json.load(sys.stdin)

expected_roles = {"administrador", "empleado", "auditor", "cliente"}
counts = {role: 0 for role in expected_roles}
created = 0

for account in accounts:
    if account["rol"] not in expected_roles:
        raise SystemExit("La lista de cuentas contiene un rol inválido.")
    if account["rol"] == "administrador" and account["password"] != "admin":
        raise SystemExit("La contraseña de admin debe ser la credencial ficticia acordada.")
    if account["rol"] != "administrador" and len(account["password"]) < 20:
        raise SystemExit("La lista de cuentas contiene un rol o contraseña inválidos.")
    counts[account["rol"]] += 1

expected_counts = {
    "administrador": 1,
    "empleado": 2,
    "auditor": 2,
    "cliente": 2,
}
if counts != expected_counts:
    raise SystemExit("Se requiere una cuenta administradora y dos por cada otro rol.")

with get_db() as connection:
    with connection.cursor() as cursor:
        def create_or_validate_account(account):
            cursor.execute(
                "SELECT u.id, u.hash_contrasena, r.codigo "
                "FROM usuarios u JOIN roles r ON r.id = u.rol_id "
                "WHERE u.nombre_usuario = %s FOR UPDATE",
                (account["usuario"],),
            )
            existing = cursor.fetchone()
            if existing:
                if (
                    existing["codigo"] != account["rol"]
                    or not verify_password(existing["hash_contrasena"], account["password"])
                ):
                    raise SystemExit(
                        f"La cuenta {account['usuario']} ya existe con otros datos."
                    )
                return False

            cursor.execute(
                "INSERT INTO usuarios "
                "(nombre_usuario, correo, hash_contrasena, rol_id, estado) "
                "SELECT %s, %s, %s, id, 'activo' FROM roles WHERE codigo = %s",
                (
                    account["usuario"],
                    account["correo"],
                    password_hasher.hash(account["password"]),
                    account["rol"],
                ),
            )
            if cursor.rowcount != 1:
                raise SystemExit(f"No se encontró el rol {account['rol']}.")

            user_id = cursor.lastrowid
            if account["rol"] == "cliente":
                cursor.execute(
                    "INSERT INTO clientes "
                    "(usuario_id, codigo_cliente, nombres, apellidos) "
                    "VALUES (%s, %s, %s, %s)",
                    (
                        user_id,
                        account["codigo_cliente"],
                        account["nombres"],
                        account["apellidos"],
                    ),
                )
            else:
                cursor.execute(
                    "INSERT INTO personal (usuario_id, nombres, apellidos) "
                    "VALUES (%s, %s, %s)",
                    (user_id, account["nombres"], account["apellidos"]),
                )
            return True

        administrator = next(
            account for account in accounts if account["rol"] == "administrador"
        )
        if administrator["usuario"] == "admin":
            cursor.execute(
                "SELECT u.id, u.hash_contrasena, r.codigo "
                "FROM usuarios u JOIN roles r ON r.id = u.rol_id "
                "WHERE u.nombre_usuario = %s FOR UPDATE",
                ("admin.demo01",),
            )
            legacy_admin = cursor.fetchone()
            if legacy_admin and legacy_admin["codigo"] == "administrador":
                cursor.execute(
                    "SELECT id FROM usuarios WHERE nombre_usuario = %s FOR UPDATE",
                    ("admin",),
                )
                if (
                    cursor.fetchone() is None
                    and verify_password(
                        legacy_admin["hash_contrasena"], administrator["password"]
                    )
                ):
                    cursor.execute(
                        "UPDATE usuarios SET nombre_usuario = %s WHERE id = %s",
                        ("admin", legacy_admin["id"]),
                    )

        administrator = next(
            account for account in accounts if account["rol"] == "administrador"
        )
        created += create_or_validate_account(administrator)

        for account in accounts:
            if account["rol"] != "administrador":
                created += create_or_validate_account(account)

        connection.commit()

print(f"Cuentas creadas: {created}. Cuentas esperadas: 7.")

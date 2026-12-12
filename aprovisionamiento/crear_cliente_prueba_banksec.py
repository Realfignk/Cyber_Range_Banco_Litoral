"""Crea una cuenta ficticia para la prueba de login en el clon del portal."""

import sys

from database import get_db
from security import password_hasher, verify_password


usuario = "portal.prueba"
contrasena = sys.stdin.read().strip()
if len(contrasena) < 20:
    raise SystemExit("Se requiere una contraseña de prueba de al menos 20 caracteres.")

with get_db() as conexion:
    with conexion.cursor() as cursor:
        cursor.execute(
            "SELECT u.hash_contrasena, r.codigo FROM usuarios u "
            "JOIN roles r ON r.id = u.rol_id WHERE u.nombre_usuario = %s FOR UPDATE",
            (usuario,),
        )
        existente = cursor.fetchone()
        if existente:
            if existente["codigo"] != "cliente" or not verify_password(existente["hash_contrasena"], contrasena):
                raise SystemExit("Ya existe otro usuario con el nombre de prueba.")
            print("Cuenta ficticia ya disponible.")
        else:
            cursor.execute(
                "INSERT INTO usuarios (nombre_usuario, correo, hash_contrasena, rol_id) "
                "SELECT %s, %s, %s, id FROM roles WHERE codigo = 'cliente'",
                (usuario, "portal.prueba@example.invalid", password_hasher.hash(contrasena)),
            )
            if cursor.rowcount != 1:
                raise SystemExit("No se encontró el rol cliente en el esquema del portal.")
            cursor.execute(
                "INSERT INTO clientes (usuario_id, codigo_cliente, nombres, apellidos) VALUES (%s, %s, %s, %s)",
                (cursor.lastrowid, "KVMLOGIN0001", "Cliente", "Prueba"),
            )
            conexion.commit()
            print("Cuenta ficticia de prueba creada.")

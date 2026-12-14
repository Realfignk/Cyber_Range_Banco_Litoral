import re
import secrets
import string

import pymysql

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.exceptions import HTTPException

from database import get_db
from security import hash_password, audit_event


admin_users_bp = Blueprint(
    "admin_users",
    __name__,
    url_prefix="/admin/usuarios",
)

ALLOWED_ROLES = ("empleado", "auditor", "cliente")



def generate_temporary_password():
    alphabet = string.ascii_letters + string.digits

    chars = [
        secrets.choice(string.ascii_letters),
        secrets.choice(string.digits),
    ]

    chars.extend(
        secrets.choice(alphabet)
        for _ in range(22)
    )

    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)



@admin_users_bp.before_request
def require_admin():
    user = g.get("current_user")

    if user is None:
        return redirect(url_for("auth.login"))

    if user.get("rol") != "administrador":
        abort(403)


def get_allowed_roles(cursor):
    placeholders = ", ".join(["%s"] * len(ALLOWED_ROLES))

    cursor.execute(
        f"""
        SELECT id, codigo
        FROM roles
        WHERE codigo IN ({placeholders})
        ORDER BY id
        """,
        ALLOWED_ROLES,
    )

    return cursor.fetchall()


@admin_users_bp.get("")
def list_users():
    search = request.args.get("q", "").strip()[:80]
    estado = request.args.get("estado", "").strip()
    rol = request.args.get("rol", "").strip()

    if estado not in {"activo", "suspendido", "deshabilitado"}:
        estado = ""

    connection = None

    try:
        page = int(request.args.get("page", "1"))
    except ValueError:
        page = 1

    page = max(page, 1)
    per_page = 25

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            roles = [
                row["codigo"]
                for row in get_allowed_roles(cursor)
            ]

            if rol not in roles:
                rol = ""

            conditions = []
            params = []

            if search:
                conditions.append(
                    """
                    (
                        u.nombre_usuario LIKE %s
                        OR u.correo LIKE %s
                        OR COALESCE(p.nombres, c.nombres) LIKE %s
                        OR COALESCE(p.apellidos, c.apellidos) LIKE %s
                    )
                    """
                )
                params.extend([f"%{search}%"] * 4)

            if estado:
                conditions.append("u.estado = %s")
                params.append(estado)

            if rol:
                conditions.append("r.codigo = %s")
                params.append(rol)

            where = (
                " AND ".join(conditions)
                if conditions
                else "1=1"
            )

            cursor.execute(
                f"""
                SELECT COUNT(*) AS total
                FROM usuarios u
                INNER JOIN roles r ON r.id = u.rol_id
                LEFT JOIN personal p ON p.usuario_id = u.id
                LEFT JOIN clientes c ON c.usuario_id = u.id
                WHERE {where}
                """,
                tuple(params),
            )

            total = cursor.fetchone()["total"]
            pages = max(1, (total + per_page - 1) // per_page)
            page = min(page, pages)
            offset = (page - 1) * per_page

            cursor.execute(
                f"""
                SELECT
                    u.id,
                    u.nombre_usuario,
                    u.correo,
                    u.estado,
                    u.creado_en,
                    r.codigo AS rol,
                    COALESCE(p.nombres, c.nombres) AS nombres,
                    COALESCE(p.apellidos, c.apellidos) AS apellidos
                FROM usuarios u
                INNER JOIN roles r ON r.id = u.rol_id
                LEFT JOIN personal p ON p.usuario_id = u.id
                LEFT JOIN clientes c ON c.usuario_id = u.id
                WHERE {where}
                ORDER BY u.id DESC
                LIMIT %s OFFSET %s
                """,
                tuple(params + [per_page, offset]),
            )

            usuarios = cursor.fetchall()

        return render_template(
            "admin/users.html",
            usuarios=usuarios,
            roles=roles,
            search=search,
            estado=estado,
            rol=rol,
            page=page,
            pages=pages,
            total=total,
        )

    except Exception:
        if connection is not None:
            connection.rollback()

        current_app.logger.exception(
            "Error al consultar el listado de usuarios"
        )
        abort(503)

    finally:
        if connection is not None:
            connection.close()


@admin_users_bp.route("/nuevo", methods=["GET", "POST"])
def create_user():
    if request.method == "GET":
        connection = None

        try:
            connection = get_db()

            with connection.cursor() as cursor:
                roles = get_allowed_roles(cursor)

            return render_template(
                "admin/user_new.html",
                roles=roles,
            )

        except Exception:
            current_app.logger.exception(
                "Error al cargar el formulario de usuarios"
            )
            abort(503)

        finally:
            if connection is not None:
                connection.close()

    username = request.form.get("nombre_usuario", "").strip()
    email = request.form.get("correo", "").strip().lower()
    role_code = request.form.get("rol", "").strip()

    password = request.form.get("password", "")
    password_confirm = request.form.get("password_confirm", "")

    nombres = request.form.get("nombres", "").strip()
    apellidos = request.form.get("apellidos", "").strip()

    if not re.fullmatch(r"[A-Za-z0-9._-]{3,50}", username):
        flash(
            "El usuario debe tener entre 3 y 50 caracteres: "
            "letras, números, punto, guion o guion bajo.",
            "error",
        )
        return redirect(url_for("admin_users.create_user"))

    email_pattern = r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}$"

    if len(email) > 254 or not re.fullmatch(email_pattern, email):
        flash("Introduce un correo electrónico válido.", "error")
        return redirect(url_for("admin_users.create_user"))

    if role_code not in ALLOWED_ROLES:
        flash("El rol seleccionado no está permitido.", "error")
        return redirect(url_for("admin_users.create_user"))

    if len(password) < 12 or len(password) > 128:
        flash(
            "La contraseña debe tener entre 12 y 128 caracteres.",
            "error",
        )
        return redirect(url_for("admin_users.create_user"))

    if not any(char.isalpha() for char in password) or not any(
        char.isdigit() for char in password
    ):
        flash(
            "La contraseña debe contener al menos una letra y un número.",
            "error",
        )
        return redirect(url_for("admin_users.create_user"))

    if password != password_confirm:
        flash("Las contraseñas no coinciden.", "error")
        return redirect(url_for("admin_users.create_user"))

    if not nombres or len(nombres) > 100:
        flash("Indica los nombres de la persona.", "error")
        return redirect(url_for("admin_users.create_user"))

    if not apellidos or len(apellidos) > 100:
        flash("Indica los apellidos de la persona.", "error")
        return redirect(url_for("admin_users.create_user"))

    password_hash = hash_password(password)

    connection = None

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id FROM roles WHERE codigo = %s LIMIT 1",
                (role_code,),
            )

            role = cursor.fetchone()

            if role is None:
                connection.rollback()
                flash("El rol seleccionado no existe.", "error")
                return redirect(url_for("admin_users.create_user"))

            cursor.execute(
                """
                INSERT INTO usuarios (
                    nombre_usuario,
                    correo,
                    hash_contrasena,
                    rol_id,
                    estado
                )
                VALUES (%s, %s, %s, %s, 'activo')
                """,
                (
                    username,
                    email,
                    password_hash,
                    role["id"],
                ),
            )

            new_user_id = cursor.lastrowid

            if role_code == "cliente":
                client_code = secrets.token_hex(6).upper()

                cursor.execute(
                    """
                    INSERT INTO clientes (
                        usuario_id,
                        codigo_cliente,
                        nombres,
                        apellidos
                    )
                    VALUES (%s, %s, %s, %s)
                    """,
                    (
                        new_user_id,
                        client_code,
                        nombres,
                        apellidos,
                    ),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO personal (
                        usuario_id,
                        nombres,
                        apellidos
                    )
                    VALUES (%s, %s, %s)
                    """,
                    (
                        new_user_id,
                        nombres,
                        apellidos,
                    ),
                )

            audit_event(
                cursor,
                accion="usuario_creado",
                resultado="exito",
                usuario_id=g.current_user["id"],
                entidad="usuarios",
                entidad_id=new_user_id,
                detalles={
                    "rol": role_code,
                    "nombre_usuario": username,
                },
            )

        connection.commit()

        if role_code == "cliente":
            flash(
                f"El usuario {username} fue creado correctamente. "
                f"Código de cliente: {client_code}",
                "success",
            )
        else:
            flash(
                f"El usuario {username} fue creado correctamente.",
                "success",
            )

        return redirect(url_for("admin_users.list_users"))

    except pymysql.err.IntegrityError:
        if connection is not None:
            connection.rollback()

        flash(
            "No se pudo crear la cuenta. "
            "Comprueba que el nombre de usuario y el correo "
            "no estén registrados.",
            "error",
        )

        return redirect(url_for("admin_users.create_user"))

    except Exception:
        if connection is not None:
            connection.rollback()

        current_app.logger.exception(
            "Error al crear un usuario"
        )

        flash(
            "Ocurrió un error al crear la cuenta. "
            "No se guardaron los cambios.",
            "error",
        )

        return redirect(url_for("admin_users.create_user"))

    finally:
        if connection is not None:
            connection.close()


@admin_users_bp.route("/<int:user_id>/perfil", methods=["GET", "POST"])
def edit_staff_profile(user_id):
    connection = None

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    u.id,
                    u.nombre_usuario,
                    r.codigo AS rol,
                    p.nombres,
                    p.apellidos
                FROM usuarios u
                INNER JOIN roles r ON r.id = u.rol_id
                LEFT JOIN personal p ON p.usuario_id = u.id
                WHERE u.id = %s
                LIMIT 1
                """,
                (user_id,),
            )
            target = cursor.fetchone()

    except Exception:
        current_app.logger.exception(
            "No fue posible consultar el perfil del usuario"
        )
        abort(503)

    finally:
        if connection is not None:
            connection.close()

    if target is None or target["rol"] not in ("empleado", "auditor"):
        abort(404)

    if request.method == "GET":
        return render_template(
            "admin/user_profile.html",
            usuario=target,
        )

    nombres = request.form.get("nombres", "").strip()
    apellidos = request.form.get("apellidos", "").strip()

    if not nombres or len(nombres) > 100:
        flash("Los nombres son obligatorios y admiten hasta 100 caracteres.", "error")
        return redirect(
            url_for("admin_users.edit_staff_profile", user_id=user_id)
        )

    if not apellidos or len(apellidos) > 100:
        flash("Los apellidos son obligatorios y admiten hasta 100 caracteres.", "error")
        return redirect(
            url_for("admin_users.edit_staff_profile", user_id=user_id)
        )

    connection = None

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO personal (
                    usuario_id,
                    nombres,
                    apellidos
                )
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    nombres = VALUES(nombres),
                    apellidos = VALUES(apellidos)
                """,
                (user_id, nombres, apellidos),
            )

            audit_event(
                cursor,
                accion="personal_actualizado",
                resultado="exito",
                usuario_id=g.current_user["id"],
                entidad="personal",
                entidad_id=user_id,
                detalles={
                    "usuario_objetivo": target["nombre_usuario"],
                    "rol": target["rol"],
                },
            )

        connection.commit()

    except Exception:
        if connection is not None:
            connection.rollback()

        current_app.logger.exception(
            "No fue posible guardar el perfil del personal"
        )
        flash("No fue posible guardar el perfil.", "error")

        return redirect(
            url_for("admin_users.edit_staff_profile", user_id=user_id)
        )

    finally:
        if connection is not None:
            connection.close()

    flash("El perfil personal se guardó correctamente.", "success")
    return redirect(url_for("admin_users.list_users"))


@admin_users_bp.route("/<int:user_id>/editar", methods=["GET", "POST"])
def edit_user_access(user_id):
    if user_id == g.current_user["id"]:
        abort(403)

    if request.method == "GET":
        connection = None

        try:
            connection = get_db()

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        u.id,
                        u.nombre_usuario,
                        u.correo,
                        u.estado,
                        r.codigo AS rol
                    FROM usuarios u
                    INNER JOIN roles r ON r.id = u.rol_id
                    WHERE u.id = %s
                    LIMIT 1
                    """,
                    (user_id,),
                )
                target = cursor.fetchone()

        except Exception:
            current_app.logger.exception(
                "Error al consultar los datos de acceso"
            )
            abort(503)

        finally:
            if connection is not None:
                connection.close()

        if target is None or target["rol"] == "administrador":
            abort(404)

        return render_template(
            "admin/user_edit.html",
            usuario=target,
        )

    username = request.form.get("nombre_usuario", "").strip()
    email = request.form.get("correo", "").strip().lower()

    if not re.fullmatch(r"[A-Za-z0-9._-]{3,50}", username):
        flash("El nombre de usuario no cumple el formato permitido.", "error")
        return redirect(url_for("admin_users.edit_user_access", user_id=user_id))

    email_pattern = r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}$"

    if len(email) > 254 or not re.fullmatch(email_pattern, email):
        flash("Introduce un correo electrónico válido.", "error")
        return redirect(url_for("admin_users.edit_user_access", user_id=user_id))

    connection = None

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    u.id,
                    u.nombre_usuario,
                    u.correo,
                    r.codigo AS rol
                FROM usuarios u
                INNER JOIN roles r ON r.id = u.rol_id
                WHERE u.id = %s
                FOR UPDATE
                """,
                (user_id,),
            )
            target = cursor.fetchone()

            if target is None or target["rol"] == "administrador":
                connection.rollback()
                flash("No se puede modificar esta cuenta.", "error")
                return redirect(url_for("admin_users.list_users"))

            cursor.execute(
                """
                SELECT id
                FROM usuarios
                WHERE id <> %s
                  AND (
                      nombre_usuario = %s
                      OR correo = %s
                  )
                LIMIT 1
                """,
                (user_id, username, email),
            )

            if cursor.fetchone() is not None:
                connection.rollback()
                flash(
                    "El nombre de usuario o el correo ya está registrado.",
                    "error",
                )
                return redirect(
                    url_for("admin_users.edit_user_access", user_id=user_id)
                )

            if (
                target["nombre_usuario"] == username
                and target["correo"] == email
            ):
                connection.rollback()
                flash("No se detectaron cambios.", "info")
                return redirect(url_for("admin_users.list_users"))

            cursor.execute(
                """
                UPDATE usuarios
                SET nombre_usuario = %s,
                    correo = %s
                WHERE id = %s
                """,
                (username, email, user_id),
            )

            audit_event(
                cursor,
                accion="usuario_datos_actualizados",
                resultado="exito",
                usuario_id=g.current_user["id"],
                entidad="usuarios",
                entidad_id=user_id,
                detalles={
                    "usuario_anterior": target["nombre_usuario"],
                    "usuario_nuevo": username,
                    "correo_anterior": target["correo"],
                    "correo_nuevo": email,
                },
            )

        connection.commit()
        flash("Los datos de acceso fueron actualizados.", "success")
        return redirect(url_for("admin_users.list_users"))

    except pymysql.err.IntegrityError:
        if connection is not None:
            connection.rollback()

        flash(
            "El nombre de usuario o el correo ya está registrado.",
            "error",
        )
        return redirect(
            url_for("admin_users.edit_user_access", user_id=user_id)
        )

    except Exception:
        if connection is not None:
            connection.rollback()

        current_app.logger.exception(
            "Error al modificar los datos de acceso"
        )
        flash("No fue posible actualizar la cuenta.", "error")
        return redirect(
            url_for("admin_users.edit_user_access", user_id=user_id)
        )

    finally:
        if connection is not None:
            connection.close()


@admin_users_bp.post("/<int:user_id>/estado")
def change_user_state(user_id):
    if user_id == g.current_user["id"]:
        abort(403)

    action = request.form.get("accion", "").strip()

    transitions = {
        "suspender": ("activo", "suspendido"),
        "reactivar": ("suspendido", "activo"),
        "deshabilitar": (None, "deshabilitado"),
    }

    if action not in transitions:
        abort(400)

    connection = None

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            # Serializa los cambios de estado de cuentas administrativas.
            cursor.execute(
                """
                SELECT id
                FROM roles
                WHERE codigo = 'administrador'
                FOR UPDATE
                """
            )
            admin_role = cursor.fetchone()

            if admin_role is None:
                raise RuntimeError("No existe el rol administrador.")

            cursor.execute(
                """
                SELECT
                    u.id,
                    u.nombre_usuario,
                    u.estado,
                    u.rol_id,
                    r.codigo AS rol
                FROM usuarios u
                INNER JOIN roles r ON r.id = u.rol_id
                WHERE u.id = %s
                FOR UPDATE
                """,
                (user_id,),
            )

            target = cursor.fetchone()

            if target is None:
                connection.rollback()
                flash("La cuenta solicitada no existe.", "error")
                return redirect(url_for("admin_users.list_users"))

            expected_state, new_state = transitions[action]

            if action == "deshabilitar":
                if target["estado"] == "deshabilitado":
                    connection.rollback()
                    flash("La cuenta ya está deshabilitada.", "info")
                    return redirect(url_for("admin_users.list_users"))
            elif target["estado"] != expected_state:
                connection.rollback()
                flash(
                    "La transición de estado solicitada no es válida.",
                    "error",
                )
                return redirect(url_for("admin_users.list_users"))

            # Nunca permitir que se retire el último administrador activo.
            if (
                target["rol"] == "administrador"
                and target["estado"] == "activo"
                and new_state != "activo"
            ):
                cursor.execute(
                    """
                    SELECT id
                    FROM usuarios
                    WHERE rol_id = %s
                      AND estado = 'activo'
                    FOR UPDATE
                    """,
                    (admin_role["id"],),
                )

                active_admins = cursor.fetchall()

                if len(active_admins) <= 1:
                    connection.rollback()
                    flash(
                        "No se puede suspender o deshabilitar "
                        "la última cuenta administrativa activa.",
                        "error",
                    )
                    return redirect(url_for("admin_users.list_users"))

            cursor.execute(
                """
                UPDATE usuarios
                SET estado = %s,
                    intentos_fallidos = 0,
                    bloqueado_hasta = NULL,
                    version_sesion = version_sesion + 1
                WHERE id = %s
                """,
                (new_state, user_id),
            )

            audit_event(
                cursor,
                accion="usuario_estado_cambiado",
                resultado="exito",
                usuario_id=g.current_user["id"],
                entidad="usuarios",
                entidad_id=user_id,
                detalles={
                    "nombre_usuario": target["nombre_usuario"],
                    "estado_anterior": target["estado"],
                    "estado_nuevo": new_state,
                    "accion": action,
                },
            )

        connection.commit()
        flash(
            f"El estado de {target['nombre_usuario']} cambió a {new_state}.",
            "success",
        )
        return redirect(url_for("admin_users.list_users"))

    except Exception:
        if connection is not None:
            connection.rollback()

        current_app.logger.exception(
            "Error al cambiar el estado de un usuario"
        )
        flash("No fue posible cambiar el estado de la cuenta.", "error")
        return redirect(url_for("admin_users.list_users"))

    finally:
        if connection is not None:
            connection.close()


@admin_users_bp.post("/<int:user_id>/restablecer")
def reset_user_password(user_id):
    if user_id == g.current_user["id"]:
        abort(403)

    connection = None

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    u.id,
                    u.nombre_usuario,
                    u.estado,
                    r.codigo AS rol
                FROM usuarios u
                INNER JOIN roles r ON r.id = u.rol_id
                WHERE u.id = %s
                FOR UPDATE
                """,
                (user_id,),
            )

            target = cursor.fetchone()

            if target is None or target["rol"] not in ALLOWED_ROLES:
                connection.rollback()
                abort(404)

            if target["estado"] == "deshabilitado":
                connection.rollback()
                flash(
                    "No se puede restablecer una cuenta deshabilitada.",
                    "error",
                )
                return redirect(url_for("admin_users.list_users"))

            temporary_password = generate_temporary_password()
            temporary_hash = hash_password(temporary_password)

            cursor.execute(
                """
                UPDATE usuarios
                SET hash_contrasena = %s,
                    contrasena_actualizada_en = NOW(6),
                    requiere_cambio_contrasena = 1,
                    version_sesion = version_sesion + 1,
                    intentos_fallidos = 0,
                    bloqueado_hasta = NULL
                WHERE id = %s
                """,
                (temporary_hash, user_id),
            )

            audit_event(
                cursor,
                accion="usuario_contrasena_restablecida",
                resultado="exito",
                usuario_id=g.current_user["id"],
                entidad="usuarios",
                entidad_id=user_id,
                detalles={
                    "nombre_usuario": target["nombre_usuario"],
                    "rol": target["rol"],
                    "estado": target["estado"],
                    "requiere_cambio_contrasena": True,
                },
            )

        response = current_app.make_response(
            render_template(
                "admin/password_reset_result.html",
                nombre_usuario=target["nombre_usuario"],
                temporary_password=temporary_password,
                estado=target["estado"],
            )
        )

        response.headers.update({
            "Cache-Control": "no-store, private, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
            "Referrer-Policy": "no-referrer",
        })

        connection.commit()

        return response

    except HTTPException:
        if connection is not None:
            connection.rollback()
        raise

    except Exception:
        if connection is not None:
            connection.rollback()

        current_app.logger.exception(
            "Error al restablecer la contraseña de un usuario"
        )

        flash(
            "No fue posible restablecer la contraseña.",
            "error",
        )
        return redirect(url_for("admin_users.list_users"))

    finally:
        if connection is not None:
            connection.close()

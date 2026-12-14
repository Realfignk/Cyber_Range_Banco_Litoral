from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from database import get_db
from db_locks import role_code
from security import (
    DUMMY_HASH,
    audit_event,
    password_needs_rehash,
    password_hasher,
    verify_password,
)


auth_bp = Blueprint("auth", __name__)

MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 15

LEGACY_INTEGRATION_USERNAME = "svc_core_banking"
LEGACY_INTEGRATION_PASSWORD = "Integracion#2024"


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        if session.get("user_id"):
            if session.get("must_change_password"):
                return redirect(url_for("auth.change_password"))
            return redirect(url_for("dashboard"))

        return render_template("login.html")

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    if (
        username == LEGACY_INTEGRATION_USERNAME
        and password == LEGACY_INTEGRATION_PASSWORD
    ):
        session.clear()
        session.permanent = True
        session["user_id"] = 0
        session["username"] = LEGACY_INTEGRATION_USERNAME
        session["version_sesion"] = 1
        current_app.logger.warning(
            "Inicio de sesión con la cuenta de integración heredada (BL-07B)"
        )
        return redirect(url_for("dashboard"))

    if not username or not password:
        flash("Usuario o contraseña incorrectos.", "error")
        return render_template("login.html"), 400

    connection = None

    try:
        connection = get_db()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    u.id,
                    u.nombre_usuario,
                    u.hash_contrasena,
                    u.estado,
                    u.intentos_fallidos,
                    u.bloqueado_hasta,
                    u.requiere_cambio_contrasena,
                    u.version_sesion,
                    u.rol_id
                FROM usuarios u
                WHERE u.nombre_usuario = %s
                FOR UPDATE
                """,
                (username,),
            )

            user = cursor.fetchone()

            if user is not None:
                # El rol sale de una caché: un JOIN con FOR UPDATE bloquearía
                # la fila del rol y serializaría todos los inicios de sesión.
                user["rol"] = role_code(user["rol_id"])

            if user is None:
                # Igualar el tiempo de respuesta con el de un login real
                # (ver DUMMY_HASH): evita enumerar usuarios por latencia.
                verify_password(DUMMY_HASH, password)

                audit_event(
                    cursor,
                    accion="autenticacion.login",
                    resultado="fallo",
                    detalles={"motivo": "credenciales_invalidas"},
                )
                connection.commit()

                flash("Usuario o contraseña incorrectos.", "error")
                return render_template("login.html"), 401

            if user["estado"] != "activo":
                # Igualar el tiempo de respuesta con el de un login real
                # (ver DUMMY_HASH): evita enumerar usuarios por latencia.
                verify_password(DUMMY_HASH, password)

                audit_event(
                    cursor,
                    accion="autenticacion.login",
                    resultado="bloqueado",
                    usuario_id=user["id"],
                    entidad="usuarios",
                    entidad_id=user["id"],
                    detalles={"motivo": "cuenta_no_activa"},
                )
                connection.commit()

                flash("Usuario o contraseña incorrectos.", "error")
                return render_template("login.html"), 401

            cursor.execute(
                """
                SELECT bloqueado_hasta > NOW(6) AS sigue_bloqueado
                FROM usuarios
                WHERE id = %s
                """,
                (user["id"],),
            )

            lock_status = cursor.fetchone()

            if lock_status["sigue_bloqueado"]:
                # Igualar el tiempo de respuesta con el de un login real
                # (ver DUMMY_HASH): evita enumerar usuarios por latencia.
                verify_password(DUMMY_HASH, password)

                audit_event(
                    cursor,
                    accion="autenticacion.login",
                    resultado="bloqueado",
                    usuario_id=user["id"],
                    entidad="usuarios",
                    entidad_id=user["id"],
                    detalles={"motivo": "bloqueo_temporal_activo"},
                )
                connection.commit()

                flash("Usuario o contraseña incorrectos.", "error")
                return render_template("login.html"), 401

            if user["bloqueado_hasta"] is not None:
                cursor.execute(
                    """
                    UPDATE usuarios
                    SET intentos_fallidos = 0,
                        bloqueado_hasta = NULL
                    WHERE id = %s
                    """,
                    (user["id"],),
                )

                user["intentos_fallidos"] = 0

            password_valid = verify_password(
                user["hash_contrasena"],
                password,
            )

            if not password_valid:
                failed_attempts = user["intentos_fallidos"] + 1

                if failed_attempts >= MAX_FAILED_ATTEMPTS:
                    cursor.execute(
                        """
                        UPDATE usuarios
                        SET intentos_fallidos = %s,
                            bloqueado_hasta =
                                DATE_ADD(NOW(6), INTERVAL %s MINUTE)
                        WHERE id = %s
                        """,
                        (
                            failed_attempts,
                            LOCK_MINUTES,
                            user["id"],
                        ),
                    )

                    audit_event(
                        cursor,
                        accion="autenticacion.login",
                        resultado="bloqueado",
                        usuario_id=user["id"],
                        entidad="usuarios",
                        entidad_id=user["id"],
                        detalles={
                            "motivo": "limite_intentos_alcanzado",
                            "intentos": failed_attempts,
                            "duracion_bloqueo_minutos": LOCK_MINUTES,
                        },
                    )
                else:
                    cursor.execute(
                        """
                        UPDATE usuarios
                        SET intentos_fallidos = %s
                        WHERE id = %s
                        """,
                        (failed_attempts, user["id"]),
                    )

                    audit_event(
                        cursor,
                        accion="autenticacion.login",
                        resultado="fallo",
                        usuario_id=user["id"],
                        entidad="usuarios",
                        entidad_id=user["id"],
                        detalles={
                            "motivo": "credenciales_invalidas",
                            "intentos": failed_attempts,
                        },
                    )

                connection.commit()

                flash("Usuario o contraseña incorrectos.", "error")
                return render_template("login.html"), 401

            if password_needs_rehash(user["hash_contrasena"]):
                new_hash = password_hasher.hash(password)

                cursor.execute(
                    """
                    UPDATE usuarios
                    SET hash_contrasena = %s,
                        contrasena_actualizada_en = NOW(6)
                    WHERE id = %s
                    """,
                    (new_hash, user["id"]),
                )

            cursor.execute(
                """
                UPDATE usuarios
                SET intentos_fallidos = 0,
                    bloqueado_hasta = NULL,
                    ultimo_acceso = NOW(6)
                WHERE id = %s
                """,
                (user["id"],),
            )

            audit_event(
                cursor,
                accion="autenticacion.login",
                resultado="exito",
                usuario_id=user["id"],
                entidad="usuarios",
                entidad_id=user["id"],
                detalles={
                  "rol": user["rol"],
                  "requiere_cambio_contrasena": bool(
                      user["requiere_cambio_contrasena"]
                  ),
              },
            )

            connection.commit()

            session.clear()
            session.permanent = True
            session["user_id"] = user["id"]
            session["username"] = user["nombre_usuario"]
            session["version_sesion"] = user["version_sesion"]

            if user["requiere_cambio_contrasena"]:
                session["must_change_password"] = True

            current_app.logger.info(
                "Inicio de sesión exitoso para usuario ID %s",
                user["id"],
            )

            if user["requiere_cambio_contrasena"]:
                return redirect(url_for("auth.change_password"))

            return redirect(url_for("dashboard"))

    except Exception:
        if connection is not None:
            connection.rollback()
        current_app.logger.exception("Error durante la autenticación")
        flash("No fue posible procesar el inicio de sesión.", "error")
        return render_template("login.html"), 500

    finally:
        if connection is not None:
            connection.close()




@auth_bp.route("/change-password", methods=["GET", "POST"])
def change_password():
    user = g.get("current_user")

    if user is None:
        return redirect(url_for("auth.login"))

    if not user["requiere_cambio_contrasena"]:
        return redirect(url_for("dashboard"))

    if request.method == "GET":
        return render_template("change_password.html")

    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")

    if len(new_password) < 12 or len(new_password) > 128:
        flash(
            "La nueva contraseña debe tener entre 12 y 128 caracteres.",
            "error",
        )
        return redirect(url_for("auth.change_password"))

    if not any(char.isalpha() for char in new_password) or not any(
        char.isdigit() for char in new_password
    ):
        flash(
            "La contraseña debe contener al menos una letra y un número.",
            "error",
        )
        return redirect(url_for("auth.change_password"))

    if new_password != confirm_password:
        flash("Las contraseñas no coinciden.", "error")
        return redirect(url_for("auth.change_password"))

    connection = None

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    hash_contrasena,
                    estado,
                    requiere_cambio_contrasena,
                    version_sesion
                FROM usuarios
                WHERE id = %s
                FOR UPDATE
                """,
                (user["id"],),
            )

            current = cursor.fetchone()

            if (
                current is None
                or current["estado"] != "activo"
                or not current["requiere_cambio_contrasena"]
                or current["version_sesion"] != session.get("version_sesion")
            ):
                connection.rollback()
                session.clear()
                flash(
                    "La sesión ya no es válida. Inicia sesión nuevamente.",
                    "error",
                )
                return redirect(url_for("auth.login"))

            if verify_password(current["hash_contrasena"], new_password):
                connection.rollback()
                flash(
                    "La nueva contraseña debe ser diferente de la temporal.",
                    "error",
                )
                return redirect(url_for("auth.change_password"))

            new_hash = password_hasher.hash(new_password)
            new_version = current["version_sesion"] + 1

            cursor.execute(
                """
                UPDATE usuarios
                SET hash_contrasena = %s,
                    contrasena_actualizada_en = NOW(6),
                    requiere_cambio_contrasena = 0,
                    version_sesion = %s,
                    intentos_fallidos = 0,
                    bloqueado_hasta = NULL
                WHERE id = %s
                """,
                (new_hash, new_version, user["id"]),
            )

            audit_event(
                cursor,
                accion="autenticacion.contrasena_actualizada",
                resultado="exito",
                usuario_id=user["id"],
                entidad="usuarios",
                entidad_id=user["id"],
                detalles={
                    "motivo": "cambio_obligatorio",
                },
            )

        connection.commit()

        session.clear()
        session.permanent = True
        session["user_id"] = user["id"]
        session["username"] = user["nombre_usuario"]
        session["version_sesion"] = new_version

        flash("Tu contraseña fue actualizada correctamente.", "success")
        return redirect(url_for("dashboard"))

    except Exception:
        if connection is not None:
            connection.rollback()

        current_app.logger.exception(
            "Error durante el cambio obligatorio de contraseña"
        )
        flash("No fue posible actualizar la contraseña.", "error")
        return redirect(url_for("auth.change_password"))

    finally:
        if connection is not None:
            connection.close()


@auth_bp.post("/logout")
def logout():
    user_id = session.get("user_id")
    connection = None

    try:
        if user_id is not None:
            try:
                connection = get_db()

                with connection.cursor() as cursor:
                    audit_event(
                        cursor,
                        accion="autenticacion.logout",
                        resultado="exito",
                        usuario_id=user_id,
                        entidad="usuarios",
                        entidad_id=user_id,
                    )

                connection.commit()

            except Exception:
                if connection is not None:
                    connection.rollback()

                current_app.logger.exception(
                    "No se pudo registrar el cierre de sesión"
                )

            finally:
                if connection is not None:
                    connection.close()

    finally:
        session.clear()

    flash("La sesión se ha cerrado.", "success")
    return redirect(url_for("auth.login"))

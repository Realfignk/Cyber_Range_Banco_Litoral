import os
from datetime import timedelta
from functools import wraps

from flask import (
    Flask, abort, flash, g, jsonify, redirect,
    render_template, request, session, url_for,
)
from flask_wtf.csrf import CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix

from auth import auth_bp
from database import get_db
from security import audit_event
from admin_users import admin_users_bp

app = Flask(__name__)

app.config.update(
    SECRET_KEY=os.environ["FLASK_SECRET_KEY"],
    AUDIT_EXPORT_PATH=os.environ.get(
        "AUDIT_EXPORT_PATH", "/var/log/banksec/auditoria_export.log"
    ),
    SESSION_COOKIE_NAME="banklitoral_session",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_PATH="/",
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
    SESSION_REFRESH_EACH_REQUEST=True,
    DEBUG=False,
    TESTING=False,
    PROPAGATE_EXCEPTIONS=False,
    MAX_CONTENT_LENGTH=2 * 1024 * 1024,
    WTF_CSRF_TIME_LIMIT=3600,
)

app.wsgi_app = ProxyFix(
    app.wsgi_app,
    x_for=1,
    x_proto=1,
)

csrf = CSRFProtect(app)
app.register_blueprint(auth_bp)
app.register_blueprint(admin_users_bp)




@app.before_request
def load_current_user():
    g.current_user = None
    endpoint = request.endpoint

    if endpoint is None:
        return None

    if endpoint in {"index", "health", "health_db", "static", "robots_txt"}:
        return None

    if endpoint in {"auth.login", "camera_auth"} and not session.get("user_id"):
        return None

    user_id = session.get("user_id")

    if not isinstance(user_id, int) or isinstance(user_id, bool):
        session.clear()
        if endpoint == "camera_auth":
            return None
        return redirect(url_for("auth.login"))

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
                    u.requiere_cambio_contrasena,
                    u.version_sesion,
                    r.codigo AS rol
                FROM usuarios u
                INNER JOIN roles r ON r.id = u.rol_id
                WHERE u.id = %s
                LIMIT 1
                """,
                (user_id,),
            )
            user = cursor.fetchone()

        if user is None or user["estado"] != "activo":

            if user is not None:
                try:
                    with connection.cursor() as cursor:
                        audit_event(
                            cursor,
                            accion="autenticacion.sesion_bloqueada",
                            resultado="bloqueado",
                            usuario_id=user["id"],
                            entidad="usuarios",
                            entidad_id=user["id"],
                            detalles={
                                "motivo": "usuario_no_activo",
                                "estado": user["estado"],
                                "endpoint": endpoint,
                            },
                        )

                    connection.commit()

                except Exception:
                    connection.rollback()
                    app.logger.exception(
                        "No fue posible registrar el acceso bloqueado"
                    )

            session.clear()
            if endpoint == "camera_auth":
                return None
            flash(
                "La sesión ya no es válida. Inicia sesión nuevamente.",
                "error",
            )
            return redirect(url_for("auth.login"))

        if session.get("version_sesion") != user["version_sesion"]:
            session.clear()
            if endpoint == "camera_auth":
                return None
            flash(
                "La sesión fue invalidada. Inicia sesión nuevamente.",
                "error",
            )
            return redirect(url_for("auth.login"))

        g.current_user = user

        if (
            user["requiere_cambio_contrasena"]
            and endpoint not in {
                "auth.change_password",
                "auth.logout",
                "camera_auth",
            }
        ):
            return redirect(url_for("auth.change_password"))

    except Exception:
        app.logger.exception(
            "No fue posible validar la sesión del usuario"
        )
        return jsonify(
            error="Servicio temporalmente no disponible"
        ), 503

    finally:
        if connection is not None:
            connection.close()

    return None


@app.after_request
def add_no_store_headers(response):
    """Las páginas son dinámicas y muchas muestran datos bancarios: que el
    navegador y los proxys no las guarden (evita ver saldos con "Atrás" tras
    cerrar sesión)."""
    if request.endpoint != "static":
        if not response.cache_control.no_store:
            response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"

    return response


def roles_required(*allowed_roles):
    def decorator(view_function):
        @wraps(view_function)
        def wrapped_view(*args, **kwargs):
            user = g.get("current_user")

            if user is None:
                return redirect(url_for("auth.login"))

            if user["rol"] not in allowed_roles:
                abort(403)

            return view_function(*args, **kwargs)

        return wrapped_view

    return decorator


@app.get("/robots.txt")
def robots_txt():
    return app.send_static_file("robots.txt")

@app.get("/_internal/camara-auth")
def camera_auth():
    """Autoriza solicitudes HLS realizadas a través del proxy Nginx."""
    user = g.get("current_user")

    if user is None:
        return "", 401

    if user.get("requiere_cambio_contrasena"):
        return "", 403

    allowed_roles = {"administrador", "empleado", "auditor"}

    if user.get("rol") not in allowed_roles:
        return "", 403

    return "", 204


@app.get("/")
def index():
    connection = None
    stats = None

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT
                    (
                        SELECT COUNT(*)
                        FROM usuarios
                        WHERE estado = 'activo'
                    ) AS usuarios_activos,
                    (
                        SELECT COUNT(*)
                        FROM cuentas
                        WHERE estado = 'activa'
                    ) AS cuentas_activas,
                    (
                        SELECT COUNT(*)
                        FROM movimientos
                    ) AS movimientos_registrados
            """)
            stats = cursor.fetchone()

    except Exception:
        app.logger.warning(
            "No fue posible cargar los indicadores de la página principal",
            exc_info=True,
        )

    finally:
        if connection is not None:
            connection.close()

    return render_template("index.html", stats=stats)


@app.get("/health")
def health():
    return jsonify(
        status="ok",
        service="bsr-linux01",
    ), 200


@app.get("/health/db")
def health_db():
    # Solo para comprobaciones internas (sin proxy). Nginx también lo bloquea;
    # toda petición que llega por el proxy trae X-Forwarded-For.
    if "X-Forwarded-For" in request.headers:
        abort(404)

    connection = None

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 AS ok")
            cursor.fetchone()

        return jsonify(database="ok"), 200

    except Exception:
        app.logger.exception("Database health check failed")
        return jsonify(database="unavailable"), 503

    finally:
        if connection is not None:
            connection.close()


@app.get("/dashboard")
def dashboard():
    role_routes = {
        "administrador": "admin_dashboard",
        "empleado": "empleado_dashboard",
        "auditor": "auditor_dashboard",
        "cliente": "cliente_dashboard",
    }

    destination = role_routes.get(g.current_user["rol"])

    if destination is None:
        abort(403)

    return redirect(url_for(destination))


@app.get("/admin/dashboard")
@roles_required("administrador")
def admin_dashboard():
    return render_template(
        "admin/dashboard.html",
        current_user=g.current_user,
    )


@app.get("/empleado/dashboard")
@roles_required("empleado")
def empleado_dashboard():
    return render_template(
        "empleado/dashboard.html",
        current_user=g.current_user,
    )


@app.get("/auditor/dashboard")
@roles_required("auditor")
def auditor_dashboard():
    return render_template(
        "auditor/dashboard.html",
        current_user=g.current_user,
    )


@app.get("/cliente/dashboard")
@roles_required("cliente")
def cliente_dashboard():
    return render_template(
        "cliente/dashboard.html",
        current_user=g.current_user,
    )

# Módulo de cuentas bancarias
from accounts import accounts_bp
app.register_blueprint(accounts_bp)

# Módulo de consulta de clientes
from clients import clients_bp
app.register_blueprint(clients_bp)

# Módulo de movimientos bancarios
from movements import movements_bp
app.register_blueprint(movements_bp)

# Módulo de auditoría (solo lectura)
from audit import audit_bp
app.register_blueprint(audit_bp)

# Módulo de diagnósticos
from diagnostics import diagnostics_bp
app.register_blueprint(diagnostics_bp)

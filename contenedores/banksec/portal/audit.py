import json
from datetime import datetime, timedelta
from werkzeug.exceptions import HTTPException
from zoneinfo import ZoneInfo

from flask import (
    Blueprint,
    abort,
    current_app,
    g,
    render_template,
    request,
)

from app import roles_required
from database import get_audit_db


MEXICO_TZ = ZoneInfo("America/Mexico_City")


def localtime(value):
    if value is None:
        return None

    # MariaDB devuelve DATETIME sin información de zona.
    # En este sistema, fecha_evento está almacenada en UTC.
    value = value.replace(tzinfo=ZoneInfo("UTC"))

    return value.astimezone(MEXICO_TZ)


audit_bp = Blueprint("audit", __name__)

audit_bp.add_app_template_filter(localtime, "localtime")

PAGE_SIZE = 25
VALID_RESULTS = {"exito", "fallo", "bloqueado"}


def build_filters():
    """Construye filtros SQL parametrizados a partir de la URL."""

    conditions = []
    params = []

    username = request.args.get("usuario", "").strip()[:50]
    action = request.args.get("accion", "").strip()[:80]
    result = request.args.get("resultado", "").strip()
    start_date = request.args.get("desde", "").strip()
    end_date = request.args.get("hasta", "").strip()

    # Validar las fechas antes de construir las condiciones SQL.
    if start_date:
        try:
            datetime.strptime(start_date, "%Y-%m-%d")
        except ValueError:
            start_date = ""

    if end_date:
        try:
            datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError:
            end_date = ""

    # Si el intervalo es incorrecto, descartar ambas fechas.
    if start_date and end_date and start_date > end_date:
        start_date = ""
        end_date = ""

    if username:
        conditions.append("u.nombre_usuario = %s")
        params.append(username)

    if action:
        conditions.append("a.accion = %s")
        params.append(action)

    if result in VALID_RESULTS:
        conditions.append("a.resultado = %s")
        params.append(result)
    else:
        result = ""

    if start_date:
        conditions.append("a.fecha_evento >= %s")
        params.append(start_date)

    if end_date:
        parsed_end = datetime.strptime(end_date, "%Y-%m-%d")

        conditions.append("a.fecha_evento < %s")
        params.append(
            (parsed_end + timedelta(days=1)).strftime("%Y-%m-%d")
        )

    return (
        conditions,
        params,
        {
            "usuario": username,
            "accion": action,
            "resultado": result,
            "desde": start_date,
            "hasta": end_date,
        },
    )


def get_page_number():
    try:
        return max(1, int(request.args.get("pagina", "1")))
    except (TypeError, ValueError):
        return 1


def get_audit_users(cursor):
    cursor.execute(
        """
        SELECT nombre_usuario
        FROM usuarios
        ORDER BY nombre_usuario
        """
    )
    return cursor.fetchall()


def get_audit_actions(cursor):
    cursor.execute(
        """
        SELECT DISTINCT accion
        FROM auditoria
        ORDER BY accion
        """
    )
    return cursor.fetchall()


def get_audit_page(cursor, conditions, params, page):
    where_clause = (
        "WHERE " + " AND ".join(conditions)
        if conditions
        else ""
    )

    cursor.execute(
        f"""
        SELECT COUNT(*) AS total
        FROM auditoria a
        LEFT JOIN usuarios u ON u.id = a.usuario_id
        {where_clause}
        """,
        tuple(params),
    )
    total = cursor.fetchone()["total"]

    total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    page = min(page, total_pages)
    offset = (page - 1) * PAGE_SIZE

    cursor.execute(
        f"""
        SELECT
            a.id,
            a.usuario_id,
            COALESCE(
                u.nombre_usuario,
                'Sistema/usuario eliminado'
            ) AS usuario,
            a.accion,
            a.entidad,
            a.entidad_id,
            a.resultado,
            a.direccion_ip,
            a.fecha_evento
        FROM auditoria a
        LEFT JOIN usuarios u ON u.id = a.usuario_id
        {where_clause}
        ORDER BY a.fecha_evento DESC, a.id DESC
        LIMIT %s OFFSET %s
        """,
        tuple(params) + (PAGE_SIZE, offset),
    )

    return cursor.fetchall(), total, page, total_pages


@audit_bp.get("/auditor/auditoria")
@roles_required("auditor", "administrador")
def audit_log():
    connection = None

    try:
        conditions, params, filters = build_filters()
        page = get_page_number()

        connection = get_audit_db()

        with connection.cursor() as cursor:
            events, total, page, total_pages = get_audit_page(
                cursor, conditions, params, page
            )
            users = get_audit_users(cursor)
            actions = get_audit_actions(cursor)

        return render_template(
            "auditor/auditoria.html",
            events=events,
            total=total,
            page=page,
            total_pages=total_pages,
            users=users,
            actions=actions,
            filters=filters,
            current_user=g.current_user,
        )

    except HTTPException:
        raise

    except Exception:
        current_app.logger.exception(
            "Error al consultar el registro de auditoría"
        )
        abort(503)
    finally:
        if connection is not None:
            connection.close()


@audit_bp.get("/auditor/usuarios")
@roles_required("auditor", "administrador")
def user_activity():
    connection = None

    try:
        conditions, params, filters = build_filters()
        page = get_page_number()

        connection = get_audit_db()

        with connection.cursor() as cursor:
            events, total, page, total_pages = get_audit_page(
                cursor, conditions, params, page
            )
            users = get_audit_users(cursor)
            actions = get_audit_actions(cursor)

        return render_template(
            "auditor/actividad_usuarios.html",
            events=events,
            total=total,
            page=page,
            total_pages=total_pages,
            users=users,
            actions=actions,
            filters=filters,
            current_user=g.current_user,
        )

    except HTTPException:
        raise

    except Exception:
        current_app.logger.exception(
            "Error al consultar el registro de auditoría"
        )
        abort(503)
    finally:
        if connection is not None:
            connection.close()


@audit_bp.get("/auditor/auditoria/<int:event_id>")
@roles_required("auditor", "administrador")
def audit_detail(event_id):
    connection = None
    event = None

    try:
        connection = get_audit_db()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    a.id,
                    a.usuario_id,
                    COALESCE(
                        u.nombre_usuario,
                        'Sistema/usuario eliminado'
                    ) AS usuario,
                    a.accion,
                    a.entidad,
                    a.entidad_id,
                    a.resultado,
                    a.direccion_ip,
                    a.agente_usuario,
                    a.detalles,
                    a.fecha_evento
                FROM auditoria a
                LEFT JOIN usuarios u ON u.id = a.usuario_id
                WHERE a.id = %s
                LIMIT 1
                """,
                (event_id,),
            )
            event = cursor.fetchone()

        if event is None:
            abort(404)

        if event["detalles"]:
            try:
                event["detalles"] = json.loads(event["detalles"])
            except (TypeError, ValueError):
                event["detalles"] = {
                    "contenido_original": event["detalles"]
                }

        return render_template(
            "auditor/detalle_evento.html",
            event=event,
            current_user=g.current_user,
        )
    except HTTPException:
        raise

    except Exception:
        current_app.logger.exception(
            "Error al consultar el detalle de auditoría"
        )
        abort(503)

    finally:
        if connection is not None:
            connection.close()

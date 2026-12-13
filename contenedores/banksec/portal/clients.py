from flask import (
    Blueprint,
    abort,
    current_app,
    render_template,
    request,
)

from database import get_db
from app import roles_required


clients_bp = Blueprint("clients", __name__)

PAGE_SIZE = 25


@clients_bp.get("/empleado/clientes/resumen")
@roles_required("empleado")
def search_summary():
    termino = request.args.get("buscar", "")

    html = f"""
    <!doctype html>
    <html lang="es">
      <head><meta charset="utf-8"><title>Resumen de búsqueda</title></head>
      <body>
        <h1>Resumen de búsqueda de clientes</h1>
        <p>Mostrando resultados para: {termino}</p>
        <p><a href="/empleado/clientes?buscar={termino}">Volver al listado</a></p>
      </body>
    </html>
    """

    return current_app.response_class(html, mimetype="text/html")


@clients_bp.get("/empleado/clientes")
@roles_required("empleado")
def list_clients():
    connection = None

    search = request.args.get("buscar", "").strip()[:100]
    page = request.args.get("pagina", 1, type=int)

    if page is None or page < 1:
        page = 1

    conditions = []
    params = []

    if search:
        pattern = f"%{search}%"
        conditions.append(
            """
            (
                c.codigo_cliente LIKE %s
                OR c.nombres LIKE %s
                OR c.apellidos LIKE %s
                OR u.nombre_usuario LIKE %s
                OR u.correo LIKE %s
            )
            """
        )
        params.extend([pattern] * 5)

    where_sql = (
        "WHERE " + " AND ".join(conditions)
        if conditions else ""
    )

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT COUNT(*) AS total
                FROM clientes c
                INNER JOIN usuarios u ON u.id = c.usuario_id
                INNER JOIN roles r ON r.id = u.rol_id
                {where_sql}
                  {"AND" if where_sql else "WHERE"} r.codigo = 'cliente'
                """,
                tuple(params),
            )
            total = cursor.fetchone()["total"]

            total_pages = max(
                1,
                (total + PAGE_SIZE - 1) // PAGE_SIZE,
            )

            page = min(page, total_pages)
            offset = (page - 1) * PAGE_SIZE

            cursor.execute(
                f"""
                SELECT
                    c.id,
                    c.codigo_cliente,
                    c.nombres,
                    c.apellidos,
                    c.estado AS estado_cliente,
                    c.creado_en,
                    u.nombre_usuario,
                    u.correo,
                    u.estado AS estado_usuario,
                    (
                        SELECT COUNT(*)
                        FROM cuentas a
                        WHERE a.cliente_id = c.id
                    ) AS total_cuentas
                FROM clientes c
                INNER JOIN usuarios u ON u.id = c.usuario_id
                INNER JOIN roles r ON r.id = u.rol_id
                {where_sql}
                  {"AND" if where_sql else "WHERE"} r.codigo = 'cliente'
                ORDER BY c.apellidos, c.nombres, c.id
                LIMIT %s OFFSET %s
                """,
                tuple(params) + (PAGE_SIZE, offset),
            )
            clientes = cursor.fetchall()

        return render_template(
            "empleado/clients.html",
            clientes=clientes,
            buscar=search,
            page=page,
            total=total,
            total_pages=total_pages,
        )

    except Exception:
        current_app.logger.exception(
            "Error al consultar el listado de clientes"
        )
        abort(503)

    finally:
        if connection is not None:
            connection.close()


@clients_bp.get("/empleado/clientes/<int:cliente_id>")
@roles_required("empleado")
def client_detail(cliente_id):
    connection = None

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    c.id,
                    c.codigo_cliente,
                    c.nombres,
                    c.apellidos,
                    c.estado AS estado_cliente,
                    c.creado_en,
                    c.actualizado_en,
                    u.id AS usuario_id,
                    u.nombre_usuario,
                    u.correo,
                    u.estado AS estado_usuario,
                    u.ultimo_acceso
                FROM clientes c
                INNER JOIN usuarios u ON u.id = c.usuario_id
                INNER JOIN roles r ON r.id = u.rol_id
                WHERE c.id = %s
                  AND r.codigo = 'cliente'
                LIMIT 1
                """,
                (cliente_id,),
            )
            cliente = cursor.fetchone()

            if cliente is None:
                abort(404)

            cursor.execute(
                """
                SELECT
                    id,
                    numero_cuenta,
                    tipo,
                    moneda,
                    saldo,
                    estado,
                    creado_en
                FROM cuentas
                WHERE cliente_id = %s
                ORDER BY id DESC
                """,
                (cliente_id,),
            )
            cuentas = cursor.fetchall()

        return render_template(
            "empleado/client_detail.html",
            cliente=cliente,
            cuentas=cuentas,
        )

    except Exception as exc:
        if getattr(exc, "code", None) == 404:
            raise

        current_app.logger.exception(
            "Error al consultar el detalle del cliente"
        )
        abort(503)

    finally:
        if connection is not None:
            connection.close()

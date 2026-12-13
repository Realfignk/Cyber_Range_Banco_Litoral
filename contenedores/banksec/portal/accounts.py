import secrets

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

from database import get_db
from db_locks import lock_client
from security import audit_event
from app import roles_required


accounts_bp = Blueprint("accounts", __name__)


def generate_account_number():
    """Genera un número bancario de 20 dígitos."""
    return secrets.choice("123456789") + "".join(
        secrets.choice("0123456789") for _ in range(19)
    )


@accounts_bp.get("/empleado/cuentas")
@roles_required("empleado")
def employee_accounts():
    connection = None

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    a.id,
                    a.numero_cuenta,
                    a.tipo,
                    a.moneda,
                    a.saldo,
                    a.estado,
                    a.creado_en,
                    c.codigo_cliente,
                    c.nombres,
                    c.apellidos,
                    u.nombre_usuario
                FROM cuentas a
                INNER JOIN clientes c ON c.id = a.cliente_id
                INNER JOIN usuarios u ON u.id = c.usuario_id
                ORDER BY a.id DESC
                """
            )
            cuentas = cursor.fetchall()

        return render_template(
            "empleado/accounts.html",
            cuentas=cuentas,
        )

    except Exception:
        current_app.logger.exception(
            "Error al consultar las cuentas bancarias"
        )
        abort(503)

    finally:
        if connection is not None:
            connection.close()


@accounts_bp.route(
    "/empleado/cuentas/nueva",
    methods=["GET", "POST"],
)
@roles_required("empleado")
def open_account():
    connection = None

    if request.method == "GET":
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
                        u.nombre_usuario
                    FROM clientes c
                    INNER JOIN usuarios u ON u.id = c.usuario_id
                    INNER JOIN roles r ON r.id = u.rol_id
                    WHERE c.estado = 'activo'
                      AND u.estado = 'activo'
                      AND r.codigo = 'cliente'
                    ORDER BY c.apellidos, c.nombres
                    """
                )
                clientes = cursor.fetchall()

            return render_template(
                "empleado/account_new.html",
                clientes=clientes,
            )

        except Exception:
            current_app.logger.exception(
                "Error al cargar el formulario de apertura"
            )
            abort(503)

        finally:
            if connection is not None:
                connection.close()

    cliente_id = request.form.get("cliente_id", type=int)
    tipo = request.form.get("tipo", "").strip()

    if not cliente_id or tipo not in {"ahorro", "cheques"}:
        flash("Selecciona un cliente y un tipo de cuenta válido.", "error")
        return redirect(url_for("accounts.open_account"))

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            cliente = lock_client(cursor, cliente_id)

            if (
                cliente is None
                or cliente["estado_cliente"] != "activo"
                or cliente["estado_usuario"] != "activo"
            ):
                connection.rollback()
                flash(
                    "El cliente no existe o no está activo.",
                    "error",
                )
                return redirect(url_for("accounts.open_account"))

            cuenta_id = None
            numero_cuenta = None

            for _ in range(5):
                numero_cuenta = generate_account_number()

                try:
                    cursor.execute(
                        """
                        INSERT INTO cuentas (
                            cliente_id,
                            numero_cuenta,
                            tipo,
                            moneda
                        )
                        VALUES (%s, %s, %s, 'MXN')
                        """,
                        (
                            cliente_id,
                            numero_cuenta,
                            tipo,
                        ),
                    )
                    cuenta_id = cursor.lastrowid
                    break

                except pymysql.err.IntegrityError as exc:
                    if exc.args[0] != 1062:
                        raise

            if cuenta_id is None:
                raise RuntimeError(
                    "No fue posible generar un número de cuenta único."
                )

            audit_event(
                cursor,
                accion="cuenta_abierta",
                resultado="exito",
                usuario_id=g.current_user["id"],
                entidad="cuentas",
                entidad_id=cuenta_id,
                detalles={
                    "cliente_id": cliente_id,
                    "tipo": tipo,
                    "moneda": "MXN",
                },
            )

        connection.commit()

        flash(
            f"Cuenta abierta correctamente. Número: {numero_cuenta}",
            "success",
        )
        return redirect(url_for("accounts.employee_accounts"))

    except Exception:
        if connection is not None:
            connection.rollback()

        current_app.logger.exception(
            "Error al abrir una cuenta bancaria"
        )
        abort(503)

    finally:
        if connection is not None:
            connection.close()


@accounts_bp.get("/cliente/cuentas")
@roles_required("cliente")
def customer_accounts():
    connection = None

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    a.id,
                    a.numero_cuenta,
                    a.tipo,
                    a.moneda,
                    a.saldo,
                    a.estado,
                    a.creado_en
                FROM cuentas a
                INNER JOIN clientes c ON c.id = a.cliente_id
                WHERE c.usuario_id = %s
                ORDER BY a.id DESC
                """,
                (g.current_user["id"],),
            )
            cuentas = cursor.fetchall()

        return render_template(
            "cliente/accounts.html",
            cuentas=cuentas,
        )

    except Exception:
        current_app.logger.exception(
            "Error al consultar las cuentas del cliente"
        )
        abort(503)

    finally:
        if connection is not None:
            connection.close()


@accounts_bp.get("/admin/cuentas")
@roles_required("administrador")
def admin_accounts():
    connection = None

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    a.id,
                    a.numero_cuenta,
                    a.tipo,
                    a.moneda,
                    a.saldo,
                    a.estado,
                    a.creado_en,
                    c.codigo_cliente,
                    c.nombres,
                    c.apellidos,
                    u.nombre_usuario
                FROM cuentas a
                INNER JOIN clientes c ON c.id = a.cliente_id
                INNER JOIN usuarios u ON u.id = c.usuario_id
                ORDER BY a.id DESC
                """
            )
            cuentas = cursor.fetchall()

        return render_template(
            "admin/accounts.html",
            cuentas=cuentas,
        )

    except Exception:
        current_app.logger.exception(
            "Error al consultar las cuentas para administración"
        )
        abort(503)

    finally:
        if connection is not None:
            connection.close()

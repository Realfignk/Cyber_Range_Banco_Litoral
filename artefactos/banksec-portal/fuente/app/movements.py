import re
from decimal import Decimal
from uuid import uuid4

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

from app import roles_required
from database import get_db
from db_locks import lock_account, lock_operator
from db_retry import (
    TransientDatabaseError,
    retry_on_transient_db_error,
    rollback_quietly,
    will_retry,
)
from security import audit_event


movements_bp = Blueprint("movements", __name__)

MAX_AMOUNT = Decimal("9999999999999.99")
CENT = Decimal("0.01")


AMOUNT_PATTERN = re.compile(r"[0-9]{1,13}(?:\.[0-9]{1,2})?")


def parse_amount(raw_value):
    """Valida un importe: solo dígitos ASCII, hasta 2 decimales, sin notación
    científica, signos, separadores ni dígitos Unicode."""
    if not isinstance(raw_value, str):
        return None

    raw_value = raw_value.strip()

    if not AMOUNT_PATTERN.fullmatch(raw_value):
        return None

    amount = Decimal(raw_value)

    if amount <= 0 or amount > MAX_AMOUNT:
        return None

    return amount.quantize(CENT)


def audit_failed_movement(tipo, account_id, amount, reason):
    connection_audit = None

    try:
        connection_audit = get_db()

        with connection_audit.cursor() as cursor:
            audit_event(
                cursor,
                accion=f"{tipo}_rechazado",
                resultado="fallo",
                usuario_id=g.current_user["id"],
                entidad="movimientos",
                entidad_id=None,
                detalles={
                    "tipo": tipo,
                    "cuenta_id": account_id,
                    "importe": (
                        format(amount, ".2f")
                        if amount is not None
                        else None
                    ),
                    "motivo": reason,
                },
            )

        connection_audit.commit()

    except Exception:
        current_app.logger.exception(
            "No se pudo registrar el intento de movimiento rechazado"
        )

        if connection_audit is not None:
            try:
                connection_audit.rollback()
            except Exception:
                current_app.logger.exception(
                    "No se pudo revertir la transacción de auditoría"
                )
    finally:
        if connection_audit is not None:
            connection_audit.close()

def audit_failed_reversal(movement_id, amount, reason):
    connection_audit = None

    try:
        connection_audit = get_db()

        with connection_audit.cursor() as cursor:
            audit_event(
                cursor,
                accion="reversion_rechazada",
                resultado="fallo",
                usuario_id=g.current_user["id"],
                entidad="movimientos",
                entidad_id=movement_id,
                detalles={
                    "movimiento_original_id": movement_id,
                    "importe": (
                        format(amount, ".2f")
                        if amount is not None
                        else None
                    ),
                    "motivo": reason,
                },
            )

        connection_audit.commit()

    except Exception:
        current_app.logger.exception(
            "No se pudo registrar el rechazo de una reversión"
        )

        if connection_audit is not None:
            connection_audit.rollback()

    finally:
        if connection_audit is not None:
            connection_audit.close()


def get_movement_rows(cursor, customer_user_id=None):
    query = """
        SELECT
            m.id,
            m.reversa_de_id,
            EXISTS (
                SELECT 1
                FROM movimientos mr
                WHERE mr.reversa_de_id = m.id
            ) AS tiene_reversion,
            m.referencia,
            m.tipo,
            m.importe,
            m.moneda,
            m.concepto,
            m.fecha_operacion,
            ao.numero_cuenta AS cuenta_origen,
            ad.numero_cuenta AS cuenta_destino,
            COALESCE(
                CONCAT(co.nombres, ' ', co.apellidos),
                CONCAT(cd.nombres, ' ', cd.apellidos)
            ) AS cliente
        FROM movimientos m
        LEFT JOIN cuentas ao ON ao.id = m.cuenta_origen_id
        LEFT JOIN clientes co ON co.id = (
            SELECT c.id
            FROM clientes c
            WHERE c.id = ao.cliente_id
        )
        LEFT JOIN cuentas ad ON ad.id = m.cuenta_destino_id
        LEFT JOIN clientes cd ON cd.id = (
            SELECT c.id
            FROM clientes c
            WHERE c.id = ad.cliente_id
        )
    """

    if customer_user_id is not None:
        query += """
            WHERE co.usuario_id = %s OR cd.usuario_id = %s
        """
        params = (customer_user_id, customer_user_id)
    else:
        params = ()

    query += " ORDER BY m.fecha_operacion DESC, m.id DESC LIMIT 200"

    cursor.execute(query, params)
    return cursor.fetchall()


@movements_bp.get("/empleado/movimientos")
@roles_required("empleado")
def employee_movements():
    connection = None

    try:
        connection = get_db()
        with connection.cursor() as cursor:
            movimientos = get_movement_rows(cursor)

        return render_template(
            "empleado/movements.html",
            movimientos=movimientos,
        )

    except Exception:
        current_app.logger.exception(
            "Error al consultar los movimientos bancarios"
        )
        abort(503)

    finally:
        if connection is not None:
            connection.close()


@movements_bp.route(
    "/empleado/movimientos/<tipo>",
    methods=["GET", "POST"],
)
@roles_required("empleado")
@retry_on_transient_db_error()
def register_movement(tipo):
    if tipo not in ("deposito", "retiro"):
        abort(404)

    connection = None

    if request.method == "GET":
        try:
            connection = get_db()

            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT
                        a.id,
                        a.numero_cuenta,
                        a.tipo,
                        a.moneda,
                        a.saldo,
                        c.nombres,
                        c.apellidos,
                        c.codigo_cliente
                    FROM cuentas a
                    INNER JOIN clientes c ON c.id = a.cliente_id
                    INNER JOIN usuarios u ON u.id = c.usuario_id
                    WHERE a.estado = 'activa'
                      AND c.estado = 'activo'
                      AND u.estado = 'activo'
                    ORDER BY a.numero_cuenta
                """)
                cuentas = cursor.fetchall()

            return render_template(
                "empleado/movement_form.html",
                cuentas=cuentas,
                tipo=tipo,
            )

        except Exception:
            current_app.logger.exception(
                "Error al cargar el formulario de movimientos"
            )
            abort(503)

        finally:
            if connection is not None:
                connection.close()

    # Validación de los datos recibidos
    account_id_raw = request.form.get("cuenta_id", "").strip()
    amount = parse_amount(request.form.get("importe", ""))
    concepto = request.form.get("concepto", "").strip()

    try:
        account_id = int(account_id_raw)
        if account_id <= 0:
            raise ValueError
    except (TypeError, ValueError):
        flash("Selecciona una cuenta válida.", "error")
        return redirect(url_for("movements.register_movement", tipo=tipo))

    if amount is None:
        flash(
            "El importe debe ser positivo, válido y tener máximo dos decimales.",
            "error",
        )
        return redirect(url_for("movements.register_movement", tipo=tipo))

    if len(concepto) > 160:
        flash("El concepto no puede superar 160 caracteres.", "error")
        return redirect(url_for("movements.register_movement", tipo=tipo))

    referencia = str(uuid4())
    accion = "deposito_registrado" if tipo == "deposito" else "retiro_registrado"

    try:
        connection = get_db()

        with connection.cursor() as cursor:

            operador = lock_operator(cursor, g.current_user["id"])

            if (
                operador is None
                or operador["estado"] != "activo"
                or operador["rol_codigo"] != "empleado"
            ):
                connection.rollback()
                flash(
                    "Tu usuario ya no está autorizado para realizar operaciones.",
                    "error",
                )
                return redirect(url_for("auth.login"))

            # Bloquea la cuenta hasta confirmar o revertir la transacción.
            cuenta = lock_account(cursor, account_id)

            if (
                cuenta is None
                or cuenta["estado"] != "activa"
                or cuenta["cliente_estado"] != "activo"
                or cuenta["usuario_estado"] != "activo"
                or cuenta["rol_codigo"] != "cliente"
            ):
                connection.rollback()
                audit_failed_movement(
                    tipo,
                    account_id,
                    amount,
                    "cuenta_inexistente_o_inhabilitada",
                )
                flash("La cuenta no existe o no está habilitada para operar.", "error")
                return redirect(
                    url_for("movements.register_movement", tipo=tipo)
                )

            saldo_actual = Decimal(str(cuenta["saldo"]))

            if tipo == "deposito":
                nuevo_saldo = saldo_actual + amount

                if nuevo_saldo > MAX_AMOUNT:
                    connection.rollback()
                    audit_failed_movement(
                        tipo,
                        account_id,
                        amount,
                        "saldo_maximo_excedido",
                    )
                    flash("El depósito excede el saldo máximo permitido.", "error")
                    return redirect(
                        url_for("movements.register_movement", tipo=tipo)
                    )

                cursor.execute("""
                    UPDATE cuentas
                    SET saldo = saldo + %s
                    WHERE id = %s
                      AND estado = 'activa'
                      AND saldo <= %s
                """, (amount, account_id, MAX_AMOUNT - amount))

                if cursor.rowcount != 1:
                    connection.rollback()
                    audit_failed_movement(
                        tipo,
                        account_id,
                        amount,
                        "actualizacion_deposito_rechazada",
                    )
                    flash("No fue posible completar el depósito.", "error")
                    return redirect(
                        url_for("movements.register_movement", tipo=tipo)
                    )

                cuenta_origen_id = None
                cuenta_destino_id = account_id

            else:
                if saldo_actual < amount:
                    connection.rollback()
                    audit_failed_movement(
                        tipo,
                        account_id,
                        amount,
                        "saldo_insuficiente",
                    )
                    flash("La cuenta no tiene saldo suficiente.", "error")
                    return redirect(
                        url_for("movements.register_movement", tipo=tipo)
                    )

                cursor.execute("""
                    UPDATE cuentas
                    SET saldo = saldo - %s
                    WHERE id = %s
                      AND estado = 'activa'
                      AND saldo >= %s
                """, (amount, account_id, amount))

                if cursor.rowcount != 1:
                    connection.rollback()
                    audit_failed_movement(
                        tipo,
                        account_id,
                        amount,
                        "actualizacion_retiro_rechazada",
                    )
                    flash("No fue posible completar el retiro.", "error")
                    return redirect(
                        url_for("movements.register_movement", tipo=tipo)
                    )

                cuenta_origen_id = account_id
                cuenta_destino_id = None

            cursor.execute("""
                INSERT INTO movimientos (
                    referencia,
                    cuenta_origen_id,
                    cuenta_destino_id,
                    usuario_id,
                    tipo,
                    importe,
                    moneda,
                    concepto
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                referencia,
                cuenta_origen_id,
                cuenta_destino_id,
                g.current_user["id"],
                tipo,
                amount,
                cuenta["moneda"],
                concepto or None,
            ))

            movimiento_id = cursor.lastrowid

            audit_event(
                cursor,
                accion=accion,
                resultado="exito",
                usuario_id=g.current_user["id"],
                entidad="movimientos",
                entidad_id=movimiento_id,
                detalles={
                    "referencia": referencia,
                    "cuenta_id": account_id,
                    "numero_cuenta": cuenta["numero_cuenta"],
                    "importe": format(amount, ".2f"),
                    "moneda": cuenta["moneda"],
                },
            )

        # El saldo, el movimiento y la auditoría se confirman juntos.
        connection.commit()

        flash(
            f"{tipo.capitalize()} registrado correctamente. "
            f"Referencia: {referencia}",
            "success",
        )

        return redirect(url_for("movements.employee_movements"))

    except Exception as exc:
        if will_retry(exc):
            rollback_quietly(connection)
            raise TransientDatabaseError() from exc

        current_app.logger.exception(
            "Error al registrar un movimiento bancario"
        )

        if connection is not None:
            try:
                connection.rollback()
            except Exception:
                current_app.logger.exception(
                    "No se pudo revertir la transacción del movimiento"
                )

        flash(
            "No fue posible registrar la operación. "
            "No se confirmó ningún cambio.",
            "error",
        )
        return redirect(url_for("movements.register_movement", tipo=tipo))

    finally:
        if connection is not None:
            connection.close()



@movements_bp.route(
    "/empleado/movimientos/transferencia",
    methods=["GET", "POST"],
)
@roles_required("empleado")
@retry_on_transient_db_error()
def register_transfer():
    connection = None

    if request.method == "GET":
        try:
            connection = get_db()

            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT
                        a.id,
                        a.numero_cuenta,
                        a.tipo,
                        a.moneda,
                        a.saldo,
                        c.nombres,
                        c.apellidos
                    FROM cuentas a
                    INNER JOIN clientes c ON c.id = a.cliente_id
                    INNER JOIN usuarios u ON u.id = c.usuario_id
                    WHERE a.estado = 'activa'
                      AND c.estado = 'activo'
                      AND u.estado = 'activo'
                    ORDER BY a.numero_cuenta
                """)
                cuentas = cursor.fetchall()

            return render_template(
                "empleado/transfer_form.html",
                cuentas=cuentas,
            )

        except Exception:
            current_app.logger.exception(
                "Error al cargar el formulario de transferencias"
            )
            abort(503)

        finally:
            if connection is not None:
                connection.close()

    origen_raw = request.form.get("cuenta_origen_id", "").strip()
    destino_raw = request.form.get("cuenta_destino_id", "").strip()
    amount = parse_amount(request.form.get("importe", ""))
    concepto = request.form.get("concepto", "").strip()

    try:
        origen_id = int(origen_raw)
        destino_id = int(destino_raw)

        if origen_id <= 0 or destino_id <= 0:
            raise ValueError

    except (TypeError, ValueError):
        flash("Selecciona dos cuentas válidas.", "error")
        return redirect(url_for("movements.register_transfer"))

    if origen_id == destino_id:
        audit_failed_movement(
            "transferencia",
            origen_id,
            amount,
            "misma_cuenta_origen_destino",
        )
        flash("La cuenta de origen y destino deben ser diferentes.", "error")
        return redirect(url_for("movements.register_transfer"))

    if amount is None:
        flash(
            "El importe debe ser positivo, válido y tener máximo dos decimales.",
            "error",
        )
        return redirect(url_for("movements.register_transfer"))

    if len(concepto) > 160:
        flash("El concepto no puede superar 160 caracteres.", "error")
        return redirect(url_for("movements.register_transfer"))

    referencia = str(uuid4())

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            operador = lock_operator(cursor, g.current_user["id"])

            if (
                operador is None
                or operador["estado"] != "activo"
                or operador["rol_codigo"] != "empleado"
            ):
                connection.rollback()
                flash(
                    "Tu usuario ya no está autorizado para realizar operaciones.",
                    "error",
                )
                return redirect(url_for("auth.login"))

            # Bloquea las cuentas en orden ascendente para reducir
            # el riesgo de interbloqueos entre transferencias simultáneas.
            cuentas_bloqueadas = {}

            for cuenta_id in sorted((origen_id, destino_id)):
                cuenta = lock_account(cursor, cuenta_id)

                if cuenta is None:
                    connection.rollback()
                    audit_failed_movement(
                        "transferencia",
                        cuenta_id,
                        amount,
                        "cuenta_inexistente",
                    )
                    flash("Una de las cuentas seleccionadas no existe.", "error")
                    return redirect(url_for("movements.register_transfer"))

                cuentas_bloqueadas[cuenta_id] = cuenta

            origen = cuentas_bloqueadas[origen_id]
            destino = cuentas_bloqueadas[destino_id]

            for cuenta in (origen, destino):
                if (
                    cuenta["estado"] != "activa"
                    or cuenta["cliente_estado"] != "activo"
                    or cuenta["usuario_estado"] != "activo"
                    or cuenta["rol_codigo"] != "cliente"
                ):
                    connection.rollback()
                    audit_failed_movement(
                        "transferencia",
                        cuenta["id"],
                        amount,
                        "cuenta_o_titular_inhabilitado",
                    )
                    flash(
                        "Ambas cuentas deben pertenecer a clientes activos "
                        "y estar habilitadas para operar.",
                        "error",
                    )
                    return redirect(url_for("movements.register_transfer"))

            if origen["moneda"] != destino["moneda"]:
                connection.rollback()
                audit_failed_movement(
                    "transferencia",
                    origen_id,
                    amount,
                    "monedas_diferentes",
                )
                flash(
                    "No se permiten transferencias entre monedas diferentes.",
                    "error",
                )
                return redirect(url_for("movements.register_transfer"))

            saldo_origen = Decimal(str(origen["saldo"]))
            saldo_destino = Decimal(str(destino["saldo"]))


            if saldo_origen < amount:
                connection.rollback()
                audit_failed_movement(
                    "transferencia",
                    origen_id,
                    amount,
                    "saldo_insuficiente",
                )
                flash("La cuenta de origen no tiene saldo suficiente.", "error")
                return redirect(url_for("movements.register_transfer"))

            if saldo_destino + amount > MAX_AMOUNT:
                connection.rollback()
                audit_failed_movement(
                    "transferencia",
                    destino_id,
                    amount,
                    "saldo_maximo_destino_excedido",
                )
                flash(
                    "La transferencia excedería el saldo máximo de la cuenta destino.",
                    "error",
                )
                return redirect(url_for("movements.register_transfer"))

            cursor.execute("""
                UPDATE cuentas
                SET saldo = saldo - %s
                WHERE id = %s
                  AND estado = 'activa'
                  AND saldo >= %s
            """, (amount, origen_id, amount))

            if cursor.rowcount != 1:
                connection.rollback()
                audit_failed_movement(
                    "transferencia",
                    origen_id,
                    amount,
                    "actualizacion_origen_rechazada",
                )
                flash("No fue posible completar la transferencia.", "error")
                return redirect(url_for("movements.register_transfer"))

            cursor.execute("""
                UPDATE cuentas
                SET saldo = saldo + %s
                WHERE id = %s
                  AND estado = 'activa'
                  AND saldo <= %s
            """, (amount, destino_id, MAX_AMOUNT - amount))

            if cursor.rowcount != 1:
                connection.rollback()
                audit_failed_movement(
                    "transferencia",
                    destino_id,
                    amount,
                    "actualizacion_destino_rechazada",
                )
                flash("No fue posible completar la transferencia.", "error")
                return redirect(url_for("movements.register_transfer"))
            cursor.execute("""
                INSERT INTO movimientos (
                    referencia,
                    cuenta_origen_id,
                    cuenta_destino_id,
                    usuario_id,
                    tipo,
                    importe,
                    moneda,
                    concepto
                )
                VALUES (%s, %s, %s, %s, 'transferencia', %s, %s, %s)
            """, (
                referencia,
                origen_id,
                destino_id,
                g.current_user["id"],
                amount,
                origen["moneda"],
                concepto or None,
            ))

            movimiento_id = cursor.lastrowid

            audit_event(
                cursor,
                accion="transferencia_registrada",
                resultado="exito",
                usuario_id=g.current_user["id"],
                entidad="movimientos",
                entidad_id=movimiento_id,
                detalles={
                    "referencia": referencia,
                    "cuenta_origen_id": origen_id,
                    "numero_cuenta_origen": origen["numero_cuenta"],
                    "cuenta_destino_id": destino_id,
                    "numero_cuenta_destino": destino["numero_cuenta"],
                    "importe": format(amount, ".2f"),
                    "moneda": origen["moneda"],
                },
            )

        # Los dos saldos, el movimiento y la auditoría se confirman juntos.
        connection.commit()

        flash(
            "Transferencia registrada correctamente. "
            f"Referencia: {referencia}",
            "success",
        )
        return redirect(url_for("movements.employee_movements"))

    except Exception as exc:
        if will_retry(exc):
            rollback_quietly(connection)
            raise TransientDatabaseError() from exc

        current_app.logger.exception(
            "Error al registrar una transferencia bancaria"
        )

        if connection is not None:
            try:
                connection.rollback()
            except Exception:
                current_app.logger.exception(
                    "No se pudo revertir la transacción de transferencia"
                )

        flash(
            "No fue posible registrar la transferencia. "
            "No se confirmó ningún cambio.",
            "error",
        )
        return redirect(url_for("movements.register_transfer"))

    finally:
        if connection is not None:
            connection.close()

@movements_bp.post("/empleado/movimientos/<int:movimiento_id>/revertir")
@roles_required("empleado")
@retry_on_transient_db_error()
def reverse_movement(movimiento_id):
    connection = None
    amount = None

    def reject(reason, message):
        if connection is not None:
            connection.rollback()

        audit_failed_reversal(movimiento_id, amount, reason)
        flash(message, "error")
        return redirect(url_for("movements.employee_movements"))

    try:
        connection = get_db()

        with connection.cursor() as cursor:

            # 1. Bloquear y validar al empleado.
            operador = lock_operator(cursor, g.current_user["id"])

            if (
                operador is None
                or operador["estado"] != "activo"
                or operador["rol_codigo"] != "empleado"
            ):
                connection.rollback()
                flash(
                    "Tu usuario ya no está autorizado para operar.",
                    "error",
                )
                return redirect(url_for("auth.login"))

            # 2. Bloquear el movimiento original.
            cursor.execute("""
                SELECT
                    id,
                    cuenta_origen_id,
                    cuenta_destino_id,
                    tipo,
                    importe,
                    moneda,
                    reversa_de_id
                FROM movimientos
                WHERE id = %s
                FOR UPDATE
            """, (movimiento_id,))

            original = cursor.fetchone()

            if original is None:
                return reject(
                    "movimiento_inexistente",
                    "El movimiento solicitado no existe.",
                )

            amount = Decimal(str(original["importe"]))

            # No se permite revertir una reversión.
            if original["reversa_de_id"] is not None:
                return reject(
                    "movimiento_es_una_reversion",
                    "No se puede revertir un movimiento compensatorio.",
                )

            # 3. Comprobar si ya existe una reversión.
            cursor.execute("""
                SELECT id
                FROM movimientos
                WHERE reversa_de_id = %s
                LIMIT 1
            """, (movimiento_id,))

            if cursor.fetchone() is not None:
                return reject(
                    "movimiento_ya_revertido",
                    "Este movimiento ya fue revertido.",
                )

            # 4. Determinar las cuentas y el tipo compensatorio.
            if original["tipo"] == "deposito":
                origen_id = original["cuenta_destino_id"]
                destino_id = None
                tipo_reversion = "retiro"

            elif original["tipo"] == "retiro":
                origen_id = None
                destino_id = original["cuenta_origen_id"]
                tipo_reversion = "deposito"

            elif original["tipo"] == "transferencia":
                origen_id = original["cuenta_destino_id"]
                destino_id = original["cuenta_origen_id"]
                tipo_reversion = "transferencia"

            else:
                return reject(
                    "tipo_movimiento_no_valido",
                    "No se puede revertir este tipo de movimiento.",
                )

            account_ids = sorted({
                account_id
                for account_id in (origen_id, destino_id)
                if account_id is not None
            })

            if not account_ids:
                return reject(
                    "movimiento_sin_cuentas",
                    "El movimiento no tiene cuentas válidas asociadas.",
                )

            # 5. Bloquear las cuentas en orden ascendente.
            cuentas = {}

            for account_id in account_ids:
                cuenta = lock_account(cursor, account_id)

                if cuenta is None:
                    return reject(
                        "cuenta_inexistente",
                        "Una de las cuentas involucradas ya no existe.",
                    )

                if (
                    cuenta["estado"] != "activa"
                    or cuenta["cliente_estado"] != "activo"
                    or cuenta["usuario_estado"] != "activo"
                    or cuenta["rol_codigo"] != "cliente"
                ):
                    return reject(
                        "cuenta_o_titular_inhabilitado",
                        "Una de las cuentas o sus titulares no están habilitados.",
                    )

                if cuenta["moneda"] != original["moneda"]:
                    return reject(
                        "moneda_incompatible",
                        "La moneda de las cuentas no coincide.",
                    )

                cuentas[account_id] = cuenta

            # 6. Validar y aplicar los cambios de saldo.
            if tipo_reversion == "retiro":
                cuenta = cuentas[origen_id]

                if Decimal(str(cuenta["saldo"])) < amount:
                    return reject(
                        "saldo_insuficiente_para_reversion",
                        "No hay saldo suficiente para revertir el depósito.",
                    )

                cursor.execute("""
                    UPDATE cuentas
                    SET saldo = saldo - %s
                    WHERE id = %s
                      AND estado = 'activa'
                      AND saldo >= %s
                """, (amount, origen_id, amount))

                if cursor.rowcount != 1:
                    return reject(
                        "actualizacion_rechazada",
                        "No fue posible completar la reversión.",
                    )

            elif tipo_reversion == "deposito":
                cuenta = cuentas[destino_id]

                if Decimal(str(cuenta["saldo"])) + amount > MAX_AMOUNT:
                    return reject(
                        "saldo_maximo_excedido",
                        "La reversión excedería el saldo máximo permitido.",
                    )

                cursor.execute("""
                    UPDATE cuentas
                    SET saldo = saldo + %s
                    WHERE id = %s
                      AND estado = 'activa'
                      AND saldo <= %s
                """, (amount, destino_id, MAX_AMOUNT - amount))

                if cursor.rowcount != 1:
                    return reject(
                        "actualizacion_rechazada",
                        "No fue posible completar la reversión.",
                    )

            else:
                cuenta_origen = cuentas[origen_id]
                cuenta_destino = cuentas[destino_id]

                saldo_origen = Decimal(str(cuenta_origen["saldo"]))
                saldo_destino = Decimal(str(cuenta_destino["saldo"]))

                if saldo_origen < amount:
                    return reject(
                        "saldo_insuficiente_para_reversion",
                        "La cuenta que recibió la transferencia no tiene "
                        "saldo suficiente para devolver el importe.",
                    )

                if saldo_destino + amount > MAX_AMOUNT:
                    return reject(
                        "saldo_maximo_excedido",
                        "La cuenta original excedería el saldo máximo.",
                    )

                cursor.execute("""
                    UPDATE cuentas
                    SET saldo = saldo - %s
                    WHERE id = %s
                      AND estado = 'activa'
                      AND saldo >= %s
                """, (amount, origen_id, amount))

                if cursor.rowcount != 1:
                    return reject(
                        "actualizacion_origen_rechazada",
                        "No fue posible completar la reversión.",
                    )

                cursor.execute("""
                    UPDATE cuentas
                    SET saldo = saldo + %s
                    WHERE id = %s
                      AND estado = 'activa'
                      AND saldo <= %s
                """, (amount, destino_id, MAX_AMOUNT - amount))

                if cursor.rowcount != 1:
                    return reject(
                        "actualizacion_destino_rechazada",
                        "No fue posible completar la reversión.",
                    )

            # 7. Crear el movimiento compensatorio.
            referencia = str(uuid4())

            cursor.execute("""
                INSERT INTO movimientos (
                    referencia,
                    cuenta_origen_id,
                    cuenta_destino_id,
                    usuario_id,
                    tipo,
                    importe,
                    moneda,
                    concepto,
                    reversa_de_id
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                referencia,
                origen_id,
                destino_id,
                g.current_user["id"],
                tipo_reversion,
                amount,
                original["moneda"],
                f"Reversión del movimiento #{movimiento_id}",
                movimiento_id,
            ))

            nuevo_id = cursor.lastrowid

            # 8. Registrar auditoría dentro de la misma transacción.
            audit_event(
                cursor,
                accion="movimiento_revertido",
                resultado="exito",
                usuario_id=g.current_user["id"],
                entidad="movimientos",
                entidad_id=nuevo_id,
                detalles={
                    "movimiento_original_id": movimiento_id,
                    "movimiento_reversion_id": nuevo_id,
                    "referencia": referencia,
                    "tipo_original": original["tipo"],
                    "tipo_reversion": tipo_reversion,
                    "importe": format(amount, ".2f"),
                    "moneda": original["moneda"],
                    "cuenta_origen_id": origen_id,
                    "cuenta_destino_id": destino_id,
                },
            )

        # Saldos, movimiento compensatorio y auditoría juntos.
        connection.commit()

        flash(
            f"Movimiento #{movimiento_id} revertido correctamente. "
            f"Nueva referencia: {referencia}",
            "success",
        )

        return redirect(url_for("movements.employee_movements"))

    except Exception as exc:
        if will_retry(exc):
            rollback_quietly(connection)
            raise TransientDatabaseError() from exc

        current_app.logger.exception(
            "Error al revertir el movimiento bancario"
        )

        if connection is not None:
            try:
                connection.rollback()
            except Exception:
                current_app.logger.exception(
                    "No se pudo revertir la transacción de reversión"
                )

        flash(
            "No fue posible completar la reversión. "
            "No se confirmó ningún cambio.",
            "error",
        )

        return redirect(url_for("movements.employee_movements"))

    finally:
        if connection is not None:
            connection.close()


@movements_bp.get("/cliente/movimientos")
@roles_required("cliente")
def customer_movements():
    connection = None

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            movimientos = get_movement_rows(
                cursor,
                customer_user_id=g.current_user["id"],
            )

        return render_template(
            "cliente/movements.html",
            movimientos=movimientos,
        )

    except Exception:
        current_app.logger.exception(
            "Error al consultar el historial del cliente"
        )
        abort(503)

    finally:
        if connection is not None:
            connection.close()


@movements_bp.get("/admin/movimientos")
@roles_required("administrador")
def admin_movements():
    connection = None

    try:
        connection = get_db()

        with connection.cursor() as cursor:
            movimientos = get_movement_rows(cursor)

        return render_template(
            "admin/movements.html",
            movimientos=movimientos,
        )

    except Exception:
        current_app.logger.exception(
            "Error al consultar los movimientos globales"
        )
        abort(503)

    finally:
        if connection is not None:
            connection.close()

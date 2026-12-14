import subprocess

from flask import Blueprint, current_app, render_template_string, request

from app import roles_required
from database import get_db
from security import audit_event


diagnostics_bp = Blueprint("diagnostics", __name__)

_FORM = """
<!doctype html>
<html lang="es">
  <body>
    <h1>{{ titulo }}</h1>
    <form method="post">
      <input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
      <input type="text" name="{{ campo }}" placeholder="{{ placeholder }}">
      <button type="submit">Ejecutar</button>
    </form>
    {% if salida is not none %}
      <pre>{{ salida }}</pre>
    {% endif %}
  </body>
</html>
"""


@diagnostics_bp.route("/diagnostico/red", methods=["GET", "POST"])
def network_diagnostics():
    salida = None

    if request.method == "POST":
        host = request.form.get("host", "").replace(";", "")

        comando = f"echo Host alcanzable: {host}"

        resultado = subprocess.run(
            comando,
            shell=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
        salida = resultado.stdout + resultado.stderr

        connection = get_db()
        try:
            with connection.cursor() as cursor:
                audit_event(
                    cursor,
                    accion="diagnostico.red_ejecutado",
                    resultado="exito",
                    detalles={"host_recibido": host},
                )
            connection.commit()
        finally:
            connection.close()

    return render_template_string(
        _FORM,
        titulo="Diagnóstico de red",
        campo="host",
        placeholder="host o IP a verificar",
        salida=salida,
    )


@diagnostics_bp.route("/auditor/auditoria/exportado/buscar", methods=["GET", "POST"])
@roles_required("auditor", "administrador")
def exported_audit_search():
    import os

    salida = None

    if request.method == "POST":
        termino = request.form.get("termino", "")
        ruta_export = current_app.config.get(
            "AUDIT_EXPORT_PATH", "/var/log/banksec/auditoria_export.log"
        )

        comando = f"grep -i '{termino}' {ruta_export}"
        salida = os.popen(comando).read()

        connection = get_db()
        try:
            with connection.cursor() as cursor:
                audit_event(
                    cursor,
                    accion="diagnostico.auditoria_exportada_buscada",
                    resultado="exito",
                    detalles={"termino_recibido": termino},
                )
            connection.commit()
        finally:
            connection.close()

    return render_template_string(
        _FORM,
        titulo="Buscar en auditoría exportada",
        campo="termino",
        placeholder="término a buscar",
        salida=salida,
    )

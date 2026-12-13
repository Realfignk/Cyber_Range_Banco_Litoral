#!/usr/bin/env python3
"""Verifica el límite defensivo y el simulador local de Banco Litoral."""

from contextlib import ExitStack
from hashlib import file_digest
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import pwd
import runpy
import shutil
import subprocess
import threading
import time
import os

ZABBIX = runpy.run_path("/opt/banco-litoral/zabbix/inventario.py")
MATERIAL = Path("/opt/banco-litoral/registro-local")


def esperar(consulta, motivo, timeout=100):
    limite = time.monotonic() + timeout
    while time.monotonic() < limite:
        resultado = consulta()
        if resultado:
            return resultado
        time.sleep(1)
    raise RuntimeError("Tiempo agotado: " + motivo)


def huella(archivo):
    with archivo.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def prueba_limite():
    """Ejecuta una operación admitida y una sola comprobación del rechazo."""
    ocupado = threading.Event()
    liberar = threading.Event()
    cupo = threading.BoundedSemaphore(1)

    class Servicio(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            if self.path == "/health":
                self.send_response(200)
            elif self.path != "/work":
                self.send_response(404)
            elif not cupo.acquire(blocking=False):
                self.send_response(503)
                self.send_header("Retry-After", "1")
            else:
                try:
                    ocupado.set()
                    self.send_response(200 if liberar.wait(8) else 500)
                finally:
                    cupo.release()
            self.send_header("Content-Length", "0")
            self.end_headers()

    with ThreadingHTTPServer(("127.0.0.1", 0), Servicio) as servidor:
        def pedir(ruta):
            conn = HTTPConnection("127.0.0.1", servidor.server_port, timeout=10)
            try:
                conn.request("GET", ruta)
                respuesta = conn.getresponse()
                return respuesta.status, respuesta.getheader("Retry-After")
            finally:
                conn.close()

        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()
        primera = []
        trabajo = threading.Thread(target=lambda: primera.append(pedir("/work")), daemon=True)
        trabajo.start()
        try:
            if not ocupado.wait(4):
                raise RuntimeError("La primera operación no ocupó el cupo")
            rechazo = pedir("/work")
            salud = pedir("/health")
        finally:
            liberar.set()
            trabajo.join(timeout=11)
            try:
                posterior = pedir("/work")
            finally:
                servidor.shutdown()
        if rechazo != (503, "1") or salud[0] != 200 or primera != [(200, None)] or posterior[0] != 200:
            raise RuntimeError(f"BL-12: valores inesperados: {rechazo}, {salud}, {primera}, {posterior}")
    print("BL-12 control defensivo: cupo=1, exceso HTTP 503 Retry-After=1, /health HTTP 200, "
          "operación posterior HTTP 200", flush=True)


def main():
    api = ZABBIX["api"]
    token = api("user.login", {"username": "Admin", "password": ZABBIX["ADMIN"].read_text().strip()})

    def llamar(metodo, datos):
        return api(metodo, datos, token)

    def crear(objeto, clave, datos, cleanup):
        identificador = llamar(f"{objeto}.create", datos)[clave][0]
        cleanup.callback(llamar, f"{objeto}.delete", [identificador])
        return identificador

    def refrescar():
        subprocess.run(["/usr/sbin/zabbix_server", "-R", "config_cache_reload"], check=True)

    try:
        grupo = llamar("hostgroup.get", {"filter": {"name": ["Banco Litoral KVM"]}})[0]["groupid"]
        qa_nombre = "QA-KVM-" + uuid4().hex[:12]
        with ExitStack() as cleanup, TemporaryDirectory(prefix="banco-bl13-", dir="/var/tmp") as ruta:
            carpeta = Path(ruta)
            cuenta = pwd.getpwnam("debian")
            os.chown(carpeta, cuenta.pw_uid, cuenta.pw_gid)
            carpeta.chmod(0o755)
            for nombre in ("simulador", "registro-senuelo.log"):
                shutil.copy(MATERIAL / nombre, carpeta / nombre)

            interfaz = {"type": 1, "main": 1, "useip": 1, "ip": "127.0.0.1", "dns": "", "port": "10050"}
            host = crear("host", "hostids", {"host": qa_nombre, "groups": [{"groupid": grupo}],
                                            "interfaces": [interfaz]}, cleanup)
            interfaz_id = llamar("hostinterface.get", {"hostids": [host]})[0]["interfaceid"]
            marcador = carpeta / ".bl13/marcador"
            clave = f'vfs.file.exists["{marcador}"]'
            item = crear("item", "itemids", {"name": "BL-13 marcador local", "hostid": host,
                         "interfaceid": interfaz_id, "key_": clave, "type": 0, "value_type": 3,
                         "delay": "3s", "history": "1d", "trends": "0"}, cleanup)
            trigger = crear("trigger", "triggerids", {"description": "BL-13 indicador local " + qa_nombre,
                             "expression": f"last(/{qa_nombre}/{clave})=1", "priority": 1}, cleanup)
            refrescar()

            def muestra(valor):
                historia = llamar("history.get", {"history": 3, "itemids": [item], "sortfield": "clock",
                                                  "sortorder": "DESC", "limit": 1})
                return historia and historia[0]["value"] == valor

            def problema():
                eventos = llamar("event.get", {"objectids": [trigger], "source": 0, "object": 0,
                                               "value": 1, "limit": 1, "output": ["eventid", "r_eventid"]})
                return eventos and eventos[0]["r_eventid"] == "0" and eventos[0]["eventid"]

            esperar(lambda: muestra("0"), "marcador ausente inicialmente")
            subprocess.run(["systemd-run", "--quiet", "--wait", "--pipe", "--collect",
                            "--property=User=debian", "--property=PrivateNetwork=yes",
                            "--property=NoNewPrivileges=yes", "--property=RuntimeMaxSec=15",
                            f"--property=WorkingDirectory={carpeta}", str(carpeta / "simulador")],
                           check=True, timeout=20)
            try:
                original = huella(carpeta / "registro-senuelo.log")
                if original != huella(carpeta / ".bl13/registro-senuelo.log"):
                    raise RuntimeError("BL-13: la copia local no coincide con el señuelo")
                esperar(lambda: muestra("1"), "detección real del marcador por el agente")
                evento = esperar(problema, "apertura del problema BL-13")
            finally:
                marcador.unlink(missing_ok=True)
            esperar(lambda: muestra("0"), "el agente detecta que se retiró el marcador")

            def recuperacion():
                fila = llamar("event.get", {"eventids": [evento], "output": ["r_eventid"]})[0]
                return fila["r_eventid"] if fila["r_eventid"] != "0" else None

            recuperado = esperar(recuperacion, "recuperación del problema BL-13")
            print(f"BL-13 SHA-256 ejecutable={huella(carpeta / 'simulador')}", flush=True)
            print(f"BL-13 SHA-256 señuelo y copia={original}", flush=True)
            print(f"BL-13 agente 0→1→0; evento {evento}; recuperación {recuperado}", flush=True)
            prueba_limite()
            clave = "banco.qa.bl12.limite"
            item = crear("item", "itemids", {"name": "BL-12 rechazo controlado", "hostid": host,
                         "key_": clave, "type": 2, "value_type": 3, "delay": "0",
                         "trapper_hosts": "127.0.0.1", "history": "1d", "trends": "0"}, cleanup)
            trigger = crear("trigger", "triggerids", {"description": "BL-12 cupo ocupado " + qa_nombre,
                             "expression": f"last(/{qa_nombre}/{clave})=1", "priority": 1}, cleanup)
            refrescar()

            def enviar(valor):
                fila = llamar("history.push", [{"itemid": item, "value": valor}])["data"][0]
                return "error" not in fila

            esperar(lambda: enviar(0), "aceptación del ítem BL-12")
            esperar(lambda: muestra("0"), "estado inicial BL-12")
            if not enviar(1):
                raise RuntimeError("Zabbix no aceptó el rechazo observado")
            try:
                evento = esperar(problema, "apertura BL-12 con la muestra de rechazo")
            finally:
                if not enviar(0):
                    raise RuntimeError("Zabbix no aceptó la muestra de recuperación")
            recuperado = esperar(recuperacion, "recuperación del problema BL-12")
            print(f"BL-12 resultado del control en Zabbix; evento {evento}; recuperación {recuperado}", flush=True)
    finally:
        llamar("user.logout", [])
    print("Pruebas defensivas completadas y objetos temporales retirados de Zabbix", flush=True)


if __name__ == "__main__":
    main()

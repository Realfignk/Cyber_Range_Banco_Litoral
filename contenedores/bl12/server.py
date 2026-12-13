#!/usr/bin/env python3
"""Servicio de carga acotada para el caso didáctico BL-12."""

import http.server
import socketserver
import threading
import time

PUERTO = 8088
MEMORIA_POR_SOLICITUD_MB = 20
SEGUNDOS_DE_TRABAJO = 3

_retenciones_activas = []
_lock = threading.Lock()


class Handler(http.server.BaseHTTPRequestHandler):
    def _responder(self, codigo, cuerpo):
        self.send_response(codigo)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(cuerpo.encode("utf-8"))

    def do_GET(self):
        if self.path == "/salud":
            self._responder(200, "ok\n")
            return

        if self.path == "/work":
            # BL-12 intencional: sin límite de concurrencia ni de memoria total.
            bloque = bytearray(MEMORIA_POR_SOLICITUD_MB * 1024 * 1024)
            with _lock:
                _retenciones_activas.append(bloque)
                en_vuelo = len(_retenciones_activas)

            time.sleep(SEGUNDOS_DE_TRABAJO)

            with _lock:
                _retenciones_activas.remove(bloque)

            self._responder(
                200,
                f"procesado (hubo {en_vuelo} solicitudes en vuelo "
                f"simultáneamente)\n",
            )
            return

        self._responder(404, "no encontrado\n")

    def log_message(self, fmt, *args):
        # Evita llenar la consola durante la prueba de laboratorio.
        pass


class ServidorSinLimite(socketserver.ThreadingMixIn, http.server.HTTPServer):
    # ThreadingMixIn no limita la cantidad de hilos concurrentes.
    daemon_threads = True


if __name__ == "__main__":
    servidor = ServidorSinLimite(("0.0.0.0", PUERTO), Handler)
    print(f"BL-12 escuchando en {PUERTO} (sin límite de concurrencia)", flush=True)
    servidor.serve_forever()

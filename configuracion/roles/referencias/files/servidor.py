#!/usr/bin/env python3
"""Sirve el registro fijo de BL-15 mediante TCP en texto plano."""

import argparse
import socketserver

from protocolo import MAX_LINEA, PUERTO, RESPUESTA, SOLICITUD, TIEMPO_ESPERA, ipv4_del_ejercicio


class Consulta(socketserver.StreamRequestHandler):
    timeout = TIEMPO_ESPERA

    def handle(self):
        try:
            if self.rfile.readline(MAX_LINEA) == SOLICITUD:
                self.wfile.write(RESPUESTA)
        except OSError:
            # Una conexión incompleta no debe detener las siguientes consultas.
            return


class ServidorBL15(socketserver.TCPServer):
    allow_reuse_address = True

    def __init__(self, ip_local, ip_cliente):
        self.ip_cliente = ip_cliente
        super().__init__((ip_local, PUERTO), Consulta)

    def verify_request(self, request, client_address):
        return client_address[0] == self.ip_cliente


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--escuchar", required=True, type=ipv4_del_ejercicio)
    parser.add_argument("--cliente", required=True, type=ipv4_del_ejercicio)
    args = parser.parse_args()
    if args.escuchar == args.cliente:
        parser.error("Usa direcciones distintas para servidor y cliente.")

    try:
        with ServidorBL15(args.escuchar, args.cliente) as servidor:
            print(f"BL-15 escucha en {args.escuchar}:{PUERTO}; cliente {args.cliente}", flush=True)
            servidor.serve_forever()
    except KeyboardInterrupt:
        return
    except OSError as error:
        parser.exit(1, f"Error del servidor BL-15: {error}\n")


if __name__ == "__main__":
    main()

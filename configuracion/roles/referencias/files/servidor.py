#!/usr/bin/env python3

import argparse
import socketserver
from argparse import ArgumentTypeError
from ipaddress import IPv4Address, IPv4Network

PUERTO = 15015
TIEMPO_ESPERA = 5
MAX_LINEA = 256
SOLICITUD = b"CONSULTAR CUENTA MENDOZA\n"
RESPUESTA = b"referencia_cliente=cuenta-mendoza;titular=CARLOS_MENDOZA;cuenta=012180001948273654;saldo=48500.00MXN;nip_temp=8492;clasificacion=ALTAMENTE_SENSIBLE;cifrado_requerido=Si\n"

REDES_PRIVADAS = tuple(
    IPv4Network(red) for red in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)
VMNET8 = IPv4Network("192.168.20.0/24")


def ipv4_del_ejercicio(valor):
    try:
        ip = IPv4Address(valor)
    except ValueError as error:
        raise ArgumentTypeError("Indica una dirección IPv4 literal.") from error
    if ip in VMNET8 or not any(ip in red for red in REDES_PRIVADAS):
        raise ArgumentTypeError("Usa una IPv4 privada fuera de vmnet8 (192.168.20.0/24).")
    return str(ip)

class Consulta(socketserver.StreamRequestHandler):
    timeout = TIEMPO_ESPERA

    def handle(self):
        try:
            if self.rfile.readline(MAX_LINEA) == SOLICITUD:
                self.wfile.write(RESPUESTA)
        except OSError:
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
            print(f"El servicio escucha en {args.escuchar}:{PUERTO}; cliente {args.cliente}", flush=True)
            servidor.serve_forever()
    except KeyboardInterrupt:
        return
    except OSError as error:
        parser.exit(1, f"Error del servidor: {error}\n")

if __name__ == "__main__":
    main()

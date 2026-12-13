#!/usr/bin/env python3
"""Consulta el registro fijo de BL-15 mediante TCP en texto plano."""

import argparse
import socket

from protocolo import MAX_LINEA, PUERTO, RESPUESTA, SOLICITUD, TIEMPO_ESPERA, ipv4_del_ejercicio


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origen", required=True, type=ipv4_del_ejercicio)
    parser.add_argument("--servidor", required=True, type=ipv4_del_ejercicio)
    args = parser.parse_args()
    if args.origen == args.servidor:
        parser.error("Usa direcciones distintas para servidor y cliente.")

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as conexion:
            conexion.settimeout(TIEMPO_ESPERA)
            conexion.bind((args.origen, 0))
            conexion.connect((args.servidor, PUERTO))
            conexion.sendall(SOLICITUD)
            with conexion.makefile("rb") as entrada:
                respuesta = entrada.readline(MAX_LINEA)
    except OSError as error:
        parser.exit(1, f"Error de conexión BL-15: {error}\n")

    if respuesta != RESPUESTA:
        parser.exit(1, "El servidor no devolvió el registro ficticio esperado.\n")
    print(respuesta.decode("ascii"), end="")


if __name__ == "__main__":
    main()

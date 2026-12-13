"""Protocolo de BL-15 para un solo registro ficticio."""

from argparse import ArgumentTypeError
from ipaddress import IPv4Address, IPv4Network

PUERTO = 15015
TIEMPO_ESPERA = 5
MAX_LINEA = 128
SOLICITUD = b"CONSULTAR BL-DEMO-015\n"
RESPUESTA = b"referencia_cliente=BL-DEMO-015;clasificacion=SENSIBLE_EJERCICIO\n"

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

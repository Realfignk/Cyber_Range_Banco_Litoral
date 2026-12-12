"""Valida el inventario y, opcionalmente, la configuración VMware local."""

import argparse
import ipaddress
from pathlib import Path
import re

import yaml


INVENTARIO = Path(__file__).resolve().parents[1] / "configuracion" / "inventories" / "hosts.yml"


def validar_inventario():
    inventario = yaml.safe_load(INVENTARIO.read_text())["all"]
    redes = inventario["vars"]["banco_redes"]
    subredes = {nombre: ipaddress.IPv4Network(datos["subred"]) for nombre, datos in redes.items()}
    vmnets = [datos["vmnet"] for datos in redes.values()]
    if len(redes) != 2 or len(set(vmnets)) != 2 or any(
        not re.fullmatch(r"vmnet(?:[1-9]|1[0-9])", vmnet) or vmnet in ("vmnet8", "vmnet9")
        for vmnet in vmnets
    ):
        raise ValueError("Selecciona dos vmnet exclusivos del clon, distintos de vmnet8 y vmnet9.")
    operacion, utilidades = subredes.values()
    if operacion.overlaps(utilidades):
        raise ValueError("Las subredes del clon se solapan.")
    for anterior in ("192.168.20.0/24", "192.168.151.0/24"):
        if any(subred.overlaps(ipaddress.IPv4Network(anterior)) for subred in subredes.values()):
            raise ValueError(f"Una subred del clon se solapa con la plataforma actual en {anterior}.")

    usadas = set()
    for grupo in inventario["children"].values():
        for nombre, nodo in grupo["hosts"].items():
            ip = ipaddress.IPv4Address(nodo["ansible_host"])
            subred = subredes[nodo["segmento"]]
            if ip not in subred or ip in usadas or ip in (subred.network_address, subred.broadcast_address):
                raise ValueError(f"{nombre} tiene una IPv4 repetida o fuera de su segmento: {ip}")
            usadas.add(ip)
    print(f"Inventario válido: {len(usadas)} VM en {len(redes)} segmentos.")
    return redes, subredes


def validar_vmware(archivo, redes, subredes):
    ajustes = {}
    for linea in archivo.read_text().splitlines():
        partes = linea.split(maxsplit=2)
        if len(partes) == 3 and partes[0] == "answer":
            ajustes[partes[1]] = partes[2].strip()
    for nombre, datos in redes.items():
        vmnet = datos["vmnet"]
        prefijo = f"VNET_{vmnet.removeprefix('vmnet')}_"
        subred = subredes[nombre]
        if (ajustes.get(prefijo + "VIRTUAL_ADAPTER") != "yes"
            or ajustes.get(prefijo + "NAT", "no") != "no"
            or ajustes.get(prefijo + "HOSTONLY_SUBNET") != str(subred.network_address)
            or ajustes.get(prefijo + "HOSTONLY_NETMASK") != str(subred.netmask)):
            raise ValueError(f"{vmnet} debe ser solo-anfitrión, sin NAT, en {subred}.")
        print(f"{vmnet} coincide con {subred} y no declara NAT.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vmware", type=Path, help="archivo de redes del anfitrión VMware")
    args = parser.parse_args()
    try:
        redes, subredes = validar_inventario()
        if args.vmware:
            validar_vmware(args.vmware, redes, subredes)
    except (ValueError, KeyError, OSError, yaml.YAMLError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()

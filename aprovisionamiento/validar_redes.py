"""Genera y valida las redes privadas de libvirt de Banco Litoral."""

import argparse
import ipaddress
from itertools import combinations
from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree as ET

import yaml


INVENTARIO = Path(__file__).resolve().parents[1] / "configuracion" / "inventories" / "hosts.yml"
SEGMENTOS = ("operacion", "utilidades")


def validar_inventario(archivo=INVENTARIO, segmentos=SEGMENTOS, redes_reservadas=()):
    inventario = yaml.safe_load(archivo.read_text())["all"]
    redes = inventario["vars"]["banco_redes"]
    if set(redes) != set(segmentos):
        raise ValueError(f"El inventario debe definir estos segmentos: {', '.join(segmentos)}.")
    subredes = {nombre: ipaddress.IPv4Network(datos["subred"]) for nombre, datos in redes.items()}
    for campo, patron in (("red_libvirt", r"banco-litoral-[a-z0-9-]+"), ("puente", r"virbr-[a-z0-9-]{1,9}")):
        valores = {red[campo] for red in redes.values()}
        if len(valores) != len(redes) or any(not re.fullmatch(patron, valor) for valor in valores):
            raise ValueError(f"Define valores de {campo} distintos y propios del clon.")
    if any(a.overlaps(b) for a, b in combinations(subredes.values(), 2)):
        raise ValueError("Las subredes del clon se solapan.")
    for anterior in ("192.168.20.0/24", "192.168.151.0/24", *redes_reservadas):
        if any(subred.overlaps(ipaddress.IPv4Network(anterior)) for subred in subredes.values()):
            raise ValueError(f"Una subred del clon se solapa con la plataforma actual en {anterior}.")

    usadas = {red.network_address + 1 for red in subredes.values()}
    cantidad = 0
    for nombre_grupo in ("linux", "windows"):
        grupo = inventario["children"].get(nombre_grupo, {})
        for nombre, nodo in grupo.get("hosts", {}).items():
            ip = ipaddress.IPv4Address(nodo["ansible_host"])
            subred = subredes[nodo["segmento"]]
            if ip not in subred or ip in usadas or ip in (subred.network_address, subred.broadcast_address):
                raise ValueError(f"{nombre} tiene una IPv4 reservada, repetida o fuera de su segmento: {ip}")
            usadas.add(ip)
            cantidad += 1
    return redes, subredes, cantidad


def xml_de_red(datos, subred):
    red = ET.Element("network")
    ET.SubElement(red, "name").text = datos["red_libvirt"]
    ET.SubElement(red, "bridge", name=datos["puente"])
    ET.SubElement(red, "dns", enable="no")
    ET.SubElement(red, "ip", address=str(subred.network_address + 1), netmask=str(subred.netmask))
    ET.indent(red, space="  ")
    return ET.tostring(red, encoding="unicode")


def validar_xml(xml, datos, subred):
    red = ET.fromstring(xml)
    nombre = datos["red_libvirt"]
    if (
        red.tag != "network"
        or red.findtext("name") != nombre
        or red.find("./bridge[@name='%s']" % datos["puente"]) is None
        or red.find("./dns[@enable='no']") is None
        or red.get("ipv6", "no") != "no"
        or any(red.find(ruta) is not None for ruta in ("forward", "route", ".//dhcp"))
    ):
        raise ValueError(f"{nombre} debe usar su puente aislado, sin reenvío, DNS, DHCP ni rutas.")
    direcciones = red.findall("ip")
    if len(direcciones) != 1:
        raise ValueError(f"{nombre} debe tener una única IPv4 en el puente.")
    ip = direcciones[0]
    prefijo = ip.get("netmask") or ip.get("prefix")
    direccion = ipaddress.IPv4Interface(f"{ip.get('address')}/{prefijo}")
    if direccion.network != subred or direccion.ip != subred.network_address + 1:
        raise ValueError(f"{nombre} debe usar {subred.network_address + 1}/{subred.prefixlen}.")


def validar_libvirt(redes, subredes):
    virsh = ["virsh", "--connect", "qemu:///system"]
    activas = set(subprocess.check_output([*virsh, "net-list", "--name"], text=True).splitlines())
    for segmento, datos in redes.items():
        nombre = datos["red_libvirt"]
        if nombre not in activas:
            raise ValueError(f"{nombre} aún no está activa. Prepara las redes del clon primero.")
        xml = subprocess.check_output([*virsh, "net-dumpxml", nombre], text=True)
        validar_xml(xml, datos, subredes[segmento])
        print(f"{nombre}: {subredes[segmento]}, aislada según libvirt.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluacion", action="store_true", help="usa el inventario de la instancia separada")
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument("--xml", choices=(*SEGMENTOS, "evaluacion"), help="genera la definición de una red")
    modo.add_argument("--libvirt", action="store_true", help="comprueba las redes activas del clon")
    args = parser.parse_args()
    try:
        if args.evaluacion:
            _, reservadas, _ = validar_inventario()
            redes, subredes, cantidad = validar_inventario(INVENTARIO.with_name("evaluacion.yml"),
                                                            ("evaluacion",), reservadas.values())
        else:
            redes, subredes, cantidad = validar_inventario()
        if args.xml:
            if args.xml not in redes:
                raise ValueError(f"El segmento {args.xml} no corresponde al inventario seleccionado.")
            print(xml_de_red(redes[args.xml], subredes[args.xml]))
        else:
            print(f"Inventario válido: {cantidad} VM en {len(redes)} segmentos.")
            if args.libvirt:
                validar_libvirt(redes, subredes)
    except (ValueError, KeyError, OSError, ET.ParseError, subprocess.SubprocessError, yaml.YAMLError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()

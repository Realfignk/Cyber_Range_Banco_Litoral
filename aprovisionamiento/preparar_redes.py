#!/usr/bin/env python3
"""Crea o activa las redes aisladas de libvirt definidas en el inventario."""

from pathlib import Path
import subprocess
import sys

from validar_redes import (
    INVENTARIO,
    SEGMENTOS,
    validar_inventario,
    validar_xml,
    xml_de_red,
)


RAIZ = Path(__file__).resolve().parents[1]
DIRECTORIO_XML = RAIZ / "artefactos" / "redes"
VIRSH = ["virsh", "--connect", "qemu:///system"]


def ejecutar(*args, input_text=None, check=True):
    return subprocess.run(
        [*VIRSH, *args],
        input=input_text,
        text=True,
        check=check,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def red_definida(nombre):
    return ejecutar("net-info", nombre, check=False).returncode == 0


def red_activa(nombre):
    salida = ejecutar("net-list", "--name").stdout.splitlines()
    return nombre in salida


def asegurar_red(nombre, datos, subred):
    DIRECTORIO_XML.mkdir(parents=True, exist_ok=True)
    archivo_xml = DIRECTORIO_XML / f"{nombre.removeprefix('banco-litoral-')}.xml"
    contenido_xml = xml_de_red(datos, subred)

    if red_definida(nombre):
        xml_actual = ejecutar("net-dumpxml", nombre).stdout
        validar_xml(xml_actual, datos, subred)
        print(f"Configuración existente válida: {nombre}")
    else:
        archivo_xml.write_text(contenido_xml + "\n", encoding="utf-8")
        ejecutar("net-define", str(archivo_xml))
        print(f"Red aislada definida: {nombre}")

    ejecutar("net-autostart", nombre)
    if not red_activa(nombre):
        ejecutar("net-start", nombre)
        print(f"Red iniciada: {nombre}")

    xml_final = ejecutar("net-dumpxml", nombre).stdout
    validar_xml(xml_final, datos, subred)


def main():
    try:
        redes, subredes, _ = validar_inventario(INVENTARIO, SEGMENTOS)
        for segmento, datos in redes.items():
            asegurar_red(datos["red_libvirt"], datos, subredes[segmento])
        print("Las redes del laboratorio están definidas, activas y aisladas.")
    except (OSError, KeyError, ValueError, subprocess.SubprocessError) as error:
        if isinstance(error, subprocess.CalledProcessError):
            detalle = error.stderr.strip() or error.stdout.strip() or str(error)
            print(f"Error de libvirt: {detalle}", file=sys.stderr)
        else:
            print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

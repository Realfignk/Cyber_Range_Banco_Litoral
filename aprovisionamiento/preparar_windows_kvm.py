"""Prepara el disco vacío, los medios privados y el dominio de Windows KVM."""

import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import secrets
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import yaml


ROOT = Path(__file__).resolve().parents[1]
PLANTILLAS = ROOT / "aprovisionamiento/windows"
DOMINIO = "banco-litoral-iac-bsr-windows01"
WINDOWS_SHA256 = "7b052573ba7894c9924e3e87ba732ccd354d18cb75a883efa9b900ea125bfd51"
VIRTIO_SHA256 = "303f7ae40dad495d6ae474fdc571df58958a4dbc5c37a522d80f9a203867949d"


def ejecutar(*args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True)


def sha256(ruta):
    with ruta.open("rb") as contenido:
        return hashlib.file_digest(contenido, "sha256").hexdigest()


def crear_certificados(work, dns, direccion, clave_pfx):
    if not (work / "ca.crt").is_file():
        ejecutar("openssl", "req", "-x509", "-newkey", "rsa:3072", "-noenc", "-sha256", "-days", "1825",
                 "-subj", "/CN=Banco Litoral Windows KVM CA", "-keyout", "ca.key", "-out", "ca.crt",
                 "-addext", "basicConstraints=critical,CA:TRUE",
                 "-addext", "keyUsage=critical,keyCertSign,cRLSign", cwd=work)
    ejecutar("openssl", "req", "-new", "-newkey", "rsa:3072", "-noenc", "-sha256", "-subj", f"/CN={dns}",
             "-keyout", "winrm.key", "-out", "winrm.csr", cwd=work)
    (work / "winrm.ext").write_text(
        "basicConstraints=critical,CA:FALSE\n"
        "keyUsage=critical,digitalSignature,keyEncipherment\n"
        "extendedKeyUsage=serverAuth\n"
        f"subjectAltName=DNS:{dns},DNS:bsr-windows01,IP:{direccion}\n"
    )
    ejecutar("openssl", "x509", "-req", "-in", "winrm.csr", "-CA", "ca.crt", "-CAkey", "ca.key",
             "-CAcreateserial", "-out", "winrm.crt", "-days", "365", "-sha256",
             "-extfile", "winrm.ext", cwd=work)
    ejecutar("openssl", "verify", "-CAfile", "ca.crt", "-purpose", "sslserver", "-verify_ip", str(direccion),
             "winrm.crt", cwd=work)
    ejecutar("openssl", "x509", "-in", "ca.crt", "-outform", "DER", "-out", "medio/ca.cer", cwd=work)
    (work / "pfx-pass").write_text(clave_pfx)
    ejecutar("openssl", "pkcs12", "-export", "-out", "medio/winrm.pfx", "-inkey", "winrm.key",
             "-in", "winrm.crt", "-certfile", "ca.crt", "-passout", "file:pfx-pass", cwd=work)


def crear_dominio(instalacion, destino, nodo, red):
    def hijo(padre, etiqueta, texto=None, **atributos):
        elem = ET.SubElement(padre, etiqueta, atributos)
        elem.text = texto
        return elem

    dom = ET.Element("domain", {"type": "kvm"})
    hijo(dom, "name", DOMINIO)
    hijo(dom, "memory", str(nodo["memoria_mib"]), unit="MiB")
    hijo(dom, "vcpu", str(nodo["cpu"]))
    sistema = hijo(dom, "os")
    hijo(sistema, "type", "hvm", arch="x86_64", machine="q35")
    caracteristicas = hijo(dom, "features")
    hijo(caracteristicas, "acpi")
    hijo(caracteristicas, "apic")
    hijo(dom, "cpu", mode="host-passthrough")
    hijo(dom, "clock", offset="utc")
    dispositivos = hijo(dom, "devices")
    for tipo, ruta, dev, orden in (
        ("disk", destino / "windows.qcow2", "sda", "2"),
        ("cdrom", instalacion, "sdb", "1"),
        ("cdrom", destino / "respuesta-winrm.iso", "sdc", None),
    ):
        disco = hijo(dispositivos, "disk", type="file", device=tipo)
        hijo(disco, "driver", name="qemu", type="qcow2" if tipo == "disk" else "raw")
        hijo(disco, "source", file=str(ruta))
        hijo(disco, "target", dev=dev, bus="sata")
        if tipo == "cdrom":
            hijo(disco, "readonly")
        if orden:
            hijo(disco, "boot", order=orden)
    hijo(dispositivos, "controller", type="sata", index="0")
    interfaz = hijo(dispositivos, "interface", type="network")
    hijo(interfaz, "source", network=red["red_libvirt"])
    hijo(interfaz, "mac", address=nodo["mac_libvirt"])
    hijo(interfaz, "model", type="virtio")
    canal = hijo(dispositivos, "channel", type="unix")
    hijo(canal, "target", type="virtio", name="org.qemu.guest_agent.0")
    hijo(dispositivos, "graphics", type="vnc", port="-1", autoport="yes", listen="127.0.0.1")
    hijo(hijo(dispositivos, "video"), "model", type="vga")
    hijo(dispositivos, "input", type="tablet", bus="usb")
    ET.indent(dom)
    return ET.tostring(dom, encoding="unicode")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("windows", type=Path)
    parser.add_argument("virtio", type=Path)
    parser.add_argument("--destino", type=Path, default=ROOT / "artefactos/windows/bsr-windows01")
    args = parser.parse_args()
    windows, virtio = args.windows.resolve(), args.virtio.resolve()
    destino = args.destino.resolve()
    if destino.exists():
        parser.error("El directorio de salida ya existe. Conserva el disco anterior y elige otro directorio.")
    if sha256(windows) != WINDOWS_SHA256 or sha256(virtio) != VIRTIO_SHA256:
        parser.error("Los medios no coinciden con las huellas verificadas de Windows y VirtIO.")
    inventario = yaml.safe_load((ROOT / "configuracion/inventories/hosts.yml").read_text())["all"]
    nodo = inventario["children"]["windows"]["hosts"]["bsr-windows01"]
    red = inventario["vars"]["banco_redes"][nodo["segmento"]]
    subred = ipaddress.IPv4Network(red["subred"])
    direccion = ipaddress.IPv4Address(nodo["ansible_host"])
    controlador = ipaddress.IPv4Address(nodo["banco_winrm_controlador"])
    if direccion not in subred or controlador != subred.network_address + 1 or direccion == controlador:
        parser.error("Revisa las IPv4 del servidor y del anfitrión en la red de Operación.")
    dns = "bsr-windows01." + inventario["vars"]["banco_dominio_ad"]
    clave = "Az9!" + secrets.token_urlsafe(30)
    clave_pfx = secrets.token_urlsafe(30)
    destino.mkdir(parents=True, mode=0o755)
    os.umask(0o077)
    with TemporaryDirectory(dir=destino) as temporal:
        work = Path(temporal)
        medio = work / "medio"
        medio.mkdir()
        ejecutar("7z", "x", "-bso0", "-bsp0", f"-o{medio}", str(virtio),
                 "NetKVM/2k25/amd64/*", "vioserial/2k25/amd64/*", "guest-agent/qemu-ga-x86_64.msi")
        (medio / "Bootstrap.ps1").write_bytes((PLANTILLAS / "Bootstrap.ps1").read_bytes())
        (medio / "Autounattend.xml").write_text((PLANTILLAS / "Autounattend.xml.in").read_text().replace("@CLAVE@", clave))
        (medio / "winrm.json").write_text(json.dumps({
            "ip": str(direccion), "prefijo": subred.prefixlen, "controlador": str(controlador),
            "mac": nodo["mac_libvirt"].replace(":", ""), "dns": dns,
            "administrador": clave, "pfx": clave_pfx,
        }))
        crear_certificados(work, dns, direccion, clave_pfx)
        ejecutar("genisoimage", "-quiet", "-J", "-R", "-V", "BSRWIN", "-o", str(destino / "respuesta-winrm.iso"), str(medio))
        for archivo in ("ca.key", "ca.crt", "winrm.crt"):
            (work / archivo).replace(destino / archivo)
    (destino / "winrm.vars.yml").write_text(yaml.safe_dump({
        "ansible_user": "BSR-WINDOWS01\\Administrator",
        "ansible_password": clave,
        "ansible_winrm_ca_trust_path": str(destino / "ca.crt"),
    }))
    (destino / "dominio.xml").write_text(crear_dominio(windows, destino, nodo, red))
    ejecutar("qemu-img", "create", "-f", "qcow2", str(destino / "windows.qcow2"), "64G")
    # Los dos medios y el disco se abren mediante el hipervisor local.
    (destino / "windows.qcow2").chmod(0o640)
    print(f"Dominio preparado en {destino / 'dominio.xml'}")


if __name__ == "__main__":
    main()

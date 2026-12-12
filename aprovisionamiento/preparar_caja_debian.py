"""Empaqueta una imagen Debian verificada y genera la ISO local del piloto."""

import argparse
import base64
import hashlib
import ipaddress
import json
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory

import yaml


RAIZ = Path(__file__).resolve().parents[1]
TAMANO_GIB = 12
NOMBRE_CAJA = "debian13-libvirt-amd64.box"
NOMBRE_ISO = "piloto-cidata-agente.iso"


def huella(archivo, algoritmo):
    with archivo.open("rb") as contenido:
        return hashlib.file_digest(contenido, algoritmo).hexdigest()


def crear_iso(work, destino, paquete, archivo_inventario, anfitrion):
    inventario = yaml.safe_load(archivo_inventario.read_text())["all"]
    nodo = inventario["children"]["linux"]["hosts"][anfitrion]
    red = ipaddress.IPv4Network(inventario["vars"]["banco_redes"][nodo["segmento"]]["subred"])
    clave = destino / "piloto_ed25519"
    publica = clave.with_suffix(".pub")
    if not clave.exists() and not publica.exists():
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "",
                        "-C", "banco-litoral-piloto", "-f", str(clave)], check=True)
    user_data = {
        "ssh_pwauth": False,
        "disable_root": True,
        "write_files": [{
            "path": "/var/lib/cloud/qemu-guest-agent.deb",
            "permissions": "0600",
            "encoding": "b64",
            "content": base64.b64encode(paquete.read_bytes()).decode("ascii"),
        }],
        "runcmd": [
            ["dpkg", "-i", "/var/lib/cloud/qemu-guest-agent.deb"],
            ["systemctl", "start", "qemu-guest-agent.service"],
        ],
        "users": [{
            "name": "debian",
            "groups": ["sudo"],
            "shell": "/bin/bash",
            "lock_passwd": True,
            "sudo": "ALL=(ALL) NOPASSWD:ALL",
            "ssh_authorized_keys": [publica.read_text().strip()],
        }],
    }
    (work / "user-data").write_text("#cloud-config\n" + yaml.safe_dump(user_data))
    (work / "meta-data").write_text(yaml.safe_dump({
        "instance-id": "banco-litoral-bsrlinux01" if anfitrion == "bsr-linux01" else f"banco-litoral-{anfitrion}",
        "local-hostname": anfitrion,
    }))
    (work / "network-config").write_text(yaml.safe_dump({
        "version": 1,
        "config": [{
            "type": "physical",
            "name": "lan0",
            "mac_address": nodo["mac_libvirt"],
            "subnets": [{"type": "static", "address": nodo["ansible_host"],
                         "netmask": str(red.netmask)}],
        }],
    }))
    subprocess.run(["genisoimage", "-quiet", "-output", str(work / NOMBRE_ISO),
                    "-volid", "CIDATA", "-joliet", "-rock",
                    "user-data", "meta-data", "network-config"], cwd=work, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("imagen", type=Path)
    parser.add_argument("sha512sum", type=Path)
    parser.add_argument("--paquete-agente", type=Path, required=True)
    parser.add_argument("--sha256-agente", required=True)
    parser.add_argument("--solo-iso", action="store_true", help="genera solo la ISO junto a la caja existente")
    parser.add_argument("--destino", type=Path, default=RAIZ / "artefactos" / "cajas")
    parser.add_argument("--inventario", type=Path, default=RAIZ / "configuracion/inventories/hosts.yml")
    parser.add_argument("--nodo", default="bsr-linux01")
    args = parser.parse_args()
    imagen = args.imagen.resolve()
    esperadas = {}
    for linea in args.sha512sum.read_text().splitlines():
        if linea.strip():
            suma, nombre = linea.split(maxsplit=1)
            esperadas[nombre.lstrip("*")] = suma
    if huella(imagen, "sha512") != esperadas.get(imagen.name):
        parser.error("La imagen no coincide con su SHA-512 de referencia.")
    if huella(args.paquete_agente, "sha256") != args.sha256_agente:
        parser.error("El paquete del agente no coincide con su SHA-256 de referencia.")
    for campo, valor in (("Package", "qemu-guest-agent"), ("Architecture", "amd64")):
        if subprocess.check_output(["dpkg-deb", "-f", args.paquete_agente, campo], text=True).strip() != valor:
            parser.error("Usa el paquete qemu-guest-agent de Debian para amd64.")

    destino = args.destino.resolve()
    destino.mkdir(parents=True, exist_ok=True)
    nombres = (NOMBRE_ISO,) if args.solo_iso else (NOMBRE_CAJA, NOMBRE_ISO)
    if any((destino / nombre).exists() for nombre in nombres):
        parser.error("La caja o el medio CIDATA ya existen. Usa un directorio de trabajo nuevo.")

    with TemporaryDirectory(dir=destino) as carpeta:
        work = Path(carpeta)
        if not args.solo_iso:
            disco = work / "box.img"
            subprocess.run(["qemu-img", "convert", "-f", "qcow2", "-O", "qcow2",
                            "-c", str(imagen), str(disco)], check=True)
            subprocess.run(["qemu-img", "resize", str(disco), f"{TAMANO_GIB}G"], check=True)
            subprocess.run(["qemu-img", "check", "-q", str(disco)], check=True)
            (work / "metadata.json").write_text(json.dumps({
                "provider": "libvirt",
                "format": "qcow2",
                "virtual_size": TAMANO_GIB,
            }) + "\n")
            (work / "Vagrantfile").write_text('Vagrant.configure("2") do |config|\nend\n')
            with tarfile.open(work / NOMBRE_CAJA, "w:gz", compresslevel=1) as caja:
                for nombre in ("metadata.json", "Vagrantfile", "box.img"):
                    caja.add(work / nombre, arcname=nombre)
        crear_iso(work, destino, args.paquete_agente, args.inventario, args.nodo)
        for nombre in nombres:
            (work / nombre).replace(destino / nombre)
    for nombre in nombres:
        print(f"{huella(destino / nombre, 'sha256')}  {nombre}")


if __name__ == "__main__":
    main()

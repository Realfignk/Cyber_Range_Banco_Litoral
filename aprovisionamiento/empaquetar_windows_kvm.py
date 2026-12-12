"""Empaqueta la instalación local comprobada de Windows para libvirt."""

import argparse
import hashlib
import json
from pathlib import Path
import os
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from preparar_windows_kvm import DOMINIO, ROOT


VIRSH = ["virsh", "-c", "qemu:///system"]
VAGRANTFILE = '''Vagrant.configure("2") do |config|
  config.vm.guest = :windows
  config.vm.communicator = "winrm"
  config.winrm.transport = :ssl
  config.winrm.port = 5986
  config.winrm.guest_port = 5986
  config.winrm.ssl_peer_verification = true
  config.vm.provider "libvirt" do |libvirt|
    libvirt.machine_type = "q35"
    libvirt.disk_bus = "sata"
    libvirt.disk_device = "sda"
    libvirt.qemu_use_agent = true
    libvirt.mgmt_attach = false
  end
end
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destino", type=Path, default=ROOT / "artefactos/windows/windows2025-libvirt-local.box")
    args = parser.parse_args()
    archivo = args.destino.resolve()
    if archivo.exists():
        parser.error("Ya existe una caja en ese destino.")
    estado = subprocess.check_output([*VIRSH, "domstate", DOMINIO], text=True, env={**os.environ, "LC_ALL": "C"})
    if estado.strip() != "shut off":
        parser.error("Apaga ordenadamente el candidato Windows antes de copiar su disco.")
    xml = ET.fromstring(subprocess.check_output([*VIRSH, "dumpxml", "--inactive", DOMINIO], text=True))
    disco = xml.find("./devices/disk[@device='disk']/source")
    disco_esperado = ROOT / "artefactos/windows/bsr-windows01/windows.qcow2"
    if disco is None or Path(disco.get("file", "")).resolve() != disco_esperado:
        parser.error("El disco no corresponde al candidato de Windows de este repositorio.")

    archivo.parent.mkdir(parents=True, exist_ok=True)
    os.umask(0o077)
    with TemporaryDirectory(dir=archivo.parent) as temporal:
        work = Path(temporal)
        destino = work / "box.img"
        subprocess.run(["qemu-img", "convert", "-p", "-f", "qcow2", "-O", "qcow2", "-o", "compression_type=zstd", "-c",
                        str(disco_esperado), str(destino)], check=True)
        subprocess.run(["qemu-img", "check", "-q", str(destino)], check=True)
        info = json.loads(subprocess.check_output(["qemu-img", "info", "--output=json", str(destino)]))
        (work / "metadata.json").write_text(json.dumps({
            "provider": "libvirt", "format": "qcow2", "virtual_size": info["virtual-size"] // (1024**3),
        }) + "\n")
        (work / "Vagrantfile").write_text(VAGRANTFILE)
        caja_temporal = work / archivo.name
        with tarfile.open(caja_temporal, "w") as caja:
            for nombre in ("metadata.json", "Vagrantfile", "box.img"):
                caja.add(work / nombre, arcname=nombre)
        caja_temporal.replace(archivo)
    with archivo.open("rb") as contenido:
        suma = hashlib.file_digest(contenido, "sha256").hexdigest()
    archivo.with_suffix(".box.sha256").write_text(f"{suma}  {archivo.name}\n")
    print(f"Caja local privada: {archivo}")


if __name__ == "__main__":
    main()

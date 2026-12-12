"""Genera la CA local y el certificado HTTPS del piloto sin acceso a Internet."""

import argparse
import ipaddress
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import yaml


ROOT = Path(__file__).resolve().parents[1]


def openssl(*args, cwd=None):
    subprocess.run(["openssl", *args], cwd=cwd, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventario", type=Path, default=ROOT / "configuracion/inventories/hosts.yml")
    parser.add_argument("--nodo", default="bsr-linux01")
    parser.add_argument("--destino", type=Path, default=ROOT / "artefactos/banksec-tls")
    args = parser.parse_args()
    destino = args.destino.resolve()
    inventario = yaml.safe_load(args.inventario.read_text())["all"]
    direccion = ipaddress.IPv4Address(inventario["children"]["linux"]["hosts"][args.nodo]["ansible_host"])
    nombre = args.nodo + "." + inventario["vars"]["banco_dominio_ad"]
    if not all(caracter.isascii() and (caracter.isalnum() or caracter in ".-") for caracter in nombre):
        raise SystemExit("El nombre DNS del inventario no es válido.")

    destino.mkdir(parents=True, exist_ok=True, mode=0o700)
    archivos = ("ca.key", "ca.crt", "server.key", "server.crt")
    existentes = [(destino / archivo).exists() for archivo in archivos]
    if any(existentes) and not all(existentes):
        raise SystemExit("La PKI local está incompleta. Recupera sus archivos antes de continuar.")
    if not any(existentes):
        nombre_ca = "Banco Litoral KVM CA" if args.nodo == "bsr-linux01" else f"Banco Litoral CA {args.nodo}"
        with TemporaryDirectory(dir=destino) as temporal:
            work = Path(temporal)
            openssl("req", "-x509", "-newkey", "rsa:3072", "-noenc", "-sha256", "-days", "1825",
                    "-subj", f"/CN={nombre_ca}", "-keyout", "ca.key", "-out", "ca.crt",
                    "-addext", "basicConstraints=critical,CA:TRUE",
                    "-addext", "keyUsage=critical,keyCertSign,cRLSign", cwd=work)
            openssl("req", "-new", "-newkey", "rsa:3072", "-noenc", "-sha256", "-subj", f"/CN={nombre}",
                    "-keyout", "server.key", "-out", "server.csr", cwd=work)
            (work / "server.ext").write_text(
                "basicConstraints=critical,CA:FALSE\n"
                "keyUsage=critical,digitalSignature,keyEncipherment\n"
                "extendedKeyUsage=serverAuth\n"
                f"subjectAltName=DNS:{nombre},IP:{direccion}\n"
            )
            openssl("x509", "-req", "-in", "server.csr", "-CA", "ca.crt", "-CAkey", "ca.key",
                    "-CAcreateserial", "-out", "server.crt", "-days", "365", "-sha256",
                    "-extfile", "server.ext", cwd=work)
            for archivo in archivos:
                (work / archivo).replace(destino / archivo)

    for verificacion, valor in (("-verify_hostname", nombre), ("-verify_ip", str(direccion))):
        openssl("verify", "-purpose", "sslserver", "-CAfile", "ca.crt", verificacion, valor,
                "server.crt", cwd=destino)


if __name__ == "__main__":
    main()

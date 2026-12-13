"""Imprime los IDs de configuración de las imágenes del lote offline."""

import argparse
import hashlib
import json
import tarfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo")
    perfil = parser.add_mutually_exclusive_group()
    perfil.add_argument("--portal", action="store_true")
    perfil.add_argument("--utilidades", action="store_true")
    args = parser.parse_args()
    imagenes = {}
    with tarfile.open(args.archivo) as lote:
        manifest = json.load(lote.extractfile("manifest.json"))
        for entrada in manifest:
            config = lote.extractfile(entrada["Config"]).read()
            identidad = "sha256:" + hashlib.sha256(config).hexdigest()
            for etiqueta in entrada.get("RepoTags") or []:
                if etiqueta in imagenes:
                    parser.error(f"La etiqueta {etiqueta} aparece más de una vez.")
                imagenes[etiqueta] = identidad
    if args.utilidades:
        esperadas = {"banksec-ftp:1.0", "banksec-portal:1.0", "banksec-tls:1.0"}
    else:
        app = "banksec-portal" if args.portal else "banksec-base"
        esperadas = {f"banco-litoral/{app}:1", "mariadb:11.8", "nginx:stable-alpine"}
    if imagenes.keys() != esperadas:
        parser.error("Las etiquetas del lote no coinciden con las del perfil indicado.")
    print(json.dumps(imagenes, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

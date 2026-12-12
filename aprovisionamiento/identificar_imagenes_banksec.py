"""Imprime los IDs de configuración de las imágenes del lote BankSec."""

import argparse
import hashlib
import json
import tarfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo")
    parser.add_argument("--portal", action="store_true")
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
    app = "banksec-portal" if args.portal else "banksec-base"
    if imagenes.keys() != {f"banco-litoral/{app}:1", "mariadb:11.8", "nginx:stable-alpine"}:
        parser.error("El lote debe contener las tres imágenes del Compose de BankSec.")
    print(json.dumps(imagenes, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

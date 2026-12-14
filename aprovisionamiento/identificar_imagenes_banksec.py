"""Imprime los IDs de configuración de las imágenes del lote offline."""

import argparse
import hashlib
import json
import posixpath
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
        nombres = set(lote.getnames())
        if "manifest.json" in nombres:
            manifest = json.load(lote.extractfile("manifest.json"))
            for entrada in manifest:
                config = lote.extractfile(entrada["Config"]).read()
                identidad = "sha256:" + hashlib.sha256(config).hexdigest()
                etiquetas = entrada.get("RepoTags") or []
                for etiqueta in etiquetas:
                    if etiqueta in imagenes:
                        parser.error(f"La etiqueta {etiqueta} aparece más de una vez.")
                    imagenes[etiqueta] = identidad
        else:
            indices = [nombre for nombre in nombres if nombre.endswith("/index.json")]
            if len(indices) != 1:
                parser.error("El TAR no contiene un manifiesto Docker ni un índice OCI único.")
            indice = indices[0]
            raiz = posixpath.dirname(indice)
            datos_indice = json.load(lote.extractfile(indice))
            for descriptor in datos_indice.get("manifests", []):
                nombre = descriptor.get("annotations", {}).get("io.containerd.image.name", "")
                etiqueta = nombre.removeprefix("docker.io/library/")
                digest = descriptor["digest"].split(":", 1)[-1]
                ruta = f"{raiz}/blobs/sha256/{digest}"
                manifiesto = json.load(lote.extractfile(ruta))
                identidad = manifiesto["config"]["digest"]
                if not etiqueta:
                    parser.error("Una imagen OCI no tiene nombre de referencia.")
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

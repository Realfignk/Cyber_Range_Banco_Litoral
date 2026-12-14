"""Imprime los IDs de configuración y manifiesto de una imagen en un TAR."""

import argparse
import hashlib
import json
import posixpath
import tarfile


def normalizar_etiqueta(nombre):
    return nombre.removeprefix("docker.io/library/").removeprefix("docker.io/")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo")
    parser.add_argument("etiqueta")
    args = parser.parse_args()
    etiqueta = normalizar_etiqueta(args.etiqueta)
    ids = set()

    with tarfile.open(args.archivo) as lote:
        nombres = set(lote.getnames())
        manifests = [nombre for nombre in nombres if posixpath.basename(nombre) == "manifest.json"]
        if len(manifests) != 1:
            parser.error("El TAR no contiene un manifest.json único.")
        manifest_path = manifests[0]
        raiz = posixpath.dirname(manifest_path)
        root = f"{raiz}/" if raiz else ""
        entries = json.load(lote.extractfile(manifest_path))
        imagenes = [
            entrada for entrada in entries
            if etiqueta in [normalizar_etiqueta(x) for x in (entrada.get("RepoTags") or [])]
        ]
        if len(imagenes) != 1:
            parser.error(f"El TAR no contiene una única imagen etiquetada {args.etiqueta}.")
        config = lote.extractfile(root + imagenes[0]["Config"]).read()
        ids.add("sha256:" + hashlib.sha256(config).hexdigest())

        indices = [nombre for nombre in nombres if posixpath.basename(nombre) == "index.json"]
        if len(indices) > 1:
            parser.error("El TAR contiene más de un index.json.")
        if indices:
            indice_path = indices[0]
            indice_root = posixpath.dirname(indice_path)
            indice = json.load(lote.extractfile(indice_path))
            for descriptor in indice.get("manifests", []):
                nombre = descriptor.get("annotations", {}).get("io.containerd.image.name", "")
                if normalizar_etiqueta(nombre) != etiqueta:
                    continue
                digest = descriptor["digest"]
                algoritmo, valor = digest.split(":", 1)
                if algoritmo != "sha256":
                    parser.error(f"Algoritmo de digest no admitido: {algoritmo}")
                blob = posixpath.join(indice_root, "blobs", algoritmo, valor)
                contenido = lote.extractfile(blob).read()
                if hashlib.sha256(contenido).hexdigest() != valor:
                    parser.error("El digest del manifiesto OCI no coincide con su blob.")
                ids.add(digest)

    print("\n".join(sorted(ids)))


if __name__ == "__main__":
    main()

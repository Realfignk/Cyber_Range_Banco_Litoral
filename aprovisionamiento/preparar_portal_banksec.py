"""Extrae únicamente los archivos revisados del comprimido de BankSec."""

import argparse
import hashlib
from pathlib import Path, PurePosixPath
import tarfile


SHA256_ARCHIVO = "4b6de8cdf52a7773dbda1031c0da60b05d74085dbcbcfd957582e8d8eaea15f8"
MODULOS = {
    "accounts.py", "admin_users.py", "audit.py", "database.py", "db_locks.py",
    "db_retry.py", "movements.py", "security.py",
}
RESTAURADOS = {"app.py", "auth.py", "clients.py"}
ESQUEMA = (
    "db/001_initial_schema.sql",
    "db/migrations/002_create_personal.sql",
    "db/migrations/003_password_reset.sql",
)


def esperado(nombre):
    if nombre in MODULOS:
        return nombre
    if nombre[1:] in RESTAURADOS and nombre.startswith("."):
        return nombre[1:]
    ruta = PurePosixPath(nombre)
    if any(parte.startswith(".") for parte in ruta.parts):
        return None
    if ruta.parts[0] == "templates" and ruta.suffix == ".html":
        return nombre
    if ruta.parts[0] == "static" and ruta.suffix in {".css", ".js", ".svg"}:
        return nombre
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo", type=Path)
    parser.add_argument("destino", type=Path)
    args = parser.parse_args()
    with args.archivo.open("rb") as origen:
        if hashlib.file_digest(origen, "sha256").hexdigest() != SHA256_ARCHIVO:
            parser.error("La huella del archivo no corresponde a la revisión inspeccionada.")
    args.destino.mkdir(parents=True, exist_ok=False)
    codigos = set()
    with tarfile.open(args.archivo) as origen:
        for miembro in origen:
            ruta = PurePosixPath(miembro.name)
            if not miembro.isfile() or '..' in ruta.parts or ruta.parts[:2] != ('banksec', 'app'):
                continue
            nombre = esperado(PurePosixPath(*ruta.parts[2:]).as_posix())
            if nombre is None:
                continue
            if nombre in codigos:
                parser.error(f"Archivo duplicado: {nombre}")
            codigos.add(nombre)
            destino = args.destino / "app" / nombre
            destino.parent.mkdir(parents=True, exist_ok=True)
            contenido = origen.extractfile(miembro).read()
            if nombre == "app.py":
                # Preserva las directivas más estrictas del restablecimiento de contraseña.
                contenido = contenido.replace(
                    b'        response.headers["Cache-Control"] = "no-store"',
                    b'        if not response.cache_control.no_store:\n'
                    b'            response.headers["Cache-Control"] = "no-store"',
                    1,
                )
            destino.write_bytes(contenido)
        if not (MODULOS | RESTAURADOS).issubset(codigos):
            parser.error("La copia carece de uno o más módulos del portal.")
        (args.destino / "init-portal.sql").write_bytes(b"\n".join(
            origen.extractfile(f"banksec/{archivo}").read() for archivo in ESQUEMA
        ))


if __name__ == "__main__":
    main()

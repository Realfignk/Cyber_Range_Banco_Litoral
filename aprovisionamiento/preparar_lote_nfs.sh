#!/bin/sh
# Genera el lote NFS para Debian 13 desde un anfitrión conectado.
set -eu

raiz=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
salida="$raiz/artefactos/nfs-offline"
temporal=$(mktemp -d)
trap 'rm -rf -- "$temporal"' EXIT HUP INT TERM

if [ "$(id -u)" -ne 0 ]; then
    echo 'Ejecuta este preparador con sudo en un anfitrión Debian 13 con acceso a APT.' >&2
    exit 2
fi
if [ "$(dpkg --print-architecture)" != amd64 ] || ! grep -q '^VERSION_CODENAME=trixie$' /etc/os-release; then
    echo 'El lote debe prepararse en un anfitrión Debian 13 (trixie) amd64.' >&2
    exit 2
fi

mkdir -p "$temporal/archives/partial" "$salida"
apt-get update
apt-get --yes --download-only --reinstall --no-install-recommends \
    -o "Dir::Cache::archives=$temporal/archives" \
    -o APT::Get::List-Cleanup=0 install nfs-kernel-server

set -- "$temporal"/archives/*.deb
if [ ! -f "$1" ]; then
    echo 'APT no descargó paquetes .deb para nfs-kernel-server.' >&2
    exit 1
fi
(cd "$temporal/archives" && tar -cf "$salida/nfs-debs.tar" -- *.deb)
(cd "$salida" && sha256sum nfs-debs.tar > SHA256SUMS)
printf 'Lote creado: %s\n' "$salida/nfs-debs.tar"
printf 'Añade nfs-debs.tar a Git LFS y conserva SHA256SUMS en Git.\n'

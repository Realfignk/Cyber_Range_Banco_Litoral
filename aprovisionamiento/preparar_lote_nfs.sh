#!/bin/sh
# Genera el lote NFS para Debian 13 desde un anfitrión conectado.
set -eu

raiz=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
salida="$raiz/artefactos/nfs-offline"
estado_paquetes="$raiz/artefactos/zabbix-offline/security.status"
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
if [ ! -s "$estado_paquetes" ]; then
    echo "Falta $estado_paquetes; prepara la copia de /var/lib/dpkg/status de BSR-SECURITY01 según docs/zabbix-kvm.md." >&2
    exit 2
fi

mkdir -p "$temporal/archives/partial" "$salida"
apt-get update
apt-get --yes --download-only --no-install-recommends -o Debug::NoLocking=1 \
    -o "Dir::State::status=$estado_paquetes" \
    -o "Dir::Cache::archives=$temporal/archives" \
    -o APT::Get::List-Cleanup=0 install nfs-kernel-server

set -- "$temporal"/archives/*.deb
if [ ! -f "$1" ]; then
    echo 'APT no descargó paquetes .deb para nfs-kernel-server.' >&2
    exit 1
fi
(cd "$temporal/archives" && tar -cf "$salida/nfs-debs.tar" -- *.deb)
if ! tar -tf "$salida/nfs-debs.tar" | grep -Eq '^nfs-kernel-server_.*_amd64[.]deb$'; then
    echo 'El lote no contiene el paquete principal nfs-kernel-server para amd64.' >&2
    exit 1
fi
(cd "$temporal/archives" && test "$(find . -maxdepth 1 -name '*.deb' | wc -l)" -gt 1) || {
    echo 'El lote no contiene dependencias; comprueba el estado de paquetes de Security01.' >&2
    exit 1
}
(cd "$salida" && sha256sum nfs-debs.tar > SHA256SUMS)
printf 'Lote creado: %s\n' "$salida/nfs-debs.tar"
printf 'Dependencias resueltas según security.status de BSR-SECURITY01.\n'
printf 'Añade nfs-debs.tar a Git LFS y conserva SHA256SUMS en Git.\n'

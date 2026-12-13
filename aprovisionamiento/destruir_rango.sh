#!/bin/sh
# Destruye las seis VMs Vagrant y sus discos; continúa para informar todos los errores.
set -u
raiz=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
cd "$raiz"
fallos=0

ejecutar() {
    descripcion=$1
    shift
    printf '\n==> %s\n' "$descripcion"
    if "$@"; then
        printf 'OK: %s\n' "$descripcion"
    else
        printf 'FALLO: %s\n' "$descripcion" >&2
        fallos=$((fallos + 1))
    fi
}

ejecutar 'BSR-LINUX01' env BANCO_VAGRANT_PERFIL=base VAGRANT_DEFAULT_PROVIDER=libvirt vagrant destroy -f bsr-linux01
ejecutar 'BSR-WINDOWS01' env BANCO_VAGRANT_PERFIL=windows VAGRANT_DEFAULT_PROVIDER=libvirt vagrant destroy -f bsr-windows01
ejecutar 'BSR-SECURITY01' sh aprovisionamiento/vagrant_debian.sh seguridad destroy
ejecutar 'BSR-UTILIDADES01' sh aprovisionamiento/vagrant_debian.sh utilidades01 destroy
ejecutar 'BSR-UTILIDADES02' sh aprovisionamiento/vagrant_debian.sh utilidades02 destroy
ejecutar 'BSR-CAMERA01' sh aprovisionamiento/vagrant_debian.sh camara destroy

if [ "$fallos" -ne 0 ]; then
    printf '\n%d destrucciones fallaron; revisa el estado de libvirt antes de repetir.\n' "$fallos" >&2
    exit 1
fi
printf '\nRango destruido. Las redes, snapshots y artefactos no se eliminaron.\n'

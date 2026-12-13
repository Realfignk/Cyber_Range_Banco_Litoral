#!/bin/sh
# Opera en un perfil KVM de Debian con estado propio.
set -eu
case "${1:-}" in
    seguridad) nodo=bsr-security01 ;;
    camara) nodo=bsr-camera01 ;;
    utilidades01|utilidades02) nodo="bsr-$1" ;;
    *) echo 'Uso: sh aprovisionamiento/vagrant_debian.sh seguridad|camara|utilidades01|utilidades02 preparar|validate|up|status|halt|destroy' >&2; exit 2 ;;
esac
[ "$#" -eq 2 ] || exit 2
perfil=$1
cd "$(dirname "$0")/.."
raiz=$(pwd -P)
estado="$raiz/artefactos/herramientas/vagrant-home"
passwd_local="$raiz/artefactos/herramientas/passwd"
caja="artefactos/cajas-$perfil"
case "$2" in
    preparar)
        if [ -s "$caja/piloto-cidata-agente.iso" ]; then
            test -s "$caja/piloto_ed25519"
            exit
        fi
        (cd artefactos/paquetes-qemu && sha256sum --check SHA256SUMS)
        sha_agente=$(awk 'NR == 1 { print $1 }' artefactos/paquetes-qemu/SHA256SUMS)
        exec python3 aprovisionamiento/preparar_caja_debian.py \
            artefactos/cajas/debian-13-genericcloud-amd64.qcow2 artefactos/cajas/SHA512SUMS \
            --solo-iso --nodo "$nodo" --inventario configuracion/inventories/hosts.yml \
            --destino "$caja" --paquete-agente artefactos/paquetes-qemu/qemu-guest-agent_*.deb \
            --sha256-agente "$sha_agente" ;;
    validate) set -- validate ;;
    up)
        python3 aprovisionamiento/validar_redes.py --libvirt
        set -- up "$nodo" --provider=libvirt --no-provision ;;
    halt|status) set -- "$2" "$nodo" ;;
    destroy) set -- destroy -f "$nodo" ;;
    *) exit 2 ;;
esac
mkdir -p "$estado"
if [ ! -s "$passwd_local" ]; then
    printf 'root:x:0:0:root:/root:/bin/sh\nvagrant:x:%s:%s:Vagrant:/estado:/bin/sh\n' \
        "$(id -u)" "$(id -g)" > "$passwd_local"
fi
exec docker run --pull=never --rm --network host --user "$(id -u):$(id -g)" \
    --env "BANCO_VAGRANT_PERFIL=$perfil" --env VAGRANT_HOME=/estado \
    --env "VAGRANT_DOTFILE_PATH=/estado/$perfil" --env VAGRANT_DEFAULT_PROVIDER=libvirt \
    --env BANCO_CAMERA_BRIDGE \
    --mount "type=bind,src=$raiz,dst=$raiz,readonly" \
    --mount "type=bind,src=$passwd_local,dst=/etc/passwd,readonly" \
    --mount "type=bind,src=$estado,dst=/estado" \
    --mount type=bind,src=/run/libvirt/libvirt-sock,dst=/run/libvirt/libvirt-sock \
    --workdir "$raiz" banco-litoral-herramientas:vagrant-libvirt-trixie vagrant "$@"

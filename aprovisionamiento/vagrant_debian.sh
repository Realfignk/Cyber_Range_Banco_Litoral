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
vagrant_home_host=${VAGRANT_HOME:-"$HOME/.vagrant.d"}
boxes_host="$vagrant_home_host/boxes"
passwd_local="$raiz/artefactos/herramientas/passwd"
iso_variable=BANCO_UNUSED_ISO
iso_destino=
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
        if [ ! -d "$boxes_host" ]; then
            echo "No encuentro el almacén de cajas de Vagrant: $boxes_host. Registra banco-litoral/debian13 en VAGRANT_HOME o define VAGRANT_HOME." >&2
            exit 1
        fi
        iso_origen="$raiz/$caja/piloto-cidata-agente.iso"
        iso_directorio=${BANCO_LIBVIRT_MEDIA_HOME:-"$HOME/libvirt-images"}
        case "$iso_directorio" in
            /*) ;;
            *) echo 'BANCO_LIBVIRT_MEDIA_HOME debe ser una ruta absoluta.' >&2; exit 1 ;;
        esac
        iso_destino="$iso_directorio/banco-litoral-$perfil-piloto.iso"
        if [ ! -s "$iso_origen" ]; then
            echo "Falta el medio cloud-init: $iso_origen" >&2
            exit 1
        fi
        if ! cmp -s "$iso_origen" "$iso_destino" 2>/dev/null; then
            sudo install -d -o root -g root -m 0755 "$iso_directorio"
            sudo install -o root -g root -m 0644 "$iso_origen" "$iso_destino"
        fi
        iso_variable="BANCO_$(printf '%s' "$perfil" | tr '[:lower:]' '[:upper:]')_ISO"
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
        --env "$iso_variable=$iso_destino" \
    --env BANCO_CAMERA_BRIDGE \
    --mount "type=bind,src=$raiz,dst=$raiz,readonly" \
    --mount "type=bind,src=$passwd_local,dst=/etc/passwd,readonly" \
    --mount "type=bind,src=$estado,dst=/estado" \
    --mount "type=bind,src=$boxes_host,dst=/estado/boxes,readonly" \
    --mount type=bind,src=/run/libvirt/libvirt-sock,dst=/run/libvirt/libvirt-sock \
    --workdir "$raiz" banco-litoral-herramientas:vagrant-libvirt-trixie vagrant "$@"

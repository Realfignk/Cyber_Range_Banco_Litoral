#!/bin/sh
# Arranca un perfil con estado y nombres propios de un ensayo KVM.
set -eu
[ "$#" -eq 3 ] || { echo 'Uso: sh aprovisionamiento/vagrant_entrega.sh ENSAYO PERFIL validate|up|status|halt' >&2; exit 2; }
ensayo=$1
perfil=$2
accion=$3
printf '%s\n' "$ensayo" | grep -Eq '^[a-z0-9]{1,12}$'
case "$perfil" in
    base) nodo=bsr-linux01 ;;
    windows) nodo=bsr-windows01 ;;
    seguridad) nodo=bsr-security01 ;;
    camara) nodo=bsr-camera01 ;;
    utilidades01|utilidades02) nodo="bsr-$perfil" ;;
    *) exit 2 ;;
esac
cd "$(dirname "$0")/.."
raiz=$(pwd -P)
estado=${BANCO_VAGRANT_HOME_LOCAL:-"$raiz/artefactos/herramientas/vagrant-home"}
passwd_local="$raiz/artefactos/herramientas/passwd"
mkdir -p "$estado" "$(dirname "$passwd_local")"
printf 'root:x:0:0:root:/root:/bin/sh\nvagrant:x:%s:%s:Vagrant:/estado:/bin/sh\n' \
    "$(id -u)" "$(id -g)" > "$passwd_local"

case "$accion" in
    validate) set -- validate ;;
    up)
        python3 aprovisionamiento/validar_redes.py --libvirt
        set -- up "$nodo" --provider=libvirt --no-provision ;;
    status|halt) set -- "$accion" "$nodo" ;;
    *) exit 2 ;;
esac

exec docker run --pull=never --rm --network host --user "$(id -u):$(id -g)" \
    --env "BANCO_VAGRANT_PERFIL=$perfil" --env "BANCO_VAGRANT_PREFIJO_ENSAYO=banco-litoral-ensayo-$ensayo-" \
    --env "VAGRANT_DOTFILE_PATH=/estado/ensayo-$ensayo-$perfil" \
    --env VAGRANT_HOME=/estado --env VAGRANT_DEFAULT_PROVIDER=libvirt \
    --mount "type=bind,src=$raiz,dst=$raiz,readonly" \
    --mount "type=bind,src=$passwd_local,dst=/etc/passwd,readonly" \
    --mount "type=bind,src=$estado,dst=/estado" \
    --mount type=bind,src=/run/libvirt/libvirt-sock,dst=/run/libvirt/libvirt-sock \
    --workdir "$raiz" banco-litoral-herramientas:vagrant-libvirt-trixie vagrant "$@"

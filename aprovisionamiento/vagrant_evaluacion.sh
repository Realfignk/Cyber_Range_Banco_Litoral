#!/bin/sh
# Opera únicamente el perfil bsr-eval01 mediante el Vagrant local en Docker.
set -eu

if [ "$#" -ne 2 ] || ! printf '%s\n' "$1" | grep -Eq '^[a-z0-9][a-z0-9-]{0,23}$'; then
    echo 'Uso: sh aprovisionamiento/vagrant_evaluacion.sh INSTANCIA caja|validate|up|status|halt|ssh-config' >&2
    exit 2
fi
instancia=$1
accion=$2
cd "$(dirname "$0")/.."
raiz=$(pwd -P)
estado="$raiz/artefactos/herramientas/vagrant-home"
usuario_local="$raiz/artefactos/herramientas/passwd"
dominio="banco-litoral-eval-$instancia-bsr-eval01"
mkdir -p "$estado"
printf 'root:x:0:0:root:/root:/bin/sh\nvagrant:x:%s:%s:Vagrant:/estado:/bin/sh\n' \
    "$(id -u)" "$(id -g)" > "$usuario_local"

case "$accion" in
    up|halt)
        exec 9> "$estado/evaluacion.lock"
        if ! flock -n 9; then
            echo 'Ya hay otra operación de arranque o apagado en la red de evaluación.' >&2
            exit 1
        fi ;;
esac

case "$accion" in
    caja)
        set -- box add --name banco-litoral/debian13 --provider libvirt \
            "$raiz/artefactos/cajas/debian13-libvirt-amd64.box" ;;
    validate) set -- validate ;;
    up)
        python3 aprovisionamiento/validar_redes.py --evaluacion --libvirt
        dominios=$(virsh -c qemu:///system list --name)
        for activo in $dominios; do
            [ "$activo" != "$dominio" ] || continue
            interfaces=$(virsh -c qemu:///system domiflist "$activo")
            if printf '%s\n' "$interfaces" | awk '$3 == "banco-litoral-evaluacion" { encontrado=1 } END { exit !encontrado }'; then
                echo "El dominio $activo ya usa la red de evaluación. Apágalo antes de continuar." >&2
                exit 1
            fi
        done
        set -- up bsr-eval01 --provider=libvirt --no-provision ;;
    status|halt|ssh-config) set -- "$accion" bsr-eval01 ;;
    *) echo 'Acción de Vagrant desconocida para este perfil.' >&2; exit 2 ;;
esac

docker run --pull=never --rm --network host --user "$(id -u):$(id -g)" \
    --env BANCO_VAGRANT_PERFIL=evaluacion --env "BANCO_EVALUACION_INSTANCIA=$instancia" \
    --env VAGRANT_HOME=/estado --env "VAGRANT_DOTFILE_PATH=/estado/evaluacion-$instancia" \
    --env VAGRANT_DEFAULT_PROVIDER=libvirt \
    --mount "type=bind,src=$raiz,dst=$raiz,readonly" \
    --mount "type=bind,src=$usuario_local,dst=/etc/passwd,readonly" \
    --mount "type=bind,src=$estado,dst=/estado" \
    --mount type=bind,src=/run/libvirt/libvirt-sock,dst=/run/libvirt/libvirt-sock \
    --workdir "$raiz" banco-litoral-herramientas:vagrant-libvirt-trixie vagrant "$@"

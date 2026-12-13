#!/bin/sh
# Comprueba el destino KVM y aprovisiona Docker mediante APT offline.
set -eu

case "${1:-}" in
    seguridad) nodo=bsr-security01 ;;
    camara) nodo=bsr-camera01 ;;
    utilidades01|utilidades02) nodo="bsr-$1" ;;
    *) echo 'Uso: sh aprovisionamiento/aprovisionar_debian_docker.sh seguridad|camara|utilidades01|utilidades02' >&2; exit 2 ;;
esac
[ "$#" -eq 1 ] || exit 2
perfil=$1
cd "$(dirname "$0")/.."
inventario=configuracion/inventories/hosts.yml
dominio="banco-litoral-iac-$nodo"
caja="$PWD/artefactos/cajas-$perfil"
temporal=$(mktemp -d /tmp/banco-docker.XXXXXX)
trap 'rm -f -- "$temporal/known_hosts"; rmdir -- "$temporal"' EXIT
conocidos="$temporal/known_hosts"

python3 aprovisionamiento/validar_redes.py --libvirt
ip=$(python3 - "$inventario" "$nodo" "$dominio" "$conocidos" <<'PY'
import base64
import json
from pathlib import Path
import subprocess
import sys

import yaml

inventario, nombre, dominio, conocidos = sys.argv[1:]
cfg = yaml.safe_load(Path(inventario).read_text())["all"]
nodo = cfg["children"]["linux"]["hosts"][nombre]
red = cfg["vars"]["banco_redes"][nodo["segmento"]]["red_libvirt"]
virsh = ["virsh", "-c", "qemu:///system"]

def agente(orden, **args):
    return json.loads(subprocess.check_output([
        *virsh, "qemu-agent-command", dominio,
        json.dumps({"execute": orden, "arguments": args}),
    ], text=True))["return"]

filas = subprocess.check_output([*virsh, "domiflist", dominio], text=True).splitlines()[2:]
interfaces = [linea.split() for linea in filas if linea.strip()]
if len(interfaces) != 1 or interfaces[0][2] != red or interfaces[0][-1] != nodo["mac_libvirt"]:
    raise SystemExit("La interfaz del dominio no corresponde al segmento KVM del inventario.")
ip = nodo["ansible_host"]
if not any(i.get("hardware-address") == nodo["mac_libvirt"] and
           any(a["ip-address"] == ip for a in i.get("ip-addresses", []))
           for i in agente("guest-network-get-interfaces")):
    raise SystemExit("El agente no confirmó la IP asignada en el inventario.")
archivo = agente("guest-file-open", path="/etc/ssh/ssh_host_ed25519_key.pub", mode="r")
try:
    publica = base64.b64decode(agente("guest-file-read", handle=archivo, count=1024)["buf-b64"]).decode().split()
finally:
    agente("guest-file-close", handle=archivo)
if len(publica) < 2 or publica[0] != "ssh-ed25519":
    raise SystemExit("El agente no devolvió la clave pública SSH esperada.")
Path(conocidos).write_text(f"{ip} {publica[0]} {publica[1]}\n")
print(ip)
PY
)

ssh -i "$caja/piloto_ed25519" -o BatchMode=yes -o IdentitiesOnly=yes -o ConnectTimeout=5 \
    -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$conocidos" "debian@$ip" 'sh -se' <<'VERIFICAR'
cloud-init status --wait
test -z "$(ip -4 route show default)"
test -z "$(ip -6 route show default)"
echo 'SSH operativo y sin rutas por defecto IPv4 ni IPv6.'
VERIFICAR
ssh-keygen -lf "$conocidos"
install -m 0600 "$conocidos" "$caja/known_hosts"

export ANSIBLE_SSH_COMMON_ARGS="-o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=$conocidos"
ANSIBLE_LOCAL_TEMP="$temporal" ansible-playbook -i "$inventario" configuracion/docker-debian.yml \
    --limit "$nodo" -u debian --private-key "$caja/piloto_ed25519"

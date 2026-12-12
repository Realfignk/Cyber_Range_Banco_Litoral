#!/bin/sh
# Verifica la identidad de bsr-eval01 y aplica los playbooks offline.
set -eu

case "$#:${2:-}" in
    1:|2:--solo-ssh) ;;
    *) echo 'Uso: sh aprovisionamiento/aprovisionar_evaluacion.sh INSTANCIA [--solo-ssh]' >&2; exit 2 ;;
esac
instancia=$1
if ! printf '%s\n' "$instancia" | grep -Eq '^[a-z0-9][a-z0-9-]{0,23}$'; then
    echo 'Identificador de instancia no válido.' >&2
    exit 2
fi
dominio="banco-litoral-eval-$instancia-bsr-eval01"
cd "$(dirname "$0")/.."
inventario=configuracion/inventories/evaluacion.yml
clave="$PWD/artefactos/cajas-evaluacion/piloto_ed25519"
temporal=$(mktemp -d /tmp/banco-evaluacion.XXXXXX)
trap 'rm -f -- "$temporal/known_hosts"; rmdir -- "$temporal"' EXIT
conocidos="$temporal/known_hosts"

python3 aprovisionamiento/validar_redes.py --evaluacion --libvirt
ip=$(python3 - "$inventario" "$dominio" "$conocidos" <<'PY'
import base64
import json
from pathlib import Path
import subprocess
import sys

import yaml

inventario, dominio, conocidos = sys.argv[1:]
cfg = yaml.safe_load(Path(inventario).read_text())["all"]
nodo = cfg["children"]["linux"]["hosts"]["bsr-eval01"]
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
    raise SystemExit("La interfaz del dominio no corresponde al segmento de evaluación.")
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

ssh -i "$clave" -o BatchMode=yes -o IdentitiesOnly=yes -o ConnectTimeout=5 \
    -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$conocidos" "debian@$ip" 'sh -se' <<'VERIFICAR'
test "$(hostname)" = bsr-eval01
cloud-init status --wait
test -z "$(ip -4 route show default)"
test -z "$(ip -6 route show default)"
echo 'SSH e aislamiento inicial verificados.'
VERIFICAR
ssh-keygen -lf "$conocidos"
install -m 0600 "$conocidos" "artefactos/cajas-evaluacion/known_hosts.$instancia"
if [ "${2:-}" = "--solo-ssh" ]; then exit 0; fi

export ANSIBLE_SSH_COMMON_ARGS="-o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=$conocidos"
for playbook in piloto-docker banksec; do
    ansible-playbook -i "$inventario" "configuracion/$playbook.yml" \
        --limit bsr-eval01 -e banksec_portal=true -u debian --private-key "$clave"
done

#!/bin/sh
# Abre dos sesiones SSH nuevas con métodos de autenticación explícitos.
set -eu
cd "$(dirname "$0")/.."

ip=${1:-192.168.152.10}
cuenta=${2:-usuario.prueba@ad.bancolitoral.lab}
clave_local="$PWD/artefactos/cajas/piloto_ed25519"
conocidos="$PWD/artefactos/cajas/piloto_agente_known_hosts"
export BANCO_SSH_PASSWORD_FILE="$PWD/artefactos/ad-linux/usuario-prueba.password"
test -s "$BANCO_SSH_PASSWORD_FILE"
test "$(stat -c %a "$BANCO_SSH_PASSWORD_FILE")" = 600

ssh -S none -o BatchMode=yes -o ConnectTimeout=5 -o IdentitiesOnly=yes \
    -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=\"$conocidos\"" \
    -i "$clave_local" "debian@$ip" '
        set -eu
        nombre=$(id -un)
        test "$nombre" = debian
        getent -s files passwd "$nombre" >/dev/null
        sudo -n true
        printf "OK acceso local por clave: %s en %s\n" "$nombre" "$(hostname)"
    '

temporal=$(mktemp -d /tmp/banco-ad-ssh.XXXXXX)
trap 'rm -f -- "$temporal/askpass"; rmdir -- "$temporal"' EXIT
cat > "$temporal/askpass" <<'ASKPASS'
#!/bin/sh
exec cat "$BANCO_SSH_PASSWORD_FILE"
ASKPASS
chmod 0700 "$temporal/askpass"

identidad=$(SSH_ASKPASS="$temporal/askpass" SSH_ASKPASS_REQUIRE=force \
    ssh -S none -o ConnectTimeout=5 -o StrictHostKeyChecking=yes \
    -o "UserKnownHostsFile=\"$conocidos\"" \
    -o PubkeyAuthentication=no -o KbdInteractiveAuthentication=no \
    -o PreferredAuthentications=password -o NumberOfPasswordPrompts=1 \
    -l "$cuenta" "$ip" 'id -un; hostname; test -d "$HOME"')
usuario=$(printf '%s\n' "$identidad" | sed -n '1p')
maquina=$(printf '%s\n' "$identidad" | sed -n '2p')
test "$usuario" = "$cuenta"
test "$maquina" = bsr-linux01
printf 'OK acceso por contraseña del dominio: %s en %s\n' "$usuario" "$maquina"

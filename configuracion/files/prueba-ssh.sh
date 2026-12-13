#!/bin/sh
set -eu

printf 'Equipo: %s\n' "$(hostname)"
printf 'Usuario: %s (UID %s)\n' "$(id -un)" "$(id -u)"
printf 'Hora UTC: %s\n' "$(date -u +%FT%TZ)"

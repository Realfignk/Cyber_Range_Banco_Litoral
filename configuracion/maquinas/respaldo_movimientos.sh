
#!/usr/bin/env bash

set -euo pipefail

FECHA="$(date +%Y%m%d-%H%M%S)"
DESTINO="/var/backups/banksec/movimientos-${FECHA}.sql.gz"

mkdir -p /var/backups/banksec

docker exec banksec-db-1 \
  mariadb-dump -u "${DB_USER:-banksec}" -p"${DB_PASSWORD:?falta DB_PASSWORD}" \
  "${DB_NAME:-banklitoral}" movimientos \
  | gzip > "$DESTINO"

echo "Respaldo generado: $DESTINO"

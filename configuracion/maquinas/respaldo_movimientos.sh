
#!/usr/bin/env bash

set -euo pipefail

DESTINO="/var/backups/banksec/movimientos-latest.sql.gz"

install -d -m 0700 /var/backups/banksec

docker compose -p banco-litoral-banksec \
  -f /opt/banco-litoral/banksec/compose.yaml \
  -f /opt/banco-litoral/banksec/compose.portal.yaml \
  --env-file /opt/banco-litoral/banksec/.env \
  --env-file /opt/banco-litoral/banksec/.env.portal \
  exec -T db sh -c \
  'mariadb-dump --single-transaction -u "$MARIADB_USER" -p"$MARIADB_PASSWORD" "$MARIADB_DATABASE" movimientos' \
  | gzip -c > "${DESTINO}.tmp"

mv -f "${DESTINO}.tmp" "$DESTINO"

echo "Respaldo generado: $DESTINO"

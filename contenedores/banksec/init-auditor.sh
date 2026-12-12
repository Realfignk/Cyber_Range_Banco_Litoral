# MariaDB carga este archivo con su propia función docker_process_sql.
case "$BANKSEC_AUDIT_DB_PASSWORD" in
    ''|*[!a-zA-Z0-9]*)
        echo 'Se requiere una contraseña alfanumérica para audit_reader' >&2
        return 1
        ;;
esac
docker_process_sql <<SQL
CREATE USER 'audit_reader'@'%' IDENTIFIED BY '$BANKSEC_AUDIT_DB_PASSWORD';
GRANT SELECT ON banklitoral.auditoria TO 'audit_reader'@'%';
GRANT SELECT (id, nombre_usuario) ON banklitoral.usuarios TO 'audit_reader'@'%';
SQL

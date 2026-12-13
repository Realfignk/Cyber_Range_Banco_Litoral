
import os
import pymysql


def db_connection(
    user=None,
    password=None,
    autocommit=True
):
    return pymysql.connect(
        host=os.getenv("DB_HOST", "db"),
        user=user or os.environ["DB_USER"],
        password=password or os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"],
        connect_timeout=3,
        read_timeout=20,
        write_timeout=10,
        init_command="SET SESSION innodb_lock_wait_timeout=10",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=autocommit,
        charset="utf8mb4",
    )


def get_db():
    """Conexión normal de la aplicación con permisos de escritura."""
    return db_connection(autocommit=False)


def get_audit_db():
    """Conexión exclusiva de lectura para el módulo auditor."""
    return db_connection(
        user=os.environ["AUDIT_DB_USER"],
        password=os.environ["AUDIT_DB_PASSWORD"],
        autocommit=True,
    )


def test_db_connection():
    connection = db_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 AS ok")
            return cursor.fetchone()
    finally:
        connection.close()

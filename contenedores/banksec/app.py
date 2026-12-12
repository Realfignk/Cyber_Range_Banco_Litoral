"""Aplicación inicial de Banco Litoral para verificar el despliegue base."""

import os

import pymysql
from flask import Flask, jsonify


app = Flask(__name__)


@app.get("/")
def index():
    return "Banco Litoral. Entorno de laboratorio con datos ficticios.\n"


@app.get("/health")
def health():
    return jsonify(service="banksec", status="ok")


@app.get("/health/db")
def health_db():
    try:
        with pymysql.connect(
            host=os.environ["DB_HOST"],
            user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"],
            database=os.environ["DB_NAME"],
            connect_timeout=3,
            read_timeout=3,
            write_timeout=3,
            autocommit=True,
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                available = cursor.fetchone() == (1,)
    except pymysql.MySQLError:
        available = False

    if not available:
        app.logger.warning("MariaDB no respondió a la consulta de salud")
        return jsonify(database="unavailable"), 503
    return jsonify(database="ok", result=1)

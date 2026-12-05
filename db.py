"""Acceso a datos: PostgreSQL en Render, SQLite en tu computador."""
import sqlite3
from datetime import datetime, timezone

from flask import current_app, g

# nombre, diamantes, precio de venta, costo (precio público del pin POSA), destacado
PAQUETES_INICIALES = [
    ("100 diamantes", 100, 4700, 4200, 0),
    ("310 diamantes", 310, 13000, 12000, 0),
    ("520 diamantes", 520, 21000, 19600, 1),
    ("1060 diamantes", 1060, 41000, 38600, 0),
    ("2180 diamantes", 2180, 81000, 76800, 0),
    ("5600 diamantes", 5600, 192000, 182400, 0),
]

AJUSTES_INICIALES = {"whatsapp": "", "nequi": "", "daviplata": "", "titular": ""}


def es_postgres():
    return bool(current_app.config["DATABASE_URL"])


def conectar():
    if es_postgres():
        import psycopg
        from psycopg.rows import dict_row

        return psycopg.connect(current_app.config["DATABASE_URL"], row_factory=dict_row)
    con = sqlite3.connect(current_app.config["SQLITE_PATH"])
    con.row_factory = sqlite3.Row
    return con


def get_db():
    if "db" not in g:
        g.db = conectar()
    return g.db


def cerrar_db(_error=None):
    con = g.pop("db", None)
    if con is not None:
        con.close()  # lo que no se confirmó con commit se descarta


def ejecutar(sql, params=()):
    """Las consultas se escriben con '?'; aquí se adaptan a PostgreSQL."""
    if es_postgres():
        sql = sql.replace("?", "%s")
    return get_db().execute(sql, params)


def uno(sql, params=()):
    return ejecutar(sql, params).fetchone()


def todos(sql, params=()):
    return ejecutar(sql, params).fetchall()


def guardar():
    get_db().commit()


def ahora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def iniciar_db():
    pk = "SERIAL PRIMARY KEY" if es_postgres() else "INTEGER PRIMARY KEY AUTOINCREMENT"
    with open(f"{current_app.root_path}/schema.sql", encoding="utf-8") as f:
        esquema = f.read().replace("{pk}", pk)
    for sentencia in esquema.split(";"):
        if sentencia.strip():
            ejecutar(sentencia)
    if uno("SELECT COUNT(*) AS n FROM paquetes")["n"] == 0:
        for p in PAQUETES_INICIALES:
            ejecutar(
                "INSERT INTO paquetes (nombre, diamantes, precio, costo, destacado) VALUES (?,?,?,?,?)", p
            )
    for clave, valor in AJUSTES_INICIALES.items():
        ejecutar("INSERT INTO ajustes (clave, valor) VALUES (?,?) ON CONFLICT (clave) DO NOTHING", (clave, valor))
    guardar()


def ajustes():
    return {f["clave"]: f["valor"] for f in todos("SELECT clave, valor FROM ajustes")}

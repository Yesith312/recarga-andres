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

AJUSTES_INICIALES = {"whatsapp": "", "nequi": "", "daviplata": "", "titular": "", "ia_info": ""}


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


# columnas nuevas de la versión 2 (se agregan sin borrar datos)
COLUMNAS_V2 = [
    ("paquetes", "categoria", "TEXT NOT NULL DEFAULT 'diamantes'"),
    ("paquetes", "descripcion", "TEXT NOT NULL DEFAULT ''"),
    ("pedidos", "correo", "TEXT NOT NULL DEFAULT ''"),
    ("pedidos", "verificado", "INTEGER NOT NULL DEFAULT 0"),
]

# precio 0 = se muestra como "Pronto" hasta que se le ponga precio en el panel
OBJETOS_INICIALES = [
    ("Pase Booyah", "Pase de la temporada vigente, entregado como regalo en el juego."),
    ("Pase Booyah Premium Plus", "Versión Premium Plus del pase de la temporada vigente."),
]


def migrar():
    for tabla, columna, tipo in COLUMNAS_V2:
        if es_postgres():
            ejecutar(f"ALTER TABLE {tabla} ADD COLUMN IF NOT EXISTS {columna} {tipo}")
        elif columna not in [f["name"] for f in todos(f"PRAGMA table_info({tabla})")]:
            ejecutar(f"ALTER TABLE {tabla} ADD COLUMN {columna} {tipo}")


def iniciar_db():
    pk = "SERIAL PRIMARY KEY" if es_postgres() else "INTEGER PRIMARY KEY AUTOINCREMENT"
    with open(f"{current_app.root_path}/schema.sql", encoding="utf-8") as f:
        esquema = f.read().replace("{pk}", pk)
    for sentencia in esquema.split(";"):
        if sentencia.strip():
            ejecutar(sentencia)
    migrar()
    if uno("SELECT COUNT(*) AS n FROM paquetes")["n"] == 0:
        for p in PAQUETES_INICIALES:
            ejecutar(
                "INSERT INTO paquetes (nombre, diamantes, precio, costo, destacado) VALUES (?,?,?,?,?)", p
            )
    for clave, valor in AJUSTES_INICIALES.items():
        ejecutar("INSERT INTO ajustes (clave, valor) VALUES (?,?) ON CONFLICT (clave) DO NOTHING", (clave, valor))
    if not uno("SELECT valor FROM ajustes WHERE clave = 'objetos_v2'"):
        for nombre, descripcion in OBJETOS_INICIALES:
            ejecutar("INSERT INTO paquetes (nombre, diamantes, precio, costo, categoria, descripcion)"
                     " VALUES (?, 0, 0, 0, 'objetos', ?)", (nombre, descripcion))
        ejecutar("INSERT INTO ajustes (clave, valor) VALUES ('objetos_v2', '1')")
    guardar()


def ajustes():
    return {f["clave"]: f["valor"] for f in todos("SELECT clave, valor FROM ajustes")}

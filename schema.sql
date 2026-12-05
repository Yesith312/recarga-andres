CREATE TABLE IF NOT EXISTS paquetes (
    id {pk},
    nombre TEXT NOT NULL,
    diamantes INTEGER NOT NULL,
    precio INTEGER NOT NULL,
    costo INTEGER NOT NULL,
    destacado INTEGER NOT NULL DEFAULT 0,
    activo INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS pedidos (
    id {pk},
    codigo TEXT NOT NULL UNIQUE,
    paquete_nombre TEXT NOT NULL,
    precio INTEGER NOT NULL,
    costo INTEGER NOT NULL,
    jugador_id TEXT NOT NULL,
    apodo TEXT NOT NULL,
    whatsapp TEXT NOT NULL,
    metodo TEXT NOT NULL,
    referencia TEXT NOT NULL DEFAULT '',
    estado TEXT NOT NULL DEFAULT 'pendiente',
    nota TEXT NOT NULL DEFAULT '',
    creado TEXT NOT NULL,
    actualizado TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_pedidos_estado ON pedidos (estado);

CREATE TABLE IF NOT EXISTS ajustes (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
)

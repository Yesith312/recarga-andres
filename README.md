# Recarga Andrés

Tienda de recargas de diamantes (Flask + PostgreSQL). Los pagos se verifican y las recargas se entregan a mano.

## Subir a Render
1. Crea un repositorio en GitHub (puede ser privado) y sube **el contenido** de esta carpeta (`render.yaml` debe quedar en la raíz). Incluye `.python-version`.
2. En render.com: **New > Blueprint**, conecta el repositorio.
3. Cuando pida `ADMIN_PASSWORD`, escribe una contraseña larga y única (mínimo 10 caracteres).
4. Al terminar, entra a `https://TU-APP.onrender.com/admin/entrar`.
5. En **Pagos** pon tu WhatsApp, Nequi y/o Daviplata. Hasta entonces la tienda no recibe pedidos.
6. En **Paquetes** revisa precios y costos.

## Versión 2
- **Verificación de cuenta:** en Render > servicio > Environment agrega `SIAMBHAU_KEY` con tu clave. Sin clave, el cliente confirma su ID a mano y el pedido queda marcado.
  `SIAMBHAU_REGIONS` (opcional) son las regiones que se consultan; por defecto `SAC,US,NA`.
- **Pase Booyah:** aparece como "Pronto" hasta que le pongas precio en el panel > Paquetes.
- **Soporte:** los chats que el bot pasa a una persona llegan al panel > Soporte (recarga para ver nuevos).
- **Correo:** se guarda para contactar al cliente; la web no envía correos automáticos.

## Asistente con IA (versión 3)
- En Render > Environment agrega `GEMINI_API_KEY`. Prueba en el panel > Asistente.
- Opcionales: `GEMINI_MODEL` (por defecto `gemini-3.5-flash-lite`) y `GEMINI_MAX_DIA` (300).
- Condiciones de Google: https://ai.google.dev/gemini-api/terms (exigen 18+ y no permiten apps a las que probablemente accedan menores).
- Para actualizar usa los comandos de abajo cambiando el zip por `recarga-andres-v3.zip`.

## Actualizar desde la versión 1 (Termux)
    cd ~
    unzip -o ~/storage/downloads/recarga-andres-v2.zip
    cd recarga-andres
    git add .
    git commit -m "Version 2"
    git push

La base de datos se actualiza sola y conserva pedidos y precios.

## Plan gratis de Render (importante)
- La web se duerme tras 15 minutos sin visitas y tarda cerca de 1 minuto en despertar.
- La base de datos gratis **vence a los 30 días**; hay 14 días para pasarla a pago antes de que se borre. No tiene copias de seguridad.
- Para vender de verdad, usa planes pagos. Detalles: https://render.com/docs/free

## Atender un pedido
1. Verifica en tu app bancaria que el dinero llegó (monto y referencia).
2. Cambia el estado a "Recargando", compra el pin a tu proveedor y canjéalo en el sitio oficial que él indique, con el ID del cliente.
3. Confirma el nombre del jugador antes de canjear. Marca "Entregado".

## Probar en tu computador
    pip install -r requirements.txt
    ADMIN_PASSWORD="una-clave-larga" python app.py      # http://localhost:5000
    python -m unittest discover tests

En Windows (PowerShell): `$env:ADMIN_PASSWORD="una-clave-larga"; python app.py`

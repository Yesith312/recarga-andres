import hmac
import secrets
import time
from collections import defaultdict, deque
from functools import wraps

from flask import abort, redirect, request, session, url_for

_intentos = defaultdict(deque)  # en memoria: suficiente con un solo proceso


def limite(nombre, maximo, segundos):
    """Frena abusos por dirección IP en las peticiones POST."""
    def decorador(vista):
        @wraps(vista)
        def envoltura(*args, **kwargs):
            if request.method == "POST":
                cola = _intentos[(nombre, request.remote_addr)]
                t = time.monotonic()
                while cola and t - cola[0] > segundos:
                    cola.popleft()
                if len(cola) >= maximo:
                    abort(429)
                cola.append(t)
            return vista(*args, **kwargs)
        return envoltura
    return decorador


def reiniciar_limites():
    _intentos.clear()


def token_csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def revisar_csrf():
    if request.method == "POST":
        enviado = request.form.get("csrf", "")
        if not enviado or not hmac.compare_digest(enviado.encode(), session.get("csrf", "").encode()):
            abort(400)


def clave_correcta(intento, real):
    return len(real) >= 10 and hmac.compare_digest(intento.encode(), real.encode())


def solo_admin(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("admin.entrar"))
        return vista(*args, **kwargs)
    return envoltura


def cabeceras(respuesta):
    respuesta.headers["Content-Security-Policy"] = (
        "default-src 'self'; connect-src 'self'; style-src 'self' https://fonts.googleapis.com; "
        "font-src https://fonts.gstatic.com; img-src 'self' data:; "
        "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    )
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["Referrer-Policy"] = "same-origin"
    if request.path.startswith(("/admin", "/pedido", "/soporte", "/verificar")):
        respuesta.headers["Cache-Control"] = "no-store"
    return respuesta

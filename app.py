from datetime import datetime, timedelta, timezone

from flask import Flask, render_template
from werkzeug.middleware.proxy_fix import ProxyFix

import db
import security
from config import Config
from routes.admin import bp as admin_bp
from routes.public import bp as public_bp
from routes.support import bp as support_bp

ESTADOS = {
    "pendiente": "Esperando pago",
    "revision": "Verificando pago",
    "procesando": "Recargando",
    "entregado": "Entregado",
    "rechazado": "Rechazado",
    "reembolsado": "Reembolsado",
}


def pesos(valor):
    signo = "-" if valor < 0 else ""
    return f"{signo}${abs(valor):,}".replace(",", ".")


def fecha(iso):
    bogota = timezone(timedelta(hours=-5))
    return datetime.fromisoformat(iso).astimezone(bogota).strftime("%d/%m/%Y %I:%M %p")


def create_app(extra=None):
    app = Flask(__name__)
    app.config.from_object(Config())
    app.config.update(extra or {})
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    app.teardown_appcontext(db.cerrar_db)
    app.before_request(security.revisar_csrf)
    app.after_request(security.cabeceras)
    app.jinja_env.filters.update(pesos=pesos, fecha=fecha)
    app.jinja_env.globals.update(csrf=security.token_csrf, ESTADOS=ESTADOS)

    app.register_blueprint(public_bp)
    app.register_blueprint(support_bp)
    app.register_blueprint(admin_bp, url_prefix="/admin")

    mensajes = {
        400: "El formulario venció. Vuelve atrás, recarga la página e inténtalo otra vez.",
        404: "No encontramos esa página o ese pedido.",
        429: "Hiciste demasiados intentos. Espera unos minutos.",
        500: "Algo falló de nuestro lado. Inténtalo en un momento.",
    }
    for codigo, texto in mensajes.items():
        app.register_error_handler(
            codigo, lambda e, c=codigo, t=texto: (render_template("error.html", codigo=c, texto=t), c)
        )

    with app.app_context():
        db.iniciar_db()
    return app


if __name__ == "__main__":
    create_app().run(debug=False, port=5000)

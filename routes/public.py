import re
import secrets
from urllib.parse import quote

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from itsdangerous import BadSignature, URLSafeTimedSerializer

import db
import siambhau
from contenido import PREGUNTAS
from security import limite

bp = Blueprint("public", __name__)
CATEGORIAS = {"diamantes": "Diamantes", "objetos": "Objetos"}
ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def nuevo_codigo():
    return "RA-" + "".join(secrets.choice(ALFABETO) for _ in range(10))


def metodos_disponibles(aj):
    """Solo se puede vender si hay WhatsApp de soporte y al menos un medio de pago."""
    if not aj.get("whatsapp"):
        return {}
    return {k: n for k, n in (("nequi", "Nequi"), ("daviplata", "Daviplata")) if aj.get(k)}


def firmante():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="cuenta")


def leer_verificacion(token, jugador_id):
    """El nombre de la cuenta viaja firmado para que el navegador no pueda cambiarlo."""
    try:
        datos = firmante().loads(token, max_age=1800)
    except BadSignature:
        return None
    return datos if datos.get("id") == jugador_id else None


@bp.post("/verificar")
@limite("verificar", 15, 600)
def verificar():
    jugador_id = request.form.get("jugador_id", "").strip()
    if not re.fullmatch(r"[0-9]{6,15}", jugador_id):
        return {"estado": "invalido", "mensaje": "El ID son solo números, entre 6 y 15 dígitos."}, 422
    try:
        cuenta = siambhau.buscar(jugador_id)
    except siambhau.NoDisponible:
        token = firmante().dumps({"id": jugador_id, "nombre": "", "ok": False})
        return {"estado": "sin_servicio", "token": token,
                "mensaje": "No pudimos consultar el nombre en este momento. Revisa tu ID con mucho cuidado."}
    if not cuenta:
        return {"estado": "no_encontrada", "mensaje": "No encontramos una cuenta con ese ID. Revísalo."}
    token = firmante().dumps({"id": jugador_id, "nombre": cuenta["nombre"], "ok": True})
    return {"estado": "encontrada", "token": token, "cuenta": cuenta}


@bp.get("/preguntas")
def preguntas():
    return render_template("preguntas.html", preguntas=PREGUNTAS)


def portada(errores=None, datos=None, estado=200):
    aj = db.ajustes()
    paquetes = db.todos("SELECT * FROM paquetes WHERE activo = 1 ORDER BY diamantes, id")
    grupos = [(c, t, [p for p in paquetes if p["categoria"] == c]) for c, t in CATEGORIAS.items()]
    return render_template(
        "index.html", paquetes=paquetes, grupos=grupos, preguntas=PREGUNTAS[:5], ajustes=aj, metodos=metodos_disponibles(aj),
        errores=errores or {}, datos=datos or {},
    ), estado


@bp.get("/")
def inicio():
    return portada()


@bp.post("/pedido")
@limite("pedido", 8, 600)
def crear_pedido():
    datos = {k: request.form.get(k, "").strip() for k in
             ("paquete", "jugador_id", "correo", "metodo", "acepto", "verificacion", "confirmo")}
    datos["correo"] = datos["correo"].lower()
    paquete = None
    if re.fullmatch(r"[0-9]{1,9}", datos["paquete"]):
        paquete = db.uno("SELECT * FROM paquetes WHERE id = ? AND activo = 1 AND precio > 0",
                         (int(datos["paquete"]),))
    errores = {}
    if not paquete:
        errores["paquete"] = "Elige un paquete de diamantes."
    if not re.fullmatch(r"[0-9]{6,15}", datos["jugador_id"]):
        errores["jugador_id"] = "El ID son solo números, entre 6 y 15 dígitos."
    cuenta = leer_verificacion(datos["verificacion"], datos["jugador_id"])
    if not cuenta:
        errores["verificacion"] = "Toca \"Verificar cuenta\" para este ID."
    elif datos["confirmo"] != "si":
        errores["verificacion"] = "Confirma que esa es tu cuenta."
    if len(datos["correo"]) > 100 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", datos["correo"]):
        errores["correo"] = "Escribe un correo válido, como nombre@correo.com."
    if datos["metodo"] not in metodos_disponibles(db.ajustes()):
        errores["metodo"] = "Elige un medio de pago disponible."
    if datos["acepto"] != "si":
        errores["acepto"] = "Debes aceptar los términos."
    if errores:
        return portada(errores, datos, 422)

    codigo, momento = nuevo_codigo(), db.ahora()
    db.ejecutar(
        "INSERT INTO pedidos (codigo, paquete_nombre, precio, costo, jugador_id, apodo, whatsapp, correo,"
        " verificado, metodo, creado, actualizado) VALUES (?,?,?,?,?,?,'',?,?,?,?,?)",
        (codigo, paquete["nombre"], paquete["precio"], paquete["costo"], datos["jugador_id"], cuenta["nombre"],
         datos["correo"], int(cuenta["ok"]), datos["metodo"], momento, momento),
    )
    db.guardar()
    return redirect(url_for("public.ver_pedido", codigo=codigo))


def buscar_pedido(codigo):
    pedido = db.uno("SELECT * FROM pedidos WHERE codigo = ?", (codigo.upper(),))
    if not pedido:
        abort(404)
    return pedido


@bp.get("/pedido/<codigo>")
def ver_pedido(codigo):
    pedido, aj = buscar_pedido(codigo), db.ajustes()
    enlace = ""
    if aj.get("whatsapp"):
        texto = f"Hola Andrés, mi pedido es {pedido['codigo']} ({pedido['paquete_nombre']})."
        enlace = f"https://wa.me/57{aj['whatsapp']}?text={quote(texto)}"
    return render_template("pedido.html", p=pedido, ajustes=aj, enlace=enlace)


@bp.post("/pedido/<codigo>/pago")
@limite("pago", 10, 600)
def reportar_pago(codigo):
    pedido = buscar_pedido(codigo)
    referencia = request.form.get("referencia", "").strip().upper()
    if not re.fullmatch(r"[A-Z0-9\-]{4,40}", referencia):
        flash("Escribe la referencia que aparece en tu comprobante (letras y números, sin espacios).", "error")
    elif pedido["estado"] == "pendiente":
        db.ejecutar(
            "UPDATE pedidos SET referencia = ?, estado = 'revision', actualizado = ?"
            " WHERE id = ? AND estado = 'pendiente'",
            (referencia, db.ahora(), pedido["id"]),
        )
        db.guardar()
        flash("Pago reportado. Lo vamos a verificar.", "ok")
    return redirect(url_for("public.ver_pedido", codigo=pedido["codigo"]))


@bp.route("/consultar", methods=["GET", "POST"])
@limite("consultar", 15, 600)
def consultar():
    if request.method == "POST":
        codigo = request.form.get("codigo", "").strip().upper()
        if db.uno("SELECT id FROM pedidos WHERE codigo = ?", (codigo,)):
            return redirect(url_for("public.ver_pedido", codigo=codigo))
        flash("No hay ningún pedido con ese código. Revísalo y vuelve a intentar.", "error")
    return render_template("consultar.html")


@bp.get("/terminos")
def terminos():
    return render_template("terminos.html")


@bp.get("/privacidad")
def privacidad():
    return render_template("privacidad.html")


@bp.get("/salud")
def salud():
    db.uno("SELECT 1 AS ok")
    return {"ok": True}

import re
import secrets
from urllib.parse import quote

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

import db
from security import limite

bp = Blueprint("public", __name__)
ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def nuevo_codigo():
    return "RA-" + "".join(secrets.choice(ALFABETO) for _ in range(10))


def metodos_disponibles(aj):
    """Solo se puede vender si hay WhatsApp de soporte y al menos un medio de pago."""
    if not aj.get("whatsapp"):
        return {}
    return {k: n for k, n in (("nequi", "Nequi"), ("daviplata", "Daviplata")) if aj.get(k)}


def portada(errores=None, datos=None, estado=200):
    aj = db.ajustes()
    paquetes = db.todos("SELECT * FROM paquetes WHERE activo = 1 ORDER BY diamantes, id")
    return render_template(
        "index.html", paquetes=paquetes, ajustes=aj, metodos=metodos_disponibles(aj),
        errores=errores or {}, datos=datos or {},
    ), estado


@bp.get("/")
def inicio():
    return portada()


@bp.post("/pedido")
@limite("pedido", 8, 600)
def crear_pedido():
    datos = {k: request.form.get(k, "").strip() for k in
             ("paquete", "jugador_id", "apodo", "whatsapp", "metodo", "acepto")}
    datos["whatsapp"] = re.sub(r"[\s\-]", "", datos["whatsapp"]).removeprefix("+57")
    paquete = None
    if re.fullmatch(r"[0-9]{1,9}", datos["paquete"]):
        paquete = db.uno("SELECT * FROM paquetes WHERE id = ? AND activo = 1", (int(datos["paquete"]),))
    errores = {}
    if not paquete:
        errores["paquete"] = "Elige un paquete de diamantes."
    if not re.fullmatch(r"[0-9]{6,15}", datos["jugador_id"]):
        errores["jugador_id"] = "El ID son solo números, entre 6 y 15 dígitos."
    if not 2 <= len(datos["apodo"]) <= 30:
        errores["apodo"] = "Escribe tu nombre en el juego (2 a 30 caracteres)."
    if not re.fullmatch(r"3[0-9]{9}", datos["whatsapp"]):
        errores["whatsapp"] = "Escribe un celular colombiano de 10 dígitos."
    if datos["metodo"] not in metodos_disponibles(db.ajustes()):
        errores["metodo"] = "Elige un medio de pago disponible."
    if datos["acepto"] != "si":
        errores["acepto"] = "Debes aceptar los términos."
    if errores:
        return portada(errores, datos, 422)

    codigo, momento = nuevo_codigo(), db.ahora()
    db.ejecutar(
        "INSERT INTO pedidos (codigo, paquete_nombre, precio, costo, jugador_id, apodo, whatsapp, metodo,"
        " creado, actualizado) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (codigo, paquete["nombre"], paquete["precio"], paquete["costo"], datos["jugador_id"],
         datos["apodo"], datos["whatsapp"], datos["metodo"], momento, momento),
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

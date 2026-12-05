import re

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for

import db
import ia
from routes.support import agregar
from security import clave_correcta, limite, solo_admin

bp = Blueprint("admin", __name__)

# De qué estado se puede pasar a cuál
TRANSICIONES = {
    "pendiente": ["revision", "rechazado"],
    "revision": ["procesando", "pendiente", "rechazado", "reembolsado"],
    "procesando": ["entregado", "reembolsado"],
    "entregado": ["reembolsado"],
    "rechazado": ["pendiente"],
    "reembolsado": [],
}


@bp.route("/entrar", methods=["GET", "POST"])
@limite("entrar", 5, 900)
def entrar():
    configurada = len(current_app.config["ADMIN_PASSWORD"]) >= 10
    if request.method == "POST":
        if clave_correcta(request.form.get("clave", ""), current_app.config["ADMIN_PASSWORD"]):
            session.clear()
            session.permanent = True
            session["admin"] = True
            return redirect(url_for("admin.pedidos"))
        flash("Contraseña incorrecta.", "error")
    return render_template("admin/entrar.html", configurada=configurada)


@bp.post("/salir")
def salir():
    session.clear()
    return redirect(url_for("admin.entrar"))


@bp.get("/")
@solo_admin
def pedidos():
    filtro = request.args.get("estado", "")
    base = ("SELECT p.*, (SELECT COUNT(*) FROM pedidos o WHERE o.referencia = p.referencia"
            " AND p.referencia <> '') AS repetida FROM pedidos p")
    if filtro in TRANSICIONES:
        lista = db.todos(base + " WHERE p.estado = ? ORDER BY p.id DESC LIMIT 200", (filtro,))
    else:
        lista = db.todos(base + " ORDER BY p.id DESC LIMIT 200")
    resumen = db.uno(
        "SELECT COUNT(*) AS n, COALESCE(SUM(precio), 0) AS ventas, COALESCE(SUM(precio - costo), 0) AS margen"
        " FROM pedidos WHERE estado = 'entregado'"
    )
    por_atender = db.uno("SELECT COUNT(*) AS n FROM pedidos WHERE estado IN ('revision', 'procesando')")["n"]
    return render_template("admin/pedidos.html", pedidos=lista, filtro=filtro, resumen=resumen,
                           por_atender=por_atender, transiciones=TRANSICIONES)


@bp.post("/pedidos/<int:pid>")
@solo_admin
def actualizar(pid):
    pedido = db.uno("SELECT * FROM pedidos WHERE id = ?", (pid,))
    if not pedido:
        abort(404)
    nuevo = request.form.get("estado", "")
    if nuevo not in TRANSICIONES[pedido["estado"]]:
        flash("Ese cambio de estado no está permitido. Recarga la lista.", "error")
    else:
        db.ejecutar(
            "UPDATE pedidos SET estado = ?, nota = ?, actualizado = ? WHERE id = ? AND estado = ?",
            (nuevo, request.form.get("nota", "").strip()[:200], db.ahora(), pid, pedido["estado"]),
        )
        db.guardar()
        flash(f"Pedido {pedido['codigo']} actualizado.", "ok")
    return redirect(url_for("admin.pedidos"))


def entero(nombre, minimo=1, maximo=10_000_000):
    valor = request.form.get(nombre, "").strip()
    if re.fullmatch(r"[0-9]{1,8}", valor) and minimo <= int(valor) <= maximo:
        return int(valor)
    return None


@bp.route("/paquetes", methods=["GET", "POST"])
@solo_admin
def paquetes():
    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()[:40]
        diamantes, precio, costo = entero("diamantes", 0), entero("precio", 0), entero("costo", 0)
        categoria = request.form.get("categoria")
        descripcion = request.form.get("descripcion", "").strip()[:140]
        marcas = (int("destacado" in request.form), int("activo" in request.form))
        if not nombre or categoria not in ("diamantes", "objetos") or None in (diamantes, precio, costo):
            flash("Revisa el nombre y los números (sin puntos ni signos).", "error")
        else:
            campos = (nombre, diamantes, precio, costo, *marcas, categoria, descripcion)
            pid = entero("id")
            if pid:
                db.ejecutar("UPDATE paquetes SET nombre=?, diamantes=?, precio=?, costo=?, destacado=?,"
                            " activo=?, categoria=?, descripcion=? WHERE id=?", (*campos, pid))
            else:
                db.ejecutar("INSERT INTO paquetes (nombre, diamantes, precio, costo, destacado, activo, categoria,"
                            " descripcion) VALUES (?,?,?,?,?,?,?,?)", campos)
            db.guardar()
            flash("Paquete guardado.", "ok")
        return redirect(url_for("admin.paquetes"))
    return render_template("admin/paquetes.html",
                           paquetes=db.todos("SELECT * FROM paquetes ORDER BY categoria, diamantes, id"))


@bp.route("/ajustes", methods=["GET", "POST"])
@solo_admin
def ajustes():
    if request.method == "POST":
        valores = {k: re.sub(r"[\s\-]", "", request.form.get(k, "")) for k in ("whatsapp", "nequi", "daviplata")}
        if any(v and not re.fullmatch(r"3[0-9]{9}", v) for v in valores.values()):
            flash("Los números deben ser celulares colombianos de 10 dígitos (sin +57).", "error")
        else:
            valores["titular"] = request.form.get("titular", "").strip()[:60]
            for clave, valor in valores.items():
                db.ejecutar("UPDATE ajustes SET valor = ? WHERE clave = ?", (valor, clave))
            db.guardar()
            flash("Datos guardados.", "ok")
        return redirect(url_for("admin.ajustes"))
    return render_template("admin/ajustes.html", a=db.ajustes())


@bp.get("/soporte")
@solo_admin
def soporte():
    chats = db.todos(
        "SELECT c.*, (SELECT texto FROM mensajes m WHERE m.chat_id = c.id AND m.autor = 'cliente'"
        " ORDER BY m.id DESC LIMIT 1) AS ultimo, (SELECT autor FROM mensajes m WHERE m.chat_id = c.id"
        " ORDER BY m.id DESC LIMIT 1) AS ultimo_autor FROM chats c WHERE c.estado = 'humano'"
        " ORDER BY c.actualizado DESC LIMIT 100"
    )
    return render_template("admin/soporte.html", chats=chats)


@bp.route("/soporte/<int:cid>", methods=["GET", "POST"])
@solo_admin
def chat(cid):
    actual = db.uno("SELECT * FROM chats WHERE id = ?", (cid,))
    if not actual:
        abort(404)
    if request.method == "POST":
        texto = request.form.get("texto", "").strip()[:500]
        if request.form.get("accion") == "cerrar":
            agregar(cid, "soporte", "Cerramos este chat. Si necesitas algo más, abre uno nuevo.")
            db.ejecutar("UPDATE chats SET estado = 'cerrado' WHERE id = ?", (cid,))
        elif texto and actual["estado"] == "humano":
            agregar(cid, "soporte", texto)
        db.guardar()
        return redirect(url_for("admin.chat", cid=cid))
    mensajes = db.todos("SELECT * FROM mensajes WHERE chat_id = ? ORDER BY id", (cid,))
    return render_template("admin/chat.html", chat=actual, mensajes=mensajes)


@bp.route("/asistente", methods=["GET", "POST"])
@solo_admin
def asistente():
    if request.method == "POST":
        if request.form.get("accion") == "probar":
            if not ia.activa():
                flash("Falta la variable GEMINI_API_KEY en Render.", "error")
            else:
                try:
                    flash(f"La IA respondió: {ia.probar()[:200]}", "ok")
                except ia.FalloIA as e:
                    flash(f"No funcionó. {e}.", "error")
        else:
            db.ejecutar("UPDATE ajustes SET valor = ? WHERE clave = 'ia_info'",
                        (request.form.get("ia_info", "").strip()[:4000],))
            db.guardar()
            flash("Información guardada.", "ok")
        return redirect(url_for("admin.asistente"))
    return render_template("admin/asistente.html", info=db.ajustes().get("ia_info", ""),
                           activa=ia.activa(), modelo=current_app.config["GEMINI_MODEL"])

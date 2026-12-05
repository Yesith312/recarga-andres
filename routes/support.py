"""Chat de soporte: primero responde el bot y luego, si hace falta, una persona desde el panel."""
import secrets
from urllib.parse import quote

from flask import Blueprint, abort, request

import bot
import db
import ia
from security import limite

bp = Blueprint("support", __name__, url_prefix="/soporte")
SALUDO = "Hola, soy el asistente automático de Recarga Andrés. Pregúntame por precios, pagos o envíame tu código RA- para ver tu pedido."
TRASPASO = "Pasé tu chat a soporte. Una persona te responderá aquí cuando esté disponible. Si prefieres, continúa por WhatsApp."


def agregar(chat_id, autor, texto):
    momento = db.ahora()
    db.ejecutar("INSERT INTO mensajes (chat_id, autor, texto, creado) VALUES (?,?,?,?)",
                (chat_id, autor, texto, momento))
    db.ejecutar("UPDATE chats SET actualizado = ? WHERE id = ?", (momento, chat_id))


def chat_actual(crear=False):
    token = request.form.get("token", "")
    chat = db.uno("SELECT * FROM chats WHERE token = ?", (token,)) if token else None
    if chat and chat["estado"] != "cerrado":
        return chat
    if not crear:
        return chat
    token, momento = secrets.token_urlsafe(24), db.ahora()
    db.ejecutar("INSERT INTO chats (token, estado, creado, actualizado) VALUES (?, 'bot', ?, ?)",
                (token, momento, momento))
    chat = db.uno("SELECT * FROM chats WHERE token = ?", (token,))
    agregar(chat["id"], "bot", SALUDO)
    return chat


def pasar_a_persona(chat):
    if chat["estado"] == "bot":
        db.ejecutar("UPDATE chats SET estado = 'humano' WHERE id = ?", (chat["id"],))
        agregar(chat["id"], "bot", TRASPASO)


def vista(chat_id):
    chat = db.uno("SELECT * FROM chats WHERE id = ?", (chat_id,))
    mensajes = db.todos("SELECT autor, texto FROM mensajes WHERE chat_id = ? ORDER BY id", (chat_id,))
    enlace, numero = "", db.ajustes().get("whatsapp")
    if numero and chat["estado"] == "humano":
        propios = [m["texto"] for m in mensajes if m["autor"] == "cliente"][-4:]
        resumen = f"Hola, necesito soporte (chat #{chat['id']}). " + " | ".join(propios)
        enlace = f"https://wa.me/57{numero}?text={quote(resumen[:600])}"
    return {"ia": ia.activa(), "token": chat["token"], "estado": chat["estado"], "whatsapp": enlace,
            "mensajes": [{"autor": m["autor"], "texto": m["texto"]} for m in mensajes]}


@bp.post("/abrir")
@limite("abrir", 20, 600)
def abrir():
    chat = chat_actual(crear=True)
    db.guardar()
    return vista(chat["id"])


@bp.post("/leer")
def leer():
    chat = chat_actual()
    if not chat:
        abort(404)
    return vista(chat["id"])


@bp.post("/mensaje")
@limite("mensaje", 30, 300)
def mensaje():
    texto = request.form.get("texto", "").strip()[:500]
    if not texto:
        abort(400)
    chat = chat_actual(crear=True)
    if db.uno("SELECT COUNT(*) AS n FROM mensajes WHERE chat_id = ?", (chat["id"],))["n"] >= 200:
        abort(429)
    agregar(chat["id"], "cliente", texto)
    db.guardar()  # no dejar la base bloqueada mientras se consulta la IA
    if chat["estado"] == "bot":
        if bot.pide_persona(texto):
            pasar_a_persona(chat)
        elif not (ia.activa() and request.form.get("ia") == "si" and con_ia(chat, texto)):
            con_reglas(chat, texto)
    db.guardar()
    return vista(chat["id"])


def con_ia(chat, texto):
    """Devuelve False si la IA falla, para que respondan las reglas."""
    estado = bot.estado_de_pedido(texto)
    if estado:  # el estado de un pedido sale directo de la base, sin pasar por Google
        agregar(chat["id"], "bot", estado)
        return True
    mensajes = db.todos("SELECT autor, texto FROM mensajes WHERE chat_id = ? ORDER BY id", (chat["id"],))
    # las respuestas con estados de pedidos no se envían a Google
    mensajes = [m for m in mensajes if not m["texto"].startswith("Tu pedido RA-")]
    try:
        respuesta, persona = ia.responder(mensajes)
    except ia.FalloIA:
        return False
    if persona:
        pasar_a_persona(chat)
    else:
        agregar(chat["id"], "bot", respuesta)
    return True


def con_reglas(chat, texto):
    respuesta, persona = bot.responder(texto)
    if respuesta is None:
        # dos mensajes seguidos sin entender: mejor que atienda una persona
        previo = db.uno("SELECT texto FROM mensajes WHERE chat_id = ? AND autor = 'bot' ORDER BY id DESC LIMIT 1",
                        (chat["id"],))
        no_entendi = "No entendí bien. Prueba con otras palabras o toca \"Hablar con una persona\"."
        if previo and previo["texto"] == no_entendi:
            persona = True
        else:
            agregar(chat["id"], "bot", no_entendi)
    elif respuesta:
        agregar(chat["id"], "bot", respuesta)
    if persona:
        pasar_a_persona(chat)


@bp.post("/persona")
@limite("persona", 10, 600)
def persona():
    chat = chat_actual(crear=True)
    pasar_a_persona(chat)
    db.guardar()
    return vista(chat["id"])

"""Asistente de soporte por reglas: responde lo común y detecta cuándo pasar a una persona."""
import re
import unicodedata

import db
from contenido import PREGUNTAS

# (clave de la pregunta, palabras que la activan). El orden importa.
REGLAS = [
    ("pase", r"\bpase\b|booyah"),
    ("reembolso", r"reembols|devol"),
    ("error", r"id (mal|errad|equivoc)|equivoque|me confundi"),
    ("clave", r"contrasena|clave|password"),
    ("verificar", r"verific|siambhau"),
    ("id", r"\bid\b"),
    ("pago", r"pag(o|ar|ue)|nequi|daviplata|comprobante|referencia"),
    ("tiempo", r"demora|tarda|cuanto tiempo|no (me )?ha llegado|no llego"),
    ("seguimiento", r"estado|mi pedido|seguimiento"),
    ("correo", r"correo|email"),
    ("menores", r"menor de edad|soy menor"),
    ("oficial", r"oficial|garena|confiable"),
]
PIDE_PERSONA = r"persona|asesor|humano|agente|alguien real|estafa|reclamo"


def normalizar(texto):
    plano = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in plano if unicodedata.category(c) != "Mn")


def estado_de_pedido(texto):
    """Si el texto trae un código RA-, devuelve la frase con su estado."""
    codigo = re.search(r"\bra-[a-z0-9]{10}\b", normalizar(texto))
    if not codigo:
        return ""
    pedido = db.uno("SELECT codigo, estado, paquete_nombre, nota FROM pedidos WHERE codigo = ?",
                    (codigo.group().upper(),))
    if not pedido:
        return "No encontré ese código. Revísalo y escríbelo completo."
    from app import ESTADOS
    nota = f" Mensaje: {pedido['nota']}" if pedido["nota"] else ""
    return f"Tu pedido {pedido['codigo']} ({pedido['paquete_nombre']}) está en: {ESTADOS[pedido['estado']]}.{nota}"


def pide_persona(texto):
    return bool(re.search(PIDE_PERSONA, normalizar(texto)))


def responder(texto):
    """Devuelve (respuesta, pasar_a_persona)."""
    t = normalizar(texto)
    if re.search(PIDE_PERSONA, t):
        return "", True
    estado = estado_de_pedido(texto)
    if estado:
        return estado, False
    if re.search(r"precio|cuanto (vale|valen|cuesta|cuestan)", t):
        filas = db.todos("SELECT nombre, precio FROM paquetes WHERE activo = 1 AND precio > 0 ORDER BY categoria, precio")
        from app import pesos
        return "Precios actuales: " + "; ".join(f"{f['nombre']} {pesos(f['precio'])}" for f in filas) + ".", False
    respuestas = {k: r for k, _, r in PREGUNTAS}
    for clave, patron in REGLAS:
        if re.search(patron, t):
            return respuestas[clave], False
    if re.search(r"\b(hola|buenas|buenos dias)\b", t):
        return "Hola. Puedo ayudarte con precios, pagos, tu ID o el estado de un pedido. ¿Qué necesitas?", False
    return None, False

"""Consulta del nombre de la cuenta por ID en el servicio SiamBhau (externo, no oficial de Garena)."""
import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request

from flask import current_app

_cache = {}  # jugador_id -> (momento, resultado)


class NoDisponible(Exception):
    """El servicio no respondió o rechazó la consulta (clave, cuota, caída)."""


def activo():
    return bool(current_app.config["SIAMBHAU_KEY"])


def _pedir(jugador_id, region):
    consulta = urllib.parse.urlencode(
        {"uid": jugador_id, "region": region, "key": current_app.config["SIAMBHAU_KEY"]}
    )
    url = f"{current_app.config['SIAMBHAU_URL'].rstrip('/')}/freefireinfo/bhau?{consulta}"
    try:
        peticion = urllib.request.Request(url, headers={"User-Agent": "RecargaAndres/2"})
        with urllib.request.urlopen(peticion, timeout=8) as r:
            return json.loads(r.read(1_000_000))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {}
        logging.warning("SiamBhau respondió %s", e.code)  # nunca registrar la URL: lleva la clave
        raise NoDisponible from None
    except (OSError, ValueError) as e:
        logging.warning("SiamBhau no disponible: %s", type(e).__name__)
        raise NoDisponible from None


def _texto(valor):
    return str(valor)[:40] if isinstance(valor, (str, int)) else ""


def buscar(jugador_id):
    """Devuelve los datos de la cuenta, o None si no aparece en ninguna región configurada."""
    if not activo():
        raise NoDisponible
    guardado = _cache.get(jugador_id)
    if guardado and time.monotonic() - guardado[0] < 600:
        return guardado[1]
    fallo = False
    for region in current_app.config["SIAMBHAU_REGIONS"]:
        try:
            datos = _pedir(jugador_id, region)
        except NoDisponible:
            fallo = True
            continue
        basico = datos.get("basicInfo") if isinstance(datos, dict) else None
        if isinstance(basico, dict) and basico.get("nickname"):
            clan = datos.get("clanBasicInfo")
            cuenta = {
                "nombre": _texto(basico["nickname"]),
                "nivel": _texto(basico.get("level", "")),
                "region": _texto(basico.get("region") or region),
                "likes": _texto(basico.get("liked", "")),
                "clan": _texto(clan.get("clanName", "")) if isinstance(clan, dict) else "",
            }
            if len(_cache) > 500:
                _cache.clear()
            _cache[jugador_id] = (time.monotonic(), cuenta)
            return cuenta
    if fallo:
        raise NoDisponible
    return None


def limpiar_cache():
    _cache.clear()

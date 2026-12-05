import os
import secrets
from datetime import timedelta


class Config:
    def __init__(self):
        on_render = bool(os.environ.get("RENDER"))
        self.SECRET_KEY = os.environ.get("SECRET_KEY")
        if not self.SECRET_KEY:
            if on_render:
                raise RuntimeError("Falta la variable SECRET_KEY")
            self.SECRET_KEY = secrets.token_hex(32)
        self.ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
        self.DATABASE_URL = os.environ.get("DATABASE_URL", "")
        if on_render and not self.DATABASE_URL:
            raise RuntimeError("Falta DATABASE_URL (conecta la base de datos de Render)")
        self.SQLITE_PATH = os.environ.get("SQLITE_PATH", "recarga.db")
        self.SIAMBHAU_KEY = os.environ.get("SIAMBHAU_KEY", "").strip()
        self.SIAMBHAU_URL = os.environ.get("SIAMBHAU_URL", "http://siambhau69.eu.cc")
        regiones = os.environ.get("SIAMBHAU_REGIONS", "SAC,US,NA")
        self.SIAMBHAU_REGIONS = [r.strip().upper() for r in regiones.split(",") if r.strip()]
        self.GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
        self.GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
        self.GEMINI_MAX_DIA = int(os.environ.get("GEMINI_MAX_DIA", "300"))
        self.SESSION_COOKIE_HTTPONLY = True
        self.SESSION_COOKIE_SAMESITE = "Lax"
        self.SESSION_COOKIE_SECURE = on_render
        self.PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
        self.MAX_CONTENT_LENGTH = 64 * 1024

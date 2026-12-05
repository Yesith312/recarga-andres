import os
import re
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ia  # noqa: E402
import siambhau  # noqa: E402
from app import create_app  # noqa: E402
from security import reiniciar_limites  # noqa: E402


class TiendaTest(unittest.TestCase):
    def setUp(self):
        reiniciar_limites()
        self.dir = tempfile.TemporaryDirectory()
        self.app = create_app({"SQLITE_PATH": f"{self.dir.name}/t.db", "DATABASE_URL": "",
                               "ADMIN_PASSWORD": "clave-de-prueba-123", "TESTING": True})
        self.c = self.app.test_client()
        self.app.config["SIAMBHAU_KEY"] = "clave-falsa"
        siambhau.limpiar_cache()
        parche = mock.patch.object(siambhau, "_pedir", side_effect=self.falso)
        parche.start()
        self.addCleanup(parche.stop)
        self.caido = False

    def falso(self, jugador_id, region):
        if self.caido:
            raise siambhau.NoDisponible
        if jugador_id == "000000000":
            return {}
        return {"basicInfo": {"nickname": "NombreReal", "level": 50, "region": region}}

    def verificar(self, jugador_id="123456789"):
        return self.post("/verificar", jugador_id=jugador_id)

    def tearDown(self):
        self.dir.cleanup()

    def post(self, url, desde="/consultar", **datos):
        html = self.c.get(desde).get_data(as_text=True)
        datos["csrf"] = re.search(r'name="csrf" value="([^"]+)"', html).group(1)
        return self.c.post(url, data=datos)

    def entrar(self):
        return self.post("/admin/entrar", "/admin/entrar", clave="clave-de-prueba-123")

    def configurar(self):
        self.entrar()
        self.post("/admin/ajustes", "/admin/ajustes", whatsapp="3000000000", nequi="3000000000",
                  daviplata="", titular="Prueba")

    def pedir(self, **cambios):
        datos = dict(paquete="1", jugador_id="123456789", correo="cliente@ejemplo.com",
                     metodo="nequi", acepto="si", confirmo="si")
        if "verificacion" not in cambios:
            datos["verificacion"] = self.verificar().get_json().get("token", "")
        datos.update(cambios)
        return self.post("/pedido", **datos)

    def test_paginas(self):
        for url in ("/", "/consultar", "/terminos", "/privacidad", "/salud", "/preguntas", "/admin/entrar"):
            self.assertEqual(self.c.get(url).status_code, 200, url)
        self.assertEqual(self.c.get("/pedido/RA-NOEXISTE").status_code, 404)

    def test_sin_pagos_configurados_no_vende(self):
        self.assertEqual(self.pedir().status_code, 422)

    def test_csrf_y_admin_protegido(self):
        self.assertEqual(self.c.post("/pedido", data={}).status_code, 400)
        for url in ("/admin/", "/admin/paquetes", "/admin/ajustes"):
            self.assertEqual(self.c.get(url).status_code, 302)

    def test_datos_invalidos(self):
        self.configurar()
        for cambio in ({"jugador_id": "abc"}, {"paquete": "999"}, {"paquete": "²"},
                       {"metodo": "daviplata"}, {"acepto": ""}, {"correo": "malo"}, {"confirmo": ""},
                       {"verificacion": "falsa"}, {"jugador_id": "987654321", "verificacion": ""},
                       {"paquete": "7"}):
            reiniciar_limites()
            self.assertEqual(self.pedir(**cambio).status_code, 422, cambio)

    def test_flujo_completo(self):
        self.configurar()
        r = self.pedir()
        self.assertEqual(r.status_code, 302)
        url = r.headers["Location"]
        self.assertIn("Esperando pago", self.c.get(url).get_data(as_text=True))
        self.post(url + "/pago", url, referencia="M123456")
        self.assertIn("Verificando pago", self.c.get(url).get_data(as_text=True))
        # no se puede saltar directo a entregado
        self.post("/admin/pedidos/1", "/admin/", estado="entregado")
        self.assertIn("Verificando pago", self.c.get(url).get_data(as_text=True))
        for estado in ("procesando", "entregado"):
            self.post("/admin/pedidos/1", "/admin/", estado=estado)
        self.assertIn("Entregado", self.c.get(url).get_data(as_text=True))
        self.assertIn("$500", self.c.get("/admin/").get_data(as_text=True))

    def test_paquetes(self):
        self.entrar()
        self.post("/admin/paquetes", "/admin/paquetes", nombre="Nuevo", diamantes="50", precio="2500",
                  costo="2000", activo="on", categoria="objetos", descripcion="Prueba")
        self.assertIn("Nuevo", self.c.get("/").get_data(as_text=True))

    def test_limite_de_intentos(self):
        codigos = [self.post("/admin/entrar", "/admin/entrar", clave="mala").status_code for _ in range(6)]
        self.assertEqual(codigos[-1], 429)

    def test_verificacion(self):
        self.assertEqual(self.verificar().get_json()["cuenta"]["nombre"], "NombreReal")
        self.assertEqual(self.verificar("000000000").get_json()["estado"], "no_encontrada")
        token = self.verificar().get_json()["token"]
        self.configurar()
        self.assertEqual(self.pedir(jugador_id="555555555", verificacion=token).status_code, 422)

    def test_servicio_caido_permite_pedido_marcado(self):
        self.configurar()
        self.caido = True
        r = self.pedir()
        self.assertEqual(r.status_code, 302)
        self.assertIn("sin verificación automática", self.c.get("/admin/").get_data(as_text=True))

    def test_chat(self):
        d = self.post("/soporte/mensaje", texto="¿Cuánto se demora?").get_json()
        self.assertEqual(d["estado"], "bot")
        t = d["token"]
        d = self.post("/soporte/mensaje", token=t, texto="quiero hablar con una persona").get_json()
        self.assertEqual(d["estado"], "humano")
        self.entrar()
        self.assertIn("Por responder", self.c.get("/admin/soporte").get_data(as_text=True))
        self.post("/admin/soporte/1", "/admin/soporte/1", texto="Hola, soy soporte", accion="responder")
        d = self.post("/soporte/leer", token=t).get_json()
        self.assertEqual(d["mensajes"][-1], {"autor": "soporte", "texto": "Hola, soy soporte"})
        self.assertEqual(self.post("/soporte/leer", token="otro").status_code, 404)

    def test_bot_dos_dudas_pasan_a_persona(self):
        t = self.post("/soporte/mensaje", texto="xyz").get_json()["token"]
        self.assertEqual(self.post("/soporte/mensaje", token=t, texto="qwerty").get_json()["estado"], "humano")

    def test_ia(self):
        self.app.config["GEMINI_API_KEY"] = "falsa"
        with mock.patch.object(ia, "_llamar", return_value="Respuesta de la IA") as llamada:
            sin = self.post("/soporte/mensaje", texto="como pago").get_json()
            self.assertFalse(llamada.called)  # sin autorización no se envía nada
            self.post("/soporte/mensaje", token=sin["token"], ia="si",
                      texto="mi correo es a@b.com y mi id 123 456 789")
            enviado = str(llamada.call_args)
            self.assertNotIn("a@b.com", enviado)
            self.assertNotIn("123 456 789", enviado)
        with mock.patch.object(ia, "_llamar", return_value="[PERSONA]"):
            d = self.post("/soporte/mensaje", token=sin["token"], ia="si", texto="me cobraron doble").get_json()
        self.assertEqual(d["estado"], "humano")

    def test_ia_caida_usa_reglas(self):
        self.app.config["GEMINI_API_KEY"] = "falsa"
        with mock.patch.object(ia, "_llamar", side_effect=ia.FalloIA("x")):
            d = self.post("/soporte/mensaje", ia="si", texto="como pago").get_json()
        self.assertIn("Nequi", d["mensajes"][-1]["texto"])

    def test_panel_asistente(self):
        self.entrar()
        self.post("/admin/asistente", "/admin/asistente", accion="guardar", ia_info="Horario de prueba")
        self.assertIn("Horario de prueba", self.c.get("/admin/asistente").get_data(as_text=True))
        with self.app.app_context():
            self.assertIn("Horario de prueba", ia.instrucciones())


class MigracionTest(unittest.TestCase):
    def test_base_de_la_version_1(self):
        with tempfile.TemporaryDirectory() as d:
            con = sqlite3.connect(f"{d}/v1.db")
            with open(os.path.join(os.path.dirname(__file__), "esquema_v1.sql"), encoding="utf-8") as f:
                con.executescript(f.read().replace("{pk}", "INTEGER PRIMARY KEY AUTOINCREMENT"))
            con.execute("INSERT INTO paquetes (nombre, diamantes, precio, costo) VALUES ('Mío', 100, 5000, 4000)")
            con.commit()
            con.close()
            config = {"SQLITE_PATH": f"{d}/v1.db", "DATABASE_URL": ""}
            create_app(config)
            html = create_app(config).test_client().get("/").get_data(as_text=True)
            self.assertIn("Mío", html)
            self.assertEqual(html.count("<strong>Pase Booyah</strong>"), 1)


if __name__ == "__main__":
    unittest.main()

import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402
from security import reiniciar_limites  # noqa: E402


class TiendaTest(unittest.TestCase):
    def setUp(self):
        reiniciar_limites()
        self.dir = tempfile.TemporaryDirectory()
        self.app = create_app({"SQLITE_PATH": f"{self.dir.name}/t.db", "DATABASE_URL": "",
                               "ADMIN_PASSWORD": "clave-de-prueba-123", "TESTING": True})
        self.c = self.app.test_client()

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
        datos = dict(paquete="1", jugador_id="123456789", apodo="Jugador", whatsapp="+57 300 000 0000",
                     metodo="nequi", acepto="si")
        datos.update(cambios)
        return self.post("/pedido", **datos)

    def test_paginas(self):
        for url in ("/", "/consultar", "/terminos", "/privacidad", "/salud", "/admin/entrar"):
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
                       {"metodo": "daviplata"}, {"acepto": ""}, {"whatsapp": "123"}):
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
                  costo="2000", activo="on")
        self.assertIn("Nuevo", self.c.get("/").get_data(as_text=True))

    def test_limite_de_intentos(self):
        codigos = [self.post("/admin/entrar", "/admin/entrar", clave="mala").status_code for _ in range(6)]
        self.assertEqual(codigos[-1], 429)


if __name__ == "__main__":
    unittest.main()

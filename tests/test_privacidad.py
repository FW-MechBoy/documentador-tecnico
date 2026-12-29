"""Lo que se tapa en textos y capturas."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

from documentador import momentos, privacidad, rutas, visor
from tests.base import ConTema


class Privacidad(ConTema):
    def test_capturas_y_transcripcion(self):
        cuadros = self.dir / "trabajo" / "Demo" / "v1" / "frames"
        with Image.open(privacidad.preparar_captura(cuadros, self.dir, 1)) as img:
            self.assertEqual(img.getpixel((30, 20)), (0, 0, 0))
            self.assertEqual(img.getpixel((150, 80)), (255, 255, 255))
        self.assertNotIn("192.0.2.10", str(momentos.momentos("Demo", "v1")))

    def test_recorta_y_tapa_la_etiqueta(self):
        tema = self.dir / "trabajo" / "Demo"
        privacidad.preparar_captura(tema / "v1" / "frames", self.dir, 1)
        (tema / "pantalla.json").write_text('{"recorte": [0, 10, 200, 90], "tapar": [[150, 60, 190, 70]]}', encoding="utf-8")
        with Image.open(privacidad.preparar_captura(tema / "v1" / "frames", self.dir, 1)) as img:
            self.assertEqual(img.size, (200, 80))
            self.assertEqual(img.getpixel((160, 65)), (0, 0, 0))

    def test_tapa_lo_que_ve_una_sola_lectura(self):
        lecturas = [[(10, 10, 60, 30, "192.0.2.10")], [(100, 60, 150, 80, "192.0.2.11")]]
        with patch.object(privacidad, "leer_textos", side_effect=lecturas):
            img = privacidad.tapar(Image.new("RGB", (200, 100), "white"), None)
        self.assertEqual([img.getpixel(p) for p in ((30, 20), (120, 70), (80, 45))], [(0, 0, 0)] * 2 + [(255, 255, 255)])

    def test_usuarios_y_claves(self):
        for s in (
            "--id=Demo",
            "--ap=Clave",
            "ap = Clave",
            "user: demo",
            "El parámetro '--ap' con el valor <X>",
            "Enter the username",
            "Open the account page",
            "nombre@ejemplo.com",
        ):
            self.assertRegex(s, privacidad.SECRETO)
        for s in ("Abrir el mapa", "Elegir la opción Exportar", "Rapidez: alta"):
            self.assertNotRegex(s, privacidad.SECRETO)

    def test_no_se_lleva_la_accion_que_sigue(self):
        for texto, limpio in (
            ("Ingresar el usuario y hacer clic en Guardar", "Ingresar el <dato> y hacer clic en Guardar"),
            ("Enter the password and click Save", "Enter the <dato> and click Save"),
            ("Contraseña: sol y mar", "<dato>"),
            ("La clave es sol y luna", "La <dato>"),
            ("Escribir la clave y elegir el usuario ana", "Escribir la <dato> y elegir el <dato>"),
        ):
            self.assertEqual(privacidad.filtrar(texto), limpio)

    def test_un_nombre_agregado_vale_enseguida(self):
        with tempfile.TemporaryDirectory() as d:
            lista = Path(d) / "patrones.txt"
            with patch.object(rutas, "PATRONES", lista):
                lista.write_text("# sin nombres\n", encoding="utf-8")
                self.assertFalse(privacidad.es_sensible("Abrir equipo-demo"))
                lista.write_text("equipo-demo\n", encoding="utf-8")
                os.utime(lista, (1, 1))
                self.assertTrue(privacidad.es_sensible("Abrir Equipo-Demo"))

    def test_contraste_no_cambia_colores(self):
        lisa = Image.new("RGB", (400, 200), (236, 242, 255))
        lisa.paste((0, 0, 0), (10, 10, 30, 30))  # medio por ciento de la pantalla
        self.assertEqual(privacidad.realzar(lisa).getpixel((200, 100)), (236, 242, 255))
        gris = Image.new("RGB", (400, 200), (200, 200, 200))
        gris.paste((60, 60, 60), (0, 0, 200, 200))
        r, g, b = privacidad.realzar(gris).getpixel((300, 100))
        self.assertTrue(r == g == b > 240)

    def test_el_visor_no_cambia_colores(self):
        carpeta = self.dir / "trabajo" / "Demo" / "v1"
        Image.new("RGB", (640, 360), (236, 242, 255)).save(carpeta / "frames" / "f_00001.jpg")
        visor.armar(carpeta)
        with Image.open(carpeta / "visor" / "t_00001.jpg") as img:
            for obtenido, esperado in zip(img.getpixel((200, 100)), (236, 242, 255), strict=True):
                self.assertAlmostEqual(obtenido, esperado, delta=6)


class OCR(unittest.TestCase):
    def test_tapa_una_direccion_real(self):
        img = Image.new("RGB", (640, 200), "white")
        ImageDraw.Draw(img).text((40, 80), "192.0.2.10", fill="black", font_size=32)
        self.assertEqual(privacidad.tapar(img, img.copy()).getpixel((42, 95)), (0, 0, 0))
        self.assertEqual(img.getpixel((600, 20)), (255, 255, 255))


if __name__ == "__main__":
    unittest.main()

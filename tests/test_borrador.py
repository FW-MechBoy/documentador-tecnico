"""Borrador editable: guardado, bloqueos antes de generar y zonas a tapar."""

import unittest
from unittest.mock import patch

from docx import Document
from PIL import Image

from documentador import borrador, comun, exportar, manual_docx
from tests.base import ConTema


class Borrador(ConTema):
    def setUp(self):
        super().setUp()
        self.ed = self.crear_borrador()

    def test_desde_ia(self):
        self.assertEqual([p["titulo"] for p in self.ed["procesos"]], ["Uno", "Dos"])
        self.assertEqual(self.ed["pendientes"], ["Falló algo"])
        self.assertEqual(borrador.claves(self.ed), ["v1/1", "v1/2", "v2/1"])
        self.assertEqual(borrador.leer("Demo"), self.ed)

    def test_rechaza_formas_invalidas(self):
        for cambio in (
            {"perfil": "x"},
            {"procesos": "x"},
            {"capturas": {"../x": {}}},
            {"capturas": {"v1/1": {"tapar": [[5, 5, 1, 1]]}}},
            {"procesos": [{"pasos": [{"video": "../v1", "cuadro": 1}]}]},
            {"procesos": [{"pasos": [{"video": "v1", "cuadro": True}]}]},
        ):
            with self.assertRaises(ValueError, msg=str(cambio)):
                borrador.guardar("Demo", dict(self.ed, **cambio))
        self.assertEqual(borrador.leer("Demo"), self.ed)

    def test_revisar_ubica_el_problema(self):
        p = self.ed["procesos"][0]
        p["pasos"][1]["accion"] = "Entrar a 192.0.2.10 y seguir"
        p["titulo"] = ""
        self.ed["procesos"][1]["pasos"][0]["incluir"] = False
        r = {(x["campo"], x["tipo"]): x for x in borrador.revisar(self.ed)}
        self.assertEqual(r["accion", "sensible"]["palabra"], "192.0.2.10")
        self.assertEqual(r["accion", "sensible"]["paso"], p["pasos"][1]["id"])
        self.assertIn(("titulo", "vacio"), r)
        self.assertIn(("pasos", "sin_pasos"), r)
        p["incluir"] = False
        self.assertNotIn(("titulo", "vacio"), {(x["campo"], x["tipo"]) for x in borrador.revisar(self.ed)})

    def test_idioma_del_manual(self):
        self.assertEqual(self.ed["idioma"], "es")
        viejo = {k: v for k, v in self.ed.items() if k != "idioma"}
        self.assertEqual(borrador.normalizar(viejo)["idioma"], "es")
        with self.assertRaises(ValueError):
            borrador.normalizar(dict(self.ed, idioma="fr"))
        self.assertEqual(borrador.nueva("Demo", idioma="en")["idioma"], "en")
        self.assertEqual(set(comun.PERFILES), set(comun.PERFILES_EN))

    @patch.object(exportar, "disponible", lambda: True)
    def test_no_genera_sin_mirar(self):
        with patch.object(borrador, "armar") as render:
            with self.assertRaisesRegex(ValueError, "Faltan mirar 3"):
                borrador.generar("Demo")
            self.ed["capturas"]["v1/1"] = {"tapar": [], "recuadros": [], "lista": True}
            self.assertFalse(
                borrador.guardar("Demo", self.ed)["capturas"]["v1/1"]["lista"],
                "no se puede aprobar una captura que nunca se mostró",
            )
            render.assert_not_called()

    @patch.object(exportar, "disponible", lambda: True)
    def test_genera_con_zonas(self):
        self.ed["procesos"][0]["pasos"] += self.ed["procesos"].pop()["pasos"]  # un proceso con pasos de dos videos
        self.ed["procesos"][0]["pasos"][1]["sin_captura"] = True
        self.ed["capturas"]["v1/1"] = {
            "tapar": [[100, 50, 120, 70]],
            "recuadros": [[130, 50, 150, 70]],
            "recorte": [90, 40, 190, 90],
        }
        self.aprobar(self.ed)

        def armar(destino):
            for extension in (".docx", ".pdf"):
                (destino / ("Manual" + extension)).write_bytes(b"x")
            (destino / "maquetacion.txt").write_text("peor hueco 7%", encoding="utf-8")

        with patch.object(borrador, "armar", side_effect=armar):
            nombre = borrador.generar("Demo")
        d = borrador.documento("Demo", nombre)
        datos = comun.leer(d / "fuente" / "datos.json")
        pasos = datos["procesos"][0]["pasos"]
        self.assertEqual([bool(s["archivo"]) for s in pasos], [True, False, True])
        with Image.open(d / "fuente" / "capturas" / pasos[0]["archivo"]) as im:
            self.assertEqual(im.size, (100, 50))
            self.assertEqual(im.getpixel((20, 20)), (0, 0, 0))
            self.assertEqual(im.getpixel((40, 10)), (220, 30, 30))
        with Image.open(d / "fuente" / "capturas" / pasos[2]["archivo"]) as im:
            self.assertEqual(im.getpixel((30, 20)), (0, 0, 0), "lo que tapa el OCR va al manual")
        self.assertEqual(borrador.documentos("Demo")[0]["hueco"], 7)
        manual_docx.armar(d, d / "Manual.docx")
        self.assertEqual(len(Document(d / "Manual.docx").inline_shapes), 2)

    @patch.object(exportar, "disponible", lambda: True)
    def test_imagen_cambiada_se_vuelve_a_mirar(self):
        self.aprobar(self.ed)
        Image.new("RGB", (200, 100), "gray").save(self.dir / "trabajo" / "Demo" / "v1" / "frames" / "f_00001.jpg")
        with patch.object(borrador, "armar"), self.assertRaisesRegex(ValueError, "Cambió la captura"):
            borrador.generar("Demo")
        self.assertEqual(list((borrador.carpeta("Demo") / "documentos").iterdir()), [], "no quedan restos de un intento fallido")

    def test_ruta_de_documentos(self):
        for n in ("../x", "Borrador-1", None):
            with self.assertRaises(ValueError):
                borrador.documento("Demo", n)

    @unittest.skipUnless(exportar.disponible(), "Requiere LibreOffice o Word")
    def test_docx_y_pdf(self):
        self.aprobar(self.ed)
        d = borrador.documento("Demo", borrador.generar("Demo"))
        self.assertTrue((d / "Manual - Demo.pdf").is_file())
        self.assertTrue((d / "Manual - Demo.docx").is_file())
        self.assertIsNotNone(borrador.documentos("Demo")[0]["paginas"])


if __name__ == "__main__":
    unittest.main()

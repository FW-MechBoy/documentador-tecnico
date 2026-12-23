"""La IA local, sin la IA: qué se acepta de su respuesta, los reintentos y lo que se reusa."""

import json
import os
import unittest
from contextlib import nullcontext
from unittest.mock import patch

from PIL import Image, ImageDraw

from documentador import analisis, borrador, comun, motor
from tests.base import ConTema, proceso


def nada(_):
    pass


class Analisis(ConTema):
    def setUp(self):
        super().setUp()
        self.respuesta = {"procesos": [proceso("Informe", 2)], "pendientes": ["Error anterior"]}

    def ia(self, **respuestas):
        """Reemplaza al motor: devuelve lo indicado en cada llamada."""
        p = patch.multiple(motor, engine=lambda _: nullcontext(1), analyze=unittest.mock.DEFAULT)
        analyze = p.start()["analyze"]
        self.addCleanup(p.stop)
        analyze.configure_mock(**respuestas)
        return analyze

    def test_rechaza_respuestas_invalidas(self):
        malas = [("cuadro", 7), ("cuadro", True), ("accion", "x" * 2000), ("accion", 5), ("epigrafe", "")]
        for campo, valor in malas:
            mala = json.loads(json.dumps(self.respuesta))
            mala["procesos"][0]["pasos"][0][campo] = valor
            with self.assertRaises(ValueError, msg=campo):
                analisis.normalizar(mala, [{"n": 1}, {"n": 2}])

    def test_tapa_datos_en_los_textos(self):
        self.respuesta["procesos"][0]["pasos"][0]["accion"] = "Abrir 192.0.2.10 en el navegador"
        limpia = analisis.normalizar(self.respuesta, [{"n": 2}])
        self.assertEqual(limpia["procesos"][0]["pasos"][0]["accion"], "Abrir <dato> en el navegador")

    def test_reusa_lo_ya_analizado(self):
        ia = self.ia(return_value=self.respuesta)
        for _ in range(2):
            datos = analisis.analizar_videos("Demo", "v1", "Infraestructura", nada)
        self.assertEqual(ia.call_count, 1)
        self.assertEqual(datos["v1"]["pendientes"], ["Error anterior"])
        self.assertIn("Tema: Demo.", str(ia.call_args))

    def test_varios_videos_en_un_borrador(self):
        self.ia(side_effect=[self.respuesta, {"procesos": [proceso("Segundo", 1)], "pendientes": ["Otro error"]}])
        datos = analisis.analizar_videos("Demo", ["v1", "v2"], "Infraestructura", nada)
        ed = borrador.desde_respuestas("Demo", datos, "Infraestructura")
        self.assertEqual([p["titulo"] for p in ed["procesos"]], ["Informe", "Segundo"])
        self.assertEqual(ed["pendientes"], ["Error anterior", "Otro error"])

    def test_bloque_invalido_queda_pendiente(self):
        self.ia(side_effect=[ValueError, ValueError, self.respuesta])
        with patch.object(analisis, "lotes", side_effect=lambda items: ([m] for m in items)):
            r = analisis.analizar("Demo", "v1", "Infraestructura", nada, 1)
        self.assertEqual(len(r["procesos"]), 1)
        self.assertIn("Revisar a mano", r["pendientes"][0])

    def test_sin_procedimientos(self):
        self.ia(return_value={"procesos": [], "pendientes": ["Falló"]})
        with self.assertRaisesRegex(ValueError, "Escribirlo yo"):
            analisis.analizar_videos("Demo", "v1", "Infraestructura", nada)

    def test_ingles(self):
        """En inglés: claves traducidas y un reintento si salió en español."""
        paso = {"action": "Open the 'Lista de tareas' menu", "frame": 1, "caption": "Menu"}
        cruda = {
            "title": "Export",
            "goal": "Export the report",
            "where": "Reports menu",
            "check": "The report opens",
            "steps": [paso],
        }
        bien = motor.al_formato({"processes": [cruda], "pending": []})
        self.assertEqual(bien["procesos"][0]["pasos"][0]["cuadro"], 1)
        self.assertFalse(analisis.en_espanol(bien))
        mal = json.loads(json.dumps(bien))
        mal["procesos"][0]["objetivo"] = "Generar el informe desde el menú"
        self.assertTrue(analisis.en_espanol(mal))
        ia = self.ia(side_effect=[mal, bien])
        r = analisis.analizar("Demo", "v1", "Backup", nada, 1, "en")
        self.assertEqual(ia.call_count, 2)
        self.assertEqual(r["procesos"][0]["objetivo"], "Export the report")
        self.assertEqual(ia.call_args[0][-1], "en")

    @unittest.skipUnless(os.getenv("PRUEBA_IA") == "1", "Requiere Ollama")
    def test_con_la_ia(self):
        casos = [
            (
                ["Informes > Exportar > PDF", "Informe PDF generado correctamente"],
                "[00:00-00:02] En Informes elegimos Exportar y seleccionamos el formato PDF.\n"
                "[00:02-00:04] Confirmamos que aparece el mensaje de informe generado correctamente.",
            ),
            (
                ["Reports > Export > PDF", "PDF report created successfully"],
                "[00:00-00:02] In Reports we choose Export and select the PDF format.\n"
                "[00:02-00:04] We check that the message says the report was created successfully.",
            ),
        ]
        carpeta = comun.material("Demo", "v1")
        for pantallas, narracion in casos:
            for n, texto in enumerate(pantallas, 1):
                img = Image.new("RGB", (640, 360), "white")
                ImageDraw.Draw(img).text((20, 80), texto, fill="black", font_size=26)
                img.save(carpeta / "frames" / f"f_{n:05d}.jpg")
            (carpeta / "transcripcion.txt").write_text(narracion, encoding="utf-8")
            for idioma in comun.IDIOMAS:
                with self.subTest(pantallas=pantallas, idioma=idioma):
                    r = analisis.analizar_videos("Demo", "v1", "Infraestructura", nada, idioma)["v1"]
                    self.assertTrue(r["procesos"][0]["pasos"])
                    self.assertEqual(analisis.en_espanol(r), idioma == "es")


if __name__ == "__main__":
    unittest.main()

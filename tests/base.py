"""Un tema de prueba con dos videos ya preparados, en una carpeta temporal. Todos los datos son inventados."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from documentador import borrador, comun, panel, privacidad


def paso(n):
    return {"cuadro": n, "accion": f"Abrir el informe {n}", "epigrafe": "Informe abierto"}


def proceso(titulo, *cuadros):
    textos = {"titulo": titulo, "objetivo": "Exportar", "donde": "Informes", "verificacion": "Se ve el informe"}
    return dict(textos, pasos=[paso(n) for n in cuadros])


class ConTema(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        d = self.dir = Path(temporal.name)
        for cambio in (
            patch.multiple(comun, RAIZ=d, TRABAJOS=d / "local"),
            patch.multiple(panel, ROOT=d, TRAB=d / "trabajo", ENTRADA=d / "entrada"),
            patch.object(privacidad, "leer_textos", return_value=[(10, 10, 60, 30, "192.0.2.10")]),
        ):
            cambio.start()
            self.addCleanup(cambio.stop)
        for video in ("v1", "v2"):
            carpeta = d / "trabajo" / "Demo" / video
            (carpeta / "frames").mkdir(parents=True)
            for n in (1, 2):
                Image.new("RGB", (200, 100), "white").save(carpeta / "frames" / f"f_{n:05d}.jpg")
            (carpeta / "keep.txt").write_text("f_00001.jpg\t00:00\nf_00002.jpg\t00:02", encoding="utf-8")
            (carpeta / "transcripcion.txt").write_text("[00:00-00:04] Abrimos el informe en 192.0.2.10", encoding="utf-8")

    def crear_borrador(self):
        respuestas = {
            "v1": {"procesos": [proceso("Uno", 1, 2)], "pendientes": ["Falló algo"]},
            "v2": {"procesos": [proceso("Dos", 1)], "pendientes": ["Falló algo"]},
        }
        return borrador.desde_respuestas("Demo", respuestas, "Backup")

    def aprobar(self, ed):
        """Marca todas las capturas como miradas, igual que en el paso Tapar datos."""
        for clave in borrador.claves(ed):
            video, n = clave.split("/")
            borrador.captura("Demo", video, int(n))
            ed["capturas"].setdefault(clave, {"tapar": [], "recuadros": [], "recorte": None})["lista"] = True
        return borrador.guardar("Demo", ed)

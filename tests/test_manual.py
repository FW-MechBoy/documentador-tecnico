"""El DOCX y el PDF, y la preparación de un video de verdad (sintético)."""

import json
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

import imageio_ffmpeg
import pymupdf
from docx import Document
from docx.oxml.ns import qn
from PIL import Image

from documentador import exportar, manual_docx, maquetar, rutas

FIGURAS = ["a" * 32 + ".png", "b" * 32 + ".png"]


def crear(carpeta, idioma="es"):
    fotos = carpeta / "fuente" / "capturas"
    fotos.mkdir(parents=True)
    for nombre in FIGURAS:
        Image.new("RGB", (640, 360), "white").save(fotos / nombre)
    procesos = [
        {
            "titulo": titulo,
            "objetivo": "exportar el informe",
            "donde": "",
            "verificacion": "se ve **el informe**",
            "notas": [{"tipo": "recomendacion", "texto": "revisar `config.ini`"}],
            "pasos": [
                {"accion": "abrir el informe", "epigrafe": "informe abierto", "archivo": figura},
                {"accion": "ssh al equipo", "epigrafe": "", "archivo": None},
            ],
        }
        for titulo, figura in zip(("Uno", "Dos"), FIGURAS, strict=True)
    ]
    datos = {"titulo": "Demo", "perfil": "Backup", "idioma": idioma, "version": "1.0", "procesos": procesos}
    (carpeta / "fuente" / "datos.json").write_text(json.dumps(datos), encoding="utf-8")


class Manual(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.dir = Path(temporal.name)

    def test_docx(self):
        crear(self.dir)
        self.assertEqual(manual_docx.armar(self.dir, self.dir / "Manual.docx"), FIGURAS)
        doc = Document(self.dir / "Manual.docx")
        textos = [p.text for p in doc.paragraphs]
        for t in (
            "Procedimientos operativos",
            "Objetivo: Exportar el informe",
            "Abrir el informe",
            "ssh al equipo",
            "Se ve el informe",
        ):
            self.assertIn(t, textos)
        self.assertIn("Figura 2. Informe abierto", textos)
        self.assertEqual(doc.tables[1].cell(0, 0).text, "Recomendación\nRevisar config.ini")
        self.assertEqual(len(doc.inline_shapes), 2)
        listas = [p._p.pPr.numPr.numId.val for p in doc.paragraphs if p._p.pPr is not None and p._p.pPr.numPr is not None]
        self.assertEqual([listas[0] == listas[1], listas[1] == listas[2]], [True, False], "cada proceso empieza en 1")
        self.assertEqual(sorted(p.name for p in (self.dir / "capturas").iterdir()), ["Figura 01.png", "Figura 02.png"])

    def test_ingles(self):
        crear(self.dir, "en")
        manual_docx.armar(self.dir, self.dir / "Manual.docx")
        doc = Document(self.dir / "Manual.docx")
        textos = "\n".join(p.text for p in doc.paragraphs)
        for t in ("Operating manual", "Contents", "Operating procedures", "Goal: ", "Steps", "Verification", "Figure 1. "):
            self.assertIn(t, textos)
        self.assertEqual(set(manual_docx.ROTULOS["es"]), set(manual_docx.ROTULOS["en"]))
        self.assertEqual(doc.styles.element.find(".//" + qn("w:lang")).get(qn("w:val")), "en-US")

    def test_sin_nombres_en_las_propiedades(self):
        crear(self.dir)
        manual_docx.armar(self.dir, self.dir / "Manual.docx")
        with zipfile.ZipFile(self.dir / "Manual.docx") as z:
            propiedades = z.read("docProps/core.xml").decode()
        self.assertNotIn("python-docx", propiedades)
        self.assertIn("<dc:creator>Manual operativo</dc:creator>", propiedades)

    def test_mayusculas(self):
        casos = {
            "abrir el menú": "Abrir el menú",
            "**Objetivo:** exportar": "**Objetivo:** Exportar",
            "ssh al equipo": "ssh al equipo",
            "config.ini se guarda": "config.ini se guarda",
            "¿está activo?": "¿Está activo?",
        }
        for antes, despues in casos.items():
            self.assertEqual(manual_docx.capitalizar(antes), despues)

    def test_achica_la_captura_que_deja_un_hueco(self):
        llena = {"libre": 10, "fraccion": 0.01, "capturas": []}
        con_hueco = {"libre": 250, "fraccion": 0.36, "capturas": [(90, 90, 510, 326)]}
        siguiente = {"libre": 10, "fraccion": 0.01, "capturas": [(90, 90, 510, 326)]}
        paginas = [llena, llena, con_hueco, siguiente, llena, llena]
        archivo, ancho = maquetar.achicar(paginas, FIGURAS)
        self.assertEqual(archivo, FIGURAS[1])
        self.assertTrue(430 < ancho < 560)
        self.assertIsNone(maquetar.achicar([llena] * 6, FIGURAS))

    @unittest.skipUnless(exportar.disponible(), "Requiere LibreOffice o Word")
    def test_pdf(self):
        crear(self.dir)
        maquetar.maquetar(self.dir)
        with pymupdf.open(self.dir / "Manual.pdf") as doc:
            indice, paginas = doc[1].get_text(), len(doc)
            titulos = [(texto, pagina) for nivel, texto, pagina in doc.get_toc() if nivel <= 2]
        self.assertEqual([t for t, _ in titulos], ["Procedimientos operativos", "Uno", "Dos"])
        for titulo, pagina in titulos:
            self.assertRegex(indice, rf"{titulo}[\s.]*{pagina}\b")
        self.assertEqual(len(list((self.dir / "paginas").glob("pag_*.png"))), paginas)
        self.assertIn("peor hueco", (self.dir / "maquetacion.txt").read_text(encoding="utf-8"))


class Video(unittest.TestCase):
    def test_preparar(self):
        with tempfile.TemporaryDirectory() as d:
            video, carpeta = Path(d) / "demo.mp4", Path(d) / "Demo" / "v1"
            fuentes = ["-f", "lavfi", "-i", "testsrc=size=320x180:rate=10", "-f", "lavfi", "-i", "sine=frequency=250"]
            ffmpeg = [imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", *fuentes]
            subprocess.run([*ffmpeg, "-t", "6", "-pix_fmt", "yuv420p", video], check=True)
            for comando in (["extraer", video, carpeta], ["momentos", carpeta], ["visor", carpeta]):
                subprocess.run(rutas.modulo(*comando), cwd=rutas.RAIZ, check=True, capture_output=True)
            self.assertEqual(len(list((carpeta / "frames").glob("*.jpg"))), 3)
            for archivo in ("keep.txt", "visor.html", "audio.wav"):
                self.assertTrue((carpeta / archivo).stat().st_size)


if __name__ == "__main__":
    unittest.main()

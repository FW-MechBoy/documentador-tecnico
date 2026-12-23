"""Arma el manual en .docx a partir de fuente/datos.json.

Reglas de maquetación:
- Los capítulos van seguidos, sin salto de página, para no dejar huecos.
- Cada paso queda pegado a su captura y la captura a su epígrafe.
- Las tablas y los recuadros no se parten entre páginas.
"""

import json
import re
import shutil

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Emu, Pt, RGBColor, Twips
from PIL import Image

LETRA, LETRA_CODIGO = "Calibri", "Consolas"
AZUL, ACENTO, GRIS = "1F3864", "2E74B5", "595959"
ANCHO_UTIL = 9026  # A4 con márgenes de 1 pulgada, en twips
ANCHO_CAPTURA = 560  # px
EMU_POR_PX = 9525

ROTULOS = {
    "es": {
        "idioma": "es-AR",
        "titulo": "Manual operativo",
        "infraestructura": "Infraestructura",
        "dato": "Dato",
        "valor": "Valor",
        "version": "Versión",
        "estado": "Estado",
        "borrador": "Borrador para revisión",
        "indice": "Índice",
        "procedimientos": "Procedimientos operativos",
        "objetivo": "Objetivo",
        "donde": "Dónde",
        "pasos": "Pasos",
        "verificacion": "Verificación",
        "figura": "Figura",
        "pagina": "Página ",
        "de": " de ",
        "aclaracion": "Aclaración",
        "recomendacion": "Recomendación",
        "obs": "Observación (a validar)",
    },
    "en": {
        "idioma": "en-US",
        "titulo": "Operating manual",
        "infraestructura": "Infrastructure",
        "dato": "Item",
        "valor": "Value",
        "version": "Version",
        "estado": "Status",
        "borrador": "Draft for review",
        "indice": "Contents",
        "procedimientos": "Operating procedures",
        "objetivo": "Goal",
        "donde": "Where",
        "pasos": "Steps",
        "verificacion": "Verification",
        "figura": "Figure",
        "pagina": "Page ",
        "de": " of ",
        "aclaracion": "Clarification",
        "recomendacion": "Recommendation",
        "obs": "Remark (to be validated)",
    },
}
RECUADROS = {"aclaracion": ("EEF6EE", "548235"), "recomendacion": ("EAF1FB", ACENTO), "obs": ("FFF4E5", "C55A11")}

_INICIO = re.compile(
    r"^(\s*(?:\*\*)?(?:(?:[A-ZÁÉÍÓÚÑ][^:\n]{0,38}):(?:\*\*)?\s+)?[¿¡«“\"(\s]*)([a-záéíóúüñ][\wáéíóúüñÁÉÍÓÚÜÑ.-]*)", re.A
)
_LITERAL = re.compile(r"[A-Z0-9_]|[.-].|\b(?:ssh|mtree|sudo|ping|curl|grep|config|diagnose|execute|show|get|set|https?)\b", re.A)


def capitalizar(texto):
    """Pone en mayúscula el comienzo de la prosa y respeta comandos, identificadores y literales."""

    def cambiar(m):
        previo, palabra = m[1], m[2]
        return m[0] if _LITERAL.search(palabra) else previo + palabra[0].upper() + palabra[1:]

    return _INICIO.sub(cambiar, texto, count=1)


# ---------- piezas de XML que python-docx no ofrece ----------


def _elemento(nombre, **atributos):
    e = OxmlElement(nombre)
    for clave, valor in atributos.items():
        e.set(qn("w:" + clave), str(valor))
    return e


def _campo(parrafo, instruccion, cerrar=True, **formato):
    """Número de página: se calcula al abrir o exportar."""
    for tipo in ("begin", None, "separate", "end")[: 4 if cerrar else 3]:
        tramo = _formato(parrafo.add_run(), **formato)
        if tipo:
            tramo._r.append(_elemento("w:fldChar", fldCharType=tipo))
        else:
            texto = _elemento("w:instrText")
            texto.set(qn("xml:space"), "preserve")
            texto.text = f" {instruccion} "
            tramo._r.append(texto)


def _fuente(rpr, nombre):
    fuentes = rpr.get_or_add_rFonts()
    for atributo in list(fuentes.attrib):
        del fuentes.attrib[atributo]
    for clave in ("ascii", "hAnsi", "cs", "eastAsia"):
        fuentes.set(qn("w:" + clave), nombre)


def _formato(tramo, negrita=None, cursiva=None, tamano=None, color=None, letra=None):
    tramo.bold, tramo.italic = negrita, cursiva
    if tamano:
        tramo.font.size = Pt(tamano)
    if color:
        tramo.font.color.rgb = RGBColor.from_string(color)
    if letra:
        _fuente(tramo._r.get_or_add_rPr(), letra)
    return tramo


def _escribir(parrafo, texto, **formato):
    """Texto con **negrita** y `código`."""
    for parte in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", texto):
        if parte.startswith("**") and len(parte) > 4:
            _formato(parrafo.add_run(parte[2:-2]), **{**formato, "negrita": True})
        elif parte.startswith("`") and len(parte) > 2:
            _formato(parrafo.add_run(parte[1:-1]), **{**formato, "letra": LETRA_CODIGO, "tamano": 9.5})
        elif parte:
            _formato(parrafo.add_run(parte), **formato)
    return parrafo


def _espacio(parrafo, antes=0, despues=0, con_siguiente=False, sin_partir=False):
    f = parrafo.paragraph_format
    f.space_before, f.space_after = Pt(antes), Pt(despues)
    if con_siguiente:
        f.keep_with_next = True
    if sin_partir:
        f.keep_together = True
    return parrafo


class Manual:
    def __init__(self, carpeta):
        self.carpeta = carpeta
        self.capturas = carpeta / "fuente" / "capturas"
        self.datos = json.loads((carpeta / "fuente" / "datos.json").read_text(encoding="utf-8"))
        anchos = carpeta / "fuente" / "anchos.json"  # los deja maquetar.py
        self.anchos = json.loads(anchos.read_text(encoding="utf-8")) if anchos.exists() else {}
        self.rotulos = ROTULOS.get(self.datos.get("idioma"), ROTULOS["es"])
        self.figuras = []
        self.marcas = 0
        self.lista = None
        self.doc = Document()
        self._compatibilidad()
        self._estilos()
        self._numeracion()
        self._pagina()

    # ---------- preparación ----------

    def _compatibilidad(self):
        """Modo Word 2013 o posterior: sin esto las tablas quedan corridas respecto del margen."""
        ajustes = self.doc.settings.element
        compat = ajustes.find(qn("w:compat"))
        if compat is None:
            compat = _elemento("w:compat")
            ajustes.append(compat)
        compat.append(
            _elemento("w:compatSetting", name="compatibilityMode", uri="http://schemas.microsoft.com/office/word", val=15)
        )

    def _estilo(self, nombre, tamano, negrita=False, color=None, antes=0, despues=0, titulo=True):
        estilo = self.doc.styles[nombre]
        for hijo in (estilo.element.pPr, estilo.element.rPr):
            if hijo is not None:
                estilo.element.remove(hijo)
        _fuente(estilo.element.get_or_add_rPr(), LETRA)
        estilo.font.size, estilo.font.bold = Pt(tamano), negrita
        if color:
            estilo.font.color.rgb = RGBColor.from_string(color)
        f = estilo.paragraph_format
        f.space_before, f.space_after, f.line_spacing = Pt(antes), Pt(despues), 1.0
        if titulo:
            f.keep_with_next = True
        return estilo

    def _estilos(self):
        self._estilo("Normal", 11, titulo=False)
        self._estilo("Title", 28, True, AZUL, 0, 12)
        for nivel, (tamano, color, antes, despues) in enumerate([(16, AZUL, 24, 10), (13, ACENTO, 12, 6), (11.5, AZUL, 9, 4)], 1):
            estilo = self._estilo(f"Heading {nivel}", tamano, True, color, antes, despues)
            estilo.element.get_or_add_pPr().append(_elemento("w:outlineLvl", val=nivel - 1))
        for nivel in (1, 2):
            self.doc.styles.add_style(f"toc {nivel}", WD_STYLE_TYPE.PARAGRAPH)
            f = self._estilo(f"toc {nivel}", 11, despues=5, titulo=False).paragraph_format
            f.left_indent = Pt(11 * (nivel - 1))
            f.tab_stops.add_tab_stop(Twips(ANCHO_UTIL), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        idioma = self.doc.styles.element.find(".//" + qn("w:rPrDefault") + "/" + qn("w:rPr"))
        for viejo in idioma.findall(qn("w:lang")):
            idioma.remove(viejo)
        idioma.append(_elemento("w:lang", val=self.rotulos["idioma"]))

    def _numeracion(self):
        """Una lista de pasos propia: cada proceso vuelve a empezar en 1 aunque haya capturas en el medio."""
        self.numeracion = self.doc.part.numbering_part.element
        self.abstracta = 1 + max(
            (int(x.get(qn("w:abstractNumId"))) for x in self.numeracion.findall(qn("w:abstractNum"))), default=0
        )
        self.numeracion.insert(
            0,
            parse_xml(
                f'<w:abstractNum {nsdecls("w")} w:abstractNumId="{self.abstracta}"><w:multiLevelType w:val="singleLevel"/>'
                '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/><w:lvlJc w:val="left"/>'
                '<w:pPr><w:ind w:left="540" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'
            ),
        )

    def _pagina(self):
        s = self.doc.sections[0]
        s.page_width, s.page_height = Twips(11906), Twips(16838)
        s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Twips(1440)
        s.header_distance = s.footer_distance = Twips(708)
        gris = {"tamano": 8, "color": GRIS}
        encabezado = s.header.paragraphs[0]
        encabezado.style = self.doc.styles["Normal"]
        encabezado.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        _formato(encabezado.add_run(self.rotulos["titulo"]), **gris)
        pie = s.footer.paragraphs[0]
        pie.style = self.doc.styles["Normal"]
        pie.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _formato(pie.add_run(self.rotulos["pagina"]), **gris)
        _campo(pie, "PAGE", **gris)
        _formato(pie.add_run(self.rotulos["de"]), **gris)
        _campo(pie, "NUMPAGES", **gris)

    # ---------- bloques ----------

    def titulo(self, texto, nivel, pagina_nueva=False):
        p = self.doc.add_paragraph(style=f"Heading {nivel}")
        p.add_run(capitalizar(texto))
        if nivel <= 2:  # adonde lleva el índice
            self.marcas += 1
            p._p.insert(1, _elemento("w:bookmarkStart", id=self.marcas, name=f"_Toc{self.marcas}"))
            p._p.append(_elemento("w:bookmarkEnd", id=self.marcas))
        if nivel == 1:
            self._linea_inferior(p)
        p.paragraph_format.page_break_before = pagina_nueva or None
        self.lista = None
        return p

    @staticmethod
    def _linea_inferior(parrafo):
        bordes = _elemento("w:pBdr")
        bordes.append(_elemento("w:bottom", val="single", sz=6, space=4, color=ACENTO))
        parrafo._p.get_or_add_pPr().insert_element_before(
            bordes, "w:shd", "w:tabs", "w:suppressAutoHyphens", "w:spacing", "w:ind", "w:jc", "w:outlineLvl", "w:rPr"
        )

    def parrafo(self, texto):
        return _espacio(_escribir(self.doc.add_paragraph(), capitalizar(texto)), despues=6)

    def paso(self, texto):
        if self.lista is None:
            numero = self.numeracion.add_num(self.abstracta)
            numero.add_lvlOverride(ilvl=0).add_startOverride(1)
            self.lista = numero.numId
        p = _escribir(self.doc.add_paragraph(), capitalizar(texto))
        propiedades = p._p.get_or_add_pPr().get_or_add_numPr()
        propiedades.get_or_add_ilvl().val = 0
        propiedades.get_or_add_numId().val = self.lista
        return _espacio(p, despues=4, con_siguiente=True, sin_partir=True)

    def captura(self, archivo, epigrafe):
        if not re.fullmatch(r"[a-f0-9]{32}\.png", archivo):
            raise ValueError("Figura inválida")
        ruta = self.capturas / archivo
        with Image.open(ruta) as img:
            ancho, alto = img.size
        px = self.anchos.get(archivo) or ANCHO_CAPTURA
        self.figuras.append(archivo)
        nombre = f"{self.rotulos['figura']} {len(self.figuras)}"
        p = _espacio(self.doc.add_paragraph(), 6, 2, con_siguiente=True)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        imagen = p.add_run().add_picture(str(ruta), Emu(px * EMU_POR_PX), Emu(round(px * alto / ancho) * EMU_POR_PX))
        propiedades = imagen._inline.docPr
        propiedades.set("name", nombre)
        propiedades.set("descr", epigrafe)  # texto alternativo para lectores de pantalla
        pie = _espacio(self.doc.add_paragraph(), despues=10)
        pie.alignment = WD_ALIGN_PARAGRAPH.CENTER
        formato = {"cursiva": True, "tamano": 9, "color": GRIS}
        _formato(pie.add_run(nombre + ". "), negrita=True, **formato)
        _escribir(pie, capitalizar(epigrafe), **formato)

    def _tabla(self, filas, anchos):
        tabla = self.doc.add_table(rows=filas, cols=len(anchos))
        tabla.autofit = False
        tabla.alignment = WD_TABLE_ALIGNMENT.LEFT
        for fila in tabla.rows:
            fila._tr.get_or_add_trPr().append(_elemento("w:cantSplit"))
            for celda, ancho in zip(fila.cells, anchos, strict=True):
                celda.width = Twips(ancho)
        for columna, ancho in zip(tabla.columns, anchos, strict=True):
            columna.width = Twips(ancho)
        return tabla

    @staticmethod
    def _celda(celda, relleno=None, bordes=None, margen_v=60, margen_h=100):
        propiedades = celda._tc.get_or_add_tcPr()
        if bordes:
            grupo = _elemento("w:tcBorders")
            for lado in ("top", "left", "bottom", "right"):
                if lado in bordes:
                    grosor, color = bordes[lado]
                    grupo.append(_elemento("w:" + lado, val="single", sz=grosor, space=0, color=color))
            propiedades.append(grupo)
        if relleno:
            propiedades.append(_elemento("w:shd", val="clear", color="auto", fill=relleno))
        margenes = _elemento("w:tcMar")
        for lado, valor in (("top", margen_v), ("left", margen_h), ("bottom", margen_v), ("right", margen_h)):
            margenes.append(_elemento("w:" + lado, w=valor, type="dxa"))
        propiedades.append(margenes)

    def recuadro(self, tipo, texto):
        relleno, color = RECUADROS[tipo]
        celda = self._tabla(1, [ANCHO_UTIL]).cell(0, 0)
        self._celda(celda, relleno, {"left": (24, color)}, 100, 180)
        rotulo = _espacio(celda.paragraphs[0], despues=3, con_siguiente=True, sin_partir=True)
        _formato(rotulo.add_run(self.rotulos[tipo]), negrita=True, color=color)
        _espacio(_escribir(celda.add_paragraph(), capitalizar(texto)), despues=3, sin_partir=True)
        _espacio(self.doc.add_paragraph(), despues=6)

    def _ficha(self, filas):
        r, borde = self.rotulos, (4, "BFBFBF")
        filas = [(r["dato"], r["valor"]), *filas]
        tabla = self._tabla(len(filas), [2600, ANCHO_UTIL - 2600])
        for i, (fila, valores) in enumerate(zip(tabla.rows, filas, strict=True)):
            for celda, valor in zip(fila.cells, valores, strict=True):
                self._celda(celda, None if i else "D9E2F3", dict.fromkeys(("top", "left", "bottom", "right"), borde))
                _escribir(celda.paragraphs[0], valor, negrita=None if i else True)
                celda.paragraphs[0].paragraph_format.keep_with_next = i < len(filas) - 1
        tabla.rows[0]._tr.get_or_add_trPr().append(_elemento("w:tblHeader"))
        _espacio(self.doc.add_paragraph(), despues=6)

    def _portada(self, paginas):
        r, d = self.rotulos, self.datos
        _espacio(self.doc.add_paragraph(), antes=120)
        self.doc.add_paragraph(r["titulo"], style="Title")
        subtitulo = _espacio(self.doc.add_paragraph(), despues=24)
        _formato(subtitulo.add_run(d.get("titulo") or d.get("perfil") or r["infraestructura"]), tamano=14, color=GRIS)
        self._ficha([(r["version"], d.get("version") or "1.0"), (r["estado"], r["borrador"])])
        # El título del índice no usa un estilo de título: así no se lista a sí mismo.
        indice = _espacio(self.doc.add_paragraph(), despues=10, con_siguiente=True)
        indice.paragraph_format.page_break_before = True
        _formato(indice.add_run(r["indice"]), negrita=True, tamano=16, color=AZUL)
        self._indice(paginas)

    def _indice(self, paginas):
        """Índice ya escrito, con sus páginas. Es un campo: se puede actualizar si alguien edita el manual a mano."""
        titulos = [(1, self.rotulos["procedimientos"])] + [(2, p["titulo"]) for p in self.datos["procesos"]]
        for i, (nivel, texto) in enumerate(titulos, 1):
            p = self.doc.add_paragraph(style=f"toc {nivel}")
            if i == 1:
                _campo(p, r'TOC \h \o "1-2"', cerrar=False)
            enlace = _elemento("w:hyperlink", anchor=f"_Toc{i}", history=1)
            pagina = paginas[i - 1] if i <= len(paginas) else ""
            enlace.append(p.add_run(f"{capitalizar(texto)}\t{pagina}")._r)
            p._p.append(enlace)
        p.add_run()._r.append(_elemento("w:fldChar", fldCharType="end"))

    # ---------- documento completo ----------

    def armar(self, salida, paginas):
        r = self.rotulos
        self._portada(paginas)
        self.titulo(r["procedimientos"], 1, pagina_nueva=True)
        for proceso in self.datos["procesos"]:
            self.titulo(proceso["titulo"], 2)
            for clave in ("objetivo", "donde"):
                if proceso[clave]:
                    self.parrafo(f"**{r[clave]}:** {proceso[clave]}")
            self.titulo(r["pasos"], 3)
            for paso in proceso["pasos"]:
                self.paso(paso["accion"])
                if paso["archivo"]:
                    self.captura(paso["archivo"], paso["epigrafe"])
            if proceso["verificacion"]:
                self.titulo(r["verificacion"], 3)
                self.parrafo(proceso["verificacion"])
            for nota in proceso["notas"]:
                self.recuadro(nota["tipo"], nota["texto"])
        propiedades = self.doc.core_properties  # sin nombres de personas ni de la herramienta
        propiedades.title = propiedades.author = r["titulo"]
        propiedades.comments = propiedades.last_modified_by = ""
        self.doc.save(salida)
        return self.figuras

    def copiar_figuras(self):
        """Las capturas numeradas como en el documento, para usarlas en otros lados."""
        destino = self.carpeta / "capturas"
        destino.mkdir(exist_ok=True)
        for n, archivo in enumerate(self.figuras, 1):
            shutil.copyfile(self.capturas / archivo, destino / f"{self.rotulos['figura']} {n:02d}.png")


def armar(carpeta, salida, paginas=()):
    """Escribe el .docx y devuelve las capturas en orden. `paginas`: la de cada título, para el índice."""
    manual = Manual(carpeta)
    figuras = manual.armar(salida, paginas)
    manual.copiar_figuras()
    return figuras

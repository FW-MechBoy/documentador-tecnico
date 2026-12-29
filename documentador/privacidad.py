"""Lo que no puede aparecer en un manual: lo busca en los textos y lo tapa en las capturas."""

import functools
import re
import shutil

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from documentador import comun, rutas

# Sin «:» ni «=», tapa hasta la acción que sigue: «el usuario y hacer clic en Guardar» no pierde el clic.
ACCION = r"\s(?:y\s\w+[aei]r|and\s(?:click|press|select|choose|open|enter|type|save))\b"
SECRETO = re.compile(
    r"(?i)(?:-(?:id|ap|pwd|pass|user)\b|\b(?:id|ap|pwd|pass|user)\s*[=:]).*"
    r"|\b(?:password|passwd|secret|token|api[_ -]?key|contraseña|clave|bearer|usuario|cuenta"
    r"|username|account|hostname|serial)\b(?:\s*[=:].*|(?:(?!" + ACCION + r").)*)"
    r"|[\w.+-]+@[\w.-]+|\b(?:\d{1,3}\.){3}\d{1,3}\b|https?://\S+|-----BEGIN .*KEY-----"
)
_ocr = None


def cargar_patrones():
    """La lista de nombres propios de cada entorno. La primera vez se parte de la de ejemplo."""
    if not rutas.PATRONES.exists():
        shutil.copyfile(rutas.PATRONES_EJEMPLO, rutas.PATRONES)
    return _compilar(rutas.PATRONES.stat().st_mtime_ns)


@functools.lru_cache(maxsize=1)
def _compilar(_modificado):
    """Se vuelve a leer cuando cambia el archivo: un nombre agregado vale enseguida, sin reabrir el panel."""
    lineas = (linea.strip() for linea in rutas.PATRONES.read_text(encoding="utf-8-sig").splitlines())
    patrones = [linea for linea in lineas if linea and not linea.startswith("#")]
    return re.compile("|".join(f"(?:{p})" for p in patrones) or r"(?!)", re.I)  # una lista vacía no coincide con nada


def filtrar(texto):
    return cargar_patrones().sub("<dato>", SECRETO.sub("<dato>", texto))


def es_sensible(texto):
    return SECRETO.search(texto) or cargar_patrones().search(texto)


def exigir_seguro(texto):
    comun.exigir(isinstance(texto, str) and 0 < len(texto.strip()) <= 1800 and texto.isprintable())
    comun.exigir(not es_sensible(texto), "Texto sensible detectado. Revisá la respuesta.")


def leer_textos(img, escala=3):
    """Devuelve [(x1, y1, x2, y2, texto)] en coordenadas de `img`."""
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR

        _ocr = RapidOCR()
    grande = img.convert("RGB").resize((img.width * escala, img.height * escala), Image.LANCZOS)
    # use_cls da vuelta los textos que cree invertidos: en una pantalla no hay, y los que gira quedan ilegibles y sin tapar
    resultado, _ = _ocr(np.asarray(grande), use_cls=False)
    textos = []
    for puntos, texto, _confianza in resultado or []:
        xs = [p[0] / escala for p in puntos]
        ys = [p[1] / escala for p in puntos]
        textos.append((min(xs), min(ys), max(xs), max(ys), texto))
    return textos


def tapar(img, original):
    """Lee la captura realzada y la original: en cada una el OCR se saltea textos distintos."""
    textos = leer_textos(img) + leer_textos(original)
    dibujo = ImageDraw.Draw(img)
    for x1, y1, x2, y2, texto in textos:
        if es_sensible(texto):
            dibujo.rectangle((int(x1) - 5, int(y1) - 5, int(x2) + 5, int(y2) + 5), fill="black")
    return img


def realzar(img):
    """Realza sin cambiar los colores. Una pantalla casi lisa se deja como está: no hay contraste que estirar."""
    grises = sorted(img.convert("L").tobytes())
    if grises[int(len(grises) * 0.997)] - grises[int(len(grises) * 0.011)] < 60:
        return img
    return ImageOps.autocontrast(img, cutoff=(1, 0.2), preserve_tone=True)


def encuadrar(img, cuadro):
    """Recorta la pantalla compartida y tapa zonas fijas (la etiqueta del presentador), si el tema tiene pantalla.json."""
    ajustes = cuadro.parents[2] / "pantalla.json"
    if ajustes.exists():
        datos = comun.leer(ajustes)
        img = img.crop(datos["recorte"])
        for zona in datos["tapar"]:
            ImageDraw.Draw(img).rectangle(zona, fill="black")
    return img


def preparar_captura(cuadros, destino, n):
    """Realza y tapa un cuadro. Reusa el resultado si no cambiaron el cuadro, la lista ni este código."""
    origen = cuadros / f"f_{n:05d}.jpg"
    comun.exigir(origen.is_file(), "Falta un cuadro seleccionado.")
    salida, registro = destino / f"{n}.png", destino / f"{n}.json"
    ajustes = cuadros.parents[1] / "pantalla.json"
    clave = [comun.huella(f) for f in (origen, rutas.PATRONES, __file__, ajustes) if f != ajustes or ajustes.exists()]
    if not (registro.exists() and salida.exists() and comun.leer(registro) == [*clave, comun.huella(salida)]):
        with Image.open(origen) as original:
            cruda = original.convert("RGB")
        img = encuadrar(realzar(cruda), origen)
        tapar(img, encuadrar(cruda, origen)).save(salida)
        comun.guardar(registro, [*clave, comun.huella(salida)])
    return salida

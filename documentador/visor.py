"""Página de un video ya preparado: cada momento con su minuto y lo que se dijo en ese tramo.

Uso: python -m documentador.visor <carpeta del video>
Escribe visor.html y sus imágenes en visor/. Tiene datos reales: es para uso interno.
"""

import html
import json
import sys
from pathlib import Path

from PIL import Image

from documentador import privacidad, rutas
from documentador.momentos import leer_momentos, leer_transcripcion


def parrafos(lineas):
    """Junta las oraciones en párrafos: corta donde hubo una pausa, o cuando ya es largo y terminó la oración."""
    salida, fin = [], None
    for desde, hasta, texto in lineas:
        cierra = salida and salida[-1][-1:] in ".?!…"
        if salida and not (desde - fin >= 3 or (cierra and len(salida[-1]) > 350)):
            salida[-1] += " " + texto
        else:
            salida.append(texto)
        fin = hasta
    return "\n\n".join(salida)


def armar(carpeta):
    tema, video = carpeta.parent.name, carpeta.name
    habla = leer_transcripcion(carpeta)
    imagenes = carpeta / "visor"
    imagenes.mkdir(exist_ok=True)
    momentos = []
    for n, marca, desde, hasta in leer_momentos(carpeta):
        grande, chica = imagenes / f"g_{n:05d}.jpg", imagenes / f"t_{n:05d}.jpg"
        if not grande.exists():
            cuadro = carpeta / "frames" / f"f_{n:05d}.jpg"
            with Image.open(cuadro) as original:
                img = privacidad.encuadrar(privacidad.realzar(original.convert("RGB")), cuadro)
            img.save(grande, quality=85)
            img.resize((480, round(480 * img.height / img.width)), Image.LANCZOS).save(chica, quality=80)
        texto = parrafos([h for h in habla if h[0] < hasta and h[1] > desde])
        momentos.append({"n": n, "t": marca, "s": desde, "texto": texto})
    duracion = habla[-1][1] if habla else (momentos[-1]["s"] if momentos else 0)
    origen = carpeta / "video.txt"
    nombre = Path(origen.read_text(encoding="utf-8").strip()).name if origen.exists() else ""
    datos = {"tema": tema, "video": video, "nombre": nombre, "dur": duracion, "momentos": momentos}
    pagina = (rutas.WEB / "visor.html").read_text(encoding="utf-8")
    pagina = pagina.replace("__TITULO__", html.escape(f"{tema} · video {video[1:]}"))
    pagina = pagina.replace("__DATOS__", json.dumps(datos, ensure_ascii=False).replace("</", "<\\/"))
    (carpeta / "visor.html").write_text(pagina, encoding="utf-8")
    return len(momentos)


if __name__ == "__main__":
    print(armar(Path(sys.argv[1]).resolve()), "momentos en el visor")

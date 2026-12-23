"""Momentos de un video: los cuadros en que cambió la pantalla y lo que se dijo en cada tramo.

Uso: python -m documentador.momentos <carpeta del video>   (escribe keep.txt)
"""

import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from documentador import comun, privacidad
from documentador.extraer import INTERVALO

CAMBIO_MINIMO = 0.015  # fracción de la pantalla que tiene que cambiar


def _miniatura(ruta):
    with Image.open(ruta) as img:
        return np.asarray(img.convert("L").resize((320, 180)), dtype=np.int16)


def separar(carpeta):
    """Descarta los cuadros casi iguales al anterior. Devuelve (total, distintos)."""
    cuadros = sorted((carpeta / "frames").glob("f_*.jpg"))
    distintos, ultimo = [], None
    for ruta in cuadros:
        actual = _miniatura(ruta)
        if ultimo is None or (np.abs(actual - ultimo) > 30).mean() > CAMBIO_MINIMO:
            distintos.append(ruta)
            ultimo = actual
    lineas = [f"{r.name}\t{comun.marca((int(r.stem[2:]) - 1) * INTERVALO)}\n" for r in distintos]
    (carpeta / "keep.txt").write_text("".join(lineas), encoding="utf-8")
    return len(cuadros), len(distintos)


def leer_transcripcion(carpeta):
    """[(desde, hasta, texto)] en segundos."""
    ruta = carpeta / "transcripcion.txt"
    texto = ruta.read_text(encoding="utf-8") if ruta.exists() else ""
    filas = re.findall(r"(?m)^\[(\d+:\d\d)-(\d+:\d\d)\]\s*([^\n]+)", texto)
    return [(comun.segundos(a), comun.segundos(b), t.strip()) for a, b, t in filas]


def leer_momentos(carpeta):
    """[(cuadro, marca, desde, hasta)] de los cuadros que siguen en el disco."""
    filas = []
    for linea in (carpeta / "keep.txt").read_text(encoding="utf-8").splitlines():
        if (m := re.fullmatch(r"f_(\d+)\.jpg\s+(\d+:\d\d)", linea.strip())) and (carpeta / "frames" / f"f_{m[1]}.jpg").is_file():
            filas.append((int(m[1]), m[2], comun.segundos(m[2])))
    finales = [f[2] for f in filas[1:]] + [float("inf")]
    return [(*f, hasta) for f, hasta in zip(filas, finales, strict=True)]


def momentos(tema, video):
    """Cada momento con lo que se dijo, ya sin los datos sensibles que se reconocen."""
    carpeta = comun.material(tema, video)
    audio = [(a, b, privacidad.filtrar(t)) for a, b, t in leer_transcripcion(carpeta)]
    return [
        {"n": n, "tiempo": marca, "texto": " ".join(t for a, b, t in audio if a < hasta and b > desde)}
        for n, marca, desde, hasta in leer_momentos(carpeta)
    ]


if __name__ == "__main__":
    total, distintos = separar(Path(sys.argv[1]))
    print(f"{total} cuadros, {distintos} momentos distintos")

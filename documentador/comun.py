"""Piezas compartidas: validación, archivos JSON, carpetas de trabajo y tipos de manual."""

import hashlib
import json
import re
import time
import uuid
from pathlib import Path

from documentador import rutas

RAIZ = rutas.RAIZ
TRABAJOS = rutas.DATOS / "Trabajos"  # borradores y documentos, fuera del proyecto
IDIOMAS = ("es", "en")  # idioma en que se escribe el manual; el del panel va aparte
PERFILES = {
    "Infraestructura": "Separá requisitos, ejecución, validación y contingencia.",
    "FortiGate": "Distinguí objetos, interfaces, orden de políticas y verificación de tráfico.",
    "FortiSIEM": "Distinguí filtros de eventos, incidentes, correlación y validación.",
    "FortiAnalyzer": "Distinguí ámbito, registros, filtros e informes.",
    "FortiManager": "Distinguí edición, instalación y comprobación de cambios.",
    "Backup": "Distinguí respaldo, restauración y comprobación de integridad.",
}
PERFILES_EN = {
    "Infraestructura": "Separate requirements, execution, validation and rollback.",
    "FortiGate": "Distinguish objects, interfaces, policy order and traffic checks.",
    "FortiSIEM": "Distinguish event filters, incidents, correlation and validation.",
    "FortiAnalyzer": "Distinguish scope, logs, filters and reports.",
    "FortiManager": "Distinguish editing, installing and checking changes.",
    "Backup": "Distinguish backup, restore and integrity checks.",
}


def exigir(condicion, mensaje="Formato de respuesta inválido."):
    if not condicion:
        raise ValueError(mensaje)


def guardar(ruta, datos):
    """Escribe en un archivo aparte y lo reemplaza de una vez: un corte no deja un JSON a medias."""
    temporal = ruta.with_suffix(".tmp-" + uuid.uuid4().hex)
    temporal.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    for intento in range(3):
        try:
            temporal.replace(ruta)
            return
        except PermissionError:
            if intento == 2:
                raise
            time.sleep(0.4 * (intento + 1))


def leer(ruta):
    exigir(ruta.stat().st_size <= 2_000_000, "JSON demasiado grande.")
    return json.loads(ruta.read_text(encoding="utf-8-sig"))


def huella(ruta):
    with Path(ruta).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def carpeta_video(tema, video):
    """Carpeta privada de un video. El nombre se deriva del proyecto y del tema, para que no se mezclen."""
    exigir(re.fullmatch(r"v[1-9]\d*", video) and tema and not re.search(r'[\\/:*?"<>|]', tema) and tema.strip(". ") == tema)
    return TRABAJOS / hashlib.sha256(f"{RAIZ}/{tema}".encode()).hexdigest()[:16] / video


def material(tema, video):
    """Lo que se extrajo del video: cuadros, transcripción y momentos."""
    carpeta_video(tema, video)  # valida los nombres
    return RAIZ / "trabajo" / tema / video


def segundos(marca):
    minutos, resto = marca.split(":")
    return int(minutos) * 60 + int(resto)


def marca(total):
    return f"{int(total) // 60:02d}:{int(total) % 60:02d}"

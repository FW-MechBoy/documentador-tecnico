"""Carpetas del proyecto y Python con el que corren las tareas."""

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
WEB = Path(__file__).resolve().parent / "web"
TRABAJO = RAIZ / "trabajo"  # un tema por carpeta, con el material de cada video
PATRONES = RAIZ / "patrones_sensibles.txt"
PATRONES_EJEMPLO = RAIZ / "patrones_sensibles.ejemplo.txt"
DATOS = Path(os.environ.get("LOCALAPPDATA", RAIZ)) / "DocumentadorTecnico"
# El panel corre con pythonw.exe (sin ventana); las tareas necesitan python.exe para leer su salida.
PYTHON = Path(sys.executable).with_name("python.exe") if os.name == "nt" else Path(sys.executable)


def modulo(nombre, *argumentos):
    """Comando para correr un módulo del paquete en un proceso aparte. Se ejecuta desde RAIZ."""
    return [str(PYTHON), "-X", "utf8", "-W", "ignore", "-u", "-m", f"documentador.{nombre}", *map(str, argumentos)]

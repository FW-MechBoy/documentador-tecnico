"""Prepara el programa una sola vez: entorno de Python, bibliotecas y modelo de Whisper (unos 3 GB).

Uso: py -3.12 instalar.py
"""

import contextlib
import locale
import shutil
import subprocess
import sys
import venv
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
PYTHON = RAIZ / ".venv" / "Scripts" / "python.exe"
VERSION = (3, 12)
EN = not (locale.getlocale()[0] or "").lower().startswith(("es", "spanish"))
MODELO = "from faster_whisper import download_model; download_model('large-v3')"

# Un acceso directo, y no un .pyw: en muchas PC esa extensión no tiene programa asociado.
ACCESO = """import sys, win32com.client
a = win32com.client.Dispatch("WScript.Shell").CreateShortcut(sys.argv[1])
a.TargetPath, a.Arguments, a.WorkingDirectory = sys.argv[2], "-m documentador", sys.argv[3]
a.Save()"""


def decir(es, en):
    print("\n" + (en if EN else es), flush=True)


def instalar():
    if sys.version_info[:2] != VERSION:
        if shutil.which("py") and subprocess.run(["py", "-3.12", "-c", ""], capture_output=True).returncode == 0:
            return subprocess.run(["py", "-3.12", __file__, "--sin-pausa"]).returncode
        decir(
            "Falta Python 3.12: instalalo desde python.org y probá de nuevo.", "Python 3.12 is missing: get it from python.org."
        )
        return 1
    if not PYTHON.exists():
        decir("Creando el entorno de Python…", "Creating the Python environment…")
        venv.create(RAIZ / ".venv", with_pip=True)
    decir("Instalando las bibliotecas…", "Installing the libraries…")
    subprocess.run([PYTHON, "-m", "pip", "install", "--quiet", "-r", RAIZ / "requirements.txt"], check=True)
    if not (RAIZ / "patrones_sensibles.txt").exists():
        shutil.copyfile(RAIZ / "patrones_sensibles.ejemplo.txt", RAIZ / "patrones_sensibles.txt")
    decir("Bajando el modelo de Whisper, si falta…", "Downloading the Whisper model, if missing…")
    subprocess.run([PYTHON, "-c", MODELO], check=True)
    subprocess.run([PYTHON, "-c", ACCESO, RAIZ / "Panel.lnk", PYTHON.with_name("pythonw.exe"), RAIZ], check=True)
    decir("Listo. Abrí Panel con doble clic.", "Done. Double-click Panel to open it.")
    return 0


if __name__ == "__main__":
    try:
        codigo = instalar()
    except subprocess.CalledProcessError:
        decir("La instalación no terminó. El motivo está más arriba.", "Installation did not finish. The reason is above.")
        codigo = 1
    if "--sin-pausa" not in sys.argv and sys.stdin.isatty():
        with contextlib.suppress(EOFError):  # sin teclado, Windows igual dice que hay una terminal
            input("\nEnter…")
    sys.exit(codigo)

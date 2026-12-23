"""Ventana para elegir videos. Va en un proceso aparte: tkinter necesita el hilo principal.

Uso: python -m documentador.elegir <título>
"""

import sys
import tkinter
from pathlib import Path
from tkinter import filedialog

EXTENSIONES = "*.mp4 *.mkv *.mov *.webm"


def elegir(titulo):
    ventana = tkinter.Tk()
    ventana.withdraw()
    ventana.attributes("-topmost", True)
    try:
        return filedialog.askopenfilenames(
            parent=ventana, title=titulo, initialdir=Path.home() / "Videos", filetypes=[("Videos", EXTENSIONES), ("*.*", "*.*")]
        )
    finally:
        ventana.destroy()


if __name__ == "__main__":
    print("\n".join(str(Path(ruta)) for ruta in elegir(sys.argv[1])))

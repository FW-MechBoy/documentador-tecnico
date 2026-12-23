"""Pasa el .docx a PDF con LibreOffice o, si no está instalado, con el Word de la PC. No modifica el .docx."""

import contextlib
import os
import shutil
import subprocess
import winreg
from pathlib import Path

from documentador import comun, rutas

PDF = 17  # wdExportFormatPDF


def _soffice():
    instalado = Path(os.environ.get("PROGRAMFILES", "")) / "LibreOffice/program/soffice.exe"
    return shutil.which("soffice") or (str(instalado) if instalado.is_file() else None)


def _hay_word():
    with contextlib.suppress(OSError):
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "Word.Application"))
        return True
    return False


def disponible():
    return bool(_soffice() or _hay_word())


def convertir(docx, pdf):
    """El PDF lleva los títulos como marcadores: de ahí salen los números de página del índice."""
    (_con_libreoffice if _soffice() else _con_word)(docx, pdf)


def _con_libreoffice(docx, pdf):
    pdf.unlink(missing_ok=True)
    perfil = rutas.DATOS / "libreoffice"  # un perfil propio funciona aunque el usuario tenga LibreOffice abierto
    subprocess.run(
        [_soffice(), f"-env:UserInstallation={perfil.as_uri()}", "--headless", "--norestore"]
        + ["--convert-to", "pdf", "--outdir", str(pdf.parent), str(docx)],
        check=True,
        capture_output=True,
        timeout=300,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    comun.exigir(pdf.is_file(), "LibreOffice no generó el PDF.")  # termina con código 0 aunque falle


def _con_word(docx, pdf):
    import pythoncom
    import pywintypes
    import win32api
    import win32com.client
    import win32con
    import win32process

    pythoncom.CoInitialize()
    word = win32com.client.DispatchEx("Word.Application")
    if word.Visible or word.Documents.Count:  # se enganchó al Word del usuario: no tocarlo
        raise RuntimeError("No se pudo abrir una instancia propia de Word.")
    proceso = None
    try:
        word.DisplayAlerts = 0
        doc = word.Documents.Open(str(docx), ReadOnly=True, AddToRecentFiles=False)
        _, pid = win32process.GetWindowThreadProcessId(doc.ActiveWindow.Hwnd)
        proceso = win32api.OpenProcess(win32con.SYNCHRONIZE | win32con.PROCESS_TERMINATE, False, pid)
        doc.ExportAsFixedFormat(str(pdf), PDF, False, 0, 0, 1, 1, 0, True, True, 1, True)
    finally:
        with contextlib.suppress(pywintypes.com_error):  # Word ya se desconectó
            word.Quit(0)
        del word
        if proceso:
            _cerrar(proceso)
        pythoncom.CoUninitialize()


def _cerrar(proceso):
    """Word a veces queda abierto después de exportar. Solo se termina el proceso que abrió _con_word."""
    import win32api
    import win32con
    import win32event

    if win32event.WaitForSingleObject(proceso, 5000) == win32con.WAIT_TIMEOUT:
        win32api.TerminateProcess(proceso, 0)
    proceso.Close()

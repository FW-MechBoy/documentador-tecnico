"""Genera Manual.docx, Manual.pdf y una imagen por página, sin huecos grandes al pie.

Uso: python -m documentador.maquetar <carpeta del documento>

En cada vuelta arma el .docx con los números de página del índice, lo exporta a PDF y busca la primera página con
más de 20 % libre. Si lo que saltó a la página siguiente es una captura y entra achicándola hasta un 22 %, guarda el
ancho y vuelve a armar.
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

import pymupdf

from documentador import exportar, manual_docx

VUELTAS = 10
LIMITE, ACHIQUE_MAXIMO, ANCHO_MINIMO = 0.20, 0.78, 300
MARGEN, PIE, EPIGRAFE = 72, 60, 36  # en puntos


def paginas_del_indice(pdf):
    """La página de cada título de nivel 1 y 2, en orden."""
    with pymupdf.open(stream=pdf.read_bytes(), filetype="pdf") as doc:
        return [pagina for nivel, _, pagina in doc.get_toc() if nivel <= 2]


def medir(pdf):
    """Por página: hueco libre al pie (en puntos y como fracción) y capturas en orden de lectura."""
    paginas = []
    with pymupdf.open(stream=pdf.read_bytes(), filetype="pdf") as doc:  # sin dejar el archivo tomado
        for pagina in doc:
            alto = pagina.rect.height
            capturas = sorted((i["bbox"] for i in pagina.get_image_info()), key=lambda b: (round(b[1]), b[0]))
            finales = [b[3] for b in pagina.get_text("blocks") if b[3] < alto - PIE] + [b[3] for b in capturas]
            libre = alto - MARGEN - max(finales) if finales else alto - 2 * MARGEN
            paginas.append({"libre": libre, "fraccion": libre / (alto - 2 * MARGEN), "capturas": capturas})
    return paginas


def achicar(paginas, figuras):
    """(archivo, ancho nuevo en px) de la primera captura que tapa un hueco si se achica, o None."""
    for i in range(2, len(paginas) - 2):  # sin portada, índice ni las dos últimas
        actual, siguiente = paginas[i], paginas[i + 1]
        if actual["fraccion"] <= LIMITE or not siguiente["capturas"]:
            continue
        x1, y1, x2, y2 = siguiente["capturas"][0]
        if y1 > MARGEN + 140:  # lo que saltó es sobre todo texto
            continue
        alto = y2 - y1
        sobra = y2 + EPIGRAFE - MARGEN - actual["libre"] + 4
        escala = (alto - sobra) / alto
        nuevo = int(round((x2 - x1) * 96 / 72) * escala)
        if escala >= ACHIQUE_MAXIMO and nuevo >= ANCHO_MINIMO:
            return figuras[sum(len(p["capturas"]) for p in paginas[: i + 1])], nuevo
    return None


def informe(paginas):
    cuerpo = [p["fraccion"] for p in paginas[2:-1]]
    if not cuerpo:
        return f"{len(paginas)} páginas. Sin páginas intermedias para medir."
    detalle = " ".join(f"{i}:{f:.0%}" for i, f in enumerate(cuerpo, 3))
    grandes = sum(f > LIMITE for f in cuerpo)
    return f"{len(paginas)} páginas, peor hueco {max(cuerpo):.0%}, huecos de más del 20 %: {grandes}. {detalle}"


def maquetar(carpeta):
    anchos_json = carpeta / "fuente" / "anchos.json"
    anchos, indice = {}, []
    with tempfile.TemporaryDirectory(prefix="manual_", ignore_cleanup_errors=True) as temporal:
        docx, pdf = Path(temporal) / "Manual.docx", Path(temporal) / "Manual.pdf"
        for vuelta in range(VUELTAS):
            figuras = manual_docx.armar(carpeta, docx, indice)
            exportar.convertir(docx, pdf)
            paginas = medir(pdf)
            usado, indice = indice, paginas_del_indice(pdf)
            cambio = achicar(paginas, figuras) if vuelta < VUELTAS - 2 else None  # las últimas, para el índice
            if not cambio:
                if indice == usado:
                    break
                continue
            anchos[cambio[0]] = cambio[1]
            anchos_json.write_text(json.dumps(anchos, indent=2) + "\n", encoding="utf-8")
        for archivo in (docx, pdf):
            shutil.copyfile(archivo, carpeta / archivo.name)
    (carpeta / "maquetacion.txt").write_text(informe(paginas), encoding="utf-8")
    vistas = carpeta / "paginas"
    vistas.mkdir(exist_ok=True)
    with pymupdf.open(carpeta / "Manual.pdf") as doc:
        for i, pagina in enumerate(doc, 1):
            pagina.get_pixmap(dpi=80).save(vistas / f"pag_{i:02d}.png")


if __name__ == "__main__":
    maquetar(Path(sys.argv[1]).resolve())

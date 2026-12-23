"""Borrador editable de un tema: lo que se corrige en el panel antes de armar el DOCX y el PDF.

Hay uno por tema (edicion.json, fuera del proyecto). Un proceso puede mezclar pasos de varios videos. Nada se borra:
lo que se saca queda con incluir=False. Las zonas a tapar se guardan por captura (video/cuadro), no por paso.
"""

import re
import shutil
import subprocess
import threading
import time
import uuid

from PIL import Image, ImageDraw

from documentador import comun, exportar, privacidad, rutas

CAMPOS = ("titulo", "objetivo", "donde", "verificacion")
LIMITES = {"titulo": 180, "objetivo": 1000, "donde": 300, "verificacion": 1000, "accion": 1800, "epigrafe": 500}
DOC = re.compile(r"Borrador-[a-f0-9]{10}")
_ocr = threading.Lock()
_disco = threading.Lock()


def carpeta(tm):
    return comun.carpeta_video(tm, "v1").parent


def _id():
    return uuid.uuid4().hex[:8]


def _entero(n):
    return type(n) is int and n > 0


def _texto(v, campo):
    comun.exigir(isinstance(v, str), "Falta un texto.")
    v = " ".join(v.split())
    comun.exigir(len(v) <= LIMITES[campo], f"Un texto supera los {LIMITES[campo]} caracteres.")
    return v


def _rects(rs):
    comun.exigir(type(rs) is list and len(rs) <= 50, "Demasiadas zonas en una captura.")
    for r in rs:
        comun.exigir(
            type(r) is list and len(r) == 4 and all(type(i) is int for i in r) and 0 <= r[0] < r[2] and 0 <= r[1] < r[3],
            "Zona inválida.",
        )
    return rs


def normalizar(ed):
    """Valida la forma y descarta lo que no se conoce. Los textos sensibles no frenan el guardado: los informa revisar()."""
    comun.exigir(type(ed) is dict and type(ed.get("procesos")) is list and len(ed["procesos"]) <= 500, "Borrador inválido.")
    comun.exigir(ed.get("perfil") in comun.PERFILES, "Perfil inválido.")
    idioma = ed.get("idioma", "es")  # los borradores de antes no lo tienen
    comun.exigir(idioma in comun.IDIOMAS, "Idioma inválido.")
    out = {
        "titulo": _texto(ed.get("titulo", ""), "titulo"),
        "perfil": ed["perfil"],
        "idioma": idioma,
        "procesos": [],
        "capturas": {},
    }
    for p in ed["procesos"]:
        comun.exigir(type(p) is dict and type(p.get("pasos")) is list and len(p["pasos"]) <= 500, "Proceso inválido.")
        proc = {"id": str(p.get("id") or _id())[:32], "incluir": p.get("incluir") is not False, "notas": []}
        proc.update({c: _texto(p.get(c, ""), c) for c in CAMPOS})
        for n in p.get("notas", [])[:30]:
            comun.exigir(type(n) is dict and n.get("tipo") in ("aclaracion", "recomendacion", "obs"), "Recuadro inválido.")
            proc["notas"].append({"tipo": n["tipo"], "texto": _texto(n.get("texto", ""), "accion")})
        proc["pasos"] = []
        for s in p["pasos"]:
            comun.exigir(type(s) is dict, "Paso inválido.")
            vid, n = s.get("video"), s.get("cuadro")
            comun.exigir(n is None or _entero(n) and re.fullmatch(r"v[1-9]\d*", str(vid)), "Captura inválida.")
            proc["pasos"].append(
                {
                    "id": str(s.get("id") or _id())[:32],
                    "incluir": s.get("incluir") is not False,
                    "video": vid if n else None,
                    "cuadro": n,
                    "sin_captura": s.get("sin_captura") is True,
                    "accion": _texto(s.get("accion", ""), "accion"),
                    "epigrafe": _texto(s.get("epigrafe", ""), "epigrafe"),
                }
            )
        out["procesos"].append(proc)
    for k, c in (ed.get("capturas") or {}).items():
        comun.exigir(re.fullmatch(r"v[1-9]\d*/[1-9]\d*", k) and type(c) is dict, "Captura inválida.")
        recorte = c.get("recorte")
        out["capturas"][k] = {
            "tapar": _rects(c.get("tapar", [])),
            "recuadros": _rects(c.get("recuadros", [])),
            "recorte": _rects([recorte])[0] if recorte else None,
            "lista": c.get("lista") is True,
        }
    pend = ed.get("pendientes", [])
    comun.exigir(type(pend) is list and len(pend) <= 2000, "Pendientes inválidos.")
    out["pendientes"] = [" ".join(str(t).split())[:1800] for t in pend if str(t).strip()]
    return out


def leer(tm):
    p = carpeta(tm) / "edicion.json"
    return comun.leer(p) if p.is_file() else None


def guardar(tm, ed, reemplazar=False):
    ed = normalizar(ed)
    base = carpeta(tm)
    base.mkdir(parents=True, exist_ok=True)
    with _disco:
        actual = base / "edicion.json"
        antes = comun.leer(actual)["capturas"] if actual.exists() and not reemplazar else {}
        for k, c in ed["capturas"].items():
            if c["lista"]:  # la huella de la imagen que se miró: si después cambia, hay que mirarla de nuevo
                img = base / "revision" / (k + ".png")
                c["sha"] = antes.get(k, {}).get("sha") or (comun.huella(img) if img.is_file() else "")
                c["lista"] = bool(c["sha"])
        if reemplazar and actual.exists():
            shutil.copyfile(actual, base / time.strftime("edicion-anterior-%Y%m%d-%H%M%S.json"))
        comun.guardar(actual, ed)
    return ed


def desde_respuestas(tm, datos, perfil, idioma="es"):
    """datos: {video: respuesta de la IA}, en el orden en que se grabaron."""
    ed = {"titulo": tm, "perfil": perfil, "idioma": idioma, "procesos": [], "capturas": {}, "pendientes": []}
    for vid, d in datos.items():
        for p in d["procesos"]:
            ed["procesos"].append(
                dict(
                    {c: p[c] for c in CAMPOS},
                    notas=p.get("notas", []),
                    pasos=[
                        {"video": vid, "cuadro": s["cuadro"], "accion": s["accion"], "epigrafe": s["epigrafe"]}
                        for s in p["pasos"]
                    ],
                )
            )
        ed["pendientes"] += [t for t in d["pendientes"] if t not in ed["pendientes"]]
    return guardar(tm, ed, reemplazar=True)


def nueva(tm, perfil="Infraestructura", idioma="es"):
    return guardar(
        tm,
        {
            "titulo": tm,
            "perfil": perfil,
            "idioma": idioma,
            "procesos": [{"titulo": "", "objetivo": "", "donde": "", "verificacion": "", "pasos": []}],
        },
        reemplazar=True,
    )


def usados(ed):
    """(proceso, paso) de lo que entra al manual."""
    return [(p, s) for p in ed["procesos"] if p["incluir"] for s in p["pasos"] if s["incluir"]]


def claves(ed):
    return list(dict.fromkeys(f"{s['video']}/{s['cuadro']}" for _, s in usados(ed) if s["cuadro"] and not s["sin_captura"]))


def _bloqueo(texto):
    for pat in (privacidad.SECRETO, privacidad.cargar_patrones()):
        m = pat.search(texto)
        if m:
            return m[0].split()[0].strip(".,;:") if m[0].split() else m[0]
    return "un carácter que no se puede imprimir" if not texto.isprintable() else None


def revisar(ed):
    """Lo que falta corregir antes de armar: textos vacíos y palabras que podrían revelar datos."""
    out = []

    def ver(texto, campo, proc=None, paso=None, obligatorio=False):
        ref = {"proceso": proc and proc["id"], "paso": paso and paso["id"], "campo": campo}
        if not texto:
            if obligatorio:
                out.append(dict(ref, tipo="vacio"))
        elif palabra := _bloqueo(texto):
            out.append(dict(ref, tipo="sensible", palabra=palabra))

    ver(ed["titulo"], "titulo_manual", obligatorio=True)
    for p in ed["procesos"]:
        if not p["incluir"]:
            continue
        for c in CAMPOS:
            ver(p[c], c, p, obligatorio=c == "titulo")
        for n in p["notas"]:
            ver(n["texto"], "nota", p, obligatorio=True)
        activos = [s for s in p["pasos"] if s["incluir"]]
        if not activos:
            out.append({"proceso": p["id"], "paso": None, "campo": "pasos", "tipo": "sin_pasos"})
        for s in activos:
            ver(s["accion"], "accion", p, s, True)
            if s["cuadro"] and not s["sin_captura"]:
                ver(s["epigrafe"], "epigrafe", p, s)
    return out


def captura(tm, vid, n):
    """La captura con lo que tapa el OCR. Se guarda: lo que se ve al revisar es exactamente lo que va al manual."""
    comun.exigir(_entero(n), "Cuadro inválido.")
    destino = carpeta(tm) / "revision" / vid
    cuadros = comun.material(tm, vid) / "frames"
    destino.mkdir(parents=True, exist_ok=True)
    with _ocr:
        return privacidad.preparar_captura(cuadros, destino, n)


def resumen(tm):
    ed = leer(tm)
    if not ed:
        return None
    ks = claves(ed)
    return {
        "procesos": sum(p["incluir"] for p in ed["procesos"]),
        "pasos": len(usados(ed)),
        "capturas": len(ks),
        "listas": sum(ed["capturas"].get(k, {}).get("lista", False) for k in ks),
        "problemas": len(revisar(ed)),
    }


def armar(destino):
    """DOCX, PDF y páginas en un proceso aparte. El PDF se vuelve a leer: ninguna línea puede tener datos sensibles."""
    import pymupdf

    resultado = subprocess.run(
        rutas.modulo("maquetar", destino),
        cwd=rutas.RAIZ,
        timeout=900,
        capture_output=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if resultado.returncode:
        (destino.parent / "ultimo-error.log").write_bytes(resultado.stderr)
    comun.exigir(resultado.returncode == 0, "No se pudo armar el documento. Cerralo si está abierto y probá de nuevo.")
    with pymupdf.open(destino / "Manual.pdf") as doc:
        for pagina in doc:
            for linea in filter(str.strip, pagina.get_text().splitlines()):
                privacidad.exigir_seguro(linea.strip())


def generar(tm, log=lambda m: None):
    ed = leer(tm)
    comun.exigir(ed and usados(ed), "El borrador no tiene pasos para incluir.")
    comun.exigir(
        exportar.disponible(), "Para generar el manual hace falta LibreOffice. Instalalo desde libreoffice.org y probá de nuevo."
    )
    faltan = revisar(ed)
    comun.exigir(not faltan, f"Hay {len(faltan)} textos para corregir en el paso Revisar.")
    ks = claves(ed)
    sin_ver = [k for k in ks if not ed["capturas"].get(k, {}).get("lista")]
    comun.exigir(not sin_ver, f"Faltan mirar {len(sin_ver)} capturas en el paso Tapar datos.")
    base = carpeta(tm) / "documentos"
    destino = base / ("revision-" + uuid.uuid4().hex[:10])
    fotos = destino / "fuente" / "capturas"
    fotos.mkdir(parents=True)
    try:
        log(f"Preparando {len(ks)} capturas…")
        archivos = {}
        for k in ks:
            vid, n = k.split("/")
            zonas = ed["capturas"][k]
            ruta = captura(tm, vid, int(n))
            comun.exigir(
                comun.huella(ruta) == zonas["sha"],
                f"Cambió la captura {n} del video {vid[1:]}: desmarcala y volvé a mirarla en Tapar datos.",
            )
            with Image.open(ruta) as src:
                img = src.convert("RGB")
            draw = ImageDraw.Draw(img)
            for box in zonas["tapar"]:
                draw.rectangle(box, fill="black")
            for box in zonas["recuadros"]:
                draw.rectangle(box, outline=(220, 30, 30), width=3)
            if zonas["recorte"]:
                x, y, X, Y = zonas["recorte"]
                img = img.crop((x, y, min(X, img.width), min(Y, img.height)))
            archivos[k] = uuid.uuid4().hex + ".png"
            img.save(fotos / archivos[k])
        procesos = []
        for p in ed["procesos"]:
            if not p["incluir"]:
                continue
            pasos = []
            for s in p["pasos"]:
                if s["incluir"]:
                    con = s["cuadro"] and not s["sin_captura"]
                    pasos.append(
                        {
                            "accion": s["accion"],
                            "epigrafe": s["epigrafe"] or s["accion"][: LIMITES["epigrafe"]],
                            "archivo": archivos[f"{s['video']}/{s['cuadro']}"] if con else None,
                        }
                    )
            procesos.append(dict({c: p[c] for c in CAMPOS}, notas=p["notas"], pasos=pasos))
        comun.guardar(
            destino / "fuente" / "datos.json",
            {
                "titulo": ed["titulo"],
                "perfil": ed["perfil"],
                "idioma": ed.get("idioma", "es"),
                "version": "1.0",
                "procesos": procesos,
            },
        )
        log("Armando DOCX, PDF y las páginas de vista previa…")
        armar(destino)
        nombre = re.sub(r'[\\/:*?"<>|]', " ", "Manual - " + ed["titulo"]).strip(". ")[:120]
        for ext in (".docx", ".pdf"):
            (destino / ("Manual" + ext)).rename(destino / (nombre + ext))
        final = base / ("Borrador-" + destino.name[9:])
        destino.rename(final)
        return final.name
    except BaseException:
        shutil.rmtree(destino, ignore_errors=True)
        raise


def documento(tm, nombre):
    comun.exigir(isinstance(nombre, str) and DOC.fullmatch(nombre), "Documento inválido.")
    d = carpeta(tm) / "documentos" / nombre
    comun.exigir(d.is_dir(), "Ese documento ya no está.")
    return d


def documentos(tm):
    out = []
    for d in (carpeta(tm) / "documentos").glob("Borrador-*"):
        pdf = next(d.glob("Manual - *.pdf"), None)
        if pdf:
            hueco = re.search(r"peor hueco (\d+)%", (d / "maquetacion.txt").read_text(encoding="utf-8", errors="replace"))
            out.append(
                {
                    "nombre": d.name,
                    "titulo": pdf.stem,
                    "ts": pdf.stat().st_mtime,
                    "fecha": time.strftime("%d/%m/%Y %H:%M", time.localtime(pdf.stat().st_mtime)),
                    "hueco": int(hueco[1]) if hueco else None,
                    "paginas": [p.name for p in sorted((d / "paginas").glob("pag_*.png"))],
                }
            )
    return sorted(out, key=lambda x: -x["ts"])

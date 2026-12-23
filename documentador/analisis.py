"""Generación local por lotes. Nunca usa una respuesta como código."""

import hashlib
import json
import re

from documentador import comun, motor, privacidad, rutas
from documentador.momentos import momentos

ESPANOL = re.compile(r"\b(?:el|la|los|las|un|una|de|del|en|y|para|con|que|se|desde|por|al)\b", re.I)
INGLES = re.compile(r"\b(?:the|a|an|of|in|on|and|to|for|with|that|is|from|by|as)\b", re.I)


def en_espanol(block):
    """Si algún texto pedido en inglés salió en español. Lo que va entre comillas es de la pantalla y no cuenta."""
    textos = [p[k] for p in block["procesos"] for k in ("titulo", "objetivo", "donde", "verificacion")]
    textos += [s[k] for p in block["procesos"] for s in p["pasos"] for k in ("accion", "epigrafe")]
    sueltos = [re.sub(r"(?<!\w)['\"“‘«].*?['\"”’»](?!\w)", "", t) for t in textos]
    return any(len(ESPANOL.findall(t)) > len(INGLES.findall(t)) for t in sueltos)


def lotes(items):
    batch, size = [], 0
    for item in items:
        text = item["texto"]
        for start in range(0, max(1, len(text)), 4200):
            part = text[start : start + 4200]
            if batch and (len(batch) >= 6 or size + len(part) > 5600):
                yield batch
                batch, size = [], 0
            batch.append(dict(item, texto=part))
            size += len(part)
    if batch:
        yield batch


def limpio(value):
    comun.exigir(type(value) is str)
    result = privacidad.filtrar(" ".join(value.split()))
    privacidad.exigir_seguro(result)
    return result


def normalizar(raw, batch):
    """Se queda solo con los campos conocidos y comprueba que cada paso cite un cuadro del bloque."""
    comun.exigir(type(raw) is dict and type(raw.get("procesos")) is list and len(raw["procesos"]) <= 500)
    cuadros = {m["n"] for m in batch}
    pendientes = raw.get("pendientes", [])
    comun.exigir(type(pendientes) is list)
    out = {"procesos": [], "pendientes": [limpio(t) for t in pendientes]}
    for p in raw["procesos"]:
        comun.exigir(type(p) is dict and type(p.get("pasos")) is list and 1 <= len(p["pasos"]) <= 100)
        pasos = []
        for step in p["pasos"]:
            comun.exigir(type(step) is dict)
            n = step["cuadro"]
            if isinstance(n, str) and n.isdecimal():
                n = int(n)
            comun.exigir(type(n) is int and n in cuadros, "La IA indicó una imagen inexistente.")
            pasos.append({"cuadro": n, "accion": limpio(step["accion"]), "epigrafe": limpio(step["epigrafe"])})
        proceso = {k: limpio(p[k]) for k in ("titulo", "objetivo", "donde", "verificacion")}
        out["procesos"].append(dict(proceso, pasos=sorted(pasos, key=lambda s: s["cuadro"])))
    return out


def combinar(result, block):
    for item in block["pendientes"]:
        if item not in result["pendientes"]:
            result["pendientes"].append(item)
    for p in block["procesos"]:
        last = result["procesos"][-1] if result["procesos"] else None
        if last and last["titulo"].casefold() == p["titulo"].casefold() and len(last["pasos"]) + len(p["pasos"]) <= 100:
            for step in p["pasos"]:
                if step not in last["pasos"]:
                    last["pasos"].append(step)
            last["verificacion"] = p["verificacion"]
        else:
            result["procesos"].append(p)


def analizar(tm, vid, profile, log, port, idioma="es"):
    folder = comun.carpeta_video(tm, vid)
    comun.exigir(profile in comun.PERFILES and idioma in comun.IDIOMAS)
    en = idioma == "en"
    guia = profile + ". " + (comun.PERFILES_EN if en else comun.PERFILES)[profile]
    nombre = privacidad.filtrar(tm)  # suele traer el producto, que en la pantalla se lee mal
    guia += f"\nTopic: {nombre}. " if en else f"\nTema: {nombre}. "
    guia += "Spell product names as they are here." if en else "Escribí los productos como figuran acá."
    frames = comun.material(tm, vid) / "frames"
    ajustes = frames.parents[1] / "pantalla.json"
    batches = list(lotes(momentos(tm, vid)))
    comun.exigir(batches, "Faltan cuadros. Volvé a preparar el video.")
    cache = folder / "analisis-local"
    cache.mkdir(parents=True, exist_ok=True)
    result = {"procesos": [], "pendientes": []}
    log(f"Análisis local con {motor.MODEL}. {len(batches)} bloques. La primera carga puede tardar varios minutos.")
    previous, fallidos = "", 0
    for i, batch in enumerate(batches, 1):
        log(f"Revisando audio transcripto e imágenes · bloque {i} de {len(batches)}")
        key = [
            motor.MODEL,
            motor.SYSTEM_EN if en else motor.SYSTEM,
            guia,
            previous,
            batch,
            comun.huella(rutas.PATRONES),
            comun.leer(ajustes) if ajustes.exists() else None,
            [comun.huella(frames / f"f_{m['n']:05d}.jpg") for m in batch],
        ]
        path = cache / (hashlib.sha256(json.dumps(key).encode()).hexdigest() + ".json")
        if path.is_file():
            block = normalizar(comun.leer(path), batch)
        else:
            fallo = False
            for attempt in range(2):
                try:
                    raw = motor.analyze(port, batch, frames, guia, previous, idioma)
                    block = normalizar(raw, batch)
                    if en and not attempt and en_espanol(block):
                        raise ValueError
                    break
                except (ValueError, KeyError, TypeError):
                    if attempt:
                        log(f"El bloque {i} no se pudo analizar: queda anotado en pendientes y sigue.")
                        desde, hasta = batch[0]["n"], batch[-1]["n"]
                        block = {
                            "procesos": [],
                            "pendientes": [
                                f"Check frames {desde} to {hasta} of {vid} by hand: they could not be analysed."
                                if en
                                else f"Revisar a mano los cuadros {desde} a {hasta} de {vid}: no se pudieron analizar."
                            ],
                        }
                        fallidos += 1
                        fallo = True
                        comun.exigir(
                            fallidos <= max(3, len(batches) // 5),
                            "Demasiados bloques sin respuesta válida. Revisá el motor local.",
                        )
                        break
                    log("Reintentando una vez con referencias de cuadro estrictas…")
                    previous += (
                        " Use only the numbers given and every field of the schema. Write every value in English."
                        if en
                        else " Usá solo los números indicados y todos los campos del esquema."
                    )
            if not fallo:
                comun.guardar(path, block)
        combinar(result, block)
        if result["procesos"]:
            last = result["procesos"][-1]
            previous = last["titulo"] + " · " + last["pasos"][-1]["accion"]
        comun.guardar(cache / "avance.json", {"bloques": i, "total": len(batches), "procesos": len(result["procesos"])})
    if not result["procesos"]:
        comun.guardar(cache / "pendientes.json", result["pendientes"])
    log(f"{len(result['procesos'])} procesos y {len(result['pendientes'])} pendientes.")
    return result


def analizar_videos(tm, vids, profile, log, idioma="es"):
    """Analiza uno o varios videos del tema, en el orden indicado. Devuelve {video: respuesta}."""
    vids = [vids] if isinstance(vids, str) else list(dict.fromkeys(vids))
    comun.exigir(vids, "Elegí al menos un video.")
    results = {}
    log("Cargando el modelo de IA. Puede tardar un par de minutos.")
    with motor.engine(lambda: log("")) as port:
        for i, vid in enumerate(vids, 1):
            if len(vids) > 1:
                log(f"== Video {vid[1:]} ({i} de {len(vids)})")
            results[vid] = analizar(tm, vid, profile, log, port, idioma)
    if not any(r["procesos"] for r in results.values()):
        raise ValueError("No se identificaron procedimientos exitosos. Podés escribir el borrador vos con «Escribirlo yo».")
    return results

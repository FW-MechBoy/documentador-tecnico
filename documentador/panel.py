"""Panel local: un servidor que muestra los temas y los cuatro pasos en el navegador, y corre las tareas con su avance.

Solo usa la biblioteca estándar. Escucha en 127.0.0.1 y se cierra un par de minutos después de cerrar la pestaña.
Uso: python -m documentador [--no-abrir]
"""

import contextlib
import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

from documentador import rutas

ROOT, TRAB, WEB = rutas.RAIZ, rutas.TRABAJO, rutas.WEB
ENTRADA = rutas.DATOS / "Videos"  # copias de videos arrastrados
EXT_VIDEO = (".mp4", ".mkv", ".mov", ".webm")
INSTANCIA = ROOT / ".panel.json"
NO_WIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PUERTO_PREFERIDO = 8731
MODULOS = ("docx", "faster_whisper", "imageio_ffmpeg", "numpy", "PIL", "pymupdf", "rapidocr_onnxruntime", "win32com")
os.environ["HF_HUB_OFFLINE"] = "1"  # las tareas nunca descargan nada

MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".pdf": "application/pdf",
    ".json": "application/json; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/plain; charset=utf-8",
}


# ---------- utilidades ----------


def leer(p, defecto=""):
    try:
        return Path(p).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return defecto


def url(p):
    return "/f/" + urllib.parse.quote(Path(p).relative_to(ROOT).as_posix())


def tema_valido(t):
    return bool(t) and not re.search(r'[\\/:*?"<>|]', t) and t.strip(". ") == t and ".." not in t


def mmss(s):
    return f"{int(s) // 60:02d}:{int(s) % 60:02d}"


def decodificar(b):
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("cp1252", errors="replace")


# ---------- estado de un tema ----------


def herramientas():
    return all(importlib.util.find_spec(m) for m in MODULOS)


def temas():
    return sorted(p.name for p in TRAB.iterdir() if p.is_dir()) if TRAB.exists() else []


def existe_tema(t):
    return tema_valido(t) and (TRAB / t).is_dir()


def carpetas_video(tema):
    """{número: carpeta} de los videos del tema."""
    return {int(d.name[1:]): d for d in (TRAB / tema).glob("v*") if d.is_dir() and re.fullmatch(r"v[1-9]\d*", d.name)}


def estado_video(n, d):
    origen, tx = leer(d / "video.txt").strip(), leer(d / "transcripcion.txt")
    fin = re.findall(r"-(\d+:\d\d)\]", tx)
    momentos = [x for x in leer(d / "keep.txt").splitlines() if x.strip()]
    tira = [
        {"n": int(p.stem[2:]), "t": mmss((int(p.stem[2:]) - 1) * 2), "url": url(p)} for p in sorted((d / "visor").glob("t_*.jpg"))
    ]
    return {
        "id": d.name,
        "n": n,
        "archivo": Path(origen).name if origen else "",
        "ruta": origen,
        "existe": bool(origen) and Path(origen).exists(),
        "duracion": fin[-1] if fin else "",
        "momentos": len(momentos),
        "listo": bool(tx and momentos),
        "tira": tira,
        "visor": url(d / "visor.html") if (d / "visor.html").exists() else None,
    }


def estado_tema(t):
    videos = [estado_video(n, d) for n, d in sorted(carpetas_video(t).items(), reverse=True)]
    resumen, documentos = None, []
    try:
        from documentador import borrador

        resumen, documentos = borrador.resumen(t), borrador.documentos(t)
    except (ImportError, OSError, ValueError, KeyError):
        pass  # sin las herramientas instaladas, o con un borrador ilegible, el resto del panel sigue andando
    return {"tema": t, "videos": videos, "borrador": resumen, "documentos": documentos}


# ---------- tareas ----------

TAREAS, CERROJO = [], threading.Lock()


class Cancelada(RuntimeError):
    pass


class Tarea:
    def __init__(self, tipo, titulo, tema, pasos):
        self.id, self.tipo, self.titulo, self.tema = uuid.uuid4().hex[:8], tipo, titulo, tema
        self.pasos = [{"nombre": p, "estado": "pendiente"} for p in pasos]
        self.lineas, self.estado, self.error, self.resultado = [], "en curso", "", {}
        self.inicio, self.fin = time.time(), None
        self.cancelar, self.proceso, self.avance = False, None, None

    def log(self, texto):
        if self.cancelar and self.estado == "en curso":
            raise Cancelada("Se canceló. Lo que ya estaba hecho se reusa la próxima vez.")
        if m := re.search(r"bloque (\d+) de (\d+)", texto):  # tiempo restante según lo que tardaron los anteriores
            i, n, ahora = int(m[1]), int(m[2]), time.time()
            if i == 1 or not self.avance or self.avance["total"] != n:
                self.avance = {"hecho": i - 1, "total": n, "desde": ahora, "base": i - 1}
            self.avance["hecho"] = i - 1
            hechos = i - 1 - self.avance["base"]
            self.avance["faltan"] = round((ahora - self.avance["desde"]) / hechos * (n - i + 1)) if hechos > 1 else None
        elif self.avance and "bloque" not in texto and "Reintentando" not in texto:
            self.avance = None
        for linea in texto.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            if linea.strip():
                self.lineas.append(linea.rstrip())
        del self.lineas[:-800]

    def paso(self, i, estado):
        self.pasos[i]["estado"] = estado

    def correr(self, cmd):
        self.log("$ " + " ".join(Path(c).name if os.sep in str(c) or "/" in str(c) else str(c) for c in cmd))
        p = subprocess.Popen(
            [str(c) for c in cmd], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=NO_WIN
        )
        self.proceso = p
        for linea in iter(p.stdout.readline, b""):
            if not self.cancelar:
                self.log(decodificar(linea))
        codigo, self.proceso = p.wait(), None
        if self.cancelar:
            raise Cancelada("Se canceló. Lo que ya estaba hecho se reusa la próxima vez.")
        if codigo:
            raise RuntimeError(f"terminó con código {codigo}")

    def json(self):
        return {
            "id": self.id,
            "tipo": self.tipo,
            "titulo": self.titulo,
            "tema": self.tema,
            "pasos": self.pasos,
            "lineas": self.lineas[-400:],
            "estado": self.estado,
            "error": self.error,
            "resultado": self.resultado,
            "avance": self.avance,
            "cancelando": self.cancelar,
            "duracion": round((self.fin or time.time()) - self.inicio),
        }


def en_curso():
    return next((t for t in TAREAS if t.estado == "en curso"), None)


def lanzar(tarea, trabajo):
    def run():
        try:
            trabajo(tarea)
            tarea.estado = "lista"
        except Exception as e:  # se muestra en el panel
            tarea.estado, tarea.error = "cancelada" if tarea.cancelar else "falló", str(e)
            tarea.log("ERROR: " + str(e))
            for p in tarea.pasos:
                if p["estado"] == "en curso":
                    p["estado"] = "falló"
        tarea.fin = time.time()

    with CERROJO:
        TAREAS.append(tarea)
        del TAREAS[:-20]
    threading.Thread(target=run, daemon=True).start()
    return tarea


def numero_video(tema, video, reservados=()):
    """El número que ya tiene ese video en el tema, o el siguiente libre."""
    video = Path(video)
    if not video.exists():
        raise ValueError(f"No existe el video {video}")
    carpetas = carpetas_video(tema)
    for n, d in carpetas.items():
        if leer(d / "video.txt").strip().lower() == str(video).lower():
            return n
    return max([*carpetas, *reservados], default=0) + 1


def tarea_preparar(tema, elegidos):
    videos = []
    for r in dict.fromkeys(elegidos):
        videos.append((numero_video(tema, r, [n for n, _ in videos]), Path(r)))
    if not videos:
        raise ValueError("Elegí al menos un video.")
    nombres = ["Audio y cuadros", "Transcripción", "Momentos distintos", "Visor"]
    pasos = [f"Video {n}: {x.lower()}" if len(videos) > 1 else x for n, _ in videos for x in nombres]

    def trabajo(t):
        if not herramientas():
            raise RuntimeError("Faltan las herramientas: corré instalar.py una vez.")
        for i, (n, video) in enumerate(videos):
            preparar_uno(t, i * 4, n, video)
        t.resultado = {"videos": [f"v{n}" for n, _ in videos]}

    def preparar_uno(t, base, n, video):
        out = TRAB / tema / f"v{n}"
        out.mkdir(parents=True, exist_ok=True)
        (out / "video.txt").write_text(str(video), encoding="utf-8")
        t.log(f"Video {n} del tema '{tema}': {video.name}")
        t.paso(base, "en curso")
        if (out / "audio.wav").exists() and (out / "frames").exists() and any((out / "frames").iterdir()):
            t.log("El audio y los cuadros ya estaban: se reusan.")
        else:
            try:
                t.correr(rutas.modulo("extraer", video, out))
            except Exception:
                (out / "audio.wav").unlink(missing_ok=True)  # quedó a medias: que no se reuse
                raise
        t.paso(base, "listo")
        t.paso(base + 1, "en curso")
        if (out / "transcripcion.txt").exists():
            t.log("La transcripción ya estaba: se reusa.")
        else:
            t.log("Transcribiendo con Whisper (alrededor de 1,5 min cada 20 min de video)...")
            t.correr(rutas.modulo("transcribir", out / "audio.wav", out / "transcripcion.txt"))
        t.paso(base + 1, "listo")
        t.paso(base + 2, "en curso")
        t.correr(rutas.modulo("momentos", out))
        t.paso(base + 2, "listo")
        t.paso(base + 3, "en curso")
        t.correr(rutas.modulo("visor", out))
        t.paso(base + 3, "listo")

    titulo = f"Preparar el video {videos[0][0]}" if len(videos) == 1 else f"Preparar {len(videos)} videos"
    return lanzar(Tarea("preparar", titulo, tema, pasos), trabajo)


def tarea_analizar(tema, vids, perfil, idioma="es"):
    def trabajo(t):
        from documentador import analisis, borrador

        t.paso(0, "en curso")
        datos = analisis.analizar_videos(tema, vids, perfil, t.log, idioma)
        t.paso(0, "listo")
        borrador.desde_respuestas(tema, datos, perfil, idioma)

    return lanzar(Tarea("analizar", "Armar el borrador", tema, ["Leer el audio y las pantallas con la IA de esta PC"]), trabajo)


def idioma_manual(d):
    return "en" if d.get("idioma") == "en" else "es"


def tarea_generar(tema):
    def trabajo(t):
        from documentador import borrador

        t.paso(0, "en curso")
        try:
            t.resultado = {"nombre": borrador.generar(tema, t.log)}
        except subprocess.TimeoutExpired:
            raise RuntimeError("El documento tardó demasiado en armarse. Probá de nuevo.") from None
        t.paso(0, "listo")

    return lanzar(Tarea("generar", "Generar DOCX y PDF", tema, ["DOCX, PDF y vista previa"]), trabajo)


def tarea_visor(tema, vid):
    out = TRAB / tema / vid

    def trabajo(t):
        if not herramientas():
            raise RuntimeError("Faltan las herramientas: corré instalar.py una vez.")
        if not (out / "keep.txt").exists():
            raise RuntimeError("Este video no tiene los momentos distintos: preparalo de nuevo.")
        t.paso(0, "en curso")
        t.correr(rutas.modulo("visor", out))
        t.paso(0, "listo")

    return lanzar(Tarea("visor", f"Rehacer el visor del video {vid[1:]}", tema, ["Visor"]), trabajo)


# ---------- acciones sobre el escritorio ----------


def elegir_videos(ingles=False):
    titulo = "Choose one or more videos" if ingles else "Elegir uno o varios videos"
    r = subprocess.run(rutas.modulo("elegir", titulo), cwd=ROOT, capture_output=True, creationflags=NO_WIN)
    return [x.strip() for x in decodificar(r.stdout).splitlines() if x.strip()]


def ubicar(tema, nombre, tamano):
    """Un archivo arrastrado llega sin su ruta: se busca el original por nombre y tamaño, para no copiarlo."""
    nombre = Path(nombre).name
    casa = Path.home()
    lugares = []
    for raiz in (casa, casa / "OneDrive"):
        lugares += [raiz / x for x in ("Videos", "Downloads", "Descargas", "Desktop", "Escritorio", "Documents", "Documentos")]
    lugares.append(destino_subida(tema))
    for d in lugares:
        for p in (d / nombre, *d.glob("*/" + nombre.replace("[", "[[]"))):
            if p.is_file() and p.stat().st_size == tamano:
                return str(p)
    return None


def destino_subida(tema):
    return ENTRADA / tema


def abrir(que, tema, vid=""):
    if que == "patrones":
        from documentador import privacidad

        privacidad.cargar_patrones()  # la crea si falta
    d = TRAB / tema / vid if tema else TRAB
    destino = {
        "proyecto": ROOT,
        "patrones": rutas.PATRONES,
        "trabajo": d,
        "video": Path(leer(d / "video.txt").strip() or d / "-"),
    }.get(que)
    if not destino or not destino.exists():
        raise FileNotFoundError("No existe todavía.")
    os.startfile(str(destino))  # abre archivos del propio proyecto


# ---------- servidor ----------

ULTIMO_LATIDO = [time.time()]
PESTANA_CERRADA = [False]


class Manejador(BaseHTTPRequestHandler):
    server_version = "Panel"

    def log_message(self, *a):
        pass

    def enviar(self, codigo, cuerpo, tipo="application/json; charset=utf-8"):
        if isinstance(cuerpo, (dict, list)):
            cuerpo = json.dumps(cuerpo, ensure_ascii=False)
        if isinstance(cuerpo, str):
            cuerpo = cuerpo.encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(cuerpo)

    def host_ok(self):
        # Evita que otra página (DNS rebinding) hable con el panel.
        return self.headers.get("Host", "").split(":")[0] in ("127.0.0.1", "localhost")

    def do_GET(self):
        if not self.host_ok():
            return self.enviar(403, {"error": "host"})
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        try:
            if u.path in ("/", "/index.html"):
                return self.enviar(200, (WEB / "index.html").read_bytes(), MIME[".html"])
            if u.path.startswith("/ui/"):
                p = (WEB / u.path[4:]).resolve()
                if p.parent != WEB or p.suffix not in (".css", ".js") or not p.is_file():
                    return self.enviar(404, {"error": "no encontrado"})
                return self.enviar(200, p.read_bytes(), MIME[p.suffix])
            if u.path in ("/api/edicion", "/api/captura", "/api/momentos", "/api/pagina"):
                if not existe_tema(q.get("t", "")):
                    return self.enviar(404, {"error": "No existe ese tema."})
                return self.leer_edicion(u.path, q)
            if u.path == "/api/ping":
                return self.enviar(200, {"ok": True})
            if u.path == "/api/estado":
                return self.enviar(200, {"temas": temas(), "herramientas": herramientas()})
            if u.path == "/api/tema":
                if not existe_tema(q.get("t", "")):
                    return self.enviar(404, {"error": "No existe ese tema."})
                return self.enviar(200, estado_tema(q["t"]))
            if u.path == "/api/tareas":
                return self.enviar(200, [t.json() for t in reversed(TAREAS)])
            if u.path.startswith("/f/"):
                p = (ROOT / urllib.parse.unquote(u.path[3:])).resolve()
                if not p.is_relative_to(TRAB) or not p.is_file():
                    return self.enviar(404, {"error": "no encontrado"})
                body = p.read_bytes()
                if p.name == "visor.html" and p.is_relative_to(TRAB) and re.fullmatch(r"v[0-9]+", p.parent.name):
                    params = urllib.parse.urlencode({"generar": p.parent.name, "tema": p.parent.parent.name})
                    estilo = "background:#185da6;color:white;padding:8px 12px;border-radius:6px;text-decoration:none"
                    link = f'<a href="/?{params}" style="{estilo}">Generar manual en el panel</a>'
                    body = body.replace(b'<div class="herr">', b'<div class="herr">' + link.encode(), 1)
                return self.enviar(200, body, MIME.get(p.suffix.lower(), "application/octet-stream"))
            self.enviar(404, {"error": "no encontrado"})
        except Exception as e:
            self.enviar(500, {"error": str(e)})

    def leer_edicion(self, ruta, q):
        from documentador import borrador, momentos

        tema = q["t"]
        try:
            if ruta == "/api/edicion":
                ed = borrador.leer(tema)
                return self.enviar(200, {"edicion": ed, "problemas": borrador.revisar(ed) if ed else []})
            if ruta == "/api/captura":
                return self.enviar(200, borrador.captura(tema, q.get("v", ""), int(q.get("n", 0))).read_bytes(), MIME[".png"])
            if ruta == "/api/momentos":
                return self.enviar(200, {"items": momentos.momentos(tema, q.get("v", ""))})
            d = borrador.documento(tema, q.get("d", ""))
            nombre = q.get("p", "")
            if not re.fullmatch(r"pag_\d+\.png", nombre) or not (d / "paginas" / nombre).is_file():
                return self.enviar(404, {"error": "no encontrado"})
            return self.enviar(200, (d / "paginas" / nombre).read_bytes(), MIME[".png"])
        except ValueError as e:
            return self.enviar(400, {"error": str(e)})

    def subir(self):
        """Copia un video arrastrado que no se encontró en las carpetas habituales."""
        q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
        tema, nombre, largo = q.get("t", ""), Path(q.get("nombre", "")).name, int(self.headers.get("Content-Length") or 0)
        self.close_connection = True  # si se rechaza, el resto del archivo no se lee
        if not existe_tema(tema) or not tema_valido(nombre) or Path(nombre).suffix.lower() not in EXT_VIDEO or largo <= 0:
            return self.enviar(400, {"error": "Ese archivo no es un video compatible (mp4, mkv, mov o webm)."})
        d = destino_subida(tema)
        d.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(d).free < largo * 1.2:
            return self.enviar(400, {"error": "No hay espacio en el disco para copiar ese video."})
        final = d / nombre
        if final.exists():
            final = d / f"{final.stem}-{uuid.uuid4().hex[:4]}{final.suffix}"
        tmp = d / (uuid.uuid4().hex + ".parcial")
        try:
            falta = largo
            with tmp.open("wb") as f:
                while falta:
                    ULTIMO_LATIDO[0] = time.time()
                    bloque = self.rfile.read(min(falta, 1 << 20))
                    if not bloque:
                        raise ValueError("Se cortó la copia del video. Probá de nuevo.")
                    f.write(bloque)
                    falta -= len(bloque)
            tmp.replace(final)
        except (OSError, ValueError) as e:
            tmp.unlink(missing_ok=True)
            return self.enviar(400, {"error": str(e)})
        return self.enviar(200, {"ruta": str(final)})

    def do_POST(self):
        # El encabezado propio obliga al navegador a pedir permiso (CORS), así que otras páginas no pueden usar el panel.
        if not self.host_ok() or self.headers.get("X-Panel") != "1":
            return self.enviar(403, {"error": "origen"})
        if urllib.parse.urlparse(self.path).path == "/api/subir":
            return self.subir()
        largo = int(self.headers.get("Content-Length") or 0)
        d = json.loads(self.rfile.read(largo) or b"{}")
        ruta = urllib.parse.urlparse(self.path).path
        try:
            if ruta == "/api/latido":
                ULTIMO_LATIDO[0] = time.time()
                PESTANA_CERRADA[0] = False
                return self.enviar(200, {"ok": True})
            if ruta == "/api/salida":
                ULTIMO_LATIDO[0] = time.time()
                PESTANA_CERRADA[0] = True
                return self.enviar(200, {"ok": True})
            if ruta == "/api/cerrar":
                if en_curso():
                    return self.enviar(409, {"error": "Hay un proceso activo. Esperá a que termine."})
                self.enviar(200, {"ok": True})
                threading.Thread(target=lambda: (time.sleep(0.3), os._exit(0)), daemon=True).start()
                return None
            if ruta == "/api/cancelar":
                t = en_curso()
                if t:
                    t.cancelar = True
                    if t.proceso:
                        # con sus hijos (FFmpeg)
                        subprocess.run(
                            ["taskkill", "/T", "/F", "/PID", str(t.proceso.pid)], capture_output=True, creationflags=NO_WIN
                        )
                return self.enviar(200, {"ok": bool(t)})
            tema = d.get("tema", "")
            general = ruta == "/api/tema_nuevo" or ruta == "/api/abrir" and d.get("que") in ("proyecto", "patrones")
            if not general and not existe_tema(tema):
                return self.enviar(400, {"error": "Elegí un tema."})
            if ruta == "/api/tema_nuevo":
                nombre = d.get("nombre", "").strip()
                if not tema_valido(nombre):
                    return self.enviar(400, {"error": 'El nombre no puede tener \\ / : * ? " < > |'})
                (TRAB / nombre).mkdir(parents=True, exist_ok=True)
                return self.enviar(200, {"tema": nombre})
            if ruta == "/api/abrir":
                abrir(d.get("que", ""), tema, d.get("video", ""))
                return self.enviar(200, {"ok": True})
            if ruta == "/api/elegir_videos":
                return self.enviar(200, {"rutas": elegir_videos(d.get("idioma") == "en")})
            if ruta == "/api/ubicar":
                return self.enviar(200, {"ruta": ubicar(tema, d.get("nombre", ""), d.get("tamano", 0))})
            if ruta == "/api/edicion":
                from documentador import borrador

                acciones = {
                    "guardar": lambda: borrador.guardar(tema, d.get("datos")),
                    "nueva": lambda: borrador.nueva(tema, idioma=idioma_manual(d)),
                }
                if d.get("accion") not in acciones:
                    return self.enviar(404, {"error": "no encontrado"})
                ed = acciones[d["accion"]]()
                return self.enviar(200, {"edicion": ed, "problemas": borrador.revisar(ed)})
            if ruta == "/api/abrir_documento":
                from documentador import borrador

                doc = borrador.documento(tema, d.get("nombre"))
                que = {"docx": "Manual - *.docx", "pdf": "Manual - *.pdf"}.get(d.get("que"))
                os.startfile(str(next(doc.glob(que)) if que else doc))
                return self.enviar(200, {"ok": True})
            if en_curso():
                return self.enviar(409, {"error": f"Hay una tarea en curso: {en_curso().titulo}. Esperá a que termine."})
            if ruta == "/api/preparar":
                return self.enviar(200, tarea_preparar(tema, d.get("rutas") or [d.get("ruta", "")]).json())
            if ruta == "/api/analizar":
                vids = d.get("videos") or []
                if not vids or not all(re.fullmatch(r"v[1-9]\d*", str(v)) for v in vids):
                    return self.enviar(400, {"error": "Elegí al menos un video."})
                return self.enviar(200, tarea_analizar(tema, vids, d.get("perfil", "Infraestructura"), idioma_manual(d)).json())
            if ruta == "/api/generar":
                return self.enviar(200, tarea_generar(tema).json())
            if ruta == "/api/visor":
                vid = d.get("video", "")
                if not re.fullmatch(r"v\d+", vid):
                    return self.enviar(400, {"error": "Video inválido."})
                return self.enviar(200, tarea_visor(tema, vid).json())
            self.enviar(404, {"error": "no encontrado"})
        except (FileNotFoundError, ValueError, RuntimeError) as e:
            self.enviar(400, {"error": str(e)})
        except Exception as e:
            self.enviar(500, {"error": str(e)})


def ya_abierto():
    try:
        info = json.loads(leer(INSTANCIA, "{}"))
    except ValueError:
        return None
    if not info.get("puerto"):
        return None
    base = f"http://127.0.0.1:{info['puerto']}"
    try:
        with urlopen(Request(base + "/api/ping"), timeout=1.5) as r:
            return base if r.status == 200 else None
    except OSError:
        return None


def puerto_libre():
    for p in (PUERTO_PREFERIDO, 0):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", p))
                return s.getsockname()[1]
            except OSError:
                continue
    return None


def vigilar(srv):
    # Se cierra 2 minutos después de cerrar la pestaña, si no hay tareas. Sin ese aviso espera 12 horas:
    # el navegador duerme las pestañas de fondo y dejan de mandar el latido aunque sigan abiertas.
    while True:
        time.sleep(15)
        if time.time() - ULTIMO_LATIDO[0] > (120 if PESTANA_CERRADA[0] else 12 * 3600) and not en_curso():
            INSTANCIA.unlink(missing_ok=True)
            srv.shutdown()
            return


def precargar():
    """Los componentes de imagen tardan unos segundos en cargar: que no los espere la primera pantalla."""
    with contextlib.suppress(Exception):  # sin las herramientas instaladas el panel igual abre
        from documentador import analisis, borrador  # noqa: F401


def main():
    abrir_pagina = "--no-abrir" not in sys.argv
    base = ya_abierto()
    if base:
        if abrir_pagina:
            webbrowser.open(base)
        return
    puerto = puerto_libre()
    srv = ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)
    INSTANCIA.write_text(json.dumps({"puerto": puerto, "pid": os.getpid()}), encoding="utf-8")
    threading.Thread(target=vigilar, args=(srv,), daemon=True).start()
    threading.Thread(target=precargar, daemon=True).start()
    base = f"http://127.0.0.1:{puerto}"
    print("Panel en", base, flush=True)
    if abrir_pagina:
        webbrowser.open(base)
    try:
        srv.serve_forever()
    finally:
        INSTANCIA.unlink(missing_ok=True)

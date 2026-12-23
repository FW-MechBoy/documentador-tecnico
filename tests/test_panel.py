"""El servidor del panel: qué acepta, qué rechaza y cómo avanzan las tareas."""

import json
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from documentador import panel
from tests.base import ConTema


class Panel(ConTema):
    def setUp(self):
        super().setUp()
        self.ed = self.crear_borrador()

    def test_servidor(self):
        srv = panel.ThreadingHTTPServer(("127.0.0.1", 0), panel.Manejador)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        base = f"http://127.0.0.1:{srv.server_port}"

        def pedir(ruta, cuerpo=None, cab=None):
            if cab is None:
                cab = {"X-Panel": "1"}
            try:
                with urlopen(Request(base + ruta, cuerpo, cab)) as r:
                    return r.status, r.read()
            except HTTPError as x:
                return x.code, x.read()

        def js(o):
            return json.dumps(o).encode()

        self.assertEqual(pedir("/ui/panel.js")[0], 200)
        for r in ("/ui/..%2fpanel.py", "/ui/../panel.py", "/ui/index.html"):
            self.assertEqual(pedir(r)[0], 404)
        self.assertEqual(json.loads(pedir("/api/edicion?t=Demo")[1])["edicion"]["perfil"], "Backup")
        self.assertEqual(json.loads(pedir("/api/tema?t=Demo")[1])["borrador"]["capturas"], 3)
        self.assertEqual(pedir("/api/captura?t=Demo&v=v1&n=1")[1][:4], b"\x89PNG")
        for r in ("v=../v1&n=1", "v=v1&n=99", "v=v1&n=x"):
            self.assertEqual(pedir("/api/captura?t=Demo&" + r)[0], 400, r)
        self.assertEqual(pedir("/api/edicion", js({"tema": "Demo", "accion": "guardar", "datos": {}}))[0], 400)
        self.assertEqual(
            pedir("/api/edicion", js({"tema": "Demo", "accion": "guardar", "datos": self.ed}), {})[0],
            403,
            "otra página no puede escribir",
        )
        self.assertEqual(pedir("/api/subir?t=Demo&nombre=..%2Fmalo.exe", b"x")[0], 400)
        st, r = pedir("/api/subir?t=Demo&nombre=..%2F..%2Fdemo.mp4", b"video")
        self.assertEqual((st, Path(json.loads(r)["ruta"])), (200, self.dir / "entrada" / "Demo" / "demo.mp4"))
        self.assertEqual(
            json.loads(pedir("/api/ubicar", js({"tema": "Demo", "nombre": "demo.mp4", "tamano": 5}))[1])["ruta"],
            str(self.dir / "entrada" / "Demo" / "demo.mp4"),
        )

    def test_cancelar_y_avance(self):
        def lento(t):
            for i in range(1, 500):
                t.log(f"Revisando · bloque {i} de 499")
                time.sleep(0.01)

        t = panel.lanzar(panel.Tarea("analizar", "x", "Demo", ["a"]), lento)
        time.sleep(0.2)
        self.assertGreater(t.avance["faltan"], 0)
        t.cancelar = True
        time.sleep(0.2)
        self.assertEqual(t.estado, "cancelada")

    def test_varios_videos(self):
        for n in "abc":
            (self.dir / f"{n}.mp4").write_bytes(b"x")
        rutas = [str(self.dir / f"{n}.mp4") for n in "abc"]
        with patch.object(panel, "lanzar", side_effect=lambda t, f: t):
            t = panel.tarea_preparar("Demo", rutas + rutas[:1])
        self.assertEqual(len(t.pasos), 12)
        self.assertEqual([t.pasos[i]["nombre"][:7] for i in (0, 4, 8)], ["Video 3", "Video 4", "Video 5"])

    def test_prepara_cada_video(self):
        """Corre los cuatro pasos de cada video con el comando que corresponde."""
        (self.dir / "a.mp4").write_bytes(b"x")
        with patch.object(panel.Tarea, "correr", autospec=True) as correr:
            t = panel.tarea_preparar("Demo", [str(self.dir / "a.mp4")])
            for _ in range(200):
                if t.estado != "en curso":
                    break
                time.sleep(0.02)
        self.assertEqual((t.estado, t.error), ("lista", ""))
        modulos = [c.args[1][c.args[1].index("-m") + 1] for c in correr.call_args_list]
        self.assertEqual(modulos, [f"documentador.{m}" for m in ("extraer", "transcribir", "momentos", "visor")])


if __name__ == "__main__":
    unittest.main()

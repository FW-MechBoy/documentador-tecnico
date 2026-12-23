"""Todo texto que ve el usuario tiene su versión en inglés, con los mismos datos."""

import ast
import json
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
UI = RAIZ / "documentador" / "web"
SERVIDOR = sorted((RAIZ / "documentador").glob("*.py"))


def diccionario(nombre):
    js = (UI / "idiomas.js").read_text(encoding="utf-8")
    return json.loads(re.search(r"const " + nombre + r" = (\{.*?\n\});", js, re.S)[1])


def claves_js(js):
    """Las claves de T`…`, con cada ${…} como {n}. Admite T`…` adentro de otro."""
    out, i = [], 0

    def plantilla(i):
        clave, n = "", 0
        while js[i] != "`":
            if js.startswith("${", i):
                clave, n, i = f"{clave}{{{n}}}", n + 1, codigo(i + 2)
            else:
                i += js[i] == "\\"
                clave, i = clave + js[i], i + 1
        out.append(clave)
        return i + 1

    def codigo(i):
        nivel = 1
        while nivel:
            if js.startswith("T`", i):
                i = plantilla(i + 2)
                continue
            nivel += {"{": 1, "}": -1}.get(js[i], 0)
            i += 1
        return i

    while (i := js.find("T`", i)) >= 0:
        i = plantilla(i + 2)
    return out


def textos(n):
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return [n.value]
    if isinstance(n, ast.JoinedStr):
        clave, i = "", 0
        for v in n.values:
            if isinstance(v, ast.Constant):
                clave += v.value
            else:
                clave, i = f"{clave}{{{i}}}", i + 1
        return [clave]
    if isinstance(n, ast.IfExp):
        return textos(n.body) + textos(n.orelse)
    return [x for e in n.elts for x in textos(e)] if isinstance(n, (ast.List, ast.Tuple)) else []


def mensajes(ruta):
    for n in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
        nodos = []
        if isinstance(n, ast.Call):
            f = getattr(n.func, "attr", getattr(n.func, "id", ""))
            if f == "exigir":
                nodos = n.args[1:]
            elif f == "Tarea":
                nodos = [n.args[1], n.args[3]]
            elif f in ("log", "Cancelada") or f.endswith("Error"):
                nodos = n.args
        elif isinstance(n, ast.Dict):
            nodos = [v for k, v in zip(n.keys, n.values, strict=False) if getattr(k, "value", "") == "error"]
        for x in nodos:
            yield from (t for t in textos(x) if t and not t.startswith(("$ ", "ERROR")))


class Idiomas(unittest.TestCase):
    def test_pantallas(self):
        en = diccionario("EN")
        claves = claves_js((UI / "panel.js").read_text(encoding="utf-8"))
        self.assertGreater(len(claves), 200)
        self.assertEqual(sorted({c for c in claves if c not in en}), [])

    def test_pagina(self):
        en, html = diccionario("EN"), (UI / "index.html").read_text(encoding="utf-8")
        html = re.sub(r"<(script|svg|title).*?</\1>", "", html, flags=re.S)
        t = [x.strip() for x in re.findall(r">([^<>]+)<", html)] + re.findall(r'(?:aria-label|placeholder|title)="([^"]+)"', html)
        self.assertEqual(sorted({x for x in t if re.search(r"\w{2}", x) and x not in en} - {"Español", "English"}), [])

    def test_servidor(self):
        en = diccionario("EN_SERVIDOR")
        self.assertEqual(sorted({m for p in SERVIDOR for m in mensajes(p) if m not in en}), [])

    def test_mismos_datos(self):
        for d in ("EN", "EN_SERVIDOR"):
            for es, en in diccionario(d).items():
                self.assertEqual(sorted(re.findall(r"\{\d\}", es)), sorted(re.findall(r"\{\d\}", en)), es)


if __name__ == "__main__":
    unittest.main()

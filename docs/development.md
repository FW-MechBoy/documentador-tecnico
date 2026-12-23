# Development

[Español](desarrollo.md) · **English**

## Structure

| File | What it does |
| --- | --- |
| `instalar.py` | Sets up the PC and creates the `Panel` shortcut |
| `documentador/panel.py` | Local server (`127.0.0.1`) and tasks with their progress |
| `documentador/web/` | The interface: `panel.js`, `panel.css`, `idiomas.js` (translations) and the viewer for each video |
| `documentador/extraer.py`, `transcribir.py`, `momentos.py`, `visor.py` | The four steps that prepare a video: extract, transcribe, find moments, viewer |
| `documentador/motor.py`, `analisis.py` | The local AI: the model, and validation of its answers |
| `documentador/borrador.py` | The draft edited in the panel, and its checks before building |
| `documentador/privacidad.py` | What counts as sensitive data, and how it is hidden in text and screenshots |
| `documentador/manual_docx.py`, `exportar.py`, `maquetar.py` | DOCX, PDF and closing gaps between pages |
| `tests/` | Tests, with made-up data |

`trabajo/` is created when the program is used and holds real data: it is never uploaded. A topic can have `trabajo/<topic>/pantalla.json` to always crop the same way and cover fixed areas, such as the presenter's name: `{"recorte": [x1, y1, x2, y2], "tapar": [[x1, y1, x2, y2]]}` (`recorte` is the crop, `tapar` the areas to cover). Areas are measured on the cropped image.

## Tests

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -X utf8 -m unittest
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m ruff format --check .
```

The PDF test uses LibreOffice or, without it, Microsoft Word; with neither it is skipped. `$env:PRUEBA_IA='1'` adds the local AI. GitHub runs the rest on every change.

## Code rules

- New panel text is written in Spanish as T`texto`, with its translation in `idiomas.js` (server messages go in `EN_SERVIDOR`). A test fails if one is missing.
- The AI instructions, `SYSTEM` and `SYSTEM_EN` in `motor.py`, are changed together. DOCX headings are in `ROTULOS`, in `manual_docx.py`.
- Colours use the variables in `panel.css`, which have a value for each mode.
- If a button or a step changes, update the help view.

## Rules for the manuals

1. Only what worked. What failed goes to pending.
2. By topic and procedure: goal, where, steps, screenshots and verification.
3. No people, and no mention of videos, sessions or minutes.
4. Machines are named by role and values go between `< >`. Accounts, machines, IPs and exact versions never appear.
5. OCR does not see everything: look at each screenshot before building.

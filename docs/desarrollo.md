# Desarrollo

**Español** · [English](development.md)

## Estructura

| Archivo | Qué hace |
| --- | --- |
| `instalar.py` | Prepara la PC y crea el acceso directo `Panel` |
| `documentador/panel.py` | Servidor local (`127.0.0.1`) y tareas con su avance |
| `documentador/web/` | La pantalla: `panel.js`, `panel.css`, `idiomas.js` y el visor de cada video |
| `documentador/extraer.py`, `transcribir.py`, `momentos.py`, `visor.py` | Los cuatro pasos para preparar un video |
| `documentador/motor.py`, `analisis.py` | La IA local: el modelo, y la validación de lo que responde |
| `documentador/borrador.py` | El borrador que se corrige en el panel, y sus controles antes de generar |
| `documentador/privacidad.py` | Qué es un dato sensible, y cómo se tapa en textos y capturas |
| `documentador/manual_docx.py`, `exportar.py`, `maquetar.py` | El DOCX, el PDF y el ajuste de huecos entre páginas |
| `tests/` | Pruebas, con datos inventados |

`trabajo/` se crea al usar el programa y tiene datos reales: no se sube. Un tema puede tener `trabajo/<tema>/pantalla.json` para recortar siempre lo mismo y tapar zonas fijas, como el nombre de quien presenta: `{"recorte": [x1, y1, x2, y2], "tapar": [[x1, y1, x2, y2]]}`. Las zonas se miden sobre la imagen ya recortada.

## Pruebas

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -X utf8 -m unittest
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m ruff format --check .
```

La del PDF usa LibreOffice o, si no está, Microsoft Word; sin ninguno se saltea. Con `$env:PRUEBA_IA='1'` se suma la IA local. GitHub corre el resto en cada cambio.

## Reglas del código

- Todo texto nuevo del panel va en español como T`texto`, con su traducción en `idiomas.js` (los mensajes del servidor, en `EN_SERVIDOR`). Una prueba falla si falta alguna.
- Las instrucciones de la IA, `SYSTEM` y `SYSTEM_EN` en `motor.py`, se cambian juntas. Los títulos del DOCX están en `ROTULOS`, en `manual_docx.py`.
- Los colores van con las variables de `panel.css`, que tienen un valor para cada modo.
- Si cambia un botón o un paso, se actualiza "Cómo se usa".

## Reglas para los manuales

1. Solo lo que funcionó. Lo que falló va a pendientes.
2. Por tema y por proceso: objetivo, dónde, pasos, capturas y verificación.
3. Sin personas ni menciones a videos, sesiones o minutos.
4. Los equipos se nombran por su rol y los valores van entre `< >`. Nunca quedan cuentas, equipos, IPs ni versiones exactas.
5. El OCR no ve todo: cada captura se mira antes de generar.

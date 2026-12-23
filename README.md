<p align="center"><img src="docs/capturas/portada.es.png" alt="Grabás la pantalla. Sale el manual. Todo se procesa en tu PC."></p>

<h1 align="center">Documentador técnico</h1>

<p align="center"><b>Español</b> · <a href="README.en.md">English</a></p>

<p align="center">
  <a href="https://github.com/FW-MechBoy/documentador-tecnico/actions/workflows/pruebas.yml"><img alt="Pruebas" src="https://github.com/FW-MechBoy/documentador-tecnico/actions/workflows/pruebas.yml/badge.svg"></a>
  <a href="https://www.python.org/downloads/"><img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-2C6A9E"></a>
  <a href="#qué-necesitás"><img alt="Windows" src="https://img.shields.io/badge/Windows-1F4E79"></a>
  <a href="LICENSE"><img alt="Licencia MIT" src="https://img.shields.io/badge/Licencia-MIT-2E7D57"></a>
</p>

Alguien muestra un procedimiento en una videollamada, queda grabado y nadie vuelve a mirar la grabación. Este programa la convierte en un manual operativo en DOCX y PDF, con pasos, capturas y verificación. La transcripción, el análisis con IA y el armado se hacen en tu PC: los videos no se suben a ningún lado.

![Recorrido por los cuatro pasos: videos, revisar, tapar datos y descargar](docs/capturas/recorrido.es.gif)

## Cómo funciona

| Paso | Qué hace el programa | Qué hacés vos |
| --- | --- | --- |
| **1. Videos** | Transcribe el audio y separa los momentos en que cambia la pantalla | Arrastrás una o varias grabaciones |
| **2. Revisar** | Una IA local propone los procesos, con sus pasos y capturas | Los unís, ordenás y corregís |
| **3. Tapar datos** | Tapa IPs, correos y los nombres de tu lista | Mirás cada captura y tapás lo que falte |
| **4. Descargar** | Genera el DOCX y el PDF, con índice y figuras numeradas | Le das la última leída |

El panel está en español e inglés, claro y oscuro. Cada manual puede salir en cualquiera de los dos idiomas. La transcripción espera audio en español.

## Los datos sensibles se tapan antes de generar

![La misma pantalla en la grabación y en el manual, con el servidor, la dirección, el correo y el responsable tapados](docs/capturas/tapado.es.png)

En este ejemplo, el programa tapó solo el servidor, la dirección y el correo. El nombre de la persona se tapó a mano. El OCR no reconoce todo, y por eso el manual no se genera hasta que marcás cada captura como mirada.

## Cómo queda el manual

[![Dos páginas de un manual de ejemplo](docs/capturas/manual.es.jpg)](docs/ejemplo/manual.es.pdf)

[Ver el PDF completo](docs/ejemplo/manual.es.pdf). El DOCX se edita con LibreOffice, Google Docs o el programa que uses. La aplicación y los datos de todas las imágenes son ficticios.

## Con qué está hecho

| Tarea | Herramienta |
| --- | --- |
| Transcripción | Whisper, con faster-whisper |
| Borrador de los procesos | Qwen 3.8 (27B), con el motor de Ollama |
| Lectura de las pantallas para tapar datos | RapidOCR |
| Documentos | python-docx y LibreOffice |
| Panel | Python, HTML, CSS y JavaScript, sin frameworks |

## Qué necesitás

- Windows
- [Python 3.12](https://www.python.org/downloads/)
- [LibreOffice](https://es.libreoffice.org/), para el PDF
- [Ollama](https://ollama.com/) con el modelo `qwen3.8:27b`, para que la IA arme el borrador. Sin él podés usar "Escribirlo yo".
- Se probó con una placa NVIDIA. Sin ella, Whisper usa el procesador y tarda bastante más.

## Instalación

```powershell
git clone https://github.com/FW-MechBoy/documentador-tecnico.git
cd documentador-tecnico
py -3.12 instalar.py
ollama pull qwen3.8:27b
```

`instalar.py` baja las bibliotecas y el modelo de Whisper (unos 3 GB). Después, el uso es local.

Para usarlo, doble clic en `Panel`, el acceso directo que queda en la carpeta. La guía está en "Cómo se usa".

Antes de empezar, tocá "Nombres para tapar" y agregá los equipos, personas y clientes que no tengan que aparecer. Esa lista queda solo en tu PC.

## Antes de compartir un manual

El OCR no reconoce todo. Leé el documento completo y mirá cada captura. No compartas la carpeta `trabajo` ni `patrones_sensibles.txt`: tienen datos reales, y por eso están en `.gitignore`. Los borradores se guardan en `%LOCALAPPDATA%\DocumentadorTecnico`.

## Desarrollo

La estructura, las pruebas y las reglas están en [docs/desarrollo.md](docs/desarrollo.md).

## Licencia

[MIT](LICENSE). Las bibliotecas que usa tienen las suyas; la de PyMuPDF es AGPL 3.0, a tener en cuenta si distribuís un producto que la incluya.

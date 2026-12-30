<p align="center">
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/capturas/portada.en.png">
  <img src="docs/capturas/portada.en.webp" alt="Record your screen. Get the manual. Local AI: your videos never leave your PC.">
</picture>
</p>

<h1 align="center">Technical documenter</h1>

<p align="center"><a href="README.md">Español</a> · <b>English</b></p>

<p align="center">
  <a href="https://github.com/FW-MechBoy/documentador-tecnico/actions/workflows/pruebas.yml"><img alt="Tests" src="https://github.com/FW-MechBoy/documentador-tecnico/actions/workflows/pruebas.yml/badge.svg"></a>
  <a href="https://www.python.org/downloads/"><img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-2C6A9E"></a>
  <a href="#requirements"><img alt="Windows" src="https://img.shields.io/badge/Windows-1F4E79"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/License-MIT-2E7D57"></a>
</p>

Someone shows a procedure on a video call, it gets recorded, and nobody watches the recording again. This program turns it into an operating manual in DOCX and PDF, with steps, screenshots and checks. Transcription, AI analysis and document building all run on your PC: videos are never uploaded.

▶ **[Watch it work in 4 minutes](https://youtu.be/mK6PvsRMNbM)** (in Spanish) · [YouTube channel](https://www.youtube.com/@mechboycloud) · If it helped you, leave a ⭐ so more people can find it.

## Four steps

<table>
<tr>
<td width="50%" valign="top"><img src="docs/capturas/paso1.en.webp" alt="Step 1: Videos"><br>Drop in one or more recordings. The program transcribes the audio and picks out the moments when the screen changes.</td>
<td width="50%" valign="top"><img src="docs/capturas/paso2.en.webp" alt="Step 2: Review"><br>A local AI proposes procedures with their steps and screenshots. You merge, reorder and correct them.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/capturas/paso3.en.webp" alt="Step 3: Hide data"><br>The program covers IPs, email addresses and the names on your list. You look at every screenshot and cover what is left.</td>
<td width="50%" valign="top"><img src="docs/capturas/paso4.en.webp" alt="Step 4: Download"><br>Out come the DOCX and the PDF, with contents and numbered figures. You give them a final read.</td>
</tr>
</table>

## See it run

![Walkthrough of the four steps in the panel, ending with the manual open](docs/capturas/recorrido.en.gif)

## Sensitive data is covered first

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/capturas/tapado.en.png">
  <img src="docs/capturas/tapado.en.webp" alt="First the program covers the server, address and email; then a person covers the remaining name">
</picture>

OCR does not catch everything. That is why the manual is not built until you mark every screenshot as checked.

## What the manual looks like

[![Two pages of a sample manual](docs/capturas/manual.en.jpg)](docs/ejemplo/manual.en.pdf)

[See the full PDF](docs/ejemplo/manual.en.pdf). The DOCX can be edited in LibreOffice, Google Docs or whatever you use. The application and data in every image are fictional.

## Your way

![The panel, half in light mode and half in dark mode](docs/capturas/modos.en.webp)

Each manual can be written in Spanish or English, whatever language the panel is in. The audio can be in Spanish or English: the program detects it by itself.

## What it is built with

| Task | Tool |
| --- | --- |
| Transcription | Whisper, through faster-whisper |
| Drafting the procedures | Qwen 3.8 (27B), on the Ollama engine |
| Reading screens to hide data | RapidOCR |
| Documents | python-docx and LibreOffice |
| Panel | Python, HTML, CSS and JavaScript, no frameworks |

## Requirements

- Windows
- [Python 3.12](https://www.python.org/downloads/)
- [LibreOffice](https://www.libreoffice.org/), for the PDF
- [Ollama](https://ollama.com/) with the `qwen3.8:27b` model, so the AI can write the draft. Without it you can still use "Write it myself".
- Tested with an NVIDIA card. Without one, Whisper runs on the processor and takes much longer.

## Installation

```powershell
git clone https://github.com/FW-MechBoy/documentador-tecnico.git
cd documentador-tecnico
py -3.12 instalar.py
ollama pull qwen3.8:27b
```

`instalar.py` downloads the libraries and the Whisper model (about 3 GB). After that, everything runs locally.

To use it, double-click `Panel`, the shortcut left in the folder. The language switch is at the bottom left, and the guide is in the help view.

Before you start, click "Names to hide" and add the machines, people and clients that must not appear. That list stays on your PC.

## Before sharing a manual

OCR does not catch everything. Read the whole document and look at every screenshot. Do not share the `trabajo` folder or `patrones_sensibles.txt`: they hold real data, which is why they are in `.gitignore`. Drafts are kept in `%LOCALAPPDATA%\DocumentadorTecnico`.

## Development

The code and its comments are in Spanish. Structure, tests and rules are in [docs/development.md](docs/development.md).

## License

[MIT](LICENSE). The libraries it uses have their own; PyMuPDF is under AGPL 3.0, which matters if you distribute a product that includes it.

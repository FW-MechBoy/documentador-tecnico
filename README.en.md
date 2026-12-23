<p align="center"><img src="docs/capturas/portada.en.png" alt="Record your screen. Get the manual. Everything runs on your PC."></p>

<h1 align="center">Technical documenter</h1>

<p align="center"><a href="README.md">Español</a> · <b>English</b></p>

<p align="center">
  <a href="https://github.com/FW-MechBoy/documentador-tecnico/actions/workflows/pruebas.yml"><img alt="Tests" src="https://github.com/FW-MechBoy/documentador-tecnico/actions/workflows/pruebas.yml/badge.svg"></a>
  <a href="https://www.python.org/downloads/"><img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-2C6A9E"></a>
  <a href="#requirements"><img alt="Windows" src="https://img.shields.io/badge/Windows-1F4E79"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/License-MIT-2E7D57"></a>
</p>

Someone shows a procedure on a video call, it gets recorded, and nobody watches the recording again. This program turns it into an operating manual in DOCX and PDF, with steps, screenshots and checks. Transcription, AI analysis and document building all run on your PC: videos are never uploaded.

![Walkthrough of the four steps: videos, review, hide data and download](docs/capturas/recorrido.en.gif)

## How it works

| Step | What the program does | What you do |
| --- | --- | --- |
| **1. Videos** | Transcribes the audio and picks out the moments when the screen changes | Drop in one or more recordings |
| **2. Review** | A local AI proposes procedures with their steps and screenshots | Merge, reorder and correct them |
| **3. Hide data** | Covers IPs, email addresses and the names on your list | Look at every screenshot and cover what is left |
| **4. Download** | Builds the DOCX and PDF, with contents and numbered figures | Give it a final read |

The panel is available in Spanish and English, light and dark. Each manual can be written in either language. Transcription expects Spanish audio.

## Sensitive data is covered before the manual is built

![The same screen in the recording and in the manual, with the server, address, email and owner covered](docs/capturas/tapado.en.png)

In this example the program covered the server, address and email on its own. The person's name was covered by hand. OCR does not catch everything, so the manual is not built until you mark every screenshot as checked.

## What the manual looks like

[![Two pages of a sample manual](docs/capturas/manual.en.jpg)](docs/ejemplo/manual.en.pdf)

[See the full PDF](docs/ejemplo/manual.en.pdf). The DOCX can be edited in LibreOffice, Google Docs or whatever you use. The application and data in every image are fictional.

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

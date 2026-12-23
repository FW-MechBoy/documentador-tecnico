# Technical documenter

[Español](README.md) · **English**

Turns screen recordings into operating manuals in DOCX and PDF. Transcription, AI analysis and document building all run on your PC: videos are never uploaded.

![Panel with the prepared videos](docs/capturas/videos.en.jpg)

## What it does

1. **Videos.** Drop in one or more recordings. Whisper transcribes them and the moments when the screen changes are picked out.
2. **Review.** A local AI proposes procedures with their steps and screenshots. You merge, reorder and correct them.
3. **Hide data.** OCR covers IPs, email addresses and the names on your list. You look at every screenshot and cover what is left.
4. **Download.** Builds the DOCX and PDF files, with contents and numbered figures. The DOCX can be edited in LibreOffice, Google Docs or whatever you use.

The panel is available in Spanish and English, light and dark. Each manual can be written in either language. Transcription expects Spanish audio.

![Reviewing the steps](docs/capturas/revisar.en.jpg)

## What the manual looks like

[![Two pages of a sample manual](docs/capturas/manual.en.jpg)](docs/ejemplo/manual.en.pdf)

[See the full PDF](docs/ejemplo/manual.en.pdf). The application and data in the sample are fictional.

## Requirements

- Windows
- [Python 3.12](https://www.python.org/downloads/)
- [LibreOffice](https://www.libreoffice.org/), for the PDF
- [Ollama](https://ollama.com/) with the `qwen3.8:27b` model, so the AI can write the draft. Without it you can still use "Write it myself".
- Tested with an NVIDIA card. Without one, Whisper runs on the processor and takes much longer.

## Installation

```powershell
py -3.12 instalar.py
ollama pull qwen3.8:27b
```

`instalar.py` downloads the libraries and the Whisper model (about 3 GB). After that, everything runs locally.

To use it, double-click `Panel`, the shortcut left in the folder. The language switch is at the bottom left, and the guide is in the help view.

Before you start, click "Names to hide" and add the machines, people and clients that must not appear. That list stays on your PC.

## Before sharing a manual

OCR does not catch everything. Read the whole document and look at every screenshot. Do not share the `trabajo` folder or `patrones_sensibles.txt`: they hold real data, which is why they are in `.gitignore`. Drafts are kept in `%LOCALAPPDATA%\DocumentadorTecnico`.

## Development

The program is written in Python; the interface is HTML, CSS and JavaScript with no dependencies. The code and its comments are in Spanish. Structure, tests and rules are in [docs/development.md](docs/development.md).

## License

[MIT](LICENSE). The libraries it uses have their own; PyMuPDF is under AGPL 3.0, which matters if you distribute a product that includes it.

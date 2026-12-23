# Documentador técnico

**Español** · [English](README.en.md)

Convierte grabaciones de pantalla en manuales operativos en DOCX y PDF. La transcripción, el análisis con IA y el armado se hacen en tu PC: los videos no se suben a ningún lado.

![Panel con los videos preparados](docs/capturas/videos.es.jpg)

## Qué hace

1. **Videos.** Arrastrás una o varias grabaciones. Whisper las transcribe y se separan los momentos en que cambia la pantalla.
2. **Revisar.** Una IA local propone los procesos con sus pasos y capturas. Los unís, ordenás y corregís.
3. **Tapar datos.** El OCR tapa IPs, correos y los nombres de tu lista. Mirás cada captura y tapás lo que falte.
4. **Descargar.** Genera el DOCX y el PDF, con índice y figuras numeradas. El DOCX se edita con LibreOffice, Google Docs o el programa que uses.

El panel está en español e inglés, claro y oscuro. Cada manual puede salir en cualquiera de los dos idiomas. La transcripción espera audio en español.

![Revisión de los pasos](docs/capturas/revisar.es.jpg)

## Cómo queda el manual

[![Dos páginas de un manual de ejemplo](docs/capturas/manual.es.jpg)](docs/ejemplo/manual.es.pdf)

[Ver el PDF completo](docs/ejemplo/manual.es.pdf). La aplicación y los datos del ejemplo son ficticios.

## Qué necesitás

- Windows
- [Python 3.12](https://www.python.org/downloads/)
- [LibreOffice](https://es.libreoffice.org/), para el PDF
- [Ollama](https://ollama.com/) con el modelo `qwen3.8:27b`, para que la IA arme el borrador. Sin él podés usar "Escribirlo yo".
- Se probó con una placa NVIDIA. Sin ella, Whisper usa el procesador y tarda bastante más.

## Instalación

```powershell
py -3.12 instalar.py
ollama pull qwen3.8:27b
```

`instalar.py` baja las bibliotecas y el modelo de Whisper (unos 3 GB). Después, el uso es local.

Para usarlo, doble clic en `Panel`, el acceso directo que queda en la carpeta. La guía está en "Cómo se usa".

Antes de empezar, tocá "Nombres para tapar" y agregá los equipos, personas y clientes que no tengan que aparecer. Esa lista queda solo en tu PC.

## Antes de compartir un manual

El OCR no reconoce todo. Leé el documento completo y mirá cada captura. No compartas la carpeta `trabajo` ni `patrones_sensibles.txt`: tienen datos reales, y por eso están en `.gitignore`. Los borradores se guardan en `%LOCALAPPDATA%\DocumentadorTecnico`.

## Desarrollo

El programa está hecho en Python; la pantalla es HTML, CSS y JavaScript, sin dependencias. La estructura, las pruebas y las reglas están en [docs/desarrollo.md](docs/desarrollo.md).

## Licencia

[MIT](LICENSE). Las bibliotecas que usa tienen las suyas; la de PyMuPDF es AGPL 3.0, a tener en cuenta si distribuís un producto que la incluya.

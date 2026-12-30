<p align="center">
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/capturas/portada.es.png">
  <img src="docs/capturas/portada.es.webp" alt="Grabás la pantalla. Sale el manual. Con IA local: tus videos no salen de tu PC.">
</picture>
</p>

<h1 align="center">Documentador técnico</h1>

<p align="center"><b>Español</b> · <a href="README.en.md">English</a></p>

<p align="center">
  <a href="https://github.com/FW-MechBoy/documentador-tecnico/actions/workflows/pruebas.yml"><img alt="Pruebas" src="https://github.com/FW-MechBoy/documentador-tecnico/actions/workflows/pruebas.yml/badge.svg"></a>
  <a href="https://www.python.org/downloads/"><img alt="Python 3.12" src="https://img.shields.io/badge/Python-3.12-2C6A9E"></a>
  <a href="#qué-necesitás"><img alt="Windows" src="https://img.shields.io/badge/Windows-1F4E79"></a>
  <a href="LICENSE"><img alt="Licencia MIT" src="https://img.shields.io/badge/Licencia-MIT-2E7D57"></a>
</p>

Alguien muestra un procedimiento en una videollamada, queda grabado y nadie vuelve a mirar la grabación. Este programa la convierte en un manual operativo en DOCX y PDF, con pasos, capturas y verificación. La transcripción, el análisis con IA y el armado se hacen en tu PC: los videos no se suben a ningún lado.

▶ **[Miralo funcionar en 4 minutos](https://youtu.be/mK6PvsRMNbM)** · [Canal de YouTube](https://www.youtube.com/@mechboycloud) · Si te sirvió, dejá una ⭐ así lo encuentra más gente.

## Cuatro pasos

<table>
<tr>
<td width="50%" valign="top"><img src="docs/capturas/paso1.es.webp" alt="Paso 1: Videos"><br>Arrastrás una o varias grabaciones. El programa transcribe el audio y separa los momentos en que cambia la pantalla.</td>
<td width="50%" valign="top"><img src="docs/capturas/paso2.es.webp" alt="Paso 2: Revisar"><br>Una IA local propone los procesos, con sus pasos y capturas. Los unís, ordenás y corregís.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/capturas/paso3.es.webp" alt="Paso 3: Tapar datos"><br>El programa tapa IPs, correos y los nombres de tu lista. Mirás cada captura y tapás lo que falte.</td>
<td width="50%" valign="top"><img src="docs/capturas/paso4.es.webp" alt="Paso 4: Descargar"><br>Sale el DOCX y el PDF, con índice y figuras numeradas. Le das la última leída.</td>
</tr>
</table>

## Miralo andar

![Recorrido por los cuatro pasos en el panel, hasta abrir el manual](docs/capturas/recorrido.es.gif)

## Los datos sensibles se tapan antes

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/capturas/tapado.es.png">
  <img src="docs/capturas/tapado.es.webp" alt="Primero el programa tapa el servidor, la dirección y el correo; después una persona tapa el nombre que falta">
</picture>

El OCR no reconoce todo. Por eso el manual no se genera hasta que marcás cada captura como mirada.

## Cómo queda el manual

[![Dos páginas de un manual de ejemplo](docs/capturas/manual.es.jpg)](docs/ejemplo/manual.es.pdf)

[Ver el PDF completo](docs/ejemplo/manual.es.pdf). El DOCX se edita con LibreOffice, Google Docs o el programa que uses. La aplicación y los datos de todas las imágenes son ficticios.

## Cómo funciona por dentro

```mermaid
flowchart LR
    V[Grabación] --> A[Audio] --> W[Whisper] --> F[Filtro de datos<br>en el texto]
    V --> M[Momentos en que<br>cambia la pantalla]
    F --> L[IA local]
    M -->|sin tapar| L
    L --> B[Borrador validado]
    B --> O[OCR tapa datos<br>en las capturas]
    O --> H[Una persona corrige<br>y mira cada captura]
    H --> D[DOCX y PDF]
```

- **La IA es local** porque una pantalla puede mostrar datos sensibles. Las imágenes le llegan sin tapar; la narración, filtrada.
- **La respuesta de la IA se valida**: si un paso cita una imagen que no existe, no se acepta.
- **La revisión de las capturas es obligatoria.** El filtro no reconoce nombres de personas que no estén en tu lista, direcciones IPv6 ni direcciones MAC.

## Una prueba completa

Con un video ficticio de 62 segundos y voz sintética, la IA propuso un procedimiento de 7 pasos con 4 capturas distintas. El OCR tapó equipos, direcciones IP y el correo, pero [dejó a la vista el nombre de una persona](docs/ejemplo/prueba-captura.png), que se tapó aparte. La revisión de las capturas se simuló con un script.

Se puede ver la [transcripción](docs/ejemplo/prueba-transcripcion.txt), la [respuesta de la IA sin corregir](docs/ejemplo/prueba-respuesta.json) y el [manual que salió](docs/ejemplo/prueba.es.pdf).

El programa ya se usó con más de seis documentos. El borrador depende de lo que se vea y se escuche en el video, así que leelo completo antes de compartirlo.

## A tu gusto

![El panel, mitad en modo claro y mitad en modo oscuro](docs/capturas/modos.es.webp)

Cada manual puede salir en español o en inglés, sin importar el idioma del panel. El audio puede estar en español o en inglés: el programa lo detecta solo.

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
- Unos 20 GB libres para los modelos: 17 GB de Qwen y 3 GB de Whisper.
- Se probó con una NVIDIA RTX 3090 de 24 GB. No se midió el mínimo necesario. Sin placa NVIDIA, Whisper usa el procesador y tarda bastante más.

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

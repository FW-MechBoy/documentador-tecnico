"""Transcribe un wav con faster-whisper (GPU si se puede, si no CPU).

Uso: python -m documentador.transcribir <audio.wav> <salida.txt>
"""

import os
import re
import site
import sys
import time
import wave
from collections import namedtuple
from pathlib import Path

# DLLs de CUDA instaladas por pip (nvidia-cublas-cu12 / nvidia-cudnn-cu12)
for sp in site.getsitepackages():
    for sub in ("nvidia/cublas/bin", "nvidia/cudnn/bin"):
        d = Path(sp) / sub
        if d.is_dir():
            os.add_dll_directory(str(d))
            os.environ["PATH"] = str(d) + os.pathsep + os.environ["PATH"]

import numpy as np  # noqa: E402
from faster_whisper import WhisperModel  # noqa: E402
from faster_whisper.vad import VadOptions, get_speech_timestamps  # noqa: E402

from documentador.comun import marca  # noqa: E402

MODELO = "large-v3"


def load_wav(path):
    # wav 16 kHz mono s16 (lo genera extraer.py); evita el decodificador de PyAV
    with wave.open(path, "rb") as w:
        data = w.readframes(w.getnframes())
    return np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0


# Texto de ejemplo bien puntuado: Whisper copia el estilo. Sin esto corta las frases y pone mayúsculas en cualquier lado.
ESTILO = (
    "Bueno, ahora vamos a revisar la configuración. ¿Vale? Entramos al menú, elegimos la opción y guardamos los cambios. "
    "Sí, perfecto. Después comprobamos que haya terminado bien."
)
ECO = {f.strip().lower() for f in re.split(r"(?<=[.?!])\s+", ESTILO) if len(f.split()) > 2}


P = namedtuple("P", "start end word")
VAD = {"threshold": 0.3, "min_silence_duration_ms": 500}


def palabras(segs, desde=0.0):
    return [P(w.start + desde, w.end + desde, w.word) for s in segs for w in s.words or []]


def detectar(model, samples):
    """Español o inglés, según los primeros minutos con voz."""
    voz = [samples[v["start"] : v["end"]] for v in get_speech_timestamps(samples, VadOptions(**VAD))]
    if not voz:
        return "es"
    junto, tramo = np.concatenate(voz)[: 150 * 16000], 30 * 16000
    ingles = [dict(model.detect_language(junto[i : i + tramo])[2])["en"] for i in range(0, len(junto), tramo)]
    # Medido: el español promedia menos de 0,05 y el inglés con mucho acento, 0,4. Por mayoría, ese acento pasa por español.
    return "en" if np.mean(ingles) > 0.25 else "es"


def completar(model, samples, pals, idioma):
    """Con el texto de ejemplo Whisper a veces saltea ventanas enteras: vuelve a pasar cada tramo con voz que quedó sin texto."""
    voz = [(v["start"] / 16000, v["end"] / 16000) for v in get_speech_timestamps(samples, VadOptions(**VAD))]
    cortes = [0.0] + [x for w in pals for x in (w.start, w.end)] + [len(samples) / 16000]
    extra, n = [], 0
    for a, b in zip(cortes[::2], cortes[1::2], strict=False):
        if b - a < 3 or sum(max(0, min(b, y) - max(a, x)) for x, y in voz) < 1.5:
            continue
        clip, mejor = samples[int(a * 16000) : int(b * 16000)], []
        for guia in (ESTILO, None) if idioma == "es" else (None,):
            segs, _ = model.transcribe(
                clip,
                language=idioma,
                vad_filter=True,
                vad_parameters=VAD,
                beam_size=5,
                condition_on_previous_text=False,
                initial_prompt=guia,
                word_timestamps=True,
            )
            r = palabras(segs, a)
            if "".join(w.word for w in r).strip().lower() in ECO:
                r = []
            if len(r) > len(mejor) * 1.25:  # sin guía solo si recupera bastante más
                mejor = r
        n += bool(mejor)
        extra += mejor
    print(f"{n} tramos recuperados ({len(extra)} palabras)", flush=True)
    return sorted(pals + extra, key=lambda w: w.start)


def oraciones(pals):
    """Una línea por oración, con su minuto. Las muy largas se cortan en una coma y las pausas también separan."""
    out, act = [], []

    def cerrar():
        t = "".join(w.word for w in act).strip()
        if t and t.lower() not in ECO:  # en los silencios a veces repite el texto de ejemplo
            out.append(f"[{marca(act[0].start)}-{marca(act[-1].end)}] {t}")
        act.clear()

    for w in pals:
        if act and w.start - act[-1].end > 2:
            cerrar()
        act.append(w)
        fin = w.word.rstrip()[-1:]
        if fin in ".?!…" or (fin == "," and w.end - act[0].start > 12):
            cerrar()
    if act:
        cerrar()
    return out


def run(samples, device, compute):
    model = WhisperModel(MODELO, device=device, compute_type=compute, local_files_only=True)
    idioma = detectar(model, samples)
    print("Audio en inglés." if idioma == "en" else "Audio en español.", flush=True)
    segs, info = model.transcribe(
        samples,
        language=idioma,
        vad_filter=True,
        vad_parameters=VAD,
        beam_size=5,
        condition_on_previous_text=False,
        hotwords=ESTILO if idioma == "es" else None,  # el inglés ya sale bien puntuado, y con un ejemplo inventa frases
        word_timestamps=True,
    )
    return oraciones(completar(model, samples, palabras(segs), idioma)), info


def transcribir(audio, salida):
    inicio, samples = time.time(), load_wav(audio)
    try:
        lineas, info = run(samples, "cuda", "float16")
        equipo = "la placa de video"
    except Exception as error:  # sin una placa compatible se usa el procesador
        print("Sin placa de video compatible:", error, file=sys.stderr)
        lineas, info = run(samples, "cpu", "int8")
        equipo = "el procesador"
    Path(salida).write_text("\n".join(lineas), encoding="utf-8")
    print(f"{len(lineas)} oraciones, {info.duration:.0f} s de audio, {time.time() - inicio:.0f} s con {equipo}")


if __name__ == "__main__":
    transcribir(sys.argv[1], sys.argv[2])

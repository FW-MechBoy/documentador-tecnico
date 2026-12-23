"""Saca de un video el audio (wav, 16 kHz, mono) y un cuadro cada dos segundos.

Uso: python -m documentador.extraer <video> <carpeta>
"""

import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg

INTERVALO = 2  # segundos entre cuadros: el cuadro N es el segundo (N - 1) * INTERVALO


def extraer(video, carpeta):
    cuadros = carpeta / "frames"
    cuadros.mkdir(parents=True, exist_ok=True)
    ffmpeg = [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(video)]
    subprocess.run([*ffmpeg, "-vn", "-ac", "1", "-ar", "16000", str(carpeta / "audio.wav")], check=True)
    subprocess.run([*ffmpeg, "-vf", f"fps=1/{INTERVALO}", "-q:v", "3", str(cuadros / "f_%05d.jpg")], check=True)
    return len(list(cuadros.glob("*.jpg")))


if __name__ == "__main__":
    print(extraer(Path(sys.argv[1]), Path(sys.argv[2])), "cuadros")

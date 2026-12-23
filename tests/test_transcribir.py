"""El idioma del audio, con un Whisper de mentira."""

import unittest
from unittest import mock

import numpy as np

from documentador import transcribir


class Idioma(unittest.TestCase):
    def detectar(self, *ingles, voz=True):
        """Un tramo de 30 s por cada probabilidad de inglés."""
        audio = np.zeros(max(1, len(ingles)) * 30 * 16000, dtype=np.float32)
        modelo = mock.Mock()
        modelo.detect_language.side_effect = [("", 0, [("es", 1 - p), ("en", p)]) for p in ingles]
        tramos = [{"start": 0, "end": len(audio)}] if voz else []
        with mock.patch.object(transcribir, "get_speech_timestamps", return_value=tramos):
            return transcribir.detectar(modelo, audio)

    def test_espanol_o_ingles(self):
        self.assertEqual(self.detectar(1, 1), "en")
        self.assertEqual(self.detectar(0.31, 0.53), "en")  # inglés con mucho acento
        self.assertEqual(self.detectar(0, 0.01, 0.02), "es")
        self.assertEqual(self.detectar(1, 0, 0, 0, 0), "es")  # solo el saludo en inglés

    def test_sin_voz(self):
        self.assertEqual(self.detectar(voz=False), "es")


if __name__ == "__main__":
    unittest.main()

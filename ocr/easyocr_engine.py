"""
OCR-Engine auf Basis von EasyOCR (CPU-Modus).

Fallback, falls sich paddlepaddle auf dem Intel-Mac nicht installieren
laesst. Der `easyocr`-Import erfolgt bewusst innerhalb von __init__,
siehe Kommentar in paddle_engine.py.
"""
import logging
from typing import Sequence

import numpy as np
from PIL import Image

from ocr.base import OCREngine

logger = logging.getLogger(__name__)


class EasyOCREngine(OCREngine):
    def __init__(self, langs: Sequence[str] = ("de", "en")):
        import easyocr

        # gpu=False: explizit CPU-only (PyTorch CPU-Build), keine CUDA-Abhaengigkeit.
        self._reader = easyocr.Reader(list(langs), gpu=False)
        logger.info("EasyOCR geladen (langs=%s, CPU)", langs)

    def extract_text(self, image: Image.Image) -> str:
        img_array = np.array(image.convert("RGB"))
        # detail=1 liefert Tupel (bbox, text, confidence) pro erkanntem Textblock.
        results = self._reader.readtext(img_array, detail=1)

        if not results:
            return ""

        lines = [text for (_bbox, text, _conf) in results]
        return "\n".join(lines)

"""
OCR-Engine auf Basis von PaddleOCR (CPU-Modus).

Hinweis: Der `paddleocr`-Import ist bewusst innerhalb von __init__
platziert (nicht auf Modulebene), damit dieses Modul ohne installiertes
paddleocr importiert werden kann - relevant, weil ocr/factory.py nur
das tatsaechlich per OCR_BACKEND ausgewaehlte Modul importiert.
"""
import logging

import numpy as np
from PIL import Image

from ocr.base import OCREngine

logger = logging.getLogger(__name__)


class PaddleOCREngine(OCREngine):
    def __init__(self, lang: str = "german"):
        from paddleocr import PaddleOCR

        # use_gpu=False: explizit CPU-only, keine CUDA-Abhaengigkeit.
        # show_log=False: reduziert das sehr geschwaetzige Paddle-Logging.
        self._ocr = PaddleOCR(lang=lang, use_gpu=False, show_log=False)
        logger.info("PaddleOCR geladen (lang=%s, CPU)", lang)

    def extract_text(self, image: Image.Image) -> str:
        img_array = np.array(image.convert("RGB"))
        result = self._ocr.ocr(img_array, cls=True)

        if not result or not result[0]:
            return ""

        # result[0] ist eine Liste von [box, (text, confidence)] pro Zeile.
        lines = [line[1][0] for line in result[0] if line and line[1]]
        return "\n".join(lines)

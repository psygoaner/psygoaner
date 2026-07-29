"""
Waehlt anhand von config.OCR_BACKEND die konkrete OCR-Engine aus.

Wichtig: Der Import der jeweiligen Bibliothek (paddleocr bzw. easyocr)
passiert erst hier zur Laufzeit, nicht auf Modulebene. Dadurch muss auf
dem Mac immer nur EINE der beiden Bibliotheken installiert sein - je
nachdem, welches OCR_BACKEND gewaehlt wurde.

Die Engine wird per lru_cache genau einmal instanziiert (Modelle laden
auf CPU mehrere Sekunden, das soll nicht bei jedem Request passieren).
"""
import logging
from functools import lru_cache

import config
from ocr.base import OCREngine

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_ocr_engine() -> OCREngine:
    backend = config.OCR_BACKEND.lower().strip()

    if backend == "paddle":
        from ocr.paddle_engine import PaddleOCREngine

        logger.info("Initialisiere PaddleOCR-Engine (CPU)...")
        return PaddleOCREngine(lang="german")

    if backend == "easyocr":
        from ocr.easyocr_engine import EasyOCREngine

        logger.info("Initialisiere EasyOCR-Engine (CPU)...")
        return EasyOCREngine(langs=("de", "en"))

    raise ValueError(
        f"Unbekanntes OCR_BACKEND={config.OCR_BACKEND!r}. Erlaubt sind 'paddle' oder 'easyocr'."
    )

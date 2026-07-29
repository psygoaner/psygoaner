"""
Gemeinsame Schnittstelle fuer austauschbare OCR-Engines.

Jede Engine (PaddleOCR, EasyOCR, ...) implementiert lediglich
`extract_text(image) -> str`. Der Rest der Anwendung kennt nur dieses
Interface und muss bei einem Engine-Wechsel nicht angepasst werden.
"""
from abc import ABC, abstractmethod

from PIL import Image


class OCREngine(ABC):
    @abstractmethod
    def extract_text(self, image: Image.Image) -> str:
        """Erkennt Text in einem einzelnen Bild (eine PDF-Seite oder ein Foto).

        Gibt reinen Text zurueck (Zeilen durch \\n getrennt). Kann bei
        leeren/unlesbaren Bildern einen leeren String liefern - das ist
        kein Fehlerfall, sondern wird vom Aufrufer geprueft.
        """
        raise NotImplementedError

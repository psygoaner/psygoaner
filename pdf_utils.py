"""
Konvertiert PDF-Bytes in eine Liste von PIL-Images (eines pro Seite),
damit mehrseitige PDFs Seite fuer Seite durch die OCR-Engine laufen
koennen.
"""
from typing import List

import fitz  # PyMuPDF
from PIL import Image

import config


def pdf_bytes_to_images(pdf_bytes: bytes, dpi: int = None) -> List[Image.Image]:
    dpi = dpi or config.PDF_RENDER_DPI
    zoom = dpi / 72.0
    matrix = fitz.Matrix(zoom, zoom)

    images: List[Image.Image] = []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        for page in doc:
            pix = page.get_pixmap(matrix=matrix, alpha=False)
            image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            images.append(image)
    return images

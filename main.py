"""
FastAPI-Backend fuer das lokale OCR- und Dokumentenerkennungssystem.

Ablauf pro Request:
  Upload -> (PDF: Seiten -> Bilder) -> OCR-Engine -> Rohtext
         -> Ollama-Feldextraktion -> strukturiertes JSON -> Frontend

Startet standardmaessig auf 0.0.0.0:PORT (siehe config.py), damit der
Server im WLAN unter http://<Mac-IP>:PORT erreichbar ist (z.B. vom Handy).
"""
import io
import logging
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image

import config
from llm_extraction import LLMExtractionError, OllamaUnavailableError, extract_fields
from ocr.factory import get_ocr_engine
from pdf_utils import pdf_bytes_to_images

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(title="Lokale OCR- und Dokumentenerkennung")

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

SUPPORTED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/jpg"}
SUPPORTED_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg")


@app.on_event("startup")
def _preload_ocr_engine() -> None:
    # Das Modell wird schon beim Start geladen (nicht erst beim ersten
    # Request), damit die erste Anfrage vom Handy nicht durch den
    # Modell-Ladevorgang zusaetzlich ausgebremst wird bzw. in ein Timeout laeuft.
    try:
        logger.info("Lade OCR-Engine '%s' vor...", config.OCR_BACKEND)
        get_ocr_engine()
        logger.info("OCR-Engine bereit.")
    except Exception:
        # Fehler nicht fatal machen: Der Server soll trotzdem starten,
        # damit das Frontend erreichbar bleibt und der Fehler beim
        # naechsten Request klar zurueckgemeldet werden kann.
        logger.exception(
            "OCR-Engine '%s' konnte beim Start nicht geladen werden. "
            "Details/Installationshinweise siehe README.md.",
            config.OCR_BACKEND,
        )


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/process")
async def process_document(file: UploadFile = File(...)):
    raw_bytes = await file.read()

    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Die hochgeladene Datei ist leer.")

    filename = (file.filename or "").lower()
    content_type = file.content_type or ""

    try:
        if content_type == "application/pdf" or filename.endswith(".pdf"):
            images = pdf_bytes_to_images(raw_bytes)
            if not images:
                raise HTTPException(status_code=422, detail="Das PDF enthaelt keine Seiten.")
        elif content_type in SUPPORTED_IMAGE_TYPES or filename.endswith(SUPPORTED_IMAGE_EXTENSIONS):
            images = [Image.open(io.BytesIO(raw_bytes)).convert("RGB")]
        else:
            raise HTTPException(
                status_code=415,
                detail=(
                    f"Nicht unterstuetzter Dateityp: {content_type or 'unbekannt'}. "
                    "Erlaubt sind PDF, JPG und PNG."
                ),
            )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Datei konnte nicht gelesen werden")
        raise HTTPException(status_code=400, detail=f"Datei konnte nicht gelesen werden: {exc}")

    try:
        ocr_engine = get_ocr_engine()
    except Exception as exc:
        logger.exception("OCR-Engine konnte nicht initialisiert werden")
        raise HTTPException(
            status_code=500,
            detail=f"OCR-Engine '{config.OCR_BACKEND}' konnte nicht geladen werden: {exc}",
        )

    page_texts = []
    for page_number, image in enumerate(images, start=1):
        try:
            text = ocr_engine.extract_text(image)
        except Exception as exc:
            logger.exception("OCR fehlgeschlagen auf Seite %d", page_number)
            raise HTTPException(
                status_code=500, detail=f"OCR fehlgeschlagen auf Seite {page_number}: {exc}"
            )
        page_texts.append(text.strip())

    raw_text = "\n\n".join(text for text in page_texts if text)

    if not raw_text.strip():
        raise HTTPException(
            status_code=422,
            detail=(
                "Es konnte kein Text im Dokument erkannt werden. "
                "Bitte Bildqualitaet/Aufloesung pruefen (z.B. hoehere PDF_RENDER_DPI)."
            ),
        )

    try:
        structured = extract_fields(raw_text)
    except OllamaUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except LLMExtractionError as exc:
        # Rohtext trotzdem zurueckgeben, damit der Nutzer nicht komplett
        # im Regen steht, wenn nur die Strukturierung fehlschlaegt.
        return {"raw_text": raw_text, "structured": None, "warning": str(exc)}

    return {"raw_text": raw_text, "structured": structured.model_dump()}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host=config.HOST, port=config.PORT, reload=False)

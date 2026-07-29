"""
Zentrale Konfiguration.

Alle Werte koennen per Umgebungsvariable ueberschrieben werden, ohne
den restlichen Code anzufassen (z.B. `export OCR_BACKEND=easyocr`).
Optional koennen die Variablen auch in einer .env-Datei im Projekt-
Root gesetzt werden (siehe .env.example).
"""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    # python-dotenv ist optional. Ohne .env-Datei einfach echte
    # Umgebungsvariablen bzw. die Defaults unten verwenden.
    pass


# --- Server ---
# 0.0.0.0 = im gesamten WLAN erreichbar (z.B. vom Handy unter http://<Mac-IP>:PORT)
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))

# --- OCR ---
# "paddle" oder "easyocr" - austauschbar, ohne den restlichen Code anzufassen.
# Siehe ocr/factory.py, das je nach Wert nur die jeweils benoetigte
# Bibliothek importiert.
OCR_BACKEND = os.getenv("OCR_BACKEND", "paddle")

# --- PDF-Rendering (PDF-Seite -> Bild vor dem OCR) ---
# Hoehere DPI = bessere Erkennung, aber deutlich langsamer auf CPU.
# 300 ist ein guter Kompromiss fuer Rechnungen/Angebote.
PDF_RENDER_DPI = int(os.getenv("PDF_RENDER_DPI", "300"))

# --- Ollama / lokales LLM ---
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "180"))
# Anzahl zusaetzlicher Versuche, falls das LLM kein valides JSON liefert.
LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "2"))

# Lokale OCR- und Dokumentenerkennung

Komplett offline laufendes System zur Erkennung und Strukturierung von
Rechnungen/Angeboten (PDF, JPG, PNG) auf einem Intel-Mac (CPU-only).
Aufruf per Handy im selben WLAN, kein Cloud-Dienst, keine externe API.

## Architektur-Überblick

```
Handy/Browser (WLAN)
        │  HTTP (multipart upload)
        ▼
FastAPI-Server (0.0.0.0:PORT)
        │
        ├─ 1. Datei-Typ-Erkennung (PDF vs. JPG/PNG)
        │
        ├─ 2. PDF? → PyMuPDF rendert jede Seite als Bild (konfigurierbare DPI)
        │
        ├─ 3. OCR-Engine (austauschbar über OCR_BACKEND)
        │        ocr_engine.extract_text(image) -> str
        │        ├─ PaddleOCREngine   (paddleocr, lang="german")
        │        └─ EasyOCREngine     (easyocr, lang=["de","en"])
        │
        ├─ 4. Rohtext aller Seiten → Ollama (lokales LLM)
        │        strenger System-Prompt → JSON-Modus → Retry/Reparatur
        │        bei kaputtem JSON
        │
        └─ 5. Strukturiertes JSON + Rohtext → Frontend
                (Übersicht: Felder, Positionstabelle, Rohtext aufklappbar)
```

Kernprinzip für die OCR-Austauschbarkeit: `ocr/base.py` definiert die
Schnittstelle `OCREngine.extract_text(image) -> str`. `ocr/factory.py`
liest `config.OCR_BACKEND` ("paddle" oder "easyocr") und importiert
**zur Laufzeit nur die tatsächlich benötigte Bibliothek** — der Rest
der Anwendung (main.py, llm_extraction.py, Frontend) kennt nur die
Schnittstelle und muss beim Wechsel nicht angefasst werden.

## Projektstruktur

```
psygoaner/
├── config.py                 # Zentrale Konfiguration (Port, OCR_BACKEND, Ollama, DPI, ...)
├── main.py                    # FastAPI-App, Upload-Endpoint, Fehlerbehandlung
├── models.py                  # Pydantic-Schema für extrahierte Felder + Zahlen-Normalisierung
├── pdf_utils.py                # PDF -> Liste von PIL-Images (PyMuPDF)
├── llm_extraction.py           # Ollama-Aufruf, System-Prompt, JSON-Parsing + Retry/Reparatur
├── ocr/
│   ├── base.py                 # Interface OCREngine.extract_text(image) -> str
│   ├── factory.py               # get_ocr_engine() -> wählt Backend anhand OCR_BACKEND
│   ├── paddle_engine.py          # Implementierung (a): PaddleOCR
│   └── easyocr_engine.py         # Implementierung (b): EasyOCR (Fallback)
├── static/
│   ├── index.html               # Upload-UI (Drag & Drop + Datei-Button)
│   ├── style.css                 # Mobil-taugliches, responsives Layout
│   └── app.js                    # Upload, Ladeindikator, Ergebnis-Darstellung
├── requirements-common.txt      # FastAPI, PyMuPDF, Pillow, requests, ...
├── requirements-paddle.txt       # + paddlepaddle, paddleocr
├── requirements-easyocr.txt      # + torch (CPU), easyocr
└── .env.example                  # Beispiel für optionale .env-Datei
```

## Installation

Getestet für Python 3.10/3.11 auf macOS (Intel). Für beide Varianten
zunächst ein frisches venv anlegen:

```bash
cd psygoaner
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
```

### Variante (a): PaddleOCR (primär)

```bash
pip install -r requirements-paddle.txt
```

**Typische Fehlerquellen auf Intel-macOS:**

- **`paddlepaddle`-Wheel nicht gefunden / Installation bricht ab**:
  PaddlePaddle liefert nicht für jede Python-Version/Architektur-Kombi
  ein macOS-x86_64-Wheel. Falls `pip install paddlepaddle==2.6.1`
  fehlschlägt, `pip install paddlepaddle` (ohne Pin) probieren oder auf
  Python 3.10/3.11 wechseln (bessere Wheel-Abdeckung als 3.12+).
- **`OSError: libomp.dylib not found` o.ä. beim Import**: OpenMP-Runtime
  fehlt. Fix: `brew install libomp`.
- **Sehr langer/abbrechender Build**: kein Fortschritt beim Kompilieren
  deutet meist auf eine fehlende Wheel-Variante hin (s.o.) statt auf ein
  Zeitproblem — Build aus Source auf Intel-Mac ist nicht vorgesehen.
- **`show_log`/`use_gpu`-Parameter unbekannt / andere Fehlermeldung beim
  `PaddleOCR(...)`-Aufruf**: Die PaddleOCR-API hat sich zwischen
  Major-Versionen mehrfach geändert. `ocr/paddle_engine.py` ist gegen
  `paddleocr==2.7.3` geschrieben (siehe `requirements-paddle.txt`) — bei
  einer anderen installierten Version ggf. `PaddleOCR(...)`-Parameter
  in `ocr/paddle_engine.py` an die installierte API-Version anpassen.
- Falls nach mehreren Versuchen weiterhin nichts funktioniert: einfach
  `OCR_BACKEND=easyocr` setzen (siehe unten) — die restliche Anwendung
  bleibt unverändert.

### Variante (b): EasyOCR (Fallback)

```bash
pip install -r requirements-easyocr.txt
```

**Typische Fehlerquellen auf Intel-macOS:**

- **`torch`-Installation sehr groß/langsam**: normal, das CPU-Wheel für
  macOS ist mehrere hundert MB groß. Anders als unter Linux/Windows ist
  auf macOS **kein** `--index-url https://download.pytorch.org/whl/cpu`
  nötig — es gibt für macOS ohnehin keine CUDA-Wheels, `pip install
  torch` liefert dort bereits einen reinen CPU-Build.
  Falls dennoch ein falsches/kaputtes Wheel gezogen wird, explizit:
  `pip install torch==2.2.2 torchvision==0.17.2 --index-url https://download.pytorch.org/whl/cpu`.
- **Erster Aufruf sehr langsam / lädt Dateien nach**: EasyOCR lädt beim
  ersten Start die Erkennungsmodelle für `de`/`en` nach `~/.EasyOCR/`
  herunter (~100 MB) — danach schnellere Starts. Das passiert offline
  nur beim allerersten Mal; für ein wirklich komplett air-gapped Setup
  vorher einmal mit Internet starten, damit die Modelle lokal gecacht sind.
- **`ImportError` bzgl. `Pillow`/`numpy`-Version**: EasyOCR ist bei
  manchen Versionen empfindlich gegenüber sehr neuen `numpy`/`Pillow`-
  Releases — die Pins in `requirements-common.txt` (`numpy<2.0`) sind
  bewusst konservativ gewählt.

### Backend umschalten

In `.env` (kopiert von `.env.example`) oder als Umgebungsvariable:

```bash
export OCR_BACKEND=paddle    # oder: easyocr
```

Kein weiterer Code muss angepasst werden — `ocr/factory.py` importiert
je nach Wert nur die passende Bibliothek.

### Ollama installieren und Modell laden

```bash
brew install ollama
ollama serve &          # falls nicht schon als Dienst/App aktiv
ollama pull qwen2.5:3b   # empfohlenes Standardmodell, siehe Begründung unten
```

**Modellwahl-Begründung — `qwen2.5:3b` vs. `llama3.2:3b`:**
Für deutschsprachige Rechnungen/Angebote ist `qwen2.5:3b` die bessere
Wahl: Die Qwen2.5-Serie wurde explizit multilingual (inkl. Deutsch)
trainiert und liefert bei strukturierter Extraktion/JSON-Ausgabe in
dieser Größenklasse konsistent zuverlässigere Ergebnisse als
`llama3.2:3b`, dessen Optimierung stärker auf Englisch ausgerichtet
ist. Bei 3B Parametern ist beide Modelle auf einem Intel-i5 (CPU-only)
noch in vertretbarer Zeit (Sekunden bis niedrige zweistellige
Sekundenzahl pro Dokument) nutzbar. `llama3.2:3b` bleibt als
Alternative sinnvoll, falls `qwen2.5:3b` auf einem konkreten Dokument
schwächelt — einfach `OLLAMA_MODEL=llama3.2:3b` setzen und erneut
`ollama pull llama3.2:3b` ausführen.

## Starten

```bash
source .venv/bin/activate
python main.py
```

Der Server bindet auf `0.0.0.0:8000` (Port über `PORT`-Env-Var bzw. in
`.env` änderbar). Im Terminal erscheint u.a. eine Zeile wie
`Uvicorn running on http://0.0.0.0:8000`.

### IP des Macs im WLAN finden

```bash
ipconfig getifaddr en0
```

(Bei WLAN über einen anderen Adapter ggf. `en1` statt `en0` probieren,
oder `ifconfig | grep "inet "` für alle Interfaces.)

Auf dem Handy im selben WLAN dann `http://<diese-IP>:8000` im Browser
öffnen (z.B. `http://192.168.1.42:8000`).

> Hinweis: Manche macOS-Firewalls blockieren eingehende Verbindungen
> für neue Prozesse. Falls der Zugriff vom Handy nicht klappt, unter
> **Systemeinstellungen → Netzwerk → Firewall** prüfen, ob Python/der
> Server erlaubt ist.

## Fehlerbehandlung

Das Frontend zeigt für alle folgenden Fälle eine klare Meldung statt
eines stillen Fehlschlags:

- nicht unterstützter Dateityp (HTTP 415)
- leere/unlesbare Datei (HTTP 400)
- kein Text im Dokument erkannt (HTTP 422)
- OCR-Engine konnte nicht geladen werden, z.B. fehlende Bibliothek (HTTP 500)
- Ollama nicht erreichbar oder Modell nicht installiert (HTTP 503)
- Ollama liefert auch nach Reparatur-Versuchen kein valides JSON: Rohtext
  wird trotzdem angezeigt, zusätzlich eine Warnung (kein Absturz)

## Performance auf Intel-i5 (CPU-only) & Tuning

Grobe Richtwerte für eine einseitige Rechnung (A4, Text + etwas Tabelle),
Referenz i5 mit 4 Kernen — die tatsächliche Zeit hängt stark vom
konkreten Modell/Auslastung ab:

| Schritt | ungefähre Dauer |
|---|---|
| PDF → Bild (300 DPI) | < 1 s pro Seite |
| PaddleOCR | ca. 2–5 s pro Seite |
| EasyOCR | ca. 5–12 s pro Seite (auf CPU spürbar langsamer als PaddleOCR) |
| Ollama `qwen2.5:3b` Extraktion | ca. 5–20 s |

**PaddleOCR ist auf reiner CPU in der Regel spürbar schneller als
EasyOCR** (kleineres Detection/Recognition-Netz, für CPU-Inferenz
optimierter). EasyOCR (PyTorch-basiert) ist als Fallback gedacht,
wenn PaddlePaddle sich nicht installieren lässt — nicht als
Performance-Alternative.

Stellschrauben, falls es zu langsam ist:

1. **`PDF_RENDER_DPI` senken** (z.B. 300 → 200): reduziert Bildgröße und
   damit OCR-Zeit spürbar, auf Kosten der Erkennungsgenauigkeit bei
   kleiner Schrift/feinen Tabellen.
2. **Kleineres/kürzeres LLM-Modell**: `qwen2.5:3b` bzw. `llama3.2:3b`
   sind bereits die kleinsten sinnvollen Varianten für diese Aufgabe;
   ein noch kleineres Modell (z.B. 1B-Klasse) spart Zeit, liefert aber
   spürbar unzuverlässigere Feldextraktion.
3. **Bildvorverarbeitung vermeiden**: keine unnötig hochauflösenden
   Fotos hochladen (z.B. 12-MP-Handyfotos vor Upload nicht zusätzlich
   verlustfrei behalten) — die OCR-Zeit skaliert mit der Pixelzahl.
4. **`LLM_MAX_RETRIES` niedrig halten** (Default 2): jeder
   Reparaturversuch kostet einen vollen zusätzlichen Ollama-Aufruf.
5. Bei mehrseitigen PDFs: Seiten werden aktuell sequenziell verarbeitet;
   das ist auf einer CPU mit begrenzten Kernen in der Regel ohnehin die
   sinnvollere Wahl gegenüber Parallelisierung (Kontention).

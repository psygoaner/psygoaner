"""
Ruft das lokale Ollama-LLM auf, um aus OCR-Rohtext strukturierte
Rechnungs-/Angebotsdaten als JSON zu extrahieren.

Ablauf:
1. Aufruf mit format="json" (Ollama-JSON-Modus) + strengem System-Prompt.
2. json.loads() + Pydantic-Validierung.
3. Schlaegt das fehl, wird bis zu LLM_MAX_RETRIES mal ein Reparatur-
   Prompt geschickt, der dem Modell die vorige (kaputte) Antwort und
   den Fehler zeigt und um eine korrigierte Fassung bittet.
4. Bleibt es kaputt, wird LLMExtractionError geworfen (Rohtext bleibt
   trotzdem fuers Frontend verfuegbar - siehe main.py).

Ist Ollama gar nicht erreichbar, wird stattdessen OllamaUnavailableError
geworfen, damit main.py dafuer eine eigene, klare Fehlermeldung (503)
zeigen kann.
"""
import json
import logging
import re

import requests

import config
from models import ExtractedDocument

logger = logging.getLogger(__name__)


class OllamaUnavailableError(Exception):
    pass


class LLMExtractionError(Exception):
    pass


SYSTEM_PROMPT = """Du bist ein System zur Extraktion strukturierter Daten aus deutschen Rechnungen und Angeboten.
Du bekommst den per OCR erkannten Rohtext eines Dokuments. Extrahiere die folgenden Felder und antworte
AUSSCHLIESSLICH mit einem einzigen validen JSON-Objekt - kein Markdown, keine Code-Fences (```), kein
Vorspann, kein Nachwort, keine Kommentare, kein zusaetzlicher Text.

Exaktes Schema (genau diese Keys verwenden):
{
  "absender": string,
  "empfaenger": string,
  "nummer": string,
  "datum": string,
  "positionen": [ { "bezeichnung": string, "menge": number|null, "einzelpreis": number|null } ],
  "nettobetrag": number|null,
  "mwst": number|null,
  "gesamtbetrag": number|null,
  "iban": string|null
}

Regeln:
- Zahlen IMMER als reine JSON-Zahlen mit Punkt als Dezimaltrennzeichen liefern (z.B. 1234.56),
  NIEMALS im deutschen Format (z.B. nicht "1.234,56" und nicht als String). Rechne deutsche
  Zahlenformate entsprechend um.
- "datum" moeglichst im Format TT.MM.JJJJ, so wie im Text vorhanden.
- Wenn ein Feld im Text nicht vorkommt: "" bei Text, null bei Zahlen, [] bei Listen.
- Erfinde keine Werte, die nicht im Text stehen.
- Antworte NUR mit dem JSON-Objekt, sonst nichts."""


def _call_ollama(prompt: str) -> str:
    url = f"{config.OLLAMA_URL}/api/generate"
    payload = {
        "model": config.OLLAMA_MODEL,
        "system": SYSTEM_PROMPT,
        "prompt": prompt,
        "format": "json",
        "stream": False,
        "options": {"temperature": 0},
    }

    try:
        response = requests.post(url, json=payload, timeout=config.OLLAMA_TIMEOUT)
        response.raise_for_status()
    except requests.exceptions.ConnectionError as exc:
        raise OllamaUnavailableError(
            f"Verbindung zu Ollama unter {config.OLLAMA_URL} fehlgeschlagen. "
            "Laeuft 'ollama serve' bzw. die Ollama-App?"
        ) from exc
    except requests.exceptions.Timeout as exc:
        raise OllamaUnavailableError(
            f"Ollama hat innerhalb von {config.OLLAMA_TIMEOUT}s nicht geantwortet "
            f"(Modell '{config.OLLAMA_MODEL}' evtl. noch nicht geladen oder zu langsam)."
        ) from exc
    except requests.exceptions.HTTPError as exc:
        raise OllamaUnavailableError(
            f"Ollama-Fehler ({exc}). Ist das Modell '{config.OLLAMA_MODEL}' per "
            f"'ollama pull {config.OLLAMA_MODEL}' installiert?"
        ) from exc

    data = response.json()
    return data.get("response", "")


def _strip_markdown_fences(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _extract_json_object(text: str) -> str:
    text = _strip_markdown_fences(text)
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


def extract_fields(raw_text: str) -> ExtractedDocument:
    prompt = f"OCR-Text des Dokuments:\n\n{raw_text}\n\nExtrahiere die Felder gemaess Schema."

    last_error = None
    last_output = ""

    for attempt in range(config.LLM_MAX_RETRIES + 1):
        if attempt == 0:
            output = _call_ollama(prompt)
        else:
            repair_prompt = (
                "Deine vorherige Antwort war KEIN valides JSON gemaess Schema:\n\n"
                f"{last_output}\n\n"
                f"Fehler: {last_error}\n\n"
                "Antworte jetzt erneut AUSSCHLIESSLICH mit einem korrekten JSON-Objekt gemaess "
                "Schema - ohne Markdown, ohne Code-Fences, ohne zusaetzlichen Text."
            )
            logger.info("LLM-Reparaturversuch %d/%d", attempt, config.LLM_MAX_RETRIES)
            output = _call_ollama(repair_prompt)

        last_output = output
        candidate = _extract_json_object(output)

        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError as exc:
            last_error = f"JSON-Parsing fehlgeschlagen: {exc}"
            logger.warning("LLM-Ausgabe kein valides JSON (Versuch %d): %s", attempt + 1, last_error)
            continue

        try:
            return ExtractedDocument.model_validate(parsed)
        except Exception as exc:
            last_error = f"Schema-Validierung fehlgeschlagen: {exc}"
            logger.warning("LLM-JSON entspricht nicht dem Schema (Versuch %d): %s", attempt + 1, last_error)
            continue

    raise LLMExtractionError(
        f"Nach {config.LLM_MAX_RETRIES + 1} Versuchen kein valides JSON vom LLM erhalten. "
        f"Letzter Fehler: {last_error}"
    )

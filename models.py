"""
Pydantic-Schema fuer die vom LLM extrahierten Rechnungs-/Angebotsdaten.

Die Validatoren normalisieren deutsche Zahlenformate (z.B. "1.234,56"
oder "1234,56 EUR") zu float, falls das LLM trotz Prompt-Anweisung
doch kein reines Zahlenformat liefert. Das ist eine zweite
Sicherheitsebene zusaetzlich zum Prompt - keine der beiden Ebenen
alleine ist zuverlaessig genug.
"""
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


def normalize_german_number(value):
    if value is None or isinstance(value, (int, float)):
        return value

    s = str(value).strip()
    if not s:
        return None

    s = s.replace("€", "").replace("EUR", "").strip()

    if "," in s and "." in s:
        # deutsches Format: Punkt = Tausendertrennzeichen, Komma = Dezimal
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")

    try:
        return float(s)
    except ValueError:
        return None


class LineItem(BaseModel):
    bezeichnung: str = ""
    menge: Optional[float] = None
    einzelpreis: Optional[float] = None

    @field_validator("menge", "einzelpreis", mode="before")
    @classmethod
    def _parse_number(cls, v):
        return normalize_german_number(v)


class ExtractedDocument(BaseModel):
    absender: str = ""
    empfaenger: str = ""
    nummer: str = ""
    datum: str = ""
    positionen: List[LineItem] = Field(default_factory=list)
    nettobetrag: Optional[float] = None
    mwst: Optional[float] = None
    gesamtbetrag: Optional[float] = None
    iban: Optional[str] = None

    @field_validator("nettobetrag", "mwst", "gesamtbetrag", mode="before")
    @classmethod
    def _parse_amount(cls, v):
        return normalize_german_number(v)

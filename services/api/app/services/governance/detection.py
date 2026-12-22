"""Local NLP and bounded Indian recognizers. Never return matched text."""

import re

import spacy
from presidio_analyzer import EntityRecognizer, RecognizerResult

from app.schemas.governance import Span as Detection

from .policy import Sensitivity, classify

PAN = r"[A-Z]{5}\d{4}[A-Z]"
GSTIN = rf"\d{{2}}{PAN}[A-Z0-9]Z[A-Z0-9]"
RULES = {
    "GSTIN": rf"\b{GSTIN}\b",
    "PAN": rf"(?<![A-Z]){PAN}(?![A-Z])",
    "AADHAAR": r"(?<!\d)(?:[2-9]\d{3}|X{4})[ -]?(?:\d{4}|X{4})[ -]?\d{4}(?!\d)",
    "IFSC": r"\b[A-Z]{4}0[A-Z0-9]{6}\b",
    "EMAIL": r"(?<![\w.+-])[\w.+-]{1,64}\s{0,3}@\s{0,3}[\w.-]{1,128}\.[A-Z]{2,24}\b",
    "PHONE": r"(?<!\d)(?:\+?91[ -]?)?[6-9](?:[ -]?\d){9}(?!\d)",
    "ACCOUNT": r"\b(?:bank account|account|a/c|acct)(?: number| no\.?)?[ :#-]{1,8}([0-9X][0-9X -]{4,22}\d)\b",
    "PERSON": r"\b(?:customer name|employee|person|name|proprietor)[ :\-]{1,8}([^\n|,;]{2,90})",
    "RESIDENTIAL_ADDRESS": r"\b(?:residential|home|permanent) address[ :\-]{1,8}([^\n|]{3,240})",
    "PERSONAL_FINANCE": r"\b(?:salary|personal income|personal loan)[ :\-]{1,8}([^\n|]{1,64})",
    "UPI": r"\b[\w.-]{2,64}@(?:upi|ybl|okaxis|oksbi|paytm|ibl|axl)\b",
    "ID_FRAGMENT": r"\b(?:aadhaar|aadhar|pan|gstin)[ :#\-]{1,8}([A-Z0-9X*-][A-Z0-9X* -]{2,22})",
}


class IndianEvidenceRecognizer(EntityRecognizer):
    def __init__(self) -> None:
        super().__init__(supported_entities=list(RULES), name="IndianEvidenceRecognizer")

    def load(self) -> None:
        self.patterns = {
            name: re.compile(pattern, re.IGNORECASE) for name, pattern in RULES.items()
        }

    def analyze(
        self, text: str, entities: list[str], nlp_artifacts: object = None
    ) -> list[RecognizerResult]:
        hits = []
        for name in entities:
            for match in self.patterns[name].finditer(text):
                start, end = match.span(1 if match.lastindex else 0)
                # Required internal score is a sentinel, never used for ranking or published.
                if name == "PERSON" and re.search(
                    r"(?i)\b(?:business|company|trading)\s+$",
                    text[max(0, match.start() - 24) : match.start()],
                ):
                    continue
                hits.append(RecognizerResult(name, start, end, 0.0))
        return hits


class Detector:
    def __init__(self) -> None:
        self.rules = IndianEvidenceRecognizer()
        self.nlp = spacy.load(
            "en_core_web_sm", exclude=["parser", "lemmatizer", "tagger", "attribute_ruler"]
        )

    def detect(self, text: str) -> list[Detection]:
        # Offsets always refer to the incoming Unicode string, before cleanup.
        if len(text) > 100000:
            raise ValueError("Page exceeds privacy limit")
        spans = {
            (r.start, r.end, r.entity_type): "IndianEvidenceRecognizer"
            for r in self.rules.analyze(text, list(RULES))
        }
        for ent in self.nlp(text).ents:
            if ent.label_ == "PERSON":
                if ent.text.upper() in RULES and text[ent.end_char :].lstrip().startswith(":"):
                    continue
                if any(
                    (ent.start_char, ent.end_char, kind) in spans
                    for kind in (
                        "PAN",
                        "GSTIN",
                        "AADHAAR",
                        "ACCOUNT",
                        "PHONE",
                        "IFSC",
                        "EMAIL",
                        "UPI",
                    )
                ):
                    continue
                spans.setdefault((ent.start_char, ent.end_char, "PERSON"), "en_core_web_sm")
        if len(spans) > 2000:
            raise ValueError("Detection limit")
        output = []
        covered = 0
        for (start, end, kind), method in sorted(
            spans.items(), key=lambda pair: (pair[0][0], -pair[0][1], pair[0][2] == "ID_FRAGMENT")
        ):
            if kind == "AADHAAR" and (start, end, "ACCOUNT") in spans:
                continue
            if kind == "PHONE" and (start, end, "ACCOUNT") in spans:
                continue
            if kind == "ID_FRAGMENT" and end <= covered:
                continue
            context = text[max(0, start - 64) : start].split("\n")[-1]
            sensitivity = classify(kind, context)
            if kind == "GSTIN" and text[start + 5 : start + 6].upper() == "P":
                sensitivity = Sensitivity.PERSONAL
            if kind == "PAN" and text[start + 3 : start + 4].upper() == "P":
                sensitivity = Sensitivity.PERSONAL
            overlap = start < covered
            uncertain = sensitivity == Sensitivity.UNCERTAIN or kind == "ID_FRAGMENT"
            output.append(
                Detection.model_validate(
                    {
                        "entity": kind,
                        "start": start,
                        "end": end,
                        "recognizer": method,
                        "sensitivity": sensitivity,
                        "status": "overlap"
                        if overlap
                        else "ambiguous"
                        if uncertain
                        else "detected",
                        "finding": "overlapping_span"
                        if overlap
                        else "partial_identifier"
                        if kind == "ID_FRAGMENT"
                        else "context_required"
                        if uncertain
                        else "model_prediction"
                        if method == "en_core_web_sm"
                        else "format_only",
                    }
                )
            )
            covered = max(covered, end)
        return output

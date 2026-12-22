"""Run from services/api with the API interpreter. Only generated fixtures are accepted."""

import json
import re
import statistics
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services/api"))
FIXTURES = ROOT / "services/api/tests/fixtures/document_intelligence"
sys.path.insert(0, str(FIXTURES))
from generate import generate

from app.config import Settings
from app.integrations.document_engines.contracts import ProcessingFailure
from app.integrations.document_engines.document_converter import DocumentConverter
from app.services.document_intelligence.extraction import extract_document
from app.services.file_validation import MIME


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def run() -> None:
    converter = DocumentConverter(Settings(_env_file=None))
    truth = json.loads((FIXTURES / "ground_truth.json").read_text())
    source = json.loads((FIXTURES / "source.json").read_text())
    report = []
    with TemporaryDirectory() as tmp:
        generate(Path(tmp))
        for name, expected in truth.items():
            file = Path(tmp) / name
            started = time.perf_counter()
            result = {
                "name": name,
                "failure": None,
                "pages": 0,
                "anchors": 0,
                "rows": 0,
                "matched": 0,
                "characters": 0,
                "ocr": [],
            }
            try:
                parsed = converter.convert(name, MIME[file.suffix[1:]], file.read_bytes())
                pages = parsed.pages
                result["seconds"] = round(time.perf_counter() - started, 3)
                published = extract_document(parsed)
                classification = published.result.classification
                result["classification"] = classification.category or classification.decision
                result["status"] = published.status
                actual = {
                    field.fact_type: field.normalized_value
                    for field in published.fields
                    if field.row_index is None
                }
                result["verified_values"] = sum(
                    actual.get(k) == v for k, v in expected["values"].items()
                )
            except ProcessingFailure as exc:
                result["failure"] = exc.code
                pages = []
                result["seconds"] = round(time.perf_counter() - started, 3)
            result["pages"] = len(pages)
            result["methods"] = [page.method for page in pages]
            for i, lines in enumerate(source[name]):
                text = clean(" ".join(lines))
                blocks = pages[i].blocks if i < len(pages) else []
                found = clean(" ".join(b.text for b in blocks))
                alignment = SequenceMatcher(None, text, found, autojunk=False)
                result["characters"] += len(text)
                result["matched"] += sum(m.size for m in alignment.get_matching_blocks())
                if i + 1 in expected["ocr_pages"]:
                    result["ocr"].append(round(alignment.ratio(), 4))
                result["anchors"] += sum(
                    1
                    for number, anchor in expected["anchors"]
                    if number == i + 1
                    and any(clean(anchor) in clean(b.text) and b.box for b in blocks)
                )
                result["rows"] += sum(
                    1 for row in expected["rows"] if any(b.cells == row for b in blocks)
                )
            report.append(result)
            print(name, result["seconds"], result["failure"], flush=True)
    elapsed = sorted(r["seconds"] for r in report)
    summary = {
        "documents": len(report),
        "classification_matches": sum(
            r.get("classification") == truth[r["name"]]["category"] for r in report
        ),
        "matching_values": sum(r.get("verified_values", 0) for r in report),
        "annotated_values": sum(len(d["values"]) for d in truth.values()),
        "failures": [r["name"] for r in report if r["failure"]],
        "character_recall": sum(r["matched"] for r in report)
        / sum(r["characters"] for r in report),
        "ocr_similarity": statistics.mean(s for r in report for s in r["ocr"]),
        "correct_page_counts": sum(r["pages"] == truth[r["name"]]["pages"] for r in report),
        "located": sum(r["anchors"] for r in report),
        "anchors": sum(len(d["anchors"]) for d in truth.values()),
        "exact_rows": sum(r["rows"] for r in report),
        "rows": sum(len(d["rows"]) for d in truth.values()),
        "median_seconds": statistics.median(elapsed),
        "p95_seconds": elapsed[int(len(elapsed) * 0.95)],
    }
    print(summary)
    (FIXTURES / "evaluation.json").write_text(
        json.dumps({"summary": summary, "results": report}, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    run()

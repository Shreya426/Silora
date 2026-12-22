"""Local synthetic conversion benchmark. No network, credentials or persisted evidence."""

import statistics
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config import Settings

Settings.model_config["env_file"] = None
from fixtures.document_intelligence.generate import generate

from app.integrations.document_engines.document_converter import DocumentConverter
from app.services.document_intelligence.extraction import extract_document
from app.services.file_validation import MIME

with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    generate(root)
    converter = DocumentConverter(Settings(processing_concurrency=2))

    def measure(path: Path) -> float:
        data = path.read_bytes()
        start = time.perf_counter()
        parsed = converter.convert(path.name, MIME[path.suffix[1:]], data)
        converted = time.perf_counter()
        result = extract_document(parsed)
        elapsed = time.perf_counter() - converted
        print(
            path.name,
            result.status,
            "conversion_s",
            round(converted - start, 3),
            "ocr_s",
            round(sum(p.ocr_seconds or 0 for p in parsed.pages), 3),
            "extract_ms",
            round(elapsed * 1000, 3),
            flush=True,
        )
        return converted - start

    durations = sorted(measure(p) for p in sorted(root.iterdir()))
    print("median", statistics.median(durations), "nearest_rank_p95", durations[-1])
    start = time.perf_counter()
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(measure, [root / "invoice.pdf", root / "scan.pdf"]))
    print("pair_wall", time.perf_counter() - start)

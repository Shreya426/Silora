"""Run with python -I. The working directory contains a generated input name only."""

import csv
import json
import subprocess
import sys
import time
from importlib.metadata import version
from pathlib import Path
from typing import Any

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tesseract_adapter import OcrError, recognize  # type: ignore[import-not-found]


def structure(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for block in lines:
        text = block["text"]
        if "|" in text:
            block["cells"] = [part.strip() for part in text.split("|")]
        if (
            rows
            and "box" in block
            and "box" in rows[-1]
            and abs(rows[-1]["box"][1] - block["box"][1]) < 0.004
        ):
            last = rows[-1]
            last.setdefault("cells", [last["text"]]).append(text)
            last["text"] += " | " + text
            last["box"][2] = max(last["box"][2], block["box"][2])
            last["box"][3] = max(last["box"][3], block["box"][3])
        else:
            rows.append(block)
    return rows


def convert(options: dict[str, Any]) -> dict[str, Any]:
    path = Path("input." + options["extension"])
    limit = options["max_pixels"]
    pages = []
    if path.suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as stream:
            lines = []
            for index, row in enumerate(csv.reader(stream, strict=True), 1):
                if index > 10000 or len(row) > 100:
                    raise OverflowError
                if row:
                    lines.append({"text": " | ".join(row), "cells": row, "source_row": index})
        return {
            "pages": [{"method": "csv", "engine_version": sys.version.split()[0], "blocks": lines}]
        }
    if path.suffix == ".pdf":
        from docling_adapter import native_pages  # type: ignore[import-not-found]

        inputs = native_pages(path, options["max_pages"], limit)
    else:
        with Image.open(path, formats=["PNG", "JPEG"]) as original:
            if original.width * original.height > limit:
                raise OverflowError
            inputs = [([], original.convert("RGB"))]
    ocr_version = None
    for blocks, image in inputs:
        if image is not None:
            started = time.perf_counter()
            blocks = recognize(image, options["executable"], options["languages"])
            elapsed = time.perf_counter() - started
            if not ocr_version:
                ocr_version = subprocess.check_output(
                    [options["executable"], "--version"], timeout=5, text=True
                ).splitlines()[0][:100]
        pages.append(
            {
                "method": "tesseract" if image is not None else "docling_parse",
                "blocks": structure(blocks),
                "ocr_seconds": elapsed if image is not None else None,
                "engine_version": ocr_version if image is not None else version("docling-parse"),
            }
        )
    return {"pages": pages}


if __name__ == "__main__":
    try:
        options = json.load(sys.stdin)
        encoded = json.dumps(convert(options), ensure_ascii=False).encode()
        if len(encoded) > options["output_budget"]:
            raise OverflowError
        Path("result.json").write_bytes(encoded)
    except OcrError as exc:
        sys.exit(
            {"ocr_unavailable": 21, "ocr_failure": 22, "ocr_no_text": 23, "ocr_language": 24}.get(
                str(exc), 22
            )
        )
    except (OverflowError, Image.DecompressionBombError):
        sys.exit(25)
    except ImportError:
        sys.exit(26)
    except (OSError, ValueError, RuntimeError, csv.Error):
        sys.exit(27)

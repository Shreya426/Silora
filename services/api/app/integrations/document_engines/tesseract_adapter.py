"""Native OCR for image pages only. No filenames or user options reach the CLI."""

import csv
import io
import subprocess
from itertools import groupby
from typing import Any

from PIL import Image


class OcrError(Exception):
    pass


def recognize(image: Image.Image, executable: str, languages: str) -> list[dict[str, Any]]:
    best_score = -1.0
    best: list[dict[str, Any]] = []
    for angle in (0, 90, 270, 180):
        candidate = image.rotate(angle, expand=True) if angle else image
        buffer = io.BytesIO()
        candidate.save(buffer, format="PNG")
        try:
            proc = subprocess.run(
                [executable, "stdin", "stdout", "-l", languages, "--psm", "6", "tsv"],
                input=buffer.getvalue(),
                capture_output=True,
                timeout=30,
                check=False,
            )
        except FileNotFoundError as exc:
            raise OcrError("ocr_unavailable") from exc
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise OcrError("ocr_failure") from exc
        if proc.returncode:
            raise OcrError("ocr_language" if b"traineddata" in proc.stderr else "ocr_failure")
        words = [
            row
            for row in csv.DictReader(
                io.StringIO(proc.stdout.decode("utf8")), delimiter="\t", quoting=csv.QUOTE_NONE
            )
            if row["level"] == "5" and row["text"].strip()
        ]
        score = sum(len(w["text"]) * max(0, float(w["conf"]) - 35) for w in words)
        if score > best_score:
            best_score = score
            best = []
            for _, group in groupby(
                words, key=lambda w: (w["block_num"], w["par_num"], w["line_num"])
            ):
                line = list(group)
                l = min(int(w["left"]) for w in line) / candidate.width
                r = max(int(w["left"]) + int(w["width"]) for w in line) / candidate.width
                t = min(int(w["top"]) for w in line) / candidate.height
                b = max(int(w["top"]) + int(w["height"]) for w in line) / candidate.height
                bounds = {
                    0: (l, t, r, b),
                    90: (1 - b, l, 1 - t, r),
                    180: (1 - r, 1 - b, 1 - l, 1 - t),
                    270: (t, 1 - r, b, 1 - l),
                }
                best.append({"text": " ".join(w["text"] for w in line), "box": bounds[angle]})
        if words and sum(float(w["conf"]) for w in words) / len(words) > 80:
            break
    if not best or best_score <= 0:
        raise OcrError("ocr_no_text")
    return best

"""Generate synthetic inputs only. No annotations are derived from the converter."""

import json
from pathlib import Path

import pymupdf
from PIL import Image, ImageFilter

ROOT = Path(__file__).parent


def generate(output: Path) -> None:
    output.mkdir(exist_ok=True, parents=True)
    for name, pages in json.loads((ROOT / "source.json").read_text()).items():
        with pymupdf.open() as document:
            for number, lines in enumerate(pages, 1):
                page = document.new_page(width=640, height=800)
                for index, line in enumerate(lines):
                    page.insert_text(
                        (40, 62 + index * 35),
                        line,
                        fontname="cour",
                        fontsize=17 if not index else 13,
                    )
                if name in ("scan.pdf", "rotated.png", "poor.jpg") or (
                    name == "mixed.pdf" and number == 2
                ):
                    pix = page.get_pixmap(matrix=pymupdf.Matrix(2, 2))
                    image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                    if name == "poor.jpg":
                        image.resize((420, 525)).filter(ImageFilter.GaussianBlur(0.8)).save(
                            output / name, quality=32
                        )
                    elif name == "rotated.png":
                        image.transpose(Image.Transpose.ROTATE_90).save(output / name)
                    else:
                        document.delete_page(number - 1)
                        document.new_page(width=640, height=800).insert_image(
                            pymupdf.Rect(0, 0, 640, 800), stream=pix.tobytes("png")
                        )
            if name.endswith(".pdf"):
                document.save(output / name, garbage=4, deflate=True, no_new_id=True)


if __name__ == "__main__":
    import sys

    generate(Path(sys.argv[1]))

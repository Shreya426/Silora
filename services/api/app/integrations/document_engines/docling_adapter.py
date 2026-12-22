"""Only imported in the isolated converter interpreter."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium  # type: ignore[import-untyped]
from docling_parse.pdf_parser import ContentConfig, DoclingPdfParser  # type: ignore[import-not-found]
from PIL import Image


def native_pages(
    path: Path, max_pages: int, max_pixels: int
) -> Iterator[tuple[list[dict[str, Any]], Image.Image | None]]:
    document = DoclingPdfParser().load(path)
    try:
        count = document.number_of_pages()
        if not 1 <= count <= max_pages:
            raise OverflowError
        for number in range(1, count + 1):
            page = document.get_page(
                number, content_config=ContentConfig(include_bitmap_bytes=False)
            )
            width, height = page.dimension.width, page.dimension.height
            blocks = []
            for cell in page.textline_cells:
                text = cell.text.strip()
                if not text:
                    continue
                rect = cell.rect.to_bounding_box().to_top_left_origin(page_height=height)
                box = [
                    max(0, min(1, n))
                    for n in (rect.l / width, rect.t / height, rect.r / width, rect.b / height)
                ]
                if box[0] < box[2] and box[1] < box[3]:
                    blocks.append({"text": text, "box": box})
            blocks.sort(key=lambda item: (round(item["box"][1], 2), item["box"][0]))
            if blocks and (not page.bitmap_resources or sum(len(b["text"]) for b in blocks) > 24):
                yield blocks, None
            else:
                if width * height * 9 > max_pixels:
                    raise OverflowError
                with pdfium.PdfDocument(path) as renderer:
                    source = renderer[number - 1]
                    if source.get_width() * source.get_height() * 9 > max_pixels:
                        raise OverflowError
                    image: Image.Image = source.render(scale=3).to_pil().convert("RGB")
                    yield [], image
    finally:
        document.unload()

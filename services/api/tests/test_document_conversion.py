import os
from pathlib import Path
from threading import Event

import pytest

from app.config import Settings
from app.integrations.document_engines.contracts import ProcessingFailure
from app.integrations.document_engines.document_converter import DocumentConverter
from app.services.file_validation import MIME


@pytest.mark.parametrize(
    ("name", "data", "failure"),
    [
        ("../fixture.pdf", b"%PDF-x%%EOF", "malformed_document"),
        ("file.pdf", b"bad", "malformed_document"),
        ("scan.png", b"not an image", "malformed_document"),
        ("script.exe", b"x", "unsupported_format"),
        ("file.pdf", b"a" * 51, "resource_limit"),
    ],
)
def test_reject_input(tmp_path: Path, name: str, data: bytes, failure: str) -> None:
    converter = DocumentConverter(Settings(processing_temp_dir=tmp_path, processing_max_bytes=50))
    with pytest.raises(ProcessingFailure, match=failure):
        converter.convert(name, MIME.get(name.split(".")[-1], ""), data)
    assert not list(tmp_path.iterdir())


def test_cancel_before_start() -> None:
    stop = Event()
    stop.set()
    converter = DocumentConverter(Settings(converter_python=Path(__file__)))
    with pytest.raises(ProcessingFailure, match="cancelled"):
        converter.convert("demo.csv", "text/csv", b"Name,Cost", stop)


@pytest.mark.skipif(
    os.getenv("SILORA_NATIVE_TESTS") != "1", reason="requires isolated native engines"
)
def test_native_conversion(tmp_path: Path) -> None:
    from fixtures.document_intelligence.generate import generate

    generate(tmp_path)
    scratch = tmp_path / "scratch"
    scratch.mkdir()

    def parse(name: str, **settings: object):
        config = Settings.model_validate({"processing_temp_dir": scratch, **settings})
        try:
            return DocumentConverter(config).convert(
                name, MIME[name.split(".")[-1]], (tmp_path / name).read_bytes()
            )
        finally:
            assert not list(scratch.iterdir())

    invoice = parse("invoice.pdf")
    assert len(invoice.pages) == 2 and invoice.pages[0].blocks[8].cells == [
        "Paper",
        "2",
        "3000",
        "6000",
    ]
    assert invoice.pages[1].blocks[3].box and "11,800" in invoice.pages[1].blocks[3].text
    assert [p.method for p in parse("mixed.pdf").pages] == ["docling_parse", "tesseract"]
    assert any("INV-802" in b.text for b in parse("scan.pdf").pages[0].blocks)
    assert any("R-504" in b.text for b in parse("rotated.png").pages[0].blocks)
    with pytest.raises(ProcessingFailure, match="ocr_unavailable"):
        parse("scan.pdf", tesseract_executable=tmp_path / "missing.exe")
    with pytest.raises(ProcessingFailure, match="resource_limit"):
        parse("invoice.pdf", processing_max_pages=1)
    with pytest.raises(ProcessingFailure, match="resource_limit"):
        parse("scan.pdf", processing_temp_bytes=1024)
    with pytest.raises(ProcessingFailure, match="resource_limit"):
        parse("rotated.png", processing_max_pixels=100)


def test_timeout_and_cleanup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import sys

    from app.integrations.document_engines import document_converter

    script = tmp_path / "slow.py"
    script.write_text("import time; time.sleep(15)", encoding="utf8")
    monkeypatch.setattr(document_converter, "ENTRY", script)
    converter = DocumentConverter(
        Settings(
            converter_python=Path(sys.executable),
            processing_timeout_seconds=1,
            processing_temp_dir=tmp_path,
        )
    )
    with pytest.raises(ProcessingFailure, match="processing_timeout"):
        converter.convert("sample.csv", "text/csv", b"debit,credit")
    assert list(tmp_path.iterdir()) == [script]


@pytest.mark.skipif(
    os.getenv("SILORA_NATIVE_TESTS") != "1", reason="requires isolated native engines"
)
def test_positioned_columns_and_csv() -> None:
    import pymupdf

    from app.services.document_intelligence.extraction import extract_document

    converter = DocumentConverter(Settings())
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((30, 45), "INVOICE")
        for y, cells in (
            (80, ["Product", "Quantity", "Rate", "Amount"]),
            (130, ["Bolts", "5", "20", "100"]),
        ):
            for j, word in enumerate(cells):
                page.insert_text((30 + 130 * j, y), word)
        result = converter.convert("columns.pdf", "application/pdf", doc.tobytes())
    assert result.pages[0].blocks[2].cells == ["Bolts", "5", "20", "100"]
    csv = converter.convert(
        "bank.csv",
        "text/csv",
        b"Date,Description,Reference,Debit,Credit,Balance\n12/01/2026,Paper,ABC,30,0,200",
    )
    output = extract_document(csv)
    assert output.result.classification.category == "bank_statement"
    assert (
        output.fields[-1].source_locator.column == 6 and output.fields[-1].source_locator.row == 2
    )


def test_full_temporary_volume(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import errno
    import sys

    converter = DocumentConverter(
        Settings(converter_python=Path(sys.executable), processing_temp_dir=tmp_path)
    )

    def exhausted(*args: object) -> None:
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(Path, "write_bytes", exhausted)
    with pytest.raises(OSError) as failure:
        converter.convert("sample.csv", "text/csv", b"debit,credit")
    assert failure.value.errno == errno.ENOSPC
    assert not list(tmp_path.iterdir())

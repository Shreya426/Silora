import csv
import io
import re
import zipfile
from pathlib import PurePosixPath

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError

MAX_BYTES = 25_000_000
MIME = {
    "pdf": "application/pdf",
    "csv": "text/csv",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


def valid_office(content: bytes, extension: str) -> bool:
    if not content.startswith(b"PK\x03\x04"):
        return False
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        entries = archive.infolist()
        if len(entries) > 3000 or sum(entry.file_size for entry in entries) > 100_000_000:
            return False
        for entry in entries:
            path = PurePosixPath(entry.filename)
            if (
                path.is_absolute()
                or ".." in path.parts
                or "\\" in entry.filename
                or "vbaproject" in entry.filename.lower()
                or entry.flag_bits & 1
            ):
                return False
        main = "word/document.xml" if extension == "docx" else "xl/workbook.xml"
        if main not in archive.namelist() or "[Content_Types].xml" not in archive.namelist():
            return False
        if archive.getinfo("[Content_Types].xml").file_size > 1_000_000:
            return False
        manifest = archive.read("[Content_Types].xml")
        return (
            main.encode() in manifest
            and b"macroEnabled" not in manifest
            and archive.getinfo(main).file_size > 0
        )


def validate_original(name: str, media_type: str, content: bytes) -> str:
    if not content or len(content) > MAX_BYTES:
        raise HTTPException(413, "Upload a non-empty file of at most 25 MB.")
    if (
        not name
        or len(name) > 180
        or name != name.strip()
        or re.search(r"[\\/:\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]", name)
        or name.startswith(".")
        or "." not in name
    ):
        raise HTTPException(422, "Choose a valid filename without a path.")
    extension = name.rsplit(".", 1)[-1].lower()
    expected = MIME.get(extension)
    if not expected or media_type.split(";")[0].strip().lower() not in (
        {expected, "application/vnd.ms-excel", "text/plain"} if extension == "csv" else {expected}
    ):
        raise HTTPException(
            415, "Use a PDF, DOCX, XLSX, CSV, PNG or JPEG with a matching file type."
        )
    valid = False
    try:
        if extension == "pdf":
            valid = (
                content.startswith(b"%PDF-")
                and b"%%EOF" in content[-1024:]
                and b"/JavaScript" not in content
                and b"/Launch" not in content
            )
        elif extension in ("xlsx", "docx"):
            valid = valid_office(content, extension)
        elif extension == "csv":
            text = content.decode("utf-8-sig")
            if "\x00" not in text and not text.lstrip().startswith(("<", "%PDF", "PK\x03")):
                rows = csv.reader(io.StringIO(text), strict=True)
                first = next(rows, [])
                valid = (
                    bool(first)
                    and any(field.strip() for field in first)
                    and all(len(row) == len(first) for row in rows if row)
                )
        else:
            with Image.open(io.BytesIO(content), formats=["PNG", "JPEG"]) as image:
                valid = (
                    image.format == ("PNG" if extension == "png" else "JPEG")
                    and image.width * image.height <= 40_000_000
                )
                image.verify()
    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        OSError,
        SyntaxError,
        ValueError,
        csv.Error,
        zipfile.BadZipFile,
        RuntimeError,
        EOFError,
    ):
        valid = False
    if not valid:
        raise HTTPException(
            415, "The file contents do not match the format or exceed safety limits."
        )
    return expected

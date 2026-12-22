import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from threading import BoundedSemaphore, Event

from fastapi import HTTPException
from pydantic import ValidationError

from app.config import Settings
from app.services.file_validation import validate_original

from .contracts import ParsedDocument, ProcessingFailure

ENTRY = Path(__file__).with_name("converter_entrypoint.py").resolve()
FAILURES = {
    21: "ocr_unavailable",
    22: "ocr_failure",
    23: "ocr_no_text",
    24: "ocr_language",
    25: "resource_limit",
    26: "engine_unavailable",
    27: "malformed_document",
}


def stop_tree(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
            capture_output=True,
            timeout=8,
            check=False,
        )
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            return
    if sys.platform == "win32" and process.poll() is None:
        process.kill()
    process.wait(timeout=8)


def converter_command(settings: Settings, python: Path, folder: Path) -> list[str]:
    if settings.app_env in ("development", "test"):
        return [str(python.absolute()), "-I", "-B", str(ENTRY)]
    if (
        sys.platform != "linux"
        or os.geteuid() == 0
        or not all(Path("/usr/bin", name).is_file() for name in ("bwrap", "prlimit"))
    ):
        raise ProcessingFailure("isolation_unavailable")
    if python.absolute() != Path("/opt/silora-converter/bin/python"):
        raise ProcessingFailure("isolation_unavailable")
    args = [
        "/usr/bin/prlimit",
        "--as=2147483648",
        "--nofile=128",
        "--core=0",
        f"--cpu={settings.processing_timeout_seconds}",
        f"--fsize={settings.processing_temp_bytes}",
        "--",
        "/usr/bin/bwrap",
        "--unshare-all",
        "--die-with-parent",
        "--cap-drop",
        "ALL",
        "--clearenv",
        "--setenv",
        "PATH",
        "/usr/bin",
        "--setenv",
        "TMPDIR",
        "/work",
        "--setenv",
        "OMP_THREAD_LIMIT",
        "1",
        "--setenv",
        "OPENBLAS_NUM_THREADS",
        "1",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
    ]
    for root in ("/usr", "/lib", "/lib64", "/opt/silora-converter"):
        if Path(root).exists():
            args.extend(["--ro-bind", root, root])
    for name in ("converter_entrypoint.py", "docling_adapter.py", "tesseract_adapter.py"):
        args.extend(["--ro-bind", str(ENTRY.with_name(name)), "/engine/" + name])
    return [
        *args,
        "--bind",
        str(folder),
        "/work",
        "--chdir",
        "/work",
        str(python),
        "-I",
        "-B",
        "/engine/converter_entrypoint.py",
    ]


class DocumentConverter:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.slots = BoundedSemaphore(settings.processing_concurrency)
        base = Path(sys.prefix)
        self.python = settings.converter_python or base / "converter" / (
            "Scripts/python.exe" if os.name == "nt" else "bin/python"
        )
        self.ocr = str(
            Path(
                settings.tesseract_executable
                or shutil.which("tesseract")
                or base / "tesseract" / "tesseract.exe"
            ).absolute()
        )

    def convert(
        self, name: str, mime: str, content: bytes, cancel: Event | None = None
    ) -> ParsedDocument:
        cfg = self.settings
        extension = name.rsplit(".", 1)[-1].lower()
        if extension not in cfg.processing_formats.split(","):
            raise ProcessingFailure("unsupported_format")
        if len(content) > cfg.processing_max_bytes or len(content) >= cfg.processing_temp_bytes:
            raise ProcessingFailure("resource_limit")
        try:
            validate_original(name, mime, content)
        except HTTPException as exc:
            raise ProcessingFailure("malformed_document") from exc
        if not self.python.is_file():
            raise ProcessingFailure("engine_unavailable")
        if cancel and cancel.is_set():
            raise ProcessingFailure("cancelled")
        with (
            self.slots,
            tempfile.TemporaryDirectory(dir=cfg.processing_temp_dir, prefix="silora-") as directory,
        ):
            folder = Path(directory)
            (folder / ("input." + extension)).write_bytes(content)
            options = {
                "extension": extension,
                "max_pages": cfg.processing_max_pages,
                "max_pixels": cfg.processing_max_pixels,
                "executable": self.ocr,
                "languages": cfg.ocr_languages,
                "output_budget": min(16000000, cfg.processing_temp_bytes - len(content)),
            }
            env = {
                key: os.environ[key]
                for key in ("SystemRoot", "WINDIR", "PATH", "SYSTEMROOT")
                if key in os.environ
            }
            env.update(
                TEMP=directory,
                TMP=directory,
                TMPDIR=directory,
                HF_HUB_OFFLINE="1",
                OMP_THREAD_LIMIT="1",
                OPENBLAS_NUM_THREADS="1",
            )
            deadline = time.monotonic() + cfg.processing_timeout_seconds
            with subprocess.Popen(
                converter_command(cfg, self.python, folder),
                env=env,
                cwd=directory,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=os.name != "nt",
            ) as process:
                try:
                    assert process.stdin is not None
                    process.stdin.write(json.dumps(options).encode())
                    process.stdin.close()
                    while process.poll() is None:
                        if cancel and cancel.is_set():
                            raise ProcessingFailure("cancelled")
                        if time.monotonic() > deadline:
                            raise ProcessingFailure("processing_timeout", retry=True)
                        if (
                            sum(p.stat().st_size for p in folder.iterdir() if p.is_file())
                            > cfg.processing_temp_bytes
                        ):
                            raise ProcessingFailure("resource_limit")
                        time.sleep(0.1)
                    if process.returncode:
                        raise ProcessingFailure(
                            FAILURES.get(process.returncode, "conversion_failed")
                        )
                    result = folder / "result.json"
                    if result.is_symlink() or not result.is_file() or result.stat().st_nlink != 1:
                        raise ProcessingFailure("invalid_conversion")
                    if result.stat().st_size > int(cfg.processing_temp_bytes - len(content)):
                        raise ProcessingFailure("resource_limit")
                    try:
                        return ParsedDocument.model_validate_json(result.read_bytes())
                    except ValidationError as exc:
                        raise ProcessingFailure("invalid_conversion") from exc
                finally:
                    stop_tree(process)

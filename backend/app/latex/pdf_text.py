"""PDF text extraction + page count.

Tries ``pdftotext``/``pdfinfo`` (poppler) first, falls back to ``pypdf`` so
the pipeline still works on machines without poppler installed.
"""

from __future__ import annotations

import asyncio
import shutil
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

try:
    from pypdf import PdfReader  # type: ignore
except ImportError:  # pragma: no cover
    PdfReader = None  # type: ignore[assignment]


@dataclass
class PdfInfo:
    text: str
    page_count: int
    method: str


async def extract_pdf_info(pdf_bytes: bytes) -> PdfInfo:
    poppler_text = shutil.which("pdftotext")
    poppler_info = shutil.which("pdfinfo")

    with TemporaryDirectory(prefix="rezoome_pdf_") as tmp:
        pdf_path = Path(tmp) / "doc.pdf"
        pdf_path.write_bytes(pdf_bytes)

        if poppler_text and poppler_info:
            try:
                txt = await _run([poppler_text, "-layout", str(pdf_path), "-"])
                info = await _run([poppler_info, str(pdf_path)])
                pages = _parse_pdfinfo_pages(info)
                if pages is not None:
                    return PdfInfo(text=txt, page_count=pages, method="poppler")
            except (FileNotFoundError, asyncio.TimeoutError, RuntimeError):
                pass

        # Fallback: pypdf
        if PdfReader is None:
            return PdfInfo(text="", page_count=1, method="unavailable")
        try:
            reader = PdfReader(str(pdf_path))
            text_parts: list[str] = []
            for page in reader.pages:
                try:
                    text_parts.append(page.extract_text() or "")
                except Exception:  # pragma: no cover - pypdf edge cases
                    text_parts.append("")
            return PdfInfo(
                text="\n".join(text_parts),
                page_count=len(reader.pages),
                method="pypdf",
            )
        except Exception as e:  # pragma: no cover - pypdf edge cases
            return PdfInfo(text="", page_count=1, method=f"error:{e}")


async def _run(cmd: list[str], timeout: int = 20) -> str:
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        out, _err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        raise
    if proc.returncode != 0:
        raise RuntimeError(f"{cmd[0]} exited with code {proc.returncode}")
    return out.decode("utf-8", errors="replace") if out else ""


def _parse_pdfinfo_pages(info_output: str) -> int | None:
    for line in info_output.splitlines():
        if line.lower().startswith("pages:"):
            try:
                return int(line.split(":", 1)[1].strip())
            except ValueError:
                return None
    return None

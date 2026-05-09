"""LaTeX → PDF compilation with graceful degradation.

Compiler preference order:

  1. ``tectonic``  — single-binary, no shell-escape, fast cold start.
  2. ``latexmk``   — invoked with ``-pdf -interaction=nonstopmode -no-shell-escape``.

If neither is installed we DO NOT fail the whole pipeline. The job still
produces ``tailored.tex`` and a partial quality report; the API surfaces a
``LATEX_COMPILER_NOT_AVAILABLE`` warning and the README explains how to
install one.

Security:
  * Compilation always runs in an isolated temp directory.
  * Shell escape is disabled.
  * A configurable timeout is enforced.
"""

from __future__ import annotations

import asyncio
import shutil
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from ..config import get_settings
from .validator import sanitize_for_compile


@dataclass
class CompileResult:
    success: bool
    engine: str | None
    pdf_bytes: bytes | None
    log: str
    error: str | None = None
    skipped_reason: str | None = None


def detect_engine() -> str | None:
    settings = get_settings()
    forced = (settings.latex_engine or "").strip().lower()
    if forced == "none":
        return None
    if forced == "tectonic":
        return "tectonic" if shutil.which("tectonic") else None
    if forced == "latexmk":
        return "latexmk" if shutil.which("latexmk") else None

    if shutil.which("tectonic"):
        return "tectonic"
    if shutil.which("latexmk"):
        return "latexmk"
    return None


async def compile_latex(latex: str, basename: str = "resume") -> CompileResult:
    engine = detect_engine()
    if engine is None:
        return CompileResult(
            success=False,
            engine=None,
            pdf_bytes=None,
            log="No LaTeX engine installed locally.",
            skipped_reason=(
                "No LaTeX compiler found. Install one to enable PDF output:\n"
                "  brew install tectonic   # recommended\n"
                "  # or: brew install --cask mactex-no-gui"
            ),
        )

    safe_latex = sanitize_for_compile(latex)
    settings = get_settings()
    timeout = max(10, int(settings.latex_timeout_seconds))

    with TemporaryDirectory(prefix="rezoome_latex_") as tmp:
        work = Path(tmp)
        tex_path = work / f"{basename}.tex"
        tex_path.write_text(safe_latex, encoding="utf-8")

        if engine == "tectonic":
            cmd = [
                "tectonic",
                "-X",
                "compile",
                "--outdir",
                str(work),
                "--keep-logs",
                "--keep-intermediates",
                "--synctex",
                "no",
                str(tex_path),
            ]
        else:  # latexmk
            cmd = [
                "latexmk",
                "-pdf",
                "-interaction=nonstopmode",
                "-halt-on-error",
                "-no-shell-escape",
                f"-output-directory={work}",
                str(tex_path),
            ]

        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=str(work),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                env={"PATH": _safe_path()},
            )
        except FileNotFoundError as e:
            return CompileResult(
                success=False,
                engine=engine,
                pdf_bytes=None,
                log="",
                error=f"Engine '{engine}' could not be invoked: {e}",
            )

        try:
            stdout_bytes, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            return CompileResult(
                success=False,
                engine=engine,
                pdf_bytes=None,
                log="",
                error=f"Compile timed out after {timeout}s",
            )

        log = stdout_bytes.decode("utf-8", errors="replace") if stdout_bytes else ""
        pdf_path = work / f"{basename}.pdf"
        if proc.returncode == 0 and pdf_path.exists():
            return CompileResult(
                success=True,
                engine=engine,
                pdf_bytes=pdf_path.read_bytes(),
                log=log,
            )
        return CompileResult(
            success=False,
            engine=engine,
            pdf_bytes=None,
            log=log,
            error=f"{engine} failed with exit code {proc.returncode}",
        )


def _safe_path() -> str:
    """Minimal PATH so subprocess can locate tectonic / latexmk + system tools.

    Avoids inheriting the user's full environment for safety.
    """
    candidates = [
        "/opt/homebrew/bin",
        "/usr/local/bin",
        "/usr/bin",
        "/bin",
        "/Library/TeX/texbin",
    ]
    return ":".join(p for p in candidates if Path(p).exists())

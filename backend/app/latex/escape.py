"""LaTeX escaping helpers.

Used by the renderer to safely insert LLM-generated text into LaTeX commands.
We *only* escape characters that would break pdfLaTeX in textual contexts.
We do NOT escape backslashes or braces because the LLM is expected to return
plain text — any backslash usually means the model accidentally re-emitted a
LaTeX command (which we sanitize separately).
"""

from __future__ import annotations

import re

# Characters that must be escaped in *textual* LaTeX content.
# Order matters: backslash must be handled separately and is intentionally
# stripped, not escaped, since LLM output should not contain raw backslashes.
_TEXT_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("\\", ""),  # drop accidental backslashes from LLM output
    ("%", r"\%"),
    ("&", r"\&"),
    ("_", r"\_"),
    ("$", r"\$"),
    ("#", r"\#"),
    ("~", r"\textasciitilde{}"),
    ("^", r"\textasciicircum{}"),
)

# Markdown fences / code markers occasionally leak from the LLM. Strip them.
_MARKDOWN_FENCE_RE = re.compile(r"```[a-zA-Z]*")


def escape_latex_text(value: str | None) -> str:
    if value is None:
        return ""
    cleaned = _MARKDOWN_FENCE_RE.sub("", value).strip()
    for needle, replacement in _TEXT_REPLACEMENTS:
        cleaned = cleaned.replace(needle, replacement)
    return cleaned


def escape_latex_inline(value: str | None) -> str:
    """Like :func:`escape_latex_text` but preserves ``\\textbf`` / ``\\textit``
    if the LLM uses them — we keep those backslashes by allowlisting.

    Implementation: re-insert backslash for known safe commands after the
    blanket strip. Conservative — only the listed commands are restored.
    """
    if value is None:
        return ""
    raw = _MARKDOWN_FENCE_RE.sub("", value).strip()
    # Run the basic escape first
    safe = raw
    for needle, replacement in _TEXT_REPLACEMENTS:
        safe = safe.replace(needle, replacement)
    # Allow back \textbf{...}, \textit{...}, \href{...}{...}
    # by reconstructing them from the *original* if they appear there cleanly
    for cmd in ("textbf", "textit", "emph"):
        # restore "textbf{...}" -> "\textbf{...}" when safe
        safe = safe.replace(f"{cmd}{{", f"\\{cmd}{{")
    return safe

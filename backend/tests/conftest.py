from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def sample_resume_latex() -> str:
    return (FIXTURES / "sample_resume_generic.tex").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def sample_jd_business() -> str:
    return (FIXTURES / "sample_jd_business.txt").read_text(encoding="utf-8")


@pytest.fixture
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Run each test against a clean ``./data/`` under tmp_path.

    Cleans up the lru-cached settings so the new path takes effect.
    """
    monkeypatch.setenv("REZOOME_DATA_DIR", str(tmp_path))
    # Bust the cached settings + reset module-level singletons.
    from app.config import get_settings
    get_settings.cache_clear()  # type: ignore[attr-defined]
    yield tmp_path
    get_settings.cache_clear()  # type: ignore[attr-defined]


@pytest.fixture(autouse=True)
def _no_llm_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure tests run against the deterministic mock client.

    Tests must remain hermetic — never reach the real network.
    """
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    from app.config import get_settings
    get_settings.cache_clear()  # type: ignore[attr-defined]

from pathlib import Path

import pytest


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def no_env_file_above_litestar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep a developer's own .env out of the tests."""
    monkeypatch.setattr("litestar.__file__", str(tmp_path / "litestar/__init__.py"))


@pytest.fixture
def evidence() -> Path:
    return Path(__file__).resolve().parents[1] / "docs/evidence"

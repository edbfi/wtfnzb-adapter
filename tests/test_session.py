from typing import TYPE_CHECKING

import pytest

from wtfnzb_adapter.config import settings_from_env
from wtfnzb_adapter.models import Credentials
from wtfnzb_adapter.session import environment
from wtfnzb_adapter.session_budget import capture_with_budget
from wtfnzb_adapter.upstream import retry_delay

if TYPE_CHECKING:
    from pathlib import Path


def test_lossless_quoted_password_and_ambiguous_hash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("WTFNZB_PASSWORD", raising=False)
    env = tmp_path / ".env"
    _ = env.write_text('WTFNZB_PASSWORD="some#test$character"\n')
    env.chmod(0o600)
    assert environment()["WTFNZB_PASSWORD"] == "some#test$character"
    _ = env.write_text("WTFNZB_PASSWORD=some#test\n")
    with pytest.raises(ValueError, match="Quote"):
        _ = environment()
    env.chmod(0o644)
    with pytest.raises(ValueError, match="0600"):
        _ = environment()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (r"'a\b\"c#d' # note", r"a\b\"c#d"),
        (r"a'b\\c", r"a'b\\c"),
        (" 'a b' ", "a b"),
        ("'a${b}'", "a${b}"),
        (r'"a\nb"', None),
        (r'"a\"b"', None),
        (r'"a\\b"', None),
        (r'"a\$b"', None),
        (r"'a\\b'", None),
        ('"a" #b"', None),
        ("'a'#b", None),
        ('"a', None),
        (" a'b", None),
        ("a'b ", None),
    ],
)
def test_login_value_is_read_exactly_or_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, text: str, expected: str | None
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("WTFNZB_PASSWORD", raising=False)
    env = tmp_path / ".env"
    _ = env.write_text(f"WTFNZB_PASSWORD\x0c={text}\nOTHER='x'\n")
    env.chmod(0o600)
    if expected is None:
        with pytest.raises(ValueError, match="could be read wrongly"):
            _ = environment()
    else:
        assert environment()["WTFNZB_PASSWORD"] == expected


@pytest.mark.parametrize("name", ["WTFNZB_USERNAME", "WTFNZB_PASSWORD"])
def test_login_that_differs_from_the_environment_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.chdir(tmp_path)
    env = tmp_path / ".env"
    _ = env.write_text(f"{name}='a${{b}}c'\n")
    env.chmod(0o600)
    monkeypatch.setenv(name, "ac")
    with pytest.raises(ValueError, match="differs"):
        _ = environment()


def test_env_file_loaded_by_litestar_is_checked_at_startup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = tmp_path / "repo"
    (repo / ".venv").mkdir(parents=True)
    _ = (repo / ".env").write_text(r'WTFNZB_PASSWORD="a\\b"')
    (repo / ".env").chmod(0o600)
    monkeypatch.setattr("litestar.__file__", str(repo / ".venv/litestar.py"))
    monkeypatch.chdir(tmp_path)
    for name, value in {
        "ADAPTER_API_KEY": "test-adapter-key-with-24-characters",
        "ADAPTER_PUBLIC_URL": "https://adapter.example",
        "WTFNZB_AUTH_FILE": "auth.json",
        "WTFNZB_SITE_TIMEZONE": "Europe/Copenhagen",
        "WTFNZB_AUTO_SESSION": "true",
        "WTFNZB_PASSWORD": r"a\b",
    }.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match="could be read wrongly"):
        _ = settings_from_env()
    # Without a login line, the other file's mode doesn't matter.
    _ = (repo / ".env").write_text("OTHER=1")
    (repo / ".env").chmod(0o644)
    assert settings_from_env().auto_session


def test_undecodable_env_file_is_refused_without_showing_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    _ = (tmp_path / ".env").write_bytes(b"WTFNZB_PASSWORD='a\xe6b'")
    (tmp_path / ".env").chmod(0o600)
    with pytest.raises(ValueError, match="UTF-8") as caught:
        _ = environment()
    assert "xe6" not in str(caught.value)


@pytest.mark.anyio
async def test_login_latch_stops_before_browser(tmp_path: Path) -> None:
    _ = (tmp_path / "login-blocked").write_text("failed")
    assert not await capture_with_budget({"ADAPTER_STATE_DIR": str(tmp_path)})
    assert not (tmp_path / "budget.json").exists()


def test_secret_repr() -> None:
    secret = Credentials("https://private.example", "secret-api", "123", "secret-cookie")
    assert "secret" not in repr(secret)


def test_retry_after_http_date_and_seconds() -> None:
    assert retry_delay("7200") == 7200
    assert retry_delay("Mon, 01 Jan 2040 00:00:00 GMT") > 3600
    assert retry_delay("nonsense") == 3600


@pytest.mark.anyio
async def test_failed_helper_latches_without_repeated_calls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[bool] = []

    def fail(_env: dict[str, str]) -> bool:
        calls.append(True)
        return False

    monkeypatch.setattr("wtfnzb_adapter.session_budget.capture", fail)
    env = {"ADAPTER_STATE_DIR": str(tmp_path)}
    assert not await capture_with_budget(env)
    assert (tmp_path / "login-blocked").exists()
    assert not await capture_with_budget(env)
    assert calls == [True]

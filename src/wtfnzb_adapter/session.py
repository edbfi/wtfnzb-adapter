"""Optional local Ego Lite session capture; no password sent through HTTP guesses."""

import json
import os
import re
import subprocess
import tempfile
from importlib.resources import files
from io import StringIO
from pathlib import Path

import litestar
from dotenv import dotenv_values

LOGIN_LINE = re.compile(
    r"^\s*(?:export\s+)?'?(WTFNZB_(?:USERNAME|PASSWORD))'?\s*=(.*)", re.MULTILINE
)


def check_login_value(name: str, text: str, value: str | None) -> None:
    """Refuse a login line that .env parsing may have changed; one wrong login blocks the IP."""
    if "#" in text and not text.lstrip().startswith(("'", '"')):
        raise ValueError(f"Quote {name}; unquoted # is ambiguous. No login attempted")
    escaped = text.lstrip().startswith('"') and "\\" in text
    if (
        value is None
        or escaped
        or (
            text != value
            and not re.fullmatch(rf"\s*(['\"]){re.escape(value)}\1(?:\s+#(?:(?!\1).)*)?\s*", text)
        )
    ):
        raise ValueError(
            f"{name} in .env could be read wrongly. No login attempted. Write it once, in single "
            + "quotes and without a comment, or without quotes or spaces around it if it contains ' "
            + "or \\. If it starts with a quote or is still refused, set it in the environment "
            + "instead. Then restart"
        )
    # Litestar copies .env into the environment at startup and expands ${...}.
    if os.environ.get(name, value) != value:
        raise ValueError(
            f"{name} differs between .env and the environment. No login attempted. Restart if you "
            + "changed .env. If it contains ${ or is set in both, set it only in the environment"
        )


def environment() -> dict[str, str]:
    values: dict[str, str | None] = {}
    path = Path(".env").resolve()
    # Litestar's CLI searches upwards from its own folder, not from the working directory.
    loaded = (parent / ".env" for parent in Path(litestar.__file__).parents)
    for file in {path, next((p for p in loaded if p.is_file()), path).resolve()}:
        if not file.exists():
            continue
        try:
            content = file.read_text(encoding="utf-8").lstrip("\ufeff")
        except UnicodeDecodeError:  # Its message would show part of the file.
            raise ValueError(f"{file} must be saved as UTF-8. No login attempted") from None
        if file.stat().st_mode & 0o077 and (file == path or LOGIN_LINE.search(content)):
            raise ValueError(f"{file} must have mode 0600 before using login credentials")
        parsed = dotenv_values(stream=StringIO(content), interpolate=False)
        for line in content.split("\n"):
            match = LOGIN_LINE.match(line)
            if match:
                check_login_value(match[1], match[2], parsed.get(match[1]))
        if file == path:
            values = parsed
    return {**{k: v for k, v in values.items() if v is not None}, **os.environ}


def capture(env: dict[str, str]) -> bool:
    for name in ("WTFNZB_BASE_URL", "WTFNZB_AUTH_FILE", "ADAPTER_STATE_DIR"):
        if not env.get(name):
            raise ValueError(f"Missing session helper setting: {name}")
    env = dict(env)
    env["ADAPTER_STATE_DIR"] = str(Path(env["ADAPTER_STATE_DIR"]).resolve())
    env["WTFNZB_AUTH_FILE"] = str(Path(env["WTFNZB_AUTH_FILE"]).resolve())
    Path(env["ADAPTER_STATE_DIR"]).mkdir(mode=0o700, parents=True, exist_ok=True)
    script = files("wtfnzb_adapter").joinpath("ego_session.mjs").read_bytes()
    # Ego's Node runtime does not inherit arbitrary CLI environment variables.
    # Transfer only required settings via an ephemeral mode-0600 local file.
    selected = {k: v for k, v in env.items() if k.startswith("WTFNZB_") or k == "ADAPTER_STATE_DIR"}
    with tempfile.NamedTemporaryFile(dir=env["ADAPTER_STATE_DIR"], suffix=".json") as handle:
        _ = handle.write(json.dumps(selected).encode())
        handle.flush()
        prefix = (
            "const helperEnv = JSON.parse(await (await import('node:fs/promises')).readFile("
            + json.dumps(handle.name)
            + ", 'utf8'));\n"
        )
        try:
            result = subprocess.run(
                ["ego-browser", "nodejs"],
                input=prefix.encode() + script,
                env={k: v for k, v in env.items() if not k.startswith(("WTFNZB_", "ADAPTER_"))},
                capture_output=True,
                timeout=75,
                check=False,
            )
        except OSError, subprocess.TimeoutExpired:
            return False
        return result.returncode == 0 and b"Session captured successfully" in result.stdout

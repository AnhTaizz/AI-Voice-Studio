"""Small non-executing dotenv reader. OS entries, including empty ones, always win."""

import os
import re
from pathlib import Path

_loaded = set()
_issues = []


def project_env(root=None):
    root = Path(root or Path(__file__).parents[2]).resolve()
    explicit = os.getenv("AVS_ENV_FILE")
    if explicit:
        return Path(explicit).expanduser().resolve()
    local = root / ".env"
    if local.is_file():
        return local
    # An isolated Git worktree may intentionally reuse its main checkout's dotenv.
    git = root / ".git"
    if git.is_file():
        try:
            pointer = git.read_text(encoding="utf-8").strip()
            if pointer.startswith("gitdir: "):
                directory = (root / pointer[8:]).resolve()
                common = (directory / (directory / "commondir").read_text().strip()).resolve()
                return common.parent / ".env"
        except (OSError, UnicodeError):
            pass
    return local


def read_dotenv(path):
    values, issues = {}, []
    try:
        if path.stat().st_size > 1024**2:
            return {}, ["dotenv_too_large"]
        content = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return {}, []
    except (OSError, UnicodeError):
        return {}, ["dotenv_unreadable"]
    for number, line in enumerate(content.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(r"(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)", line)
        if not match:
            issues.append(f"dotenv_invalid_line_{number}")
            continue
        name, value = match.groups()
        if value.startswith(("'", '"')):
            quote = value[0]
            found = re.fullmatch(r"(['\"])((?:\\.|[^\\])*?)\1\s*(?:#.*)?", value)
            if not found:
                issues.append(f"dotenv_invalid_line_{number}")
                continue
            value = found[2]
            if quote == '"':
                value = re.sub(
                    r'\\([nrt"\\])',
                    lambda m: {"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\"}[m[1]],
                    value,
                )
        else:
            value = re.split(r"\s+#", value, maxsplit=1)[0].strip()
        if "\0" in value:
            issues.append(f"dotenv_invalid_line_{number}")
            continue
        values[name] = value
    return values, issues


def load_project_env(root=None):
    if os.getenv("AVS_DOTENV", "1") == "0":
        return dict(loaded_names=[], issues=[])
    values, issues = read_dotenv(project_env(root))
    loaded = []
    for name, value in values.items():
        if name not in os.environ:
            os.environ[name] = value
            _loaded.add(name)
            loaded.append(name)
    _issues[:] = issues
    return dict(loaded_names=loaded, issues=list(issues))


def from_dotenv(name):
    return name in _loaded


def public_health():
    return dict(issues=list(_issues))


def private_name(name):
    return bool(re.search(r"KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL|AUTHORIZATION|COOKIE", name, re.I))


def worker_environment(environment=None):
    """TTS subprocesses receive no provider credentials, including unknown dotenv variables."""
    source = os.environ if environment is None else environment
    return {
        k: v for k, v in source.items() if not private_name(k) and (k not in _loaded or k.startswith("AVS_"))
    }


def reject_credentials(text):
    if any(
        len(v) >= 8 and v in text
        for k, v in os.environ.items()
        if private_name(k) and not k.endswith("_KEY_ENV")
    ):
        raise ValueError("Nội dung có credential; không được ghi hoặc gửi ra ngoài")

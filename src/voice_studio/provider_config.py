"""Backend-only credential selection and public, allowlisted provider state."""

import os
import re
import shutil
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .dotenv import from_dotenv, public_health


def present(name):
    value = os.getenv(name, "").strip()
    return bool(value and not value.startswith(("YOUR_", "REPLACE_", "<")))


def selected_gemini_key():
    explicit = os.getenv("AVS_GEMINI_KEY_ENV", "").strip()
    numbered = sorted(
        (n for n in os.environ if re.fullmatch(r"GEMINI_API_KEY_\d+", n)),
        key=lambda n: (from_dotenv(n), int(n.rsplit("_", 1)[1])),
    )
    names = [explicit] if explicit else ["GEMINI_API_KEY", "GOOGLE_API_KEY", *numbered[:1]]
    names = sorted(names, key=from_dotenv)
    for name in names:
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name or "") and present(name):
            value = os.environ[name].strip()
            # A list of keys is not a credential. No automatic key rotation.
            if not re.search(r"[\s,;]", value):
                return value
    return ""


def positive(name):
    try:
        value = int(os.getenv(name, "0"))
        return value if value > 0 else 0
    except ValueError:
        return 0


@dataclass(frozen=True)
class GeminiConfig:
    key: str = field(default="", repr=False)
    model: str = ""
    enabled: bool = False
    billing_tier: str = "unverified"
    verified_on: str = ""
    quota_rpm: int = 0
    quota_tpm: int = 0
    quota_rpd: int = 0
    allow_real_scripts: bool = False

    @classmethod
    def from_env(cls):
        model = os.getenv("AVS_GEMINI_MODEL", "").strip()
        if not re.fullmatch(r"gemini-[a-z0-9.-]{1,80}", model):
            model = ""
        return cls(
            key=selected_gemini_key(),
            model=model,
            enabled=os.getenv("AVS_GEMINI_ENABLED", "0").lower() in ("1", "true"),
            billing_tier=os.getenv("AVS_GEMINI_BILLING_TIER", "unverified"),
            verified_on=os.getenv("AVS_GEMINI_POLICY_VERIFIED_ON", ""),
            quota_rpm=positive("AVS_GEMINI_QUOTA_RPM"),
            quota_tpm=positive("AVS_GEMINI_QUOTA_TPM"),
            quota_rpd=positive("AVS_GEMINI_QUOTA_RPD"),
            allow_real_scripts=os.getenv("AVS_GEMINI_ALLOW_REAL_SCRIPTS", "0").lower() in ("1", "true"),
        )

    def policy_error(self):
        if not self.key:
            return "credential_missing"
        if not self.enabled:
            return "provider_disabled"
        if not self.model:
            return "model_not_selected"
        if self.billing_tier != "free":
            return "free_tier_not_verified"
        try:
            days = (date.today() - date.fromisoformat(self.verified_on)).days
        except ValueError:
            return "free_policy_not_verified"
        if not 0 <= days <= 7:
            return "free_policy_expired"
        if not all((self.quota_rpm, self.quota_tpm, self.quota_rpd)):
            return "quota_not_verified"
        return None


def provider_status(gemini=None):
    """Presence is not authentication. No network/CLI execution occurs here."""
    config = GeminiConfig.from_env()
    state = dict(
        configured=bool(config.key),
        authenticated=None,
        ready=False,
        reason=config.policy_error() or "smoke_not_verified",
    )
    if gemini:
        state.update(gemini.public_status())
    rows = [
        dict(
            id="local",
            label="Local rules",
            configured=True,
            authenticated=None,
            ready=True,
            reason="local_no_auth",
        ),
        dict(
            id="manual",
            label="Manual JSON",
            configured=True,
            authenticated=None,
            ready=True,
            reason="local_no_auth",
        ),
        dict(id="gemini", label="Gemini API", **state),
    ]
    kaggle = present("KAGGLE_API_TOKEN") or (present("KAGGLE_USERNAME") and present("KAGGLE_KEY"))
    kaggle_file = Path(os.getenv("KAGGLE_CONFIG_DIR", str(Path.home() / ".kaggle"))) / "kaggle.json"
    modal = (present("MODAL_TOKEN_ID") and present("MODAL_TOKEN_SECRET")) or Path(
        os.getenv("MODAL_CONFIG_PATH", str(Path.home() / ".modal.toml"))
    ).is_file()
    rows += [
        dict(
            id="kaggle",
            label="Kaggle",
            configured=kaggle or kaggle_file.is_file(),
            authenticated=None,
            ready=False,
            reason="remote_execution_not_enabled",
        ),
        dict(
            id="modal",
            label="Modal",
            configured=modal,
            authenticated=None,
            ready=False,
            reason="remote_execution_not_enabled",
        ),
    ]
    for provider, program, folder in [
        ("codex", "codex", ".codex"),
        ("claude", "claude", ".claude"),
        ("gemini-cli", "gemini", ".gemini"),
    ]:
        installed = bool(
            shutil.which(program) or shutil.which(program + ".cmd") or shutil.which(program + ".ps1")
        )
        credential = (
            Path.home()
            / folder
            / (
                "auth.json"
                if provider == "codex"
                else ".credentials.json"
                if provider == "claude"
                else "oauth_creds.json"
            )
        ).is_file()
        if provider == "codex":
            credential |= present("OPENAI_API_KEY")
        if provider == "claude":
            credential |= present("ANTHROPIC_API_KEY")
        rows.append(
            dict(
                id=provider,
                label=provider + " CLI",
                configured=installed and credential,
                installed=installed,
                authenticated=None,
                ready=False,
                reason="cli_adapter_not_enabled",
            )
        )
    return dict(providers=rows, dotenv=public_health())

import copy
import json
import os
import time
from dataclasses import replace
from datetime import date

import pytest
from fastapi.testclient import TestClient

from voice_studio.contracts import SynthesisRequest
from voice_studio.dotenv import load_project_env, project_env, read_dotenv, worker_environment
from voice_studio.gemini_provider import GeminiTextProvider, ProviderError
from voice_studio.intelligence_schema import SMOKE_TEXT, validated_annotations
from voice_studio.provider_config import GeminiConfig, provider_status, selected_gemini_key
from voice_studio.quality_store import QualityStore
from voice_studio.web_api import create_app
from voice_studio.workspace import Workspace


def config(**overrides):
    return replace(
        GeminiConfig(
            key="fixture-gemini-secret-123",
            model="gemini-3.5-flash-lite",
            enabled=True,
            billing_tier="free",
            verified_on=date.today().isoformat(),
            quota_rpm=1,
            quota_rpd=2,
            quota_tpm=50000,
        ),
        **overrides,
    )


def builder(names=True):
    return dict(
        schema_version=2,
        names=[
            dict(
                original_term="Touya", language="ja", native_reading="unknown", candidates=["Touya", "Tô ya"]
            )
        ]
        if names
        else [],
        normalizations=[dict(source="50%", spoken="năm mươi phần trăm", kind="number")],
        utterances=[
            dict(quote="“CPU này dùng 50% điện,”", kind="dialogue"),
            dict(quote="Mình nên chờ Yuki.", kind="thought"),
            dict(quote="Elena-senpai khẽ gật đầu.", kind="narration"),
        ],
        boundaries=[dict(after_quote="Touya gặp Masachika ở thư viện lúc 12 giờ.")],
    )


class FakeGemini:
    def __init__(self, output=None, error=None):
        self.calls = []
        self.output = output or builder()
        self.error = error

    def __call__(self, path, key, body=None):
        self.calls.append((path, key, body))
        if body is None:
            return dict(name="models/gemini-3.5-flash-lite", supportedGenerationMethods=["generateContent"])
        if self.error:
            raise self.error
        return {
            "modelVersion": "gemini-3.5-flash-lite",
            "candidates": [
                {
                    "finishReason": "STOP",
                    "content": {"parts": [{"text": json.dumps(self.output, ensure_ascii=False)}]},
                }
            ],
            "usageMetadata": {"promptTokenCount": 300, "candidatesTokenCount": 250, "totalTokenCount": 550},
        }


def test_dotenv_os_precedence_bom_quotes_no_interpolation_or_execution(tmp_path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    (root / ".env").write_text(
        "\ufeffAVS_TEST_EXISTING=file\nAVS_TEST_EMPTY=file\nAVS_TEST_PATH=\"E:\\assets\\voice\"\nAVS_TEST_LITERAL=$(bad)${HOME}\nAVS_TEST_BAD_LINE\nexport AVS_TEST_QUOTED='a # b' # comment\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("AVS_DOTENV", "1")
    monkeypatch.delenv("AVS_ENV_FILE", raising=False)
    monkeypatch.setenv("AVS_TEST_EXISTING", "os")
    monkeypatch.setenv("AVS_TEST_EMPTY", "")
    for name in ("AVS_TEST_PATH", "AVS_TEST_LITERAL", "AVS_TEST_QUOTED"):
        monkeypatch.delenv(name, raising=False)
    receipt = load_project_env(root)
    assert os.environ["AVS_TEST_EXISTING"] == "os" and os.environ["AVS_TEST_EMPTY"] == ""
    assert os.environ["AVS_TEST_PATH"] == "E:\\assets\\voice"
    assert os.environ["AVS_TEST_LITERAL"] == "$(bad)${HOME}" and os.environ["AVS_TEST_QUOTED"] == "a # b"
    assert receipt["issues"] == ["dotenv_invalid_line_5"]
    assert load_project_env(root)["loaded_names"] == []
    assert "file" not in json.dumps(receipt)
    assert read_dotenv(tmp_path / "missing") == ({}, [])


def test_worktree_shared_dotenv_and_explicit_path(tmp_path, monkeypatch):
    main = tmp_path / "main"
    root = tmp_path / "worktree"
    git = main / ".git/worktrees/test"
    git.mkdir(parents=True)
    root.mkdir()
    (root / ".git").write_text("gitdir: " + str(git))
    (git / "commondir").write_text("../..")
    monkeypatch.delenv("AVS_ENV_FILE", raising=False)
    assert project_env(root) == main / ".env"
    (root / ".env").touch()
    assert project_env(root) == root / ".env"
    monkeypatch.setenv("AVS_ENV_FILE", str(tmp_path / "explicit.env"))
    assert project_env(root) == tmp_path / "explicit.env"


def test_single_numbered_key_no_pooling_and_worker_scrub(monkeypatch):
    for name in list(os.environ):
        if name.startswith("GEMINI_API_KEY") or name in ("GOOGLE_API_KEY", "AVS_GEMINI_KEY_ENV"):
            monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY_1", "fixture-first-key")
    monkeypatch.setenv("GEMINI_API_KEY_2", "fixture-second-key")
    assert selected_gemini_key() == "fixture-first-key"
    assert selected_gemini_key() == "fixture-first-key"
    monkeypatch.setattr("voice_studio.provider_config.from_dotenv", lambda name: name == "GEMINI_API_KEY_1")
    assert selected_gemini_key() == "fixture-second-key"
    monkeypatch.setenv("AVS_GEMINI_KEY_ENV", "GEMINI_API_KEY_2")
    assert selected_gemini_key() == "fixture-second-key"
    clean = worker_environment(
        {
            "GEMINI_API_KEY_1": "secret",
            "MODAL_TOKEN_SECRET": "secret",
            "OPENAI_API_KEY": "secret",
            "PATH": "safe",
            "AVS_THREADS": "2",
        }
    )
    assert clean == dict(PATH="safe", AVS_THREADS="2")
    assert config().key not in repr(config())


def test_gemini_live_path_fake_cache_usage_and_no_auto_approval(service):
    w = Workspace(service)
    store = QualityStore(w)
    transport = FakeGemini()
    client = GeminiTextProvider(store, config(), transport)
    assert client.public_status()["authenticated"] is None and not client.public_status()["ready"]
    result = client.analyze(SMOKE_TEXT)
    assert len(transport.calls) == 2 and transport.calls[0][2] is None
    sent_config = transport.calls[1][2]["generationConfig"]
    assert sent_config["responseFormat"]["text"]["mimeType"] == "APPLICATION_JSON"
    assert "responseJsonSchema" not in sent_config
    assert "maxItems" not in json.dumps(sent_config["responseFormat"])
    assert result["usage"]["total_tokens"] == 550 and result["usage"]["inference_requests"] == 1
    assert result["names"][0]["candidates"][0]["review_status"] == "UNREVIEWED"
    assert result["normalizations"][0]["source"] == "50%" and result["utterances"][0]["kind"] == "dialogue"
    again = client.analyze(SMOKE_TEXT)
    assert len(transport.calls) == 2 and again["cache_hit"] and again["usage"]["inference_requests"] == 0
    assert client.public_status()["authenticated"] is True and client.public_status()["ready"]
    assert w.entries() == [] and store.list("pronunciation") == []
    assert len(store.list("pronunciation_knowledge")) == 1
    assert config().key not in json.dumps(store.list("provider_metrics"))


def test_real_script_requires_separate_authorization_before_network(service):
    client = GeminiTextProvider(QualityStore(Workspace(service)), config(), FakeGemini())
    with pytest.raises(ProviderError, match="kịch bản thực tế"):
        client.analyze("Một đoạn truyện riêng tư có Touya.")
    assert not client.transport.calls


@pytest.mark.parametrize(
    "override",
    [
        dict(enabled=False),
        dict(billing_tier="paid"),
        dict(model="gemini-4-hydrogen"),
        dict(verified_on="2000-01-01"),
    ],
)
def test_free_policy_fail_closed_before_any_network(service, override):
    transport = FakeGemini()
    client = GeminiTextProvider(QualityStore(Workspace(service)), config(**override), transport)
    with pytest.raises(ProviderError):
        client.analyze(SMOKE_TEXT)
    assert transport.calls == []


def test_quota_error_sanitized_no_retry_or_second_key(service):
    transport = FakeGemini(error=ProviderError("fixture raw error must not leak", "http_429"))
    client = GeminiTextProvider(QualityStore(Workspace(service)), config(), transport)
    with pytest.raises(ProviderError, match="hết quota") as error:
        client.analyze(SMOKE_TEXT)
    assert "fixture raw" not in str(error.value)
    assert len(transport.calls) == 2 and {c[1] for c in transport.calls} == {config().key}
    assert not client.public_status()["ready"]
    assert client.store.list("intelligence") == []


def test_budget_shared_across_credentials_does_not_reset(service):
    store = QualityStore(Workspace(service))
    client = GeminiTextProvider(store, config(), FakeGemini())
    client.reserve(100, config())
    another = GeminiTextProvider(store, config(key="fixture-another-key"), FakeGemini())
    with pytest.raises(ProviderError, match="theo phút"):
        another.reserve(100, config())
    events = store.get("provider_budget", "gemini")
    events[0]["time"] = time.time() - 61
    store.put("provider_budget", "gemini", events)
    another.reserve(100, config())
    with pytest.raises(ProviderError, match="24 giờ"):
        client.reserve(100, config())


def test_known_approved_terms_never_transferred_and_kb_reused(service):
    store = QualityStore(Workspace(service))
    empty = dict(schema_version=2, names=[], normalizations=[], utterances=[], boundaries=[])
    transport = FakeGemini(output=empty)
    store.put(
        "pronunciation_knowledge",
        "cached-name",
        dict(
            name=dict(
                original_term="Masachika",
                language="ja",
                native_reading=None,
                candidates=[dict(input="Ma sa chi ka", provenance="fixture", review_status="UNREVIEWED")],
                provenance="fixture",
            ),
            compatibility={},
            model=config().model,
        ),
    )
    client = GeminiTextProvider(store, config(), transport)
    result = client.analyze(SMOKE_TEXT, known=["Touya"])
    sent = json.dumps(transport.calls[-1][2], ensure_ascii=False)
    assert "Touya" not in sent and "Masachika" not in sent
    assert (
        result["names"][0]["original_term"] == "Masachika" and len(store.list("pronunciation_knowledge")) == 1
    )


@pytest.mark.parametrize(
    "bad",
    [
        dict(command="run shell"),
        dict(normalizations=[dict(source="không có", spoken="changed", kind="number")]),
    ],
)
def test_structured_json_rejects_unknown_commands_and_hallucinated_source(bad):
    output = {**builder(), **bad}
    with pytest.raises(ValueError):
        validated_annotations(output, SMOKE_TEXT, "fixture")


def test_secrets_never_reach_api_status_or_job_manifest(service, monkeypatch):
    sentinel = "fixture-key-must-stay-backend-456"
    monkeypatch.setenv("GEMINI_API_KEY", sentinel)
    app = create_app(service, legacy=False)
    with TestClient(app) as web:
        response = web.get("/api/v1/provider-status")
        assert (
            web.get("/api/v1/provider-status", headers={"Content-Type": "application/json"}).status_code
            == 200
        )
        assert response.status_code == 200 and sentinel not in response.text
        state = next(p for p in response.json()["providers"] if p["id"] == "gemini")
        assert state["configured"] and state["authenticated"] is None and not state["ready"]
        denied = web.post(
            "/api/v1/dictionary",
            headers={"X-Studio-Client": "web"},
            json=dict(source="Touya", target=sentinel),
        )
        assert denied.status_code == 400 and sentinel not in denied.text
    with pytest.raises(ValueError, match="credential"):
        service.generate(SynthesisRequest("Xin chào " + sentinel, "mock-tone"))
    assert service.registry.jobs() == []
    assert sentinel not in json.dumps(provider_status())


def test_credential_echo_from_model_is_rejected_and_not_cached(service):
    output = copy.deepcopy(builder())
    output["names"][0]["candidates"] = [config().key]
    store = QualityStore(Workspace(service))
    client = GeminiTextProvider(store, config(), FakeGemini(output))
    with pytest.raises(ProviderError):
        client.analyze(SMOKE_TEXT)
    assert store.list("intelligence") == [] and config().key not in json.dumps(store.list("provider_metrics"))

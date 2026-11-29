import json
import subprocess

import pytest

from voice_studio.environment import inspect_environment, read_requirements


def test_exact_hash_lock_parsing_and_repeat_inspection_without_installer(tmp_path, monkeypatch):
    lock = tmp_path / "requirements.txt"
    lock.write_text("package_name==1.2 --hash=sha256:" + "a" * 64 + "\n", encoding="utf-8")
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(
            command,
            0,
            json.dumps({"python": "3.11.9", "executable": "fixture", "packages": {"package-name": "1.2"}}),
            "",
        )

    monkeypatch.setattr(subprocess, "run", run)
    assert inspect_environment("python", lock)["ready"]
    assert inspect_environment("python", lock)["ready"]
    assert len(calls) == 2
    assert all(command[1:3] == ["-I", "-c"] for command in calls)


@pytest.mark.parametrize("text", ["numpy>=1", "", "numpy==1; platform_system=='Windows'"])
def test_reproducibility_rejects_floating_or_ambiguous_lock(tmp_path, text):
    lock = tmp_path / "requirements.txt"
    lock.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError):
        read_requirements(lock)

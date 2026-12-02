import hashlib
import json
import os
import shutil
from contextlib import contextmanager
from pathlib import Path

import psutil

from .config import Settings


def sha256(path: Path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def directory_bytes(path: Path):
    total = 0
    pending = [path]
    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                if entry.is_dir(follow_symlinks=False):
                    pending.append(entry.path)
                elif entry.is_file(follow_symlinks=False):
                    total += entry.stat(follow_symlinks=False).st_size
    return total


def process_identity(pid=None):
    process = psutil.Process(pid or os.getpid())
    return {"pid": process.pid, "created": process.create_time()}


def process_alive(identity):
    try:
        process = psutil.Process(identity["pid"])
        return abs(process.create_time() - identity["created"]) < 0.01 and process.is_running()
    except (psutil.Error, TypeError, KeyError):
        return False


def stop_process_tree(identity):
    """Terminate only a process with a matching PID *and* birth time (never PID alone)."""
    if not process_alive(identity):
        return
    process = psutil.Process(identity["pid"])
    children = process.children(recursive=True)
    for child in reversed(children):
        try:
            child.kill()
        except psutil.NoSuchProcess:
            pass
    try:
        process.kill()
    except psutil.NoSuchProcess:
        pass
    psutil.wait_procs([process, *children], timeout=5)


def _phase4_budget(settings, history):
    """Read an explicitly activated Owner grant; never create or renew it on startup."""
    path = settings.assets / "state/phase4-budget.json"
    if not path.exists():
        return None
    grant = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(grant, dict):
        raise ValueError("Invalid Owner Phase 4 storage authorization")
    expected_history = {name: row["sha256"] for name, row in history.items()}
    if set(expected_history) != {"phase2-budget.json", "phase3-budget.json"}:
        raise ValueError("Phase 4 requires both preserved historical ledgers")
    previous_ceiling = min(row["ceiling"] for row in history.values())
    if (
        type(grant.get("schema_version")) is not int
        or grant["schema_version"] != 1
        or grant.get("phase") != "4"
        or grant.get("authorization_id") != "owner-phase4-integration-release-20261202"
        or grant.get("historical_ledgers") != expected_history
        or type(grant.get("previous_ceiling_bytes")) is not int
        or grant["previous_ceiling_bytes"] != previous_ceiling
        or type(grant.get("activation_assets_bytes")) is not int
        or not 0 <= grant["activation_assets_bytes"] <= previous_ceiling
        or type(grant.get("additional_limit_bytes")) is not int
        or not 0 < grant["additional_limit_bytes"] <= 4 * 1024**3
        or type(grant.get("minimum_free_bytes")) is not int
        or grant["minimum_free_bytes"] < 10 * 1024**3
    ):
        raise ValueError("Invalid or changed Owner Phase 4 storage authorization")
    return grant


def preflight(settings: Settings, expected_bytes: int):
    if type(expected_bytes) is not int or expected_bytes < 0:
        raise ValueError("Unknown download size; review metadata first")
    settings.prepare()
    used = directory_bytes(settings.assets)
    free = shutil.disk_usage(settings.assets).free
    if used + expected_bytes > settings.storage_budget:
        raise OSError("25 GiB configured resource budget would be exceeded")
    result = {"assets_logical_bytes": used, "free_bytes": free, "planned_bytes": expected_bytes}
    history = {}
    for phase, cap in ((2, 5), (3, 3)):
        ledger = settings.assets / f"state/phase{phase}-budget.json"
        if not ledger.exists():
            continue
        encoded = ledger.read_bytes()
        budget = json.loads(encoded)
        limit = budget["additional_limit_bytes"]
        baseline = budget["baseline_assets_bytes"]
        if (
            type(limit) is not int
            or not 0 < limit <= cap * 1024**3
            or type(baseline) is not int
            or baseline < 0
        ):
            raise ValueError(f"Invalid Phase {phase} resource cap")
        history[ledger.name] = dict(sha256=hashlib.sha256(encoded).hexdigest(), ceiling=baseline + limit)
        result.update({f"phase{phase}_growth_bytes": used - baseline, f"phase{phase}_limit_bytes": limit})
    grant = _phase4_budget(settings, history)
    reserve = max(settings.min_free, grant["minimum_free_bytes"]) if grant else settings.min_free
    if free - expected_bytes < reserve:
        raise OSError("Configured disk free-space reserve would be violated")
    if grant:
        ceiling = grant["previous_ceiling_bytes"] + grant["additional_limit_bytes"]
        if used + expected_bytes > ceiling:
            raise OSError("Phase 4 approved additional resource limit (4 GiB) would be exceeded")
        result.update(
            active_budget_phase="4",
            phase4_ceiling_bytes=ceiling,
            phase4_additional_limit_bytes=grant["additional_limit_bytes"],
            phase4_remaining_bytes=ceiling - used,
            historical_ledgers_superseded=True,
            minimum_free_bytes=reserve,
        )
    else:
        for name, row in history.items():
            if used + expected_bytes > row["ceiling"]:
                phase = int(name[5])
                raise OSError(f"Phase {phase} additional resource limit would be exceeded")
    return result


@contextmanager
def exclusive_lock(path: Path):
    """Nonblocking OS lock, automatically released after process termination."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as stream:
        stream.seek(0, os.SEEK_END)
        if stream.tell() == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        if os.name == "nt":
            import msvcrt

            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise RuntimeError("Another local generation/install is active; try again later") from exc
        else:
            import fcntl

            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise RuntimeError("Another local generation/install is active; try again later") from exc
        try:
            yield
        finally:
            stream.seek(0)
            if os.name == "nt":
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream, fcntl.LOCK_UN)

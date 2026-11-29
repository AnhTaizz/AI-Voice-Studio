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


def preflight(settings: Settings, expected_bytes: int):
    if expected_bytes < 0:
        raise ValueError("Unknown download size; review metadata first")
    settings.prepare()
    used = directory_bytes(settings.assets)
    free = shutil.disk_usage(settings.assets).free
    if used + expected_bytes > settings.storage_budget:
        raise OSError("25 GiB configured resource budget would be exceeded")
    if free - expected_bytes < settings.min_free:
        raise OSError("Configured disk free-space reserve would be violated")
    result = {"assets_logical_bytes": used, "free_bytes": free, "planned_bytes": expected_bytes}
    ledger = settings.assets / "state/phase2-budget.json"
    if ledger.exists():
        budget = json.loads(ledger.read_text(encoding="utf-8"))
        limit = budget["additional_limit_bytes"]
        if not 0 < limit <= 5 * 1024**3:
            raise ValueError("Invalid Phase 2 resource cap")
        growth = used - budget["baseline_assets_bytes"]
        if growth + expected_bytes > limit:
            raise OSError("Phase 2 additional resource limit (5 GiB) would be exceeded")
        result.update(phase2_growth_bytes=growth, phase2_limit_bytes=limit)
    phase3 = settings.assets / "state/phase3-budget.json"
    if phase3.exists():
        budget = json.loads(phase3.read_text(encoding="utf-8"))
        limit = budget["additional_limit_bytes"]
        if not 0 < limit <= 3 * 1024**3:
            raise ValueError("Invalid Phase 3 resource cap")
        growth = used - budget["baseline_assets_bytes"]
        if growth + expected_bytes > limit:
            raise OSError("Phase 3 additional resource limit (3 GiB) would be exceeded")
        result.update(phase3_growth_bytes=growth, phase3_limit_bytes=limit)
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

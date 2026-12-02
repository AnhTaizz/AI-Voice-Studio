"""Durable same-volume publication. A partial file is never a final artifact."""

import json
import os
import shutil
import uuid


def atomic_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".part")
    if os.name == "nt" and len(str(temporary.absolute())) >= 248:
        # Python's Win32 file APIs require an extended path for deep corpus snapshots.
        from pathlib import Path

        absolute = str(temporary.absolute())
        temporary = Path(
            chr(92) * 2 + "?" + chr(92) + absolute
            if not absolute.startswith(chr(92) * 2)
            else chr(92) * 2 + "?" + chr(92) + "UNC" + chr(92) + absolute[2:]
        )
    try:
        with temporary.open("w", encoding="utf-8", newline="") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def write_json(path, value):
    atomic_text(path, json.dumps(value, ensure_ascii=False, indent=2))


def atomic_copy(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + "." + uuid.uuid4().hex + ".part")
    try:
        with source.open("rb") as src, temporary.open("wb") as dst:
            shutil.copyfileobj(src, dst)
            dst.flush()
            os.fsync(dst.fileno())
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)

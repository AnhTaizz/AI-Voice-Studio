"""Dependency inspection uses only stdlib, including before an app environment exists."""

import argparse
import json
import re
import subprocess
from pathlib import Path


def read_requirements(path):
    expected = {}
    text = Path(path).read_text(encoding="utf-8").replace("\\\n", " ")
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        match = re.match(r"^([\w.-]+)==([^\s;]+)(?:\s+--hash=sha256:[a-f0-9]{64})*$", line)
        if not match:
            raise ValueError(f"Dependency must be exactly pinned: {line}")
        expected[re.sub(r"[-_.]+", "-", match[1]).lower()] = match[2]
    if not expected:
        raise ValueError("Empty dependency lock")
    return expected


def inspect_environment(python, lock):
    expected = read_requirements(lock)
    script = (
        "import importlib.metadata as m,json,re,sys; "
        "print(json.dumps({'python':sys.version.split()[0],'executable':sys.executable,"
        "'packages':{re.sub(r'[-_.]+','-',d.metadata['Name']).lower():d.version for d in m.distributions()}}))"
    )
    process = subprocess.run(
        [str(python), "-I", "-c", script], capture_output=True, text=True, encoding="utf-8", timeout=30
    )
    if process.returncode:
        return {"ready": False, "error": process.stderr, "lock": str(lock)}
    actual = json.loads(process.stdout)
    mismatches = {
        name: {"expected": version, "actual": actual["packages"].get(name)}
        for name, version in expected.items()
        if actual["packages"].get(name) != version
    }
    supported = actual["python"].startswith("3.11.")
    return {
        "ready": not mismatches and supported,
        "python": actual["python"],
        "executable": actual["executable"],
        "mismatches": mismatches,
        "unexpected_packages": sorted(actual["packages"].keys() - expected.keys()),
        "lock": str(lock),
        "expected_packages": len(expected),
        "locked_platform": "Windows CPython 3.11",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--python", required=True)
    parser.add_argument("--lock", required=True)
    args = parser.parse_args()
    result = inspect_environment(args.python, args.lock)
    print(json.dumps(result, indent=2))
    return 0 if result["ready"] else 2


if __name__ == "__main__":
    raise SystemExit(main())

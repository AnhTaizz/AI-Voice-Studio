"""Explicit manual-host preparation of the single reviewed public GPU bundle."""

import argparse
import importlib.metadata
import urllib.parse
import urllib.request
from pathlib import Path

from .artifacts import atomic_copy
from .config import Settings
from .model_manager import _download
from .remote_contract import verify_assets
from .remote_service import gpu_profile
from .resources import exclusive_lock, preflight, sha256


def prepare_assets(root, *, download=False):
    profile = gpu_profile()
    root = Path(root).resolve()
    repo = Path(__file__).resolve().parents[2]
    if root == repo or repo in root.parents:
        raise ValueError("GPU assets must stay outside the source repository")
    settings = Settings(root)
    pending = [
        f
        for f in profile["files"]
        if not (root / f["name"]).is_file()
        or (root / f["name"]).stat().st_size != f["bytes"]
        or sha256(root / f["name"]) != f["sha256"]
    ]
    preflight(settings, sum(f["bytes"] for f in pending))
    with exclusive_lock(settings.assets / "gpu-assets.lock"):
        for entry in profile["files"]:
            target = settings.assets / entry["name"]
            if (
                target.is_file()
                and target.stat().st_size == entry["bytes"]
                and sha256(target) == entry["sha256"]
            ):
                continue
            if target.exists():
                raise ValueError("Unrecognized/corrupt existing asset retained; choose a fresh GPU directory")
            if entry["source"] == "installed-sdk-3.8.5":
                source = Path(
                    importlib.metadata.distribution("vieneu").locate_file(
                        "vieneu/assets/voices_v3_turbo.json"
                    )
                )
                if sha256(source) != entry["sha256"]:
                    raise ValueError("Installed preset identity differs")
                atomic_copy(source, target)
            elif download:
                target.parent.mkdir(parents=True, exist_ok=True)
                url = (
                    "https://huggingface.co/"
                    + entry["source"]
                    + "/resolve/"
                    + entry["revision"]
                    + "/"
                    + urllib.parse.quote(entry["remote"], safe="/")
                )
                _download(target, entry, url, urllib.request.urlopen)
            else:
                raise ValueError(
                    "Missing reviewed public asset; downloads require explicit manual flag: " + entry["name"]
                )
    verify_assets(settings.assets, profile)
    return dict(status="ASSETS_VERIFIED_NOT_GPU_READY", bytes=sum(f["bytes"] for f in profile["files"]))


def main():
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--download-reviewed-public-assets", action="store_true")
    args = parser.parse_args()
    print(json.dumps(prepare_assets(args.directory, download=args.download_reviewed_public_assets)))


if __name__ == "__main__":
    main()

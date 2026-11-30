"""Isolated Kaggle SDK transport. Only explicit operations; no import-time network."""

import argparse
import hashlib
import importlib.metadata
import json
import logging
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

from .dotenv import reject_credentials


def download_verified(url, target, digest=None, *, limit=256 * 1024**2):
    """Persist partial bytes; Range when supported, restart safely on HTTP 200."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise ValueError("Unsafe artifact URL")
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)

    def sha(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()

    if target.is_file() and digest and sha(target) == digest:
        return dict(bytes=target.stat().st_size, reused=True)
    partial = target.with_suffix(target.suffix + ".part")
    if digest and partial.is_file() and sha(partial) == digest:
        partial.replace(target)
        return dict(bytes=target.stat().st_size, reused=True)
    if digest and partial.is_file() and partial.stat().st_size >= limit:
        partial.replace(partial.with_name(partial.name + ".corrupt-" + str(time.time_ns())))
    offset = partial.stat().st_size if partial.is_file() else 0
    headers = {"Range": f"bytes={offset}-"} if offset else {}
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as response:
        resumed = bool(offset and response.status == 206)
        if resumed and not response.headers.get("Content-Range", "").startswith(f"bytes {offset}-"):
            raise ValueError("Invalid artifact Range response")
        size = offset if resumed else 0
        with partial.open("ab" if resumed else "wb") as stream:
            while chunk := response.read(1024**2):
                size += len(chunk)
                if size > limit:
                    raise ValueError("Artifact exceeds download limit")
                stream.write(chunk)
            stream.flush()
            os.fsync(stream.fileno())
    if digest and sha(partial) != digest:
        partial.replace(partial.with_name(partial.name + ".corrupt-" + str(time.time_ns())))
        raise ValueError("Downloaded artifact checksum mismatch; partial retained")
    partial.replace(target)
    return dict(bytes=size, reused=False)


def operate(operation, payload):
    from kagglesdk import KaggleClient
    from kagglesdk.kernels.types.kernels_api_service import (
        ApiGetAcceleratorQuotaStatisticsRequest,
        ApiGetKernelRequest,
        ApiGetKernelSessionStatusRequest,
        ApiListKernelSessionOutputRequest,
        ApiSaveKernelRequest,
    )
    from kagglesdk.security.types.oauth_service import IntrospectTokenRequest

    if importlib.metadata.version("kagglesdk") != "0.1.38" or importlib.metadata.version("kaggle") != "2.2.5":
        raise ValueError("Pinned Kaggle CLI/SDK environment required")
    token = os.environ.get("KAGGLE_API_TOKEN", "").strip()
    expected = os.environ.get("KAGGLE_USERNAME", "").strip()
    if not token or not re.fullmatch(r"[a-zA-Z0-9_-]{3,40}", expected):
        raise ValueError("Kaggle API token/username not configured")
    with KaggleClient(api_token=token) as client:
        # SDK uses a plain requests session (no automatic save-kernel retries).
        if operation == "auth":
            req = IntrospectTokenRequest()
            req.token = token
            auth = client.security.oauth_client.introspect_token(req)
            if not auth.active or auth.username.casefold() != expected.casefold():
                raise ValueError("Kaggle token inactive or username mismatch")
            quota = client.kernels.kernels_api_client.get_accelerator_quota_statistics(
                ApiGetAcceleratorQuotaStatisticsRequest()
            )
            q = quota.gpu_quota

            def sec(value):
                return value.total_seconds() if value is not None else None

            return dict(
                username=auth.username,
                authenticated=True,
                checked=time.time(),
                quota=dict(
                    used_seconds=sec(q.time_used),
                    reserved_seconds=sec(q.time_reserved),
                    total_seconds=sec(q.total_time_allowed),
                    minimum_seconds=sec(q.minimum_time_allowed),
                    pay_to_scale_enabled=q.is_pay_to_scale_enabled,
                ),
                refresh_time=quota.quota_refresh_time.isoformat() if quota.quota_refresh_time else None,
            )
        slug = payload["slug"].removeprefix("https://www.kaggle.com/code/").removeprefix("/code/")
        if not re.fullmatch(re.escape(expected.lower()) + r"/[a-z0-9-]{5,80}", slug):
            raise ValueError("Kaggle notebook identity mismatch")
        owner, name = slug.split("/")
        version = payload.get("version")
        if operation == "submit":
            source = Path(payload["notebook"]).read_text(encoding="utf-8")
            reject_credentials(source)
            if len(source.encode()) > 2 * 1024**2:
                raise ValueError("Minimal notebook exceeds 2 MiB")
            req = ApiSaveKernelRequest()
            req.slug, req.new_title = slug, payload["title"]
            req.text, req.language, req.kernel_type = source, "python", "notebook"
            req.is_private, req.enable_internet, req.enable_gpu = True, True, True
            req.enable_tpu = False
            req.machine_shape = "NvidiaTeslaT4"
            req.session_timeout_seconds = 1800
            req.docker_image_pinning_type = "original"
            result = client.kernels.kernels_api_client.save_kernel(req)
            if result.error:
                reject_credentials(result.error)
                raise ValueError("Kaggle rejected private notebook: " + result.error[:300])
            if result.ref.removeprefix("/code/").removeprefix("https://www.kaggle.com/code/") != slug:
                raise ValueError("Acknowledged Kaggle notebook differs from reserved identity")
            return dict(slug=slug, version=result.version_number, kernel_id=result.kernel_id)
        if type(version) is not int or version < 1:
            raise ValueError("Pinned Kaggle notebook version required")
        req = ApiGetKernelRequest()
        req.user_name, req.kernel_slug, req.version_label = owner, name, f"v{version}"
        kernel = client.kernels.kernels_api_client.get_kernel(req)
        metadata = kernel.metadata
        if not metadata.is_private:
            raise ValueError("Notebook privacy invariant failed")
        if operation == "status":
            req = ApiGetKernelSessionStatusRequest()
            req.user_name, req.kernel_slug, req.version_label = owner, name, f"v{version}"
            state = client.kernels.kernels_api_client.get_kernel_session_status(req)
            reject_credentials(state.failure_message)
            return dict(
                status=state.status.name,
                failure=state.failure_message[:500],
                is_private=True,
                docker_image=metadata.docker_image,
                machine_shape=metadata.machine_shape,
                source_sha256=hashlib.sha256(
                    "\n".join(
                        "".join(c["source"]) if isinstance(c["source"], list) else c["source"]
                        for c in json.loads(kernel.blob.source)["cells"]
                        if c["cell_type"] == "code"
                    )
                    .strip()
                    .encode()
                ).hexdigest(),
                checked=time.time(),
            )
        if operation != "download":
            raise ValueError("Unsupported explicit Kaggle operation")
        req = ApiListKernelSessionOutputRequest()
        req.user_name, req.kernel_slug, req.version_label, req.page_size = owner, name, f"v{version}", 100
        files = client.kernels.kernels_api_client.list_kernel_session_output(req).files
        urls = {f.file_name: f.url for f in files}
        root = Path(payload["directory"])
        manifest_name = "voice-output/delivery-manifest.json"
        if manifest_name not in urls:
            raise ValueError("Notebook has no completed delivery manifest; inspect remote status/logs")
        download_verified(urls[manifest_name], root / "delivery-manifest.json", limit=128 * 1024)
        manifest = json.loads((root / "delivery-manifest.json").read_text(encoding="utf-8"))
        if manifest["request_sha256"] != payload["request_sha256"] or len(manifest["files"]) > 30:
            raise ValueError("Remote delivery identity/size mismatch")
        if (
            any(type(v.get("bytes")) is not int or v["bytes"] < 0 for v in manifest["files"].values())
            or sum(v["bytes"] for v in manifest["files"].values()) > 256 * 1024**2
        ):
            raise ValueError("Remote output exceeds total transfer budget")
        downloaded = []
        for name, entry in manifest["files"].items():
            if not re.fullmatch(r"[a-zA-Z0-9_.-]{1,100}", name) or not re.fullmatch(
                "[a-f0-9]{64}", entry["sha256"]
            ):
                raise ValueError("Unsafe output filename/checksum")
            key = "voice-output/" + name
            if key not in urls:
                raise ValueError("Incomplete Kaggle output listing")
            downloaded.append(
                download_verified(urls[key], root / name, entry["sha256"], limit=entry["bytes"])
            )
        return dict(
            downloaded_files=len(downloaded),
            bytes=sum(r["bytes"] for r in downloaded),
            reused=sum(r["reused"] for r in downloaded),
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["auth", "submit", "status", "download"])
    parser.add_argument("payload", type=Path)
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    try:
        result = operate(args.operation, json.loads(args.payload.read_text(encoding="utf-8")))
        print(json.dumps(dict(ok=True, result=result)))
    except Exception as error:
        # Never serialize requests, headers, signed URLs or exception bodies.
        print(
            json.dumps(
                dict(
                    ok=False,
                    error_type=type(error).__name__,
                    http_status=getattr(getattr(error, "response", None), "status_code", None),
                )
            )
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()

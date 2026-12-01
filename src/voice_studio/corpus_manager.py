"""Engine-independent corpus signals, immutable recuts and portable reviewed exports.
No model, ASR, automatic transcript approval or training execution.
"""

import json
import math
import sys
import wave
import zipfile
from array import array
from pathlib import Path

from .artifacts import write_json
from .resources import exclusive_lock, preflight, sha256


def frames(path):
    with wave.open(str(path), "rb") as audio:
        rate = audio.getframerate()
        if audio.getnchannels() != 1 or audio.getsampwidth() != 2:
            raise ValueError("Corpus signal analysis requires mono PCM16")
        step = max(1, rate // 50)
        while data := audio.readframes(step):
            samples = array("h", data)
            if sys.byteorder != "little":
                samples.byteswap()
            rms = math.sqrt(sum(s * s for s in samples) / len(samples)) / 32768
            crossings = sum((a < 0) != (b < 0) for a, b in zip(samples, samples[1:]))
            yield len(samples) / rate, 20 * math.log10(max(rms, 1e-6)), crossings / max(1, len(samples) - 1)


def signal_summary(path):
    rows = list(frames(path))
    levels = sorted(v[1] for v in rows)
    floor = levels[int((len(levels) - 1) * 0.1)]
    high = levels[int((len(levels) - 1) * 0.9)]
    crossing = sum(v[2] for v in rows) / len(rows)
    suspected = floor > -35 and crossing > 0.3
    return dict(
        noise_floor_proxy_dbfs=round(floor, 2),
        dynamic_range_proxy_db=round(high - floor, 2),
        zero_crossing_proxy=round(crossing, 4),
        noise_status="POSSIBLE_NOISE_REVIEW" if suspected else "MANUAL_LISTENING_REQUIRED",
        noise_is_heuristic=True,
        noise_limits="Energy/ZCR proxy cannot establish SNR, speech, speaker count or absence of noise",
    )


def proposals(path, body):
    from .custom_voices import digest

    options = dict(
        threshold_dbfs=-40, silence_seconds=0.35, min_seconds=1, max_seconds=15, padding_seconds=0.08
    )
    if set(body) - set(options):
        raise ValueError("Unknown silence segmentation option")
    options.update(body)
    limits = dict(
        threshold_dbfs=(-60, -20),
        silence_seconds=(0.15, 2),
        min_seconds=(0.2, 15),
        max_seconds=(1, 120),
        padding_seconds=(0, 0.25),
    )
    for key, (low, high) in limits.items():
        value = options[key]
        if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
            raise ValueError("Invalid segmentation " + key)
    if options["min_seconds"] >= options["max_seconds"]:
        raise ValueError("Minimum clip duration must be less than maximum")
    position, quiet_start, silences = 0.0, None, []
    for duration, level, _ in frames(path):
        if level < options["threshold_dbfs"]:
            quiet_start = position if quiet_start is None else quiet_start
        elif quiet_start is not None:
            if position - quiet_start >= options["silence_seconds"]:
                silences.append((quiet_start, position))
            quiet_start = None
        position += duration
    if quiet_start is not None and position - quiet_start >= options["silence_seconds"]:
        silences.append((quiet_start, position))
    regions, start = [], 0.0
    pad = options["padding_seconds"]
    for a, b in silences:
        if a > start:
            regions.append((start, min(position, a + pad)))
        start = max(0, b - pad)
    if start < position and not (silences and silences[-1][1] >= position - 0.001):
        regions.append((start, position))
    ranges, skipped = [], 0
    for a, b in regions:
        if b - a < options["min_seconds"]:
            skipped += 1
            continue
        count = math.ceil((b - a) / options["max_seconds"])
        # Equal pieces avoid leaving a tiny final clip. Forced cuts are explicitly marked.
        for n in range(count):
            ranges.append(
                dict(
                    start=round(a + (b - a) * n / count, 3),
                    end=math.floor((a + (b - a) * (n + 1) / count) * 1000) / 1000,
                    forced_cut=count > 1,
                )
            )
    if len(ranges) > 200:
        raise ValueError("More than 200 suggestions; use a longer silence threshold")
    return dict(
        version="energy-silence-v1",
        options=options,
        audio_sha256=sha256(path),
        duration_seconds=round(position, 3),
        ranges=ranges,
        skipped_short_regions=skipped,
        proposal_sha256=digest(dict(options=options, ranges=ranges)),
        automatic_approval=False,
        asr_performed=False,
    )


def reviewed(row):
    import hashlib

    receipt = row.get("review", {})
    return bool(
        not row.get("superseded_by")
        and row.get("quality_status") == "OWNER_APPROVED"
        and row.get("transcript", "").strip()
        and receipt.get("audio_sha256") == row["audio_sha256"]
        and receipt.get("transcript_sha256") == hashlib.sha256(row["transcript"].encode()).hexdigest()
        and receipt.get("version") == row.get("version", 1)
    )


def approved_duration(clips):
    by_source = {}
    for row in clips:
        if reviewed(row):
            by_source.setdefault(row["source_audio_sha256"], []).append((row["start"], row["end"]))
    total = 0.0
    for ranges in by_source.values():
        end = -1.0
        for a, b in sorted(ranges):
            total += max(0, b - max(a, end))
            end = max(end, b)
    return total


def export_dataset(corpus, key, version):
    from .custom_voices import digest

    snapshot_path = corpus.dataset_path(key, version)
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    if not snapshot["clips"] or any(not reviewed(c) for c in snapshot["clips"]):
        raise ValueError("Training export requires a snapshot containing only explicitly reviewed clips")
    # Unite raw recordings sharing exact clip PCM, so deduplication cannot leak across splits.
    parents = {c["source_audio_sha256"]: c["source_audio_sha256"] for c in snapshot["clips"]}

    def group(source):
        while parents[source] != source:
            source = parents[source]
        return source

    seen = {}
    for clip in snapshot["clips"]:
        source = clip["source_audio_sha256"]
        prior = seen.setdefault(clip["audio_sha256"], source)
        a, b = group(prior), group(source)
        parents[max(a, b)] = min(a, b)
    groups = sorted({group(s) for s in parents}, key=lambda s: digest(dict(seed="corpus-split-v1", source=s)))
    split = dict.fromkeys(groups, "train")
    warnings = ["Session/correlation grouping and legal training clearance still require Owner review"]
    if len(groups) >= 3:
        n = max(1, len(groups) // 10)
        split.update({s: "validation" for s in groups[:n]})
        split.update({s: "test" for s in groups[n : 2 * n]})
    else:
        warnings.append("INSUFFICIENT_INDEPENDENT_SOURCES: validation/test intentionally empty")
    entries, files, labels, duplicate_ids = [], {}, {}, []
    for row in snapshot["clips"]:
        label = (row["transcript"], row.get("language", "und"), row.get("style", ""))
        if row["audio_sha256"] in labels:
            if labels[row["audio_sha256"]] != label:
                raise ValueError("Identical clip audio has conflicting labels; review corpus before export")
            duplicate_ids.append(row["id"])
            continue
        labels[row["audio_sha256"]] = label
        path = corpus.settings.assets / row["path"]
        name = "audio/" + row["audio_sha256"] + ".wav"
        files[name] = path
        entries.append(
            dict(
                id=row["id"],
                file=name,
                audio_sha256=row["audio_sha256"],
                source_sha256=row["source_audio_sha256"],
                source_start=row["start"],
                source_end=row["end"],
                speaker_id=row.get("speaker_id", key),
                language=row.get("language", "und"),
                style=row.get("style", ""),
                transcript=row["transcript"],
                transcript_origin=row.get("transcript_origin", {"kind": "manual_legacy"}),
                transcript_timestamps=row.get("transcript_timestamps", []),
                alignment_status=row.get("alignment_status", "OWNER_LISTENING_ONLY_NOT_FORCE_ALIGNED"),
                duration_seconds=row["duration"],
                sample_rate=row["sample_rate"],
                split=split[group(row["source_audio_sha256"])],
                quality=row["quality"],
                review=row["review"],
            )
        )
    total = sum(p.stat().st_size for p in files.values())
    if total > 256 * 1024**2 or len(entries) > 1000:
        raise ValueError("Portable export limit is 256 MiB / 1000 clips; create smaller reviewed snapshots")
    manifest = dict(
        version=1,
        format="voice-corpus-portable-v1",
        corpus_version=version,
        voice_id=key,
        engine_independent=True,
        clips=entries,
        duplicate_clip_ids_skipped=duplicate_ids,
        rights=snapshot["rights"],
        training_authorized=False,
        training_ready=False,
        split_policy=dict(
            version="source-group-v1",
            seed="corpus-split-v1",
            group_by="original_recording_sha256_or_exact_clip_pcm",
            groups=len(groups),
        ),
        warnings=warnings,
        training_contract=dict(
            model_revision=None,
            configuration=None,
            adapter_registry=None,
            checkpoint_resume="NOT_RUN; full state must include optimizer/scheduler/RNG/data cursor",
            evaluation_corpus_version=None,
            safe_loader_required=True,
        ),
    )
    manifest["manifest_sha256"] = digest(manifest)
    folder = snapshot_path.parent / "portable"
    with exclusive_lock(corpus.settings.assets / "locks/voices" / (key + "-export.lock")):
        receipt_path = folder / "receipt.json"
        if receipt_path.exists():
            return verify_export(corpus, key, version)
        preflight(corpus.settings, total + 4 * 1024**2)
        folder.mkdir(exist_ok=True)
        package = folder / "dataset.zip"
        pending = folder / "dataset.zip.pending"
        write_json(folder / "manifest.json", manifest)
        with zipfile.ZipFile(pending, "w", compression=zipfile.ZIP_STORED) as archive:
            archive.write(folder / "manifest.json", "manifest.json")
            archive.writestr(
                "metadata.jsonl", "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in entries)
            )
            for name, path in files.items():
                if sha256(path) != Path(name).stem:
                    raise ValueError("Corpus WAV changed during export")
                archive.write(path, name)
        pending.replace(package)
        receipt = dict(
            corpus_version=version,
            manifest_sha256=manifest["manifest_sha256"],
            manifest_file_sha256=sha256(folder / "manifest.json"),
            package_sha256=sha256(package),
            package_bytes=package.stat().st_size,
            clips=len(entries),
            audio_seconds=sum(c["duration_seconds"] for c in entries),
            training_authorized=False,
        )
        write_json(receipt_path, receipt)
        return receipt


def verify_export(corpus, key, version):
    from .custom_voices import digest

    folder = corpus.dataset_path(key, version).parent / "portable"
    receipt = json.loads((folder / "receipt.json").read_text(encoding="utf-8"))
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    content = {k: v for k, v in manifest.items() if k != "manifest_sha256"}
    if (
        receipt["corpus_version"] != version
        or manifest["corpus_version"] != version
        or digest(content) != receipt["manifest_sha256"]
        or sha256(folder / "manifest.json") != receipt["manifest_file_sha256"]
        or sha256(folder / "dataset.zip") != receipt["package_sha256"]
    ):
        raise ValueError("Portable dataset checksum/identity changed")
    return receipt

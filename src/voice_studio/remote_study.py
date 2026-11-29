"""New GPU cohorts of saved quality studies. Original CPU studies stay immutable."""

import copy
import time

from .quality_service import QualityStudio, generation_template, substitute
from .remote_service import execution_for
from .resources import exclusive_lock
from .text_intelligence import STARTER_NAMES
from .voice_direction import normalize_punctuation
from .workspace import fingerprint


def prepare_study(remote, director, source_id):
    source = remote.store.get("run", source_id)
    if "configuration" not in source:
        first = next((v["project_id"] for v in source["variants"] if v.get("project_id")), None)
        if not first:
            raise ValueError("Legacy study has no frozen production identity; explicit new baseline required")
        # Recover the legacy snapshot without mutating the source study or inventing a current identity.
        source["configuration"] = remote.w.get(first)["configuration"]
    if (
        source["kind"] not in ("benchmark", "sampling", "storytelling")
        or source["configuration"]["model"]["engine"] != "vieneu-turbo"
    ):
        raise ValueError("Select a saved Turbo A–E/sampling study")
    if generation_template(
        remote.w.snapshot(source["voice_id"], source["parameters"])
    ) != generation_template(source["configuration"]):
        raise ValueError("Saved study model/voice/runtime changed; explicit new baseline required")
    execution = execution_for(
        dict(study=source_id, source_config=source["configuration"], frozen_text=source["text_sha256"])
    )
    key = fingerprint(dict(remote_study=source_id, execution=execution))[:32]
    with exclusive_lock(remote.w.settings.assets / "locks/remote-study" / (key + ".lock")):
        try:
            return remote.store.get("run", key)
        except KeyError:
            pass
        run = copy.deepcopy(source)
        run.update(
            id=key,
            kind="remote_cohort",
            source_run_id=source_id,
            execution=execution,
            status="waiting_remote",
            created=time.time(),
            owner_review=None,
            error=None,
            transfers=[],
        )
        for variant in run["variants"]:
            label = variant["label"]
            variant.update(project_id=None, export=None, status="waiting_remote", metrics=None, error=None)
            if variant.get("reuse_label"):
                continue
            pid = fingerprint(dict(template=key, label=label))[:32]
            try:
                p = remote.w.get(pid)
            except KeyError:
                p = remote.w.create(
                    f"GPU template {key[:6]} · {label}",
                    run["text"],
                    run["voice_id"],
                    run["channel"],
                    limit=variant["limit"],
                    parameters=variant.get("parameters", run["parameters"]),
                    production_id=pid,
                    segmentation_policy=variant["segmentation"],
                    protected_terms=tuple(STARTER_NAMES),
                    pause=run["pause"],
                )
            mapping = {
                **run["baseline_dictionary"],
                **(run["experimental_dictionary"] if variant.get("dictionary") else {}),
            }
            for s in p["segments"]:
                s.update(
                    spoken=substitute(s["original"], mapping), dictionary_fingerprint=fingerprint(mapping)
                )
            remote.w.save(p)
            if variant.get("direction"):
                plan = director.create(director.binding(project_id=pid), "local")
                p = director.apply_to_project(plan["id"], pid)
                if any(
                    s["spoken"] != normalize_punctuation(substitute(s["original"], mapping))
                    for s in p["segments"]
                ):
                    raise ValueError("Dictionary changed; start a reviewed new study")
                variant["direction_plan_id"] = plan["id"]
            transfer = remote.prepare(
                pid, key + ":" + label, source_run_id=key, cohort_id=execution["cohort"]
            )
            variant.update(project_id=transfer["project_id"], transfer_id=transfer["id"])
            p["archived"] = True
            remote.w.save(p)
            run["transfers"].append(transfer["id"])
        remote.store.put("run", key, run)
        return run


def reconcile_study(remote, key):
    if not key:
        return
    with exclusive_lock(remote.w.settings.assets / "locks/remote-study" / (key + ".lock")):
        run = remote.store.get("run", key)
        quality = QualityStudio(remote.w, remote.store)
        for variant in run["variants"]:
            if variant["status"] == "succeeded":
                continue
            if variant.get("reuse_label"):
                base = next(v for v in run["variants"] if v["label"] == variant["reuse_label"])
                if base["status"] != "succeeded":
                    continue
                pid = fingerprint(dict(reuse=key, label=variant["label"]))[:32]
                p = quality.clone(base["project_id"], pid, f"GPU cohort {key[:6]} · {variant['label']}")
                variant["project_id"] = pid
            else:
                p = remote.w.get(variant["project_id"])
            if not all(remote.w.valid(s) for s in p["segments"]):
                continue
            # Reconcile immutable exports after a crash instead of producing another WAV.
            previous = [e for e in p["exports"] if e.get("assembly_policy") == variant["assembly_policy"]]
            if previous:
                e = previous[-1]
                root = remote.w.settings.assets / e["artifact"]
                import json

                from .resources import sha256

                if sha256(root / "narration.wav") != e["sha256"]:
                    raise ValueError("GPU cohort export corrupt")
                exported = dict(
                    audio=str(root / "narration.wav"),
                    manifest=json.loads((root / "manifest.json").read_text(encoding="utf-8")),
                )
            else:
                exported = remote.w.export(p["id"], run["pause"], variant["assembly_policy"])
            p = remote.w.get(p["id"])
            variant.update(
                status="succeeded",
                export=p["exports"][-1],
                metrics=quality.metrics(p, exported, bool(variant.get("reuse_label"))),
            )
        run["status"] = (
            "succeeded" if all(v["status"] == "succeeded" for v in run["variants"]) else "waiting_remote"
        )
        quality.save(run)

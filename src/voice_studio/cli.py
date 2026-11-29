import argparse
import json
import sys
from pathlib import Path

from .config import Settings
from .contracts import SynthesisRequest
from .model_manager import install_bundle, model_status, read_lock, register_model
from .production import ProductionService
from .resources import preflight


def main(argv=None):
    parser = argparse.ArgumentParser(prog="voice-studio")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor")
    commands.add_parser("init")
    install = commands.add_parser("install-model")
    install.add_argument("--model", default="vieneu-nano")
    health = commands.add_parser("model-status")
    health.add_argument("--model", default="vieneu-nano")
    register = commands.add_parser("register-model")
    register.add_argument("model")
    commands.add_parser("recover")
    discover = commands.add_parser("discover-voices")
    discover.add_argument("--model", default="vieneu-nano")
    compare = commands.add_parser("compare")
    compare.add_argument("--voices", nargs="+", required=True)
    compare.add_argument("--text-file", type=Path, required=True)
    corpus_benchmark = commands.add_parser("compare-benchmark")
    corpus_benchmark.add_argument(
        "--config", type=Path, default=Path(__file__).parents[2] / "config/phase2-benchmark.json"
    )
    previews = commands.add_parser("previews")
    previews.add_argument("--text-file", required=True, type=Path)
    benchmark = commands.add_parser("benchmark")
    benchmark.add_argument("--short-script", required=True, type=Path)
    benchmark.add_argument("--script", required=True, type=Path)
    jobs = commands.add_parser("jobs")
    jobs.add_argument("--job")
    retry = commands.add_parser("retry", aliases=["resume"])
    retry.add_argument("job")
    retry.add_argument("--no-cache", action="store_true")
    ui_command = commands.add_parser("ui")
    ui_command.add_argument("--legacy", action="store_true")
    commands.add_parser("web-ui")
    voices = commands.add_parser("voices")
    voices.add_argument("--query", default="")
    voices.add_argument("--favorites", action="store_true")
    favorite = commands.add_parser("favorite")
    favorite.add_argument("voice")
    favorite.add_argument("--unset", action="store_true")
    synth = commands.add_parser("generate")
    source = synth.add_mutually_exclusive_group(required=True)
    source.add_argument("--text")
    source.add_argument("--text-file", type=Path)
    synth.add_argument("--voice", default="nano-minh-quan")
    synth.add_argument("--provider", default="local")
    synth.add_argument("--speed", type=float)
    synth.add_argument("--seed", type=int)
    synth.add_argument("--no-cache", action="store_true")
    synth.add_argument("--job-id")
    args = parser.parse_args(argv)
    try:
        settings = Settings.from_env()
        settings.prepare()
        if args.command == "doctor":
            import platform

            import psutil

            result = {
                "python": sys.version,
                "platform": platform.platform(),
                "assets": str(settings.assets),
                "ram_total_bytes": psutil.virtual_memory().total,
                "ram_available_bytes": psutil.virtual_memory().available,
                "storage": preflight(settings, 0),
                "engine_python": str(settings.engine_python),
            }
        elif args.command == "install-model":
            manifest = read_lock(args.model)
            result = {"model_directory": str(install_bundle(settings, lock=manifest))}
            register_model(ProductionService(settings).registry, manifest)
        elif args.command == "model-status":
            result = model_status(settings, read_lock(args.model))
        elif args.command in ("ui", "web-ui"):
            if args.command == "ui" and args.legacy:
                from .ui import launch
            else:
                from .web_api import launch

            launch()
            return
        else:
            service = ProductionService(settings)
            if args.command == "init":
                result = {
                    "database": str(service.registry.path),
                    "voices": len(service.registry.voices()),
                    "recovery": service.recovery,
                }
            elif args.command == "recover":
                result = {"actions": service.recovery}
            elif args.command == "jobs":
                result = service.registry.job(args.job) if args.job else service.registry.jobs()
            elif args.command in ("retry", "resume"):
                result = service.retry(args.job, use_cache=not args.no_cache)
            elif args.command == "discover-voices":
                from .discovery import discover_voices

                result = discover_voices(settings, service.registry, args.model)
            elif args.command == "compare":
                from .comparison import compare_voices

                result = compare_voices(
                    service, args.voices, args.text_file.read_text(encoding="utf-8-sig").strip()
                )
            elif args.command == "compare-benchmark":
                from .comparison import run_configured_benchmark

                result = run_configured_benchmark(service, args.config)
            elif args.command == "register-model":
                lock = read_lock(args.model)
                register_model(service.registry, lock)
                result = {
                    "registered": args.model,
                    "voices": len(lock["voices"]),
                    "model_files": model_status(settings, lock),
                }
            elif args.command == "previews":
                from .discovery import create_previews

                result = create_previews(
                    settings, service, args.text_file.read_text(encoding="utf-8-sig").strip()
                )
            elif args.command == "benchmark":
                from .benchmark import run_baseline

                result = run_baseline(
                    settings,
                    args.short_script.read_text(encoding="utf-8-sig").strip(),
                    args.script.read_text(encoding="utf-8-sig"),
                )
            elif args.command == "voices":
                from dataclasses import asdict

                result = [asdict(v) for v in service.registry.voices(args.query, args.favorites)]
            elif args.command == "favorite":
                service.registry.set_favorite(args.voice, not args.unset)
                result = {"voice": args.voice, "favorite": not args.unset}
            else:
                text = args.text_file.read_text(encoding="utf-8-sig") if args.text_file else args.text
                parameters = {} if args.seed is None else {"seed": args.seed}
                if args.speed is not None:
                    parameters["speed"] = args.speed
                result = service.generate(
                    SynthesisRequest(text, args.voice, provider=args.provider, parameters=parameters),
                    use_cache=not args.no_cache,
                    job_id=args.job_id,
                )
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError, RuntimeError, MemoryError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

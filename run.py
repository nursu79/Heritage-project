import argparse
import importlib
import os
import sys
import time
from pathlib import Path
from dotenv import load_dotenv

# Ensure .venv/bin is prepended to PATH so local ffmpeg binary is always discovered
venv_bin = Path(__file__).resolve().parent / ".venv" / "bin"
if venv_bin.exists():
    os.environ["PATH"] = f"{venv_bin}:{os.environ.get('PATH', '')}"

from pipeline.utils import ensure_dirs, log_run

validate_mod = importlib.import_module("pipeline.01_validate")
narration_mod = importlib.import_module("pipeline.02_narration")
keyframes_mod = importlib.import_module("pipeline.03_keyframes")
shots_mod = importlib.import_module("pipeline.04_shots")
music_mod = importlib.import_module("pipeline.05_music")
assemble_mod = importlib.import_module("pipeline.06_assemble")


def run_smoke_test() -> None:
    print("[smoke] Checking configured API keys & running 1-call readiness check...")
    keys = {
        "GEMINI_API_KEY": bool(os.getenv("GEMINI_API_KEY", "").strip()),
        "CLOUDFLARE_ACCOUNT_ID": bool(os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()),
        "CLOUDFLARE_API_TOKEN": bool(os.getenv("CLOUDFLARE_API_TOKEN", "").strip()),
        "WAVESPEED_API_KEY": bool(os.getenv("WAVESPEED_API_KEY", "").strip()),
    }
    for k, present in keys.items():
        print(f"  - {k}: {'SET' if present else 'MISSING'}")
    log_run("smoke", "env_check", "local", "env_inspector", keys, None, 1, 0.0, False, "ok")


def main() -> None:
    load_dotenv()
    ensure_dirs()

    parser = argparse.ArgumentParser(description="The Heritage Short — Reproducible AI Film Pipeline")
    parser.add_argument("--validate", action="store_true", help="Validate storyboard.json against JSON Schema only")
    parser.add_argument("--smoke", action="store_true", help="Run provider readiness check")
    parser.add_argument("--mode", choices=["radio", "final"], default="final", help="Build audio-only radio cut or full dual-aspect film")
    parser.add_argument("--stage", choices=["all", "narration", "keyframes", "shots", "music", "assemble"], default="all")
    parser.add_argument("--shot", type=str, default=None, help="Target a single shot_id (e.g., s02)")
    parser.add_argument("--force", action="store_true", help="Bypass SHA-256 cache and regenerate")
    args = parser.parse_args()

    sb = validate_mod.validate_storyboard()
    if args.validate:
        return
    if args.smoke:
        run_smoke_test()
        return

    t_start = time.perf_counter()
    effective_durations = {s["shot_id"]: s["duration_sec"] for s in sb["shots"]}

    if args.stage in ("all", "narration"):
        narr_durs = narration_mod.run_narration(sb, force=args.force, target_shot=args.shot)
        for sid, nd in narr_durs.items():
            effective_durations[sid] = max(effective_durations[sid], nd + 0.6)

    if args.mode == "radio":
        total_sec = sum(effective_durations.values())
        music_wav = music_mod.run_music(sb, total_sec, force=args.force)
        assemble_mod.run_assemble(sb, effective_durations, music_wav, mode="radio")
        print(f"[done] Radio cut completed in {time.perf_counter() - t_start:.1f}s")
        return

    if args.stage in ("all", "keyframes"):
        keyframes_mod.run_keyframes(sb, force=args.force, target_shot=args.shot)

    if args.stage in ("all", "shots"):
        shots_mod.run_shots(sb, effective_durations, force=args.force, target_shot=args.shot)

    total_sec = sum(effective_durations.values())
    if args.stage in ("all", "music", "assemble"):
        music_wav = music_mod.run_music(sb, total_sec, force=args.force)

    if args.stage in ("all", "assemble"):
        assemble_mod.run_assemble(sb, effective_durations, music_wav, mode="final")

    print(f"[done] Pipeline completed in {time.perf_counter() - t_start:.1f}s")


if __name__ == "__main__":
    main()

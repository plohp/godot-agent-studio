#!/usr/bin/env python3
"""Zero-dependency CLI toolkit for Godot Agent Studio (Godot 4 + Blender + FFmpeg)."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GAME_DIR = PROJECT_ROOT / "game"
STAGING_DIR = PROJECT_ROOT / "staging"
STAGING_ART_DIR = STAGING_DIR / "art"
STAGING_AUDIO_DIR = STAGING_DIR / "audio"


def find_binary(binary: str) -> str | None:
    """Resolve a binary from PATH or ~/.local/bin."""
    found = shutil.which(binary)
    if found:
        return found
    local_candidate = Path.home() / ".local" / "bin" / binary
    if local_candidate.is_file() and os.access(local_candidate, os.X_OK):
        return str(local_candidate)
    return None


def _record_manifest(folder: Path, filename: str, target_game_path: str, notes: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    manifest[Path(filename).name] = {
        "target_game_path": target_game_path,
        "notes": notes,
        "status": "pending_review",
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def cmd_check(_args: argparse.Namespace) -> int:
    print("== Local Studio Binaries ==")
    all_ok = True
    for label, binary in [("Godot", "godot"), ("Blender", "blender"), ("FFmpeg", "ffmpeg")]:
        found = find_binary(binary)
        if found:
            print(f"  {label:<8} : {found}")
        else:
            all_ok = False
            print(f"  {label:<8} : NOT FOUND (install '{binary}')")
    return 0 if all_ok else 1


def cmd_godot_check(args: argparse.Namespace) -> int:
    godot = find_binary("godot")
    if not godot:
        print("ERROR: Godot binary not found on PATH or ~/.local/bin.", file=sys.stderr)
        return 1
    cmd = [godot, "--headless", "--path", str(GAME_DIR), "--check-only", "--script", args.script]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    output = (proc.stdout + "\n" + proc.stderr).strip()
    status = "PASS" if proc.returncode == 0 else f"FAIL (exit {proc.returncode})"
    print(f"{status}: {args.script}")
    if output:
        print(output)
    return proc.returncode


def cmd_test(args: argparse.Namespace) -> int:
    godot = find_binary("godot")
    if not godot:
        print("ERROR: Godot binary not found on PATH or ~/.local/bin.", file=sys.stderr)
        return 1

    gut_runner = GAME_DIR / "addons" / "gut" / "gut_cmdln.gd"
    if gut_runner.exists():
        cmd = [godot, "--headless", "--path", str(GAME_DIR), "-s", "res://addons/gut/gut_cmdln.gd", "-gexit"]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        print((proc.stdout + "\n" + proc.stderr).strip())
        return proc.returncode

    tests_dir = GAME_DIR / "tests"
    test_files = sorted(tests_dir.glob(args.filter)) if tests_dir.exists() else []
    if not test_files:
        print(f"No test files matching '{args.filter}' found in game/tests/.")
        return 1

    all_passed = True
    for tf in test_files:
        res_path = f"res://tests/{tf.name}"
        cmd = [godot, "--headless", "--path", str(GAME_DIR), "-s", res_path]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        output = (proc.stdout + "\n" + proc.stderr).strip()
        if proc.returncode == 0:
            print(f"PASS: {res_path}")
        else:
            all_passed = False
            print(f"FAIL (exit {proc.returncode}): {res_path}")
        if output:
            print(output)
        print("---")

    print("ALL TESTS PASSED" if all_passed else "SOME TESTS FAILED")
    return 0 if all_passed else 1


def cmd_blender_export(args: argparse.Namespace) -> int:
    blender = find_binary("blender")
    if not blender:
        print("ERROR: Blender binary not found on PATH.", file=sys.stderr)
        return 1

    script_path = Path(args.script).resolve()
    if not script_path.is_file():
        print(f"ERROR: Blender script not found: {args.script}", file=sys.stderr)
        return 1

    STAGING_ART_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = Path(args.output).name
    out_path = (STAGING_ART_DIR / safe_name).resolve()

    clean_env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV"}
    }
    clean_env["PATH"] = "/usr/local/bin:/usr/bin:/bin:" + clean_env.get("PATH", "")
    clean_env["BLENDER_OUTPUT_PATH"] = str(out_path)

    proc = subprocess.run(
        [blender, "--background", "--python-exit-code", "1", "--python", str(script_path)],
        capture_output=True,
        text=True,
        timeout=180,
        env=clean_env,
    )
    if proc.returncode != 0:
        print(f"FAIL (exit {proc.returncode})\n{(proc.stdout + '\n' + proc.stderr).strip()}", file=sys.stderr)
        return proc.returncode

    if not out_path.exists():
        print(f"ERROR: Blender exited 0, but staging/art/{safe_name} was not created.", file=sys.stderr)
        return 1

    target = args.target or f"game/assets/models/{safe_name}"
    _record_manifest(STAGING_ART_DIR, safe_name, target, args.notes)
    print(f"STAGED FOR REVIEW: staging/art/{safe_name} ({out_path.stat().st_size} bytes) -> {target}")
    return 0


def cmd_audio_process(args: argparse.Namespace) -> int:
    ffmpeg = find_binary("ffmpeg")
    if not ffmpeg:
        print("ERROR: ffmpeg binary not found on PATH.", file=sys.stderr)
        return 1

    STAGING_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    in_path = Path(args.input)
    if not in_path.is_file():
        in_path = (STAGING_AUDIO_DIR / in_path.name).resolve()
    if not in_path.is_file():
        print(f"ERROR: Input audio file not found: {args.input}", file=sys.stderr)
        return 1

    safe_name = Path(args.output).name
    out_path = (STAGING_AUDIO_DIR / safe_name).resolve()

    filters = [f"loudnorm=I={args.lufs}:TP=-1.5:LRA=11"]
    if args.fade_out > 0:
        filters.append(f"afade=t=out:d={args.fade_out}")

    cmd = [ffmpeg, "-y", "-i", str(in_path), "-af", ",".join(filters), str(out_path)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        print(f"FAIL (exit {proc.returncode})\n{proc.stderr.strip()}", file=sys.stderr)
        return proc.returncode

    target = args.target or f"game/assets/audio/{safe_name}"
    _record_manifest(STAGING_AUDIO_DIR, safe_name, target, args.notes)
    print(f"STAGED FOR REVIEW: staging/audio/{safe_name} ({out_path.stat().st_size} bytes) -> {target}")
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    """List or interactively approve/reject staged art and audio assets."""
    any_pending = False
    for category, folder in [("art", STAGING_ART_DIR), ("audio", STAGING_AUDIO_DIR)]:
        manifest_path = folder / "manifest.json"
        if not manifest_path.exists():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        changed = False
        for filename, meta in list(manifest.items()):
            if meta.get("status") != "pending_review":
                continue
            any_pending = True
            staged_file = folder / filename
            target_rel = meta["target_game_path"]
            print(f"\n[{category.upper()}] {staged_file.relative_to(PROJECT_ROOT)}")
            print(f"  Target : {target_rel}")
            print(f"  Notes  : {meta.get('notes', '')}")
            if args.list_only:
                continue
            choice = input("  Approve and copy into game/? [y]es / [r]eject / [s]kip: ").strip().lower()
            if choice == "y":
                if not staged_file.exists():
                    print("  ! Staged file is missing on disk; skipping.")
                    continue
                dest = (PROJECT_ROOT / target_rel).resolve()
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(staged_file, dest)
                meta["status"] = "approved"
                changed = True
                print(f"  -> Copied to {target_rel}")
            elif choice == "r":
                meta["status"] = "rejected"
                changed = True
                print("  -> Marked rejected.")
        if changed:
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    if not any_pending:
        print("No staged art or audio assets pending review.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Godot Agent Studio CLI (no API keys, stdlib only)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("check", help="Verify local Godot, Blender, and FFmpeg binaries").set_defaults(func=cmd_check)

    p_gc = sub.add_parser("godot-check", help="Run Godot headless syntax/type check on a GDScript file")
    p_gc.add_argument("script", help="Godot resource path, e.g. res://scripts/player.gd")
    p_gc.set_defaults(func=cmd_godot_check)

    p_test = sub.add_parser("test", help="Run headless Godot tests (GUT or game/tests/test_*.gd)")
    p_test.add_argument("--filter", default="test_*.gd", help="Glob pattern in game/tests/")
    p_test.set_defaults(func=cmd_test)

    p_bl = sub.add_parser("blender-export", help="Run headless Blender script to export a .glb into staging/art/")
    p_bl.add_argument("script", help="Path to Blender Python (.py) script")
    p_bl.add_argument("output", help="Output filename in staging/art/ (e.g. drone.glb)")
    p_bl.add_argument("--target", help="Intended destination in game/ once approved")
    p_bl.add_argument("--notes", default="", help="Review notes (polycount, dimensions, prompt)")
    p_bl.set_defaults(func=cmd_blender_export)

    p_au = sub.add_parser("audio-process", help="Normalize/convert audio via FFmpeg into staging/audio/")
    p_au.add_argument("input", help="Input audio path or filename in staging/audio/")
    p_au.add_argument("output", help="Output filename in staging/audio/ (e.g. jump.wav or theme.ogg)")
    p_au.add_argument("--lufs", type=float, default=-16.0, help="Target integrated loudness in LUFS")
    p_au.add_argument("--fade-out", type=float, default=0.0, help="Optional fade-out seconds")
    p_au.add_argument("--target", help="Intended destination in game/ once approved")
    p_au.add_argument("--notes", default="", help="Review notes (SFX/music, loopable, mood)")
    p_au.set_defaults(func=cmd_audio_process)

    p_rev = sub.add_parser("review", help="Review and approve staged art/audio assets")
    p_rev.add_argument("--list", dest="list_only", action="store_true", help="List pending assets without prompting")
    p_rev.set_defaults(func=cmd_review)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

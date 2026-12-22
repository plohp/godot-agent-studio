#!/usr/bin/env python3
"""Zero-dependency CLI toolkit for Godot Agent Studio (Godot 4 + Blender + FFmpeg)."""

from __future__ import annotations

import argparse
import html
import http.server
import json
import os
import shutil
import socketserver
import subprocess
import sys
import urllib.parse
import webbrowser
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

    cmd = [ffmpeg, "-y", "-i", str(in_path), "-af", ",".join(filters)]
    if out_path.suffix.lower() == ".wav":
        # loudnorm upsamples to 192 kHz, which makes FFmpeg emit WAVE_FORMAT_EXTENSIBLE (0xFFFE)
        # that Godot 4 rejects. Force standard 44.1 kHz 16-bit PCM (0x0001).
        cmd.extend(["-ar", "44100", "-c:a", "pcm_s16le"])
    elif out_path.suffix.lower() == ".ogg":
        cmd.extend(["-ar", "44100", "-c:a", "libvorbis"])
    cmd.append(str(out_path))
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        print(f"FAIL (exit {proc.returncode})\n{proc.stderr.strip()}", file=sys.stderr)
        return proc.returncode

    target = args.target or f"game/assets/audio/{safe_name}"
    _record_manifest(STAGING_AUDIO_DIR, safe_name, target, args.notes)
    print(f"STAGED FOR REVIEW: staging/audio/{safe_name} ({out_path.stat().st_size} bytes) -> {target}")
    return 0


def _apply_decision(category: str, filename: str, decision: str) -> tuple[bool, str]:
    """Approve or reject a staged asset and persist manifest.json."""
    folder = STAGING_ART_DIR if category == "art" else STAGING_AUDIO_DIR
    manifest_path = folder / "manifest.json"
    if not manifest_path.exists():
        return False, f"No manifest found for {category}."
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    safe_name = Path(filename).name
    if safe_name not in manifest:
        return False, f"Asset not found in manifest: {safe_name}"

    meta = manifest[safe_name]
    staged_file = folder / safe_name
    target_rel = meta["target_game_path"]

    if decision == "approve":
        if not staged_file.exists():
            return False, f"Staged file missing on disk: {safe_name}"
        dest = (PROJECT_ROOT / target_rel).resolve()
        if GAME_DIR.resolve() not in dest.parents:
            return False, f"Target path must be inside game/: {target_rel}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(staged_file, dest)
        meta["status"] = "approved"
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return True, f"Copied to {target_rel}"

    if decision == "reject":
        meta["status"] = "rejected"
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return True, f"Marked {safe_name} rejected"

    return False, f"Unsupported decision: {decision}"


def cmd_review(args: argparse.Namespace) -> int:
    """List or interactively approve/reject staged art and audio assets."""
    any_pending = False
    for category, folder in [("art", STAGING_ART_DIR), ("audio", STAGING_AUDIO_DIR)]:
        manifest_path = folder / "manifest.json"
        if not manifest_path.exists():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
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
                ok, msg = _apply_decision(category, filename, "approve")
                print(f"  -> {msg}" if ok else f"  ! {msg}")
            elif choice == "r":
                ok, msg = _apply_decision(category, filename, "reject")
                print(f"  -> {msg}" if ok else f"  ! {msg}")

    if not any_pending:
        print("No staged art or audio assets pending review.")
    return 0


def _render_preview_html() -> str:
    """Build a self-contained HTML review dashboard for staged 3D models and audio."""
    sections: list[str] = []
    for category, title, folder in [
        ("art", "3D Models & Art", STAGING_ART_DIR),
        ("audio", "Music & SFX", STAGING_AUDIO_DIR),
    ]:
        manifest_path = folder / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        cards: list[str] = []
        for filename, meta in manifest.items():
            staged_file = folder / filename
            size_kb = f"{staged_file.stat().st_size / 1024:.1f} KB" if staged_file.exists() else "missing"
            status = meta.get("status", "pending_review")
            notes = html.escape(str(meta.get("notes", "")))
            target = html.escape(str(meta.get("target_game_path", "")))
            safe_name = html.escape(filename)
            url_path = f"/{category}/{urllib.parse.quote(filename)}"
            ext = Path(filename).suffix.lower()

            if category == "art" and ext in {".glb", ".gltf"}:
                media = (
                    f'<model-viewer src="{url_path}" alt="{safe_name}" '
                    f'auto-rotate camera-controls shadow-intensity="1" '
                    f'style="width:100%;height:260px;background:#0f172a;border-radius:10px;"></model-viewer>'
                )
            elif category == "art" and ext in {".png", ".jpg", ".jpeg", ".webp"}:
                media = f'<img src="{url_path}" alt="{safe_name}" style="width:100%;height:260px;object-fit:contain;background:#0f172a;border-radius:10px;" />'
            elif category == "audio":
                media = f'<audio controls preload="metadata" src="{url_path}" style="width:100%;margin:12px 0;"></audio>'
            else:
                media = f'<a href="{url_path}" style="color:#38bdf8;">Download {safe_name}</a>'

            badge_color = {"pending_review": "#f59e0b", "approved": "#22c55e", "rejected": "#ef4444"}.get(
                status, "#64748b"
            )
            cards.append(
                f"""
                <div class="card">
                  <div class="card-header">
                    <strong>{safe_name}</strong>
                    <span class="badge" style="background:{badge_color};">{html.escape(status)}</span>
                  </div>
                  {media}
                  <div class="meta">
                    <div><b>Target:</b> <code>{target}</code></div>
                    <div><b>Size:</b> {size_kb}</div>
                    <div><b>Notes:</b> {notes}</div>
                  </div>
                  <div class="actions">
                    <button class="btn approve" onclick="decide('{category}','{safe_name}','approve')">Approve &amp; Copy</button>
                    <button class="btn reject" onclick="decide('{category}','{safe_name}','reject')">Reject</button>
                  </div>
                </div>
                """
            )
        body = "".join(cards) if cards else '<p class="empty">No staged assets yet.</p>'
        sections.append(f"<section><h2>{title}</h2><div class='grid'>{body}</div></section>")

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Godot Agent Studio — Staging Review</title>
  <script type="module" src="https://ajax.googleapis.com/ajax/libs/model-viewer/3.5.0/model-viewer.min.js"></script>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; background: #020617; color: #e2e8f0; margin: 0; padding: 28px; }}
    h1 {{ margin: 0 0 6px; font-size: 1.6rem; }}
    .sub {{ color: #94a3b8; margin: 0 0 24px; font-size: 0.95rem; }}
    h2 {{ margin: 28px 0 14px; font-size: 1.2rem; color: #f8fafc; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 18px; }}
    .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 14px; padding: 16px; display: flex; flex-direction: column; gap: 10px; }}
    .card-header {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
    .badge {{ font-size: 0.75rem; font-weight: 600; color: #020617; padding: 3px 9px; border-radius: 999px; text-transform: uppercase; }}
    .meta {{ font-size: 0.85rem; color: #cbd5e1; display: flex; flex-direction: column; gap: 4px; }}
    code {{ background: #0f172a; padding: 2px 6px; border-radius: 5px; font-size: 0.8rem; color: #7dd3fc; }}
    .actions {{ display: flex; gap: 10px; margin-top: auto; padding-top: 6px; }}
    .btn {{ flex: 1; border: none; border-radius: 8px; padding: 9px 12px; font-weight: 600; cursor: pointer; }}
    .btn.approve {{ background: #22c55e; color: #052e16; }}
    .btn.approve:hover {{ background: #4ade80; }}
    .btn.reject {{ background: #334155; color: #f8fafc; }}
    .btn.reject:hover {{ background: #ef4444; }}
    .empty {{ color: #64748b; }}
  </style>
</head>
<body>
  <h1>Godot Agent Studio — Staging Review</h1>
  <p class="sub">Inspect 3D models (drag to orbit, scroll to zoom) and listen to SFX before copying them into <code>game/assets/</code>.</p>
  {''.join(sections)}
  <script>
    async function decide(category, filename, decision) {{
      const res = await fetch('/api/decide', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ category, filename, decision }})
      }});
      const data = await res.json();
      if (!res.ok) {{ alert(data.message || 'Action failed'); return; }}
      location.reload();
    }}
  </script>
</body>
</html>"""


def cmd_preview(args: argparse.Namespace) -> int:
    """Serve a local browser review dashboard for staging/ art and audio."""

    class StagingHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *h_args, **h_kwargs):
            super().__init__(*h_args, directory=str(STAGING_DIR), **h_kwargs)

        def log_message(self, format: str, *log_args) -> None:  # noqa: A002
            pass

        def do_GET(self) -> None:  # noqa: N802
            if self.path in {"/", "/index.html"}:
                content = _render_preview_html().encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return
            super().do_GET()

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/api/decide":
                self.send_error(404)
                return
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            ok, msg = _apply_decision(
                str(payload.get("category", "")),
                str(payload.get("filename", "")),
                str(payload.get("decision", "")),
            )
            body = json.dumps({"ok": ok, "message": msg}).encode("utf-8")
            self.send_response(200 if ok else 400)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    socketserver.TCPServer.allow_reuse_address = True
    url = f"http://127.0.0.1:{args.port}/"
    with socketserver.TCPServer(("127.0.0.1", args.port), StagingHandler) as httpd:
        print(f"Staging review dashboard running at {url} (Ctrl+C to stop)")
        if not args.no_open:
            webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped preview server.")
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

    p_rev = sub.add_parser("review", help="Review and approve staged art/audio assets in the terminal")
    p_rev.add_argument("--list", dest="list_only", action="store_true", help="List pending assets without prompting")
    p_rev.set_defaults(func=cmd_review)

    p_prev = sub.add_parser("preview", help="Open a local browser dashboard to inspect and approve staged assets")
    p_prev.add_argument("--port", type=int, default=8765, help="Local port (default 8765)")
    p_prev.add_argument("--no-open", action="store_true", help="Do not auto-open the system browser")
    p_prev.set_defaults(func=cmd_preview)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

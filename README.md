# Godot Agent Studio

A lightweight, **zero-API-key, framework-free** game development studio powered by **Godot 4 (3D)**, **Blender**, **FFmpeg**, and **Google Antigravity** workspace skills.

## How It Works

Instead of running an external Python agent framework with paid API keys, **Google Antigravity** orchestrates the four specialist roles directly using the project's workspace rules (`AGENTS.md`), role skills (`.agents/skills/`), and deterministic CLI tools (`tools/studio.py`).

| Role | Skill | Owns | Verification Tool |
| :--- | :--- | :--- | :--- |
| **Coding** | `gamedev-coder` | `game/scripts/`, `game/scenes/` | `python3 tools/studio.py godot-check <res://...>` |
| **Art / Animation** | `gamedev-artist` | `staging/art/` → `game/assets/models/` | `python3 tools/studio.py blender-export ...` |
| **Music / Audio** | `gamedev-composer` | `staging/audio/` → `game/assets/audio/` | `python3 tools/studio.py audio-process ...` |
| **Testing / QA** | `gamedev-tester` | `game/tests/` | `python3 tools/studio.py test` |

> **Human-in-the-loop:** Art and Audio never write directly into `game/assets/`. They export to `staging/` with a manifest entry so you can inspect and approve them with `python3 tools/studio.py review`.

## CLI Commands (No Dependencies Required)

```bash
# Verify Godot, Blender, and FFmpeg are available
python3 tools/studio.py check

# Syntax/type-check a GDScript file headlessly
python3 tools/studio.py godot-check res://scripts/player.gd

# Run all headless Godot tests (supports GUT or game/tests/test_*.gd)
python3 tools/studio.py test

# Export a 3D model via headless Blender into staging/art/
python3 tools/studio.py blender-export path/to/make_prop.py prop.glb --notes "Low-poly crate"

# Normalize/convert audio via FFmpeg into staging/audio/
python3 tools/studio.py audio-process raw.wav jump.wav --lufs -16 --notes "Jump SFX"

# Preview staged 3D models & audio in a local browser dashboard (with Approve/Reject buttons)
python3 tools/studio.py preview

# Or review and approve/reject staged art & audio assets in the terminal
python3 tools/studio.py review
```

## Working with Antigravity
- Open this folder in Google Antigravity (App, CLI `agy`, IDE, or Web).
- Ask Antigravity to build a feature (e.g., *"Add a double-jump to the player, a jump sound effect, a floating 3D crystal prop, and headless tests"*).
- Antigravity automatically discovers `AGENTS.md` and the 4 role skills in `.agents/skills/` and can delegate across subagents (or `/teamwork`) with zero API keys.

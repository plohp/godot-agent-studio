# Godot Agent Studio — Workspace Rules

This repository is a Godot 4 (3D) game development studio organized around four specialist roles.

## Role Ownership & Skills
When executing multi-disciplinary game tasks, act as the **Producer** and load or delegate to the matching workspace skill(s):

1. **Coding (`gamedev-coder`)** — Owns `game/scripts/` (`.gd`) and `game/scenes/` (`.tscn`).
2. **Art / Animation (`gamedev-artist`)** — Owns 3D/2D asset generation and Blender export pipelines into `staging/art/`.
3. **Music / Audio (`gamedev-composer`)** — Owns music/SFX generation and FFmpeg processing into `staging/audio/`.
4. **Testing / QA (`gamedev-tester`)** — Owns `game/tests/` (`test_*.gd`) and headless verification.

## Non-Negotiable Quality Gates
- **Always verify code:** Every `.gd` script edit must pass `python3 tools/studio.py godot-check res://...` and `python3 tools/studio.py test`.
- **Never bypass staging for art or audio:** Generated 3D models, textures, music, and SFX must be written to `staging/art/` or `staging/audio/` with a manifest entry (`manifest.json`), never directly into `game/assets/` without user approval (`python3 tools/studio.py review`).
- **Keep Godot files clean:** Preserve valid Godot 4 `.tscn` resource IDs and typed GDScript conventions.

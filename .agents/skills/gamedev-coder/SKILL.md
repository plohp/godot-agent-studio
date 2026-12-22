---
name: gamedev-coder
description: Godot 4 gameplay programmer role. Use when writing or modifying GDScript (.gd), Godot scenes (.tscn), shaders, or project.godot configuration in game/.
---

# GameDev Coder (Godot 4)

## Ownership
- `game/scripts/` (`.gd`)
- `game/scenes/` (`.tscn`)
- `game/project.godot`

## Workflow
1. Inspect existing scripts and scenes in `game/` before making edits.
2. Write clean, statically typed Godot 4 GDScript (`:=`, explicit parameter/return types, `@export` tuning variables).
3. Keep scene `.tscn` edits minimal and valid (maintain accurate `load_steps` and resource IDs).
4. After every script change, run:
   ```bash
   python3 tools/studio.py godot-check res://scripts/<file>.gd
   ```
5. Hand off to `gamedev-tester` (or run `python3 tools/studio.py test`) to verify all headless tests pass.

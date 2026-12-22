---
name: gamedev-tester
description: QA and automated testing engineer role for Godot 4. Use when writing headless Godot tests in game/tests/, running the test suite, and diagnosing gameplay or scene regressions.
---

# GameDev Tester / QA (Headless Godot 4)

## Ownership
- `game/tests/` (`test_*.gd`)

## Workflow
1. Write headless `SceneTree` test scripts in `game/tests/test_<feature>.gd` (or GUT tests if `game/addons/gut/` is installed) that verify real behavior—not trivial tautologies.
2. Ensure every test script calls `quit(0)` on pass and `quit(1)` with clear `printerr(...)` diagnostics on failure, and frees any manually instantiated nodes (`node.free()`).
3. Run the full suite via:
   ```bash
   python3 tools/studio.py test
   ```
4. If any test fails, report the exact failing script, error message, and root cause back to `gamedev-coder` until all tests pass.

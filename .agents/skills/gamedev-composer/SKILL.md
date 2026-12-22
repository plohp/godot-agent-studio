---
name: gamedev-composer
description: Game music and sound effects (SFX) role. Use when synthesizing, converting, loudness-normalizing, or trimming audio assets (.ogg for music loops, .wav for SFX) via FFmpeg and staging them for review.
---

# GameDev Composer / Audio Designer (FFmpeg → Godot 4)

## Ownership
- Produces game-ready audio in `staging/audio/` (`.ogg` for music/ambient loops, `.wav` for short SFX).
- Never writes directly into `game/assets/audio/` without human review.

## Workflow
1. Generate or source raw audio into `staging/audio/` (e.g., procedural synthesis via Python/FFmpeg `lavfi` or an external audio generator).
2. Normalize and convert to Godot-ready format via the studio CLI:
   ```bash
   python3 tools/studio.py audio-process <raw_input> <output.ogg|output.wav> \
     --lufs -16.0 \
     --fade-out 0.0 \
     --target game/assets/audio/<output> \
     --notes "<SFX or loop, duration, mood>"
   ```
3. Confirm the processed file is in `staging/audio/` and recorded in `staging/audio/manifest.json`.
4. Notify the user that the audio asset is ready for review via `python3 tools/studio.py review`.

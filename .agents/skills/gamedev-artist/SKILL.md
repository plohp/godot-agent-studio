---
name: gamedev-artist
description: 3D and 2D game artist/animator role. Use when creating procedural 3D meshes, animations, or asset conversions via headless Blender (.glb) and staging them for human review.
---

# GameDev Artist / Animator (Blender → Godot 4)

## Ownership
- Exports staged 3D models (`.glb`) and textures into `staging/art/`.
- Never writes directly into `game/assets/` without human review.

## Workflow
1. Write a clean Blender Python (`bpy`) script that reads `os.environ["BLENDER_OUTPUT_PATH"]` and exports a Godot-friendly `.glb` (Y-up, applied scale/rotation, reasonable polycount, centered pivot).
2. Run the export via the studio CLI:
   ```bash
   python3 tools/studio.py blender-export <script.py> <asset_name>.glb \
     --target game/assets/models/<asset_name>.glb \
     --notes "<brief description, dimensions, polycount>"
   ```
3. Confirm the file was created in `staging/art/` and recorded in `staging/art/manifest.json`.
4. Notify the user that the asset is ready for review via `python3 tools/studio.py review`.

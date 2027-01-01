"""
Render preview stills (and optionally the full frame sequence) from
scene/gardeners_ladder.blend.

Usage:
  blender -b scene/gardeners_ladder.blend --python scripts/render_preview.py -- stills
  blender -b scene/gardeners_ladder.blend --python scripts/render_preview.py -- sequence
Stills   -> preview/frame_XXX.png   (960x540)
Sequence -> preview/frames/frame_####.png (640x360, for preview.mp4)
"""
import bpy
import os
import sys

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
mode = argv[0] if argv else "stills"
root = os.path.dirname(os.path.dirname(os.path.abspath(bpy.data.filepath)))
scene = bpy.context.scene

if mode == "sequence":
    scene.render.resolution_x, scene.render.resolution_y = 640, 360
    scene.eevee.taa_render_samples = 1
    out_dir = os.path.join(root, "preview", "frames")
    os.makedirs(out_dir, exist_ok=True)
    scene.render.filepath = os.path.join(out_dir, "frame_")
    scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(animation=True)
    print(f"SEQUENCE DONE -> {out_dir}")
else:
    scene.render.resolution_x, scene.render.resolution_y = 960, 540
    scene.eevee.taa_render_samples = 8
    out_dir = os.path.join(root, "preview")
    os.makedirs(out_dir, exist_ok=True)
    for frame in (30, 95, 124, 129, 147, 185, 235):
        scene.frame_set(frame)
        scene.render.filepath = os.path.join(out_dir, f"frame_{frame:03d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"STILL frame {frame} -> {scene.render.filepath}")

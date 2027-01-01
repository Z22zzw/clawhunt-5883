"""
Verify scene/gardeners_ladder.blend against the delivery checklist.
Usage: blender -b scene/gardeners_ladder.blend --python scripts/verify_scene.py
Prints a JSON report; exit code 0 only if every check passes.
"""
import bpy
import json
import math
import sys

scene = bpy.context.scene
checks = []


def check(name, ok, detail):
    checks.append({"check": name, "pass": bool(ok), "detail": detail})


def world_loc(name):
    return bpy.data.objects[name].matrix_world.translation.copy()


# timeline / camera / light
check("frame_range_240_at_24fps",
      scene.frame_start == 1 and scene.frame_end == 240 and scene.render.fps == 24,
      f"{scene.frame_start}-{scene.frame_end} @ {scene.render.fps}fps")
check("camera_set", scene.camera is not None,
      scene.camera.name if scene.camera else "none")
check("sun_light", "Sun" in bpy.data.objects, "Sun object present")

# zero external assets
external = [img.name for img in bpy.data.images if img.filepath]
check("no_external_textures", not external, f"external images: {external}")

# required actors / props
required = ["LadderRoot", "LadderRail_L", "LadderRail_R", "FlowerPotRoot",
            "StonePillar", "GardenerA_Head", "GardenerB_Head",
            "GardenerA_HandL", "GardenerA_HandR",
            "GardenerB_HandL", "GardenerB_HandR",
            "Grip_FrontL", "Grip_FrontR", "Grip_RearL", "Grip_RearR"]
missing = [n for n in required if n not in bpy.data.objects]
check("required_objects", not missing, f"missing: {missing}")
rungs = [o for o in bpy.data.objects if o.name.startswith("LadderRung_")]
check("ladder_rungs>=7", len(rungs) >= 7, f"{len(rungs)} rungs")

# hand-to-rung contact across the whole shot (hands must never leave rungs)
hand_grip = [("GardenerA_HandL", "Grip_FrontR"), ("GardenerA_HandR", "Grip_FrontL"),
             ("GardenerB_HandL", "Grip_RearL"), ("GardenerB_HandR", "Grip_RearR")]
max_dist = 0.0
for frame in range(1, 241, 4):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    for hand, grip in hand_grip:
        d = (world_loc(hand) - world_loc(grip)).length
        max_dist = max(max_dist, d)
check("hands_grip_rungs_all_frames", max_dist < 0.06,
      f"max hand-to-rung distance {max_dist:.3f} m over sampled frames")

# gardeners at opposite ends of the ladder, turning (yaw sweeps ~90 deg)
scene.frame_set(60)
bpy.context.view_layer.update()
a60, b60 = world_loc("GardenerA_Torso"), world_loc("GardenerB_Torso")
sep = (a60 - b60).length
check("gardeners_at_ladder_ends", 3.6 < sep < 4.6,
      f"gardener separation {sep:.2f} m at f60")
yaws = []
for frame in (30, 90, 126, 180, 240):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    yaws.append(math.degrees(bpy.data.objects["LadderRoot"].matrix_world
                             .to_euler().z))
check("ladder_turns_corner", abs(yaws[-1] - yaws[0]) > 55,
      f"ladder yaw f30={yaws[0]:.0f} f90={yaws[1]:.0f} f126={yaws[2]:.0f} "
      f"f240={yaws[-1]:.0f} deg")

# impact: pot upright before hit, toppled after; ladder roll spikes in panic
scene.frame_set(120)
bpy.context.view_layer.update()
pot_before = bpy.data.objects["FlowerPotRoot"].matrix_world.to_euler().x
pot_z_before = world_loc("FlowerPotRoot").z
scene.frame_set(200)
bpy.context.view_layer.update()
pot_after = bpy.data.objects["FlowerPotRoot"].matrix_world.to_euler().x
pot_z_after = world_loc("FlowerPotRoot").z
check("pot_knocked_over", abs(pot_before) < 0.05 and abs(pot_after) > 1.0
      and pot_z_after < pot_z_before - 0.25,
      f"pot tilt f120={math.degrees(pot_before):.0f}deg f200="
      f"{math.degrees(pot_after):.0f}deg, z {pot_z_before:.2f}->{pot_z_after:.2f}")

max_roll = 0.0
for frame in range(126, 191):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    # roll about ladder long axis from its world matrix columns
    m = bpy.data.objects["LadderRoot"].matrix_world
    width_axis = m.col[1].xyz.normalized()
    roll = math.asin(max(-1.0, min(1.0, width_axis.z)))
    max_roll = max(max_roll, abs(math.degrees(roll)))
check("ladder_tilts_in_panic", max_roll > 15,
      f"max ladder roll f126-190 = {max_roll:.1f} deg")

# exaggerated panic faces: mouths open far wider than calm, eyes scale up
def face_state(frame):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    return (bpy.data.objects["GardenerA_Mouth"].scale.z,
            bpy.data.objects["GardenerB_Mouth"].scale.z,
            bpy.data.objects["GardenerA_EyeL"].scale.x)

calm = face_state(60)
panic = face_state(140)
check("panic_expressions", panic[0] > calm[0] * 2 and panic[1] > calm[1] * 2
      and panic[2] > calm[2] * 1.2,
      f"mouth scale-z calm={calm[0]:.2f}/{calm[1]:.2f} panic="
      f"{panic[0]:.2f}/{panic[1]:.2f}, eye scale {calm[2]:.2f}->{panic[2]:.2f}")

# crouch/stagger during panic: torso drops vs calm walk
scene.frame_set(60)
bpy.context.view_layer.update()
torso_calm = world_loc("GardenerB_Torso").z
scene.frame_set(140)
bpy.context.view_layer.update()
torso_panic = world_loc("GardenerB_Torso").z
check("panic_crouch", torso_panic < torso_calm - 0.08,
      f"GardenerB torso z calm={torso_calm:.2f} panic={torso_panic:.2f}")

report = {"file": bpy.data.filepath, "objects": len(bpy.data.objects),
          "checks": checks,
          "all_pass": all(c["pass"] for c in checks)}
print(json.dumps(report, indent=2))
sys.exit(0 if report["all_pass"] else 1)

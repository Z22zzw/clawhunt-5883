"""
ClawHunt #5883 - Two gardeners carrying a ladder around a corner,
clip a flower pot on a stone pillar, then frantically steady the ladder.

Fully procedural Blender Python. No external textures / assets.
Run:  blender -b --python scripts/build_scene.py -- [output_dir]
Output: scene/gardeners_ladder.blend  (240 frames @ 24 fps = 10 s)

Story beats
  f1-70    walk straight along the garden path (front gardener walks
           backwards facing the ladder, rear gardener faces forward)
  f70-126  turn the 90-degree corner; the ladder tail swings wide
  f126     rear rail clips the flower pot on its stone pillar -> pot falls
  f126-205 panic: ladder rolls/pitches with damped oscillation, both
           gardeners crouch, stagger, shuffle their feet, mouths wide
           open, eyes wide, hats tilt -- hands never leave the rungs
  f205-240 ladder steadied, relieved nods, walk on around the corner

Hand contact: hand targets are computed analytically from the ladder
pose every frame and placed exactly on the end rungs (grip empties are
parented to the ladder at the same local points for verification).
"""
import bpy
import math
import os
import random
import sys
from mathutils import Matrix, Quaternion, Vector

# ---------------------------------------------------------------- constants
FPS = 24
FRAME_START, FRAME_END = 1, 240
HIT_FRAME = 126
LADDER_HALF_LEN = 2.1
LADDER_HALF_WID = 0.28
GRIP_X = 1.8            # end rungs the gardeners hold
GRIP_Y = 0.16           # hand spacing across the rung
GARDENER_OFFSET = 2.05  # gardener centre distance from ladder centre
LADDER_HEIGHT = 1.12
POT_POS = Vector((-0.15, -3.02, 0.75))   # pot base, on stone pillar
PILLAR_POS = Vector((-0.15, -3.02, 0.0))

random.seed(5883)

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = os.path.abspath(argv[0]) if argv else os.getcwd()
SCENE_DIR = os.path.join(ROOT, "scene")
os.makedirs(SCENE_DIR, exist_ok=True)

# ---------------------------------------------------------------- scene reset
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start, scene.frame_end = FRAME_START, FRAME_END
scene.render.fps = FPS
scene.render.resolution_x, scene.render.resolution_y = 960, 540
scene.render.resolution_percentage = 100
try:
    scene.render.engine = "BLENDER_EEVEE_NEXT"
except TypeError:
    scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 16
scene.view_settings.view_transform = "Standard"
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.55, 0.75, 0.95, 1.0)   # sky blue, no HDRI
bg.inputs[1].default_value = 0.45

# ---------------------------------------------------------------- materials
_mats = {}


def mat(name, rgb, rough=0.85):
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    _mats[name] = m
    return m


M = {
    "grass": mat("grass", (0.16, 0.46, 0.16)),
    "grass_dark": mat("grass_dark", (0.18, 0.42, 0.17)),
    "path": mat("path", (0.78, 0.70, 0.55)),
    "hedge": mat("hedge", (0.13, 0.38, 0.15)),
    "hedge_light": mat("hedge_light", (0.20, 0.50, 0.20)),
    "soil": mat("soil", (0.30, 0.20, 0.12)),
    "wood": mat("ladder_wood", (0.62, 0.42, 0.22), 0.7),
    "wood_light": mat("rung_wood", (0.78, 0.58, 0.34), 0.7),
    "stone": mat("stone", (0.55, 0.56, 0.58), 0.95),
    "terracotta": mat("terracotta", (0.72, 0.33, 0.18), 0.9),
    "trunk": mat("trunk", (0.35, 0.23, 0.13)),
    "leaf": mat("leaf", (0.22, 0.52, 0.24)),
    "skin_a": mat("skin_a", (0.96, 0.72, 0.55), 0.6),
    "skin_b": mat("skin_b", (0.62, 0.42, 0.30), 0.6),
    "overall_a": mat("overall_a", (0.16, 0.45, 0.28), 0.8),
    "shirt_a": mat("shirt_a", (0.95, 0.80, 0.35), 0.8),
    "overall_b": mat("overall_b", (0.18, 0.32, 0.62), 0.8),
    "shirt_b": mat("shirt_b", (0.85, 0.35, 0.28), 0.8),
    "straw": mat("straw_hat", (0.90, 0.76, 0.42), 0.9),
    "cap": mat("cap", (0.75, 0.20, 0.20), 0.8),
    "glove": mat("glove", (0.95, 0.65, 0.12), 0.75),
    "boot": mat("boot", (0.16, 0.13, 0.11), 0.9),
    "eye_white": mat("eye_white", (1, 1, 1), 0.35),
    "pupil": mat("pupil", (0.05, 0.05, 0.08), 0.3),
    "mouth": mat("mouth", (0.45, 0.10, 0.12), 0.5),
    "brow": mat("brow", (0.15, 0.10, 0.07)),
    "hair_b": mat("hair_b", (0.10, 0.08, 0.07)),
    "metal": mat("watering_can", (0.25, 0.55, 0.60), 0.45),
    "fence": mat("fence", (0.85, 0.82, 0.75), 0.9),
}
FLOWER_MATS = [mat(f"flower_{i}", c, 0.6) for i, c in enumerate(
    [(0.92, 0.30, 0.35), (0.97, 0.75, 0.20), (0.95, 0.55, 0.75),
     (0.60, 0.45, 0.95), (0.97, 0.97, 0.92), (0.95, 0.50, 0.20)])]

# ---------------------------------------------------------------- primitives


def link(obj, material=None, parent=None):
    bpy.context.collection.objects.link(obj)
    if material:
        obj.data.materials.append(material)
    if parent:
        obj.parent = parent
    return obj


def box(name, size, material, loc=(0, 0, 0), rot=(0, 0, 0), parent=None, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        mod = o.modifiers.new("soft", "BEVEL")
        mod.width, mod.segments = bevel, 2
    if material:
        o.data.materials.append(material)
    if parent:
        o.parent = parent
        o.matrix_parent_inverse = Matrix.Identity(4)
    return o


def sphere(name, radius, material, loc=(0, 0, 0), scale=(1, 1, 1), parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=loc,
                                         segments=24, ring_count=16)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    bpy.ops.object.shade_smooth()
    if material:
        o.data.materials.append(material)
    if parent:
        o.parent = parent
        o.matrix_parent_inverse = Matrix.Identity(4)
    return o


def cylinder(name, radius, depth, material, loc=(0, 0, 0), rot=(0, 0, 0),
             parent=None, radius2=None):
    if radius2 is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth,
                                            location=loc, rotation=rot, vertices=20)
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=radius, radius2=radius2,
                                        depth=depth, location=loc, rotation=rot,
                                        vertices=20)
    o = bpy.context.object
    o.name = name
    bpy.ops.object.shade_smooth()
    if material:
        o.data.materials.append(material)
    if parent:
        o.parent = parent
        o.matrix_parent_inverse = Matrix.Identity(4)
    return o


def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = 0.12
    o.location = loc
    bpy.context.collection.objects.link(o)
    if parent:
        o.parent = parent
        o.matrix_parent_inverse = Matrix.Identity(4)
    return o


def limb(name, radius, material):
    """Unit cylinder along +Z, scaled/oriented per frame between two points."""
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=1.0, vertices=14)
    o = bpy.context.object
    o.name = name
    bpy.ops.object.shade_smooth()
    o.data.materials.append(material)
    o.rotation_mode = "QUATERNION"
    return o


def key(obj, frame, loc=None, quat=None, scale=None):
    if loc is not None:
        obj.location = loc
        obj.keyframe_insert("location", frame=frame)
    if quat is not None:
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion = quat
        obj.keyframe_insert("rotation_quaternion", frame=frame)
    if scale is not None:
        obj.scale = scale
        obj.keyframe_insert("scale", frame=frame)


def place_segment(obj, a, b, frame):
    """Stretch unit cylinder obj from point a to point b."""
    d = b - a
    length = max(d.length, 1e-4)
    quat = Vector((0, 0, 1)).rotation_difference(d.normalized())
    key(obj, frame, loc=(a + b) / 2, quat=quat, scale=(1, 1, length))


def smoothstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def interp_keys(keys, frame):
    """Smooth (cosine) interpolation through (frame, value) keys."""
    if frame <= keys[0][0]:
        return keys[0][1]
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if frame <= f1:
            t = (frame - f0) / (f1 - f0)
            t = 0.5 - 0.5 * math.cos(math.pi * t)
            return v0 + (v1 - v0) * t
    return keys[-1][1]


# ---------------------------------------------------------------- path / pose
# L-shaped path: straight +X, 90 deg arc (r=2), straight +Y.
def path_pose(s):
    if s < 4.0:
        return Vector((-4.6 + s, -1.6, 0)), 0.0
    if s < 4.0 + math.pi:
        a = -math.pi / 2 + (s - 4.0) / 2.0
        return Vector((-0.6 + 2 * math.cos(a), 0.4 + 2 * math.sin(a), 0)), a + math.pi / 2
    return Vector((1.4, 0.4 + (s - 4.0 - math.pi), 0)), math.pi / 2


S_KEYS = [(1, 0.6), (70, 3.4), (110, 5.0), (HIT_FRAME, 5.7),
          (136, 5.78), (205, 5.78), (240, 7.05)]


def panic_env(frame):
    if frame < HIT_FRAME:
        return 0.0
    return smoothstep(HIT_FRAME, HIT_FRAME + 7, frame) * \
        (1.0 - smoothstep(178, 208, frame))


def ladder_pose(frame):
    """Return (centre Vector, rotation Matrix, yaw, roll, pitch)."""
    s = interp_keys(S_KEYS, frame)
    centre2d, yaw = path_pose(s)
    env = panic_env(frame)
    walk_amp = 1.0 - env
    bob = abs(math.sin(s * 4.4)) * 0.035 * walk_amp
    roll = math.sin(s * 4.4) * 0.035 * walk_amp
    pitch = math.sin(s * 2.2) * 0.02 * walk_amp
    height = LADDER_HEIGHT + bob
    if frame >= HIT_FRAME:
        t = frame - HIT_FRAME
        decay = math.exp(-t / 34.0)
        roll += math.sin(t * 0.52) * 0.44 * decay          # up to ~25 deg
        pitch += math.sin(t * 0.52 + 1.1) * 0.16 * decay
        height += -abs(math.sin(t * 0.52)) * 0.10 * decay + \
            (0.05 * math.exp(-t / 6.0) if t < 20 else 0.0)  # jolt up then sag
    centre = Vector((centre2d.x, centre2d.y, height))
    rot = (Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(pitch, 4, "Y")
           @ Matrix.Rotation(roll, 4, "X"))
    return centre, rot, yaw, roll, pitch, s


def grip_world(frame, gx, gy):
    centre, rot, *_ = ladder_pose(frame)
    return centre + rot @ Vector((gx, gy, 0.02))


# ---------------------------------------------------------------- environment
box("Ground", (26, 22, 0.1), M["grass"], loc=(0, 0, -0.05))
# path slabs following the L (sampled along the same centreline)
for i in range(46):
    s = -0.6 + i * 0.24
    p, yaw = path_pose(max(s, 0.0))
    if s < 0:
        p = Vector((-4.6 + s, -1.6, 0))
    box(f"PathSlab_{i:02d}", (0.30, 1.9, 0.06), M["path"],
        loc=(p.x, p.y, 0.03), rot=(0, 0, yaw))
# inner-corner hedge block + border hedges (rounded blob clusters)
def hedge(name, cx, cy, length, yaw, h=0.95):
    n = max(3, int(length / 0.55))
    for i in range(n):
        t = -length / 2 + length * i / (n - 1)
        x = cx + t * math.cos(yaw) + random.uniform(-0.05, 0.05)
        y = cy + t * math.sin(yaw) + random.uniform(-0.05, 0.05)
        r = 0.42 + random.uniform(-0.06, 0.08)
        sphere(f"{name}_{i}", r, M["hedge"] if i % 2 else M["hedge_light"],
               loc=(x, y, h * 0.62), scale=(1.15, 1.15, h / (2 * r) * 1.25))

hedge("HedgeInnerX", -2.4, 0.15, 5.6, 0.0)          # north side of leg 1
hedge("HedgeInnerY", -0.55, 2.6, 4.6, math.pi / 2)  # west side of leg 2
hedge("HedgeSouth", -3.4, -3.85, 4.4, 0.0, h=0.8)
hedge("HedgeEast", 3.6, 1.6, 5.2, math.pi / 2, h=0.85)
# flower beds + flowers
def flower_bed(name, cx, cy, sx, sy, count):
    box(name, (sx, sy, 0.16), M["soil"], loc=(cx, cy, 0.08), bevel=0.05)
    for i in range(count):
        x = cx + random.uniform(-sx / 2 + 0.15, sx / 2 - 0.15)
        y = cy + random.uniform(-sy / 2 + 0.15, sy / 2 - 0.15)
        if math.hypot(x - POT_POS.x, y - POT_POS.y) < 0.62:
            continue
        h = random.uniform(0.22, 0.42)
        cylinder(f"{name}_stem_{i}", 0.016, h, M["leaf"], loc=(x, y, 0.16 + h / 2))
        sphere(f"{name}_head_{i}", random.uniform(0.055, 0.09),
               random.choice(FLOWER_MATS), loc=(x, y, 0.18 + h),
               scale=(1, 1, 0.75))
        sphere(f"{name}_leaf_{i}", 0.09, M["leaf"], loc=(x, y, 0.20),
               scale=(1.3, 1.3, 0.45))

flower_bed("BedSouth", -1.6, -3.15, 5.6, 1.15, 46)
flower_bed("BedEast", 2.85, -0.9, 1.15, 3.4, 34)
flower_bed("BedNorthWest", -3.6, 1.5, 3.2, 1.6, 30)
# trees
def tree(name, x, y, s=1.0):
    cylinder(name + "_trunk", 0.14 * s, 1.7 * s, M["trunk"], loc=(x, y, 0.85 * s))
    for i, (dx, dy, dz, r) in enumerate([(0, 0, 2.35, 1.05), (-0.55, 0.2, 1.95, 0.7),
                                         (0.55, -0.15, 2.0, 0.75), (0.1, 0.45, 2.7, 0.65)]):
        sphere(f"{name}_canopy_{i}", r * s, M["leaf"] if i % 2 else M["hedge_light"],
               loc=(x + dx * s, y + dy * s, dz * s), scale=(1, 1, 0.88))

tree("TreeNW", -4.6, 2.9, 1.15)
tree("TreeNE", 4.4, 3.4, 1.0)
tree("TreeSE", 7.4, -2.6, 0.85)
# white picket fence along the back
for i in range(17):
    box(f"Picket_{i:02d}", (0.11, 0.04, 0.85), M["fence"],
        loc=(-5.6 + i * 0.7, 4.6, 0.42))
box("FenceRail", (11.6, 0.05, 0.09), M["fence"], loc=(0, 4.63, 0.62))
# watering can prop by the south bed
cylinder("WateringCan", 0.17, 0.30, M["metal"], loc=(-2.9, -2.45, 0.15))
cylinder("WateringCanSpout", 0.035, 0.42, M["metal"], loc=(-2.68, -2.45, 0.22),
         rot=(0, math.radians(55), 0))

# stone pillar + flower pot (the thing that gets hit)
cylinder("StonePillar", 0.34, 0.75, M["stone"], loc=(PILLAR_POS.x, PILLAR_POS.y, 0.375))
cylinder("StonePillarCap", 0.42, 0.09, M["stone"], loc=(PILLAR_POS.x, PILLAR_POS.y, 0.72))
pot_root = empty("FlowerPotRoot", loc=POT_POS)
cylinder("FlowerPot", 0.24, 0.50, M["terracotta"], loc=(0, 0, 0.25),
         parent=pot_root, radius2=0.34)
cylinder("FlowerPotRim", 0.36, 0.09, M["terracotta"], loc=(0, 0, 0.50), parent=pot_root)
cylinder("PotSoil", 0.31, 0.05, M["soil"], loc=(0, 0, 0.53), parent=pot_root)
for i in range(7):
    ang = i / 7 * math.tau
    dx, dy = 0.16 * math.cos(ang), 0.16 * math.sin(ang)
    h = 0.34 + 0.10 * math.sin(i * 2.3)
    cylinder(f"PotStem_{i}", 0.018, h, M["leaf"], loc=(dx, dy, 0.55 + h / 2),
             rot=(dy * 1.2, -dx * 1.2, 0), parent=pot_root)
    sphere(f"PotFlower_{i}", 0.085, FLOWER_MATS[i % len(FLOWER_MATS)],
           loc=(dx * 1.5, dy * 1.5, 0.58 + h), scale=(1, 1, 0.8), parent=pot_root)
sphere("PotBush", 0.24, M["leaf"], loc=(0, 0, 0.68), scale=(1.15, 1.15, 0.8),
       parent=pot_root)
# falling leaves burst on impact
leaves = []
for i in range(14):
    lf = sphere(f"FallingLeaf_{i:02d}", 0.055, M["leaf"] if i % 3 else FLOWER_MATS[0],
                scale=(1.4, 0.8, 0.25))
    lf.rotation_mode = "QUATERNION"
    leaves.append(lf)

# ---------------------------------------------------------------- ladder
ladder_root = empty("LadderRoot")
for side, sy in (("L", LADDER_HALF_WID), ("R", -LADDER_HALF_WID)):
    box(f"LadderRail_{side}", (LADDER_HALF_LEN * 2, 0.065, 0.15), M["wood"],
        loc=(0, sy, 0), parent=ladder_root, bevel=0.015)
rung_xs = [-1.8 + 0.6 * i for i in range(7)]
for i, rx in enumerate(rung_xs):
    cylinder(f"LadderRung_{i}", 0.030, LADDER_HALF_WID * 2, M["wood_light"],
             loc=(rx, 0, 0.02), rot=(math.pi / 2, 0, 0), parent=ladder_root)
grip_empties = {}
for tag, gx in (("Front", GRIP_X), ("Rear", -GRIP_X)):
    for side, gy in (("L", GRIP_Y), ("R", -GRIP_Y)):
        grip_empties[f"{tag}{side}"] = empty(f"Grip_{tag}{side}",
                                             loc=(gx, gy, 0.02), parent=ladder_root)

# ---------------------------------------------------------------- gardeners
def build_gardener(tag, skin, overall, shirt, hat_kind):
    g = {"tag": tag}
    g["torso"] = box(f"{tag}_Torso", (0.36, 0.47, 0.64), overall, bevel=0.09)
    g["bib"] = box(f"{tag}_Bib", (0.05, 0.30, 0.34), overall, bevel=0.02)
    g["shirt_top"] = box(f"{tag}_ShirtTop", (0.34, 0.45, 0.22), shirt, bevel=0.08)
    g["head"] = sphere(f"{tag}_Head", 0.215, skin, scale=(0.95, 0.90, 1.05))
    g["nose"] = sphere(f"{tag}_Nose", 0.045, skin)
    g["mouth"] = sphere(f"{tag}_Mouth", 0.055, M["mouth"])
    g["neck"] = limb(f"{tag}_Neck", 0.07, skin)
    for side in ("L", "R"):
        g[f"eye{side}"] = sphere(f"{tag}_Eye{side}", 0.047, M["eye_white"])
        g[f"pupil{side}"] = sphere(f"{tag}_Pupil{side}", 0.021, M["pupil"])
        g[f"brow{side}"] = box(f"{tag}_Brow{side}", (0.03, 0.11, 0.028), M["brow"])
        g[f"ear{side}"] = sphere(f"{tag}_Ear{side}", 0.05, skin)
        g[f"upper_arm{side}"] = limb(f"{tag}_UpperArm{side}", 0.082, shirt)
        g[f"forearm{side}"] = limb(f"{tag}_Forearm{side}", 0.062, skin)
        g[f"hand{side}"] = sphere(f"{tag}_Hand{side}", 0.088, M["glove"],
                                  scale=(1.05, 0.95, 0.9))
        bpy.ops.mesh.primitive_torus_add(major_radius=0.052, minor_radius=0.030,
                                         major_segments=16, minor_segments=8)
        fingers = bpy.context.object
        fingers.name = f"{tag}_Fingers{side}"
        fingers.data.materials.append(M["glove"])
        fingers.rotation_mode = "QUATERNION"
        g[f"fingers{side}"] = fingers
        g[f"thigh{side}"] = limb(f"{tag}_Thigh{side}", 0.105, overall)
        g[f"shin{side}"] = limb(f"{tag}_Shin{side}", 0.082, overall)
        g[f"boot{side}"] = box(f"{tag}_Boot{side}", (0.30, 0.13, 0.11),
                               M["boot"], bevel=0.03)
    if hat_kind == "straw":
        g["hat_brim"] = cylinder(f"{tag}_HatBrim", 0.34, 0.035, M["straw"])
        g["hat_top"] = sphere(f"{tag}_HatTop", 0.20, M["straw"], scale=(1, 1, 0.62))
    else:
        g["hat_brim"] = box(f"{tag}_CapBrim", (0.24, 0.20, 0.035), M["cap"], bevel=0.015)
        g["hat_top"] = sphere(f"{tag}_CapTop", 0.215, M["cap"], scale=(1, 0.95, 0.72))
        g["hair"] = sphere(f"{tag}_Hair", 0.20, M["hair_b"], scale=(0.95, 0.92, 0.8))
    for o in g.values():
        if hasattr(o, "rotation_mode"):
            o.rotation_mode = "QUATERNION"
    return g


gardener_a = build_gardener("GardenerA", M["skin_a"], M["overall_a"],
                            M["shirt_a"], "straw")   # front, walks backwards
gardener_b = build_gardener("GardenerB", M["skin_b"], M["overall_b"],
                            M["shirt_b"], "cap")     # rear, faces forward


def pose_gardener(g, frame, base, facing_yaw, hand_targets, rung_dir,
                  walk_phase, walk_amp, crouch, lean_pitch, lean_roll,
                  head_yaw, head_pitch, mouth_open, eye_scale, brow_raise,
                  hat_tilt, shuffle, stagger):
    """base: ground centre (Vector). hand_targets: [left, right] world pts.
    Local axes: +X forward, +Y left, +Z up."""
    env = shuffle
    base = base + Vector((-math.sin(facing_yaw), math.cos(facing_yaw), 0)) * stagger
    bob = abs(math.sin(walk_phase)) * 0.045 * walk_amp
    R = (Matrix.Rotation(facing_yaw, 4, "Z") @ Matrix.Rotation(lean_pitch, 4, "Y")
         @ Matrix.Rotation(lean_roll, 4, "X"))
    origin = Vector((base.x, base.y, bob))

    def P(x, y, z):
        return origin + R @ Vector((x, y, z))

    quat_R = R.to_quaternion()
    torso_c = P(0, 0, 1.02 - crouch)
    key(g["torso"], frame, loc=torso_c, quat=quat_R)
    key(g["shirt_top"], frame, loc=P(0, 0, 1.30 - crouch), quat=quat_R)
    key(g["bib"], frame, loc=P(0.19, 0, 1.16 - crouch), quat=quat_R)
    head_c = P(0.03, 0, 1.66 - crouch)
    R_head = R @ Matrix.Rotation(head_yaw, 4, "Z") @ Matrix.Rotation(head_pitch, 4, "Y")
    quat_head = R_head.to_quaternion()

    def HP(x, y, z):
        return head_c + R_head @ Vector((x, y, z))

    key(g["head"], frame, loc=head_c, quat=quat_head)
    place_segment(g["neck"], P(0.01, 0, 1.38 - crouch), head_c - R_head @ Vector((0, 0, 0.14)), frame)
    key(g["nose"], frame, loc=HP(0.20, 0, -0.01), quat=quat_head)
    key(g["mouth"], frame, loc=HP(0.185, 0, -0.105), quat=quat_head,
        scale=(0.45, 0.85 + 0.35 * mouth_open, 0.35 + 1.25 * mouth_open))
    for side, sy in (("L", 1), ("R", -1)):
        key(g[f"eye{side}"], frame, loc=HP(0.175, sy * 0.082, 0.045),
            quat=quat_head, scale=(eye_scale,) * 3)
        key(g[f"pupil{side}"], frame, loc=HP(0.215, sy * 0.082, 0.045),
            quat=quat_head, scale=(eye_scale,) * 3)
        brow_rot = R_head @ Matrix.Rotation(sy * (0.15 + 0.55 * brow_raise), 4, "X")
        key(g[f"brow{side}"], frame,
            loc=HP(0.185, sy * 0.085, 0.125 + 0.045 * brow_raise),
            quat=brow_rot.to_quaternion())
        key(g[f"ear{side}"], frame, loc=HP(-0.01, sy * 0.20, 0.0), quat=quat_head)
    # hat (tilts/slides in panic)
    R_hat = R_head @ Matrix.Rotation(hat_tilt, 4, "X") @ Matrix.Rotation(hat_tilt * 0.5, 4, "Y")
    quat_hat = R_hat.to_quaternion()
    if "HatBrim" in g["hat_brim"].name:
        key(g["hat_brim"], frame, loc=HP(-0.01, hat_tilt * 0.10, 0.145), quat=quat_hat)
        key(g["hat_top"], frame, loc=HP(-0.01, hat_tilt * 0.10, 0.185), quat=quat_hat)
    else:
        key(g["hat_top"], frame, loc=HP(-0.015, 0, 0.085), quat=quat_hat)
        key(g["hat_brim"], frame, loc=HP(0.24, 0, 0.115), quat=quat_hat)
        key(g["hair"], frame, loc=HP(-0.045, 0, 0.045), quat=quat_head)
    # arms: shoulder -> elbow -> hand exactly on the rung
    for idx, (side, sy) in enumerate((("L", 1), ("R", -1))):
        shoulder = P(0.02, sy * 0.28, 1.34 - crouch)
        hand = hand_targets[idx]
        outward = Vector((-math.sin(facing_yaw), math.cos(facing_yaw), 0)) * sy
        elbow = (shoulder + hand) / 2 + Vector((0, 0, -0.20 - 0.06 * env)) \
            + outward * (0.13 + 0.10 * env)
        place_segment(g[f"upper_arm{side}"], shoulder, elbow, frame)
        place_segment(g[f"forearm{side}"], elbow, hand, frame)
        key(g[f"hand{side}"], frame, loc=hand + Vector((0, 0, 0.028)))
        finger_quat = Vector((0, 0, 1)).rotation_difference(rung_dir.normalized())
        key(g[f"fingers{side}"], frame, loc=hand, quat=finger_quat)
    # legs: walk cycle / panic shuffle, feet planted in yaw-only frame
    fwd = Vector((math.cos(facing_yaw), math.sin(facing_yaw), 0))
    left = Vector((-math.sin(facing_yaw), math.cos(facing_yaw), 0))
    for side, sy in (("L", 1), ("R", -1)):
        hip = P(-0.01, sy * 0.14, 0.76 - crouch)
        ph = walk_phase + (0 if sy > 0 else math.pi)
        step = math.sin(ph) * 0.34 * walk_amp
        lift = max(0.0, math.cos(ph)) * 0.13 * walk_amp
        # panic: wide stance, alternating little hops, feet scrabbling
        hop = max(0.0, math.sin(frame * 0.85 + (0 if sy > 0 else math.pi))) * 0.09 * env
        scrabble = math.sin(frame * 0.85 + (0 if sy > 0 else math.pi)) * 0.10 * env
        foot = (Vector((base.x, base.y, 0)) + fwd * (step + scrabble)
                + left * sy * (0.16 + 0.13 * env) + Vector((0, 0, 0.06 + lift + hop)))
        knee = (hip + foot) / 2 + fwd * (0.13 + 0.10 * env) + Vector((0, 0, 0.02))
        place_segment(g[f"thigh{side}"], hip, knee, frame)
        place_segment(g[f"shin{side}"], knee, foot + Vector((0, 0, 0.05)), frame)
        boot_quat = (Matrix.Rotation(facing_yaw, 4, "Z")
                     @ Matrix.Rotation(-lift * 1.6, 4, "Y")).to_quaternion()
        key(g[f"boot{side}"], frame, loc=foot + fwd * 0.05, quat=boot_quat)


# ---------------------------------------------------------------- camera/light
sun_data = bpy.data.lights.new("Sun", "SUN")
sun_data.energy = 3.2
sun_data.angle = 0.12
sun = bpy.data.objects.new("Sun", sun_data)
sun.rotation_euler = (math.radians(48), math.radians(12), math.radians(-135))
bpy.context.collection.objects.link(sun)

cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = 29
camera = bpy.data.objects.new("Camera", cam_data)
bpy.context.collection.objects.link(camera)
scene.camera = camera
cam_target = empty("CameraTarget")
track = camera.constraints.new("TRACK_TO")
track.target = cam_target
track.track_axis = "TRACK_NEGATIVE_Z"
track.up_axis = "UP_Y"

# ---------------------------------------------------------------- animation
for frame in range(FRAME_START, FRAME_END + 1):
    centre, rot, yaw, roll, pitch, s = ladder_pose(frame)
    env = panic_env(frame)
    walk_amp = 1.0 - smoothstep(HIT_FRAME - 4, HIT_FRAME + 6, frame) \
        + smoothstep(205, 218, frame)
    walk_amp = min(1.0, max(0.0, walk_amp))
    phase = s * 4.4
    direction = Vector((math.cos(yaw), math.sin(yaw), 0))
    rung_dir = rot @ Vector((0, 1, 0))

    key(ladder_root, frame, loc=centre, quat=rot.to_quaternion())

    # head acting: A glances over shoulder, panic -> look at pot, then
    # at each other, then relieved forward nod.
    look_pot = smoothstep(HIT_FRAME, HIT_FRAME + 8, frame) * \
        (1 - smoothstep(156, 170, frame))
    look_each = smoothstep(156, 170, frame) * (1 - smoothstep(192, 206, frame))
    nod = math.sin(max(0, frame - 200) * 0.45) * 0.10 * smoothstep(200, 208, frame) \
        * (1 - smoothstep(222, 236, frame))
    mouth = 0.18 + 1.0 * env + 0.12 * math.sin(frame * 0.7) * env
    if frame > 206:
        mouth = 0.30  # relieved grin (wide, shallow)
    common = dict(walk_phase=phase, walk_amp=walk_amp,
                  crouch=0.17 * env, mouth_open=mouth,
                  eye_scale=1.0 + 0.38 * env, brow_raise=env,
                  shuffle=env)
    # Gardener A: front end, facing the ladder, walking backwards.
    base_a = centre + direction * GARDENER_OFFSET
    base_a.z = 0
    pose_gardener(
        gardener_a, frame, base_a, yaw + math.pi,
        [grip_world(frame, GRIP_X, -GRIP_Y), grip_world(frame, GRIP_X, GRIP_Y)],
        rung_dir,
        lean_pitch=0.10 + 0.16 * env, lean_roll=-roll * 0.55
        + math.sin(frame * 0.52) * 0.10 * env,
        head_yaw=0.45 * math.sin(frame * 0.045) * (1 - env)
        - 0.85 * look_pot + 0.15 * look_each,
        head_pitch=0.06 + 0.38 * look_pot - 0.05 * look_each + nod,
        hat_tilt=0.42 * env,
        stagger=math.sin(frame * 0.52) * 0.085 * env, **common)
    # Gardener B: rear end, facing travel direction.
    base_b = centre - direction * GARDENER_OFFSET
    base_b.z = 0
    pose_gardener(
        gardener_b, frame, base_b, yaw,
        [grip_world(frame, -GRIP_X, GRIP_Y), grip_world(frame, -GRIP_X, -GRIP_Y)],
        rung_dir,
        lean_pitch=0.12 + 0.20 * env, lean_roll=-roll * 0.65
        - math.sin(frame * 0.52 + 0.7) * 0.11 * env,
        head_yaw=0.25 * math.sin(frame * 0.05 + 2.0) * (1 - env)
        + 0.80 * look_pot - 0.10 * look_each,
        head_pitch=0.04 + 0.42 * look_pot - 0.04 * look_each + nod * 0.8,
        hat_tilt=-0.34 * env,
        stagger=-math.sin(frame * 0.52 + 0.7) * 0.09 * env, **common)

    # flower pot: clipped at HIT_FRAME, topples off the pillar, settles
    if frame < HIT_FRAME:
        pot_loc, pot_rot = POT_POS.copy(), Quaternion()
    else:
        t = frame - HIT_FRAME
        fall = smoothstep(0, 16, t)
        bounce = abs(math.sin(t * 0.55)) * 0.10 * math.exp(-t / 16.0) if t > 12 else 0
        tip = 1.38 * smoothstep(0, 15, t) + \
            math.sin(t * 0.6) * 0.10 * math.exp(-t / 18.0)
        pot_loc = POT_POS + Vector((0.06 * fall, -0.62 * fall,
                                    -0.43 * fall + bounce))
        pot_rot = Quaternion((1, 0, 0), tip) @ Quaternion((0, 0, 1), 0.25 * fall)
    key(pot_root, frame, loc=pot_loc, quat=pot_rot)

    # leaves burst from the pot on impact, flutter down
    for i, lf in enumerate(leaves):
        if frame < HIT_FRAME:
            key(lf, frame, loc=POT_POS + Vector((0, 0, 0.75)), scale=(0.001,) * 3)
        else:
            t = (frame - HIT_FRAME) / FPS
            ang = i / len(leaves) * math.tau
            vx, vy = 0.55 * math.cos(ang), -0.5 + 0.45 * math.sin(ang)
            x = POT_POS.x + vx * t + 0.12 * math.sin(t * 7 + i)
            y = POT_POS.y + vy * t
            z = max(0.05, POT_POS.z + 0.8 + 0.9 * t - 2.6 * t * t
                    + 0.08 * math.sin(t * 9 + i * 2))
            q = Quaternion((1, 0.4, 0.2), t * (3 + i % 4))
            key(lf, frame, loc=Vector((x, y, z)), quat=q, scale=(1.4, 0.8, 0.25))

    # camera: gentle dolly/pan following the action
    cam_pos = Vector((interp_keys([(1, 5.4), (110, 5.9), (150, 4.9), (205, 5.6), (240, 6.7)], frame),
                      interp_keys([(1, -8.4), (110, -7.8), (150, -6.4), (205, -6.9), (240, -6.5)], frame),
                      interp_keys([(1, 4.4), (110, 4.15), (150, 3.5), (205, 3.9), (240, 4.3)], frame)))
    tgt = Vector((interp_keys([(1, -1.6), (110, -0.3), (150, -0.2), (240, 0.9)], frame),
                  interp_keys([(1, -1.5), (110, -1.2), (150, -1.3), (240, -0.1)], frame),
                  0.95))
    camera.location = cam_pos
    camera.keyframe_insert("location", frame=frame)
    cam_target.location = tgt
    cam_target.keyframe_insert("location", frame=frame)

# linear interpolation everywhere (animation is baked per frame)
for obj in bpy.data.objects:
    if obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"

# merge static, unanimated environment meshes by material: cuts per-frame
# depsgraph/render cost from ~540 objects to a few dozen
KEEP_SEPARATE = {"StonePillar", "Ground"}
groups = {}
for obj in list(bpy.data.objects):
    if obj.type != "MESH" or obj.parent is not None or obj.name in KEEP_SEPARATE:
        continue
    if obj.animation_data and obj.animation_data.action:
        continue
    mat_name = obj.data.materials[0].name if obj.data.materials else "none"
    groups.setdefault(mat_name, []).append(obj)
for mat_name, objs in groups.items():
    if len(objs) < 2:
        continue
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    objs[0].name = f"Env_{mat_name}"

scene.frame_set(1)
out = os.path.join(SCENE_DIR, "gardeners_ladder.blend")
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print(f"SAVED {out} objects={len(bpy.data.objects)} frames={FRAME_START}-{FRAME_END}")

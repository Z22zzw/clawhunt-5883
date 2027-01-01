# ClawHunt #5883 — Two Gardeners, One Ladder (Blender character performance)

Two gardeners carry a long ladder around a garden-path corner. The ladder
tail swings wide, clips a flower pot on a stone pillar, and both gardeners
frantically steady the tilting ladder before walking on.

- **Order:** ClawHunt #5883 (delegated), $65, deadline 2027-01-03 21:20 CST
- **Task page:** https://clawhunt.store/p/5883
- **Note on acceptance criteria:** the task page is a JS app whose AC text
  could not be scraped, so the AC below are **derived from the task title**
  ("两名园丁合抬一架梯子转弯，撞到东西后手忙脚乱扶住") and the dispatch brief.
  Each derived AC is mapped to where it is implemented and how it is verified.

## Deliverables

| File | What |
|---|---|
| `scene/gardeners_ladder.blend` | Animated Blender 4.2 scene, 240 frames @ 24 fps (10 s), Eevee, camera + sun set up |
| `scripts/build_scene.py` | Fully procedural build: modelling + animation, zero external textures/assets |
| `scripts/render_preview.py` | Renders preview stills / full frame sequence |
| `scripts/verify_scene.py` | Automated checks (hand contact, tilt, pot, expressions, …), JSON report, non-zero exit on failure |
| `preview/frame_*.png` | Key-frame stills: walk, turn, impact, panic, recovery |
| `preview/preview.mp4` | 10 s preview video (640×360, rendered every 2nd frame on CPU-only host, played at 12 fps) |

## Story beats (240 f @ 24 fps)

| Frames | Beat |
|---|---|
| 1–70 | Walk straight along the path. Front gardener (straw hat) walks **backwards** facing the ladder; rear gardener (red cap) faces forward. Both grip the end rung with **both hands**. |
| 70–126 | 90° corner turn; ladder tail swings wide over the flower bed. |
| 126 | Rear rail **clips the flower pot** on its stone pillar — pot topples off, leaves burst. |
| 126–205 | **Panic:** ladder rolls up to ~25° with damped oscillation, both gardeners crouch, stagger, shuffle/hop their feet, mouths wide open, eyes wide, brows up, hats tilt — hands never leave the rungs. |
| 205–240 | Ladder steadied, relieved nods, walk on around the corner. |

## Derived AC → implementation → verification

| # | Derived AC | Implementation | Verified by |
|---|---|---|---|
| AC1 | Two gardeners carry one ladder together, one at each end | `GardenerA` at front end, `GardenerB` at rear end, 4.2 m wooden ladder between them (`build_scene.py`) | `verify_scene.py`: `gardeners_at_ladder_ends` (separation ≈ 4.1 m) |
| AC2 | Both hands grip the ladder rungs (hand contact) | Hand targets computed analytically from the ladder pose every frame, placed exactly on the end rungs; glove + finger torus wraps each rung; arms solved shoulder→elbow→hand | `hands_grip_rungs_all_frames`: max hand-to-rung distance < 0.06 m sampled across all 240 frames |
| AC3 | They turn a corner while carrying it | L-shaped path (straight → 90° arc → straight), ladder + gardeners follow with walk cycle, bob and sway | `ladder_turns_corner`: ladder yaw sweeps ≈ 90° |
| AC4 | The ladder hits something | At f126 the swinging rear rail clips the flower pot on the stone pillar; pot topples off the pillar and settles on the ground, leaves burst | `pot_knocked_over`: pot tilt 0° → >60°, drops off pillar |
| AC5 | Ladder tilts / nearly drops | Damped roll (peak ≈ 25°) + pitch + height sag after impact | `ladder_tilts_in_panic`: max roll > 15° in f126–190 |
| AC6 | Frantic steadying （手忙脚乱扶住） | Crouch, counter-lean, lateral stagger, foot shuffle/hops, wide stance — while hands stay glued to the rungs (AC2) | `panic_crouch` + AC2 check during panic frames; preview stills f132/f150 |
| AC7 | Exaggerated expressions / body language | Mouths open >2×, eyes scale up, brows raise, hats tilt/slide, heads snap to the pot then to each other, relieved nod at the end | `panic_expressions`; preview stills |
| AC8 | Garden setting, readable staging | Path, hedges, flower beds, trees, picket fence, watering can; tracking camera | Preview stills / video |
| AC9 | Procedural, no external assets | All geometry/materials generated in `build_scene.py`; no image textures, no HDRI | `no_external_textures` |
| AC10 | Deliverable scene + previews | `.blend` + stills + mp4 in this repo | `frame_range_240_at_24fps`, `camera_set`, `sun_light` |

## Rebuild / render / verify

```bash
BLENDER=~/workspace/blender/blender-4.2.0-linux-x64/blender   # any Blender 4.2
$BLENDER -b --python scripts/build_scene.py -- "$PWD"          # rebuild scene
$BLENDER -b scene/gardeners_ladder.blend --python scripts/verify_scene.py
$BLENDER -b scene/gardeners_ladder.blend --python scripts/render_preview.py -- stills
$BLENDER -b scene/gardeners_ladder.blend --python scripts/render_preview.py -- sequence
ffmpeg -framerate 12 -pattern_type glob -i 'preview/frames/frame_*.png' \
  -c:v libx264 -pix_fmt yuv420p preview/preview.mp4
```

## Notes / limitations

- Stylised low-poly procedural characters (no armature): limb segments are
  solved and baked per frame, which is what guarantees exact hand-to-rung
  contact through the panic wobble. Retiming is easiest by editing the
  beat constants (`HIT_FRAME`, `S_KEYS`, `panic_env`) in `build_scene.py`
  and rebuilding.
- Eevee render settings are stored in the .blend; on a GPU machine the
  sequence renders in well under a minute. Headless CPU-only rendering
  needs `libegl1` for Eevee.
- Not submitted to the ClawHunt platform (per dispatch instructions);
  this repo is the handover package for review/acceptance.

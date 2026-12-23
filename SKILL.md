---
name: electrical-energy-effects
description: "Creates lightning, electric arcs, plasma and energy beams: seeded branching geometry, restrike and flicker timing, HDR glow, light cast on the scene, sparks, in Python, Three.js, GLSL or Blender. Use for a bolt that looks like a zigzag or neon tube, flat flicker, glow with no light on the set, or flash-safety screening. Not for holograms (holographic-effects), spark systems (particle-simulation) or general effects (procedural-vfx)."
license: MIT
compatibility: "Scripts need Python 3.10+ with numpy and Pillow (lightning.py and restrike.py need only the standard library). Optional: Blender 5.x, Node.js 22+ with Chrome for the Three.js example, FFmpeg for video checks."
metadata:
  author: cbevss
  version: "1.0.0"
  collection: cinematic-production-skills
  category: technical
---

# Electrical energy effects

Make discharges that read as electricity: a tree-structured channel, a clipped white core inside a coloured halo, irregular timing, and light that lands on the set. The core principle: **the glow and the light sell the effect, the timing sells the energy, and the line is the smallest part of the picture.**

## Settle first

Inspect the project (renderer, frame rate, shutter, colour pipeline, existing plate or 3D scene), then ask only what changes the result:

1. What are the two end points, in scene units or plate pixels? What must stay readable (logo, face, product)?
2. Physical (storm, spark gap), heightened, or designed (an "energy" that obeys a brand)?
3. Where will it be shown? Broadcast and many platforms have flashing-image limits.
4. Is the deliverable a finished frame, an element on black to composite, or a real-time effect?

`templates/effect-brief.md` records the answers.

## Choose the approach

| Need | Use | Avoid |
|---|---|---|
| Strike or arc in a film, any compositor | `scripts/lightning.py` + `scripts/render_bolt.py` | Stock footage that cannot be re-timed or re-routed |
| Camera moves through it, reflections, depth of field | `scripts/blender_bolt.py` (Cycles) | A flat 2D element on a moving 3D camera |
| Web, interactive, real time | `examples/intermediate/` (fat lines + bloom) | `THREE.Line`: its width stays 1 px on almost all GPUs |
| Sustained directed beam | Nested additive shells with a shader (`beam.mjs`) | Displaced geometry; a beam is straight, its surface moves |
| Electricity crawling over a surface | Preset `surface-crawl`, or route end points along the surface | Free 3D jitter that sinks into the object |
| Contact point | Short streaking sparks and a warm flare | A long particle shower (see particle-simulation) |

## Workflow

1. **Block the end points.** Both ends must sit on something: an electrode, an edge, the ground. On a plate, work in pixels: contact pixel (x, y) becomes the point `x, height - y, 0`, rendered with `--pixel-space`. Exit check: a one-frame render over the plate starts and ends on the contacts.
2. **Generate the channel.** `lightning.py` with a preset, then try seeds. Exit check: in silhouette the main channel is readable at thumbnail size, forks point away from the source toward the target, and no fork crosses a protected area.
3. **Plan the timing** with `restrike.py` before rendering anything. Exit check: strokes are unevenly spaced, the first is brightest, `worst_flashes_per_second` is 3 or lower (use `--safe`), and no warning that strokes fall after the end. To land on frame N use `--start N/fps`; `--snap all` when every stroke must register.
4. **Render in linear light**: thin core far above 1.0, glow with a long tail, one tone curve at the end. Exit check: the core clips to near white, the hue lives in the halo, joints show no beads.
5. **Light the scene.** Lamps along the channel (not one at the middle), driven by the same intensity values as the channel. Exit check: switch the effect off and the surfaces nearby must visibly change.
6. **Composite** by adding in linear light (or Screen in RGB). `render_bolt.py --plate` relights a supplied still or frame folder by multiplying it with a soft copy of the element, then adds the element. Exit check: black areas of the element leave the plate unchanged.
7. **Screen for flashes** with `flash_check.py` on the final frames. Exit check: PASS, and a certified test where the broadcaster requires one.
8. **Sync sound** to the stroke times in the timing JSON (cinematic-sound-design).

## Rules and reasons

- **Displace coarse to fine, offsets shrinking by 2^-H each pass** (H 0.7 to 1.05). Equal offsets at every level give noise, not a channel.
- **Fix the large shape, re-jitter only fine levels** between restrikes (`--epoch`). Return strokes reuse the ionised channel; a new route every frame reads as static.
- **Forks leave at about 16 degrees** (cloud-to-ground), shorter, dimmer and thinner than their parent. Right angles look like circuit traces. Designed arcs may open to 30 to 40 degrees.
- **Show branches on the first return stroke only.** Later strokes light mainly the established channel.
- **Never space flashes evenly.** Interstroke gaps are skewed: geometric mean 57 ms, mean 85 ms. Mean strokes per flash 3.67.
- **Do not fade a lightning flash out smoothly.** Each stroke decays in about 10 ms; between strokes it is dark or holds a dim continuing current.
- **Combine overlapping segments with max, not add**, then bloom the result. Additive joints make a string of beads.
- **Colour the glow, not the core.** A blue core reads as a neon tube.
- **Use two or more glow radii** (tight and very wide). One Gaussian looks like a drop shadow.
- **Disable shadows from the emitter mesh** and give it lamps; emissive curves alone are noisy in path tracers.
- **In FFmpeg convert both layers to `gbrp` before `blend=screen`.** Screening YUV planes turns the picture magenta.
- **Seed everything** and store the seeds with the shot, so an approved bolt can be re-rendered at delivery size.

## Failure, cause, fix

| Failure | Cause | Fix |
|---|---|---|
| Looks like a zigzag or a mountain ridge | Too few levels, or one displacement scale | `--levels` 6 to 8, hurst under 1 |
| Looks like a neon tube or rope | Smoothed spline, coloured core, even width | Polyline or POLY spline, white clipped core, tapering forks |
| Fizzes like TV static | All levels re-randomised every frame | Keep `stable_levels` at 2 to 4, crawl at 8 to 12 Hz |
| Flicker reads as a slideshow | Even on/off pattern | Timing from `restrike.py`, shutter-integrated |
| Floats on top of the plate | No interactive light | Light pass multiplying the plate; contact flare |
| Grey wash over the frame | Bloom threshold below the set's brightness, too much strength | Threshold 1.0 or higher in linear, lower strength, raise core intensity instead |
| Invisible on a bright plate | Additive light has no headroom | Darken the plate behind it, or grade to night before adding |
| Banding in the halo | 8-bit intermediate or no dither | Render in float, dither on output, deliver 10-bit |

## Acceptance criteria

- Main channel starts and ends within 2 px of the intended points.
- Core peak pixel at or above 245/255; halo visibly coloured at 20 px from the core (at 1080p).
- At least one surface changes brightness in step with the channel.
- No more than 3 flashes in any second (`flash_check.py` exit 0).
- Same seed and parameters reproduce identical geometry.
- Nothing the brief protects is crossed or washed out on any frame.

## Scripts

```bash
python "${CLAUDE_SKILL_DIR}/scripts/lightning.py" --preset cloud-to-ground --start 0 10 0 --end 1.2 0 0 --seed 7 --out bolt.json
python "${CLAUDE_SKILL_DIR}/scripts/restrike.py" --mode lightning --seed 1 --fps 24 --safe --out timing.json
python "${CLAUDE_SKILL_DIR}/scripts/render_bolt.py" --bolt bolt.json --timing timing.json --ground 0 --sparks --out-dir out/seq
python "${CLAUDE_SKILL_DIR}/scripts/render_bolt.py" --bolt arc_px.json --timing arc.json --pixel-space --plate plate.png --sparks --out-dir out/comp
python "${CLAUDE_SKILL_DIR}/scripts/flash_check.py" --frames out/seq --fps 24
python "${CLAUDE_SKILL_DIR}/scripts/assemble.py" --frames out/seq --fps 24 --webp strike.webp
blender -b -t 4 --factory-startup --python-exit-code 1 --python "${CLAUDE_SKILL_DIR}/scripts/blender_bolt.py" -- --bolt bolt.json --render strike.png --save strike.blend
```

- `lightning.py`: seeded midpoint displacement with branching to JSON; `--list-presets`.
- `restrike.py`: stroke, continuing current, arc ripple and dropout timing sampled per frame.
- `render_bolt.py`: PNG frames with core, glow, lit ground and sparks; `--element` for black, `--pixel-space` for plate coordinates, `--plate` to relight and composite.
- `blender_bolt.py`: bevelled emissive curves, lamps, wet ground, compositor bloom, keyframed timing.
- `flash_check.py`: screening against ITU-R BT.1702-3 guideline 1; reads frames or video.
- `assemble.py`: animated WebP and contact sheet from frames.

## Read when

| File | Open when |
|---|---|
| `references/fundamentals.md` | Choosing numbers: structure, timing, colour, light, units |
| `references/workflows.md` | Running a specific shot type from start to delivery |
| `references/advanced-techniques.md` | The effect is correct but looks generic |
| `references/quality-control.md` | Before sign-off, including flash safety |
| `references/troubleshooting.md` | Something renders wrong |
| `references/compatibility.md` | Another Blender or Three.js version, or WebGPU |
| `references/sources.md` | A claim needs checking |
| `examples/basic/` | First bolt and still |
| `examples/intermediate/` | Three.js arc and beam, captured headlessly |
| `examples/advanced/` | An arc composited onto a product plate with relight |
| `templates/bolt-presets.json` | Picking or adding a geometry preset |
| `templates/effect-brief.md` | Agreeing a shot before building it |

## Related skills

- holographic-effects: scanlines, Fresnel projections and HUD panels.
- particle-simulation: spark showers, embers and debris as systems.
- procedural-vfx: shockwaves, dissolves, trails and noise fields around the discharge.
- advanced-glsl-shaders: raymarched or multi-pass plasma.
- cinematic-sound-design: cracks, hum and thunder on the stroke times.

If a neighbour is not installed, say where its scope begins, do the basic version and continue.

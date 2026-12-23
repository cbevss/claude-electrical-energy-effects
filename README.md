<p align="center">
  <img src="assets/banner.svg" alt="Electrical Energy Effects: Lightning, arcs and energy beams with believable structure" width="100%">
</p>

# Electrical Energy Effects

> Claude can design, time, render and safety-screen lightning, electric arcs and energy beams in Python, Three.js and Blender.

[![Validate](https://github.com/cbevss/claude-electrical-energy-effects/actions/workflows/validate.yml/badge.svg)](https://github.com/cbevss/claude-electrical-energy-effects/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/cbevss/claude-electrical-energy-effects?sort=semver)](https://github.com/cbevss/claude-electrical-energy-effects/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-compatible-informational)](https://agentskills.io)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-skill-8A63D2)](https://code.claude.com/docs/en/skills)

Electrical effects usually fail in the same ways: a zigzag line, a blue neon core, an even strobe and no light on anything around it. This skill gives Claude the structure, timing statistics, rendering method and flash limits to avoid that, with scripts that produce the result.

![A forked lightning bolt striking a lit ground](assets/previews/strike-still.png)

Rendered by `scripts/render_bolt.py` from `examples/basic/bolt.json` (numpy 2.5.5, Pillow 13.0.0).

## What it does

- Generates seeded lightning and arc geometry (midpoint displacement, branching, sag, planar mode) as JSON.
- Plans strokes, continuing current, arc dropouts and ripple per video frame, integrated over the shutter.
- Renders a white-hot core, multi-radius glow, a lit ground, contact sparks, and elements on black.
- Places an arc at given pixels of a photographed plate, relights the plate and composites the result.
- Builds the same channel in Blender as bevelled emissive curves with lamps and bloom.
- Provides a Three.js arc and a GLSL energy beam with headless frame capture.
- Screens frames or video for flashing that risks photosensitive seizures.

## Use cases

- A storm strike behind a product in a launch film.
- A charging or activation arc between contacts, composited on a photographed plate.
- An energy beam or power-on motif in a web hero or software demo.
- Checking an existing edit with strobing effects before delivery.

## Install

Requires [Claude Code](https://code.claude.com/docs/en/setup). The commands use the [`skills` CLI](https://github.com/vercel-labs/skills), which needs Node.js 22.20 or newer.

Every project on this machine:

```bash
npx skills add cbevss/claude-electrical-energy-effects --agent claude-code --global --yes
```

One project (run in the project root):

```bash
npx skills add cbevss/claude-electrical-energy-effects --agent claude-code --yes
```

Without Node.js, clone the repository into your skills folder under the skill's name:

```bash
git clone https://github.com/cbevss/claude-electrical-energy-effects.git ~/.claude/skills/electrical-energy-effects
```

On Windows PowerShell use `git clone https://github.com/cbevss/claude-electrical-energy-effects.git "$HOME\.claude\skills\electrical-energy-effects"`. For a single project, clone into `.claude/skills/electrical-energy-effects` inside it.

Start a new Claude Code session, or run `/reload-skills`, then type `/electrical-energy-effects`.

To update: `npx skills update electrical-energy-effects --global`. To remove: `npx skills remove electrical-energy-effects --global --agent claude-code`.

To install the whole collection, see [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Use

Claude loads the skill when a task matches its description, or you can call `/electrical-energy-effects` followed by the task.

```text
Add an arc between the two contacts in dock.png, two seconds at 24 fps, and keep the logo clear.
Make a lightning strike behind the bottle that lands on frame 36, as an element on black.
My lightning looks like a neon zigzag. Here is the code; fix it.
Build a blue energy beam in our Three.js hero that powers up when the button is pressed.
Create this bolt as Blender curves with light on the floor and render a still.
Will the strobing in master.mp4 pass a photosensitive flash check?
```

## Example output

| Output | Produced by |
|---|---|
| ![Timed strike](assets/previews/strike-sequence.webp) | `restrike.py` then `render_bolt.py --timing --sparks` |
| ![Arc on a product plate](assets/previews/dock-arc.webp) | `examples/advanced/dock_arc.py`, fictional product |
| ![Three.js arc](assets/previews/threejs-arc.webp) | `examples/intermediate/capture.mjs --effect arc`, three 0.188.0, headless Chrome |
| ![Three.js beam](assets/previews/threejs-beam.webp) | `examples/intermediate/capture.mjs --effect beam`, three 0.188.0, headless Chrome |
| ![Blender strike](assets/previews/blender-strike.jpg) | `scripts/blender_bolt.py`, Blender 5.3.1 Cycles CPU |

Contact sheet of the timed strike, one frame per cell (leader, return stroke, restrike on the main channel, sparks):

![Frame sheet](assets/previews/strike-sheet.jpg)

## Compatibility

| Component | Status |
|---|---|
| Python scripts, Python 3.13 on Windows 11 | Tested |
| Blender 5.3.1, background, Cycles CPU | Tested |
| Three.js 0.188.0, `WebGLRenderer`, headless Chrome (SwiftShader) | Tested |
| FFmpeg 9.1 video input and compositing | Tested |
| Blender 5.0 to 5.2, other browsers, hardware GPUs | Documented, not tested |
| Blender 4.x, macOS | Conceptual |

Details in [references/compatibility.md](references/compatibility.md).

## Requirements

To use the guidance: Claude Code.

To run the scripts:

- Python 3.10 or newer; `numpy` and `Pillow` for rendering and flash screening.
- Blender 5.x for `blender_bolt.py`.
- Node.js 22 or newer and Chrome or Edge for the Three.js example.
- FFmpeg and ffprobe for `flash_check.py --video`.

## Repository structure

```text
SKILL.md                    the working manual Claude follows
references/                 numbers, workflows, techniques, checks, sources
scripts/
  lightning.py              geometry to JSON
  restrike.py               timing to JSON
  render_bolt.py            PNG frames
  blender_bolt.py           Blender curves, light and bloom
  flash_check.py            flash screening
  assemble.py               WebP and contact sheets
  validate.py               repository checks
examples/basic/             one bolt, one still
examples/intermediate/      Three.js arc and beam
examples/advanced/          arc composited on a product plate
templates/                  geometry presets and effect brief
tests/                      pytest suite
assets/previews/            output from the code above
```

## Testing and validation

```bash
python -m pip install -r tests/requirements.txt
python scripts/validate.py
python -m pytest tests -q
```

The tests cover fixed endpoints, the displacement bound, branch counts, determinism, timing statistics and shutter integration, the flash limiter, known-answer flash detection (strobe, ramp, small area, low contrast, saturated red), glow calibration, ground light, pixel placement on a plate, the JSON adapter for Three.js and the example composite. CI runs the two commands on Ubuntu.

Local result on Windows 11 with Python 3.13, numpy 2.5.5, Pillow 13.0.0, pytest 9.2.0 and FFmpeg 9.1: 62 passed, 1 skipped (the Blender test needs `blender` on PATH or `BLENDER` set). The Blender script was run separately in Blender 5.3.1. Not tested: Linux and macOS locally, a hardware GPU, live playback, and agreement with a certified flash analyser.

## Troubleshooting

- Black or missing Blender output: add `--python-exit-code 1` and read the log from the top.
- Three.js capture reports that the page did not start: run `npm install` in `examples/intermediate`.
- FFmpeg composite turns magenta: convert both layers to `gbrp` before `blend`.
- Grey wash from bloom: raise the threshold and lower the strength.

More in [references/troubleshooting.md](references/troubleshooting.md).

## FAQ

**Is this a physical simulation?** No. The structure and timing follow published observations; the geometry is procedural so that it can be directed.

**Can the effect follow a moving product?** Regenerate per frame with new end points and the same seed. The shape stays related while the ends move.

**Does a pass from `flash_check.py` clear a broadcast?** No. It catches problems early. Use the analyser your broadcaster names.

**Do the Python and Three.js bolts match?** No. They share the method, not the random stream. Pass the JSON through `positionsFromJSON` in `examples/intermediate/channels.mjs` if they must match.

## Known limitations

- `render_bolt.py` uses one pinhole camera and no occlusion: composite behind objects with a matte.
- The lit ground is a single flat plane.
- Contact sparks are a short accent, not a particle system.
- The Three.js example has no WebGPU path.
- In Blender the leader appears as the whole channel, dim, instead of growing from the source.
- Flash screening is SDR only and simplified, as described in the quality control reference.
- Dielectric breakdown simulation is described but not implemented.

## Related skills

- [holographic-effects](https://github.com/cbevss/claude-holographic-effects): holograms and HUD projections.
- [particle-simulation](https://github.com/cbevss/claude-particle-simulation): sparks, embers and debris as systems.
- [procedural-vfx](https://github.com/cbevss/claude-procedural-vfx): shockwaves, dissolves, trails and noise fields.
- [advanced-glsl-shaders](https://github.com/cbevss/claude-advanced-glsl-shaders): raymarching and multi-pass shaders.
- [cinematic-sound-design](https://github.com/cbevss/claude-cinematic-sound-design): sound for the strikes.

The collection hub is [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the ground rules and checks.

If this skill saves you time, a star helps other people find it.

## License

[MIT](LICENSE). No third-party assets are bundled; all previews are generated by the code here.

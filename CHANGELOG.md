# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.0.0] - 2026-12-22

### Added

- Skill manual covering lightning, arcs, beams, glow, interactive light, timing and flash safety.
- Reference files for fundamentals, workflows, advanced techniques, quality control, troubleshooting, compatibility and sources.
- `lightning.py`: seeded midpoint displacement with branching, exported as JSON.
- `restrike.py`: lightning and arc timing sampled per frame, with a flash limiter.
- `render_bolt.py`: core, glow, lit ground and contact sparks to PNG sequences, with pixel placement and relit compositing on a plate.
- `blender_bolt.py`: curve builder with emission, lamps, bloom and keyframed timing.
- `flash_check.py`: screening of frames or video against ITU-R BT.1702-3 guideline 1.
- `assemble.py`: animated WebP and contact sheets.
- Three.js arc and beam example with headless capture, a product composite example and a basic example.
- Geometry presets, an effect brief template and a test suite.

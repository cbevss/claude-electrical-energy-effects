# Compatibility

Statuses: `Tested` (run here), `Documented, not tested`, `Conceptual`.

| Item | Status | Notes |
|---|---|---|
| `lightning.py`, `restrike.py` on Python 3.13, Windows 11 | Tested | Standard library only |
| `render_bolt.py`, `flash_check.py`, `assemble.py`, numpy 2.5.5, Pillow 13.0.0 | Tested | |
| Python 3.10 to 3.12 | Conceptual | No newer syntax is used |
| Linux | Conceptual | Not run here; the CI workflow runs the test suite on Ubuntu |
| macOS | Conceptual | |
| `blender_bolt.py`, Blender 5.3.1, Cycles CPU, background | Tested | Stills with and without timing |
| Playing the keyframed `.blend` in the Blender interface | Documented, not tested | Only background rendering was run |
| Blender 5.0 to 5.2 | Documented, not tested | Uses `scene.compositing_node_group` there |
| Blender 4.x | Conceptual | Curve and material code should work with `use_nodes`; the compositor API differs, so pass `--bloom 0` |
| Three.js 0.188.0, `WebGLRenderer`, headless Chrome with SwiftShader | Tested | Arc and beam captures |
| Three.js on a hardware GPU or other browsers | Documented, not tested | |
| `WebGPURenderer` | Documented, not tested | Needs `Line2NodeMaterial` and node-based bloom; the example does not run unchanged |
| playwright-core 1.66.1, Node.js 26 | Tested | |
| FFmpeg 9.1: video input to `flash_check.py`, `blend` in gbrp | Tested | |
| Certified broadcast flash analysers | Not compared | `flash_check.py` is a screening aid |
| HDR (PQ, HLG) flash screening | Not implemented | |

## Version differences that matter

- Blender 5.3 keeps compositor effects in `scene.compositor_effects`; `scene.compositing_node_group` is deprecated and `scene.node_tree` no longer exists. Glare settings (`Type`, `Threshold`, `Strength`, `Size`, `Tint`) are input sockets.
- Three.js changes with every release; the example pins `three` to an exact version. Check the migration guide before raising it.

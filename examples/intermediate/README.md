# Intermediate: Three.js arc and energy beam

A sustained arc between two terminals (fat lines in world units, spurs, contact glow, lamps riding the channel) and a two-shell GLSL beam, both through `UnrealBloomPass` and `OutputPass`.

| File | Role |
|---|---|
| `main.mjs` | Renderer, set, post-processing, `window.renderAt(seconds)` |
| `channels.mjs` | Midpoint displacement with stable coarse levels |
| `arc.mjs` | Arc layers, dropout, interactive light |
| `beam.mjs` | Beam shader: facing profile, seamless scrolling noise |
| `capture.mjs` | Serves the folder and writes PNG frames with headless Chrome |

Run in this folder (Node.js 22 or newer and an installed Chrome):

```bash
npm install
node capture.mjs --effect arc --out out/arc --frames 48
node capture.mjs --effect beam --out out/beam --frames 36
python ../../scripts/assemble.py --frames out/arc --fps 24 --webp out/arc.webp
python ../../scripts/flash_check.py --frames out/arc --fps 24
```

Expected: 960 by 540 frames like `assets/previews/threejs-arc.webp` and `threejs-beam.webp`, and a PASS from the flash screen. Use `--channel msedge` if Chrome is absent. To watch it live, serve this folder over HTTP and open `index.html?effect=arc&play`.

Status: Tested for headless capture (three 0.188.0, playwright-core 1.66.1, Node.js 26, SwiftShader). The live `?play` mode on a hardware GPU is Documented, not tested.

The browser code draws its own random numbers, so a given seed does not reproduce the Python shape. To draw a bolt made by `scripts/lightning.py`, use `positionsFromJSON` in `channels.mjs`.

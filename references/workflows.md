# Workflows

Commands assume the skill root as the working directory.

## A. Storm strike behind a product

1. Grade the plate toward night first; additive light needs headroom. Mark the horizon and the strike point.
2. `python scripts/lightning.py --preset cloud-to-ground --start 0 10 0 --end 1.2 0 0 --seed 7 --out bolt.json`. Try 10 seeds as stills and choose by silhouette.
3. `python scripts/restrike.py --seed 1 --duration 0.75 --safe --out timing.json`. To land the first stroke on frame 36 at 24 fps use `--start 1.5` and a `--duration` that leaves room for the restrikes (0.5 s or more).
4. Element: `python scripts/render_bolt.py --bolt bolt.json --timing timing.json --element --size 1920x1080 --out-dir out/element`.
5. In the composite: sky brightening (large, soft, same intensity curve), rim light on the product from the bolt's side, then add the element behind the product matte.
6. Thunder follows light by about 3 s per kilometre; advertising usually cheats it to near sync.
7. `python scripts/flash_check.py --frames out/comp --fps 24`.

Decision points: bolt behind the product (safest), beside it (needs rim light), or striking it (needs contact sparks, a flare, and approval from the client).

## B. Contact arc on a product (charging, activation)

1. Read the contact positions off the plate in pixels. In a plate 1350 px high, contacts at (300, 800) and (780, 800) give `--start 300 550 0 --end 780 550 0`, because y points up.
2. Preset `arc-contact`; sag 0.1 to 0.2 for a horizontal gap, 0 for a vertical one.
3. `python scripts/restrike.py --mode arc --duration 2 --crawl-hz 12 --dropouts 1.2 --safe --out arc.json`.
4. `python scripts/render_bolt.py --bolt bolt.json --timing arc.json --pixel-space --plate plate.png --sparks --out-dir out/comp`. The plate can also be a folder of numbered frames. Tune `--core-px` to the size of the contacts and `--relight` until nearby surfaces respond. `examples/advanced/dock_arc.py` does the same from Python.
5. Run `flash_check.py` on `out/comp`.
6. Hold the arc under one second in the edit unless it is the subject; it pulls the eye off the product.

## C. Blender hero shot

1. Generate JSON in scene units (metres).
2. `blender -b -t 4 --factory-startup --python-exit-code 1 --python scripts/blender_bolt.py -- --bolt bolt.json --timing timing.json --frame 3 --render hero.png --save hero.blend`
3. Open the saved file in your scene via Append, or add your set to it. Parent nothing to the curves; regenerate them when seeds change.
4. Tune in this order: `--radius` (core thickness), `--emission`, `--light-power`, then `--bloom`.
5. Epochs switch by visibility, so camera motion blur is fine but the channel itself never blurs between shapes.
6. The leader shows as the whole tree, dim; the growing tip exists only in `render_bolt.py`. To grow it in Blender, keyframe each curve's `bevel_factor_end`.

## D. Real-time web (Three.js)

1. Start from `examples/intermediate/`. Keep channel maths on the CPU (a few hundred segments is cheap) and draw with `LineSegments2`.
2. Order: `RenderPass`, `UnrealBloomPass`, `OutputPass`. Set tone mapping on the renderer.
3. Set core colours above 1.0 and the bloom threshold at about 1.0, so only the effect blooms.
4. Update at 10 to 12 Hz, not every display frame: at 120 Hz an arc becomes a blur of noise.
5. Honour `prefers-reduced-motion`: freeze the shape and remove dropouts, as `main.mjs` does.
   To use an approved bolt from `lightning.py`, fetch its JSON and pass `positionsFromJSON(data, level)` from `channels.mjs` to `LineSegmentsGeometry.setPositions`.
6. Capture stills and sequences with `capture.mjs` for review.

## E. Energy beam

1. A beam has a source, a travel direction and a terminus. Give all three: emitter flare, scrolling noise, impact light.
2. Two shells: core (narrow, bright, little turbulence) and sheath (4 times wider, dim, turbulent, hue).
3. Power-up over 4 to 8 frames; a beam that appears at full strength reads as a graphic.
4. Breathe a few percent, never a deep strobe.
5. Where it hits, add a flare, a light on the surface and sparks along the surface normal.

## F. Surface electricity

1. Preset `surface-crawl` in the plane of a face, or generate several short bolts between points sampled on the mesh and offset 1 to 3 mm along the normals.
2. Stagger their lifetimes (3 to 8 frames) so no two restart together.
3. Light the surface from each with small lamps or an emissive map; without it the tracery looks like a decal.

## Handover

Deliver: beauty frames, element on black (16-bit or EXR if the compositor will grade it), the channel and timing JSON with seeds, the flash report, and the stroke times for sound.

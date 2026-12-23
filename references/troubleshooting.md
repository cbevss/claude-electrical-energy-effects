# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `render_bolt: No module named numpy` | Missing dependencies | `python -m pip install numpy pillow` |
| `... is not electrical-channels/1 JSON` | Timing file passed as `--bolt` | Swap the arguments |
| Branches vanish after the first stroke | Intended: later strokes show the main channel | Arc mode keeps spurs; or set all `branches` flags true in the timing JSON |
| `--safe` output looks dimmer and steadier | Surplus flashes are held near the floor | Use fewer strokes, or shrink the effect below a quarter of frame |
| Blender renders black | Camera framing assumes the JSON is y-up | Do not pre-convert coordinates to z-up |
| Blender script "succeeds" with no file | Python errors exit 0 by default | Add `--python-exit-code 1` |
| No bloom in Blender 5.x from old code | `scene.node_tree` was removed; the compositor is a node group | See `add_bloom` in `scripts/blender_bolt.py` |
| `Material.use_nodes` deprecation warnings | 5.x materials always have nodes | Set it only on 4.x |
| Noisy halo or fireflies in Cycles | Emissive curves lighting the set | Keep the lamps, lower emission, raise samples, denoise |
| Three.js lines stay 1 px | `THREE.Line` with `linewidth` | Use `LineSegments2` with `LineMaterial` |
| Fat lines do not draw with `WebGPURenderer` | `LineMaterial` is WebGL only | Use `Line2NodeMaterial` |
| Bloom washes the whole frame | HDR core plus low threshold and high strength | Threshold 1.0, strength 0.3 to 0.5 |
| Colours dull or too dark in Three.js | `OutputPass` missing | Add it last |
| `capture.mjs` cannot start a browser | Chrome not installed | `--channel msedge` |
| `page did not start` | `npm install` not run in the example folder | Run it |
| FFmpeg composite turns magenta or green | Screen applied to YUV planes | `format=gbrp` on both inputs before `blend` |
| `the first stroke falls after the end` | `--start` is later than `--duration` | Raise `--duration` |
| Restrikes in the plan do not show in the frames | They fall while the shutter is closed | `--snap all`, or a wider `--shutter-angle` |
| Arc is upside down or off the plate | Pixel y counted from the top | Use `height - y`, with `--pixel-space` |
| Arc looks frozen | `--crawl-hz 0`, or `stable_levels` equals `levels` | Raise the crawl rate, lower stable levels |
| `flash_check: ffmpeg not found` | Not on PATH | Set `FFMPEG` and `FFPROBE` environment variables |

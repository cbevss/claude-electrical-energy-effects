# Advanced: an arc composited onto a product plate

A fictional charging dock. The script builds the arc and a flash-limited timing plan, renders the effect on black with contact sparks, draws a stand-in plate whose terminals match the arc's ends, relights the plate by multiplication, adds the element in linear light and screens the result.

Run in this folder:

```bash
python dock_arc.py --out out --webp out/dock-arc.webp
```

Outputs in `out/`: `arc.json`, `timing.json`, `element/`, `comp/`, `flash_report.json`. Expected: 48 composite frames and `flash screen PASS`; the animation is `assets/previews/dock-arc.webp`.

For a real plate no Python is needed: put the contact pixels into `lightning.py` as `x, height - y, 0` and run `render_bolt.py --pixel-space --plate plate.png`.

## Compositing the element with FFmpeg

Encode the element, then screen it over your footage (`plate.mp4`, the same size and frame rate) in RGB:

```bash
ffmpeg -framerate 24 -i out/element/frame_%04d.png -c:v libx264 -crf 12 -pix_fmt yuv420p element.mp4
ffmpeg -i plate.mp4 -i element.mp4 -filter_complex "[0:v]format=gbrp[a];[1:v]format=gbrp[b];[a][b]blend=all_mode=screen:shortest=1,format=yuv420p" comp.mp4
```

Without the two `format=gbrp` steps the blend runs on YUV planes. Measured here with FFmpeg 9.1: a background pixel that should stay (13, 13, 13) came out as (133, 0, 160), a solid magenta.

## The same channel in Blender

```bash
blender -b -t 4 --factory-startup --python-exit-code 1 --python ../../scripts/blender_bolt.py -- --bolt ../basic/bolt.json --render out/blender.png --save out/blender.blend
```

The still is `assets/previews/blender-strike.jpg`.

Status: Tested (numpy 2.5.5, Pillow 13.0.0, FFmpeg 9.1, Blender 5.3.1 Cycles CPU, Windows 11).

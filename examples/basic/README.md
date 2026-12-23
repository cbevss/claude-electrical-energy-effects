# Basic: one seeded bolt and a still

Demonstrates the two-step pipeline: geometry to JSON, JSON to a rendered frame with glow and a lit ground.

Run in this folder:

```bash
python ../../scripts/lightning.py --preset cloud-to-ground --start 0 10 0 --end 1.2 0 0 --seed 7 --out bolt.json
python ../../scripts/render_bolt.py --bolt bolt.json --ground 0 --out-dir out
```

Expected: `bolt.json` with 25 channels and 1024 segments (committed here), and `out/frame_0000.png`, the picture in `assets/previews/strike-still.png`.

The timed version, as shown in `assets/previews/strike-sequence.webp`:

```bash
python ../../scripts/restrike.py --seed 1 --duration 0.75 --safe --out out/timing.json
python ../../scripts/render_bolt.py --bolt bolt.json --timing out/timing.json --ground 0 --sparks --size 480x270 --out-dir out/seq --webp out/strike.webp --sheet out/sheet.jpg --sheet-columns 6
python ../../scripts/flash_check.py --frames out/seq --fps 24
```

Status: Tested (Python 3.13.x, numpy 2.5.5, Pillow 13.0.0, Windows 11).

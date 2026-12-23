# Fundamentals

## Contents

1. What a discharge looks like
2. Geometry by midpoint displacement
3. Time
4. Colour and exposure
5. Glow
6. Light on the scene
7. Flashing images

## 1. What a discharge looks like

| Feature | Physical basis | Consequence for the image |
|---|---|---|
| Tortuous channel | The path is built in steps as air breaks down | Jagged at every scale, never a smooth curve |
| Forks | Competing leader paths that did not connect | Forks point from the source toward the target, and end in air |
| Thin channel | The plasma is only centimetres across | The apparent thickness is bloom in the eye and lens |
| Extreme heat | NOAA NSSL gives 18,000 to 60,000 °F for heated air | All visible wavelengths, clipping to white |
| Re-use of the path | Later strokes follow the conducting channel | Same shape, small changes, no new forks |

Dry air at one atmosphere breaks down at about 3 MV/m in a uniform field (3 kV per mm). A story about a battery or a 5 V socket arcing across 10 cm is fiction; that is fine in an advert when it is a designed effect, but do not present it as a demonstration.

Dielectric breakdown models (Niemeyer, Pietronero and Wiesmann; applied to graphics by Kim and Lin) grow the channel cell by cell with a probability proportional to the local potential raised to a power eta. Higher eta gives fewer, straighter branches. They solve a field equation at every step, so use them for hero research shots; midpoint displacement is interactive and directable.

## 2. Geometry by midpoint displacement

Start with one segment. Each pass, move every segment's midpoint perpendicular to it by a random amount, then halve the segments.

```text
points after n passes      2^n + 1
amplitude at pass k        A_k = jitter * chord * 2^(-H k)
largest possible offset    sum over k < n of A_k = jitter * chord * (1 - 2^(-H n)) / (1 - 2^(-H))
```

- `H` (roughness exponent): 1.0 halves the offset each pass; lower values keep more fine detail.
- The bound tells you how far from the straight line the bolt can ever go, which is what you need when it must miss a logo. With `jitter 0.16`, `H 0.82`, `n 8` the bound is 0.36 of the chord; typical excursions are far smaller.
- Levels: the smallest segment should be 2 to 6 px on screen. Displacement makes the path 1.3 to 1.5 times the chord, so a 900 px bolt wants 8 passes (segments average 5 px; 7 passes would give 10) and a 200 px arc wants 6.

Branches in `lightning.py`: sites between 10 % and 75 % of the parent, angle drawn from a normal distribution (mean 16 degrees, deviation 6), length a fraction of the parent's remaining length, intensity multiplied by 0.4 and width by 0.55 per generation, tip tapered to 15 %. The 16 degree mean is the observation attributed to Reed and Wyvill; the other values are design choices.

## 3. Time

Measured cloud-to-ground statistics (high-speed video study, NHESS 2021):

| Quantity | Value |
|---|---|
| Strokes per flash, mean | 3.67 |
| Interstroke interval, geometric mean | 57 ms |
| Interstroke interval, arithmetic mean | 85 ms |
| Continuing current (3 ms or longer), mean duration | 44.5 ms |
| Multiple-stroke flash duration, mean | 371 ms |

`restrike.py` draws intervals from a lognormal with that geometric mean and `sigma = sqrt(2 ln(85/57)) = 0.894`. Stroke count uses a geometric distribution with the same mean, which is a modelling choice.

On film at 24 fps with a 180 degree shutter each frame is open 20.8 ms. A stroke decaying with a 10 ms time constant gives one bright frame; strokes 57 ms apart land one or two frames apart with dark between. The script integrates the envelope over the open shutter instead of point sampling. As on a real camera, a stroke that fires while the shutter is closed is mostly lost: at 180 degrees that is about 4 strokes in 10. The first stroke is therefore moved to the nearest frame start (`--snap first`, the default) so it is always the brightest frame. `--snap all` aligns every stroke, and `--snap none` keeps the raw times.

Mains arcs (transformer-fed) are brightest twice per cycle: 100 Hz on 50 Hz supplies, 120 Hz on 60 Hz. A shutter open for `T` seconds reduces a ripple of frequency `f` by `|sin(pi f T) / (pi f T)|`. For 100 Hz at T = 1/48 s that is 0.04, so a 35 % ripple shows as about 1.4 %. Film-rate cameras barely see mains flicker; visible flicker in a shot comes from the arc moving, dropping out and re-igniting.

## 4. Colour and exposure

- Work in linear light. Core emission 3 to 30 times display white; one tone curve at the end.
- The clipped core turns white by itself. The halo, far below clipping, carries the hue: blue to violet for discharges in air, cyan or a brand colour for designed energy, amber for contact sparks.
- Saturated red flashing is a separate seizure trigger; keep red energy effects steady.
- `render_bolt.py` uses `1 - exp(-exposure * x)` per channel, which drives bright values toward white. AgX in Blender desaturates highlights in a similar way; ACES filmic in Three.js can shift strong blue toward cyan or violet, so check the hue after the tone map.

## 5. Glow

A thin line convolved with a unit-area Gaussian of standard deviation `s` peaks near `r / (s * sqrt 2)` for a line of 1/e radius `r`. `render_bolt.py` inverts this so each scale has a stated peak:

| Scale (fraction of frame height) | Peak relative to core | Reads as |
|---|---|---|
| 0.004 | 0.50 | Edge softness |
| 0.012 | 0.22 | Bloom |
| 0.036 | 0.09 | Halo |
| 0.108 | 0.035 | Haze in the air |

Falling peaks over tripling radii give a long tail like atmospheric scattering. Scale the sigmas with frame height, not pixels, so 4K matches the preview. Haze, rain or fog justifies raising the two wide scales; clean dry air does not.

## 6. Light on the scene

- A long channel is a line source: close to it, light falls off roughly as 1/distance; far away, as 1/distance squared. Several point lamps along the channel reproduce both.
- Irradiance on a floor from a point at height `h` and distance `d` is proportional to `h / d^3` (inverse square times the cosine).
- Drive lamps with the same per-frame values as the channel. One frame of offset is visible.
- On a supplied plate, multiply: `plate * (1 + k * soft_element)`, then add the element. Multiplication keeps surface colour and leaves unlit black alone.

## 7. Flashing images

ITU-R BT.1702-3 (television), for SDR assumed at 200 cd/m2 peak white:

- A potentially harmful flash is a pair of opposing luminance changes of 20 cd/m2 or more where the darker state is below 160 cd/m2.
- Not permitted: more than three flashes in any one second occupying more than 25 % of the screen. Flashes whose leading edges are 334 ms apart or more (60 Hz; 360 ms at 50 Hz) are acceptable.
- A transition to or from saturated red is potentially harmful at any luminance.
- Sequences longer than 5 s may be a risk even when compliant.

WCAG 2.2 (web content) also allows no more than three general or red flashes per second, with its own definition: a change in relative luminance of 10 % or more with the darker state below 0.80, over more than 0.006 steradians (25 % of a 10 degree field).

A real multi-stroke flash at 57 ms spacing is faster than three per second. Keep it within limits by limiting the number of dips, keeping the effect on less than a quarter of the frame, or holding a floor glow between strokes so the change stays small.

# Quality control

## Structure

- [ ] Both ends attach to something visible.
- [ ] Jagged at large and small scale; no segment longer than about 6 px on a hero still.
- [ ] Forks point toward the target side, are dimmer and thinner than their parent, and taper.
- [ ] No beads at joints, no flat line caps visible.
- [ ] Protected areas (logo, face, legal text) are clear on every frame, including the halo.

## Picture

- [ ] Core at or above 245/255 on the peak frame.
- [ ] Hue visible in the halo, not in the core.
- [ ] No banding rings in the glow on a calibrated display.
- [ ] Element render is black where there is no effect (maximum 1/255 with `--element --glow 0` at zero intensity).
- [ ] Composite leaves distant plate pixels within 1/255 of the original.
- [ ] Delivery encode checked: thin bright lines survive at the delivery bitrate and size. On a phone a 2 px core at 1080p can disappear; use 4 px or more for social masters.

## Time

- [ ] Flicker is irregular; the first stroke is the brightest.
- [ ] The channel holds its overall shape between restrikes.
- [ ] Scene light changes on the same frame as the channel.
- [ ] Stroke times are written down and the sound hits them within 1 frame.
- [ ] Seeds and parameters are stored with the shot.

## Flash safety

- [ ] `python scripts/flash_check.py --video master.mp4` exits 0 on the final encode, not only on the element.
- [ ] Checked at every aspect ratio delivered; a crop can push the flashing area above 25 %.
- [ ] No saturated red flashing.
- [ ] No flashing sequence longer than 5 s.
- [ ] Where a broadcaster or platform requires an approved analyser, that result is attached. This script is a screen, not a certificate.
- [ ] Interactive builds respect `prefers-reduced-motion` and do not strobe on load.

## Limits of the screening script

It assumes SDR at 200 cd/m2 peak white with gamma 2.4, analyses at 160 px wide, adds up the pixels that change within about 0.1 s of each other (a slower sweep is not accumulated), measures area over the whole screen, and does not test striped patterns or HDR.

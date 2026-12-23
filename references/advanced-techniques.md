# Advanced techniques

## Direct the silhouette, then randomise

Do not hope a seed gives the composition. Route the channel through art-directed waypoints: generate one bolt per leg (`start -> waypoint -> end`) with fewer levels, then join the point lists. The waypoints carry the design, the displacement carries the physics. Keep waypoint turns under about 45 degrees or the joint reads as a corner.

## Three tiers of brightness

Kim and Lin render a main channel, secondary channels and barely visible side channels. Give the main channel about 1.0, long forks 0.4 and fine twigs 0.16. Equal brightness flattens the tree into a crack pattern.

## Stage the flash in frames

A strike that reads well at 24 fps:

| Frames | Content |
|---|---|
| -2 to -1 | Leader: dim channel growing from the source, forks included |
| 0 | Return stroke: full brightness, lit environment, contact flare |
| 1 | Decay, hue visible, sparks streaking |
| 2 to 4 | Dark or dim continuing current; hold the afterglow on surfaces slightly longer than the channel |
| 5 | One restrike, main channel only, 40 to 70 % |
| 6 on | Sparks and smoke carry the moment |

The environment light outlasting the channel by a frame is a cheat that helps the eye register the event.

## Cheat the exposure

Cut the set 0.5 to 1 stop in the frames before the strike. The strike then reads brighter at the same absolute luminance, so it needs less peak. Ease the dip over several frames and screen the result: a darker set also makes the step to the strike larger.

## Lens response

Add, sparingly and only on the stroke frames: a faint streak along the anamorphic axis, slight chromatic fringing on the halo edge, a veiling lift of the blacks. One of these sells a camera; all of them sell a filter.

## Contact behaviour

- Root flare two to four times the core width, warmer than the channel.
- Sparks launch mostly away from the surface, streak for one shutter interval and die within 0.4 s.
- A scorch mark or glowing spot that cools over 1 to 2 s gives the discharge consequence.
- The attachment point wanders by a few millimetres while the arc sustains; never weld it to one pixel.

## Jacob's ladder and buoyancy

A sustained arc in air heats the gas and rises, which is why it bows upward and why it climbs diverging electrodes until it breaks and restarts at the bottom. Animate the end points upward and restart the epoch at each break.

## Energy that is not lightning

For designed energy (a brand "power" motif) lower `jitter` to 0.05 to 0.08, raise `H` above 1, remove forks, and move pulses along the path: `brightness = 1 + 2 * exp(-((s - v t) / w)^2)` for arc length `s`, speed `v`, pulse width `w`. The pulse direction tells the audience where power flows.

## Resolution independence

Keep geometry in scene units and every screen size (core, glow sigmas) as a fraction of frame height. Re-frame for 9:16 by regenerating with new end points and the same seed rather than cropping the 16:9 render.

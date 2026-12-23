// Midpoint displacement in the browser. Same structure as scripts/lightning.py (coarse levels keyed to
// the seed, fine levels also to the epoch) but with its own random stream, so shapes differ from Python's.

function mulberry32(a) {
  return function () {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const keyed = (...parts) => mulberry32(parts.reduce((h, p) => Math.imul(h ^ (p + 0x9e3779b9), 0x85ebca6b), 17));

export function displace(start, end, { levels = 7, jitter = 0.13, hurst = 0.75, seed = 1, channel = 0,
  epoch = 0, stableLevels = 2 } = {}) {
  let points = [start.clone(), end.clone()];
  let amplitude = jitter * start.distanceTo(end);
  for (let level = 0; level < levels; level++) {
    const random = keyed(seed, channel, level, level < stableLevels ? 0 : epoch + 1);
    const out = [points[0]];
    for (let i = 1; i < points.length; i++) {
      const a = points[i - 1], b = points[i];
      const d = b.clone().sub(a).normalize();
      const helper = Math.abs(d.z) < 0.9 ? start.clone().set(0, 0, 1) : start.clone().set(1, 0, 0);
      const u = helper.cross(d).normalize();
      const v = d.clone().cross(u);
      const r = amplitude * Math.sqrt(random()), theta = 2 * Math.PI * random();
      out.push(a.clone().add(b).multiplyScalar(0.5)
        .addScaledVector(u, r * Math.cos(theta)).addScaledVector(v, r * Math.sin(theta)), b);
    }
    points = out;
    amplitude *= 2 ** -hurst;
  }
  return points;
}

export function arcTree(start, end, { seed = 1, epoch = 0, sag = 0.16, spurs = 3 } = {}) {
  const chord = start.distanceTo(end);
  const main = displace(start, end, { seed, epoch });
  const n = main.length - 1;
  main.forEach((p, i) => { p.y += 4 * sag * chord * (i / n) * (1 - i / n); });
  const branches = [];
  const random = keyed(seed, 99, Math.floor(epoch / 2));   // spurs live for two epochs
  for (let k = 0; k < spurs; k++) {
    const i = Math.floor((0.15 + 0.7 * random()) * n);
    const tip = main[i].clone();
    tip.x += (random() - 0.5) * 0.35 * chord;
    tip.y += (random() - 0.2) * 0.28 * chord;
    tip.z += (random() - 0.5) * 0.2 * chord;
    branches.push(displace(main[i], tip, { seed, epoch, channel: k + 1, levels: 5 }));
  }
  return { main, branches };
}

// Use a bolt from scripts/lightning.py: the segments of every channel at one branch level (0 = main), in the
// JSON's units with y up. Pass the result to LineSegmentsGeometry.setPositions, one line layer per level.
export function positionsFromJSON(data, level = 0) {
  const out = [];
  for (const { level: own, points } of data.channels) {
    if (own !== level) continue;
    for (let i = 1; i < points.length; i++) out.push(...points[i - 1], ...points[i]);
  }
  return out;
}

// LineSegments2 wants a flat [ax, ay, az, bx, by, bz, ...] list
export function segmentPositions(polylines) {
  const out = [];
  for (const line of polylines) {
    for (let i = 1; i < line.length; i++) out.push(...line[i - 1].toArray(), ...line[i].toArray());
  }
  return out;
}

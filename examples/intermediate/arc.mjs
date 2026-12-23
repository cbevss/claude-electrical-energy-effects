import * as THREE from 'three';
import { LineSegments2 } from 'three/addons/lines/LineSegments2.js';
import { LineSegmentsGeometry } from 'three/addons/lines/LineSegmentsGeometry.js';
import { LineMaterial } from 'three/addons/lines/LineMaterial.js';
import { arcTree, segmentPositions } from './channels.mjs';

// New fine shape 12 times a second (every second frame at 24 fps). Faster turns into noise.
const CRAWL_HZ = 12;

function lineLayer(scene, linewidth, colour, gain) {
  const material = new LineMaterial({
    linewidth, worldUnits: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  });
  material.color.set(colour).multiplyScalar(gain);   // linear values above 1 feed the bloom
  const object = new LineSegments2(new LineSegmentsGeometry(), material);
  object.frustumCulled = false;
  scene.add(object);
  return {
    set(polylines, level) {
      object.geometry.dispose();
      object.geometry = new LineSegmentsGeometry().setPositions(segmentPositions(polylines));
      material.color.set(colour).multiplyScalar(gain * level);
      object.visible = level > 0.01;
    },
  };
}

export function makeArc(scene, start, end) {
  const core = lineLayer(scene, 0.011, 0xaebcff, 3.2);
  const sheath = lineLayer(scene, 0.034, 0x2234ff, 0.7);
  const spurs = lineLayer(scene, 0.005, 0x8fa4ff, 2.2);
  // The arc's light on the set: a few point lamps riding the channel, decay 2 (inverse square).
  const lamps = [0.2, 0.5, 0.8].map(() => new THREE.PointLight(0x5a73ff, 1, 0, 2));
  const contacts = [start, end].map(() => new THREE.PointLight(0xffb066, 0.15, 1.2, 2));
  contacts.forEach((lamp, i) => lamp.position.copy(i ? end : start).add(new THREE.Vector3(0, 0.05, 0.2)));
  scene.add(...lamps, ...contacts);

  return {
    bloom: { strength: 0.42, radius: 0.3, threshold: 1.0 },
    update(seconds) {
      const epoch = Math.floor(seconds * CRAWL_HZ + 1e-6);
      // gentle ripple plus a short dropout once every 1.6 s
      const level = (seconds % 1.6) > 1.5 ? 0 : 0.85 + 0.15 * Math.sin(2 * Math.PI * 7.3 * seconds);
      const { main, branches } = arcTree(start, end, { seed: 11, epoch });
      core.set([main], level);
      sheath.set([main], level);
      spurs.set(branches, level);
      lamps.forEach((lamp, i) => {
        lamp.position.copy(main[Math.floor((0.2 + 0.3 * i) * (main.length - 1))]);
        lamp.intensity = 1.6 * level;
      });
      contacts.forEach((lamp) => { lamp.intensity = 0.25 * level; });
    },
  };
}

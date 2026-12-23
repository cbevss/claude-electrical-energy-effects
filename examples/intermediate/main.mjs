// ?effect=arc (default) or ?effect=beam. window.renderAt(seconds) draws one deterministic frame.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { makeArc } from './arc.mjs';
import { makeBeam } from './beam.mjs';

const query = new URLSearchParams(location.search);
const width = Number(query.get('w') || 960), height = Number(query.get('h') || 540);

const renderer = new THREE.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
renderer.setSize(width, height);
renderer.toneMapping = THREE.ACESFilmicToneMapping;   // applied by OutputPass
renderer.toneMappingExposure = 1.0;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x010207);
const camera = new THREE.PerspectiveCamera(32, width / height, 0.1, 50);
camera.position.set(0, 1.15, 5.4);
camera.lookAt(0, 0.62, 0);

// A very low fill so the set is readable between pulses.
scene.add(new THREE.HemisphereLight(0x33405e, 0x050505, 0.6));

// A dark, slightly glossy floor and two metal terminals give the light somewhere to land.
const floor = new THREE.Mesh(new THREE.PlaneGeometry(20, 20),
  new THREE.MeshStandardMaterial({ color: 0x1a1d24, roughness: 0.45, metalness: 0.2 }));
floor.rotation.x = -Math.PI / 2;
scene.add(floor);
const metal = new THREE.MeshStandardMaterial({ color: 0x8a909c, roughness: 0.35, metalness: 0.9 });
for (const x of [-1.5, 1.5]) {
  const post = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.1, 0.8, 32), metal);
  post.position.set(x, 0.4, 0);
  const ball = new THREE.Mesh(new THREE.SphereGeometry(0.13, 32, 16), metal);
  ball.position.set(x, 0.86, 0);
  scene.add(post, ball);
}

const make = query.get('effect') === 'beam' ? makeBeam : makeArc;
const effect = make(scene, new THREE.Vector3(-1.37, 0.88, 0), new THREE.Vector3(1.37, 0.88, 0));

// EffectComposer's default targets are half float, so values above 1 survive until tone mapping.
const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
composer.addPass(new UnrealBloomPass(new THREE.Vector2(width, height),
  effect.bloom.strength, effect.bloom.radius, effect.bloom.threshold));
composer.addPass(new OutputPass());

window.renderAt = (seconds) => {
  effect.update(seconds);
  composer.render();
};
window.renderAt(Number(query.get('t') || 0));
window.ready = true;
// Visitors who ask for reduced motion get one steady frame: no crawl, no dropouts.
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
if (still) window.renderAt(0.5);
else if (query.has('play')) renderer.setAnimationLoop((ms) => window.renderAt(ms / 1000));

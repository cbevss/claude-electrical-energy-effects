import * as THREE from 'three';

// An energy beam as two nested open cylinders. Brightness follows how squarely the surface faces the
// camera, which reads as a volume with a soft edge; noise scrolls along the axis to show direction.
const vertexShader = /* glsl */ `
  varying vec2 vUv;
  varying vec3 vNormal;
  varying vec3 vView;
  void main() {
    vUv = uv;
    vec4 view = modelViewMatrix * vec4(position, 1.0);
    vNormal = normalize(normalMatrix * normal);
    vView = -view.xyz;
    gl_Position = projectionMatrix * view;
  }`;

const fragmentShader = /* glsl */ `
  uniform float uTime;        // seconds
  uniform float uSpeed;       // noise travel, beam lengths per second
  uniform float uGain;        // linear brightness at the centre line
  uniform float uSharpness;   // profile exponent: higher is a tighter core
  uniform float uTurbulence;  // 0 = solid rod, 1 = fully broken up
  uniform vec3 uColour;
  varying vec2 vUv;
  varying vec3 vNormal;
  varying vec3 vView;

  float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  // value noise periodic around the cylinder (x), so there is no seam
  float noise(vec2 p, float period) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float x0 = mod(i.x, period), x1 = mod(i.x + 1.0, period);
    return mix(mix(hash(vec2(x0, i.y)), hash(vec2(x1, i.y)), f.x),
               mix(hash(vec2(x0, i.y + 1.0)), hash(vec2(x1, i.y + 1.0)), f.x), f.y);
  }

  void main() {
    float facing = abs(dot(normalize(vNormal), normalize(vView)));
    float profile = pow(facing, uSharpness);
    float along = vUv.y - uTime * uSpeed;
    float n = 0.65 * noise(vec2(vUv.x * 6.0, along * 22.0), 6.0)
            + 0.35 * noise(vec2(vUv.x * 12.0, along * 57.0), 12.0);
    float body = mix(1.0, smoothstep(0.2, 0.85, n) * 1.8, uTurbulence);
    float ends = smoothstep(0.0, 0.04, vUv.y) * smoothstep(1.0, 0.96, vUv.y);
    gl_FragColor = vec4(uColour * uGain * profile * body * ends, 1.0);
  }`;

export function beamMaterial({ colour, gain, sharpness, turbulence, speed }) {
  return new THREE.ShaderMaterial({
    vertexShader,
    fragmentShader,
    uniforms: {
      uTime: { value: 0 }, uSpeed: { value: speed }, uGain: { value: gain },
      uSharpness: { value: sharpness }, uTurbulence: { value: turbulence },
      uColour: { value: new THREE.Color(colour) },
    },
    transparent: true,
    depthWrite: false,            // additive light must not hide what is behind it
    blending: THREE.AdditiveBlending,
  });
}

export function makeBeam(scene, start, end) {
  const length = start.distanceTo(end);
  const layers = [
    { radius: 0.028, material: beamMaterial({ colour: 0x8fd0ff, gain: 3.0, sharpness: 1.5, turbulence: 0.25, speed: 1.6 }) },
    { radius: 0.11, material: beamMaterial({ colour: 0x0757ff, gain: 1.1, sharpness: 2.5, turbulence: 0.85, speed: 0.9 }) },
  ];
  for (const { radius, material } of layers) {
    const mesh = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, length, 48, 1, true), material);
    mesh.position.copy(start).add(end).multiplyScalar(0.5);
    mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), end.clone().sub(start).normalize());
    scene.add(mesh);
  }
  const lamps = [-0.6, 0, 0.6].map((x) => {
    const lamp = new THREE.PointLight(0x2f8fff, 1.2, 0, 2);
    lamp.position.set(x * length / 2, start.y, 0);
    scene.add(lamp);
    return lamp;
  });

  return {
    bloom: { strength: 0.35, radius: 0.3, threshold: 1.0 },
    update(seconds) {
      // power-up over 0.25 s, then a shallow 9 Hz breathing on a small part of the frame
      const level = Math.min(1, seconds / 0.25 + 0.15) * (0.94 + 0.06 * Math.sin(2 * Math.PI * 9 * seconds));
      layers.forEach(({ material }, i) => {
        material.uniforms.uTime.value = seconds;
        material.uniforms.uGain.value = (i ? 1.1 : 3.0) * level;
      });
      lamps.forEach((lamp) => { lamp.intensity = 1.2 * level; });
    },
  };
}

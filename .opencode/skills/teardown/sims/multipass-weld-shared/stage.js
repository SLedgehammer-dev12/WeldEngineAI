// Studio Stage for Multi-Pass Weld & Heat Input Simulator
import * as THREE from 'three';
import {buildWeldAssembly} from './weld.js';

export function createWeldStage({canvas}) {
  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    powerPreference: 'high-performance',
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.1;
  renderer.localClippingEnabled = true;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#0a0f1d');

  const camera = new THREE.PerspectiveCamera(40, 16 / 9, 0.1, 100);
  camera.position.set(0, 4.5, 7.5);
  camera.lookAt(0, 0.8, 0);

  // ------------------------------------------------------------ Lights
  const ambLight = new THREE.AmbientLight('#94a3b8', 0.65);
  scene.add(ambLight);

  const keyLight = new THREE.DirectionalLight('#ffffff', 1.8);
  keyLight.position.set(6, 10, 8);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.width = 2048;
  keyLight.shadow.mapSize.height = 2048;
  scene.add(keyLight);

  const fillLight = new THREE.DirectionalLight('#f97316', 0.7); // warm weld glow fill
  fillLight.position.set(-6, 3, -5);
  scene.add(fillLight);

  // ------------------------------------------------------------ Ground
  const grid = new THREE.GridHelper(16, 32, '#1e293b', '#0f172a');
  grid.position.y = -0.05;
  scene.add(grid);

  // ------------------------------------------------------------ Assembly
  const assembly = buildWeldAssembly();
  scene.add(assembly.root);

  function resize(w, h, pr = window.devicePixelRatio || 1) {
    renderer.setPixelRatio(pr);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }

  function render(evaluation) {
    assembly.update(evaluation);
    renderer.render(scene, camera);
  }

  return {
    scene,
    camera,
    renderer,
    assembly,
    resize,
    render,
  };
}

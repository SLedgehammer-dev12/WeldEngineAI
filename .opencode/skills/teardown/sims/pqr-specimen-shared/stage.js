// Studio Stage & Lighting for PQR Specimen Exploded Simulator
import * as THREE from 'three';
import {buildPqrAssembly} from './specimens.js';

export function createPqrStage({canvas}) {
  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: true,
    powerPreference: 'high-performance',
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#0b1120'); // deep steel studio navy

  const camera = new THREE.PerspectiveCamera(40, 16 / 9, 0.1, 100);
  camera.position.set(4.8, 3.6, 5.2);
  camera.lookAt(0, 0, 0);

  // ------------------------------------------------------------ Lights
  const ambLight = new THREE.AmbientLight('#94a3b8', 0.7);
  scene.add(ambLight);

  const keyLight = new THREE.DirectionalLight('#ffffff', 1.9);
  keyLight.position.set(7, 10, 8);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.width = 2048;
  keyLight.shadow.mapSize.height = 2048;
  scene.add(keyLight);

  const fillLight = new THREE.DirectionalLight('#38bdf8', 0.9);
  fillLight.position.set(-8, 3, -6);
  scene.add(fillLight);

  const rimLight = new THREE.DirectionalLight('#a855f7', 0.5);
  rimLight.position.set(0, -6, 5);
  scene.add(rimLight);

  // ------------------------------------------------------------ Floor Grid
  const grid = new THREE.GridHelper(14, 28, '#334155', '#1e293b');
  grid.position.y = -2.2;
  scene.add(grid);

  // ------------------------------------------------------------ Assembly
  const assembly = buildPqrAssembly();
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

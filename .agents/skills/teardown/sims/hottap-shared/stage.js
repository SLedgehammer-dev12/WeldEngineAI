// Studio stage & camera for Hot-Tap Simulator
import * as THREE from 'three';
import {buildHotTapAssembly} from './hottap.js';

export function createHotTapStage({canvas}) {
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
  scene.background = new THREE.Color('#0f172a'); // deep engineering slate/navy

  const camera = new THREE.PerspectiveCamera(42, 16 / 9, 0.1, 100);
  camera.position.set(0, 3.2, 7.8);
  camera.lookAt(0, 2.2, 0);

  // ------------------------------------------------------------ Lighting
  const ambLight = new THREE.AmbientLight('#94a3b8', 0.65);
  scene.add(ambLight);

  const keyLight = new THREE.DirectionalLight('#ffffff', 1.8);
  keyLight.position.set(5, 10, 7);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.width = 2048;
  keyLight.shadow.mapSize.height = 2048;
  keyLight.shadow.bias = -0.0001;
  scene.add(keyLight);

  const fillLight = new THREE.DirectionalLight('#38bdf8', 0.85); // cyan fill
  fillLight.position.set(-6, 4, -4);
  scene.add(fillLight);

  const rimLight = new THREE.DirectionalLight('#f59e0b', 0.45); // amber rim
  rimLight.position.set(0, -5, -6);
  scene.add(rimLight);

  // ------------------------------------------------------------ Ground Grid Studio
  const grid = new THREE.GridHelper(16, 32, '#334155', '#1e293b');
  grid.position.y = -1.8;
  scene.add(grid);

  // ------------------------------------------------------------ Hot Tap Machine
  const mach = buildHotTapAssembly();
  scene.add(mach.root);

  // ------------------------------------------------------------ Resize & Render
  function resize(w, h, pr = window.devicePixelRatio || 1) {
    renderer.setPixelRatio(pr);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }

  function render(pose) {
    mach.update(pose);
    renderer.render(scene, camera);
  }

  function setQuality(q) {
    if (q.shadow) {
      keyLight.shadow.mapSize.width = q.shadow;
      keyLight.shadow.mapSize.height = q.shadow;
    }
  }

  return {
    scene,
    camera,
    renderer,
    mach,
    resize,
    render,
    setQuality,
  };
}

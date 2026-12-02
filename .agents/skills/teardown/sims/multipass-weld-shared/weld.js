// 3D Multi-Pass Bevel Joint & Traveling Torch Assembly (Three.js)
import * as THREE from 'three';
import {JOINT, PASSES} from './kin.js';

export function buildWeldAssembly() {
  const root = new THREE.Group();

  const SCALE = 0.05; // mm to scene units
  const T = JOINT.thicknessMm * SCALE; // approx 1.27
  const L = JOINT.lengthMm * SCALE; // approx 16.0
  const W_plate = 80.0 * SCALE; // width of each plate half

  const CLIP_TRANSVERSE = new THREE.Plane(new THREE.Vector3(1, 0, 0), 0);
  const CLIP_LONGITUDINAL = new THREE.Plane(new THREE.Vector3(0, 0, 1), 0);
  let activeMode = 'solid'; // 'solid' | 'transverse' | 'longitudinal'

  // ------------------------------------------------------------ Materials
  const matPlate = new THREE.MeshStandardMaterial({
    color: '#475569', // structural plate steel
    metalness: 0.8,
    roughness: 0.4,
    side: THREE.DoubleSide,
  });

  const matWeldCold = new THREE.MeshStandardMaterial({
    color: '#d97706', // solidified bronze/amber weld metal
    metalness: 0.7,
    roughness: 0.35,
  });

  const matWeldHot = new THREE.MeshStandardMaterial({
    color: '#f97316', // glowing red-hot weld pool trailing edge
    emissive: '#ea580c',
    emissiveIntensity: 0.6,
  });

  const matHAZ = new THREE.MeshStandardMaterial({
    color: '#7c3aed', // purple heat-affected zone boundary
    transparent: true,
    opacity: 0.45,
  });

  const matTorchBody = new THREE.MeshStandardMaterial({
    color: '#0f172a',
    metalness: 0.9,
    roughness: 0.2,
  });

  const matTorchNozzle = new THREE.MeshStandardMaterial({
    color: '#b45309', // copper gas cup
    metalness: 0.85,
    roughness: 0.3,
  });

  const allMaterials = [matPlate, matWeldCold, matWeldHot, matHAZ, matTorchBody, matTorchNozzle];

  // ------------------------------------------------------------ 1. Base Metal Plates (V-Bevel)
  const plateLeftGeo = new THREE.BoxGeometry(L, T, W_plate);
  plateLeftGeo.translate(0, T / 2, -W_plate / 2 - 0.08);
  const plateLeftMesh = new THREE.Mesh(plateLeftGeo, matPlate);

  const plateRightGeo = new THREE.BoxGeometry(L, T, W_plate);
  plateRightGeo.translate(0, T / 2, W_plate / 2 + 0.08);
  const plateRightMesh = new THREE.Mesh(plateRightGeo, matPlate);

  root.add(plateLeftMesh, plateRightMesh);

  // ------------------------------------------------------------ 2. Weld Beads
  const beadMeshes = [];

  PASSES.forEach((p) => {
    const bW = p.widthMm * SCALE;
    const bH = p.heightMm * SCALE;
    const bY = p.yPos * SCALE;
    const bZ = p.zPos * SCALE;

    // Elliptical cross-section bead along X
    const beadGeo = new THREE.CylinderGeometry(bW / 2, bW / 2, L * 0.98, 24);
    beadGeo.rotateZ(Math.PI / 2);
    beadGeo.scale(1, bH / bW, 1);

    const beadMesh = new THREE.Mesh(beadGeo, matWeldCold);
    beadMesh.position.set(0, bY, bZ);
    beadMesh.userData = {id: p.id, targetY: bY, targetZ: bZ};
    beadMeshes.push(beadMesh);
    root.add(beadMesh);
  });

  // ------------------------------------------------------------ 3. Welding Torch & Electric Arc
  const torchGroup = new THREE.Group();

  // Cylindrical Torch Handle
  const handleGeo = new THREE.CylinderGeometry(0.22, 0.22, 2.8, 24);
  const handleMesh = new THREE.Mesh(handleGeo, matTorchBody);
  handleMesh.position.y = 1.8;
  torchGroup.add(handleMesh);

  // Conical Gas Nozzle
  const nozzleGeo = new THREE.CylinderGeometry(0.24, 0.38, 0.9, 24);
  const nozzleMesh = new THREE.Mesh(nozzleGeo, matTorchNozzle);
  nozzleMesh.position.y = 0.55;
  torchGroup.add(nozzleMesh);

  // Electrode Tip
  const tipGeo = new THREE.CylinderGeometry(0.04, 0.04, 0.45, 12);
  const tipMesh = new THREE.Mesh(tipGeo, matWeldCold);
  tipMesh.position.y = 0.12;
  torchGroup.add(tipMesh);

  // Dynamic Electric Arc Light
  const arcLight = new THREE.PointLight('#60a5fa', 3.5, 4.2);
  arcLight.position.set(0, 0, 0);
  torchGroup.add(arcLight);

  // Arc Flare Sphere
  const arcGlowGeo = new THREE.SphereGeometry(0.12, 16, 16);
  const arcGlowMat = new THREE.MeshBasicMaterial({color: '#93c5fd'});
  const arcGlowMesh = new THREE.Mesh(arcGlowGeo, arcGlowMat);
  torchGroup.add(arcGlowMesh);

  root.add(torchGroup);

  // ------------------------------------------------------------ Update Frame
  function update(evaluation) {
    const activePass = evaluation.activePass;
    const seamX = (evaluation.seamProgress - 0.5) * (L * 0.9);

    // Position torch at active bead height & travel progress
    const bY = activePass.yPos * SCALE;
    const bZ = activePass.zPos * SCALE;
    torchGroup.position.set(seamX, bY + 0.25, bZ);

    // Flicker arc light
    arcLight.intensity = 2.8 + Math.random() * 1.5;

    // Show only beads up to current active pass
    beadMeshes.forEach((mesh) => {
      if (mesh.userData.id <= activePass.id) {
        mesh.visible = true;
        mesh.material = mesh.userData.id === activePass.id ? matWeldHot : matWeldCold;
      } else {
        mesh.visible = false;
      }
    });
  }

  // ------------------------------------------------------------ Slicing Modes
  function setSlicingMode(mode) {
    activeMode = mode;
    if (mode === 'transverse') {
      allMaterials.forEach((m) => {
        m.clippingPlanes = [CLIP_TRANSVERSE];
        m.clipShadows = true;
      });
    } else if (mode === 'longitudinal') {
      allMaterials.forEach((m) => {
        m.clippingPlanes = [CLIP_LONGITUDINAL];
        m.clipShadows = true;
      });
    } else {
      // Full 3D
      allMaterials.forEach((m) => {
        m.clippingPlanes = null;
      });
    }
  }

  return {
    root,
    beadMeshes,
    torchGroup,
    update,
    setSlicingMode,
  };
}

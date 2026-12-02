// 3D Procedural Geometries for PQR Pipe Coupon & Exploding Test Specimens
import * as THREE from 'three';
import {PIPE_COUPON, SPECIMENS} from './kin.js';

export function buildPqrAssembly() {
  const root = new THREE.Group();

  const SCALE = 0.01; // mm to scene units
  const R_pipe = (PIPE_COUPON.od / 2) * SCALE; // approx 1.10
  const T_pipe = PIPE_COUPON.wt * SCALE;
  const L_pipe = PIPE_COUPON.length * SCALE; // 4.6

  // ------------------------------------------------------------ Materials
  const matPipe = new THREE.MeshStandardMaterial({
    color: '#334155', // dark steel
    metalness: 0.85,
    roughness: 0.35,
    side: THREE.DoubleSide,
  });

  const matWeldBead = new THREE.MeshStandardMaterial({
    color: '#f59e0b', // amber weld metal
    metalness: 0.6,
    roughness: 0.5,
  });

  const matCavity = new THREE.MeshBasicMaterial({
    color: '#020617', // near black recessed cavity slot
  });

  // ------------------------------------------------------------ 1. Pipe Body & Weld Seam
  const pipeGroup = new THREE.Group();
  const pipeGeo = new THREE.CylinderGeometry(R_pipe, R_pipe, L_pipe, 64, 1, true);
  pipeGeo.rotateZ(Math.PI / 2); // align along X axis
  const pipeMesh = new THREE.Mesh(pipeGeo, matPipe);
  pipeGroup.add(pipeMesh);

  // Circumferential Weld Seam Reinforcement
  const weldGeo = new THREE.TorusGeometry(R_pipe * 0.99, 0.045, 16, 64);
  weldGeo.rotateY(Math.PI / 2);
  const weldMesh = new THREE.Mesh(weldGeo, matWeldBead);
  pipeGroup.add(weldMesh);
  root.add(pipeGroup);

  // ------------------------------------------------------------ 2. Specimen Meshes & Cavities
  const specimenMeshes = [];
  const cavityMeshes = [];

  SPECIMENS.forEach((sp) => {
    const rad = (sp.angleDeg * Math.PI) / 180;
    const normX = Math.sin(rad);
    const normY = Math.cos(rad);

    const specGroup = new THREE.Group();
    const matSpec = new THREE.MeshStandardMaterial({
      color: sp.color,
      metalness: 0.8,
      roughness: 0.3,
    });

    let geo;
    const len = sp.length * SCALE;
    const wt = sp.thickness * SCALE;

    if (sp.type === 'TENSILE') {
      // Dogbone reduced section: grip ends (30mm) + reduced center (19mm)
      const wGrip = sp.widthGrip * SCALE;
      const wRed = sp.widthReduced * SCALE;
      // Build 3 segments
      const g1 = new THREE.BoxGeometry(len * 0.35, wt, wGrip);
      g1.translate(-len * 0.32, 0, 0);
      const gCenter = new THREE.BoxGeometry(len * 0.3, wt, wRed);
      const g2 = new THREE.BoxGeometry(len * 0.35, wt, wGrip);
      g2.translate(len * 0.32, 0, 0);

      const m1 = new THREE.Mesh(g1, matSpec);
      const mC = new THREE.Mesh(gCenter, matSpec);
      const m2 = new THREE.Mesh(g2, matSpec);
      specGroup.add(m1, mC, m2);

      // Central weld seam mark on specimen
      const wMarkGeo = new THREE.BoxGeometry(0.12, wt * 1.15, wRed * 1.05);
      const wMarkMesh = new THREE.Mesh(wMarkGeo, matWeldBead);
      specGroup.add(wMarkMesh);
    } else if (sp.type === 'NICK_BREAK') {
      const w = sp.width * SCALE;
      geo = new THREE.BoxGeometry(len, wt, w);
      const m = new THREE.Mesh(geo, matSpec);
      specGroup.add(m);

      // Transverse V-notches cut on sides at weld center
      const notchGeo = new THREE.ConeGeometry(0.04, 0.08, 4);
      notchGeo.rotateZ(Math.PI / 2);
      const n1 = new THREE.Mesh(notchGeo, matWeldBead);
      n1.position.set(0, 0, w / 2);
      const n2 = new THREE.Mesh(notchGeo, matWeldBead);
      n2.position.set(0, 0, -w / 2);
      n2.rotateY(Math.PI);
      specGroup.add(n1, n2);
    } else if (sp.type === 'CHARPY') {
      const charpyLen = sp.length * SCALE * 2.2; // slight scale for visibility
      const charpyW = sp.width * SCALE * 2.2;
      geo = new THREE.BoxGeometry(charpyLen, charpyW, charpyW);
      const m = new THREE.Mesh(geo, matSpec);
      specGroup.add(m);
      // 45 deg V notch
      const nGeo = new THREE.ConeGeometry(0.04, 0.09, 4);
      const nMesh = new THREE.Mesh(nGeo, matWeldBead);
      nMesh.position.set(0, charpyW / 2, 0);
      nMesh.rotateX(Math.PI);
      specGroup.add(nMesh);
    } else {
      // Bend specimen (Root or Face bend)
      const w = sp.width * SCALE;
      geo = new THREE.BoxGeometry(len, wt, w);
      const m = new THREE.Mesh(geo, matSpec);
      specGroup.add(m);
      // Weld center
      const wMark = new THREE.Mesh(new THREE.BoxGeometry(0.14, wt * 1.15, w * 1.05), matWeldBead);
      specGroup.add(wMark);
    }

    // Base position tangential to pipe surface
    specGroup.position.set(0, normY * R_pipe, normX * R_pipe);
    specGroup.rotation.x = -rad;

    // Recessed Cavity Slot left on pipe
    const cavGeo = new THREE.BoxGeometry(len * 1.02, wt * 0.95, (sp.width || sp.widthGrip) * SCALE * 1.04);
    const cavMesh = new THREE.Mesh(cavGeo, matCavity);
    cavMesh.position.copy(specGroup.position);
    cavMesh.rotation.copy(specGroup.rotation);
    cavityMeshes.push(cavMesh);
    root.add(cavMesh);

    specGroup.userData = {
      id: sp.id,
      basePos: specGroup.position.clone(),
      normalX: normX,
      normalY: normY,
    };

    specimenMeshes.push(specGroup);
    root.add(specGroup);
  });

  // ------------------------------------------------------------ Update Exploded Positions
  function update(evaluation) {
    const distUnits = evaluation.explosionDistanceMm * SCALE;

    specimenMeshes.forEach((mesh) => {
      const nx = mesh.userData.normalX;
      const ny = mesh.userData.normalY;
      mesh.position.x = mesh.userData.basePos.x;
      mesh.position.y = mesh.userData.basePos.y + ny * distUnits;
      mesh.position.z = mesh.userData.basePos.z + nx * distUnits;
    });
  }

  return {
    root,
    pipeGroup,
    specimenMeshes,
    cavityMeshes,
    update,
  };
}

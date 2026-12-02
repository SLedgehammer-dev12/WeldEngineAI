// 3D Hot-Tap Machine Assembly (Three.js)
// Procedurally constructed pipeline header, full-encirclement sleeve, sandwich valve,
// boring bar spindle, annular hole saw cutter, and coupon disk.

import * as THREE from 'three';
import {PIPE} from './kin.js';

export function buildHotTapAssembly() {
  const root = new THREE.Group();

  // Clipping plane along Z = 0 for cutaway section mode
  const CLIP_SECTION = new THREE.Plane(new THREE.Vector3(0, 0, 1), 0);
  let activeMode = 'solid'; // 'solid' | 'section' | 'xray'

  // ------------------------------------------------------------ Materials
  const matPipe = new THREE.MeshStandardMaterial({
    color: '#334155', // slate steel
    metalness: 0.85,
    roughness: 0.35,
    side: THREE.DoubleSide,
  });

  const matPipeInside = new THREE.MeshStandardMaterial({
    color: '#0f172a',
    metalness: 0.6,
    roughness: 0.7,
    side: THREE.DoubleSide,
  });

  const matFluidGlow = new THREE.MeshBasicMaterial({
    color: '#0284c7', // pressurized gas/oil blue glow
    transparent: true,
    opacity: 0.25,
  });

  const matSleeve = new THREE.MeshStandardMaterial({
    color: '#475569', // slightly lighter structural steel
    metalness: 0.8,
    roughness: 0.4,
  });

  const matWeld = new THREE.MeshStandardMaterial({
    color: '#f59e0b', // gold/amber weld bead
    metalness: 0.5,
    roughness: 0.55,
  });

  const matValve = new THREE.MeshStandardMaterial({
    color: '#dc2626', // industrial safety red valve body
    metalness: 0.7,
    roughness: 0.45,
  });

  const matGate = new THREE.MeshStandardMaterial({
    color: '#e2e8f0', // bright polished stainless gate
    metalness: 0.95,
    roughness: 0.15,
  });

  const matMachine = new THREE.MeshStandardMaterial({
    color: '#2563eb', // blue tapping machine body
    metalness: 0.75,
    roughness: 0.35,
  });

  const matSpindle = new THREE.MeshStandardMaterial({
    color: '#f1f5f9', // chrome-plated hardened spindle
    metalness: 0.98,
    roughness: 0.1,
  });

  const matCutter = new THREE.MeshStandardMaterial({
    color: '#fbbf24', // titanium nitride coated tungsten carbide teeth
    metalness: 0.85,
    roughness: 0.25,
  });

  const allMaterials = [matPipe, matPipeInside, matSleeve, matWeld, matValve, matGate, matMachine, matSpindle, matCutter];

  // ------------------------------------------------------------ 1. Header Pipe
  const R_hdr = (PIPE.headerOD / 2) * 0.01; // scale to scene units (approx radius 1.62)
  const T_hdr = (PIPE.headerWT) * 0.01;
  const L_hdr = 7.5; // length along X

  const pipeGroup = new THREE.Group();
  const pipeGeo = new THREE.CylinderGeometry(R_hdr, R_hdr, L_hdr, 64, 1, true);
  pipeGeo.rotateZ(Math.PI / 2);
  const pipeMesh = new THREE.Mesh(pipeGeo, matPipe);
  pipeGroup.add(pipeMesh);

  // Inner fluid volume
  const fluidGeo = new THREE.CylinderGeometry(R_hdr - T_hdr * 1.05, R_hdr - T_hdr * 1.05, L_hdr * 0.99, 32);
  fluidGeo.rotateZ(Math.PI / 2);
  const fluidMesh = new THREE.Mesh(fluidGeo, matFluidGlow);
  pipeGroup.add(fluidMesh);
  root.add(pipeGroup);

  // ------------------------------------------------------------ 2. Full-Encirclement Split Sleeve
  const sleeveGroup = new THREE.Group();
  const R_slv = (PIPE.sleeveOD / 2) * 0.01;
  const L_slv = (PIPE.sleeveLen) * 0.01;
  const sleeveGeo = new THREE.CylinderGeometry(R_slv, R_slv, L_slv, 64, 1, true);
  sleeveGeo.rotateZ(Math.PI / 2);
  const sleeveMesh = new THREE.Mesh(sleeveGeo, matSleeve);
  sleeveGroup.add(sleeveMesh);

  // Circumferential Fillet Welds (#1 & #2)
  [-L_slv / 2, L_slv / 2].forEach((x) => {
    const weldGeo = new THREE.TorusGeometry(R_slv * 0.99, 0.08, 16, 64);
    weldGeo.rotateY(Math.PI / 2);
    const weldMesh = new THREE.Mesh(weldGeo, matWeld);
    weldMesh.position.x = x;
    sleeveGroup.add(weldMesh);
  });

  // Longitudinal side welds (#3) with backing strip
  [-1, 1].forEach((sign) => {
    const sideWeldGeo = new THREE.BoxGeometry(L_slv, 0.09, 0.09);
    const sideWeldMesh = new THREE.Mesh(sideWeldGeo, matWeld);
    sideWeldMesh.position.set(0, 0, sign * R_slv);
    sleeveGroup.add(sideWeldMesh);
  });

  // Branch Neck (Outlet)
  const R_br = (PIPE.branchOD / 2) * 0.01;
  const H_br = 0.95;
  const branchGeo = new THREE.CylinderGeometry(R_br, R_br, H_br, 48, 1, true);
  const branchMesh = new THREE.Mesh(branchGeo, matSleeve);
  branchMesh.position.set(0, R_hdr + H_br / 2, 0);
  sleeveGroup.add(branchMesh);

  // Branch Weld onto sleeve
  const brWeldGeo = new THREE.TorusGeometry(R_br, 0.07, 16, 48);
  brWeldGeo.rotateX(Math.PI / 2);
  const brWeldMesh = new THREE.Mesh(brWeldGeo, matWeld);
  brWeldMesh.position.set(0, R_hdr + 0.08, 0);
  sleeveGroup.add(brWeldMesh);

  // Branch Flange (ASME Class 300)
  const flangeGeo = new THREE.CylinderGeometry(R_br * 1.55, R_br * 1.55, 0.22, 48);
  const flangeMesh = new THREE.Mesh(flangeGeo, matSleeve);
  const Y_flange = R_hdr + H_br;
  flangeMesh.position.set(0, Y_flange, 0);
  sleeveGroup.add(flangeMesh);

  root.add(sleeveGroup);

  // ------------------------------------------------------------ 3. Sandwich Isolation Valve
  const valveGroup = new THREE.Group();
  const H_vlv = 1.15;
  const Y_vlv = Y_flange + 0.11 + H_vlv / 2;

  // Valve Body
  const valveBodyGeo = new THREE.BoxGeometry(R_br * 2.8, H_vlv, R_br * 2.5);
  const valveBodyMesh = new THREE.Mesh(valveBodyGeo, matValve);
  valveBodyMesh.position.set(0, Y_vlv, 0);
  valveGroup.add(valveBodyMesh);

  // Valve Bore pass-through
  const valveBoreGeo = new THREE.CylinderGeometry(R_br * 1.05, R_br * 1.05, H_vlv * 1.02, 32, 1, true);
  const valveBoreMesh = new THREE.Mesh(valveBoreGeo, matPipeInside);
  valveBoreMesh.position.set(0, Y_vlv, 0);
  valveGroup.add(valveBoreMesh);

  // Sliding Gate Plate
  const gateGeo = new THREE.BoxGeometry(R_br * 2.2, 0.08, R_br * 2.1);
  const gateMesh = new THREE.Mesh(gateGeo, matGate);
  gateMesh.position.set(0, Y_vlv, 0);
  valveGroup.add(gateMesh);

  // Valve Handwheel / Actuator
  const wheelGeo = new THREE.TorusGeometry(0.42, 0.04, 12, 32);
  const wheelMesh = new THREE.Mesh(wheelGeo, matValve);
  wheelMesh.position.set(R_br * 1.9, Y_vlv, 0);
  wheelMesh.rotateY(Math.PI / 2);
  valveGroup.add(wheelMesh);

  root.add(valveGroup);

  // ------------------------------------------------------------ 4. Hot Tap Machine & Boring Bar
  const machGroup = new THREE.Group();
  const Y_mach = Y_vlv + H_vlv / 2 + 0.1;
  const H_mach = 2.4;

  // Adapter neck connecting valve to machine
  const adapterGeo = new THREE.CylinderGeometry(R_br * 1.35, R_br * 1.35, 0.35, 48);
  const adapterMesh = new THREE.Mesh(adapterGeo, matMachine);
  adapterMesh.position.set(0, Y_mach + 0.175, 0);
  machGroup.add(adapterMesh);

  // Main Tapping Machine Cylinder
  const cylGeo = new THREE.CylinderGeometry(R_br * 1.15, R_br * 1.15, H_mach, 48);
  const cylMesh = new THREE.Mesh(cylGeo, matMachine);
  cylMesh.position.set(0, Y_mach + 0.35 + H_mach / 2, 0);
  machGroup.add(cylMesh);

  // Feed gearbox & motor at the top
  const motorGeo = new THREE.BoxGeometry(0.7, 0.65, 0.6);
  const motorMesh = new THREE.Mesh(motorGeo, matMachine);
  motorMesh.position.set(0.35, Y_mach + 0.35 + H_mach + 0.3, 0);
  machGroup.add(motorMesh);

  // ------------------------------------------------------------ 5. Spindle, Cutter, Pilot Drill & Coupon
  const spindleGroup = new THREE.Group();
  const R_spindle = 0.22;
  const H_spindle = 3.6;
  const spindleGeo = new THREE.CylinderGeometry(R_spindle, R_spindle, H_spindle, 32);
  const spindleMesh = new THREE.Mesh(spindleGeo, matSpindle);
  spindleMesh.position.set(0, H_spindle / 2, 0);
  spindleGroup.add(spindleMesh);

  // Shell Cutter (Hole Saw)
  const R_cut = (PIPE.cutterOD / 2) * 0.01;
  const cutterGeo = new THREE.CylinderGeometry(R_cut, R_cut, 0.45, 36, 1, true);
  const cutterMesh = new THREE.Mesh(cutterGeo, matCutter);
  cutterMesh.position.set(0, 0.22, 0);
  spindleGroup.add(cutterMesh);

  // Cutter teeth ring
  const teethGeo = new THREE.TorusGeometry(R_cut, 0.035, 8, 36);
  teethGeo.rotateX(Math.PI / 2);
  const teethMesh = new THREE.Mesh(teethGeo, matCutter);
  spindleGroup.add(teethMesh);

  // Pilot Drill Bit
  const R_plt = (PIPE.pilotOD / 2) * 0.01;
  const pilotGeo = new THREE.CylinderGeometry(R_plt, R_plt, 0.55, 16);
  const pilotMesh = new THREE.Mesh(pilotGeo, matCutter);
  pilotMesh.position.set(0, -0.15, 0);
  spindleGroup.add(pilotMesh);

  // Retained Coupon Disk
  const couponGeo = new THREE.CylinderGeometry(R_cut * 0.98, R_cut * 0.98, T_hdr, 36);
  const couponMesh = new THREE.Mesh(couponGeo, matPipe);
  couponMesh.position.set(0, 0, 0);
  couponMesh.visible = false;
  spindleGroup.add(couponMesh);

  // Base retracted home position of spindle
  const BASE_Y_SPINDLE = Y_mach + 0.4;
  spindleGroup.position.set(0, BASE_Y_SPINDLE, 0);
  root.add(spindleGroup);
  root.add(machGroup);

  // ------------------------------------------------------------ Update Frame Pose
  function update(pose) {
    // 1. Spindle Extension & Rotation
    const extUnits = pose.spindleExt * 0.01;
    spindleGroup.position.y = BASE_Y_SPINDLE - extUnits;
    spindleGroup.rotation.y += (pose.cutterRpm * 0.002);

    // 2. Valve Gate Slider (opens along +X)
    gateMesh.position.x = pose.valveOpen * (R_br * 2.3);

    // 3. Coupon visibility & attachment
    couponMesh.visible = pose.couponDetached;
    if (pose.couponDetached) {
      couponMesh.position.y = 0.02; // held by retainer wires inside cutter teeth
    }
  }

  // ------------------------------------------------------------ Cutaway Modes
  function setCutawayMode(mode) {
    activeMode = mode;
    if (mode === 'section') {
      allMaterials.forEach((m) => {
        m.clippingPlanes = [CLIP_SECTION];
        m.clipShadows = true;
      });
      matSleeve.transparent = false;
      matSleeve.opacity = 1.0;
      matValve.transparent = false;
      matValve.opacity = 1.0;
    } else if (mode === 'xray') {
      allMaterials.forEach((m) => {
        m.clippingPlanes = null;
      });
      matSleeve.transparent = true;
      matSleeve.opacity = 0.35;
      matValve.transparent = true;
      matValve.opacity = 0.35;
      matPipe.transparent = true;
      matPipe.opacity = 0.45;
    } else {
      // Solid mode
      allMaterials.forEach((m) => {
        m.clippingPlanes = null;
        m.transparent = false;
        m.opacity = 1.0;
      });
      matFluidGlow.transparent = true;
      matFluidGlow.opacity = 0.25;
    }
  }

  return {
    root,
    update,
    setCutawayMode,
    CLIP: CLIP_SECTION,
  };
}

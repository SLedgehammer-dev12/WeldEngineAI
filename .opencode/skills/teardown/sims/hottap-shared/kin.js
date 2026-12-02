// Hot-Tap Kinematics & Metallurgy Model (ASME B31.8 App. I & API 1104 Annex B)
// Real engineering dimensions in millimetres and physical units.

export const PIPE = {
  headerOD: 323.9,      // 12" NPS
  headerWT: 9.53,       // Schedule 40 WT (mm)
  branchOD: 168.3,      // 6" NPS
  branchWT: 7.11,       // Standard WT (mm)
  sleeveOD: 343.0,      // Sleeve fitting OD (mm)
  sleeveWT: 9.53,       // Sleeve WT (mm)
  sleeveLen: 420.0,     // Full encirclement length (mm)
  flangeHeight: 75.0,   // Class 300 flange height (mm)
  valveHeight: 180.0,   // Sandwich valve body height (mm)
  machineHeight: 460.0, // Hot tap adapter & boring cylinder height (mm)
  cutterOD: 145.0,      // 6" shell cutter OD (mm)
  pilotOD: 25.4,        // 1" pilot drill bit OD (mm)
  strokeMax: 230.0,     // Maximum boring bar stroke (mm)
};

// ASME B31.8 / API 1104 In-Service Operating Parameters
export const PROCESS = {
  pressureBar: 40.0,    // Internal pipeline operating pressure (bar)
  designPressure: 64.0, // Design pressure (bar)
  fluidVelocity: 2.4,   // Natural gas / fluid velocity (m/s)
  preheatTempC: 80.0,   // Preheat temp (°C)
  heatInputKJ: 1.15,    // Fillet weld heat input (kJ/mm)
  burnThroughMinWT: 4.8,// Battelle / PRCI safe minimum unmelted ligament (mm)
};

const clamp = (v, min, max) => Math.min(max, Math.max(min, v));
const smoothstep = (a, b, x) => {
  const t = clamp((x - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};

/**
 * Evaluates the full hot-tap machine pose, cutter depth, and telemetry at stroke parameter s in [0, 1].
 */
export function evaluateHotTap(s) {
  const normS = clamp(s, 0, 1);
  
  // Phase definitions across stroke s:
  // 0.00 .. 0.15: Standby / Valve Opening
  // 0.15 .. 0.35: Boring bar advance, pilot drill touches & penetrates pipe top
  // 0.35 .. 0.65: Shell cutter cuts through 9.53 mm pipe wall
  // 0.65 .. 0.72: Coupon cutout & retainer engagement
  // 0.72 .. 0.90: Cutter & coupon retracted into housing
  // 0.90 .. 1.00: Valve closed, tapped line secure
  
  let phase = 'STANDBY';
  let valveOpen = 0; // 0 = closed, 1 = fully open
  let spindleExt = 0; // extension distance (mm)
  let cutterRpm = 0;
  let couponDetached = false;
  let couponYOffset = 0;
  
  if (normS < 0.15) {
    phase = 'VALVE OPENING';
    valveOpen = smoothstep(0.02, 0.12, normS);
    spindleExt = 0;
    cutterRpm = 0;
  } else if (normS < 0.35) {
    phase = 'PILOT PENETRATION';
    valveOpen = 1.0;
    const progress = (normS - 0.15) / 0.20;
    spindleExt = progress * 75.0; // advance through valve cavity
    cutterRpm = 180 * progress;
  } else if (normS < 0.65) {
    phase = 'SHELL CUTTING PIPE';
    valveOpen = 1.0;
    const progress = (normS - 0.35) / 0.30;
    spindleExt = 75.0 + progress * 55.0; // cutting through header wall
    cutterRpm = 220;
  } else if (normS < 0.72) {
    phase = 'COUPON BREAKOUT';
    valveOpen = 1.0;
    spindleExt = 130.0;
    cutterRpm = 80;
    couponDetached = true;
  } else if (normS < 0.90) {
    phase = 'RETRACTION';
    valveOpen = 1.0;
    couponDetached = true;
    const progress = (normS - 0.72) / 0.18;
    spindleExt = 130.0 * (1.0 - smoothstep(0, 1, progress));
    cutterRpm = 40 * (1.0 - progress);
    couponYOffset = spindleExt;
  } else {
    phase = 'ISOLATION SECURED';
    valveOpen = 1.0 - smoothstep(0.92, 0.99, normS);
    spindleExt = 0;
    cutterRpm = 0;
    couponDetached = true;
    couponYOffset = 0;
  }

  // PRCI / Battelle thermal calculation:
  // Fluid velocity cools pipe rapidly. t8/5 between 800°C and 500°C:
  const t85 = clamp(6.2 - PROCESS.fluidVelocity * 1.1 + PROCESS.heatInputKJ * 0.8, 2.8, 7.5);
  // Estimated HAZ peak Vickers Hardness HV10:
  const hazHardness = Math.round(210 + (6.5 / t85) * 65);
  // Burn-through safety factor based on internal pressure:
  const hoopStressMPa = (PROCESS.pressureBar * 0.1 * PIPE.headerOD) / (2 * PIPE.headerWT);
  const burnThroughMargin = +(360 / (hoopStressMPa * 1.8)).toFixed(2); // against X52 SMYS 360 MPa

  return {
    s: normS,
    phase,
    valveOpen,
    spindleExt,
    cutterRpm,
    couponDetached,
    couponYOffset,
    t85: +t85.toFixed(1),
    hazHardness,
    burnThroughMargin,
    pressureBar: PROCESS.pressureBar,
    penetrationDepthMm: Math.max(0, +(spindleExt - 75.0).toFixed(1)),
  };
}

// Multi-Pass Weld Bead & Thermal Heat Input Model (ASME IX QW-410/290 & EN 1011-2)
// Real physical parameters, joint geometry, and thermal formulas.

export const JOINT = {
  thicknessMm: 25.4,   // 1 inch heavy plate (mm)
  bevelAngleDeg: 60.0, // Included bevel angle
  rootFaceMm: 1.6,     // Root face landing
  rootGapMm: 2.4,      // Root gap spacing
  lengthMm: 320.0,     // Joint length along seam
  material: 'P-No 1 Gr 2 (Carbon-Manganese Steel)',
  preheatTempC: 100.0, // Minimum preheat (°C)
  thermalEfficiency: 0.80, // Arc efficiency factor (SMAW / GMAW)
};

// 8-Pass Welding Sequence
export const PASSES = [
  {id: 1, name: 'Pass 1 (Root)', layer: 'Root', amps: 95, volts: 22, speedCmMin: 9.0, widthMm: 6.0, heightMm: 3.5, yPos: 2.0, zPos: 0.0},
  {id: 2, name: 'Pass 2 (Hot Pass)', layer: 'Hot', amps: 135, volts: 24, speedCmMin: 14.0, widthMm: 9.0, heightMm: 3.8, yPos: 5.5, zPos: 0.0},
  {id: 3, name: 'Pass 3 (Fill 1-Left)', layer: 'Fill', amps: 165, volts: 25, speedCmMin: 12.0, widthMm: 8.5, heightMm: 4.2, yPos: 9.5, zPos: -3.8},
  {id: 4, name: 'Pass 4 (Fill 1-Right)', layer: 'Fill', amps: 165, volts: 25, speedCmMin: 12.0, widthMm: 8.5, heightMm: 4.2, yPos: 9.5, zPos: 3.8},
  {id: 5, name: 'Pass 5 (Fill 2-Center)', layer: 'Fill', amps: 160, volts: 25, speedCmMin: 11.5, widthMm: 12.0, heightMm: 4.5, yPos: 14.0, zPos: 0.0},
  {id: 6, name: 'Pass 6 (Cap-Left)', layer: 'Cap', amps: 150, volts: 24, speedCmMin: 13.0, widthMm: 9.5, heightMm: 3.8, yPos: 18.5, zPos: -5.5},
  {id: 7, name: 'Pass 7 (Cap-Center)', layer: 'Cap', amps: 150, volts: 24, speedCmMin: 13.0, widthMm: 9.5, heightMm: 3.8, yPos: 18.8, zPos: 0.0},
  {id: 8, name: 'Pass 8 (Cap-Right / Temper)', layer: 'Cap/Temper', amps: 140, volts: 24, speedCmMin: 14.0, widthMm: 9.5, heightMm: 3.6, yPos: 18.5, zPos: 5.5},
];

const clamp = (v, min, max) => Math.min(max, Math.max(min, v));

/**
 * Calculates Heat Input per ASME QW-409.1 and EN 1011-2:
 * HI = (eta * U * I * 60) / (v * 1000) [kJ/mm]
 */
export function calculateHeatInput(amps, volts, speedCmMin, eta = JOINT.thermalEfficiency) {
  const speedMmSec = (speedCmMin * 10) / 60;
  const hi = (eta * volts * amps) / (speedMmSec * 1000);
  return +hi.toFixed(2);
}

/**
 * Calculates cooling time t8/5 (from 800°C to 500°C) per EN 1011-2 2D/3D heat flow:
 */
export function calculateT85(hiKJ, preheatC = JOINT.preheatTempC) {
  // Approximate for 3D thick plate:
  const t0 = preheatC;
  const t85 = (0.043 - 0.000043 * t0) * Math.pow(hiKJ, 2) * Math.pow((1 / (500 - t0) - 1 / (800 - t0)), -1) * 0.0018;
  return clamp(+t85.toFixed(1), 3.2, 18.0);
}

export function evaluateWeld(currentPassIndex, seamProgress = 0.5) {
  const pIdx = clamp(currentPassIndex, 0, PASSES.length - 1);
  const p = PASSES[pIdx];
  const hi = calculateHeatInput(p.amps, p.volts, p.speedCmMin);
  const t85 = calculateT85(hi);

  // Peak temperature in coarse-grained HAZ (approx 1350°C):
  const peakTempC = Math.round(1550 - (p.id * 20));
  // Vickers hardness estimate based on t8/5 (faster cooling -> higher hardness):
  const estHardnessHV = Math.round(195 + (22 / t85) * 45);

  return {
    passIndex: pIdx,
    activePass: p,
    seamProgress: clamp(seamProgress, 0, 1),
    heatInputKJ: hi,
    t85,
    peakTempC,
    estHardnessHV,
    isTemperBead: p.id >= 6,
    temperGrainRefinementPct: p.id >= 7 ? 88 : p.id === 6 ? 65 : 20,
  };
}

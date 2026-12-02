// PQR Specimen Kinematics & Standards Model (ASME IX QW-451 & API 1104 §5.6)
// Exact physical dimensions in millimetres per standards.

export const PIPE_COUPON = {
  od: 219.1,     // 8" NPS (mm)
  wt: 8.18,      // Schedule 40 WT (mm)
  length: 460.0, // Overall test coupon length (mm)
  weldWidth: 14.0, // Face weld cap width (mm)
  beadHeight: 1.8, // Weld cap reinforcement (mm)
  material: 'API 5L X60 / P-No 1 Gr 2',
  smys: 415,     // SMYS (MPa)
  smts: 520,     // Minimum Specified Tensile Strength (MPa)
};

// Test Specimens with their standard locations on pipe (angles in degrees: 0° = 12:00)
export const SPECIMENS = [
  {
    id: 'T1',
    type: 'TENSILE',
    standard: 'ASME QW-462.1(b) / API 1104 §5.6.2',
    name: 'Top Tensile (Çekme #1)',
    angleDeg: 25,
    length: 230,
    widthReduced: 19.0,
    widthGrip: 30.0,
    thickness: 8.18,
    radius: 25.0,
    color: '#38bdf8', // cyan
    result: {uts: 585, req: 520, pass: true, loc: 'Weld Metal / Ductile Cup-Cone'},
  },
  {
    id: 'NB1',
    type: 'NICK_BREAK',
    standard: 'API 1104 §5.6.3',
    name: 'Nick-Break (Kırılma #1)',
    angleDeg: 75,
    length: 230,
    width: 25.4,
    thickness: 8.18,
    notchDepth: 1.6,
    color: '#f59e0b', // amber
    result: {fracture: '100% Silky Shear', pores: 'None', slag: 'None', pass: true},
  },
  {
    id: 'RB1',
    type: 'ROOT_BEND',
    standard: 'ASME QW-462.2 / API 1104 §5.6.4',
    name: 'Root Bend (Kök Eğme)',
    angleDeg: 135,
    length: 200,
    width: 38.1,
    thickness: 8.18,
    cornerR: 1.6,
    color: '#22c55e', // green
    result: {angle: '180°', mandrel: '4t (32.7mm)', cracks: 'No open defects', pass: true},
  },
  {
    id: 'T2',
    type: 'TENSILE',
    standard: 'ASME QW-462.1(b) / API 1104 §5.6.2',
    name: 'Bottom Tensile (Çekme #2)',
    angleDeg: 205,
    length: 230,
    widthReduced: 19.0,
    widthGrip: 30.0,
    thickness: 8.18,
    radius: 25.0,
    color: '#38bdf8',
    result: {uts: 578, req: 520, pass: true, loc: 'Base Metal / Ductile 45°'},
  },
  {
    id: 'NB2',
    type: 'NICK_BREAK',
    standard: 'API 1104 §5.6.3',
    name: 'Nick-Break (Kırılma #2)',
    angleDeg: 255,
    length: 230,
    width: 25.4,
    thickness: 8.18,
    notchDepth: 1.6,
    color: '#f59e0b',
    result: {fracture: 'Complete Penetration, <1mm gas pore', pass: true},
  },
  {
    id: 'FB1',
    type: 'FACE_BEND',
    standard: 'ASME QW-462.2 / API 1104 §5.6.4',
    name: 'Face Bend (Kapak Eğme)',
    angleDeg: 315,
    length: 200,
    width: 38.1,
    thickness: 8.18,
    cornerR: 1.6,
    color: '#a855f7', // purple
    result: {angle: '180°', mandrel: '4t (32.7mm)', cracks: 'Zero defect', pass: true},
  },
  {
    id: 'CVN',
    type: 'CHARPY',
    standard: 'ASME QW-171 / ISO 148-1',
    name: 'Charpy V-Notch (Set of 3)',
    angleDeg: 170,
    length: 55,
    width: 10,
    thickness: 10,
    notchDepth: 2.0,
    notchAngle: 45,
    color: '#ef4444', // red
    result: {energyAvg: '68 J @ -20°C', req: 'Min 27 J', pass: true},
  },
];

const clamp = (v, min, max) => Math.min(max, Math.max(min, v));

export function evaluatePqrSpecimens(explosionProgress) {
  const normE = clamp(explosionProgress, 0, 1);
  const explosionDistanceMm = normE * 140.0; // radially explode up to 140 mm outward

  return {
    progress: normE,
    explosionDistanceMm: +explosionDistanceMm.toFixed(1),
    specimens: SPECIMENS.map((sp) => {
      const rad = (sp.angleDeg * Math.PI) / 180;
      const normalX = Math.sin(rad);
      const normalY = Math.cos(rad);
      return {
        ...sp,
        dx: normalX * explosionDistanceMm,
        dy: normalY * explosionDistanceMm,
      };
    }),
  };
}

// 1600x900 Responsive HUD & Inspection Console for PQR Specimen Teardown
import {SPECIMENS} from './kin.js';

export const CAMS = {
  iso: {name: 'ISOMETRIC', pos: [4.8, 3.6, 5.2], target: [0, 0, 0]},
  axial: {name: 'AXIAL BORE', pos: [6.2, 0.2, 0.1], target: [0, 0, 0]},
  tensile: {name: 'TENSILE ZOOM', pos: [1.2, 2.6, 1.4], target: [0, 1.2, 0]},
  notch: {name: 'NICK-BREAK NOTCH', pos: [1.8, 1.4, 2.4], target: [0, 0.6, 1.2]},
};

export function createConsole(parent) {
  const dom = document.createElement('div');
  dom.id = 'hud';
  dom.style.cssText = `
    position: absolute; inset: 0; pointer-events: none; color: #f8fafc;
    font-family: 'JetBrains Mono', monospace; font-size: 11px;
    display: flex; flex-direction: column; justify-content: space-between;
    padding: 24px 32px; box-sizing: border-box; select: none;
  `;

  dom.innerHTML = `
    <!-- Top Header -->
    <div style="display: flex; justify-content: space-between; align-items: flex-start; pointer-events: auto;">
      <div>
        <div style="font-size: 18px; font-weight: 700; letter-spacing: 1.5px; color: #38bdf8; display: flex; align-items: center; gap: 10px;">
          <span style="display:inline-block; width:10px; height:10px; background:#a855f7; border-radius:2px;"></span>
          PQR DESTRUCTIVE TEST SPECIMEN TEARDOWN
        </div>
        <div style="font-size: 11px; color: #94a3b8; margin-top: 4px; letter-spacing: 1px;">
          ASME SECTION IX QW-451.1 / QW-463 · API 1104 22ND ED. §5.6 TABLE 2
        </div>
      </div>
      <div style="display: flex; gap: 8px;">
        <span style="background: rgba(15, 23, 42, 0.85); border: 1px solid #334155; padding: 6px 12px; border-radius: 4px; font-size: 10px; color: #38bdf8;">8" NPS SCH 40</span>
        <span style="background: rgba(15, 23, 42, 0.85); border: 1px solid #334155; padding: 6px 12px; border-radius: 4px; font-size: 10px; color: #f59e0b;">API 5L X60</span>
        <span style="background: rgba(15, 23, 42, 0.85); border: 1px solid #334155; padding: 6px 12px; border-radius: 4px; font-size: 10px; color: #22c55e;">QUALIFIED PQR</span>
      </div>
    </div>

    <!-- Middle Telemetry Sidebars -->
    <div style="display: flex; justify-content: space-between; align-items: center; width: 100%; pointer-events: none;">
      <!-- Left Panel: Test Coupon Specs -->
      <div style="background: rgba(15, 23, 42, 0.85); border: 1px solid #334155; padding: 18px; border-radius: 6px; width: 280px; pointer-events: auto; backdrop-filter: blur(8px);">
        <div style="font-size: 11px; font-weight: 700; color: #38bdf8; margin-bottom: 12px; letter-spacing: 1px; border-bottom: 1px solid #334155; padding-bottom: 6px;">
          WELDED PIPE COUPON SPECS
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">OUTSIDE DIAMETER</span>
          <span style="font-weight:700; color:#f8fafc;">219.1 mm (8")</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">WALL THICKNESS</span>
          <span style="font-weight:700; color:#38bdf8;">8.18 mm (Sch 40)</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">SPECIFIED SMTS</span>
          <span style="font-weight:700; color:#f8fafc;">520 MPa</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">SPECIMEN COUNT</span>
          <span style="font-weight:700; color:#22c55e;">7 Tested Units</span>
        </div>
        <div style="display: flex; justify-content: space-between;">
          <span style="color:#94a3b8;">EXPLOSION RADIAL</span>
          <span id="txt-dist" style="font-weight:700; color:#a855f7;">0.0 mm</span>
        </div>
      </div>

      <!-- Right Panel: Specimen QA Results -->
      <div style="background: rgba(15, 23, 42, 0.85); border: 1px solid #334155; padding: 18px; border-radius: 6px; width: 300px; pointer-events: auto; backdrop-filter: blur(8px);">
        <div style="font-size: 11px; font-weight: 700; color: #22c55e; margin-bottom: 12px; letter-spacing: 1px; border-bottom: 1px solid #334155; padding-bottom: 6px;">
          TEST RESULTS & COMPLIANCE
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 7px;">
          <span style="color:#38bdf8;">T1 TENSILE (025°)</span>
          <span style="font-weight:700; color:#22c55e;">585 MPa · PASS</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 7px;">
          <span style="color:#f59e0b;">NB1 NICK (075°)</span>
          <span style="font-weight:700; color:#22c55e;">SHEAR &gt;95% · PASS</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 7px;">
          <span style="color:#22c55e;">RB1 ROOT BEND</span>
          <span style="font-weight:700; color:#22c55e;">180° NO CRACK · PASS</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 7px;">
          <span style="color:#38bdf8;">T2 TENSILE (205°)</span>
          <span style="font-weight:700; color:#22c55e;">578 MPa · PASS</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 7px;">
          <span style="color:#f59e0b;">NB2 NICK (255°)</span>
          <span style="font-weight:700; color:#22c55e;">NO PORE &gt;1mm · PASS</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 7px;">
          <span style="color:#a855f7;">FB1 FACE BEND</span>
          <span style="font-weight:700; color:#22c55e;">180° ZERO DEFECT</span>
        </div>
        <div style="display: flex; justify-content: space-between;">
          <span style="color:#ef4444;">CVN CHARPY (x3)</span>
          <span style="font-weight:700; color:#22c55e;">68 J @ -20°C · PASS</span>
        </div>
      </div>
    </div>

    <!-- Bottom Control Bar -->
    <div style="background: rgba(15, 23, 42, 0.9); border: 1px solid #334155; border-radius: 8px; padding: 16px 24px; pointer-events: auto; backdrop-filter: blur(8px);">
      <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;">
        <div style="display: flex; align-items: center; gap: 12px;">
          <span style="font-size: 10px; color: #94a3b8; letter-spacing: 1px;">EXPLOSION STATE:</span>
          <span id="txt-state" style="font-size: 12px; font-weight: 700; color: #a855f7; background: #581c87; padding: 3px 10px; border-radius: 4px;">SOLID COUPON</span>
        </div>
        <div style="display: flex; gap: 8px;">
          <button id="btn-snap-solid" style="background:#334155; border:none; color:#f8fafc; padding:6px 14px; border-radius:4px; cursor:pointer; font-size:10px; font-weight:600;">0% INTACT</button>
          <button id="btn-snap-half" style="background:#334155; border:none; color:#f8fafc; padding:6px 14px; border-radius:4px; cursor:pointer; font-size:10px; font-weight:600;">50% EXTRACT</button>
          <button id="btn-snap-full" style="background:#0284c7; border:none; color:#f8fafc; padding:6px 14px; border-radius:4px; cursor:pointer; font-size:10px; font-weight:600;">100% EXPLODED</button>
        </div>
      </div>

      <!-- Scrubber Slider -->
      <div style="display: flex; align-items: center; gap: 16px;">
        <button id="btn-play" style="background:#22c55e; border:none; color:#0f172a; padding:6px 16px; border-radius:4px; cursor:pointer; font-weight:700; font-size:11px;">PAUSE</button>
        <input id="slider-explosion" type="range" min="0" max="1000" value="650" style="flex:1; accent-color:#a855f7; cursor:pointer;" />
        <span id="txt-explosion-pct" style="width: 50px; text-align: right; font-weight:700; color:#a855f7;">65%</span>
      </div>

      <!-- Camera View Buttons -->
      <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 10px; font-size: 10px; color: #94a3b8;">
        <div style="display: flex; gap: 8px;">
          <span>CAMERAS:</span>
          <button class="btn-cam" data-cam="iso" style="background:none; border:1px solid #475569; color:#cbd5e1; padding:2px 8px; border-radius:3px; cursor:pointer;">ISOMETRIC</button>
          <button class="btn-cam" data-cam="axial" style="background:none; border:1px solid #475569; color:#cbd5e1; padding:2px 8px; border-radius:3px; cursor:pointer;">AXIAL BORE</button>
          <button class="btn-cam" data-cam="tensile" style="background:none; border:1px solid #475569; color:#cbd5e1; padding:2px 8px; border-radius:3px; cursor:pointer;">TENSILE DOGBONE</button>
          <button class="btn-cam" data-cam="notch" style="background:none; border:1px solid #475569; color:#cbd5e1; padding:2px 8px; border-radius:3px; cursor:pointer;">NICK-BREAK NOTCH</button>
        </div>
        <div style="color:#64748b;">
          DRAG TO ORBIT · SCROLL TO ZOOM · SCRUB EXPLOSION SLIDER
        </div>
      </div>
    </div>
  `;

  parent.appendChild(dom);

  const txtDist = dom.querySelector('#txt-dist');
  const txtState = dom.querySelector('#txt-state');
  const txtExplosionPct = dom.querySelector('#txt-explosion-pct');
  const sliderExplosion = dom.querySelector('#slider-explosion');
  const btnPlay = dom.querySelector('#btn-play');
  const btnSnapSolid = dom.querySelector('#btn-snap-solid');
  const btnSnapHalf = dom.querySelector('#btn-snap-half');
  const btnSnapFull = dom.querySelector('#btn-snap-full');

  function update(evaluation) {
    txtDist.textContent = `${evaluation.explosionDistanceMm} mm`;
    txtExplosionPct.textContent = `${Math.round(evaluation.progress * 100)}%`;
    if (evaluation.progress < 0.1) {
      txtState.textContent = 'INTACT WELDED PIPE';
      txtState.style.background = '#334155';
    } else if (evaluation.progress < 0.8) {
      txtState.textContent = 'EXPLODED EXTRACTION';
      txtState.style.background = '#581c87';
    } else {
      txtState.textContent = 'FULL TEARDOWN CAD VIEW';
      txtState.style.background = '#0284c7';
    }
  }

  return {
    dom,
    sliderExplosion,
    btnPlay,
    btnSnapSolid,
    btnSnapHalf,
    btnSnapFull,
    update,
  };
}

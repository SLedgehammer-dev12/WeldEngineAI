// 1600x900 Responsive HUD & Thermal Telemetry for Multi-Pass Weld Simulator
import {PASSES} from './kin.js';

export const CAMS = {
  iso: {name: 'ISOMETRIC', pos: [0, 4.5, 7.5], target: [0, 0.8, 0]},
  transverse: {name: 'TRANSVERSE BEVEL', pos: [6.8, 1.4, 0.0], target: [0, 0.8, 0]},
  torch: {name: 'TORCH CLOSE-UP', pos: [0.8, 2.2, 2.8], target: [0, 1.0, 0]},
  top: {name: 'SEAM TOP-DOWN', pos: [0, 8.5, 0.1], target: [0, 0, 0]},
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
        <div style="font-size: 18px; font-weight: 700; letter-spacing: 1.5px; color: #f97316; display: flex; align-items: center; gap: 10px;">
          <span style="display:inline-block; width:10px; height:10px; background:#f97316; border-radius:2px;"></span>
          MULTI-PASS WELD BEAD & HEAT INPUT SIMULATOR
        </div>
        <div style="font-size: 11px; color: #94a3b8; margin-top: 4px; letter-spacing: 1px;">
          ASME SECTION IX QW-409/410 · QW-290 TEMPER BEAD · EN 1011-2 THERMAL COOLING
        </div>
      </div>
      <div style="display: flex; gap: 8px;">
        <span style="background: rgba(15, 23, 42, 0.85); border: 1px solid #334155; padding: 6px 12px; border-radius: 4px; font-size: 10px; color: #38bdf8;">t = 25.4 mm (1")</span>
        <span style="background: rgba(15, 23, 42, 0.85); border: 1px solid #334155; padding: 6px 12px; border-radius: 4px; font-size: 10px; color: #f59e0b;">60° V-GROOVE</span>
        <span style="background: rgba(15, 23, 42, 0.85); border: 1px solid #334155; padding: 6px 12px; border-radius: 4px; font-size: 10px; color: #22c55e;">8 PASSES</span>
      </div>
    </div>

    <!-- Middle Telemetry Sidebars -->
    <div style="display: flex; justify-content: space-between; align-items: center; width: 100%; pointer-events: none;">
      <!-- Left Panel: Electrical Arc Parameters -->
      <div style="background: rgba(15, 23, 42, 0.85); border: 1px solid #334155; padding: 18px; border-radius: 6px; width: 280px; pointer-events: auto; backdrop-filter: blur(8px);">
        <div style="font-size: 11px; font-weight: 700; color: #f97316; margin-bottom: 12px; letter-spacing: 1px; border-bottom: 1px solid #334155; padding-bottom: 6px;">
          ARC & PARAMETER READOUT
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">ACTIVE PASS</span>
          <span id="txt-pass-name" style="font-weight:700; color:#f8fafc;">Pass 1 (Root)</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">WELDING CURRENT</span>
          <span id="txt-amps" style="font-weight:700; color:#38bdf8;">95 A</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">ARC VOLTAGE</span>
          <span id="txt-volts" style="font-weight:700; color:#f8fafc;">22 V</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">TRAVEL SPEED</span>
          <span id="txt-speed" style="font-weight:700; color:#f8fafc;">9.0 cm/min</span>
        </div>
        <div style="display: flex; justify-content: space-between;">
          <span style="color:#94a3b8;">NET HEAT INPUT</span>
          <span id="txt-hi" style="font-weight:700; color:#f97316; font-size:13px;">1.11 kJ/mm</span>
        </div>
      </div>

      <!-- Right Panel: Thermal & Metallurgical Indicators -->
      <div style="background: rgba(15, 23, 42, 0.85); border: 1px solid #334155; padding: 18px; border-radius: 6px; width: 300px; pointer-events: auto; backdrop-filter: blur(8px);">
        <div style="font-size: 11px; font-weight: 700; color: #22c55e; margin-bottom: 12px; letter-spacing: 1px; border-bottom: 1px solid #334155; padding-bottom: 6px;">
          METALLURGY & COOLING (EN 1011)
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">COOLING TIME t8/5</span>
          <span id="txt-t85" style="font-weight:700; color:#38bdf8;">8.2 s</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">PEAK POOL TEMP</span>
          <span id="txt-temp" style="font-weight:700; color:#f97316;">1530 °C</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">EST. HAZ HARDNESS</span>
          <span id="txt-hv" style="font-weight:700; color:#22c55e;">235 HV10 (SAFE)</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">ASME QW-290 TEMPER</span>
          <span id="txt-temper" style="font-weight:700; color:#cbd5e1;">N/A (Root/Fill)</span>
        </div>
        <div style="display: flex; justify-content: space-between;">
          <span style="color:#94a3b8;">GRAIN REFINEMENT</span>
          <span id="txt-refine" style="font-weight:700; color:#38bdf8;">20% (Prior HAZ)</span>
        </div>
      </div>
    </div>

    <!-- Bottom Control Bar -->
    <div style="background: rgba(15, 23, 42, 0.9); border: 1px solid #334155; border-radius: 8px; padding: 16px 24px; pointer-events: auto; backdrop-filter: blur(8px);">
      <!-- Pass Selection Strip -->
      <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;">
        <div style="display: flex; align-items: center; gap: 6px;">
          <span style="font-size: 10px; color: #94a3b8; margin-right: 6px;">PASS:</span>
          ${PASSES.map((p, i) => `
            <button class="btn-pass" data-index="${i}" style="background:${i === 0 ? '#ea580c' : '#334155'}; border:none; color:#f8fafc; padding:4px 9px; border-radius:3px; cursor:pointer; font-weight:700; font-size:10px;">
              P${p.id}
            </button>
          `).join('')}
        </div>
        <div style="display: flex; gap: 8px;">
          <button id="btn-cut-solid" style="background:#0284c7; border:none; color:#f8fafc; padding:6px 14px; border-radius:4px; cursor:pointer; font-size:10px; font-weight:600;">3D JOINT</button>
          <button id="btn-cut-transverse" style="background:#334155; border:none; color:#f8fafc; padding:6px 14px; border-radius:4px; cursor:pointer; font-size:10px; font-weight:600;">TRANSVERSE CUT</button>
          <button id="btn-cut-long" style="background:#334155; border:none; color:#f8fafc; padding:6px 14px; border-radius:4px; cursor:pointer; font-size:10px; font-weight:600;">LONGITUDINAL CUT</button>
        </div>
      </div>

      <!-- Scrubber Slider -->
      <div style="display: flex; align-items: center; gap: 16px;">
        <button id="btn-play" style="background:#22c55e; border:none; color:#0f172a; padding:6px 16px; border-radius:4px; cursor:pointer; font-weight:700; font-size:11px;">PAUSE</button>
        <input id="slider-torch" type="range" min="0" max="1000" value="500" style="flex:1; accent-color:#f97316; cursor:pointer;" />
        <span id="txt-torch-pct" style="width: 50px; text-align: right; font-weight:700; color:#f97316;">50%</span>
      </div>

      <!-- Camera View Buttons -->
      <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 10px; font-size: 10px; color: #94a3b8;">
        <div style="display: flex; gap: 8px;">
          <span>CAMERAS:</span>
          <button class="btn-cam" data-cam="iso" style="background:none; border:1px solid #475569; color:#cbd5e1; padding:2px 8px; border-radius:3px; cursor:pointer;">ISOMETRIC</button>
          <button class="btn-cam" data-cam="transverse" style="background:none; border:1px solid #475569; color:#cbd5e1; padding:2px 8px; border-radius:3px; cursor:pointer;">TRANSVERSE BEVEL</button>
          <button class="btn-cam" data-cam="torch" style="background:none; border:1px solid #475569; color:#cbd5e1; padding:2px 8px; border-radius:3px; cursor:pointer;">TORCH CLOSE-UP</button>
          <button class="btn-cam" data-cam="top" style="background:none; border:1px solid #475569; color:#cbd5e1; padding:2px 8px; border-radius:3px; cursor:pointer;">SEAM TOP-DOWN</button>
        </div>
        <div style="color:#64748b;">
          DRAG TO ORBIT · SCROLL TO ZOOM · SELECT PASS OR SCRUB TORCH
        </div>
      </div>
    </div>
  `;

  parent.appendChild(dom);

  const txtPassName = dom.querySelector('#txt-pass-name');
  const txtAmps = dom.querySelector('#txt-amps');
  const txtVolts = dom.querySelector('#txt-volts');
  const txtSpeed = dom.querySelector('#txt-speed');
  const txtHi = dom.querySelector('#txt-hi');
  const txtT85 = dom.querySelector('#txt-t85');
  const txtTemp = dom.querySelector('#txt-temp');
  const txtHv = dom.querySelector('#txt-hv');
  const txtTemper = dom.querySelector('#txt-temper');
  const txtRefine = dom.querySelector('#txt-refine');
  const txtTorchPct = dom.querySelector('#txt-torch-pct');
  const sliderTorch = dom.querySelector('#slider-torch');
  const btnPlay = dom.querySelector('#btn-play');
  const btnCutSolid = dom.querySelector('#btn-cut-solid');
  const btnCutTransverse = dom.querySelector('#btn-cut-transverse');
  const btnCutLong = dom.querySelector('#btn-cut-long');

  function update(evaluation) {
    const p = evaluation.activePass;
    txtPassName.textContent = p.name;
    txtAmps.textContent = `${p.amps} A`;
    txtVolts.textContent = `${p.volts} V`;
    txtSpeed.textContent = `${p.speedCmMin} cm/min`;
    txtHi.textContent = `${evaluation.heatInputKJ} kJ/mm`;
    txtT85.textContent = `${evaluation.t85} s`;
    txtTemp.textContent = `${evaluation.peakTempC} °C`;
    txtHv.textContent = `${evaluation.estHardnessHV} HV10 (SAFE)`;
    txtTemper.textContent = evaluation.isTemperBead ? 'ACTIVE (50% Overlap)' : 'N/A (Root/Fill)';
    txtTemper.style.color = evaluation.isTemperBead ? '#22c55e' : '#cbd5e1';
    txtRefine.textContent = `${evaluation.temperGrainRefinementPct}% (Refined HAZ)`;
    txtTorchPct.textContent = `${Math.round(evaluation.seamProgress * 100)}%`;
  }

  return {
    dom,
    sliderTorch,
    btnPlay,
    btnCutSolid,
    btnCutTransverse,
    btnCutLong,
    update,
  };
}

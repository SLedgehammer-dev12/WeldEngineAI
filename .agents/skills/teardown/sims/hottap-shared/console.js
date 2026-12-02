// 1600x900 Responsive HUD & Telemetry Console for Hot-Tap Simulator

export const CAMS = {
  iso: {name: 'ISOMETRIC', pos: [0, 3.2, 7.8], target: [0, 2.2, 0]},
  section: {name: 'CUTAWAY SECTION', pos: [0, 1.8, 4.2], target: [0, 1.6, 0]},
  cutter: {name: 'CUTTER CLOSE-UP', pos: [0, 1.2, 2.2], target: [0, 1.2, 0]},
  valve: {name: 'VALVE TOP', pos: [3.5, 3.8, 3.5], target: [0, 2.5, 0]},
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
          <span style="display:inline-block; width:10px; height:10px; background:#38bdf8; border-radius:2px;"></span>
          HOT-TAP IN-SERVICE DRILLING SIMULATOR
        </div>
        <div style="font-size: 11px; color: #94a3b8; margin-top: 4px; letter-spacing: 1px;">
          ASME B31.8 APP. I · API 1104 ANNEX B · PRCI THERMAL BURN-THROUGH CRITERIA
        </div>
      </div>
      <div style="display: flex; gap: 8px;">
        <span style="background: rgba(15, 23, 42, 0.85); border: 1px solid #334155; padding: 6px 12px; border-radius: 4px; font-size: 10px; color: #38bdf8;">12" NPS X52</span>
        <span style="background: rgba(15, 23, 42, 0.85); border: 1px solid #334155; padding: 6px 12px; border-radius: 4px; font-size: 10px; color: #22c55e;">40 BAR LIVE</span>
        <span style="background: rgba(15, 23, 42, 0.85); border: 1px solid #334155; padding: 6px 12px; border-radius: 4px; font-size: 10px; color: #f59e0b;">SPLIT TEE SLEEVE</span>
      </div>
    </div>

    <!-- Middle Telemetry Sidebars -->
    <div style="display: flex; justify-content: space-between; align-items: center; width: 100%; pointer-events: none;">
      <!-- Left Panel: Line & Machine Telemetry -->
      <div style="background: rgba(15, 23, 42, 0.85); border: 1px solid #334155; padding: 18px; border-radius: 6px; width: 260px; pointer-events: auto; backdrop-filter: blur(8px);">
        <div style="font-size: 11px; font-weight: 700; color: #38bdf8; margin-bottom: 12px; letter-spacing: 1px; border-bottom: 1px solid #334155; padding-bottom: 6px;">
          HYDRAULIC & BORING TELEMETRY
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">PIPELINE PRESSURE</span>
          <span id="txt-pressure" style="font-weight:700; color:#f8fafc;">40.0 bar</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">FLUID VELOCITY</span>
          <span id="txt-velocity" style="font-weight:700; color:#38bdf8;">2.4 m/s</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">CUTTER SPINDLE</span>
          <span id="txt-rpm" style="font-weight:700; color:#e2e8f0;">0 RPM</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">FEED PENETRATION</span>
          <span id="txt-depth" style="font-weight:700; color:#f59e0b;">0.0 mm</span>
        </div>
        <div style="display: flex; justify-content: space-between;">
          <span style="color:#94a3b8;">VALVE GATE</span>
          <span id="txt-valve" style="font-weight:700; color:#ef4444;">CLOSED</span>
        </div>
      </div>

      <!-- Right Panel: Welding Metallurgy & Burn-Through Risk -->
      <div style="background: rgba(15, 23, 42, 0.85); border: 1px solid #334155; padding: 18px; border-radius: 6px; width: 280px; pointer-events: auto; backdrop-filter: blur(8px);">
        <div style="font-size: 11px; font-weight: 700; color: #22c55e; margin-bottom: 12px; letter-spacing: 1px; border-bottom: 1px solid #334155; padding-bottom: 6px;">
          METALLURGY & INTEGRITY (PRCI)
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">BURN-THROUGH MARGIN</span>
          <span id="txt-btm" style="font-weight:700; color:#22c55e;">1.85× (SAFE)</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">COOLING TIME t8/5</span>
          <span id="txt-t85" style="font-weight:700; color:#f8fafc;">3.8 s</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">MAX HAZ HARDNESS</span>
          <span id="txt-hv" style="font-weight:700; color:#38bdf8;">285 HV10</span>
        </div>
        <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
          <span style="color:#94a3b8;">API 1104 ANNEX B</span>
          <span style="font-weight:700; color:#22c55e;">PASS (&lt;350 HV)</span>
        </div>
        <div style="display: flex; justify-content: space-between;">
          <span style="color:#94a3b8;">COUPON STATUS</span>
          <span id="txt-coupon" style="font-weight:700; color:#94a3b8;">INTACT WALL</span>
        </div>
      </div>
    </div>

    <!-- Bottom Control Bar -->
    <div style="background: rgba(15, 23, 42, 0.9); border: 1px solid #334155; border-radius: 8px; padding: 16px 24px; pointer-events: auto; backdrop-filter: blur(8px);">
      <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;">
        <div style="display: flex; align-items: center; gap: 12px;">
          <span style="font-size: 10px; color: #94a3b8; letter-spacing: 1px;">STAGE:</span>
          <span id="txt-phase" style="font-size: 12px; font-weight: 700; color: #38bdf8; background: #0369a1; padding: 3px 10px; border-radius: 4px;">STANDBY</span>
        </div>
        <div style="display: flex; gap: 10px;">
          <button id="btn-cut-solid" style="background:#334155; border:none; color:#f8fafc; padding:6px 14px; border-radius:4px; cursor:pointer; font-size:10px; font-weight:600;">SOLID</button>
          <button id="btn-cut-section" style="background:#0284c7; border:none; color:#f8fafc; padding:6px 14px; border-radius:4px; cursor:pointer; font-size:10px; font-weight:600;">SECTION</button>
          <button id="btn-cut-xray" style="background:#334155; border:none; color:#f8fafc; padding:6px 14px; border-radius:4px; cursor:pointer; font-size:10px; font-weight:600;">X-RAY</button>
        </div>
      </div>

      <!-- Scrubber Slider -->
      <div style="display: flex; align-items: center; gap: 16px;">
        <button id="btn-play" style="background:#22c55e; border:none; color:#0f172a; padding:6px 16px; border-radius:4px; cursor:pointer; font-weight:700; font-size:11px;">PAUSE</button>
        <input id="slider-stroke" type="range" min="0" max="1000" value="0" style="flex:1; accent-color:#38bdf8; cursor:pointer;" />
        <span id="txt-stroke-pct" style="width: 50px; text-align: right; font-weight:700; color:#38bdf8;">0%</span>
      </div>

      <!-- Camera View Buttons -->
      <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 10px; font-size: 10px; color: #94a3b8;">
        <div style="display: flex; gap: 8px;">
          <span>CAMERAS:</span>
          <button class="btn-cam" data-cam="iso" style="background:none; border:1px solid #475569; color:#cbd5e1; padding:2px 8px; border-radius:3px; cursor:pointer;">ISOMETRIC</button>
          <button class="btn-cam" data-cam="section" style="background:none; border:1px solid #475569; color:#cbd5e1; padding:2px 8px; border-radius:3px; cursor:pointer;">CUTAWAY SECTION</button>
          <button class="btn-cam" data-cam="cutter" style="background:none; border:1px solid #475569; color:#cbd5e1; padding:2px 8px; border-radius:3px; cursor:pointer;">CUTTER CLOSE-UP</button>
          <button class="btn-cam" data-cam="valve" style="background:none; border:1px solid #475569; color:#cbd5e1; padding:2px 8px; border-radius:3px; cursor:pointer;">VALVE TOP</button>
        </div>
        <div style="color:#64748b;">
          DRAG TO ORBIT · SCROLL TO ZOOM · CLICK BUTTONS TO INSPECT
        </div>
      </div>
    </div>
  `;

  parent.appendChild(dom);

  // References
  const txtPressure = dom.querySelector('#txt-pressure');
  const txtRpm = dom.querySelector('#txt-rpm');
  const txtDepth = dom.querySelector('#txt-depth');
  const txtValve = dom.querySelector('#txt-valve');
  const txtBtm = dom.querySelector('#txt-btm');
  const txtT85 = dom.querySelector('#txt-t85');
  const txtHv = dom.querySelector('#txt-hv');
  const txtCoupon = dom.querySelector('#txt-coupon');
  const txtPhase = dom.querySelector('#txt-phase');
  const txtStrokePct = dom.querySelector('#txt-stroke-pct');
  const sliderStroke = dom.querySelector('#slider-stroke');
  const btnPlay = dom.querySelector('#btn-play');
  const btnCutSolid = dom.querySelector('#btn-cut-solid');
  const btnCutSection = dom.querySelector('#btn-cut-section');
  const btnCutXray = dom.querySelector('#btn-cut-xray');

  function update(pose) {
    txtPressure.textContent = `${pose.pressureBar.toFixed(1)} bar`;
    txtRpm.textContent = `${Math.round(pose.cutterRpm)} RPM`;
    txtDepth.textContent = `${pose.penetrationDepthMm} mm`;
    txtValve.textContent = pose.valveOpen >= 0.95 ? 'OPEN 100%' : pose.valveOpen <= 0.05 ? 'CLOSED' : `${Math.round(pose.valveOpen * 100)}% OPEN`;
    txtValve.style.color = pose.valveOpen >= 0.95 ? '#22c55e' : pose.valveOpen <= 0.05 ? '#ef4444' : '#f59e0b';
    txtBtm.textContent = `${pose.burnThroughMargin}× (SAFE)`;
    txtT85.textContent = `${pose.t85} s`;
    txtHv.textContent = `${pose.hazHardness} HV10`;
    txtCoupon.textContent = pose.couponDetached ? 'RETAINED & EXTRACTED' : 'INTACT WALL';
    txtCoupon.style.color = pose.couponDetached ? '#22c55e' : '#94a3b8';
    txtPhase.textContent = pose.phase;
    txtStrokePct.textContent = `${Math.round(pose.s * 100)}%`;
  }

  return {
    dom,
    sliderStroke,
    btnPlay,
    btnCutSolid,
    btnCutSection,
    btnCutXray,
    update,
  };
}

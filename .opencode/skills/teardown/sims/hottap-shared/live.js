// Interactive Live Page for Hot-Tap Simulator
import * as THREE from 'three';
import {CAMS, createConsole} from './console.js';
import {evaluateHotTap} from './kin.js';
import {createHotTapStage} from './stage.js';

const W = 1600;
const H = 900;
const IDLE_TIMEOUT = 25; // seconds before auto-tour resumes

export function runLive() {
  // Styles
  const style = document.createElement('style');
  style.textContent = `
    html, body {
      margin: 0; padding: 0; width: 100%; height: 100%;
      background: #090d16; overflow: hidden;
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    }
    #app {
      position: absolute; left: 0; top: 0; width: ${W}px; height: ${H}px;
      transform-origin: 0 0;
    }
    #gl { width: 100%; height: 100%; display: block; cursor: grab; }
    #gl.dragging { cursor: grabbing; }
  `;
  document.head.appendChild(style);

  const app = document.createElement('div');
  app.id = 'app';
  document.body.appendChild(app);

  const canvas = document.createElement('canvas');
  canvas.id = 'gl';
  app.appendChild(canvas);

  const st = createHotTapStage({canvas});
  const ui = createConsole(app);

  // Default cutaway mode: section
  st.mach.setCutawayMode('section');

  // ------------------------------------------------------------ Layout Scaling
  function fit() {
    const scale = Math.min(window.innerWidth / W, window.innerHeight / H);
    const left = (window.innerWidth - W * scale) / 2;
    const top = (window.innerHeight - H * scale) / 2;
    app.style.transform = `translate(${left}px, ${top}px) scale(${scale})`;
    st.resize(W, H);
  }
  window.addEventListener('resize', fit);
  fit();

  // ------------------------------------------------------------ State & Controls
  let stroke = 0.45; // initial state: shell cutting through wall
  let playing = true;
  let playSpeed = 0.04;
  let lastUserInteraction = performance.now();
  let currentCutaway = 'section';

  // Camera Target Interpolation
  const targetCamPos = new THREE.Vector3(...CAMS.section.pos);
  const targetLookAt = new THREE.Vector3(...CAMS.section.target);
  const currentLookAt = new THREE.Vector3(...CAMS.section.target);

  function setCameraView(preset) {
    targetCamPos.set(...preset.pos);
    targetLookAt.set(...preset.target);
  }

  // ------------------------------------------------------------ Mouse Orbit & Drag
  let isDragging = false;
  let prevMouseX = 0;
  let prevMouseY = 0;

  canvas.addEventListener('mousedown', (e) => {
    isDragging = true;
    canvas.classList.add('dragging');
    prevMouseX = e.clientX;
    prevMouseY = e.clientY;
    lastUserInteraction = performance.now();
  });

  window.addEventListener('mousemove', (e) => {
    if (!isDragging) return;
    const dx = e.clientX - prevMouseX;
    const dy = e.clientY - prevMouseY;
    prevMouseX = e.clientX;
    prevMouseY = e.clientY;
    lastUserInteraction = performance.now();

    // Orbit around lookAt
    const offset = st.camera.position.clone().sub(currentLookAt);
    const radius = offset.length();
    let theta = Math.atan2(offset.x, offset.z) - dx * 0.006;
    let phi = Math.acos(Math.max(-1, Math.min(1, offset.y / radius))) - dy * 0.006;
    phi = Math.max(0.1, Math.min(Math.PI - 0.1, phi));

    targetCamPos.x = currentLookAt.x + radius * Math.sin(phi) * Math.sin(theta);
    targetCamPos.y = currentLookAt.y + radius * Math.cos(phi);
    targetCamPos.z = currentLookAt.z + radius * Math.sin(phi) * Math.cos(theta);
  });

  window.addEventListener('mouseup', () => {
    isDragging = false;
    canvas.classList.remove('dragging');
  });

  canvas.addEventListener('wheel', (e) => {
    e.preventDefault();
    lastUserInteraction = performance.now();
    const zoomFactor = e.deltaY > 0 ? 1.08 : 0.92;
    const offset = targetCamPos.clone().sub(currentLookAt).multiplyScalar(zoomFactor);
    if (offset.length() > 1.2 && offset.length() < 20) {
      targetCamPos.copy(currentLookAt).add(offset);
    }
  }, {passive: false});

  // ------------------------------------------------------------ UI Event Bindings
  ui.sliderStroke.addEventListener('input', (e) => {
    stroke = Number(e.target.value) / 1000;
    playing = false;
    ui.btnPlay.textContent = 'PLAY';
    ui.btnPlay.style.background = '#38bdf8';
    lastUserInteraction = performance.now();
  });

  ui.btnPlay.addEventListener('click', () => {
    playing = !playing;
    ui.btnPlay.textContent = playing ? 'PAUSE' : 'PLAY';
    ui.btnPlay.style.background = playing ? '#22c55e' : '#38bdf8';
    lastUserInteraction = performance.now();
  });

  function updateCutawayButtons(mode) {
    currentCutaway = mode;
    st.mach.setCutawayMode(mode);
    ui.btnCutSolid.style.background = mode === 'solid' ? '#0284c7' : '#334155';
    ui.btnCutSection.style.background = mode === 'section' ? '#0284c7' : '#334155';
    ui.btnCutXray.style.background = mode === 'xray' ? '#0284c7' : '#334155';
  }

  ui.btnCutSolid.addEventListener('click', () => { updateCutawayButtons('solid'); lastUserInteraction = performance.now(); });
  ui.btnCutSection.addEventListener('click', () => { updateCutawayButtons('section'); lastUserInteraction = performance.now(); });
  ui.btnCutXray.addEventListener('click', () => { updateCutawayButtons('xray'); lastUserInteraction = performance.now(); });

  ui.dom.querySelectorAll('.btn-cam').forEach((btn) => {
    btn.addEventListener('click', () => {
      const camKey = btn.dataset.cam;
      if (CAMS[camKey]) {
        setCameraView(CAMS[camKey]);
        lastUserInteraction = performance.now();
      }
    });
  });

  // ------------------------------------------------------------ Main Loop
  let lastTime = performance.now();

  function animate(now) {
    requestAnimationFrame(animate);
    const dt = Math.min((now - lastTime) / 1000, 0.1);
    lastTime = now;

    // Auto-tour when idle
    const isIdle = (now - lastUserInteraction) > IDLE_TIMEOUT * 1000;
    if (isIdle) {
      playing = true;
      ui.btnPlay.textContent = 'PAUSE (TOUR)';
      ui.btnPlay.style.background = '#eab308';
      // Slow subtle orbit
      targetCamPos.x = targetCamPos.x * Math.cos(dt * 0.15) - targetCamPos.z * Math.sin(dt * 0.15);
      targetCamPos.z = targetCamPos.x * Math.sin(dt * 0.15) + targetCamPos.z * Math.cos(dt * 0.15);
    }

    if (playing) {
      stroke = (stroke + dt * playSpeed) % 1.0;
      ui.sliderStroke.value = Math.round(stroke * 1000);
    }

    // Smooth camera damping
    st.camera.position.lerp(targetCamPos, 0.08);
    currentLookAt.lerp(targetLookAt, 0.08);
    st.camera.lookAt(currentLookAt);

    // Compute physics & evaluate pose
    const pose = evaluateHotTap(stroke);
    ui.update(pose);
    st.render(pose);
  }

  requestAnimationFrame(animate);
}

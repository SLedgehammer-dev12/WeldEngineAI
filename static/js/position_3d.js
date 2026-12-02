/**
 * 3D Schematic Welding Position & Joint Visualizer for Module 1
 * API 1104 & ASME Section IX Standard Compliant
 * 
 * Features:
 * - Strictly locked workpiece physical welding position (1G, 2G, 5G, 6G / 1G-4G)
 * - Orbit camera controls (free view rotation without distorting standard position)
 * - Dynamic Torch Progression Animation:
 *   * Downhill (Aşağı Doğru): Torch starts at 12:00 top and travels along seam to 06:00 bottom
 *   * Uphill (Yukarı Doğru): Torch starts at 06:00 bottom and travels along seam to 12:00 top
 * - Active electric arc light flicker & sparks
 * - Camera Reset & HUD overlay
 */

// WebGL kullanılabilirlik kontrolü (2D fallback için ortak yardımcı)
function isWebGLAvailable() {
    try {
        const canvas = document.createElement('canvas');
        return !!(window.WebGLRenderingContext &&
            (canvas.getContext('webgl') || canvas.getContext('experimental-webgl')));
    } catch (e) {
        return false;
    }
}
window.isWebGLAvailable = isWebGLAvailable;

function renderWebGLFallback(container, title) {
    if (!container) return;
    container.innerHTML = `
        <div style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:10px;background:#0b1120;color:#cbd5e1;font-family:Inter,sans-serif;padding:16px;text-align:center;">
            <svg viewBox="0 0 320 120" width="80%" style="max-width:340px;opacity:0.9">
                <rect x="10" y="45" width="300" height="30" rx="6" fill="#334155" stroke="#64748b"/>
                <line x1="10" y1="60" x2="310" y2="60" stroke="#38bdf8" stroke-width="3" stroke-dasharray="6 4"/>
                <circle cx="160" cy="60" r="9" fill="#f59e0b" stroke="#f8fafc" stroke-width="2"/>
                <text x="160" y="30" text-anchor="middle" fill="#94a3b8" font-size="11" font-family="monospace">2D ŞEMATİK ÖNİZLEME</text>
                <text x="160" y="100" text-anchor="middle" fill="#64748b" font-size="10" font-family="monospace">${title || ""}</text>
            </svg>
            <div style="font-size:11px;color:#94a3b8;max-width:420px;line-height:1.5">
                3D görünüm bu tarayıcıda kullanılamıyor (WebGL kapalı veya GPU hızlandırma yok).
                Lütfen donanım hızlandırmayı etkinleştirin veya güncel bir tarayıcı kullanın.
            </div>
        </div>`;
}

// Ortak GPU kaynak temizliği (CR-ITEM-3.6): sahneden kaldırılan nesnelerin
// geometri/malzeme/dokuları serbest bırakılmazsa WebGL belleği büyür.
window.disposeObject3D = window.disposeObject3D || function (obj) {
    if (!obj) return;
    try {
        obj.traverse(function (child) {
            try {
                if (child.geometry && typeof child.geometry.dispose === "function") child.geometry.dispose();
            } catch (e) { /* noop */ }
            const mats = Array.isArray(child.material) ? child.material : (child.material ? [child.material] : []);
            mats.forEach(function (m) {
                if (!m) return;
                try {
                    Object.keys(m).forEach(function (k) {
                        const v = m[k];
                        if (v && v.isTexture && typeof v.dispose === "function") { try { v.dispose(); } catch (e) { /* noop */ } }
                    });
                    if (typeof m.dispose === "function") m.dispose();
                } catch (e) { /* noop */ }
            });
        });
    } catch (e) { /* noop */ }
};

window.destroyThreeViewer = window.destroyThreeViewer || function (viewer) {
    if (!viewer) return;
    try {
        if (viewer.animationId != null && typeof cancelAnimationFrame === "function") cancelAnimationFrame(viewer.animationId);
    } catch (e) { /* noop */ }
    viewer.animationId = null;
    try {
        if (viewer.scene) {
            if (typeof window.disposeObject3D === "function") window.disposeObject3D(viewer.scene);
            if (typeof viewer.scene.clear === "function") { try { viewer.scene.clear(); } catch (e) { /* noop */ } }
        }
    } catch (e) { /* noop */ }
    try {
        if (viewer.renderer) {
            if (typeof viewer.renderer.dispose === "function") viewer.renderer.dispose();
            if (typeof viewer.renderer.forceContextLoss === "function") viewer.renderer.forceContextLoss();
            if (viewer.renderer.domElement && viewer.renderer.domElement.parentNode) {
                viewer.renderer.domElement.parentNode.removeChild(viewer.renderer.domElement);
            }
        }
    } catch (e) { /* noop */ }
    viewer.renderer = null;
    viewer.scene = null;
    viewer.camera = null;
};

class PositionVisualizer3D {    constructor(containerId) {
        this.container = document.getElementById(containerId);
        this.scene = null;
        this.camera = null;
        this.renderer = null;
        this.jointGroup = null;
        this.torchGroup = null;
        this.arcLight = null;
        this.arcFlame = null;
        this.animationId = null;

        // Camera Spherical Coordinates for Orbit
        this.cameraRadius = 26;
        this.cameraTheta = Math.PI / 4; // azimuth
        this.cameraPhi = Math.PI / 3;   // elevation

        // Torch Animation State
        this.torchProgress = 0.0;
        this.pipeRadius = 3.5;

        this.currentConfig = {
            productForm: 'pipe',
            position: '5G',
            progression: 'vertical_down',
            diameterMm: 219.1,
            thicknessMm: 8.18,
            bevelAngle: 30,
            manufacturingType: 'mainline',
            hotTapView: 'fillet',
            hotTapFitting: 'split_tee'
        };
    }

    init() {
        if (!this.container || !window.THREE) return;
        if (window.isWebGLAvailable && !window.isWebGLAvailable()) {
            renderWebGLFallback(this.container, "3D Pozisyon & Torç");
            this.webglUnavailable = true;
            return;
        }

        const width = this.container.clientWidth || 400;
        const height = this.container.clientHeight || 260;

        const isWorkshop = document.documentElement.classList.contains("theme-workshop");
        const bgColor = isWorkshop ? 0xf1f5f9 : 0x070b14;

        this.scene = new THREE.Scene();
        this.scene.background = new THREE.Color(bgColor);

        this.camera = new THREE.PerspectiveCamera(40, width / height, 0.1, 1000);
        this.updateCameraOrbit();

        this.renderer = new THREE.WebGLRenderer({ antialias: true });
        this.renderer.setSize(width, height);
        this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        this.container.innerHTML = "";
        this.container.style.position = "relative";
        this.container.setAttribute("tabindex", "0");
        this.container.setAttribute("role", "application");
        this.container.setAttribute("aria-label", "3D kaynak pozisyonu görünümü. Ok tuşlarıyla döndürün, artı ve eksi tuşlarıyla yakınlaştırın.");
        this.container.appendChild(this.renderer.domElement);

        // Lighting
        const ambient = new THREE.AmbientLight(0xffffff, 1.25);
        this.scene.add(ambient);

        const dirLight = new THREE.DirectionalLight(0xffffff, 1.8);
        dirLight.position.set(15, 25, 20);
        this.scene.add(dirLight);

        const fillLight = new THREE.DirectionalLight(0x94a3b8, 0.8);
        fillLight.position.set(-15, -10, -15);
        this.scene.add(fillLight);

        const rimLight = new THREE.DirectionalLight(0x38bdf8, 1.5);
        rimLight.position.set(-20, 20, -25);
        this.scene.add(rimLight);

        // World Coordinates Grid floor (reference plane)
        this.gridHelper = new THREE.GridHelper(30, 20, isWorkshop ? 0x94a3b8 : 0x1e293b, isWorkshop ? 0xcbd5e1 : 0x0f172a);
        this.gridHelper.position.y = -7.0;
        this.scene.add(this.gridHelper);

        this.setupOrbitControls();
        this.createHUDOverlay();
        this.rebuildModel();

        this.animate = this.animate.bind(this);
        this.animate();
    }

    createHUDOverlay() {
        // Overlay container
        const overlay = document.createElement("div");
        overlay.id = "pos3d-hud-overlay";
        overlay.className = "absolute inset-0 pointer-events-none p-2.5 flex flex-col justify-between select-none";

        overlay.innerHTML = `
            <div class="flex items-center justify-between w-full pointer-events-auto">
                <span id="pos3d-badge-pos" class="px-2 py-0.5 rounded bg-slate-900/90 border border-sky-500/40 text-[10px] font-bold text-sky-400 backdrop-blur-sm shadow">
                    Pozisyon: 5G (Sabit Eksen - Kilitli)
                </span>
                <button id="pos3d-btn-reset-cam" title="Kamera Bakış Açısını Sıfırla" class="px-2 py-0.5 rounded bg-slate-800/90 hover:bg-slate-700 text-[10px] text-slate-300 border border-slate-700 backdrop-blur-sm transition-all flex items-center space-x-1 cursor-pointer shadow">
                    <span>↺ Sıfırla</span>
                </button>
            </div>
            <div class="flex items-center justify-between w-full">
                <span id="pos3d-badge-prog" class="px-2 py-0.5 rounded bg-slate-900/90 border border-emerald-500/40 text-[10px] font-mono text-emerald-400 backdrop-blur-sm shadow">
                    İlerleme: Aşağı Doğru (Downhill) ⬇
                </span>
                <span class="text-[9px] text-slate-500 font-mono">
                    Fare: Çevir / Zoom
                </span>
            </div>
        `;

        this.container.appendChild(overlay);

        const resetBtn = overlay.querySelector("#pos3d-btn-reset-cam");
        if (resetBtn) {
            resetBtn.addEventListener("click", (e) => {
                e.stopPropagation();
                this.resetCamera();
            });
        }
    }

    updateHUD() {
        const badgePos = this.container.querySelector("#pos3d-badge-pos");
        const badgeProg = this.container.querySelector("#pos3d-badge-prog");
        const { productForm, position, progression, manufacturingType, hotTapView, hotTapFitting } = this.currentConfig;
        const isHotTap = manufacturingType === 'hot_tap';

        if (badgePos) {
            if (isHotTap) {
                const fit = hotTapFitting || 'split_tee';
                if (fit === 'reinforcement_pad') {
                    const viewLabel = (hotTapView === 'longitudinal') ? 'İç Köşe (Branşman Nozul)' : ((hotTapView === 'branch') ? 'Branch Groove (Branşman Oluk — fittingsiz)' : 'Dış Çevre Köşe & Temper Bead');
                    badgePos.textContent = `Hot-Tap: Takviye Pedi (Donut) — ${viewLabel}`;
                    badgePos.className = "px-2 py-0.5 rounded bg-amber-950/90 border border-amber-500/50 text-[10px] font-bold text-amber-300 backdrop-blur-sm shadow";
                } else if (fit === 'saddle') {
                    const viewLabel = (hotTapView === 'longitudinal') ? 'İç Köşe (Branşman Nozul)' : ((hotTapView === 'branch') ? 'Branch Groove (Branşman Oluk — fittingsiz)' : 'Semer Çevre Köşe & Temper Bead');
                    badgePos.textContent = `Hot-Tap: Takviye Semeri (Saddle) — ${viewLabel}`;
                    badgePos.className = "px-2 py-0.5 rounded bg-amber-950/90 border border-amber-500/50 text-[10px] font-bold text-amber-300 backdrop-blur-sm shadow";
                } else if (fit === 'full_encirclement_sleeve') {
                    const viewLabel = (hotTapView === 'longitudinal') ? 'Boyuna Alın (Altlık Lamalı)' : ((hotTapView === 'branch') ? 'Branch Groove (fittingsiz)' : ((hotTapView === 'sb_fillet') ? 'Manşon-Branşman Köşe' : 'Çevresel Uç Köşe & Temper Bead'));
                    badgePos.textContent = `Hot-Tap: Tip B Tam Saran Kovan — ${viewLabel}`;
                    badgePos.className = "px-2 py-0.5 rounded bg-amber-950/90 border border-amber-500/50 text-[10px] font-bold text-amber-300 backdrop-blur-sm shadow";
                } else if (fit === 'reinforcing_sleeve') {
                    badgePos.textContent = `Hot-Tap: Tip A Açık Uçlu Kovan — Boyuna Alın (Altlık Lamalı)`;
                    badgePos.className = "px-2 py-0.5 rounded bg-amber-950/90 border border-amber-500/50 text-[10px] font-bold text-amber-300 backdrop-blur-sm shadow";
                } else {
                    const viewLabel = (hotTapView === 'longitudinal') ? 'Boyuna Alın (Altlık Lamalı)' : 'Çevresel Köşe & Temper Bead';
                    badgePos.textContent = `Hot-Tap: Split-Tee — ${viewLabel}`;
                    badgePos.className = "px-2 py-0.5 rounded bg-amber-950/90 border border-amber-500/50 text-[10px] font-bold text-amber-300 backdrop-blur-sm shadow";
                }
            } else {
                const formLabel = productForm === 'pipe' ? 'Boru' : 'Plaka';
                const pUp = String(position || '5G').toUpperCase();
                const isRot = /\b1[GF]\b/.test(pUp);
                let angleTxt = '0° Yatay';
                if (/2[GF]|3[GF]|4F/.test(pUp)) angleTxt = '90° Düşey';
                else if (/6G|6F/.test(pUp) || (productForm === 'pipe' && /1F/.test(pUp))) angleTxt = '45° Eğimli';
                else if (/4G/.test(pUp)) angleTxt = '0° Tavan';
                badgePos.textContent = `Pozisyon: ${position || '5G'} (${formLabel} · ${angleTxt} · ${isRot ? 'Döner' : 'Sabit'})`;
                badgePos.className = "px-2 py-0.5 rounded bg-slate-900/90 border border-sky-500/40 text-[10px] font-bold text-sky-400 backdrop-blur-sm shadow";
            }
            // Şematik ölçü şerhi: kovan/branşman oranları (3×D, 1×D, eyer eğrisi)
            // tasarıma esas değildir; B31.8 Ek I + fitting üretici şartnamesine bakınız.
            badgePos.title = isHotTap
                ? "Şematik görünüm — kovan/branşman ölçüleri tasarıma esas değildir; B31.8 Ek I ve fitting üretici şartnamesine bakınız."
                : "Şematik görünüm";
        }

        if (badgeProg) {
            if (isHotTap) {
                const fit = hotTapFitting || 'split_tee';
                if (fit === 'reinforcement_pad' || fit === 'saddle') {
                    if (hotTapView === 'longitudinal') {
                        badgeProg.textContent = "Torç: 45° Nozul Dibinde Dairesel İlerleme ⟳";
                        badgeProg.className = "px-2 py-0.5 rounded bg-slate-900/90 border border-cyan-500/40 text-[10px] font-mono text-cyan-300 backdrop-blur-sm shadow";
                    } else if (hotTapView === 'branch') {
                        badgeProg.textContent = "Torç: Oluk Dibinde Dairesel İlerleme (fittingsiz) ⟳";
                        badgeProg.className = "px-2 py-0.5 rounded bg-slate-900/90 border border-cyan-500/40 text-[10px] font-mono text-cyan-300 backdrop-blur-sm shadow";
                    } else {
                        badgeProg.textContent = "Torç: 45° Dış Çevre Açısı (360° Dairesel Yörünge) ⟳";
                        badgeProg.className = "px-2 py-0.5 rounded bg-slate-900/90 border border-amber-500/40 text-[10px] font-mono text-amber-400 backdrop-blur-sm shadow";
                    }
                } else if (fit === 'reinforcing_sleeve') {
                    badgeProg.textContent = "İlerleme: Eksenel Boyuna Dikiş (Açık Uçta Köşe Yok) ➔";
                    badgeProg.className = "px-2 py-0.5 rounded bg-slate-900/90 border border-red-500/40 text-[10px] font-mono text-red-300 backdrop-blur-sm shadow";
                } else {
                    if (hotTapView === 'longitudinal') {
                        badgeProg.textContent = "İlerleme: Eksenel Boyuna İlerleme (Longitudinal) ➔";
                        badgeProg.className = "px-2 py-0.5 rounded bg-slate-900/90 border border-cyan-500/40 text-[10px] font-mono text-cyan-300 backdrop-blur-sm shadow";
                    } else if (hotTapView === 'branch') {
                        badgeProg.textContent = "Torç: Oluk Dibinde Dairesel İlerleme (fittingsiz) ⟳";
                        badgeProg.className = "px-2 py-0.5 rounded bg-slate-900/90 border border-cyan-500/40 text-[10px] font-mono text-cyan-300 backdrop-blur-sm shadow";
                    } else if (hotTapView === 'sb_fillet') {
                        badgeProg.textContent = "Torç: Manşon-Branşman Birleşiminde Dairesel İlerleme ⟳";
                        badgeProg.className = "px-2 py-0.5 rounded bg-slate-900/90 border border-cyan-500/40 text-[10px] font-mono text-cyan-300 backdrop-blur-sm shadow";
                    } else {
                        const isDown = String(progression || "").toLowerCase().includes("down");
                        badgeProg.textContent = isDown 
                            ? "İlerleme: Aşağı Doğru (Downhill 45° Köşe) ⬇" 
                            : "İlerleme: Yukarı Doğru (Uphill 45° Köşe) ⬆";
                        badgeProg.className = isDown
                            ? "px-2 py-0.5 rounded bg-slate-900/90 border border-amber-500/40 text-[10px] font-mono text-amber-400 backdrop-blur-sm shadow"
                            : "px-2 py-0.5 rounded bg-slate-900/90 border border-emerald-500/40 text-[10px] font-mono text-emerald-400 backdrop-blur-sm shadow";
                    }
                }
            } else {
                const isDown = String(progression || "").toLowerCase().includes("down");
                badgeProg.textContent = isDown 
                    ? "İlerleme: Aşağı Doğru (Downhill) ⬇" 
                    : "İlerleme: Yukarı Doğru (Uphill) ⬆";
                badgeProg.className = isDown
                    ? "px-2 py-0.5 rounded bg-slate-900/90 border border-amber-500/40 text-[10px] font-mono text-amber-400 backdrop-blur-sm shadow"
                    : "px-2 py-0.5 rounded bg-slate-900/90 border border-emerald-500/40 text-[10px] font-mono text-emerald-400 backdrop-blur-sm shadow";
            }
        }
    }

    setupOrbitControls() {
        let isDragging = false;
        let prevPos = { x: 0, y: 0 };
        const el = this.renderer.domElement;

        el.addEventListener('mousedown', (e) => {
            isDragging = true;
            prevPos = { x: e.clientX, y: e.clientY };
        });

        window.addEventListener('mousemove', (e) => {
            if (!isDragging) return;
            const dx = e.clientX - prevPos.x;
            const dy = e.clientY - prevPos.y;

            // Rotate ONLY the camera around origin! The jointGroup rotation remains 100% LOCKED to the standard!
            this.cameraTheta -= dx * 0.008;
            this.cameraPhi = Math.max(0.15, Math.min(Math.PI - 0.15, this.cameraPhi - dy * 0.008));
            this.updateCameraOrbit();

            prevPos = { x: e.clientX, y: e.clientY };
        });

        window.addEventListener('mouseup', () => {
            isDragging = false;
        });

        el.addEventListener('wheel', (e) => {
            e.preventDefault();
            this.cameraRadius += e.deltaY * 0.025;
            this.cameraRadius = Math.min(Math.max(this.cameraRadius, 14), 50);
            this.updateCameraOrbit();
        });

        // Klavye ile orbit: ok tuşları döndürür, +/- yakınlaştırır
        this.container.addEventListener('keydown', (e) => {
            const step = 0.12;
            let handled = true;
            switch (e.key) {
                case 'ArrowLeft': this.cameraTheta += step; break;
                case 'ArrowRight': this.cameraTheta -= step; break;
                case 'ArrowUp': this.cameraPhi = Math.max(0.15, this.cameraPhi - step); break;
                case 'ArrowDown': this.cameraPhi = Math.min(Math.PI - 0.15, this.cameraPhi + step); break;
                case '+': case '=': this.cameraRadius = Math.max(14, this.cameraRadius - 1.5); break;
                case '-': case '_': this.cameraRadius = Math.min(50, this.cameraRadius + 1.5); break;
                default: handled = false;
            }
            if (handled) { e.preventDefault(); this.updateCameraOrbit(); }
        });
    }

    updateCameraOrbit() {
        if (!this.camera) return;
        const target = this.centerTarget || new THREE.Vector3(0, 0, 0);
        this.camera.position.x = target.x + this.cameraRadius * Math.sin(this.cameraPhi) * Math.sin(this.cameraTheta);
        this.camera.position.y = target.y + this.cameraRadius * Math.cos(this.cameraPhi);
        this.camera.position.z = target.z + this.cameraRadius * Math.sin(this.cameraPhi) * Math.cos(this.cameraTheta);
        this.camera.lookAt(target);
    }

    resetCamera() {
        this.cameraRadius = 26;
        this.cameraTheta = Math.PI / 4;
        this.cameraPhi = Math.PI / 3;
        this.updateCameraOrbit();
    }

    update(config) {
        this.currentConfig = { ...this.currentConfig, ...config };
        this.updateHUD();
        this.rebuildModel();
    }

    // Branşman/ana boru OD oranı (3D orantı): girdi yoksa callsitespecific fallback.
    // Sert kural: branşmanOD ≤ headerOD (oran en fazla 1.0).
    hotTapBranchRatio(fallback = 0.5) {
        const cfg = this.currentConfig || {};
        const bod = parseFloat(cfg.branchDiameterMm ?? cfg.branch_diameter_mm);
        const hod = parseFloat(cfg.diameterMm);
        if (!isNaN(bod) && bod > 0 && !isNaN(hod) && hod > 0) return Math.min(bod / hod, 1.0);
        return fallback;
    }

    rebuildModel() {
        if (!this.scene) return;

        if (this.jointGroup) {
            if (typeof window.disposeObject3D === "function") window.disposeObject3D(this.jointGroup);
            this.scene.remove(this.jointGroup);
        }
        if (this.indicatorGroup) {
            if (typeof window.disposeObject3D === "function") window.disposeObject3D(this.indicatorGroup);
            this.scene.remove(this.indicatorGroup);
            this.indicatorGroup = null;
        }

        this.jointGroup = new THREE.Group();
        const { productForm, position, progression, diameterMm, thicknessMm, bevelAngle, manufacturingType, hotTapView, hotTapFitting } = this.currentConfig;
        const isHotTap = manufacturingType === 'hot_tap';

        if (isHotTap) {
            const fit = hotTapFitting || 'split_tee';
            if (fit === 'reinforcement_pad' || fit === 'saddle') {
                this.buildHotTapReinforcementPad(diameterMm, thicknessMm, position, progression, hotTapView, fit);
            } else if (fit === 'full_encirclement_sleeve' || fit === 'reinforcing_sleeve') {
                this.buildHotTapCylindricalSleeve(diameterMm, thicknessMm, position, progression, hotTapView, fit);
            } else {
                this.buildHotTapSplitTee(diameterMm, thicknessMm, position, progression, hotTapView);
            }
        } else if (productForm === 'pipe') {
            this.buildPipeJoint(diameterMm, thicknessMm, bevelAngle, position, progression);
        } else {
            this.buildPlateJoint(thicknessMm, bevelAngle, position, progression);
        }

        this.scene.add(this.jointGroup);

        if (!isHotTap) {
            this.buildOrientationIndicators(position, productForm, progression);
        }

        // Compute assembly bounding box for perfect vertical and horizontal viewport centering
        const box = new THREE.Box3().setFromObject(this.jointGroup);
        this.centerTarget = new THREE.Vector3(0, 0, 0);
        if (!box.isEmpty()) {
            box.getCenter(this.centerTarget);
        }

        this.updateHUD();
        this.updateCameraOrbit();
    }

    createTextSprite(text, borderHex = '#38bdf8', textHex = '#f8fafc') {
        const canvas = document.createElement('canvas');
        canvas.width = 256;
        canvas.height = 64;
        const ctx = canvas.getContext('2d');
        if (ctx) {
            ctx.fillStyle = 'rgba(15, 23, 42, 0.90)';
            ctx.strokeStyle = borderHex;
            ctx.lineWidth = 3;
            ctx.beginPath();
            if (typeof ctx.roundRect === 'function') {
                ctx.roundRect(6, 8, 244, 48, 10);
            } else {
                ctx.rect(6, 8, 244, 48);
            }
            ctx.fill();
            ctx.stroke();

            ctx.fillStyle = textHex;
            ctx.font = 'bold 22px monospace';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText(String(text || ''), 128, 33);
        }
        const tex = new THREE.CanvasTexture(canvas);
        tex.needsUpdate = true;
        const mat = new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false });
        const sprite = new THREE.Sprite(mat);
        sprite.scale.set(3.4, 0.85, 1);
        return sprite;
    }

    createDirectionArrow(dirVec, length, colorHex) {
        const group = new THREE.Group();
        const dir = dirVec.clone().normalize();
        const shaftLen = Math.max(0.5, length - 0.55);
        const mat = new THREE.MeshBasicMaterial({ color: colorHex });
        const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, shaftLen, 10), mat);
        shaft.position.y = shaftLen / 2;
        const head = new THREE.Mesh(new THREE.ConeGeometry(0.20, 0.55, 12), mat);
        head.position.y = shaftLen + 0.275;
        group.add(shaft);
        group.add(head);
        group.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
        return group;
    }

    buildOrientationIndicators(position, productForm, progression) {
        if (!this.scene) return;
        this.indicatorGroup = new THREE.Group();
        const pos = String(position || '5G').toUpperCase();
        const isPlate = productForm === 'plate';
        const isRot = /\b1[GF]\b/.test(pos);
        const isVert = /(3G|5G|6G|6GR|3F|5F|6F)/.test(pos);

        // Determine world-space axis vector matching applyStandardPositionRotation / buildPlateJoint
        let axisVec = new THREE.Vector3(1, 0, 0);
        let axisLabel = 'Eksen: 0° Yatay';
        if (isPlate) {
            if (/1F/.test(pos)) {
                axisVec.set(-Math.SQRT1_2, Math.SQRT1_2, 0);
                axisLabel = 'Tekne: 45° Eğimli';
            } else if (/2G|3G|3F/.test(pos)) {
                axisVec.set(0, 1, 0);
                axisLabel = 'Eksen: 90° Düşey';
            } else if (/4G|4F/.test(pos)) {
                axisVec.set(1, 0, 0);
                axisLabel = 'Eksen: 0° Tavan';
            }
        } else {
            if (/2G|2F|3F|4F/.test(pos)) {
                axisVec.set(0, 1, 0);
                axisLabel = 'Eksen: 90° Düşey';
            } else if (/6G|6GR|6F|1F/.test(pos)) {
                axisVec.set(-Math.SQRT1_2, Math.SQRT1_2, 0);
                axisLabel = 'Eksen: 45° Eğimli';
            }
        }

        // 1. Axis Centerline (dashed cyan) + Angle Sprite
        const halfLen = 8.2;
        const lineGeo = new THREE.BufferGeometry().setFromPoints([
            axisVec.clone().multiplyScalar(-halfLen),
            axisVec.clone().multiplyScalar(halfLen)
        ]);
        const lineMat = new THREE.LineDashedMaterial({ color: 0x38bdf8, dashSize: 0.55, gapSize: 0.35, transparent: true, opacity: 0.9 });
        const axisLine = new THREE.Line(lineGeo, lineMat);
        axisLine.computeLineDistances();
        this.indicatorGroup.add(axisLine);

        const axisSprite = this.createTextSprite(axisLabel, '#38bdf8', '#7dd3fc');
        const labelAnchor = axisVec.clone().multiplyScalar(halfLen + 0.9);
        if (Math.abs(axisVec.y) > 0.9) labelAnchor.set(2.4, halfLen - 0.6, 0);
        axisSprite.position.copy(labelAnchor);
        this.indicatorGroup.add(axisSprite);

        // 2. Gravity Vector (g ↓) on left side of scene
        const gravArrow = this.createDirectionArrow(new THREE.Vector3(0, -1, 0), 3.4, 0xf59e0b);
        gravArrow.position.set(-8.6, 4.4, 0);
        this.indicatorGroup.add(gravArrow);
        const gravSprite = this.createTextSprite('g ↓ Yerçekimi', '#f59e0b', '#fde68a');
        gravSprite.position.set(-8.6, 5.1, 0);
        gravSprite.scale.set(2.8, 0.72, 1);
        this.indicatorGroup.add(gravSprite);

        // 3. Rotation Ring for 1G / 1F
        if (isRot) {
            const arcR = isPlate ? 3.2 : (this.pipeRadius + 1.0);
            const arcGeo = new THREE.TorusGeometry(arcR, 0.08, 10, 36, Math.PI * 1.45);
            const arcMat = new THREE.MeshBasicMaterial({ color: 0x10b981 });
            const arcMesh = new THREE.Mesh(arcGeo, arcMat);
            const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), axisVec.clone().normalize());
            arcMesh.quaternion.copy(q);
            arcMesh.position.copy(axisVec.clone().multiplyScalar(-4.6));
            this.indicatorGroup.add(arcMesh);

            const rotSprite = this.createTextSprite('↻ Döner Parça', '#10b981', '#6ee7b7');
            const rotPos = axisVec.clone().multiplyScalar(-4.6);
            rotPos.y += arcR + 0.9;
            rotSprite.position.copy(rotPos);
            rotSprite.scale.set(2.8, 0.72, 1);
            this.indicatorGroup.add(rotSprite);
        }

        // 4. Weld Progression Arrow (↑ Uphill / ↓ Downhill) for vertical positions
        if (isVert) {
            const isDown = String(progression || '').toLowerCase().includes('down');
            const progDir = new THREE.Vector3(0, isDown ? -1 : 1, 0);
            const progArrow = this.createDirectionArrow(progDir, 3.0, isDown ? 0xf59e0b : 0x10b981);
            const px = isPlate ? 4.8 : (this.pipeRadius + 2.2);
            progArrow.position.set(px, isDown ? 1.5 : -1.5, 1.8);
            this.indicatorGroup.add(progArrow);

            const progSprite = this.createTextSprite(isDown ? '↓ İlerleme: Aşağı' : '↑ İlerleme: Yukarı', isDown ? '#f59e0b' : '#10b981', '#f8fafc');
            progSprite.position.set(px + 0.6, isDown ? 2.2 : -2.2, 1.8);
            progSprite.scale.set(3.2, 0.75, 1);
            this.indicatorGroup.add(progSprite);
        }

        this.scene.add(this.indicatorGroup);
    }

    applyStandardPositionRotation(position) {
        if (!this.jointGroup) return;
        const pos = String(position || '5G').toUpperCase();
        // Pipe & Collar standard angles (local Y-axis cylinder):
        //   0° Horizontal: rotation.z = PI/2  (1G, 5G, 5F)
        //  90° Vertical:   rotation.z = 0     (2G, 2F, 3F, 4F)
        //  45° Inclined:   rotation.z = PI/4  (6G, 6GR, 6F, 1F pipe rotated per ASME QW-461.6)
        if (/2G|2F|3F|4F/.test(pos)) {
            this.jointGroup.rotation.set(0, 0, 0);
        } else if (/6G|6F|1F/.test(pos)) {
            this.jointGroup.rotation.set(0, 0, Math.PI / 4);
        } else {
            this.jointGroup.rotation.set(0, 0, Math.PI / 2);
        }
    }

    buildPipeJoint(diameterMm, thicknessMm, bevelAngle, position, progression) {
        this.pipeRadius = Math.min(Math.max((diameterMm / 219.1) * 3.5, 2.2), 5.5);
        const radius = this.pipeRadius;
        const length = 12.0;

        // Pipe Metal Material - Brushed Carbon Steel
        const steelMat = new THREE.MeshStandardMaterial({
            color: 0x64748b,
            metalness: 0.70,
            roughness: 0.32,
            side: THREE.DoubleSide
        });

        // Weld Seam Material - Vivid Electric Cyan
        const seamMat = new THREE.MeshStandardMaterial({
            color: 0x0284c7,
            metalness: 0.90,
            roughness: 0.20,
            emissive: 0x0ea5e9,
            emissiveIntensity: 0.85
        });

        // Pipe Nipple / Collar geometry
        const isFilletPipe = /[1-6]F/i.test(String(position || ""));
        const pipeGeo1 = new THREE.CylinderGeometry(radius, radius, length / 2, 36, 1, true);
        const pipe1 = new THREE.Mesh(pipeGeo1, steelMat);
        pipe1.position.y = length / 4 + 0.1;
        this.jointGroup.add(pipe1);

        if (isFilletPipe) {
            // Köşe kaynağı (fillet): kayar manşon/branşman yakası + köşe kaynak dikişi
            const collarR = radius + Math.min(0.45, Math.max(0.22, (thicknessMm / 12.0) * 0.35));
            const collarGeo = new THREE.CylinderGeometry(collarR, collarR, length * 0.44, 36, 1, true);
            const collar = new THREE.Mesh(collarGeo, steelMat);
            collar.position.y = -(length * 0.22) - 0.05;
            this.jointGroup.add(collar);

            const beadGeo = new THREE.TorusGeometry(radius + 0.18, 0.38, 16, 36);
            const bead = new THREE.Mesh(beadGeo, seamMat);
            bead.rotation.x = Math.PI / 2;
            bead.position.y = -0.05;
            this.jointGroup.add(bead);
        } else {
            // Right Pipe Nipple
            const pipeGeo2 = new THREE.CylinderGeometry(radius, radius, length / 2, 36, 1, true);
            const pipe2 = new THREE.Mesh(pipeGeo2, steelMat);
            pipe2.position.y = -(length / 4 + 0.1);
            this.jointGroup.add(pipe2);

            // Circumferential Weld Bead in middle
            const beadGeo = new THREE.TorusGeometry(radius + 0.08, 0.35, 16, 36);
            const bead = new THREE.Mesh(beadGeo, seamMat);
            bead.rotation.x = Math.PI / 2;
            this.jointGroup.add(bead);
        }

        // Build Animated Torch Group
        this.buildTorchModel(radius + 0.9);

        // STRICT STANDARD POSITIONS
        this.applyStandardPositionRotation(position);
    }

    buildPlateJoint(thicknessMm, bevelAngle, position, progression) {
        const plateW = 6.0;
        const plateH = 8.0;
        const plateT = Math.min(Math.max((thicknessMm / 10.0) * 0.8, 0.4), 2.0);
        const pos = String(position || "1G").toUpperCase();
        const isFilletPlate = /[1-4]F/.test(pos);

        const steelMat = new THREE.MeshStandardMaterial({
            color: 0x475569,
            metalness: 0.8,
            roughness: 0.4
        });

        const seamMat = new THREE.MeshStandardMaterial({
            color: 0x0284c7,
            metalness: 0.9,
            roughness: 0.3,
            emissive: 0x0284c7,
            emissiveIntensity: 0.4
        });

        if (isFilletPlate) {
            // T-Birleştirme Köşe Kaynağı (1F-4F): Yatay taban plakası + dik gövde plakası + üçgen köşe dikişi
            const baseGeo = new THREE.BoxGeometry(plateW * 1.9, plateH, plateT);
            const basePlate = new THREE.Mesh(baseGeo, steelMat);
            this.jointGroup.add(basePlate);

            const webH = plateW * 0.95;
            const webGeo = new THREE.BoxGeometry(plateT, plateH, webH);
            const webPlate = new THREE.Mesh(webGeo, steelMat);
            webPlate.position.set(0, 0, plateT / 2 + webH / 2);
            this.jointGroup.add(webPlate);

            const leg = Math.min(0.65, Math.max(0.32, plateT * 0.65));
            const filletShape = new THREE.Shape();
            filletShape.moveTo(0, 0);
            filletShape.lineTo(leg, 0);
            filletShape.lineTo(0, leg);
            filletShape.closePath();
            const filletGeo = new THREE.ExtrudeGeometry(filletShape, { depth: plateH, bevelEnabled: false });
            filletGeo.center();
            filletGeo.rotateX(Math.PI / 2);
            const filletRight = new THREE.Mesh(filletGeo, seamMat);
            filletRight.position.set(plateT / 2 + leg * 0.35, 0, plateT / 2 + leg * 0.35);
            this.jointGroup.add(filletRight);

            const filletLeft = new THREE.Mesh(filletGeo, seamMat);
            filletLeft.rotation.z = Math.PI;
            filletLeft.position.set(-(plateT / 2 + leg * 0.35), 0, plateT / 2 + leg * 0.35);
            this.jointGroup.add(filletLeft);

            this.buildTorchModelPlate(plateT / 2 + 1.4);

            if (pos.includes("1F")) {
                // 1F Düz Köşe (Oluk 45° eğimli V teknesi)
                this.jointGroup.rotation.set(-Math.PI / 2, 0, Math.PI / 4);
            } else if (pos.includes("2F")) {
                // 2F Yatay Köşe (taban yatay, gövde dik)
                this.jointGroup.rotation.set(-Math.PI / 2, 0, 0);
            } else if (pos.includes("3F")) {
                // 3F Düşey Köşe (dikiş düşey eksende)
                this.jointGroup.rotation.set(0, 0, 0);
            } else if (pos.includes("4F")) {
                // 4F Tavan Köşe (taban üstte, gövde aşağıda)
                this.jointGroup.rotation.set(Math.PI / 2, 0, 0);
            }
            return;
        }

        // Left Plate
        const p1Geo = new THREE.BoxGeometry(plateW, plateH, plateT);
        const p1 = new THREE.Mesh(p1Geo, steelMat);
        p1.position.x = -plateW / 2 - 0.15;
        this.jointGroup.add(p1);

        // Right Plate
        const p2Geo = new THREE.BoxGeometry(plateW, plateH, plateT);
        const p2 = new THREE.Mesh(p2Geo, steelMat);
        p2.position.x = plateW / 2 + 0.15;
        this.jointGroup.add(p2);

        // Center Weld Seam
        const seamGeo = new THREE.BoxGeometry(0.5, plateH, plateT + 0.1);
        const seam = new THREE.Mesh(seamGeo, seamMat);
        this.jointGroup.add(seam);

        // Build Animated Torch for Plate
        this.buildTorchModelPlate(plateT / 2 + 1.2);

        // STRICT STANDARD POSITIONS FOR PLATE
        if (pos === '1G' || pos.includes('1G')) {
            // 1G Flat: Horizontal on table
            this.jointGroup.rotation.set(-Math.PI / 2, 0, 0);
        } else if (pos === '2G' || pos.includes('2G')) {
            // 2G: Vertical wall, horizontal weld
            this.jointGroup.rotation.set(0, 0, Math.PI / 2);
        } else if (pos === '3G' || pos.includes('3G')) {
            // 3G: Vertical wall, vertical weld
            this.jointGroup.rotation.set(0, 0, 0);
        } else if (pos === '4G' || pos.includes('4G')) {
            // 4G Overhead: Overhead position on ceiling
            this.jointGroup.rotation.set(Math.PI / 2, 0, 0);
        }
    }

    createWeldNeckFlange(branchRadius, flangeMat, boltMat) {
        const flangeGroup = new THREE.Group();
        const hubLen = 0.65;
        const flangeT = 0.48;
        const rfT = 0.12;
        const flangeOuterR = branchRadius * 1.74;
        const rfR = branchRadius * 1.32;

        // 1. Tapered Hub (Konik Göbek)
        const hubGeo = new THREE.CylinderGeometry(branchRadius * 1.24, branchRadius, hubLen, 24, 1, true);
        const hub = new THREE.Mesh(hubGeo, flangeMat);
        hub.rotation.z = -Math.PI / 2;
        hub.position.x = hubLen / 2;
        flangeGroup.add(hub);

        // 2. Heavy Forged Flange Disc (Flanş Diski)
        const discGeo = new THREE.CylinderGeometry(flangeOuterR, flangeOuterR, flangeT, 32);
        const disc = new THREE.Mesh(discGeo, flangeMat);
        disc.rotation.z = -Math.PI / 2;
        disc.position.x = hubLen + flangeT / 2;
        flangeGroup.add(disc);

        // 3. Raised Face Gasket Surface (RF Sızdırmazlık Yüzeyi)
        const rfGeo = new THREE.CylinderGeometry(rfR, rfR, rfT, 32);
        const rfMat = new THREE.MeshStandardMaterial({
            color: 0x94a3b8,
            metalness: 0.95,
            roughness: 0.18
        });
        const rf = new THREE.Mesh(rfGeo, rfMat);
        rf.rotation.z = -Math.PI / 2;
        rf.position.x = hubLen + flangeT + rfT / 2;
        flangeGroup.add(rf);

        // 4. Center Hollow Tapping Bore (Delgi Boğazı)
        const boreGeo = new THREE.CylinderGeometry(branchRadius * 0.78, branchRadius * 0.78, hubLen + flangeT + rfT + 0.08, 24);
        const boreMat = new THREE.MeshStandardMaterial({ color: 0x020617, roughness: 0.95 });
        const bore = new THREE.Mesh(boreGeo, boreMat);
        bore.rotation.z = -Math.PI / 2;
        bore.position.x = (hubLen + flangeT + rfT) / 2;
        flangeGroup.add(bore);

        // 5. 8 Bolt Holes around Bolt Circle Diameter (PCD)
        const bcd = (branchRadius * 1.18 + flangeOuterR) / 2;
        const boltGeo = new THREE.CylinderGeometry(0.12, 0.12, flangeT + 0.06, 12);
        for (let i = 0; i < 8; i++) {
            const phi = (i / 8) * Math.PI * 2;
            const by = Math.cos(phi) * bcd;
            const bz = Math.sin(phi) * bcd;
            const hole = new THREE.Mesh(boltGeo, boltMat);
            hole.rotation.z = -Math.PI / 2;
            hole.position.set(hubLen + flangeT / 2, by, bz);
            flangeGroup.add(hole);
        }

        return flangeGroup;
    }

    buildHotTapSplitTee(diameterMm, thicknessMm, position, progression, hotTapView) {
        this.pipeRadius = Math.min(Math.max((diameterMm / 219.1) * 3.5, 2.2), 5.5);
        const radius = this.pipeRadius;
        const sleeveThickness = 0.55;
        const sleeveRadius = radius + sleeveThickness;
        const branchRadius = radius * this.hotTapBranchRatio(0.52);
        const branchDiameter = branchRadius * 2;
        // Kural: header'ı saran kovan (gövde) uzunluğu = 3× branşman çapı
        // (branşman çapı + her iki yanda 1×D), branşman boyun yüksekliği ≥ 1×D.
        const sleeveLength = Math.max(8.4, branchDiameter * 3.0);
        const branchHeight = Math.max(2.5, branchDiameter * 1.0);
        // Ana boru, fitting gövdesini her iki yanda en az 0.5× header çapı (=radius) taşar
        const length = sleeveLength + 2 * radius;
        const isFilletActive = (hotTapView === 'fillet');

        // Steel Materials
        const pipeMat = new THREE.MeshStandardMaterial({
            color: 0x64748b,
            metalness: 0.70,
            roughness: 0.32,
            side: THREE.DoubleSide
        });

        const sleeveMat = new THREE.MeshStandardMaterial({
            // Fitting çeliği: dikiş mavisiyle karışmaması için gri-mavi ton
            color: 0x4a6582,
            metalness: 0.75,
            roughness: 0.30,
            side: THREE.DoubleSide
        });

        const flangeMat = new THREE.MeshStandardMaterial({
            color: 0x94a3b8,
            metalness: 0.88,
            roughness: 0.20
        });

        const boltMat = new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.85 });

        // Weld Materials
        const activeWeldMat = new THREE.MeshStandardMaterial({
            color: 0x0284c7,
            metalness: 0.9,
            roughness: 0.2,
            emissive: 0x0ea5e9,
            emissiveIntensity: 0.85
        });

        const inactiveWeldMat = new THREE.MeshStandardMaterial({
            color: 0x334155,
            metalness: 0.85,
            roughness: 0.38,
            emissive: 0x0f172a,
            emissiveIntensity: 0.1
        });

        const activeTemperMat = new THREE.MeshStandardMaterial({
            color: 0xf59e0b,
            metalness: 0.9,
            roughness: 0.2,
            emissive: 0xd97706,
            emissiveIntensity: 0.9
        });

        const inactiveTemperMat = new THREE.MeshStandardMaterial({
            color: 0x92400e,
            metalness: 0.8,
            roughness: 0.4,
            emissive: 0x451a03,
            emissiveIntensity: 0.15
        });

        const activeBackingMat = new THREE.MeshStandardMaterial({
            color: 0x10b981,
            metalness: 0.9,
            roughness: 0.2,
            emissive: 0x059669,
            emissiveIntensity: 0.75
        });

        const inactiveBackingMat = new THREE.MeshStandardMaterial({
            color: 0x064e3b,
            metalness: 0.8,
            roughness: 0.4,
            emissive: 0x022c22,
            emissiveIntensity: 0.2
        });

        // 1. Carrier Pipe (Ana Taşıyıcı Canlı Boru)
        const pipeGeo = new THREE.CylinderGeometry(radius, radius, length, 48, 1, true);
        const pipe = new THREE.Mesh(pipeGeo, pipeMat);
        this.jointGroup.add(pipe);

        // Pipe Chamfer End Rings
        const endRingGeo = new THREE.TorusGeometry(radius, 0.09, 8, 36);
        const endRing1 = new THREE.Mesh(endRingGeo, pipeMat);
        endRing1.position.y = length / 2;
        endRing1.rotation.x = Math.PI / 2;
        this.jointGroup.add(endRing1);
        const endRing2 = endRing1.clone();
        endRing2.position.y = -length / 2;
        this.jointGroup.add(endRing2);

        // 2. Full-Encirclement Split Sleeve (Üst ve Alt Kovan Yarımları)
        const gapRad = 0.08; // gap for longitudinal butt weld
        // Upper Half Shell (Centered around +X, 12:00 o'clock)
        const upperSleeveGeo = new THREE.CylinderGeometry(sleeveRadius, sleeveRadius, sleeveLength, 36, 1, true, gapRad, Math.PI - 2 * gapRad);
        const upperSleeve = new THREE.Mesh(upperSleeveGeo, sleeveMat);
        this.jointGroup.add(upperSleeve);

        // Lower Half Shell (Centered around -X, 06:00 o'clock)
        const lowerSleeveGeo = new THREE.CylinderGeometry(sleeveRadius, sleeveRadius, sleeveLength, 36, 1, true, Math.PI + gapRad, Math.PI - 2 * gapRad);
        const lowerSleeve = new THREE.Mesh(lowerSleeveGeo, sleeveMat);
        this.jointGroup.add(lowerSleeve);

        // 3. Branch Neck (Tapping Nozzle) on Upper Shell — kovan dış yüzeyine
        // saddle-cut oturacak şekilde (taban kovan eğrisini takip eder)
        const branchGeo = this.createSaddleBranchTube(sleeveRadius, branchRadius, sleeveRadius + branchHeight, 48);
        const branch = new THREE.Mesh(branchGeo, sleeveMat);
        this.jointGroup.add(branch);

        // Forged Junction Collar at base of branch
        const collarGeo = new THREE.TorusGeometry(branchRadius + 0.14, 0.22, 16, 36);
        const collar = new THREE.Mesh(collarGeo, sleeveMat);
        collar.position.set(sleeveRadius + 0.12, 0, 0);
        collar.rotation.y = Math.PI / 2;
        this.jointGroup.add(collar);

        // 4. Weld Neck Flange (WNRF) at top of branch
        const flange = this.createWeldNeckFlange(branchRadius, flangeMat, boltMat);
        flange.position.set(sleeveRadius + branchHeight, 0, 0);
        this.jointGroup.add(flange);

        // 5. Longitudinal Backing Strips (Altlık Lamaları) at Z = ±(radius + 0.14)
        const backingGeo = new THREE.BoxGeometry(0.16, sleeveLength - 0.25, 0.85);
        const backing1 = new THREE.Mesh(backingGeo, isFilletActive ? inactiveBackingMat : activeBackingMat);
        backing1.position.set(0, 0, radius + 0.14);
        this.jointGroup.add(backing1);

        const backing2 = new THREE.Mesh(backingGeo, isFilletActive ? inactiveBackingMat : activeBackingMat);
        backing2.position.set(0, 0, -(radius + 0.14));
        this.jointGroup.add(backing2);

        // 6. Longitudinal Seams (Boyuna Alın Dikişleri) at Z = ±sleeveRadius
        const longSeamGeo = new THREE.BoxGeometry(0.38, sleeveLength, 0.58);
        const longSeam1 = new THREE.Mesh(longSeamGeo, isFilletActive ? inactiveWeldMat : activeWeldMat);
        longSeam1.position.set(0, 0, sleeveRadius);
        this.jointGroup.add(longSeam1);

        const longSeam2 = new THREE.Mesh(longSeamGeo, isFilletActive ? inactiveWeldMat : activeWeldMat);
        longSeam2.position.set(0, 0, -sleeveRadius);
        this.jointGroup.add(longSeam2);

        // 7. Circumferential Fillet Welds (Çevresel Köşe Dikişleri) at Y = ±sleeveLength / 2
        const filletY = sleeveLength / 2;
        const filletGeo = new THREE.TorusGeometry(radius + 0.30, 0.38, 16, 48);
        const fillet1 = new THREE.Mesh(filletGeo, isFilletActive ? activeWeldMat : inactiveWeldMat);
        fillet1.position.y = filletY;
        fillet1.rotation.x = Math.PI / 2;
        this.jointGroup.add(fillet1);

        const fillet2 = new THREE.Mesh(filletGeo, isFilletActive ? activeWeldMat : inactiveWeldMat);
        fillet2.position.y = -filletY;
        fillet2.rotation.x = Math.PI / 2;
        this.jointGroup.add(fillet2);

        // 8. Temper Beads on Carrier Pipe Toe
        const tbGeo = new THREE.TorusGeometry(radius + 0.12, 0.20, 16, 48);
        const temper1 = new THREE.Mesh(tbGeo, isFilletActive ? activeTemperMat : inactiveTemperMat);
        temper1.position.y = filletY + 0.42;
        temper1.rotation.x = Math.PI / 2;
        this.jointGroup.add(temper1);

        const temper2 = new THREE.Mesh(tbGeo.clone(), isFilletActive ? activeTemperMat : inactiveTemperMat);
        temper2.position.y = -filletY - 0.42;
        temper2.rotation.x = Math.PI / 2;
        this.jointGroup.add(temper2);

        // 9. Initial Torch Model Placement
        if (isFilletActive) {
            // Torç, çevresel köşe kaynağı halkasının üzerinde (radyal = radius+0.30, Y = +kovan ucu)
            this.buildTorchModel(radius + 0.30, sleeveLength / 2, 0);
        } else {
            this.buildTorchModel(0, 0, sleeveRadius + 1.25);
        }

        this.applyStandardPositionRotation(position);
    }

    // İndeksli geometrileri tek mesh'te birleştir (position + normal; uv atılır)
    mergeGeometries(geos) {
        let vTotal = 0, iTotal = 0;
        const parts = [];
        geos.forEach(g => {
            const gg = g.index ? g : g;
            const pos = gg.getAttribute('position');
            const nor = gg.getAttribute('normal');
            if (!pos || !nor) return;
            parts.push({ pos, nor, idx: gg.index });
            vTotal += pos.count;
            iTotal += gg.index ? gg.index.count : pos.count;
        });
        const posArr = new Float32Array(vTotal * 3);
        const norArr = new Float32Array(vTotal * 3);
        const idxArr = new (vTotal > 65535 ? Uint32Array : Uint16Array)(iTotal);
        let vo = 0, io = 0;
        parts.forEach(p => {
            posArr.set(p.pos.array, vo * 3);
            norArr.set(p.nor.array, vo * 3);
            if (p.idx) {
                const ia = p.idx.array;
                for (let k = 0; k < ia.length; k++) idxArr[io + k] = ia[k] + vo;
                io += ia.length;
            } else {
                for (let k = 0; k < p.pos.count; k++) idxArr[io + k] = vo + k;
                io += p.pos.count;
            }
            vo += p.pos.count;
        });
        const out = new THREE.BufferGeometry();
        out.setAttribute('position', new THREE.BufferAttribute(posArr, 3));
        out.setAttribute('normal', new THREE.BufferAttribute(norArr, 3));
        out.setIndex(new THREE.BufferAttribute(idxArr, 1));
        return out;
    }

    // Ped dış yarıçapı (rOut): builder ve torç animasyonu aynı kuralı kullanır.
    // Semer + geçerli branşman duvar/OD bilgisi varsa ID tabanlı, yoksa oran tabanlı.
    padOuterRadius(isSaddle) {
        const radius = this.pipeRadius;
        const branchRadius = radius * this.hotTapBranchRatio(0.50);
        const bWallCfg = parseFloat(this.currentConfig.branchWallMm);
        const bOdCfg = parseFloat(this.currentConfig.branchDiameterMm);
        const idScene = (!isNaN(bWallCfg) && bWallCfg > 0 && !isNaN(bOdCfg) && bOdCfg > 2 * bWallCfg)
            ? 2 * branchRadius * (1 - 2 * bWallCfg / bOdCfg)
            : null;
        return (isSaddle && idScene !== null)
            ? (branchRadius + idScene) / 1.3
            : branchRadius * (isSaddle ? 2.3 : 1.95);
    }

    createCurvedPadGeometry(pipeRadius, padThickness, rIn, rOut, isSaddle = false) {
        const geo = new THREE.BufferGeometry();
        const radialSegs = isSaddle ? 32 : 8;
        const angularSegs = 64;
        const vertices = [];
        const indices = [];

        for (let i = 0; i <= radialSegs; i++) {
            const u = i / radialSegs;
            const r = rIn + u * (rOut - rIn);
            for (let j = 0; j <= angularSegs; j++) {
                const phi = (j / angularSegs) * Math.PI * 2;
                const yOffset = isSaddle ? 1.3 : 1.0;
                const y = r * Math.cos(phi) * yOffset;
                const s = r * Math.sin(phi);
                const theta = s / pipeRadius;

                // Bottom vertex (on pipe surface)
                const xBot = pipeRadius * Math.cos(theta);
                const zBot = pipeRadius * Math.sin(theta);
                vertices.push(xBot, y, zBot);

                // Top vertex (on pad outer surface)
                const xTop = (pipeRadius + padThickness) * Math.cos(theta);
                const zTop = (pipeRadius + padThickness) * Math.sin(theta);
                vertices.push(xTop, y, zTop);
            }
        }

        const rowStride = (angularSegs + 1) * 2;
        for (let i = 0; i < radialSegs; i++) {
            for (let j = 0; j < angularSegs; j++) {
                const botV00 = i * rowStride + j * 2;
                const topV00 = botV00 + 1;
                const botV01 = botV00 + 2;
                const topV01 = botV01 + 1;
                const botV10 = (i + 1) * rowStride + j * 2;
                const topV10 = botV10 + 1;
                const botV11 = botV10 + 2;
                const topV11 = botV11 + 1;

                // Top surface (CCW)
                indices.push(topV00, topV01, topV10);
                indices.push(topV01, topV11, topV10);

                // Bottom surface
                indices.push(botV00, botV10, botV01);
                indices.push(botV01, botV10, botV11);
            }
        }

        // Outer rim (i = radialSegs)
        for (let j = 0; j < angularSegs; j++) {
            const bot0 = radialSegs * rowStride + j * 2;
            const top0 = bot0 + 1;
            const bot1 = bot0 + 2;
            const top1 = bot1 + 1;
            indices.push(bot0, top0, bot1);
            indices.push(top0, top1, bot1);
        }

        // Inner rim (i = 0)
        for (let j = 0; j < angularSegs; j++) {
            const bot0 = j * 2;
            const top0 = bot0 + 1;
            const bot1 = bot0 + 2;
            const top1 = bot1 + 1;
            indices.push(bot0, bot1, top0);
            indices.push(top0, bot1, top1);
        }

        geo.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
        geo.setIndex(indices);
        geo.computeVertexNormals();
        return geo;
    }

    makeSeqSprite(label, bg) {
        // Fig B.8 kaynak sıra rozeti: kameraya dönük dairesel numara (①②③)
        const c = document.createElement("canvas");
        c.width = 96; c.height = 96;
        const g = c.getContext("2d");
        g.beginPath(); g.arc(48, 48, 42, 0, Math.PI * 2);
        g.fillStyle = bg; g.fill();
        g.lineWidth = 5; g.strokeStyle = "#f8fafc"; g.stroke();
        g.fillStyle = "#ffffff"; g.font = "bold 52px sans-serif";
        g.textAlign = "center"; g.textBaseline = "middle";
        g.fillText(label, 48, 51);
        const tex = new THREE.CanvasTexture(c);
        const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false, transparent: true }));
        sp.scale.set(0.85, 0.85, 1);
        sp.renderOrder = 10;
        return sp;
    }

    // İki dik silindirin kesişim eğrisi (eyer eğrisi): dal +X, ana boru Y ekseninde.
    // R = header yarıçapı, r = branşman OD yarıçapı. lift = yüzeyden kabarıklık.
    branchSaddlePoint(R, r, phi, lift = 0.05) {
        const y = r * Math.cos(phi);
        const z = r * Math.sin(phi);
        const x = Math.sqrt(Math.max(R * R - z * z, 0)) + lift;
        return new THREE.Vector3(x, y, z);
    }

    branchSaddleCurve(R, r, lift = 0.05, segs = 64) {
        const pts = [];
        for (let j = 0; j < segs; j++) {
            pts.push(this.branchSaddlePoint(R, r, (j / segs) * Math.PI * 2, lift));
        }
        return new THREE.CatmullRomCurve3(pts, true);
    }

    // Header dış yüzey normali (Y ekseninden radyal)
    headerSurfaceNormal(p) {
        const n = new THREE.Vector3(p.x, 0, p.z);
        if (n.lengthSq() < 1e-6) n.set(1, 0, 0);
        return n.normalize();
    }

    // Eyer eğrisi geçerli mi (branşman header'dan taşmamalı)
    saddleCurveValid(R, r) {
        return r > 0 && r < R * 0.98;
    }

    // Saddle-cut branşman borusu: taban halkası ana gövde (R) yüzeyinin eğrisini
    // takip eder (x = sqrt(R² − z²)), üst halka düz (x = topX). Böylece branşman
    // ağızı, üzerine kaynaklandığı borunun/kova dış yüzeyine oturur.
    createSaddleBranchTube(R, r, topX, segs = 48) {
        const geo = new THREE.BufferGeometry();
        const verts = [];
        const idx = [];
        for (let j = 0; j <= segs; j++) {
            const phi = (j / segs) * Math.PI * 2;
            const y = r * Math.cos(phi);
            const z = r * Math.sin(phi);
            const xBase = Math.sqrt(Math.max(R * R - z * z, 0.0001));
            verts.push(xBase, y, z);   // taban (gövde yüzeyinde)
            verts.push(topX, y, z);    // üst (düz kesim)
        }
        for (let j = 0; j < segs; j++) {
            const a = j * 2, b = a + 1, c = a + 2, d = a + 3;
            idx.push(a, c, b);
            idx.push(b, c, d);
        }
        geo.setAttribute('position', new THREE.Float32BufferAttribute(verts, 3));
        geo.setIndex(idx);
        geo.computeVertexNormals();
        return geo;
    }

    createCurvedWeldRing(pipeRadius, rWeld, tubeRadius, isSaddle = false) {
        const points = [];
        const segs = 64;
        for (let j = 0; j <= segs; j++) {
            const phi = (j / segs) * Math.PI * 2;
            const yOffset = isSaddle ? 1.3 : 1.0;
            const y = rWeld * Math.cos(phi) * yOffset;
            const s = rWeld * Math.sin(phi);
            const theta = s / pipeRadius;
            const x = (pipeRadius + 0.12) * Math.cos(theta);
            const z = (pipeRadius + 0.12) * Math.sin(theta);
            points.push(new THREE.Vector3(x, y, z));
        }
        const curve = new THREE.CatmullRomCurve3(points, true);
        return new THREE.TubeGeometry(curve, 64, tubeRadius, 12, true);
    }

    buildHotTapReinforcementPad(diameterMm, thicknessMm, position, progression, hotTapView, hotTapFitting = 'reinforcement_pad') {
        this.pipeRadius = Math.min(Math.max((diameterMm / 219.1) * 3.5, 2.2), 5.5);
        const radius = this.pipeRadius;
        const isSaddle = (hotTapFitting === 'saddle');

        const tfVal = this.currentConfig.fittingThicknessMm || 9.5;
        const tfScale = Math.max(0.4, Math.min(2.2, tfVal / 9.5));
        const padThickness = 0.52 * tfScale;

        const branchRadius = radius * this.hotTapBranchRatio(0.50);
        const branchHeight = 3.6;
        // Pad iç kenarı branşman dış çeperini küçük kaynak boşluğuyla takip eder
        const weldGap = 0.04;
        const rIn = branchRadius + weldGap;
        // Semer eksenel yarı-boy = r_OD + ID (2D kesitle birebir); ID sahne-orantılı
        const rOut = this.padOuterRadius(isSaddle);
        // Boru boru boyu semerden kısa kalamaz: eksenel yarı-uzanım + sabit pay
        const saddleHalfMax = (rOut + 0.36 + 0.16 + 0.28) * (isSaddle ? 1.3 : 1.0);
        const length = Math.max(15.0, 2 * (saddleHalfMax + 2.0));
        const isFilletActive = (hotTapView === 'fillet');
        // 3D kuralı: branch groove görünümünde fitting gizlenir, yalnızca oluk dikişi gösterilir
        const showFitting = (hotTapView !== 'branch');
        const isBranchActive = (hotTapView === 'branch');

        // Steel Materials
        const pipeMat = new THREE.MeshStandardMaterial({
            color: 0x64748b,
            metalness: 0.70,
            roughness: 0.32,
            side: THREE.DoubleSide
        });

        const padMat = new THREE.MeshStandardMaterial({
            // Fitting çeliği: dikiş mavisiyle karışmaması için gri-mavi ton
            color: 0x4a6582,
            metalness: 0.75,
            roughness: 0.30,
            side: THREE.DoubleSide
        });

        const branchMat = new THREE.MeshStandardMaterial({
            color: 0x475569,
            metalness: 0.85,
            roughness: 0.28,
            side: THREE.DoubleSide
        });

        const flangeMat = new THREE.MeshStandardMaterial({
            color: 0x94a3b8,
            metalness: 0.88,
            roughness: 0.20
        });

        const boltMat = new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.85 });

        // Weld Materials
        const activeWeldMat = new THREE.MeshStandardMaterial({
            color: 0x0284c7,
            metalness: 0.9,
            roughness: 0.2,
            emissive: 0x0ea5e9,
            emissiveIntensity: 0.85
        });

        const inactiveWeldMat = new THREE.MeshStandardMaterial({
            color: 0x334155,
            metalness: 0.85,
            roughness: 0.38,
            emissive: 0x0f172a,
            emissiveIntensity: 0.1
        });

        const activeTemperMat = new THREE.MeshStandardMaterial({
            color: 0xf59e0b,
            metalness: 0.9,
            roughness: 0.2,
            emissive: 0xd97706,
            emissiveIntensity: 0.9
        });

        const inactiveTemperMat = new THREE.MeshStandardMaterial({
            color: 0x92400e,
            metalness: 0.8,
            roughness: 0.4,
            emissive: 0x451a03,
            emissiveIntensity: 0.15
        });

        // 1. Carrier Pipe (Ana Taşıyıcı Boru)
        const pipeGeo = new THREE.CylinderGeometry(radius, radius, length, 48, 1, true);
        const pipe = new THREE.Mesh(pipeGeo, pipeMat);
        this.jointGroup.add(pipe);

        // Pipe Chamfer Ends
        const endRingGeo = new THREE.TorusGeometry(radius, 0.09, 8, 36);
        const endRing1 = new THREE.Mesh(endRingGeo, pipeMat);
        endRing1.position.y = length / 2;
        endRing1.rotation.x = Math.PI / 2;
        this.jointGroup.add(endRing1);
        const endRing2 = endRing1.clone();
        endRing2.position.y = -length / 2;
        this.jointGroup.add(endRing2);

        // 2. Direct Stub-On Branch Nozzle — ana boru (header) üst yüzeyini takip
        // eden saddle-cut ağız ile (taban x = sqrt(R² − z²))
        const branchGeo = this.createSaddleBranchTube(radius, branchRadius, radius + branchHeight, 48);
        const branch = new THREE.Mesh(branchGeo, branchMat);
        this.jointGroup.add(branch);

        // 3. Weld Neck Flange (WNRF) at top of branch
        const flange = this.createWeldNeckFlange(branchRadius, flangeMat, boltMat);
        flange.position.set(radius + branchHeight, 0, 0);
        this.jointGroup.add(flange);

        // 4. Yekpare semer gövdesi: etek + yaka + harman tek geometride birleşir
        const saddleBodyParts = [this.createCurvedPadGeometry(radius, padThickness, rIn, rOut, isSaddle)];

        // 4b. Branch Groove Weld (branşman duvarı dibi — fittingsiz görünümde tek aktif dikiş)
        // Fig B.8 sıra ①: branşman oluk kaynağı (önce) — eyer eğrisi (iki boru kesişimi)
        const grooveValid = this.saddleCurveValid(radius, branchRadius);
        const grooveGeo = grooveValid
            ? new THREE.TubeGeometry(this.branchSaddleCurve(radius, branchRadius, 0.05), 64, 0.26, 14, true)
            : new THREE.TorusGeometry(branchRadius + 0.05, 0.26, 14, 40);
        const grooveWeld = new THREE.Mesh(grooveGeo, activeWeldMat);
        if (!grooveValid) {
            grooveWeld.position.set(radius + 0.05, 0, 0);
            grooveWeld.rotation.y = Math.PI / 2;
        }
        grooveWeld.visible = (isBranchActive || showFitting);
        // Eyer eğrisi yörünge kılavuzu (torçun izlediği yol)
        if (grooveValid && isBranchActive) {
            const guideGeo = new THREE.BufferGeometry().setFromPoints(
                this.branchSaddleCurve(radius, branchRadius, 0.9).getPoints(96));
            const guideLine = new THREE.Line(guideGeo, new THREE.LineBasicMaterial({
                color: 0x22d3ee, transparent: true, opacity: 0.55 }));
            this.jointGroup.add(guideLine);
        }
        if (isSaddle) grooveWeld.name = "weldSeq1";
        this.jointGroup.add(grooveWeld);
        // Rozet ① yalnızca oluk görünümünde (fillet/iç köşede oluk gizliyken rozet çıkmaz)
        if (isSaddle && isBranchActive) {
            const s1 = this.makeSeqSprite("1", "#065f46");
            // Oluk eyer-eğrisi üzerinde: eğri noktası + yüzey normali ofseti
            const p1 = this.branchSaddlePoint(radius, branchRadius, -2.0, 0.05);
            p1.addScaledVector(this.headerSurfaceNormal(p1), 0.55);
            s1.position.copy(p1);
            this.jointGroup.add(s1);
        }

        // 4c. Saddle skirt edge toes (Fig I-1.1-2(a): şekillendirilmiş etek kenarları)
        if (isSaddle && showFitting) {
            const skirtToeMat = new THREE.MeshStandardMaterial({ color: 0x0369a1, metalness: 0.7, roughness: 0.3, side: THREE.DoubleSide });
            const skirtToeGeo = this.createCurvedWeldRing(radius, rOut, 0.13, true);
            const skirtToe = new THREE.Mesh(skirtToeGeo, skirtToeMat);
            this.jointGroup.add(skirtToe);
        }

        // 4d. Saddle skirt collar up the branch (API 1104 Fig B.8 Reinforcing Saddle:
        // semer eteği branşman borusu üzerine uzanır; yaka + harman gövdeye kaynar)
        let skirtH = 0, collarR = 0;
        if (isSaddle) {
            skirtH = branchRadius * 1.35;
            collarR = branchRadius + 0.24;
            const collarGeo = new THREE.CylinderGeometry(collarR, collarR * 1.04, skirtH, 32, 1, true);
            const cm = new THREE.Matrix4().makeRotationZ(-Math.PI / 2);
            cm.setPosition(radius + skirtH / 2 - 0.12, 0, 0);
            collarGeo.applyMatrix4(cm);
            saddleBodyParts.push(collarGeo);
            // Harman: yaka tabanını eteğe bağlayan konik geçiş (görünür ek yeri kalmaz)
            const flareGeo = new THREE.CylinderGeometry(collarR + 0.02, collarR + 0.32, 0.6, 32, 1, true);
            const fm = new THREE.Matrix4().makeRotationZ(-Math.PI / 2);
            fm.setPosition(radius + 0.25, 0, 0);
            flareGeo.applyMatrix4(fm);
            saddleBodyParts.push(flareGeo);
        }
        if (showFitting) {
            const bodyMesh = new THREE.Mesh(this.mergeGeometries(saddleBodyParts), padMat);
            if (isSaddle) bodyMesh.name = "saddleSkirtCollar";
            this.jointGroup.add(bodyMesh);
        }
        if (isSaddle && showFitting) {
            const skirtTopGeo = new THREE.TorusGeometry(collarR, 0.14, 12, 36);
            const skirtTop = new THREE.Mesh(skirtTopGeo, isFilletActive ? inactiveWeldMat : activeWeldMat);
            skirtTop.position.set(radius + skirtH - 0.12, 0, 0);
            skirtTop.rotation.y = Math.PI / 2;
            skirtTop.name = "saddleSkirtTopWeld";
            // Fig B.8 sıra ③: etek üstü–branşman köşe kaynağı (en son)
            skirtTop.userData.seq = "weldSeq3";
            this.jointGroup.add(skirtTop);
            // Rozet ③ yaka üst halkası üzerinde (halka noktası + radyal ofset)
            const s3a = -0.6;
            const s3 = this.makeSeqSprite("3", "#b45309");
            s3.position.set(radius + skirtH - 0.12,
                (collarR + 0.5) * Math.cos(s3a), (collarR + 0.5) * Math.sin(s3a));
            this.jointGroup.add(s3);
        }

        // 5. Tell-Tale Weep Hole (1/4" NPT Havalık / Kaçak Kontrol Deliği)
        const weepBossGeo = new THREE.CylinderGeometry(0.20, 0.20, 0.30, 16);
        const weepMat = new THREE.MeshStandardMaterial({ color: 0xd97706, metalness: 0.9, roughness: 0.25 });
        const weepBoss = new THREE.Mesh(weepBossGeo, weepMat);
        const weepPhi = Math.PI / 4;
        const weepR = (rIn + rOut) * 0.52;
        const weepY = weepR * Math.cos(weepPhi) * (isSaddle ? 1.3 : 1.0);
        const weepS = weepR * Math.sin(weepPhi);
        const weepTheta = weepS / radius;
        const weepX = (radius + padThickness + 0.10) * Math.cos(weepTheta);
        const weepZ = (radius + padThickness + 0.10) * Math.sin(weepTheta);
        weepBoss.position.set(weepX, weepY, weepZ);
        weepBoss.rotation.y = -weepTheta + Math.PI / 2;
        weepBoss.rotation.z = Math.PI / 2;
        if (showFitting) this.jointGroup.add(weepBoss);

        const boreGeo = new THREE.CylinderGeometry(0.08, 0.08, 0.34, 12);
        const boreMat = new THREE.MeshStandardMaterial({ color: 0x020617, roughness: 0.95 });
        const bore = new THREE.Mesh(boreGeo, boreMat);
        bore.position.copy(weepBoss.position);
        bore.rotation.copy(weepBoss.rotation);
        if (showFitting) this.jointGroup.add(bore);

        // 6. Outer Circular Perimeter Fillet Weld (Tam Dairesel / Saddle Çevre Köşe Kaynağı)
        // Fig B.8 sıra ②: semer dış çevre köşe kaynağı
        const outerFilletGeo = this.createCurvedWeldRing(radius, rOut, 0.28, isSaddle);
        const outerFillet = new THREE.Mesh(outerFilletGeo, isFilletActive ? activeWeldMat : inactiveWeldMat);
        if (isSaddle) outerFillet.name = "weldSeq2";
        if (showFitting) this.jointGroup.add(outerFillet);
        if (isSaddle && showFitting) {
            // Rozet ② dış halka eğrisi üzerinde (halka merkez noktası + normal ofset)
            const phi2 = -Math.PI / 3;
            const y2 = rOut * Math.cos(phi2) * 1.3;
            const s2 = rOut * Math.sin(phi2);
            const th2 = s2 / radius;
            const r2x = (radius + 0.12) * Math.cos(th2);
            const r2z = (radius + 0.12) * Math.sin(th2);
            const n2l = Math.max(0.001, Math.hypot(r2x, r2z));
            const s2s = this.makeSeqSprite("2", "#0284c7");
            s2s.position.set(r2x + (r2x / n2l) * 0.45, y2, r2z + (r2z / n2l) * 0.45);
            this.jointGroup.add(s2s);
        }

        // 7. Outer Circular Temper Bead Pass (Carrier Pipe Toe Üzerinde Dairesel Tavlama Pasosu)
        const temperGeo = this.createCurvedWeldRing(radius, rOut + 0.36, 0.16, isSaddle);
        const temper = new THREE.Mesh(temperGeo, isFilletActive ? activeTemperMat : inactiveTemperMat);
        if (showFitting) this.jointGroup.add(temper);

        // 8. Inner Fillet Weld (Branşman Nozul - Ped İç Kenarı İç Köşe Kaynağı)
        // Branşman groove kaynağına PARALEL: ped üst yüzeyi (R+padThickness) ile
        // branşman OD'sinin kesişim eyer eğrisini izler; her noktada hem pede hem
        // branşmana temas eder.
        const padTopR = radius + padThickness;
        const innerValid = this.saddleCurveValid(padTopR, branchRadius);
        const innerFilletGeo = innerValid
            ? new THREE.TubeGeometry(this.branchSaddleCurve(padTopR, branchRadius, 0.02), 64, 0.22, 12, true)
            : new THREE.TorusGeometry(rIn, 0.22, 14, 36);
        const innerFillet = new THREE.Mesh(innerFilletGeo, isFilletActive ? inactiveWeldMat : activeWeldMat);
        if (!innerValid) {
            innerFillet.position.set(radius + padThickness, 0, 0);
            innerFillet.rotation.y = Math.PI / 2;
        }
        if (showFitting) this.jointGroup.add(innerFillet);

        // 9. Initial Torch Model Placement
        if (isBranchActive) {
            this.buildTorchModel(radius + 0.85, branchRadius + 0.45, 0);
        } else if (isFilletActive) {
            this.buildTorchModel(radius + 1.25, rOut + 0.40, 0);
        } else {
            this.buildTorchModel(radius + padThickness + 0.95, branchRadius + 0.65, 0);
        }

        this.applyStandardPositionRotation(position);
    }

    buildHotTapCylindricalSleeve(diameterMm, thicknessMm, position, progression, hotTapView, hotTapFitting) {
        this.pipeRadius = Math.min(Math.max((diameterMm / 219.1) * 3.5, 2.2), 5.5);
        const radius = this.pipeRadius;
        const length = 15.0;
        const sleeveLength = 8.4;
        const tfVal = this.currentConfig.fittingThicknessMm || 9.5;
        const tfScale = Math.max(0.4, Math.min(2.2, tfVal / 9.5));
        const sleeveThickness = 0.55 * tfScale;
        const sleeveRadius = radius + sleeveThickness;
        const isTypeA = (hotTapFitting === 'reinforcing_sleeve');
        const isTypeAFillet = isTypeA && hotTapView === 'fillet';   // Tip A fillet = branşman köşe W1
        const isFilletActive = (hotTapView === 'fillet') && !isTypeAFillet;
        // Branch groove görünümünde fitting gizlenir; Tip A'da fitting görünür kalır (branşman nozulu).
        const showFitting = (hotTapView !== 'branch') || isTypeA;
        const isBranchActive = (hotTapView === 'branch');
        const isSbFilletActive = (hotTapView === 'sb_fillet') || isTypeAFillet;

        // Steel Materials
        const pipeMat = new THREE.MeshStandardMaterial({ color: 0x64748b, metalness: 0.70, roughness: 0.32, side: THREE.DoubleSide });
        const sleeveMat = new THREE.MeshStandardMaterial({ color: 0x4a6582, metalness: 0.75, roughness: 0.30, side: THREE.DoubleSide });
        const activeWeldMat = new THREE.MeshStandardMaterial({ color: 0x0284c7, metalness: 0.9, roughness: 0.2, emissive: 0x0ea5e9, emissiveIntensity: 0.85 });
        const inactiveWeldMat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.85, roughness: 0.38, emissive: 0x0f172a, emissiveIntensity: 0.1 });
        const activeTemperMat = new THREE.MeshStandardMaterial({ color: 0xf59e0b, metalness: 0.9, roughness: 0.2, emissive: 0xd97706, emissiveIntensity: 0.9 });
        const inactiveTemperMat = new THREE.MeshStandardMaterial({ color: 0x92400e, metalness: 0.8, roughness: 0.4, emissive: 0x451a03, emissiveIntensity: 0.15 });
        const activeBackingMat = new THREE.MeshStandardMaterial({ color: 0x10b981, metalness: 0.9, roughness: 0.2, emissive: 0x059669, emissiveIntensity: 0.75 });
        const inactiveBackingMat = new THREE.MeshStandardMaterial({ color: 0x064e3b, metalness: 0.8, roughness: 0.4, emissive: 0x022c22, emissiveIntensity: 0.2 });

        // 1. Carrier Pipe
        const pipeGeo = new THREE.CylinderGeometry(radius, radius, length, 48, 1, true);
        const pipe = new THREE.Mesh(pipeGeo, pipeMat);
        this.jointGroup.add(pipe);

        // Pipe Ends
        const endRingGeo = new THREE.TorusGeometry(radius, 0.09, 8, 36);
        const endRing1 = new THREE.Mesh(endRingGeo, pipeMat);
        endRing1.position.y = length / 2;
        endRing1.rotation.x = Math.PI / 2;
        this.jointGroup.add(endRing1);
        const endRing2 = endRing1.clone();
        endRing2.position.y = -length / 2;
        this.jointGroup.add(endRing2);

        // 2. Full-Encirclement Split Sleeve (Upper & Lower Shells)
        const gapRad = 0.08;
        const upperSleeveGeo = new THREE.CylinderGeometry(sleeveRadius, sleeveRadius, sleeveLength, 36, 1, true, gapRad, Math.PI - 2 * gapRad);
        const upperSleeve = new THREE.Mesh(upperSleeveGeo, sleeveMat);
        if (showFitting) this.jointGroup.add(upperSleeve);

        const lowerSleeveGeo = new THREE.CylinderGeometry(sleeveRadius, sleeveRadius, sleeveLength, 36, 1, true, Math.PI + gapRad, Math.PI - 2 * gapRad);
        const lowerSleeve = new THREE.Mesh(lowerSleeveGeo, sleeveMat);
        if (showFitting) this.jointGroup.add(lowerSleeve);

        // 3. Longitudinal Backing Strips at Z = ±(radius + 0.14)
        const backingGeo = new THREE.BoxGeometry(0.16, sleeveLength - 0.25, 0.85);
        const backing1 = new THREE.Mesh(backingGeo, isFilletActive ? inactiveBackingMat : activeBackingMat);
        backing1.position.set(0, 0, radius + 0.14);
        if (showFitting) this.jointGroup.add(backing1);

        const backing2 = new THREE.Mesh(backingGeo, isFilletActive ? inactiveBackingMat : activeBackingMat);
        backing2.position.set(0, 0, -(radius + 0.14));
        if (showFitting) this.jointGroup.add(backing2);

        // 4. Longitudinal Seams at Z = ±sleeveRadius
        const longSeamGeo = new THREE.BoxGeometry(0.38, sleeveLength, 0.58);
        const longSeam1 = new THREE.Mesh(longSeamGeo, isFilletActive ? inactiveWeldMat : activeWeldMat);
        longSeam1.position.set(0, 0, sleeveRadius);
        if (showFitting) this.jointGroup.add(longSeam1);

        const longSeam2 = new THREE.Mesh(longSeamGeo, isFilletActive ? inactiveWeldMat : activeWeldMat);
        longSeam2.position.set(0, 0, -sleeveRadius);
        if (showFitting) this.jointGroup.add(longSeam2);

        // 5. Circumferential End Fillet Welds & Temper Beads (ONLY IF TYPE B)
        if (!isTypeA) {
            const filletY = sleeveLength / 2;
            const filletGeo = new THREE.TorusGeometry(radius + 0.30, 0.38, 16, 48);
            const filletMat = isFilletActive ? activeWeldMat : inactiveWeldMat;
            const fillet1 = new THREE.Mesh(filletGeo, filletMat);
            fillet1.position.y = filletY;
            fillet1.rotation.x = Math.PI / 2;
            if (showFitting) this.jointGroup.add(fillet1);

            const fillet2 = new THREE.Mesh(filletGeo, filletMat);
            fillet2.position.y = -filletY;
            fillet2.rotation.x = Math.PI / 2;
            if (showFitting) this.jointGroup.add(fillet2);

            const tbGeo = new THREE.TorusGeometry(radius + 0.12, 0.20, 16, 48);
            const temperMat = isFilletActive ? activeTemperMat : inactiveTemperMat;
            const temper1 = new THREE.Mesh(tbGeo, temperMat);
            temper1.position.y = filletY + 0.42;
            temper1.rotation.x = Math.PI / 2;
            if (showFitting) this.jointGroup.add(temper1);

            const temper2 = new THREE.Mesh(tbGeo.clone(), temperMat);
            temper2.position.y = -filletY - 0.42;
            temper2.rotation.x = Math.PI / 2;
            if (showFitting) this.jointGroup.add(temper2);
        } else {
            // Type A: Beveled open ends ring to clearly show open gap
            const openBevelGeo = new THREE.TorusGeometry(sleeveRadius, 0.10, 8, 36);
            const openBevelMat = new THREE.MeshStandardMaterial({ color: 0xef4444, metalness: 0.5, roughness: 0.5 });
            const ob1 = new THREE.Mesh(openBevelGeo, openBevelMat);
            ob1.position.y = sleeveLength / 2;
            ob1.rotation.x = Math.PI / 2;
            this.jointGroup.add(ob1);
            const ob2 = ob1.clone();
            ob2.position.y = -sleeveLength / 2;
            this.jointGroup.add(ob2);
        }

        // 5b. Branch Nozzle + Groove (branch görünümü: fittingsiz) ve SB Junction Fillet (sb görünümü)
        const brRadius = radius * this.hotTapBranchRatio(0.50);
        if ((isBranchActive || isSbFilletActive) || (showFitting && !isTypeA)) {
            const brHeight = 3.0;
            // Saddle-cut: branşman ağzı header yüzey eğrisine oturur (düz kesim değil).
            const brGeo = this.createSaddleBranchTube(radius, brRadius, radius + brHeight, 48);
            const brMesh = new THREE.Mesh(brGeo, sleeveMat);
            this.jointGroup.add(brMesh);
            // Nozul taban bileziği (collar)
            const colGeo = new THREE.TorusGeometry(brRadius + 0.10, 0.16, 12, 32);
            const colMesh = new THREE.Mesh(colGeo, sleeveMat);
            colMesh.position.set(radius + 0.55, 0, 0);
            colMesh.rotation.y = Math.PI / 2;
            this.jointGroup.add(colMesh);
        }
        if (isBranchActive) {
            const grValid = this.saddleCurveValid(radius, brRadius);
            const grGeo = grValid
                ? new THREE.TubeGeometry(this.branchSaddleCurve(radius, brRadius, 0.05), 64, 0.26, 14, true)
                : new THREE.TorusGeometry(brRadius + 0.05, 0.26, 14, 40);
            const grWeld = new THREE.Mesh(grGeo, activeWeldMat);
            if (!grValid) {
                grWeld.position.set(radius + 0.05, 0, 0);
                grWeld.rotation.y = Math.PI / 2;
            } else {
                const grGuideGeo = new THREE.BufferGeometry().setFromPoints(
                    this.branchSaddleCurve(radius, brRadius, 0.9).getPoints(96));
                this.jointGroup.add(new THREE.Line(grGuideGeo, new THREE.LineBasicMaterial({
                    color: 0x22d3ee, transparent: true, opacity: 0.55 })));
            }
            this.jointGroup.add(grWeld);
        }
        if (isSbFilletActive) {
            const jGeo = new THREE.TorusGeometry(brRadius + 0.30, 0.26, 14, 40);
            const jWeld = new THREE.Mesh(jGeo, activeWeldMat);
            jWeld.position.set(sleeveRadius, 0, 0);
            jWeld.rotation.y = Math.PI / 2;
            this.jointGroup.add(jWeld);
        }

        // Initial Torch Placement
        if (isBranchActive) {
            this.buildTorchModel(radius + 0.85, brRadius + 0.50, 0);
        } else if (isSbFilletActive) {
            this.buildTorchModel(sleeveRadius + 0.90, brRadius + 0.55, 0);
        } else if (isFilletActive && !isTypeA) {
            this.buildTorchModel(radius + 1.2, sleeveLength / 2 + 0.55, 0);
        } else {
            this.buildTorchModel(0, 0, sleeveRadius + 1.25);
        }

        this.applyStandardPositionRotation(position);
    }

    buildTorchModel(initialX = 0, initialY = 0, initialZ = 0) {
        this.torchGroup = new THREE.Group();

        // 1. Gas Lens / Nozzle (Brass / Copper tapered cone)
        const nozzleGeo = new THREE.ConeGeometry(0.38, 1.25, 16);
        const nozzleMat = new THREE.MeshStandardMaterial({
            color: 0xd97706,
            metalness: 0.92,
            roughness: 0.22
        });
        const nozzle = new THREE.Mesh(nozzleGeo, nozzleMat);
        nozzle.rotation.x = Math.PI;
        nozzle.position.y = 0.62;
        this.torchGroup.add(nozzle);

        // 2. Chrome Collar Ring
        const collarGeo = new THREE.CylinderGeometry(0.39, 0.39, 0.22, 16);
        const chromeMat = new THREE.MeshStandardMaterial({ color: 0xcbd5e1, metalness: 0.95, roughness: 0.1 });
        const collar = new THREE.Mesh(collarGeo, chromeMat);
        collar.position.y = 1.1;
        this.torchGroup.add(collar);

        // 3. Ergonomic Torch Handle
        const handleGeo = new THREE.CylinderGeometry(0.24, 0.27, 2.2, 16);
        const handleMat = new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.7 });
        const handle = new THREE.Mesh(handleGeo, handleMat);
        handle.position.y = 2.1;
        this.torchGroup.add(handle);

        // 4. Tungsten / Wire Electrode Tip (Glowing at root)
        const tipGeo = new THREE.CylinderGeometry(0.04, 0.04, 0.35, 8);
        const tipMat = new THREE.MeshStandardMaterial({
            color: 0x38bdf8,
            emissive: 0x0284c7,
            emissiveIntensity: 0.8
        });
        const tip = new THREE.Mesh(tipGeo, tipMat);
        tip.position.y = 0.10;
        this.torchGroup.add(tip);

        // 5. Electric Arc Glow Core (Intense plasma arc)
        const flameGeo = new THREE.SphereGeometry(0.24, 12, 12);
        const flameMat = new THREE.MeshBasicMaterial({ color: 0x67e8f9 });
        this.arcFlame = new THREE.Mesh(flameGeo, flameMat);
        this.arcFlame.position.y = -0.04;
        this.torchGroup.add(this.arcFlame);

        // 6. Arc PointLight for dynamic real-time shadows & specular reflection
        this.arcLight = new THREE.PointLight(0x38bdf8, 2.8, 8.5);
        this.arcLight.position.y = 0;
        this.torchGroup.add(this.arcLight);

        this.torchGroup.position.set(initialX, initialY, initialZ);
        this.jointGroup.add(this.torchGroup);
    }

    buildTorchModelPlate(offsetZ) {
        this.torchGroup = new THREE.Group();

        const nozzleGeo = new THREE.ConeGeometry(0.4, 1.2, 16);
        const nozzleMat = new THREE.MeshStandardMaterial({ color: 0xf59e0b, metalness: 0.9 });
        const nozzle = new THREE.Mesh(nozzleGeo, nozzleMat);
        nozzle.rotation.x = Math.PI;
        nozzle.position.y = 0.6;
        this.torchGroup.add(nozzle);

        const handleGeo = new THREE.CylinderGeometry(0.25, 0.25, 2.2, 16);
        const handleMat = new THREE.MeshStandardMaterial({ color: 0x0f172a });
        const handle = new THREE.Mesh(handleGeo, handleMat);
        handle.position.y = 1.8;
        this.torchGroup.add(handle);

        const flameGeo = new THREE.SphereGeometry(0.25, 12, 12);
        const flameMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8 });
        this.arcFlame = new THREE.Mesh(flameGeo, flameMat);
        this.arcFlame.position.y = 0;
        this.torchGroup.add(this.arcFlame);

        this.arcLight = new THREE.PointLight(0x38bdf8, 2.5, 7.0);
        this.arcLight.position.y = 0;
        this.torchGroup.add(this.arcLight);

        this.torchGroup.position.set(0, 3.0, offsetZ);
        this.jointGroup.add(this.torchGroup);
    }

    updateTorchAnimation() {
        if (!this.torchGroup) return;

        const { productForm, progression, position, manufacturingType, hotTapView, hotTapFitting } = this.currentConfig;
        const isDown = String(progression || "").toLowerCase().includes("down");

        const speed = 0.007;
        if (isDown) {
            this.torchProgress += speed;
            if (this.torchProgress > 1.0) this.torchProgress = 0.0;
        } else {
            this.torchProgress -= speed;
            if (this.torchProgress < 0.0) this.torchProgress = 1.0;
        }

        // Live Electric Arc Flicker Effect (reduced-motion'da sabit)
        const reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        if (this.arcLight) {
            this.arcLight.intensity = reduceMotion ? 2.2 : (2.2 + Math.sin(Date.now() * 0.05) * 0.8 + Math.random() * 0.6);
        }
        if (this.arcFlame) {
            const scale = reduceMotion ? 1.0 : (0.85 + Math.random() * 0.35);
            this.arcFlame.scale.set(scale, scale, scale);
        }

        const isHotTap = (manufacturingType === 'hot_tap');

        if (isHotTap) {
            const fit = hotTapFitting || 'split_tee';
            const isPadOrSaddle = (fit === 'reinforcement_pad' || fit === 'saddle');
            const isTypeA = (fit === 'reinforcing_sleeve');
            const isFillet = (hotTapView === 'fillet') && !isTypeA;

            if (isPadOrSaddle) {
                const isSaddle = (fit === 'saddle');
                const branchRadius = this.pipeRadius * this.hotTapBranchRatio(0.50);
                const rOut = this.padOuterRadius(isSaddle);
                const tfVal = this.currentConfig.fittingThicknessMm || 9.5;
                const tfScale = Math.max(0.4, Math.min(2.2, tfVal / 9.5));
                const padThickness = 0.52 * tfScale;

                if (hotTapView === 'branch') {
                    // Branşman oluk kökü: eyer eğrisi yörünge (iki boru kesişimi) + yüzey normali ofset
                    const phi = this.torchProgress * Math.PI * 2;
                    if (this.saddleCurveValid(this.pipeRadius, branchRadius)) {
                        const P = this.branchSaddlePoint(this.pipeRadius, branchRadius, phi, 0.05);
                        const N = this.headerSurfaceNormal(P).add(new THREE.Vector3(0, Math.cos(phi), Math.sin(phi))).normalize();
                        const T = P.clone().addScaledVector(N, 0.85);
                        this.torchGroup.position.copy(T);
                        const dir = P.clone().sub(T).normalize();
                        this.torchGroup.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), dir);
                    } else {
                        const rOrb = branchRadius + 0.75;
                        const bx = this.pipeRadius + 0.35;
                        const by = rOrb * Math.cos(phi);
                        const bz = rOrb * Math.sin(phi);
                        const targetX = this.pipeRadius;
                        const targetY = branchRadius * Math.cos(phi);
                        const targetZ = branchRadius * Math.sin(phi);
                        this.torchGroup.position.set(bx, by, bz);
                        const dir = new THREE.Vector3(targetX - bx, targetY - by, targetZ - bz).normalize();
                        this.torchGroup.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), dir);
                    }
                } else if (isFillet) {
                    // Dairesel/Saddle Dış Çevre Köşe Kaynağı: 360 Derece Tam Dairesel Yörünge
                    const phi = this.torchProgress * Math.PI * 2;
                    const yOffset = isSaddle ? 1.3 : 1.0;
                    const yWeld = rOut * Math.cos(phi) * yOffset;
                    const sWeld = rOut * Math.sin(phi);
                    const theta = sWeld / this.pipeRadius;

                    // Weld target point on pipe surface
                    const targetX = this.pipeRadius * Math.cos(theta);
                    const targetY = yWeld;
                    const targetZ = this.pipeRadius * Math.sin(theta);

                    // Torch position: backed off radially and slightly angled
                    const torchR = this.pipeRadius + 1.25;
                    const torchX = torchR * Math.cos(theta);
                    const torchY = yWeld + 0.42 * Math.cos(phi);
                    const torchZ = torchR * Math.sin(theta) + 0.42 * Math.sin(phi);

                    this.torchGroup.position.set(torchX, torchY, torchZ);

                    // Aim torch nozzle (-Y local) directly at target
                    const dir = new THREE.Vector3(targetX - torchX, targetY - torchY, targetZ - torchZ).normalize();
                    this.torchGroup.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), dir);
                } else {
                    // İç Nozul Köşe Kaynağı (ped üst yüzeyi ↔ branşman): groova paralel
                    // eyer eğrisini izler; torç her zaman kaynak dikişinin üzerinde
                    const padTopR = this.pipeRadius + padThickness;
                    const phi = this.torchProgress * Math.PI * 2;
                    let P, N;
                    if (this.saddleCurveValid(padTopR, branchRadius)) {
                        P = this.branchSaddlePoint(padTopR, branchRadius, phi, 0.02);
                        N = this.headerSurfaceNormal(P);
                    } else {
                        P = new THREE.Vector3(padTopR, branchRadius * Math.cos(phi), branchRadius * Math.sin(phi));
                        N = new THREE.Vector3(1, 0, 0);
                    }
                    const T = P.clone().addScaledVector(N, 0.60).add(new THREE.Vector3(0.45, 0, 0));
                    this.torchGroup.position.copy(T);
                    const dir = P.clone().sub(T).normalize();
                    this.torchGroup.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), dir);
                }
            } else {
                // Split-Tee, Full Encirclement Sleeve (Tip B) veya Reinforcing Sleeve (Tip A)
                // shortcut: yalnızca split-tee dinamik kovan boyunu kullanır, diğer fittingler sabit kalır
                const isSplitTeeFit = (fit === 'split_tee');
                const dynBranchR = this.pipeRadius * this.hotTapBranchRatio(0.52);
                const sleeveLength = isSplitTeeFit ? Math.max(8.4, dynBranchR * 2 * 3.0) : 8.4;
                const tfVal = this.currentConfig.fittingThicknessMm || 9.5;
                const tfScale = Math.max(0.4, Math.min(2.2, tfVal / 9.5));
                const sleeveThickness = 0.55 * tfScale;
                const sleeveRadius = this.pipeRadius + sleeveThickness;
                const brR = this.pipeRadius * this.hotTapBranchRatio(0.50);

                if (hotTapView === 'branch') {
                    // Branşman oluk kökü: eyer eğrisi yörünge + yüzey normali ofset
                    const phi = this.torchProgress * Math.PI * 2;
                    if (this.saddleCurveValid(this.pipeRadius, brR)) {
                        const P = this.branchSaddlePoint(this.pipeRadius, brR, phi, 0.05);
                        const N = this.headerSurfaceNormal(P).add(new THREE.Vector3(0, Math.cos(phi), Math.sin(phi))).normalize();
                        const T = P.clone().addScaledVector(N, 0.85);
                        this.torchGroup.position.copy(T);
                        const dir = P.clone().sub(T).normalize();
                        this.torchGroup.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), dir);
                    } else {
                        const rOrb = brR + 0.70;
                        const bx = this.pipeRadius + 0.40;
                        const by = rOrb * Math.cos(phi);
                        const bz = rOrb * Math.sin(phi);
                        this.torchGroup.position.set(bx, by, bz);
                        const dir = new THREE.Vector3(this.pipeRadius - bx, brR * Math.cos(phi) - by, brR * Math.sin(phi) - bz).normalize();
                        this.torchGroup.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), dir);
                    }
                } else if (hotTapView === 'sb_fillet' || (isTypeA && hotTapView === 'fillet')) {
                    // Manşon-branşman birleşimi: kovan yüzeyinde dairesel yörünge
                    const phi = this.torchProgress * Math.PI * 2;
                    const rOrb = brR + 0.80;
                    const bx = sleeveRadius + 0.45;
                    const by = rOrb * Math.cos(phi);
                    const bz = rOrb * Math.sin(phi);
                    this.torchGroup.position.set(bx, by, bz);
                    const dir = new THREE.Vector3(sleeveRadius - bx, (brR + 0.30) * Math.cos(phi) - by, (brR + 0.30) * Math.sin(phi) - bz).normalize();
                    this.torchGroup.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), dir);
                } else if (isFillet) {
                    // Çevresel Köşe & Temper Bead: torç kaynak halkasının ÜZERİNDE
                    const theta = this.torchProgress * Math.PI * 2;
                    const weldR = this.pipeRadius + 0.30;   // köşe kaynağı halka yarıçapı
                    const weldY = sleeveLength / 2;         // builder'daki fillet halkası ile aynı (boru ucu değil)
                    const x = weldR * Math.cos(theta);
                    const z = weldR * Math.sin(theta);

                    this.torchGroup.position.set(x, weldY, z);

                    // Nozzle (-Y yerel) içe-radyal ve aşağı, köşe dibine doğru
                    const inward = new THREE.Vector3(-Math.cos(theta), 0, -Math.sin(theta));
                    const dir = inward.multiplyScalar(0.55).add(new THREE.Vector3(0, -0.85, 0)).normalize();
                    this.torchGroup.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), dir);
                } else {
                    // Boyuna Alın Kaynağı (Altlık Laması boyunca boyuna ilerleme)
                    const minY = -sleeveLength / 2 + 0.8;
                    const maxY = sleeveLength / 2 - 0.8;
                    const currentY = isDown ? (maxY - this.torchProgress * (maxY - minY)) : (minY + this.torchProgress * (maxY - minY));
                    const r = sleeveRadius + 1.25;

                    this.torchGroup.position.set(0, currentY, r);
                    this.torchGroup.rotation.set(0, 0, 0);
                }
            }
        } else if (productForm === 'pipe') {
            // Standard Pipe Seam
            const theta = this.torchProgress * Math.PI;
            const r = this.pipeRadius + 0.9;
            const x = r * Math.cos(theta);
            const z = r * Math.sin(theta);

            this.torchGroup.position.set(x, 0, z);

            const angleNormal = Math.atan2(z, x);
            this.torchGroup.rotation.set(0, 0, 0);
            this.torchGroup.rotation.y = -angleNormal + Math.PI / 2;
            this.torchGroup.rotation.z = Math.PI / 2;
        } else {
            // Standard Plate Seam
            const minY = -3.2;
            const maxY = 3.2;
            const currentY = maxY - this.torchProgress * (maxY - minY);

            this.torchGroup.position.set(0, currentY, 1.2);
            this.torchGroup.rotation.set(-Math.PI / 2, 0, 0);
        }
    }

    resize() {
        if (!this.container || !this.renderer || !this.camera) return;
        const width = this.container.clientWidth || 300;
        const height = this.container.clientHeight || 220;
        this.camera.aspect = width / height;
        this.camera.updateProjectionMatrix();
        this.renderer.setSize(width, height);
    }

    destroy() {
        if (typeof window.destroyThreeViewer === "function") window.destroyThreeViewer(this);
        this.jointGroup = null;
        this.torchGroup = null;
    }

    setBackgroundColor(hex) {
        if (this.scene) {
            this.scene.background = new THREE.Color(hex);
        }
        const isLight = (hex === 0xf1f5f9 || hex === 0xf8fafc || hex === '#f1f5f9' || hex === '#f8fafc');
        if (this.gridHelper && this.scene) {
            if (typeof window.disposeObject3D === "function") window.disposeObject3D(this.gridHelper);
            this.scene.remove(this.gridHelper);
            this.gridHelper = new THREE.GridHelper(30, 20, isLight ? 0x94a3b8 : 0x1e293b, isLight ? 0xcbd5e1 : 0x0f172a);
            this.gridHelper.position.y = -7.0;
            this.scene.add(this.gridHelper);
        }
    }

    animate() {
        this.animationId = requestAnimationFrame(this.animate);
        if (document.hidden) return;
        if (this.container && (this.container.clientWidth === 0 || this.container.clientHeight === 0)) return;
        this.updateTorchAnimation();
        if (this.camera) {
            this.camera.lookAt(this.centerTarget || new THREE.Vector3(0, 0, 0));
        }
        this.renderer.render(this.scene, this.camera);
    }
}

window.PositionVisualizer3D = PositionVisualizer3D;

/**
 * 3D Interactive Pipe & Plate Specimen CAD Simulation with Three.js
 * Compliant with API 1104 (22nd Edition) & ASME Section IX (2023 Edition)
 * 
 * Features:
 * - Authentic 3D geometries for destructive test coupons:
 *   * Tensile (Çekme): Dog-bone reduced section with smooth transition radii & central weld
 *   * Nick-Break (Kırılma): Notched coupon with double-sided 1.6mm V-notches
 *   * Bend (Eğme): Root / Face (38mm) & Side (10mm) rounded-edge bending coupons
 *   * Charpy V-Notch (Darbe): 10x10x55mm square prism with 45° standard V-notch
 *   * Discard (Atık): Plate run-off discard end tabs
 * - Dual Coupon Modes:
 *   * Pipe Girth Weld Coupon (API 1104 Fig. 3 / ASME QW-463.1(d)(e))
 *   * Plate Weld Coupon (ASME Section IX Fig. QW-463.1(a))
 * - Cutout Cavities: Hollow recessed slots left behind on the coupon when specimens explode
 * - Radial / Axial Exploded View with dashed trajectory guide lines
 * - CAD Dimension Callouts (L x W x t, R, notch depth)
 * - Manual Scrubber Slider (0% - 100%) + Smooth Animation
 * - Interactive Raycasting Hover & Click -> Single Specimen CAD Inspector Modal
 * - SpecimenDetailViewer3D: Dedicated high-detail CAD inspection viewer
 */

// Helper: Make 2D canvas sprite for labels
function makeSpecimenLabelSprite(message, colorHex, fontSize = 20, isDim = false) {
    const canvas = document.createElement('canvas');
    canvas.width = isDim ? 320 : 260;
    canvas.height = 64;
    const ctx = canvas.getContext('2d');
    
    // Background Pill
    ctx.fillStyle = isDim ? 'rgba(2, 6, 23, 0.92)' : 'rgba(15, 23, 42, 0.90)';
    ctx.beginPath();
    if (typeof ctx.roundRect === 'function') {
        ctx.roundRect(6, 6, canvas.width - 12, 52, isDim ? 6 : 10);
    } else {
        ctx.rect(6, 6, canvas.width - 12, 52);
    }
    ctx.fill();
    ctx.strokeStyle = colorHex || '#38bdf8';
    ctx.lineWidth = isDim ? 2 : 3;
    ctx.stroke();

    // Text
    ctx.font = isDim ? `bold ${fontSize}px "JetBrains Mono", monospace` : `bold ${fontSize}px "Inter", -apple-system, sans-serif`;
    ctx.fillStyle = isDim ? '#fbbf24' : '#f8fafc';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(message, canvas.width / 2, 33);

    const texture = new THREE.CanvasTexture(canvas);
    const spriteMaterial = new THREE.SpriteMaterial({ map: texture, transparent: true, depthTest: false });
    const sprite = new THREE.Sprite(spriteMaterial);
    sprite.scale.set(isDim ? 3.8 : 3.4, 0.85, 1.0);
    return sprite;
}

// Helper: Fig B.8 kaynak sıra rozeti (dairesel numara ①②③)
function makeSeqBadgeSprite(label, bg) {
    const c = document.createElement('canvas');
    c.width = 96; c.height = 96;
    const g = c.getContext('2d');
    g.beginPath(); g.arc(48, 48, 42, 0, Math.PI * 2);
    g.fillStyle = bg; g.fill();
    g.lineWidth = 5; g.strokeStyle = '#f8fafc'; g.stroke();
    g.fillStyle = '#ffffff'; g.font = 'bold 52px sans-serif';
    g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(label, 48, 51);
    const tex = new THREE.CanvasTexture(c);
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false }));
    sp.scale.set(0.9, 0.9, 1.0);
    sp.renderOrder = 10;
    return sp;
}

// position_3d.js ile aynı ortak yardımcı (hangisi önce yüklenirse o tanımlar)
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

class PipeSpecimen3D {
    constructor(canvasContainerId) {
        this.container = document.getElementById(canvasContainerId);
        this.scene = null;
        this.camera = null;
        this.renderer = null;
        this.pipeMesh = null;
        this.plateMesh = null;
        this.weldBead = null;
        this.weldLayerGroup = null;
        this.cavityMeshes = [];
        this.specimenMeshes = [];
        this.guideLines = [];
        this.dimensionSprites = [];
        this.isExploded = false;
        this.explosionProgress = 0.0;
        this.targetProgress = 0.0;
        this.showDimensions = false;
        this.productForm = "pipe"; // "pipe" or "plate"
        this.manufacturingType = "girth_weld"; // "girth_weld", "hot_tap", "plate_butt"
        this.hotTapFitting = "split_tee"; // "split_tee" or "reinforcement_pad"
        this.extraMeshes = [];
        this.animationId = null;
        this.specimenData = [];
        this.onSpecimenClicked = null;
        this.raycaster = new THREE.Raycaster();
        this.mouse = new THREE.Vector2();
        this.hoveredSpecimen = null;
        this.sectionMode = false;
        this.sectionPlane = null;
        this.pipeOdMm = 219.1;
        this._pipeRadius = 6.0;
    }

    setPipeDimensions(odMm, tMm = null, rebuild = true) {
        const od = parseFloat(odMm);
        if (!isNaN(od) && od > 0) {
            this.pipeOdMm = od;
            this._pipeRadius = Math.max(4.2, Math.min(6.8, (od / 219.1) * 6.0));
        }
        if (tMm !== null && !isNaN(parseFloat(tMm))) {
            this.wallThicknessMm = parseFloat(tMm);
        }
        if (rebuild && this.productForm === "pipe" && this.scene) {
            this.buildCoupon();
            this.updateSpecimens(this.specimenData);
        }
    }

    init() {
        if (!this.container || !window.THREE) return;
        if (window.isWebGLAvailable && !window.isWebGLAvailable()) {
            if (window.renderWebGLFallback) window.renderWebGLFallback(this.container, "3D Numune / Kupon");
            this.webglUnavailable = true;
            return;
        }

        const width = this.container.clientWidth || 640;
        const height = this.container.clientHeight || 400;

        const isWorkshop = document.documentElement.classList.contains("theme-workshop");
        const bgColor = isWorkshop ? 0xf1f5f9 : 0x0b1120;

        // Scene
        this.scene = new THREE.Scene();
        this.scene.background = new THREE.Color(bgColor);

        // Camera
        this.camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 1000);
        this.camera.position.set(0, 16, 34);

        // Renderer
        this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
        this.renderer.setSize(width, height);
        this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        this.renderer.shadowMap.enabled = true;
        this.container.querySelectorAll("canvas").forEach((c) => c.remove());
        this.container.style.position = "relative";
        this.container.appendChild(this.renderer.domElement);

        // Weld-layer hover tooltip (katman/paso bilgisi)
        if (this._layerTooltip) this._layerTooltip.remove();
        this._layerTooltip = document.createElement("div");
        this._layerTooltip.className = "hidden absolute z-20 pointer-events-none rounded bg-slate-900/95 border border-sky-500/50 px-2 py-1 text-[10px] font-mono text-slate-100 shadow-lg whitespace-nowrap";
        this._layerTooltip.style.transform = "translate(-50%, calc(-100% - 8px))";
        this.container.appendChild(this._layerTooltip);

        // CAD Studio 3-Point Enhanced Lighting
        const ambientLight = new THREE.AmbientLight(0xffffff, 1.25);
        this.scene.add(ambientLight);

        const dirLight1 = new THREE.DirectionalLight(0xffffff, 1.8);
        dirLight1.position.set(25, 40, 25);
        this.scene.add(dirLight1);

        const dirLight2 = new THREE.DirectionalLight(0x94a3b8, 0.8);
        dirLight2.position.set(-25, -20, -25);
        this.scene.add(dirLight2);

        const rimLight = new THREE.DirectionalLight(0x38bdf8, 1.5);
        rimLight.position.set(0, 20, -35);
        this.scene.add(rimLight);

        // Grid helper for depth
        this.gridHelper = new THREE.GridHelper(40, 20, isWorkshop ? 0x94a3b8 : 0x1e293b, isWorkshop ? 0xcbd5e1 : 0x0f172a);
        this.gridHelper.position.y = -7.5;
        this.scene.add(this.gridHelper);

        // Orbit Interaction
        this.setupControls();

        // Build Base Geometry
        this.buildCoupon();

        // Start render loop
        this.animate = this.animate.bind(this);
        this.animate();
    }

    setupControls() {
        let isDragging = false;
        let prevMousePos = { x: 0, y: 0 };
        const el = this.renderer.domElement;

        el.addEventListener('mousedown', (e) => {
            isDragging = true;
            prevMousePos = { x: e.clientX, y: e.clientY };
        });

        window.addEventListener('mousemove', (e) => {
            // Update mouse coordinates for raycasting
            const rect = el.getBoundingClientRect();
            this.mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
            this.mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

            if (isDragging) {
                const deltaX = e.clientX - prevMousePos.x;
                const deltaY = e.clientY - prevMousePos.y;

                this.scene.rotation.y += deltaX * 0.008;
                this.scene.rotation.x += deltaY * 0.008;

                // Clamp vertical pitch
                this.scene.rotation.x = Math.max(-Math.PI / 2.5, Math.min(Math.PI / 2.5, this.scene.rotation.x));

                prevMousePos = { x: e.clientX, y: e.clientY };
            } else {
                this.checkHover();
            }
        });

        window.addEventListener('mouseup', () => {
            isDragging = false;
        });

        // Click detection on specimens
        el.addEventListener('click', (e) => {
            const rect = el.getBoundingClientRect();
            this.mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
            this.mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

            this.raycaster.setFromCamera(this.mouse, this.camera);
            const clickableObjects = [];
            this.specimenMeshes.forEach(grp => {
                grp.traverse(child => {
                    if (child.isMesh && child.userData && child.userData.specimen) {
                        clickableObjects.push(child);
                    }
                });
            });

            const intersects = this.raycaster.intersectObjects(clickableObjects, false);
            if (intersects.length > 0) {
                const spData = intersects[0].object.userData.specimen;
                if (this.onSpecimenClicked) {
                    this.onSpecimenClicked(spData);
                }
            }
        });

        // Zoom
        el.addEventListener('wheel', (e) => {
            e.preventDefault();
            this.camera.position.z += e.deltaY * 0.02;
            this.camera.position.z = Math.min(Math.max(this.camera.position.z, 14), 70);
        });
    }

    _showLayerTooltip(pass) {
        const tip = this._layerTooltip;
        if (!tip || !pass || !this.renderer) return;
        const rect = this.renderer.domElement.getBoundingClientRect();
        const x = (this.mouse.x * 0.5 + 0.5) * rect.width;
        const y = (-this.mouse.y * 0.5 + 0.5) * rect.height;
        const typeLbl = { root: "Kök", fill: "Dolgu", hot_pass: "Sıcak", cap: "Kapak" }[pass.type] || pass.type;
        const parts = [`L${pass.layer}`];
        if (pass.beadCount > 1) parts.push(`bead ${pass.beadIndex}/${pass.beadCount}`);
        parts.push(typeLbl);
        if (pass.diameter) parts.push(`Ø${pass.diameter} mm`);
        if (pass.heat !== null && pass.heat !== undefined && pass.heat !== "") parts.push(`${pass.heat} kJ/mm`);
        tip.textContent = parts.join(" • ");
        tip.style.left = x + "px";
        tip.style.top = y + "px";
        tip.classList.remove("hidden");
    }

    _hideLayerTooltip() {
        if (this._layerTooltip) this._layerTooltip.classList.add("hidden");
    }

    checkHover() {
        if (!this.camera) return;
        this.raycaster.setFromCamera(this.mouse, this.camera);

        const clickableObjects = [];
        this.specimenMeshes.forEach(grp => {
            grp.traverse(child => {
                if (child.isMesh && child.userData && child.userData.specimen) {
                    clickableObjects.push(child);
                }
            });
        });

        const intersects = this.raycaster.intersectObjects(clickableObjects, false);
        const el = this.renderer.domElement;

        if (intersects.length > 0) {
            this._hideLayerTooltip();
            el.style.cursor = 'pointer';
            let hitGroup = intersects[0].object;
            while (hitGroup && !this.specimenMeshes.includes(hitGroup) && hitGroup.parent) {
                hitGroup = hitGroup.parent;
            }
            if (this.hoveredSpecimen && this.hoveredSpecimen !== hitGroup) {
                this.hoveredSpecimen.scale.set(1.0, 1.0, 1.0);
            }
            this.hoveredSpecimen = hitGroup;
            if (this.hoveredSpecimen) {
                this.hoveredSpecimen.scale.set(1.06, 1.06, 1.06);
            }
        } else {
            if (this.hoveredSpecimen) {
                this.hoveredSpecimen.scale.set(1.0, 1.0, 1.0);
                this.hoveredSpecimen = null;
            }
            let layerHit = false;
            if (this.weldLayerGroup && this.weldLayerGroup.children.length) {
                const layerHits = this.raycaster.intersectObjects(this.weldLayerGroup.children, false);
                if (layerHits.length > 0) {
                    layerHit = true;
                    el.style.cursor = 'pointer';
                    this._showLayerTooltip(layerHits[0].object.userData.weldPass);
                }
            }
            if (!layerHit) {
                el.style.cursor = 'default';
                this._hideLayerTooltip();
            }
        }
    }

    setProductForm(form) {
        if (this.productForm !== form) {
            this.productForm = form;
            this.buildCoupon();
            this.updateSpecimens(this.specimenData);
        }
    }

    setManufacturingType(mfgType, fittingType = "split_tee", tfMm = 9.5) {
        this.manufacturingType = mfgType;
        this.hotTapFitting = fittingType;
        if (typeof tfMm !== "undefined") this.fittingThicknessMm = tfMm;
        if (mfgType === "plate_butt") {
            this.productForm = "plate";
        } else {
            this.productForm = "pipe";
        }
        this.buildCoupon();
        this.updateSpecimens(this.specimenData);
    }

    setFittingThickness(tfMm) {
        this.fittingThicknessMm = tfMm;
        if (this.manufacturingType === "hot_tap") {
            this.buildCoupon();
            this.updateSpecimens(this.specimenData);
        }
    }

    setBranchDiameter(bodMm, hodMm, bWallMm = null) {
        this.branchDiameterMm = bodMm;
        this.headerOdMm = hodMm;
        if (bWallMm !== null && bWallMm !== undefined) this.branchWallMm = bWallMm;
        if (this.manufacturingType === "hot_tap") {
            this.buildCoupon();
            this.updateSpecimens(this.specimenData);
        }
    }

    // Branşman/ana boru OD oranı (3D orantı): girdi yoksa callsitespecific fallback.
    // Sert kural: branşmanOD ≤ headerOD (oran en fazla 1.0).
    hotTapBranchRatio3D(fallback = 0.48) {
        const bod = parseFloat(this.branchDiameterMm);
        const hod = parseFloat(this.headerOdMm);
        if (!isNaN(bod) && bod > 0 && !isNaN(hod) && hod > 0) return Math.min(bod / hod, 1.0);
        return fallback;
    }

    // Semer ölçüleri (2D kesitle birebir): branşman yarıçapı + sahne-orantılı ID
    saddleDims3D(pipeR, fbRatio) {
        const branchR = pipeR * this.hotTapBranchRatio3D(fbRatio);
        const bod = parseFloat(this.branchDiameterMm);
        const bwl = parseFloat(this.branchWallMm);
        let idScene = null;
        if (!isNaN(bod) && bod > 0 && !isNaN(bwl) && bwl > 0 && bod > 2 * bwl) {
            idScene = 2 * branchR * (1 - 2 * bwl / bod);
        }
        return { branchR, idScene };
    }

    // Dal-ana boru kesişim eğrisi (eyer eğrisi), kovan düzeni: boru ekseni X,
    // branşman +Y. R = header yarıçapı, r = branşman OD yarıçapı.
    branchSaddlePointX(R, r, phi, lift = 0.06) {
        const x = r * Math.cos(phi);
        const z = r * Math.sin(phi);
        const y = Math.sqrt(Math.max(R * R - z * z, 0)) + lift;
        return new THREE.Vector3(x, y, z);
    }

    branchSaddleCurveX(R, r, lift = 0.06, segs = 64) {
        const pts = [];
        for (let j = 0; j < segs; j++) {
            pts.push(this.branchSaddlePointX(R, r, (j / segs) * Math.PI * 2, lift));
        }
        return new THREE.CatmullRomCurve3(pts, true);
    }

    // Eyer kesimli branşman borusu (+Y ekseni): taban halkası header yüzeyini
    // (y = sqrt(R² − z²)) takip eder; üst halka düz (y = topY).
    createSaddleBranchTubeY(R, r, topY, segs = 48) {
        const geo = new THREE.BufferGeometry();
        const verts = [];
        const idx = [];
        for (let j = 0; j <= segs; j++) {
            const phi = (j / segs) * Math.PI * 2;
            const x = r * Math.cos(phi);
            const z = r * Math.sin(phi);
            const yBase = Math.sqrt(Math.max(R * R - z * z, 0.0001));
            verts.push(x, yBase, z);
            verts.push(x, topY, z);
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

    saddleCurveValidX(R, r) {
        return r > 0 && r < R * 0.98;
    }

    createCurvedPadGeometryX(pipeRadius, padThickness, rIn, rOut, isSaddle = false) {
        const geo = new THREE.BufferGeometry();
        const radialSegs = 8;
        const angularSegs = 64;
        const vertices = [];
        const indices = [];

        for (let i = 0; i <= radialSegs; i++) {
            const u = i / radialSegs;
            const r = rIn + u * (rOut - rIn);
            for (let j = 0; j <= angularSegs; j++) {
                const phi = (j / angularSegs) * Math.PI * 2;
                const xOffset = isSaddle ? 1.3 : 1.0;
                const x = r * Math.cos(phi) * xOffset;
                const s = r * Math.sin(phi);
                const theta = s / pipeRadius;

                // Pipe axis is X, top is +Y, sides are +/- Z
                const yBot = pipeRadius * Math.cos(theta);
                const zBot = pipeRadius * Math.sin(theta);
                vertices.push(x, yBot, zBot);

                const yTop = (pipeRadius + padThickness) * Math.cos(theta);
                const zTop = (pipeRadius + padThickness) * Math.sin(theta);
                vertices.push(x, yTop, zTop);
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

                indices.push(topV00, topV01, topV10);
                indices.push(topV01, topV11, topV10);

                indices.push(botV00, botV10, botV01);
                indices.push(botV01, botV10, botV11);
            }
        }

        for (let j = 0; j < angularSegs; j++) {
            const bot0 = radialSegs * rowStride + j * 2;
            const top0 = bot0 + 1;
            const bot1 = bot0 + 2;
            const top1 = bot1 + 1;
            indices.push(bot0, top0, bot1);
            indices.push(top0, top1, bot1);
        }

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

    createCurvedWeldRingX(pipeRadius, rWeld, tubeRadius, isSaddle = false) {
        const points = [];
        const segs = 64;
        for (let j = 0; j <= segs; j++) {
            const phi = (j / segs) * Math.PI * 2;
            const xOffset = isSaddle ? 1.3 : 1.0;
            const x = rWeld * Math.cos(phi) * xOffset;
            const s = rWeld * Math.sin(phi);
            const theta = s / pipeRadius;
            const y = (pipeRadius + 0.12) * Math.cos(theta);
            const z = (pipeRadius + 0.12) * Math.sin(theta);
            points.push(new THREE.Vector3(x, y, z));
        }
        const curve = new THREE.CatmullRomCurve3(points, true);
        return new THREE.TubeGeometry(curve, 64, tubeRadius, 12, true);
    }

    _toggleWeldLegend(show) {
        const el = document.getElementById("weld-layer-legend");
        if (el) el.classList.toggle("hidden", !show);
    }

    setWeldLayers(passes) {
        // Katman kalınlığı RADYAL yığılır (köke göre dışa doğru); aynı katmandaki
        // yan yana bead'ler boru EKSENİ boyunca (oluk genişliği) yerleştirilir.
        // Radyal/eksenel ölçek mm -> dünya birimi; renk paso tipine göre.
        if (!this.scene || !window.THREE) return;
        this._pendingWeldPasses = Array.isArray(passes) && passes.length ? passes : null;
        const disp = window.disposeObject3D || function () {};
        if (this.weldLayerGroup) {
            disp(this.weldLayerGroup);
            this.scene.remove(this.weldLayerGroup);
            this.weldLayerGroup = null;
        }
        if (this.weldBead) this.weldBead.visible = true;
        this._toggleWeldLegend(false);

        if (!Array.isArray(passes) || passes.length === 0) return;
        if (this.manufacturingType === "hot_tap" || this.productForm === "plate") return;

        const baseR = this._pipeRadius || 6.0;
        const layers = new Map();
        passes.forEach(p => {
            const li = parseInt(p.layer_index) || 1;
            if (!layers.has(li)) layers.set(li, []);
            layers.get(li).push(p);
        });

        const colorByType = {
            root: 0x10b981,
            hot_pass: 0x8b5cf6,
            fill: 0x0284c7,
            cap: 0xf59e0b,
        };
        const radialScale = 0.05;   // dünya birimi / mm katman kalınlığı
        const axialScale = 0.05;    // dünya birimi / mm yan yana bead açıklığı
        const group = new THREE.Group();
        let cum = 0.0;
        const sorted = [...layers.keys()].sort((a, b) => a - b);
        sorted.forEach(li => {
            const beads = layers.get(li);
            const first = beads[0] || {};
            const t = parseFloat(first.layer_thickness_mm) || 2.5;
            const n = Math.max(1, Math.min(4, parseInt(first.bead_count) || 1));
            const span = parseFloat(first.bead_span_mm) || t * n;
            const positions = (Array.isArray(first.bead_positions_mm) && first.bead_positions_mm.length === n)
                ? first.bead_positions_mm
                : Array.from({ length: n }, (_, k) => span * (k + 0.5) / n);
            const mainR = baseR + 0.15 + (cum + t / 2) * radialScale;
            const tube = Math.max(0.08, Math.min(0.32, (t / 2) * radialScale * 1.8));
            for (let j = 0; j < n; j++) {
                const lateral = parseFloat(positions[j]);
                const xOff = Number.isFinite(lateral) ? (lateral - span / 2) * axialScale : 0;
                const bd = beads[Math.min(j, beads.length - 1)] || first;
                const col = colorByType[bd.pass_type] || 0x0284c7;
                const ring = new THREE.Mesh(
                    new THREE.TorusGeometry(mainR, tube, 12, 64),
                    new THREE.MeshStandardMaterial({
                        color: col, metalness: 0.85, roughness: 0.25,
                        emissive: col, emissiveIntensity: 0.5,
                        side: THREE.DoubleSide,
                    })
                );
                ring.rotation.y = Math.PI / 2;
                ring.position.x = xOff;
                ring.userData.weldPass = {
                    layer: li, beadIndex: j + 1, beadCount: n,
                    type: bd.pass_type || "fill", name: bd.pass_name || "",
                    diameter: bd.diameter_mm, heat: bd.heat_input_kj_mm, process: bd.process,
                };
                group.add(ring);
            }
            cum += t;
        });
        if (group.children.length === 0) return;
        this.scene.add(group);
        this.weldLayerGroup = group;
        if (this.weldBead) this.weldBead.visible = false;
        this._toggleWeldLegend(true);
    }

    buildCoupon() {
        // Clear previous coupon meshes
        const _seqLg = document.getElementById("pqr-seq-legend");
        if (_seqLg) _seqLg.classList.add("hidden");
        const disp = window.disposeObject3D || function () {};
        if (this.pipeMesh) { disp(this.pipeMesh); this.scene.remove(this.pipeMesh); this.pipeMesh = null; }
        if (this.plateMesh) { disp(this.plateMesh); this.scene.remove(this.plateMesh); this.plateMesh = null; }
        if (this.weldBead) { disp(this.weldBead); this.scene.remove(this.weldBead); this.weldBead = null; }
        if (this.weldLayerGroup) { disp(this.weldLayerGroup); this.scene.remove(this.weldLayerGroup); this.weldLayerGroup = null; }
        if (this.extraMeshes) {
            this.extraMeshes.forEach(m => { disp(m); this.scene.remove(m); });
            this.extraMeshes = [];
        }

        if (this.productForm === "plate") {
            this.buildPlateCoupon();
        } else if (this.manufacturingType === "hot_tap") {
            this.buildHotTapCoupon();
        } else {
            this.buildPipeCoupon();
        }

        this.recalculateCenter();
        if (this._pendingWeldPasses && this._pendingWeldPasses.length) {
            this.setWeldLayers(this._pendingWeldPasses);
        }
    }

    recalculateCenter() {
        const box = new THREE.Box3();
        if (this.pipeMesh) box.expandByObject(this.pipeMesh);
        if (this.plateMesh) box.expandByObject(this.plateMesh);
        if (this.extraMeshes) {
            this.extraMeshes.forEach(m => box.expandByObject(m));
        }
        this.centerTarget = new THREE.Vector3(0, 0, 0);
        if (!box.isEmpty()) {
            box.getCenter(this.centerTarget);
        }
    }

    setBackgroundColor(hex) {
        if (this.scene) {
            this.scene.background = new THREE.Color(hex);
        }
        const isLight = (hex === 0xf1f5f9 || hex === 0xf8fafc || hex === '#f1f5f9' || hex === '#f8fafc');
        if (this.gridHelper && this.scene) {
            if (typeof window.disposeObject3D === "function") window.disposeObject3D(this.gridHelper);
            this.scene.remove(this.gridHelper);
            this.gridHelper = new THREE.GridHelper(40, 20, isLight ? 0x94a3b8 : 0x1e293b, isLight ? 0xcbd5e1 : 0x0f172a);
            this.gridHelper.position.y = -7.5;
            this.scene.add(this.gridHelper);
        }
    }

    buildHotTapCoupon() {
        const pipeRadius = 6.0;
        const fit0 = this.hotTapFitting || "split_tee";
        // Boru boyu semerden kısa kalamaz (saddle eksenel yarı-boy = r_OD + ID + pay)
        const sad0 = this.saddleDims3D(pipeRadius, 0.48);
        const rimHalf0 = (fit0 === "saddle" && sad0.idScene !== null)
            ? (sad0.branchR + sad0.idScene)
            : (sad0.branchR * 2.3 + 0.8) * 1.3;
        const pipeLength = (fit0 === "saddle" || fit0 === "reinforcement_pad")
            ? Math.max(18.0, 2 * (rimHalf0 + 2.0))
            : 18.0;

        // 1. Steel Carrier Pipe Cylinder (Ana Boru) - Brushed Carbon Steel
        const pipeGeo = new THREE.CylinderGeometry(pipeRadius, pipeRadius, pipeLength, 48, 1, true);
        const pipeMat = new THREE.MeshStandardMaterial({
            color: 0x64748b,
            metalness: 0.70,
            roughness: 0.32,
            side: THREE.DoubleSide
        });
        this.pipeMesh = new THREE.Mesh(pipeGeo, pipeMat);
        this.pipeMesh.rotation.z = Math.PI / 2;
        this.scene.add(this.pipeMesh);

        // Fitting Thickness Scaling
        const tfVal = this.fittingThicknessMm || 9.5;
        const tfScale = Math.max(0.4, Math.min(2.2, tfVal / 9.5));
        const sleeveThickness = 0.55 * tfScale;
        const sleeveRadius = pipeRadius + sleeveThickness;
        const fit = this.hotTapFitting || "split_tee";

        if (fit === "split_tee") {
            const sleeveLength = 10.0;
            const halfSleeveGeo1 = new THREE.CylinderGeometry(sleeveRadius, sleeveRadius, sleeveLength, 32, 1, true, 0.08, Math.PI - 0.16);
            const halfSleeveGeo2 = new THREE.CylinderGeometry(sleeveRadius, sleeveRadius, sleeveLength, 32, 1, true, Math.PI + 0.08, Math.PI - 0.16);
            const sleeveMat = new THREE.MeshStandardMaterial({
                // Fitting çeliği: dikiş mavisiyle karışmaması için gri-mavi ton
                color: 0x4a6582,
                metalness: 0.75,
                roughness: 0.30,
                side: THREE.DoubleSide
            });
            const mesh1 = new THREE.Mesh(halfSleeveGeo1, sleeveMat);
            const mesh2 = new THREE.Mesh(halfSleeveGeo2, sleeveMat);
            mesh1.rotation.z = Math.PI / 2;
            mesh2.rotation.z = Math.PI / 2;
            this.scene.add(mesh1);
            this.scene.add(mesh2);
            this.extraMeshes.push(mesh1, mesh2);

            // Backing Strips underneath longitudinal seams
            const backingMat = new THREE.MeshStandardMaterial({
                color: 0x10b981,
                metalness: 0.85,
                roughness: 0.25,
                emissive: 0x059669,
                emissiveIntensity: 0.75
            });
            const backingGeo = new THREE.BoxGeometry(sleeveLength, 0.18, 0.8);
            const backingMesh1 = new THREE.Mesh(backingGeo, backingMat);
            backingMesh1.position.set(0, 0, pipeRadius + 0.15);
            this.scene.add(backingMesh1);
            this.extraMeshes.push(backingMesh1);

            const backingMesh2 = new THREE.Mesh(backingGeo, backingMat);
            backingMesh2.position.set(0, 0, -(pipeRadius + 0.15));
            this.scene.add(backingMesh2);
            this.extraMeshes.push(backingMesh2);

            // Longitudinal Seams with Backing Strips
            const seamMat = new THREE.MeshStandardMaterial({
                color: 0x0284c7,
                metalness: 0.90,
                roughness: 0.20,
                emissive: 0x0ea5e9,
                emissiveIntensity: 0.85
            });
            const seamGeo1 = new THREE.BoxGeometry(sleeveLength, 0.35, 0.6);
            const seamMesh1 = new THREE.Mesh(seamGeo1, seamMat);
            seamMesh1.position.set(0, 0, sleeveRadius);
            this.scene.add(seamMesh1);
            this.extraMeshes.push(seamMesh1);

            const seamMesh2 = new THREE.Mesh(seamGeo1, seamMat);
            seamMesh2.position.set(0, 0, -sleeveRadius);
            this.scene.add(seamMesh2);
            this.extraMeshes.push(seamMesh2);

            // Circumferential Fillet Welds at Sleeve Edges
            const filletGeo = new THREE.TorusGeometry(sleeveRadius - 0.05, 0.4, 16, 48);
            const filletMat = new THREE.MeshStandardMaterial({
                color: 0x0284c7,
                metalness: 0.90,
                roughness: 0.20,
                emissive: 0x0ea5e9,
                emissiveIntensity: 0.80
            });

            const fillet1 = new THREE.Mesh(filletGeo, filletMat);
            fillet1.rotation.y = Math.PI / 2;
            fillet1.position.x = -sleeveLength / 2;
            this.scene.add(fillet1);
            this.extraMeshes.push(fillet1);

            const fillet2 = new THREE.Mesh(filletGeo, filletMat);
            fillet2.rotation.y = Math.PI / 2;
            fillet2.position.x = sleeveLength / 2;
            this.scene.add(fillet2);
            this.extraMeshes.push(fillet2);

            // Temper Bead Rings on Carrier Pipe Toe
            const temperGeo = new THREE.TorusGeometry(pipeRadius + 0.15, 0.2, 16, 48);
            const temperMat = new THREE.MeshStandardMaterial({
                color: 0xf59e0b,
                emissive: 0xd97706,
                emissiveIntensity: 0.95,
                metalness: 0.75,
                roughness: 0.20
            });

            const tb1 = new THREE.Mesh(temperGeo, temperMat);
            tb1.rotation.y = Math.PI / 2;
            tb1.position.x = -(sleeveLength / 2) - 0.45;
            this.scene.add(tb1);
            this.extraMeshes.push(tb1);

            const tb2 = new THREE.Mesh(temperGeo, temperMat);
            tb2.rotation.y = Math.PI / 2;
            tb2.position.x = (sleeveLength / 2) + 0.45;
            this.scene.add(tb2);
            this.extraMeshes.push(tb2);

            // Split-Tee Top Branch Nozzle + Flange
            const branchRadius = pipeRadius * this.hotTapBranchRatio3D(0.48);
            const branchHeight = 3.2;
            const branchGeo = new THREE.CylinderGeometry(branchRadius, branchRadius, branchHeight, 32);
            const branchMesh = new THREE.Mesh(branchGeo, sleeveMat);
            branchMesh.position.set(0, sleeveRadius + branchHeight / 2, 0);
            this.scene.add(branchMesh);
            this.extraMeshes.push(branchMesh);

            const flangeGeo = new THREE.CylinderGeometry(branchRadius * 1.5, branchRadius * 1.5, 0.6, 32);
            const flangeMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.88, roughness: 0.20 });
            const flangeMesh = new THREE.Mesh(flangeGeo, flangeMat);
            flangeMesh.position.set(0, sleeveRadius + branchHeight + 0.3, 0);
            this.scene.add(flangeMesh);
            this.extraMeshes.push(flangeMesh);

            // Labels
            const topLabel = makeSpecimenLabelSprite(`Split-Tee (t_f = ${tfVal.toFixed(1)} mm)`, "#f59e0b");
            topLabel.position.set(0, sleeveRadius + branchHeight + 2.0, 0);
            topLabel.scale.set(4.0, 0.85, 1.0);
            this.scene.add(topLabel);
            this.extraMeshes.push(topLabel);

            const tbLabel = makeSpecimenLabelSprite("Temper Bead (Tavlama)", "#fbbf24", 16, true);
            tbLabel.position.set(-(sleeveLength / 2) - 1.0, pipeRadius + 1.6, 0);
            tbLabel.scale.set(3.0, 0.7, 1.0);
            this.scene.add(tbLabel);
            this.extraMeshes.push(tbLabel);

        } else if (fit === "full_encirclement_sleeve" || fit === "reinforcing_sleeve") {
            const isTypeA = (fit === "reinforcing_sleeve");
            const sleeveLength = 10.0;
            const halfSleeveGeo1 = new THREE.CylinderGeometry(sleeveRadius, sleeveRadius, sleeveLength, 32, 1, true, 0.08, Math.PI - 0.16);
            const halfSleeveGeo2 = new THREE.CylinderGeometry(sleeveRadius, sleeveRadius, sleeveLength, 32, 1, true, Math.PI + 0.08, Math.PI - 0.16);
            const sleeveMat = new THREE.MeshStandardMaterial({
                // Fitting çeliği: dikiş mavisiyle karışmaması için gri-mavi ton
                color: 0x4a6582,
                metalness: 0.75,
                roughness: 0.30,
                side: THREE.DoubleSide
            });
            const mesh1 = new THREE.Mesh(halfSleeveGeo1, sleeveMat);
            const mesh2 = new THREE.Mesh(halfSleeveGeo2, sleeveMat);
            mesh1.rotation.z = Math.PI / 2;
            mesh2.rotation.z = Math.PI / 2;
            this.scene.add(mesh1);
            this.scene.add(mesh2);
            this.extraMeshes.push(mesh1, mesh2);

            // Backing Strips
            const backingMat = new THREE.MeshStandardMaterial({
                color: 0x10b981,
                metalness: 0.85,
                roughness: 0.25,
                emissive: 0x059669,
                emissiveIntensity: 0.75
            });
            const backingGeo = new THREE.BoxGeometry(sleeveLength, 0.18, 0.8);
            const backingMesh1 = new THREE.Mesh(backingGeo, backingMat);
            backingMesh1.position.set(0, 0, pipeRadius + 0.15);
            this.scene.add(backingMesh1);
            this.extraMeshes.push(backingMesh1);

            const backingMesh2 = new THREE.Mesh(backingGeo, backingMat);
            backingMesh2.position.set(0, 0, -(pipeRadius + 0.15));
            this.scene.add(backingMesh2);
            this.extraMeshes.push(backingMesh2);

            // Longitudinal Seams
            const seamMat = new THREE.MeshStandardMaterial({
                color: 0x0284c7,
                metalness: 0.90,
                roughness: 0.20,
                emissive: 0x0ea5e9,
                emissiveIntensity: 0.85
            });
            const seamGeo1 = new THREE.BoxGeometry(sleeveLength, 0.35, 0.6);
            const seamMesh1 = new THREE.Mesh(seamGeo1, seamMat);
            seamMesh1.position.set(0, 0, sleeveRadius);
            this.scene.add(seamMesh1);
            this.extraMeshes.push(seamMesh1);

            const seamMesh2 = new THREE.Mesh(seamGeo1, seamMat);
            seamMesh2.position.set(0, 0, -sleeveRadius);
            this.scene.add(seamMesh2);
            this.extraMeshes.push(seamMesh2);

            // Branşman nozulu + branch groove (Tip A ve Tip B): nozul kovan yüzeyine eyer kesimli oturur.
            const brDims = this.saddleDims3D(sleeveRadius, 0.46);
            const branchRadius = brDims.branchR;
            const branchHeight = 3.0;
            const branchMat = new THREE.MeshStandardMaterial({
                color: 0x475569, metalness: 0.85, roughness: 0.28, side: THREE.DoubleSide
            });
            const branchGeo = this.createSaddleBranchTubeY(sleeveRadius, branchRadius, sleeveRadius + branchHeight, 48);
            const branchMesh = new THREE.Mesh(branchGeo, branchMat);
            this.scene.add(branchMesh);
            this.extraMeshes.push(branchMesh);

            // Branşman oluk dikişi: iki silindirin kesişim (eyer) eğrisi üzerinde.
            const grooveValid = this.saddleCurveValidX(sleeveRadius, branchRadius);
            const grooveGeo = grooveValid
                ? new THREE.TubeGeometry(this.branchSaddleCurveX(sleeveRadius, branchRadius, 0.06), 64, 0.2, 12, true)
                : new THREE.TorusGeometry(branchRadius + 0.05, 0.2, 12, 36);
            const grooveMat = new THREE.MeshStandardMaterial({
                color: 0x0284c7, metalness: 0.90, roughness: 0.20, emissive: 0x0ea5e9, emissiveIntensity: 0.85
            });
            const grooveMesh = new THREE.Mesh(grooveGeo, grooveMat);
            grooveMesh.name = "branchGrooveWeld";
            if (!grooveValid) {
                grooveMesh.rotation.x = Math.PI / 2;
                grooveMesh.position.set(0, sleeveRadius + 0.06, 0);
            }
            this.scene.add(grooveMesh);
            this.extraMeshes.push(grooveMesh);

            if (!isTypeA) {
                // Circumferential Fillet Welds & Temper Beads (Type B)
                const filletGeo = new THREE.TorusGeometry(sleeveRadius - 0.05, 0.4, 16, 48);
                const filletMat = new THREE.MeshStandardMaterial({
                    color: 0x0284c7,
                    metalness: 0.90,
                    roughness: 0.20,
                    emissive: 0x0ea5e9,
                    emissiveIntensity: 0.80
                });

                const fillet1 = new THREE.Mesh(filletGeo, filletMat);
                fillet1.rotation.y = Math.PI / 2;
                fillet1.position.x = -sleeveLength / 2;
                this.scene.add(fillet1);
                this.extraMeshes.push(fillet1);

                const fillet2 = new THREE.Mesh(filletGeo, filletMat);
                fillet2.rotation.y = Math.PI / 2;
                fillet2.position.x = sleeveLength / 2;
                this.scene.add(fillet2);
                this.extraMeshes.push(fillet2);

                const temperGeo = new THREE.TorusGeometry(pipeRadius + 0.15, 0.2, 16, 48);
                const temperMat = new THREE.MeshStandardMaterial({
                    color: 0xf59e0b,
                    emissive: 0xd97706,
                    emissiveIntensity: 0.95,
                    metalness: 0.75,
                    roughness: 0.20
                });

                const tb1 = new THREE.Mesh(temperGeo, temperMat);
                tb1.rotation.y = Math.PI / 2;
                tb1.position.x = -(sleeveLength / 2) - 0.45;
                this.scene.add(tb1);
                this.extraMeshes.push(tb1);

                const tb2 = new THREE.Mesh(temperGeo, temperMat);
                tb2.rotation.y = Math.PI / 2;
                tb2.position.x = (sleeveLength / 2) + 0.45;
                this.scene.add(tb2);
                this.extraMeshes.push(tb2);

                const topLabel = makeSpecimenLabelSprite(`Tip B Tam Saran Kovan (t_f = ${tfVal.toFixed(1)} mm)`, "#f59e0b");
                topLabel.position.set(0, sleeveRadius + 2.5, 0);
                topLabel.scale.set(4.5, 0.85, 1.0);
                this.scene.add(topLabel);
                this.extraMeshes.push(topLabel);
            } else {
                // Type A Open Ends
                const openBevelGeo = new THREE.TorusGeometry(sleeveRadius, 0.12, 8, 36);
                const openBevelMat = new THREE.MeshStandardMaterial({ color: 0xef4444, metalness: 0.5, roughness: 0.5 });
                const ob1 = new THREE.Mesh(openBevelGeo, openBevelMat);
                ob1.position.x = sleeveLength / 2;
                ob1.rotation.y = Math.PI / 2;
                this.scene.add(ob1);
                this.extraMeshes.push(ob1);

                const ob2 = ob1.clone();
                ob2.position.x = -sleeveLength / 2;
                this.scene.add(ob2);
                this.extraMeshes.push(ob2);

                const topLabel = makeSpecimenLabelSprite(`Tip A Açık Uçlu Kovan (t_f = ${tfVal.toFixed(1)} mm)`, "#ef4444");
                topLabel.position.set(0, sleeveRadius + 2.5, 0);
                topLabel.scale.set(4.5, 0.85, 1.0);
                this.scene.add(topLabel);
                this.extraMeshes.push(topLabel);

                const warnLabel = makeSpecimenLabelSprite("Açık Uç: Çevresel Köşe Kaynağı Yapılmaz", "#f87171", 14, true);
                warnLabel.position.set(-(sleeveLength / 2) - 1.2, pipeRadius + 1.6, 0);
                warnLabel.scale.set(3.8, 0.7, 1.0);
                this.scene.add(warnLabel);
                this.extraMeshes.push(warnLabel);
            }

        } else {
            // REINFORCEMENT PAD (Takviye Pedi / Donut) or SADDLE (Takviye Semeri)
            const isSaddle = (fit === "saddle");
            const padThickness = 0.55 * tfScale;
            const padRadius = pipeRadius + padThickness;

            // 1. Direct Penetrating Branch Nozzle through Pad into Carrier Pipe
            const sadB = this.saddleDims3D(pipeRadius, 0.46);
            const branchRadius = sadB.branchR;
            const branchHeight = 3.6;
            const branchMat = new THREE.MeshStandardMaterial({
                color: 0x475569,
                metalness: 0.85,
                roughness: 0.28,
                side: THREE.DoubleSide
            });
            // Saddle-cut: branşman ağzı header yüzey eğrisine oturur (düz kesim değil).
            const branchGeo = this.createSaddleBranchTubeY(pipeRadius, branchRadius, pipeRadius + branchHeight, 48);
            const branchMesh = new THREE.Mesh(branchGeo, branchMat);
            this.scene.add(branchMesh);
            this.extraMeshes.push(branchMesh);

            // 2. ANSI B16.5 Weld Neck Flange (WNRF) with 8 bolts at top of branch nozzle
            const flangeGeo = new THREE.CylinderGeometry(branchRadius * 1.5, branchRadius * 1.5, 0.6, 32);
            const flangeMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.88, roughness: 0.20 });
            const flangeMesh = new THREE.Mesh(flangeGeo, flangeMat);
            flangeMesh.position.set(0, pipeRadius + branchHeight + 0.3, 0);
            this.scene.add(flangeMesh);
            this.extraMeshes.push(flangeMesh);

            const rfGeo = new THREE.CylinderGeometry(branchRadius * 1.15, branchRadius * 1.15, 0.15, 32);
            const rfMesh = new THREE.Mesh(rfGeo, flangeMat);
            rfMesh.position.set(0, pipeRadius + branchHeight + 0.65, 0);
            this.scene.add(rfMesh);
            this.extraMeshes.push(rfMesh);

            const boltMat = new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.85 });
            const boltR = branchRadius * 1.32;
            for (let b = 0; b < 8; b++) {
                const bAngle = (b / 8) * Math.PI * 2;
                const boltGeo = new THREE.CylinderGeometry(0.12, 0.12, 0.8, 8);
                const boltMesh = new THREE.Mesh(boltGeo, boltMat);
                boltMesh.position.set(boltR * Math.cos(bAngle), pipeRadius + branchHeight + 0.35, boltR * Math.sin(bAngle));
                this.scene.add(boltMesh);
                this.extraMeshes.push(boltMesh);
            }

            // 3. Truly Curved 3D Donut Repad / Saddle Plate (semer: eksenel yarı-boy = r+ID)
            const rIn = branchRadius + 0.08;
            const rOut = (isSaddle && sadB.idScene !== null)
                ? (branchRadius + sadB.idScene) / 1.3
                : branchRadius * (isSaddle ? 2.3 : 1.95);
            const padGeo = this.createCurvedPadGeometryX(pipeRadius, padThickness, rIn, rOut, isSaddle);
            const padMat = new THREE.MeshStandardMaterial({
                // Fitting çeliği: dikiş mavisiyle karışmaması için gri-mavi ton
                color: 0x4a6582,
                metalness: 0.75,
                roughness: 0.30,
                side: THREE.DoubleSide
            });
            const padMesh = new THREE.Mesh(padGeo, padMat);
            this.scene.add(padMesh);
            this.extraMeshes.push(padMesh);

            // 4. Tell-Tale Weep Hole Boss (1/4" NPT Havalık / Kaçak Kontrol Deliği)
            const weepBossGeo = new THREE.CylinderGeometry(0.24, 0.24, 0.34, 16);
            const weepMat = new THREE.MeshStandardMaterial({ color: 0xd97706, metalness: 0.9, roughness: 0.25 });
            const weepBoss = new THREE.Mesh(weepBossGeo, weepMat);
            const weepPhi = Math.PI / 4;
            const weepR = (rIn + rOut) * 0.52;
            const weepX = weepR * Math.cos(weepPhi) * (isSaddle ? 1.3 : 1.0);
            const weepS = weepR * Math.sin(weepPhi);
            const weepTheta = weepS / pipeRadius;
            const weepY = (pipeRadius + padThickness + 0.10) * Math.cos(weepTheta);
            const weepZ = (pipeRadius + padThickness + 0.10) * Math.sin(weepTheta);
            weepBoss.position.set(weepX, weepY, weepZ);
            weepBoss.rotation.x = -weepTheta;
            this.scene.add(weepBoss);
            this.extraMeshes.push(weepBoss);

            const boreGeo = new THREE.CylinderGeometry(0.09, 0.09, 0.38, 12);
            const boreMat = new THREE.MeshStandardMaterial({ color: 0x020617, roughness: 0.95 });
            const bore = new THREE.Mesh(boreGeo, boreMat);
            bore.position.copy(weepBoss.position);
            bore.rotation.copy(weepBoss.rotation);
            this.scene.add(bore);
            this.extraMeshes.push(bore);

            // 5. Circular Outer Perimeter Fillet Weld (Fig B.8 sıra ②: semer dış çevre)
            const weldMat = new THREE.MeshStandardMaterial({
                color: 0x0284c7,
                metalness: 0.90,
                roughness: 0.20,
                emissive: 0x0ea5e9,
                emissiveIntensity: 0.80
            });
            const outerFilletGeo = this.createCurvedWeldRingX(pipeRadius, rOut, 0.28, isSaddle);
            const outerFillet = new THREE.Mesh(outerFilletGeo, weldMat);
            if (isSaddle) outerFillet.name = "weldSeq2";
            this.scene.add(outerFillet);
            this.extraMeshes.push(outerFillet);

            // 6. Circular Outer Temper Bead Pass on Carrier Pipe Toe
            const temperMat = new THREE.MeshStandardMaterial({
                color: 0xf59e0b,
                emissive: 0xd97706,
                emissiveIntensity: 0.95,
                metalness: 0.75,
                roughness: 0.20
            });
            const temperGeo = this.createCurvedWeldRingX(pipeRadius, rOut + 0.36, 0.16, isSaddle);
            const temperMesh = new THREE.Mesh(temperGeo, temperMat);
            this.scene.add(temperMesh);
            this.extraMeshes.push(temperMesh);

            // 7. Inner Fillet Weld (Pad to Branch Nozzle)
            const innerFilletGeo = new THREE.TorusGeometry(branchRadius + 0.12, 0.24, 16, 36);
            const innerFillet = new THREE.Mesh(innerFilletGeo, weldMat);
            innerFillet.rotation.x = Math.PI / 2;
            innerFillet.position.set(0, padRadius + 0.08, 0);
            this.scene.add(innerFillet);
            this.extraMeshes.push(innerFillet);

            // 7b. Saddle skirt collar up the branch (API 1104 Fig B.8 Reinforcing Saddle:
            // semer eteği branşman borusu üzerine uzanır; yaka + üst köşe kaynağı = sıra ③)
            if (isSaddle) {
                const skirtH = branchRadius * 1.35;
                const collarR = branchRadius + 0.24;
                const collarGeo = new THREE.CylinderGeometry(collarR, collarR * 1.04, skirtH, 32, 1, true);
                const collarMesh = new THREE.Mesh(collarGeo, padMat);
                collarMesh.name = "saddleSkirtCollar";
                collarMesh.position.set(0, pipeRadius + skirtH / 2 - 0.12, 0);
                this.scene.add(collarMesh);
                this.extraMeshes.push(collarMesh);
                const skirtTopGeo = new THREE.TorusGeometry(collarR, 0.14, 12, 36);
                const skirtTopMesh = new THREE.Mesh(skirtTopGeo, weldMat);
                skirtTopMesh.name = "saddleSkirtTopWeld";
                skirtTopMesh.userData.seq = "weldSeq3";
                skirtTopMesh.rotation.x = Math.PI / 2;
                skirtTopMesh.position.set(0, pipeRadius + skirtH - 0.12, 0);
                this.scene.add(skirtTopMesh);
                this.extraMeshes.push(skirtTopMesh);
                // Fig B.8 sıra ①: branşman oluk dikişi (eyer eğrisi — iki boru kesişimi)
                const grooveValidX = this.saddleCurveValidX(pipeRadius, branchRadius);
                const grooveGeo = grooveValidX
                    ? new THREE.TubeGeometry(this.branchSaddleCurveX(pipeRadius, branchRadius, 0.06), 64, 0.2, 12, true)
                    : new THREE.TorusGeometry(branchRadius + 0.05, 0.2, 12, 36);
                const grooveMesh = new THREE.Mesh(grooveGeo, weldMat);
                grooveMesh.name = "weldSeq1";
                if (!grooveValidX) {
                    grooveMesh.rotation.x = Math.PI / 2;
                    grooveMesh.position.set(0, pipeRadius + 0.06, 0);
                }
                this.scene.add(grooveMesh);
                this.extraMeshes.push(grooveMesh);
                // Fig B.8 sıra rozetleri ①②③ (① eğri dikiş üzerinde)
                const b1 = makeSeqBadgeSprite("1", "#065f46");
                if (grooveValidX) {
                    const bp = this.branchSaddlePointX(pipeRadius, branchRadius, Math.PI * 1.12, 0.75);
                    b1.position.copy(bp);
                } else {
                    b1.position.set(-(branchRadius + 1.0), pipeRadius + 0.4, 0);
                }
                const b2 = makeSeqBadgeSprite("2", "#0284c7");
                b2.position.set(rOut + 0.9, pipeRadius + 0.5, 0);
                const b3 = makeSeqBadgeSprite("3", "#b45309");
                b3.position.set(collarR + 0.8, pipeRadius + skirtH - 0.12, 0);
                [b1, b2, b3].forEach(b => { this.scene.add(b); this.extraMeshes.push(b); });
            }
            const pqrSeqLg = document.getElementById("pqr-seq-legend");
            if (pqrSeqLg) pqrSeqLg.classList.toggle("hidden", !isSaddle);

            // Labels
            const fittingName = isSaddle ? "Takviye Semeri (Saddle)" : "Dairesel Takviye Pedi (Donut Repad)";
            const topLabel = makeSpecimenLabelSprite(`${fittingName} (t_f = ${tfVal.toFixed(1)} mm)`, "#f59e0b");
            topLabel.position.set(0, pipeRadius + branchHeight + 2.0, 0);
            topLabel.scale.set(4.4, 0.85, 1.0);
            this.scene.add(topLabel);
            this.extraMeshes.push(topLabel);

            const weepLabel = makeSpecimenLabelSprite("1/4\" NPT Weep Hole (Havalık)", "#d97706", 14, true);
            weepLabel.position.set(weepX + 1.2, weepY + 0.8, weepZ + 0.4);
            weepLabel.scale.set(3.0, 0.65, 1.0);
            this.scene.add(weepLabel);
            this.extraMeshes.push(weepLabel);

            const tbLabel = makeSpecimenLabelSprite("Temper Bead (Tavlama)", "#fbbf24", 16, true);
            tbLabel.position.set(-rOut - 1.2, pipeRadius + 1.4, 0);
            tbLabel.scale.set(3.0, 0.7, 1.0);
            this.scene.add(tbLabel);
            this.extraMeshes.push(tbLabel);
        }
    }

    buildPipeCoupon() {
        const pipeRadius = this._pipeRadius || 6.0;
        const pipeLength = 17.0;
        this._pipeRadius = pipeRadius;

        // Steel Pipe Cylinder - Brushed Carbon Steel
        const pipeGeo = new THREE.CylinderGeometry(pipeRadius, pipeRadius, pipeLength, 48, 1, true);
        const pipeMat = new THREE.MeshStandardMaterial({
            color: 0x64748b,
            metalness: 0.70,
            roughness: 0.32,
            side: THREE.DoubleSide
        });
        this.pipeMesh = new THREE.Mesh(pipeGeo, pipeMat);
        this.pipeMesh.rotation.z = Math.PI / 2;
        this.scene.add(this.pipeMesh);

        // Circumferential Weld Seam (Middle Ring)
        const weldGeo = new THREE.TorusGeometry(pipeRadius + 0.1, 0.45, 16, 48);
        const weldMat = new THREE.MeshStandardMaterial({
            color: 0x0284c7,
            metalness: 0.90,
            roughness: 0.20,
            emissive: 0x0ea5e9,
            emissiveIntensity: 0.80
        });
        this.weldBead = new THREE.Mesh(weldGeo, weldMat);
        this.weldBead.rotation.y = Math.PI / 2;
        this.scene.add(this.weldBead);

        // 4 Ana Saat Kadranı Referansı (12:00 / 03:00 / 06:00 / 09:00)
        const topMarkerGeo = new THREE.ConeGeometry(0.35, 0.9, 8);
        const topMarkerMat = new THREE.MeshBasicMaterial({ color: 0xdc2626 });
        const topMarker = new THREE.Mesh(topMarkerGeo, topMarkerMat);
        topMarker.position.set(0, pipeRadius + 1.2, 0);
        topMarker.rotation.z = Math.PI;
        this.scene.add(topMarker);
        this.extraMeshes.push(topMarker);

        [
            { text: "12:00 (Tepe)", color: "#dc2626", y: pipeRadius + 2.2, z: 0 },
            { text: "03:00 (Yan)", color: "#f59e0b", y: 0, z: pipeRadius + 1.8 },
            { text: "06:00 (Dip)", color: "#64748b", y: -(pipeRadius + 1.8), z: 0 },
            { text: "09:00 (Yan)", color: "#f59e0b", y: 0, z: -(pipeRadius + 1.8) },
        ].forEach(ref => {
            const sp = makeSpecimenLabelSprite(ref.text, ref.color, 18, true);
            sp.position.set(0, ref.y, ref.z);
            sp.scale.set(2.6, 0.65, 1.0);
            this.scene.add(sp);
            this.extraMeshes.push(sp);
        });
    }

    buildPlateCoupon() {
        const group = new THREE.Group();
        const plateW = 14.0;
        const plateL = 20.0;
        const plateT = 0.8;

        // Plate Left Half - Brushed Carbon Steel
        const halfGeo = new THREE.BoxGeometry(plateW / 2 - 0.2, plateT, plateL);
        const plateMat = new THREE.MeshStandardMaterial({
            color: 0x64748b,
            metalness: 0.70,
            roughness: 0.32
        });

        const leftPlate = new THREE.Mesh(halfGeo, plateMat);
        leftPlate.position.set(-plateW / 4 - 0.15, 0, 0);
        group.add(leftPlate);

        // Plate Right Half
        const rightPlate = new THREE.Mesh(halfGeo, plateMat);
        rightPlate.position.set(plateW / 4 + 0.15, 0, 0);
        group.add(rightPlate);

        // Central Weld Seam Bead (Longitudinal along Z)
        const weldGeo = new THREE.BoxGeometry(0.7, plateT + 0.2, plateL);
        const weldMat = new THREE.MeshStandardMaterial({
            color: 0x0284c7,
            metalness: 0.90,
            roughness: 0.20,
            emissive: 0x0ea5e9,
            emissiveIntensity: 0.80
        });
        const weldBead = new THREE.Mesh(weldGeo, weldMat);
        group.add(weldBead);

        // Run-off Discard Tabs (Top & Bottom Discard Edges)
        const tabGeo = new THREE.BoxGeometry(plateW + 1.5, plateT + 0.05, 0.4);
        const tabMat = new THREE.MeshBasicMaterial({ color: 0x64748b });
        const topTab = new THREE.Mesh(tabGeo, tabMat);
        topTab.position.set(0, 0, plateL / 2);
        group.add(topTab);

        const btmTab = new THREE.Mesh(tabGeo, tabMat);
        btmTab.position.set(0, 0, -plateL / 2);
        group.add(btmTab);

        this.plateMesh = group;
        this.scene.add(this.plateMesh);
    }

    // Build empty cutout cavity on the coupon seam left behind by an extracted specimen
    createCavityMesh(sp, rad, pipeRadius) {
        const typeStr = (sp.type || "").toLowerCase();
        const shapeType = sp.shape_type || (typeStr.includes("tensile") ? "tensile" : "");

        if (this.productForm === "plate") {
            const cavityGeo = new THREE.BoxGeometry(2.4, 0.5, 1.2);
            const cavityMat = new THREE.MeshStandardMaterial({
                color: 0x030712,
                roughness: 0.9,
                metalness: 0.1
            });
            const mesh = new THREE.Mesh(cavityGeo, cavityMat);
            const edges = new THREE.LineSegments(
                new THREE.EdgesGeometry(cavityGeo),
                new THREE.LineBasicMaterial({ color: 0x38bdf8, linewidth: 1.5 })
            );
            mesh.add(edges);
            return mesh;
        } else {
            const isFullSec = (shapeType === "full_section_tensile" || typeStr.includes("tam kesit") || typeStr.includes("full_section"));
            const cavityGeo = isFullSec ? new THREE.BoxGeometry(2.8, 1.0, 1.0) : new THREE.BoxGeometry(2.4, 0.45, 0.9);
            const cavityMat = new THREE.MeshStandardMaterial({
                color: 0x030712,
                roughness: 0.9,
                metalness: 0.1
            });
            const mesh = new THREE.Mesh(cavityGeo, cavityMat);
            const edges = new THREE.LineSegments(
                new THREE.EdgesGeometry(cavityGeo),
                new THREE.LineBasicMaterial({ color: isFullSec ? 0x10b981 : 0x38bdf8, linewidth: 1.5 })
            );
            mesh.add(edges);
            return mesh;
        }
    }

    _specimenScale(sp) {
        const dims = (sp && sp.dimensions) ? sp.dimensions : {};
        const t = parseFloat(dims.thickness_mm);
        const w = parseFloat(dims.width_mm || dims.reduced_width_mm);
        const sT = (!isNaN(t) && t > 0) ? Math.max(0.65, Math.min(1.65, t / 10.0)) : 1.0;
        const sW = (!isNaN(w) && w > 0) ? Math.max(0.65, Math.min(1.55, w / 25.4)) : 1.0;
        return { x: 1.0, y: sT, z: sW };
    }

    createSpecimenMesh(sp) {
        const group = new THREE.Group();
        const typeStr = (sp.type || "").toLowerCase();
        const shapeType = sp.shape_type || (typeStr.includes("tensile") ? "tensile" : typeStr.includes("nick") ? "nick_break" : "bend");
        const colHex = sp.color || '#10b981';

        const modelGroup = new THREE.Group();
        let mainMesh = null;

        if (shapeType === "full_section_tensile" || typeStr.includes("tam kesit") || typeStr.includes("full_section")) {
            // Authentic Small OD Tubular Pipe Specimen (API 1104 §5.6.2.2)
            const rOuter = 0.50, rInner = 0.36, len = 2.6;
            const tubeGeo = new THREE.CylinderGeometry(rOuter, rOuter, len, 32, 1, true);
            const tubeMat = new THREE.MeshStandardMaterial({
                color: 0x10b981,
                metalness: 0.85,
                roughness: 0.25,
                side: THREE.DoubleSide
            });
            mainMesh = new THREE.Mesh(tubeGeo, tubeMat);
            mainMesh.rotation.z = Math.PI / 2;
            modelGroup.add(mainMesh);

            // Center Circumferential Weld Seam
            const weldGeo = new THREE.TorusGeometry(rOuter + 0.04, 0.08, 16, 32);
            const weldMat = new THREE.MeshStandardMaterial({ color: 0xdc2626, metalness: 0.9, roughness: 0.2 });
            const weld = new THREE.Mesh(weldGeo, weldMat);
            weld.rotation.y = Math.PI / 2;
            modelGroup.add(weld);

            // Snug-fitting Steel Grip Plugs (API 1104 §5.6.2.2)
            const plugGeo = new THREE.CylinderGeometry(rInner - 0.01, rInner - 0.01, 0.65, 16);
            const plugMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.9, roughness: 0.3 });
            const leftPlug = new THREE.Mesh(plugGeo, plugMat);
            leftPlug.rotation.z = Math.PI / 2;
            leftPlug.position.x = -len / 2 + 0.32;
            modelGroup.add(leftPlug);

            const rightPlug = leftPlug.clone();
            rightPlug.position.x = len / 2 - 0.32;
            modelGroup.add(rightPlug);

        } else if (shapeType === "tensile" || typeStr.includes("tensile") || typeStr.includes("çekme")) {
            // Authentic Dog-Bone (Reduced Section) Geometry (API 1104 Fig. 4/5, ASME QW-462.1)
            const shape = new THREE.Shape();
            shape.moveTo(-1.4, -0.45);
            shape.lineTo(-0.75, -0.45);
            shape.quadraticCurveTo(-0.5, -0.45, -0.4, -0.25);
            shape.lineTo(0.4, -0.25);
            shape.quadraticCurveTo(0.5, -0.45, 0.75, -0.45);
            shape.lineTo(1.4, -0.45);
            shape.lineTo(1.4, 0.45);
            shape.lineTo(0.75, 0.45);
            shape.quadraticCurveTo(0.5, 0.45, 0.4, 0.25);
            shape.lineTo(-0.4, 0.25);
            shape.quadraticCurveTo(-0.5, 0.45, -0.75, 0.45);
            shape.lineTo(-1.4, 0.45);
            shape.closePath();

            const extrudeSettings = { depth: 0.35, bevelEnabled: true, bevelSegments: 2, steps: 1, bevelSize: 0.03, bevelThickness: 0.03 };
            const geo = new THREE.ExtrudeGeometry(shape, extrudeSettings);
            geo.center();
            const mat = new THREE.MeshStandardMaterial({ color: 0x10b981, metalness: 0.8, roughness: 0.25 });
            mainMesh = new THREE.Mesh(geo, mat);
            modelGroup.add(mainMesh);

            // Center Weld Seam transverse line
            const weldGeo = new THREE.BoxGeometry(0.18, 0.54, 0.42);
            const weldMat = new THREE.MeshStandardMaterial({ color: 0xdc2626, metalness: 0.9, roughness: 0.2 });
            const weld = new THREE.Mesh(weldGeo, weldMat);
            modelGroup.add(weld);

            modelGroup.rotation.x = -Math.PI / 2;

        } else if (shapeType === "nick_break" || typeStr.includes("nick") || typeStr.includes("kırılma")) {
            // Authentic Notched Nick-Break Coupon (API 1104 Fig. 6)
            const shape = new THREE.Shape();
            shape.moveTo(-1.3, -0.42);
            shape.lineTo(-0.1, -0.42);
            shape.lineTo(0, -0.24); // 1.6mm V-notch
            shape.lineTo(0.1, -0.42);
            shape.lineTo(1.3, -0.42);
            shape.lineTo(1.3, 0.42);
            shape.lineTo(0.1, 0.42);
            shape.lineTo(0, 0.24); // Opposite 1.6mm V-notch
            shape.lineTo(-0.1, 0.42);
            shape.lineTo(-1.3, 0.42);
            shape.closePath();

            const geo = new THREE.ExtrudeGeometry(shape, { depth: 0.35, bevelEnabled: true, bevelSize: 0.02, bevelThickness: 0.02 });
            geo.center();
            const mat = new THREE.MeshStandardMaterial({ color: 0xf59e0b, metalness: 0.75, roughness: 0.3 });
            mainMesh = new THREE.Mesh(geo, mat);
            modelGroup.add(mainMesh);

            // Notch root indicator (red stress-riser line)
            const notchGeo = new THREE.BoxGeometry(0.12, 0.50, 0.40);
            const notchMat = new THREE.MeshStandardMaterial({ color: 0xdc2626, emissive: 0x991b1b, emissiveIntensity: 0.5 });
            const notch = new THREE.Mesh(notchGeo, notchMat);
            modelGroup.add(notch);

            modelGroup.rotation.x = -Math.PI / 2;

        } else if (shapeType === "charpy_cvn" || typeStr.includes("charpy") || typeStr.includes("darbe")) {
            // Authentic Charpy V-Notch Prism (10x10x55mm with 45° 2mm notch)
            const shape = new THREE.Shape();
            shape.moveTo(-1.4, -0.3);
            shape.lineTo(-0.08, -0.3);
            shape.lineTo(0, -0.16); // 45° V-notch
            shape.lineTo(0.08, -0.3);
            shape.lineTo(1.4, -0.3);
            shape.lineTo(1.4, 0.3);
            shape.lineTo(-1.4, 0.3);
            shape.closePath();

            const geo = new THREE.ExtrudeGeometry(shape, { depth: 0.6, bevelEnabled: false });
            geo.center();
            const mat = new THREE.MeshStandardMaterial({ color: 0xf43f5e, metalness: 0.8, roughness: 0.25 });
            mainMesh = new THREE.Mesh(geo, mat);
            modelGroup.add(mainMesh);

            // 3-Bar Bundle indication for CVN set (3 çubuklu standart set)
            const barTop = mainMesh.clone();
            barTop.position.z += 0.36;
            barTop.scale.set(0.88, 0.88, 0.88);
            modelGroup.add(barTop);

            const barBtm = mainMesh.clone();
            barBtm.position.z -= 0.36;
            barBtm.scale.set(0.88, 0.88, 0.88);
            modelGroup.add(barBtm);

            modelGroup.rotation.x = -Math.PI / 2;

        } else if (shapeType === "macro_hardness" || typeStr.includes("macro") || typeStr.includes("hardness") || typeStr.includes("makro") || typeStr.includes("sertlik")) {
            // Enine dağlama kesiti (Makro & Vickers HV10)
            const geo = new THREE.BoxGeometry(1.9, 0.45, 0.95);
            const mat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.8, roughness: 0.25 });
            mainMesh = new THREE.Mesh(geo, mat);
            modelGroup.add(mainMesh);
            const weldGeo = new THREE.BoxGeometry(0.45, 0.48, 0.98);
            const weldMat = new THREE.MeshStandardMaterial({ color: 0xd97706, emissive: 0x78350f, emissiveIntensity: 0.25 });
            modelGroup.add(new THREE.Mesh(weldGeo, weldMat));

        } else if (shapeType === "ctod" || typeStr.includes("ctod")) {
            // B×2B SENB CTOD kırılma mekaniği numunesi
            const shape = new THREE.Shape();
            shape.moveTo(-1.8, -0.65);
            shape.lineTo(-0.14, -0.65);
            shape.lineTo(0, 0.05);
            shape.lineTo(0.14, -0.65);
            shape.lineTo(1.8, -0.65);
            shape.lineTo(1.8, 0.65);
            shape.lineTo(-1.8, 0.65);
            shape.closePath();
            const geo = new THREE.ExtrudeGeometry(shape, { depth: 0.55, bevelEnabled: false });
            geo.center();
            const mat = new THREE.MeshStandardMaterial({ color: 0x14b8a6, metalness: 0.82, roughness: 0.22 });
            mainMesh = new THREE.Mesh(geo, mat);
            modelGroup.add(mainMesh);
            modelGroup.rotation.x = -Math.PI / 2;

        } else if (shapeType === "discard" || typeStr.includes("discard") || typeStr.includes("atık")) {
            // Discard End Tab
            const geo = new THREE.BoxGeometry(2.4, 0.45, 0.35);
            const mat = new THREE.MeshStandardMaterial({ color: 0x64748b, metalness: 0.5, roughness: 0.7 });
            mainMesh = new THREE.Mesh(geo, mat);
            modelGroup.add(mainMesh);

            modelGroup.rotation.x = -Math.PI / 2;

        } else {
            // Authentic Rounded-Edge Bending Coupon (Root, Face, Side) (API 1104 Fig. 7-9, ASME QW-462.2)
            const isSide = typeStr.includes("side") || typeStr.includes("yan");
            const isFace = typeStr.includes("face") || typeStr.includes("yüz");
            const w = 2.4, h = isSide ? 0.45 : 0.75, r = 0.12;

            const shape = new THREE.Shape();
            shape.moveTo(-w/2 + r, -h/2);
            shape.lineTo(w/2 - r, -h/2);
            shape.quadraticCurveTo(w/2, -h/2, w/2, -h/2 + r);
            shape.lineTo(w/2, h/2 - r);
            shape.quadraticCurveTo(w/2, h/2, w/2 - r, h/2);
            shape.lineTo(-w/2 + r, h/2);
            shape.quadraticCurveTo(-w/2, h/2, -w/2, h/2 - r);
            shape.lineTo(-w/2, -h/2 + r);
            shape.quadraticCurveTo(-w/2, -h/2, -w/2 + r, -h/2);

            const geo = new THREE.ExtrudeGeometry(shape, { depth: isSide ? 0.7 : 0.38, bevelEnabled: false });
            geo.center();
            const bendCol = isSide ? 0x6366f1 : (isFace ? 0x8b5cf6 : 0x0284c7);
            const mat = new THREE.MeshStandardMaterial({ color: bendCol, metalness: 0.8, roughness: 0.3 });
            mainMesh = new THREE.Mesh(geo, mat);
            modelGroup.add(mainMesh);

            // Center Weld Seam
            const weldGeo = new THREE.BoxGeometry(0.2, h + 0.04, isSide ? 0.72 : 0.40);
            const weldMat = new THREE.MeshStandardMaterial({ color: 0xdc2626, metalness: 0.9, roughness: 0.3 });
            const weld = new THREE.Mesh(weldGeo, weldMat);
            modelGroup.add(weld);

            modelGroup.rotation.x = -Math.PI / 2;
        }

        // Orantılı kalınlık/genişlik ölçeklemesi (t ve width_mm bazlı)
        const sc = this._specimenScale(sp);
        modelGroup.scale.set(sc.x, sc.y, sc.z);

        // Attach specimen data to mesh for raycasting click
        if (mainMesh) {
            mainMesh.userData = { specimen: sp };
        }
        group.add(modelGroup);

        // 3D Floating Clock & Type Sprite
        const badgeText = `${sp.clock || ''} - ${sp.type || 'Numune'}`;
        const sprite = makeSpecimenLabelSprite(badgeText, colHex);
        sprite.position.y = 1.05;
        group.add(sprite);

        // 3D CAD Dimension Callout Sprite (L x W x t)
        const dimStr = (sp.dimensions && sp.dimensions.display_str) ? sp.dimensions.display_str : `${sp.type}`;
        const dimSprite = makeSpecimenLabelSprite(`Ölçü: ${dimStr}`, "#f59e0b", 17, true);
        dimSprite.position.y = -0.95;
        dimSprite.visible = this.showDimensions;
        group.add(dimSprite);

        return group;
    }

    updateSpecimens(specimens) {
        // Clean previous specimen meshes, cavities, guide lines, and dimension sprites
        const disp = window.disposeObject3D || function () {};
        this.specimenMeshes.forEach(m => { disp(m); this.scene.remove(m); });
        this.cavityMeshes.forEach(c => { disp(c); this.scene.remove(c); });
        this.guideLines.forEach(l => { disp(l); this.scene.remove(l); });
        this.dimensionSprites.forEach(s => { disp(s); this.scene.remove(s); });
        this.specimenMeshes = [];
        this.cavityMeshes = [];
        this.guideLines = [];
        this.dimensionSprites = [];
        this.specimenData = specimens || [];
        this.isExploded = false;
        this.explosionProgress = 0.0;
        this.targetProgress = 0.0;

        const count = this.specimenData.length;
        if (count === 0) return;

        if (this.productForm === "plate") {
            this.layoutPlateSpecimens();
        } else {
            this.layoutPipeSpecimens();
        }
    }

    layoutPipeSpecimens() {
        const isHotTap = this.manufacturingType === "hot_tap";
        const pipeRadius = this._pipeRadius || 6.0;

        if (!isHotTap) {
            // Standard Pipe Girth Weld Coupon (API 1104 Fig. 3 / ASME QW-463.1(d)(e))
            this.specimenData.forEach((sp) => {
                const rad = (sp.angle_deg * Math.PI) / 180.0;
                const isCoupon2 = sp.coupon_index === 2 || String(sp.shape_type || "").toLowerCase() === "full_section_tensile";
                const x = isCoupon2 ? 11.3 : 0;
                const y = isCoupon2 ? 0 : Math.cos(rad) * pipeRadius;
                const z = isCoupon2 ? 0 : Math.sin(rad) * pipeRadius;

                // 1. Cutout Cavity Mesh at base position on the pipe
                const cavity = this.createCavityMesh(sp, rad, pipeRadius);
                cavity.position.set(x, y, z);
                cavity.rotation.x = isCoupon2 ? 0 : -rad;
                this.scene.add(cavity);
                this.cavityMeshes.push(cavity);

                // 2. Specimen Mesh Group
                const group = this.createSpecimenMesh(sp);
                group.position.set(x, y, z);
                group.rotation.x = isCoupon2 ? 0 : -rad;

                // Exploded target position: radial outward by 7.2 units (Kupon #2 eksenel sağa açılır)
                const expDistance = 7.2;
                const expX = isCoupon2 ? x + 3.5 : x;
                const expY = isCoupon2 ? y + 3.0 : Math.cos(rad) * (pipeRadius + expDistance);
                const expZ = isCoupon2 ? z : Math.sin(rad) * (pipeRadius + expDistance);
                const explodedPos = new THREE.Vector3(expX, expY, expZ);

                group.userData = {
                    specimen: sp,
                    basePos: new THREE.Vector3(x, y, z),
                    explodedPos: explodedPos,
                    currentProgress: 0.0
                };

                this.scene.add(group);
                this.specimenMeshes.push(group);

                // 3. Radial Dashed Extraction Trajectory Line
                const lineGeo = new THREE.BufferGeometry().setFromPoints([
                    new THREE.Vector3(x, y, z),
                    new THREE.Vector3(x, y, z)
                ]);
                const lineMat = new THREE.LineDashedMaterial({
                    color: sp.color ? new THREE.Color(sp.color) : 0x38bdf8,
                    dashSize: 0.35,
                    gapSize: 0.22,
                    linewidth: 2,
                    transparent: true,
                    opacity: 0.85
                });
                const line = new THREE.Line(lineGeo, lineMat);
                line.computeLineDistances();
                line.visible = false;
                this.scene.add(line);
                this.guideLines.push(line);
            });
            return;
        }

        // ==========================================
        // HOT TAP FITTINGS (API 1104 Annex B / ASME B31.8)
        // ==========================================
        const fit = this.hotTapFitting || "split_tee";
        const tfVal = this.fittingThicknessMm || 9.5;
        const tfScale = Math.max(0.4, Math.min(2.2, tfVal / 9.5));
        const sleeveThickness = 0.55 * tfScale;
        const sleeveRadius = pipeRadius + sleeveThickness;
        const sleeveLength = 10.0;

        if (fit === "reinforcement_pad" || fit === "saddle") {
            // REINFORCEMENT PAD & SADDLE
            // All specimens extracted along the branch perimeter on top of the carrier pipe
            const isSaddle = (fit === "saddle");
            const sadS = this.saddleDims3D(pipeRadius, 0.46);
            const branchRadius = sadS.branchR;
            const rOut = (isSaddle && sadS.idScene !== null)
                ? (branchRadius + sadS.idScene) / 1.3
                : branchRadius * (isSaddle ? 2.3 : 1.95);
            const padThickness = 0.55 * tfScale;

            this.specimenData.forEach((sp, idx) => {
                const angleDeg = (sp.angle_deg != null) ? sp.angle_deg : (idx * 30);
                const phi = (angleDeg * Math.PI) / 180.0;
                const xOffset = isSaddle ? 1.3 : 1.0;
                const x = rOut * Math.cos(phi) * xOffset;
                const s = rOut * Math.sin(phi);
                const theta = s / pipeRadius;
                const y = (pipeRadius + padThickness + 0.12) * Math.cos(theta);
                const z = (pipeRadius + padThickness + 0.12) * Math.sin(theta);

                // Cavity
                const cavity = this.createCavityMesh(sp, theta, pipeRadius);
                cavity.position.set(x, y, z);
                cavity.rotation.x = -theta;
                cavity.rotation.y = -phi + Math.PI / 2;
                this.scene.add(cavity);
                this.cavityMeshes.push(cavity);

                // Specimen
                const group = this.createSpecimenMesh(sp);
                group.position.set(x, y, z);
                group.rotation.x = -theta;
                group.rotation.y = -phi + Math.PI / 2;

                // Exploded target: radiates outward from branch and lifts in +Y
                const expX = x * 2.2;
                const expZ = z * 2.2;
                const expY = y + 5.5;
                const explodedPos = new THREE.Vector3(expX, expY, expZ);

                group.userData = {
                    specimen: sp,
                    basePos: new THREE.Vector3(x, y, z),
                    explodedPos: explodedPos,
                    currentProgress: 0.0
                };

                this.scene.add(group);
                this.specimenMeshes.push(group);

                // Guide line
                const lineGeo = new THREE.BufferGeometry().setFromPoints([
                    new THREE.Vector3(x, y, z),
                    new THREE.Vector3(x, y, z)
                ]);
                const lineMat = new THREE.LineDashedMaterial({
                    color: sp.color ? new THREE.Color(sp.color) : 0x38bdf8,
                    dashSize: 0.35,
                    gapSize: 0.22,
                    linewidth: 2,
                    transparent: true,
                    opacity: 0.85
                });
                const line = new THREE.Line(lineGeo, lineMat);
                line.computeLineDistances();
                line.visible = false;
                this.scene.add(line);
                this.guideLines.push(line);
            });

        } else {
            // SLEEVE FITTINGS: split_tee, full_encirclement_sleeve (Type B), reinforcing_sleeve (Type A)
            const isTypeA = (fit === "reinforcing_sleeve");

            // Separate specimens into Fillet and Longitudinal
            const filletSpecs = [];
            const longSpecs = [];

            this.specimenData.forEach((sp) => {
                const seam = (sp.weld_seam || "").toLowerCase();
                const spTypeLow = (sp.type || "").toLowerCase();
                const spIdLow = (sp.id || "").toLowerCase();
                const isFillet = !isTypeA && (seam === "fillet_ring" || (!seam && (spTypeLow.includes("köşe") || spTypeLow.includes("temper") || spIdLow.includes("cf") || spTypeLow.includes("makro"))));
                if (isFillet) {
                    filletSpecs.push(sp);
                } else {
                    longSpecs.push(sp);
                }
            });

            // Layout 1: Circumferential Fillet Welds (6 on Left Ring x = -sleeveLength / 2, 6 on Right Ring x = +sleeveLength / 2)
            filletSpecs.forEach((sp, idx) => {
                const isLeftRing = (idx < Math.ceil(filletSpecs.length / 2));
                const xRing = isLeftRing ? -sleeveLength / 2 : sleeveLength / 2;
                const ringIdx = isLeftRing ? idx : (idx - Math.ceil(filletSpecs.length / 2));
                const ringTotal = isLeftRing ? Math.ceil(filletSpecs.length / 2) : (filletSpecs.length - Math.ceil(filletSpecs.length / 2));
                
                const angleDeg = (sp.angle_deg != null) ? sp.angle_deg : (ringIdx * (360 / Math.max(ringTotal, 1)));
                const rad = (angleDeg * Math.PI) / 180.0;
                const x = xRing;
                const y = Math.cos(rad) * sleeveRadius;
                const z = Math.sin(rad) * sleeveRadius;

                // Cavity
                const cavity = this.createCavityMesh(sp, rad, sleeveRadius);
                cavity.position.set(x, y, z);
                cavity.rotation.x = -rad;
                this.scene.add(cavity);
                this.cavityMeshes.push(cavity);

                // Specimen
                const group = this.createSpecimenMesh(sp);
                group.position.set(x, y, z);
                group.rotation.x = -rad;
                group.rotation.y = isLeftRing ? -0.2 : 0.2;

                const expDistance = 6.0;
                const expY = Math.cos(rad) * (sleeveRadius + expDistance);
                const expZ = Math.sin(rad) * (sleeveRadius + expDistance);
                const expX = x + (isLeftRing ? -3.5 : 3.5);
                const explodedPos = new THREE.Vector3(expX, expY, expZ);

                group.userData = {
                    specimen: sp,
                    basePos: new THREE.Vector3(x, y, z),
                    explodedPos: explodedPos,
                    currentProgress: 0.0
                };

                this.scene.add(group);
                this.specimenMeshes.push(group);

                // Guide line
                const lineGeo = new THREE.BufferGeometry().setFromPoints([
                    new THREE.Vector3(x, y, z),
                    new THREE.Vector3(x, y, z)
                ]);
                const lineMat = new THREE.LineDashedMaterial({
                    color: sp.color ? new THREE.Color(sp.color) : 0x38bdf8,
                    dashSize: 0.35,
                    gapSize: 0.22,
                    linewidth: 2,
                    transparent: true,
                    opacity: 0.85
                });
                const line = new THREE.Line(lineGeo, lineMat);
                line.computeLineDistances();
                line.visible = false;
                this.scene.add(line);
                this.guideLines.push(line);
            });

            // Layout 2: Longitudinal Seams (4 on Seam 1 z = +sleeveRadius, 4 on Seam 2 z = -sleeveRadius)
            const seam1Specs = [];
            const seam2Specs = [];
            longSpecs.forEach((sp, idx) => {
                if (sp.angle_deg === 270 || (sp.angle_deg == null && idx >= longSpecs.length / 2)) {
                    seam2Specs.push(sp);
                } else {
                    seam1Specs.push(sp);
                }
            });

            const placeLongSeam = (specs, seamZ, zExplodeDir) => {
                const count = specs.length;
                const xSpan = sleeveLength * 0.76;
                specs.forEach((sp, i) => {
                    const x = -xSpan / 2 + (i + 0.5) * (xSpan / Math.max(count, 1));
                    const y = 0;
                    const z = seamZ;

                    // Cavity
                    const cavity = this.createCavityMesh(sp, 0, sleeveRadius);
                    cavity.position.set(x, y, z);
                    cavity.rotation.y = Math.PI / 2;
                    this.scene.add(cavity);
                    this.cavityMeshes.push(cavity);

                    // Specimen
                    const group = this.createSpecimenMesh(sp);
                    group.position.set(x, y, z);
                    group.rotation.y = Math.PI / 2;

                    const expX = x;
                    const expY = 1.2;
                    const expZ = z + zExplodeDir * 7.5;
                    const explodedPos = new THREE.Vector3(expX, expY, expZ);

                    group.userData = {
                        specimen: sp,
                        basePos: new THREE.Vector3(x, y, z),
                        explodedPos: explodedPos,
                        currentProgress: 0.0
                    };

                    this.scene.add(group);
                    this.specimenMeshes.push(group);

                    // Guide line
                    const lineGeo = new THREE.BufferGeometry().setFromPoints([
                        new THREE.Vector3(x, y, z),
                        new THREE.Vector3(x, y, z)
                    ]);
                    const lineMat = new THREE.LineDashedMaterial({
                        color: sp.color ? new THREE.Color(sp.color) : 0x38bdf8,
                        dashSize: 0.35,
                        gapSize: 0.22,
                        linewidth: 2,
                        transparent: true,
                        opacity: 0.85
                    });
                    const line = new THREE.Line(lineGeo, lineMat);
                    line.computeLineDistances();
                    line.visible = false;
                    this.scene.add(line);
                    this.guideLines.push(line);
                });
            };

            placeLongSeam(seam1Specs, sleeveRadius, 1.0);  // Seam 1 at +Z (03:00)
            placeLongSeam(seam2Specs, -sleeveRadius, -1.0); // Seam 2 at -Z (09:00)
        }
    }

    layoutPlateSpecimens() {
        const plateL = 18.0;
        const count = this.specimenData.length;
        const spacing = plateL / Math.max(count - 1, 1);

        this.specimenData.forEach((sp, idx) => {
            const z = -plateL / 2 + idx * spacing;
            const x = 0;
            const y = 0.5;

            // Cutout Cavity
            const cavity = this.createCavityMesh(sp, 0, 0);
            cavity.position.set(x, y, z);
            this.scene.add(cavity);
            this.cavityMeshes.push(cavity);

            // Specimen Group
            const group = this.createSpecimenMesh(sp);
            group.position.set(x, y, z);

            // Alternate explosion left (-X) and right (+X) and up (+Y)
            const dir = (idx % 2 === 0) ? 1 : -1;
            const expX = x + dir * 8.5;
            const expY = y + 2.5;
            const expZ = z;
            const explodedPos = new THREE.Vector3(expX, expY, expZ);

            group.userData = {
                specimen: sp,
                basePos: new THREE.Vector3(x, y, z),
                explodedPos: explodedPos,
                currentProgress: 0.0
            };

            this.scene.add(group);
            this.specimenMeshes.push(group);

            // Guide line
            const lineGeo = new THREE.BufferGeometry().setFromPoints([
                new THREE.Vector3(x, y, z),
                new THREE.Vector3(x, y, z)
            ]);
            const lineMat = new THREE.LineDashedMaterial({
                color: sp.color ? new THREE.Color(sp.color) : 0x38bdf8,
                dashSize: 0.35,
                gapSize: 0.22,
                linewidth: 2,
                transparent: true,
                opacity: 0.85
            });
            const line = new THREE.Line(lineGeo, lineMat);
            line.computeLineDistances();
            line.visible = false;
            this.scene.add(line);
            this.guideLines.push(line);
        });
    }

    toggleExplode() {
        this.isExploded = !this.isExploded;
        this.targetProgress = this.isExploded ? 1.0 : 0.0;
        return this.isExploded;
    }

    setExplosionProgress(val) {
        // Direct scrubber control (0.0 to 1.0)
        this.targetProgress = Math.max(0.0, Math.min(1.0, val));
        this.isExploded = (this.targetProgress > 0.05);
    }

    toggleDimensions() {
        this.showDimensions = !this.showDimensions;
        this.specimenMeshes.forEach(grp => {
            grp.children.forEach(c => {
                if (c.isSprite && c.material.map && c.position.y < 0) {
                    c.visible = this.showDimensions;
                }
            });
        });
        return this.showDimensions;
    }

    resetCamera() {
        this.scene.rotation.set(0, 0, 0);
        const target = this.centerTarget || new THREE.Vector3(0, 0, 0);
        this.camera.position.set(target.x, target.y + 16, target.z + 34);
        this.camera.lookAt(target);
    }

    toggleSection() {
        // Yarım kesit: kameraya bakan yarıyı klibaj düzlemiyle kesip iç yapıyı
        // (katman halkaları + cidar kesiti) açar.
        if (!this.renderer || !window.THREE) return this.sectionMode;
        this.sectionMode = !this.sectionMode;
        if (this.sectionMode) {
            this.sectionPlane = new THREE.Plane(new THREE.Vector3(0, 0, -1), 0.0);
            this.renderer.clippingPlanes = [this.sectionPlane];
        } else {
            this.renderer.clippingPlanes = [];
        }
        return this.sectionMode;
    }

    animate() {
        this.animationId = requestAnimationFrame(this.animate);
        // Görünmeyen sekme/canvas için render ve ağır güncellemeleri atla (GPU/CPU tasarrufu).
        if (document.hidden) return;
        if (this.container && (this.container.clientWidth === 0 || this.container.clientHeight === 0)) return;

        // Smoothly interpolate towards targetProgress
        const speed = 0.09;
        this.explosionProgress += (this.targetProgress - this.explosionProgress) * speed;

        this.specimenMeshes.forEach((m, idx) => {
            m.userData.currentProgress = this.explosionProgress;
            m.position.lerpVectors(m.userData.basePos, m.userData.explodedPos, this.explosionProgress);

            // Update Trajectory Guide Line
            const line = this.guideLines[idx];
            if (line) {
                const posAttr = line.geometry.attributes.position;
                posAttr.setXYZ(1, m.position.x, m.position.y, m.position.z);
                posAttr.needsUpdate = true;
                line.computeLineDistances();
                line.visible = (this.explosionProgress > 0.04);
            }
        });

        // Gentle auto-rotation when at rest and not exploded
        if (this.explosionProgress < 0.02) {
            this.scene.rotation.y += 0.002;
        }

        if (this.camera) {
            this.camera.lookAt(this.centerTarget || new THREE.Vector3(0, 0, 0));
        }

        this.renderer.render(this.scene, this.camera);
    }

    highlightType(targetType) {
        if (!this.specimenMeshes) return;
        if (!targetType) {
            this.specimenMeshes.forEach(grp => {
                grp.traverse(child => {
                    if (child.isMesh && child.material) {
                        child.material.transparent = false;
                        child.material.opacity = 1.0;
                    }
                    if (child.isSprite) child.visible = true;
                });
            });
            return;
        }

        const target = targetType.toLowerCase();
        this.specimenMeshes.forEach(grp => {
            const sp = grp.userData.specimen;
            if (!sp) return;
            const spType = (sp.type || "").toLowerCase();
            const spShape = (sp.shape_type || "").toLowerCase();
            const spId = (sp.id || "").toLowerCase();

            let isMatch = false;
            if (target === "tensile" || target.includes("çekme")) {
                isMatch = spType.includes("tensile") || spShape.includes("tensile") || spType.includes("çekme") || spId.includes("-t");
            } else if (target === "nick_break" || target.includes("kırılma") || target.includes("nick")) {
                isMatch = spType.includes("nick") || spShape.includes("nick") || spType.includes("kırılma") || spId.includes("-nb");
            } else if (target === "root_bend" || target.includes("kök eğme")) {
                isMatch = spType.includes("root") || spShape.includes("root") || spId.includes("-rb");
            } else if (target === "face_bend" || target.includes("yüz eğme")) {
                isMatch = spType.includes("face") || spShape.includes("face") || spId.includes("-fb");
            } else if (target === "side_bend" || target.includes("yan eğme")) {
                isMatch = spType.includes("side") || spShape.includes("side") || spId.includes("-sb");
            } else if (target === "bend" || target.includes("eğme")) {
                isMatch = spType.includes("bend") || spShape.includes("bend") || spId.includes("-b");
            } else if (target === "charpy_cvn" || target === "charpy_impact" || target.includes("charpy") || target.includes("darbe")) {
                isMatch = spType.includes("charpy") || spShape.includes("charpy") || spId.includes("-cvn");
            } else if (target === "macro_hardness" || target.includes("macro") || target.includes("makro") || target.includes("hardness") || target.includes("sertlik")) {
                isMatch = spType.includes("makro") || spType.includes("macro") || spShape.includes("macro") || spShape.includes("hardness") || spId.includes("-mac") || spType.includes("sertlik");
            } else {
                isMatch = spType.includes(target) || spShape.includes(target);
            }

            grp.traverse(child => {
                if (child.isMesh && child.material) {
                    child.material.transparent = true;
                    child.material.opacity = isMatch ? 1.0 : 0.18;
                }
                if (child.isSprite) {
                    child.visible = isMatch;
                }
            });
        });
    }

    focusSpecimen(spId) {
        if (!this.specimenMeshes) return;
        const targetMesh = this.specimenMeshes.find(m => m.userData?.specimen?.id === spId);
        if (targetMesh && targetMesh.userData?.explodedPos) {
            const pos = targetMesh.userData.explodedPos;
            if (this.camera) {
                this.camera.position.set(pos.x * 0.5, pos.y * 1.3, pos.z * 1.5 + 10);
                this.camera.lookAt(pos.x, pos.y, pos.z);
            }
        }
    }

    resize() {
        if (!this.container || !this.renderer || !this.camera) return;
        const width = this.container.clientWidth;
        const height = this.container.clientHeight;
        if (!width || !height) return;
        this.camera.aspect = width / height;
        this.camera.updateProjectionMatrix();
        this.renderer.setSize(width, height);
    }

    onWindowResize() {
        this.resize();
    }

    destroy() {
        if (typeof window.destroyThreeViewer === "function") window.destroyThreeViewer(this);
        this.pipeMesh = null; this.plateMesh = null; this.weldBead = null;
        this.specimenMeshes = []; this.cavityMeshes = []; this.guideLines = [];
        this.dimensionSprites = []; this.extraMeshes = [];
    }
}

/**
 * SpecimenDetailViewer3D
 * Dedicated High-Precision 3D CAD Inspection Viewer for the Single Specimen Modal
 */
class SpecimenDetailViewer3D {
    constructor(containerId) {
        this.container = document.getElementById(containerId);
        this.scene = null;
        this.camera = null;
        this.renderer = null;
        this.currentMeshGroup = null;
        this.animationId = null;
    }

    init() {
        if (!this.container || !window.THREE) return;
        if (window.isWebGLAvailable && !window.isWebGLAvailable()) {
            if (window.renderWebGLFallback) window.renderWebGLFallback(this.container, "3D Numune / Kupon");
            this.webglUnavailable = true;
            return;
        }

        const width = this.container.clientWidth || 480;
        const height = this.container.clientHeight || 360;

        const isWorkshop = document.documentElement.classList.contains("theme-workshop");
        const bgColor = isWorkshop ? 0xf8fafc : 0x030712;

        this.scene = new THREE.Scene();
        this.scene.background = new THREE.Color(bgColor);

        this.camera = new THREE.PerspectiveCamera(40, width / height, 0.1, 100);
        this.camera.position.set(0, 0.8, 10.5);
        this.camera.lookAt(0, 0, 0);

        this.renderer = new THREE.WebGLRenderer({ antialias: true });
        this.renderer.setSize(width, height);
        this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        this.container.innerHTML = "";
        this.container.appendChild(this.renderer.domElement);

        // CAD Studio 3-Point Enhanced Lighting
        const amb = new THREE.AmbientLight(0xffffff, 1.25);
        this.scene.add(amb);

        const keyLight = new THREE.DirectionalLight(0xffffff, 1.8);
        keyLight.position.set(10, 15, 10);
        this.scene.add(keyLight);

        const fillLight = new THREE.DirectionalLight(0x94a3b8, 0.8);
        fillLight.position.set(-10, -10, -10);
        this.scene.add(fillLight);

        const rimLight = new THREE.DirectionalLight(0x38bdf8, 1.5);
        rimLight.position.set(0, 10, -12);
        this.scene.add(rimLight);

        // Coordinate Axes Helper
        const axes = new THREE.AxesHelper(3.0);
        axes.position.set(-3.5, -2.0, 0);
        this.scene.add(axes);

        this.setupControls();

        this.animate = this.animate.bind(this);
        this.animate();
    }

    setupControls() {
        let isDragging = false;
        let prevMousePos = { x: 0, y: 0 };
        const el = this.renderer.domElement;

        el.addEventListener('mousedown', (e) => {
            isDragging = true;
            prevMousePos = { x: e.clientX, y: e.clientY };
        });

        window.addEventListener('mousemove', (e) => {
            if (!isDragging || !this.currentMeshGroup) return;
            const deltaX = e.clientX - prevMousePos.x;
            const deltaY = e.clientY - prevMousePos.y;

            this.currentMeshGroup.rotation.y += deltaX * 0.01;
            this.currentMeshGroup.rotation.x += deltaY * 0.01;

            prevMousePos = { x: e.clientX, y: e.clientY };
        });

        window.addEventListener('mouseup', () => {
            isDragging = false;
        });

        el.addEventListener('wheel', (e) => {
            e.preventDefault();
            this.camera.position.z += e.deltaY * 0.015;
            this.camera.position.z = Math.min(Math.max(this.camera.position.z, 4), 22);
        });
    }

    showSpecimen(sp) {
        if (!this.scene) this.init();

        if (this.currentMeshGroup) {
            if (typeof window.disposeObject3D === "function") window.disposeObject3D(this.currentMeshGroup);
            this.scene.remove(this.currentMeshGroup);
            this.currentMeshGroup = null;
        }

        const group = new THREE.Group();
        const typeStr = (sp.type || "").toLowerCase();
        const shapeType = sp.shape_type || (typeStr.includes("tensile") ? "tensile" : typeStr.includes("nick") ? "nick_break" : "bend");

        let mainMesh = null;

        if (shapeType === "full_section_tensile" || typeStr.includes("tam kesit") || typeStr.includes("full_section")) {
            // High Precision API 1104 Section 5.6.2.2 & Figure 4 Full-Section Tubular Specimen
            const rOuter = 0.95;
            const rInner = 0.70;
            const tubeLen = 5.6;

            // Hollow Steel Pipe Cylinder
            const tubeGeo = new THREE.CylinderGeometry(rOuter, rOuter, tubeLen, 48, 1, true);
            const tubeMat = new THREE.MeshStandardMaterial({
                color: 0x10b981,
                metalness: 0.85,
                roughness: 0.22,
                side: THREE.DoubleSide
            });
            mainMesh = new THREE.Mesh(tubeGeo, tubeMat);
            mainMesh.rotation.z = Math.PI / 2;
            group.add(mainMesh);

            // Circumferential Butt Weld Seam with Reinforcement Cap
            const weldGeo = new THREE.TorusGeometry(rOuter + 0.06, 0.12, 20, 48);
            const weldMat = new THREE.MeshStandardMaterial({
                color: 0xdc2626,
                metalness: 0.9,
                roughness: 0.2,
                emissive: 0x991b1b,
                emissiveIntensity: 0.35
            });
            const weld = new THREE.Mesh(weldGeo, weldMat);
            weld.rotation.y = Math.PI / 2;
            group.add(weld);

            // Snug-Fitting Steel Grip Plugs (API 1104 §5.6.2.2 Snub Plugs)
            const plugLen = 1.4;
            const plugGeo = new THREE.CylinderGeometry(rInner - 0.02, rInner - 0.02, plugLen, 32);
            const plugMat = new THREE.MeshStandardMaterial({
                color: 0x94a3b8,
                metalness: 0.92,
                roughness: 0.2
            });

            const leftPlug = new THREE.Mesh(plugGeo, plugMat);
            leftPlug.rotation.z = Math.PI / 2;
            leftPlug.position.x = -tubeLen / 2 + plugLen / 2;
            group.add(leftPlug);

            const rightPlug = new THREE.Mesh(plugGeo, plugMat);
            rightPlug.rotation.z = Math.PI / 2;
            rightPlug.position.x = tubeLen / 2 - plugLen / 2;
            group.add(rightPlug);

            // CAD Callout Leader Labels
            const odVal = sp.dimensions?.od_mm || (sp.dimensions?.width_mm || 25.4);
            const tVal = sp.dimensions?.thickness_mm || 3.2;
            const calloutOD = makeSpecimenLabelSprite(`OD = ${odVal} mm (t = ${tVal} mm)`, "#10b981", 16, true);
            calloutOD.position.set(0, 1.45, 0);
            calloutOD.scale.set(3.2, 0.7, 1);
            group.add(calloutOD);

            const calloutPlug = makeSpecimenLabelSprite("API 1104 §5.6.2.2 Çekme Tıkacı (Snub Plug)", "#38bdf8", 15, true);
            calloutPlug.position.set(-1.6, -1.35, 0);
            calloutPlug.scale.set(3.6, 0.7, 1);
            group.add(calloutPlug);

        } else if (shapeType === "tensile" || typeStr.includes("tensile") || typeStr.includes("çekme")) {
            // High Resolution Dog-Bone Specimen
            const shape = new THREE.Shape();
            shape.moveTo(-2.4, -0.75);
            shape.lineTo(-1.2, -0.75);
            shape.quadraticCurveTo(-0.8, -0.75, -0.6, -0.42);
            shape.lineTo(0.6, -0.42);
            shape.quadraticCurveTo(0.8, -0.75, 1.2, -0.75);
            shape.lineTo(2.4, -0.75);
            shape.lineTo(2.4, 0.75);
            shape.lineTo(1.2, 0.75);
            shape.quadraticCurveTo(0.8, 0.75, 0.6, 0.42);
            shape.lineTo(-0.6, 0.42);
            shape.quadraticCurveTo(-0.8, 0.75, -1.2, 0.75);
            shape.lineTo(-2.4, 0.75);
            shape.closePath();

            const geo = new THREE.ExtrudeGeometry(shape, { depth: 0.55, bevelEnabled: true, bevelSegments: 3, steps: 1, bevelSize: 0.04, bevelThickness: 0.04 });
            geo.center();
            const mat = new THREE.MeshStandardMaterial({ color: 0x10b981, metalness: 0.85, roughness: 0.2 });
            mainMesh = new THREE.Mesh(geo, mat);
            group.add(mainMesh);

            // Weld bead with reinforcement cap
            const weldGeo = new THREE.BoxGeometry(0.32, 0.90, 0.66);
            const weldMat = new THREE.MeshStandardMaterial({ color: 0xdc2626, metalness: 0.9, roughness: 0.25 });
            const weld = new THREE.Mesh(weldGeo, weldMat);
            group.add(weld);

            // CAD Callout Leader Arrows (standart dimensions alanından dinamik okunur)
            const wRed = sp.dimensions?.reduced_width_mm || sp.dimensions?.width_mm || 19;
            const rVal = sp.dimensions?.corner_radius_mm ?? 25;
            const calloutW = makeSpecimenLabelSprite(`W_red = ${wRed} mm`, "#10b981", 16, true);
            calloutW.position.set(0, 1.2, 0);
            calloutW.scale.set(2.4, 0.65, 1);
            group.add(calloutW);

            const calloutR = makeSpecimenLabelSprite(`R = ${rVal} mm`, "#38bdf8", 16, true);
            calloutR.position.set(1.0, 1.2, 0);
            calloutR.scale.set(2.0, 0.65, 1);
            group.add(calloutR);

        } else if (shapeType === "nick_break" || typeStr.includes("nick") || typeStr.includes("kırılma")) {
            // High Resolution Notched Nick-Break Bar
            const shape = new THREE.Shape();
            shape.moveTo(-2.2, -0.7);
            shape.lineTo(-0.2, -0.7);
            shape.lineTo(0, -0.38); // 1.6mm V-Notch
            shape.lineTo(0.2, -0.7);
            shape.lineTo(2.2, -0.7);
            shape.lineTo(2.2, 0.7);
            shape.lineTo(0.2, 0.7);
            shape.lineTo(0, 0.38); // Opposite V-Notch
            shape.lineTo(-0.2, 0.7);
            shape.lineTo(-2.2, 0.7);
            shape.closePath();

            const geo = new THREE.ExtrudeGeometry(shape, { depth: 0.55, bevelEnabled: true, bevelSize: 0.03, bevelThickness: 0.03 });
            geo.center();
            const mat = new THREE.MeshStandardMaterial({ color: 0xf59e0b, metalness: 0.8, roughness: 0.25 });
            mainMesh = new THREE.Mesh(geo, mat);
            group.add(mainMesh);

            // Red notch lines
            const notchGeo = new THREE.BoxGeometry(0.18, 0.82, 0.62);
            const notchMat = new THREE.MeshStandardMaterial({ color: 0xdc2626, emissive: 0x991b1b, emissiveIntensity: 0.4 });
            const notch = new THREE.Mesh(notchGeo, notchMat);
            group.add(notch);

            const calloutNotch = makeSpecimenLabelSprite("Çentik: 1.6mm Derinlik", "#f59e0b", 16, true);
            calloutNotch.position.set(0, 1.25, 0);
            calloutNotch.scale.set(3.0, 0.7, 1);
            group.add(calloutNotch);

        } else if (shapeType === "charpy_cvn" || typeStr.includes("charpy") || typeStr.includes("darbe")) {
            // High Resolution Charpy V-Notch Bar (55x10x10mm)
            const shape = new THREE.Shape();
            shape.moveTo(-2.5, -0.5);
            shape.lineTo(-0.15, -0.5);
            shape.lineTo(0, -0.25); // 45° Notch, depth 2mm
            shape.lineTo(0.15, -0.5);
            shape.lineTo(2.5, -0.5);
            shape.lineTo(2.5, 0.5);
            shape.lineTo(-2.5, 0.5);
            shape.closePath();

            const geo = new THREE.ExtrudeGeometry(shape, { depth: 1.0, bevelEnabled: false });
            geo.center();
            const mat = new THREE.MeshStandardMaterial({ color: 0xf43f5e, metalness: 0.85, roughness: 0.2 });
            mainMesh = new THREE.Mesh(geo, mat);
            group.add(mainMesh);

            const calloutCVN = makeSpecimenLabelSprite("ASTM E23 45° V-Çentik (2mm)", "#f43f5e", 16, true);
            calloutCVN.position.set(0, 1.2, 0);
            calloutCVN.scale.set(3.2, 0.7, 1);
            group.add(calloutCVN);

        } else if (shapeType === "ctod" || typeStr.includes("ctod")) {
            // High Resolution B x 2B SENB CTOD Specimen with Deep Fatigue Pre-crack and Knife Edges
            const w = 4.6;
            const h = 1.8;
            const d = 0.9;
            const a = 0.9;

            const shape = new THREE.Shape();
            shape.moveTo(-w/2, -h/2);
            shape.lineTo(-0.25, -h/2);
            shape.lineTo(0, -h/2 + a);
            shape.lineTo(0.25, -h/2);
            shape.lineTo(w/2, -h/2);
            shape.lineTo(w/2, h/2);
            shape.lineTo(-w/2, h/2);
            shape.closePath();

            const geo = new THREE.ExtrudeGeometry(shape, { depth: d, bevelEnabled: true, bevelSegments: 2, bevelSize: 0.02, bevelThickness: 0.02 });
            geo.center();
            const mat = new THREE.MeshStandardMaterial({ color: 0x14b8a6, metalness: 0.85, roughness: 0.2 });
            mainMesh = new THREE.Mesh(geo, mat);
            group.add(mainMesh);

            // Knife edges for clip gauge mounting
            const knifeGeo = new THREE.BoxGeometry(0.12, 0.25, d + 0.04);
            const knifeMat = new THREE.MeshStandardMaterial({ color: 0x0f766e, metalness: 0.9, roughness: 0.1 });
            const knifeL = new THREE.Mesh(knifeGeo, knifeMat);
            knifeL.position.set(-0.30, -h/2 + 0.1, 0);
            group.add(knifeL);
            const knifeR = new THREE.Mesh(knifeGeo, knifeMat);
            knifeR.position.set(0.30, -h/2 + 0.1, 0);
            group.add(knifeR);

            const calloutCTOD = makeSpecimenLabelSprite("BS 7448 / ASTM E1290 (B×2B SENB a/W=0.5)", "#14b8a6", 16, true);
            calloutCTOD.position.set(0, 1.3, 0);
            calloutCTOD.scale.set(3.8, 0.7, 1);
            group.add(calloutCTOD);

        } else if (shapeType === "macro_hardness" || typeStr.includes("macro") || typeStr.includes("hardness") || typeStr.includes("sertlik")) {
            // High Resolution Metallurgical Macro Section with HV10 Indentations
            const geo = new THREE.BoxGeometry(3.6, 1.6, 0.8);
            const mat = new THREE.MeshStandardMaterial({
                color: 0x334155,
                metalness: 0.85,
                roughness: 0.2
            });
            mainMesh = new THREE.Mesh(geo, mat);
            group.add(mainMesh);

            // Etched Weld Fusion Zone (Macro Cross Section)
            const weldShape = new THREE.Shape();
            weldShape.moveTo(-0.6, -0.8);
            weldShape.lineTo(0.6, -0.8);
            weldShape.lineTo(1.1, 0.8);
            weldShape.lineTo(-1.1, 0.8);
            weldShape.closePath();
            const weldGeo = new THREE.ExtrudeGeometry(weldShape, { depth: 0.82, bevelEnabled: false });
            weldGeo.center();
            const weldMat = new THREE.MeshStandardMaterial({
                color: 0xd97706,
                metalness: 0.75,
                roughness: 0.35,
                emissive: 0x78350f,
                emissiveIntensity: 0.25
            });
            const weldMesh = new THREE.Mesh(weldGeo, weldMat);
            group.add(weldMesh);

            // HAZ lines on both sides
            const hazMat = new THREE.LineBasicMaterial({ color: 0xf59e0b, linewidth: 2 });
            const hazPointsL = [new THREE.Vector3(-1.25, 0.82, 0.42), new THREE.Vector3(-0.75, -0.82, 0.42)];
            const hazGeoL = new THREE.BufferGeometry().setFromPoints(hazPointsL);
            group.add(new THREE.Line(hazGeoL, hazMat));

            const hazPointsR = [new THREE.Vector3(1.25, 0.82, 0.42), new THREE.Vector3(0.75, -0.82, 0.42)];
            const hazGeoR = new THREE.BufferGeometry().setFromPoints(hazPointsR);
            group.add(new THREE.Line(hazGeoR, hazMat));

            const macroRef = sp.standard_ref || "Makro Dağlama & Vickers (HV10)";
            const calloutMacro = makeSpecimenLabelSprite(macroRef, "#fbbf24", 16, true);
            calloutMacro.position.set(0, 1.35, 0);
            calloutMacro.scale.set(4.0, 0.7, 1);
            group.add(calloutMacro);

        } else if (shapeType === "discard" || typeStr.includes("discard") || typeStr.includes("atık")) {
            // Plate Run-off Discard End Tab (ASME QW-463.1(a) / EN ISO 15614-1 Şekil 1)
            const geo = new THREE.BoxGeometry(4.8, 0.85, 0.65);
            const mat = new THREE.MeshStandardMaterial({
                color: 0x64748b,
                metalness: 0.45,
                roughness: 0.65
            });
            mainMesh = new THREE.Mesh(geo, mat);
            group.add(mainMesh);

            const edges = new THREE.LineSegments(
                new THREE.EdgesGeometry(geo),
                new THREE.LineBasicMaterial({ color: 0x94a3b8, linewidth: 1.5 })
            );
            group.add(edges);

            const discRef = sp.standard_ref ? `${sp.standard_ref} Atık Uç` : "Atık Uç (Discard Tab)";
            const calloutDisc = makeSpecimenLabelSprite(discRef, "#94a3b8", 16, true);
            calloutDisc.position.set(0, 1.25, 0);
            calloutDisc.scale.set(3.6, 0.7, 1);
            group.add(calloutDisc);

        } else {
            // High Resolution Bending Bar (Root, Face, Side)
            const isSide = typeStr.includes("side") || typeStr.includes("yan");
            const isFace = typeStr.includes("face") || typeStr.includes("yüz");
            const isRoot = typeStr.includes("root") || typeStr.includes("kök");
            const w = 4.0, h = isSide ? 0.7 : 1.2, r = 0.2;

            const shape = new THREE.Shape();
            shape.moveTo(-w/2 + r, -h/2);
            shape.lineTo(w/2 - r, -h/2);
            shape.quadraticCurveTo(w/2, -h/2, w/2, -h/2 + r);
            shape.lineTo(w/2, h/2 - r);
            shape.quadraticCurveTo(w/2, h/2, w/2 - r, h/2);
            shape.lineTo(-w/2 + r, h/2);
            shape.quadraticCurveTo(-w/2, h/2, -w/2, h/2 - r);
            shape.lineTo(-w/2, -h/2 + r);
            shape.quadraticCurveTo(-w/2, -h/2, -w/2 + r, -h/2);

            const geo = new THREE.ExtrudeGeometry(shape, { depth: isSide ? 1.1 : 0.6, bevelEnabled: false });
            geo.center();
            const bendCol = isSide ? 0x6366f1 : (isFace ? 0x8b5cf6 : 0x0284c7);
            const mat = new THREE.MeshStandardMaterial({ color: bendCol, metalness: 0.85, roughness: 0.25 });
            mainMesh = new THREE.Mesh(geo, mat);
            group.add(mainMesh);

            // Flush ground weld
            const weldGeo = new THREE.BoxGeometry(0.3, h + 0.05, isSide ? 1.14 : 0.64);
            const weldMat = new THREE.MeshStandardMaterial({ color: 0xdc2626, metalness: 0.9, roughness: 0.25 });
            const weld = new THREE.Mesh(weldGeo, weldMat);
            group.add(weld);

            let tensionDesc = "R = 3.0mm Yuvarlatılmış Köşeler";
            if (isRoot) tensionDesc = "Kök Eğme (Root Bend) - Kök Çekmede";
            else if (isFace) tensionDesc = "Yüz Eğme (Face Bend) - Kapak Çekmede";
            else if (isSide) tensionDesc = "Yan Eğme (Side Bend) - Tam En Kesit";

            const calloutBend = makeSpecimenLabelSprite(tensionDesc, "#38bdf8", 16, true);
            calloutBend.position.set(0, 1.2, 0);
            calloutBend.scale.set(3.4, 0.7, 1);
            group.add(calloutBend);
        }

        // Add overall dimension label
        const dimStr = (sp.dimensions && sp.dimensions.display_str) ? sp.dimensions.display_str : "Standart Ölçü";
        const dimLabel = makeSpecimenLabelSprite(`Ölçüler: ${dimStr}`, "#fbbf24", 16, true);
        dimLabel.position.set(0, -1.3, 0);
        dimLabel.scale.set(3.6, 0.7, 1);
        group.add(dimLabel);

        // Center the group geometry perfectly
        const box = new THREE.Box3().setFromObject(group);
        const center = new THREE.Vector3();
        box.getCenter(center);
        group.position.sub(center);

        this.camera.position.set(0, 0.8, 10.5);
        this.camera.lookAt(0, 0, 0);

        this.currentMeshGroup = group;
        this.scene.add(this.currentMeshGroup);
    }

    setBackgroundColor(hex) {
        if (this.scene) {
            this.scene.background = new THREE.Color(hex);
        }
    }

    animate() {
        this.animationId = requestAnimationFrame(this.animate);
        if (document.hidden) return;
        if (this.container && (this.container.clientWidth === 0 || this.container.clientHeight === 0)) return;
        if (this.currentMeshGroup) {
            this.currentMeshGroup.rotation.y += 0.005;
        }
        if (this.camera) {
            this.camera.lookAt(0, 0, 0);
        }
        this.renderer.render(this.scene, this.camera);
    }

    resize() {
        if (!this.container || !this.renderer || !this.camera) return;
        const width = this.container.clientWidth;
        const height = this.container.clientHeight;
        if (!width || !height) return;
        this.camera.aspect = width / height;
        this.camera.updateProjectionMatrix();
        this.renderer.setSize(width, height);
    }

    destroy() {
        if (typeof window.destroyThreeViewer === "function") window.destroyThreeViewer(this);
        this.currentMeshGroup = null;
    }
}

window.PipeSpecimen3D = PipeSpecimen3D;
window.SpecimenDetailViewer3D = SpecimenDetailViewer3D;

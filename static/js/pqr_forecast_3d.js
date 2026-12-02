/**
 * PqrForecastViewer3D — PQR Tahmin Kartı için Position & Torç tabanlı kupon görünümü
 *
 * Baz: PositionVisualizer3D (boru/plaka/hot-tap fitting geometrisi, kamera-orbit,
 * kilitli standart eksen). Torç/ark animasyonu YOK (kullanıcı kararı).
 * Üzerine: forecast layout_coordinates'tan numune sayısı + yerleşim + oryantasyon
 * + patlatma slider + highlight + tıklama.
 *
 * Eksen konvansiyonu: PositionVisualizer3D boru ekseni Y'dir (pipe_3d X ekseninden
 * farklı). Backend angle_deg: 0=12:00 tepe, 90=03:00, 180=06:00, 270=09:00.
 */

class PqrForecastViewer3D extends PositionVisualizer3D {
    constructor(containerId) {
        super(containerId);
        this.forecastSpecimens = [];
        this.specimenMeshes = [];
        this.cavityMeshes = [];
        this.guideLines = [];
        this.explosionProgress = 0.35;
        this.targetProgress = 0.35;
        this.isExploded = true;
        this.showDimensions = false;
        this.onSpecimenClicked = null;
        this.raycaster = new THREE.Raycaster();
        this.mouse = new THREE.Vector2();
        this.hoveredSpecimen = null;
        this._clickBound = false;
    }

    // ---- Torç yok: baz sınıfın torç üretim ve animasyonunu etkisizleştir ----
    buildTorchModel() { this.torchGroup = null; this.arcLight = null; this.arcFlame = null; }
    buildTorchModelPlate() { this.torchGroup = null; this.arcLight = null; this.arcFlame = null; }
    updateTorchAnimation() { /* torç kapalı */ }

    init() {
        if (window.isWebGLAvailable && !window.isWebGLAvailable()) {
            if (window.renderWebGLFallback) window.renderWebGLFallback(this.container, "PQR Numune Yerleşimi");
            this.webglUnavailable = true;
            return;
        }
        super.init();
        this._bindSpecimenPicking();
        // animate baz sınıfta torç çağırıyordu (no-op artık) ama patlatma
        // interpolasyonu için kendi döngümüze geçiyoruz:
        if (this.animationId) cancelAnimationFrame(this.animationId);
        this.animate = this.animate.bind(this);
        this.animate();
    }

    rebuildModel() {
        // Eski numune katmanını temizle (kupon ölçüsü değişebilir)
        this._clearSpecimenLayer();
        super.rebuildModel();
        // super içindeki torç çağrıları no-op; torç sahneye eklenmez
        this.layoutForecastSpecimens();
        this.updateForecastHUD();
    }

    /** Dışarıdan çağrılan ana giriş: pWPS parametreleri + forecast numuneleri */
    updateForecast(config, layoutCoords) {
        this.currentConfig = { ...(this.currentConfig || {}), ...(config || {}) };
        this.forecastSpecimens = Array.isArray(layoutCoords) ? layoutCoords : [];
        this.rebuildModel();
    }

    // Eski app.js API uyumluluğu
    updateSpecimens(layoutCoords) {
        this.forecastSpecimens = Array.isArray(layoutCoords) ? layoutCoords : [];
        this.layoutForecastSpecimens();
    }
    setManufacturingType(mfgType, fittingType = "split_tee", tfMm = 9.5) {
        // app.js bu API ile çağırıyor; config'e çevirip rebuild ediyoruz
        const cfg = {};
        if (mfgType === "hot_tap") {
            cfg.manufacturingType = "hot_tap";
            cfg.hotTapFitting = fittingType;
            cfg.fittingThicknessMm = tfMm;
        } else if (mfgType === "plate_butt") {
            cfg.manufacturingType = "mainline";
            cfg.productForm = "plate";
        } else {
            cfg.manufacturingType = "mainline";
            cfg.productForm = "pipe";
        }
        this.currentConfig = { ...(this.currentConfig || {}), ...cfg };
        this.rebuildModel();
    }

    // ================= Numune geometrisi (şematik, sabit sahne birimi) =================
    // Gerçek mm ölçüleri backend dimensions.display_str etiketinde gösterilir;
    // sahne okunabilirliği için geometri ölçeklenmez (önceki pipe_3d ile aynı ilke).
    //
    // ÜST-YÜZEY SÖZLEŞMESİ: tüm tiplerde numune üst yüz normali lokal +Y,
    // uzun eksen lokal X'tir. Extrude geometriler (şekil XY + derinlik Z) bu yüzden
    // rotateX(-90°) ile yatırılır: derinlik/kalınlık Y'ye, şekil genişliği Z'ye geçer.
    // Yerleşimde _orientTopParallel() +Y'yi kupon yüzey normaline hizalar.
    _specColor(sp) {
        try { return new THREE.Color(sp.color || "#38bdf8"); } catch (_) { return new THREE.Color("#38bdf8"); }
    }

    _specimenScale(sp) {
        const dims = (sp && sp.dimensions) ? sp.dimensions : {};
        const t = parseFloat(dims.thickness_mm);
        const w = parseFloat(dims.width_mm || dims.reduced_width_mm);
        const sT = (!isNaN(t) && t > 0) ? Math.max(0.65, Math.min(1.65, t / 10.0)) : 1.0;
        const sW = (!isNaN(w) && w > 0) ? Math.max(0.65, Math.min(1.55, w / 25.4)) : 1.0;
        return { x: 1.0, y: sT, z: sW };
    }

    buildSpecimenGroup(sp) {
        const group = new THREE.Group();
        const inner = new THREE.Group();
        const typeStr = (sp.type || "").toLowerCase();
        const shape = (sp.shape_type || "").toLowerCase();
        const col = this._specColor(sp);
        const mat = (c, e = 0x000000, ei = 0) => new THREE.MeshStandardMaterial({
            color: c, metalness: 0.8, roughness: 0.3, emissive: e, emissiveIntensity: ei
        });
        let main = null;
        const weldMat = mat(0xdc2626, 0x991b1b, 0.35);

        if (shape.includes("full_section") || typeStr.includes("tam kesit")) {
            const g = new THREE.CylinderGeometry(0.5, 0.5, 2.6, 24, 1, true);
            main = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: col, metalness: 0.85, roughness: 0.25, side: THREE.DoubleSide }));
            main.rotation.z = Math.PI / 2;
            inner.add(main);
            const w = new THREE.Mesh(new THREE.TorusGeometry(0.54, 0.08, 12, 28), weldMat);
            w.rotation.y = Math.PI / 2;
            inner.add(w);
        } else if (shape.includes("tensile") || typeStr.includes("tensile") || typeStr.includes("çekme")) {
            // Dog-bone: uzunluk X boyunca, boyun ortada
            const s = new THREE.Shape();
            s.moveTo(-1.4, -0.45); s.lineTo(-0.75, -0.45);
            s.quadraticCurveTo(-0.5, -0.45, -0.4, -0.25); s.lineTo(0.4, -0.25);
            s.quadraticCurveTo(0.5, -0.45, 0.75, -0.45); s.lineTo(1.4, -0.45);
            s.lineTo(1.4, 0.45); s.lineTo(0.75, 0.45);
            s.quadraticCurveTo(0.5, 0.45, 0.4, 0.25); s.lineTo(-0.4, 0.25);
            s.quadraticCurveTo(-0.5, 0.45, -0.75, 0.45); s.lineTo(-1.4, 0.45);
            s.closePath();
            const g = new THREE.ExtrudeGeometry(s, { depth: 0.35, bevelEnabled: false });
            g.center();
            g.rotateX(-Math.PI / 2); // üst normal +Y, uzunluk X
            main = new THREE.Mesh(g, mat(col));
            inner.add(main);
            const w = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.45, 0.95), weldMat);
            inner.add(w);
        } else if (shape.includes("nick") || typeStr.includes("nick") || typeStr.includes("kırılma")) {
            const s = new THREE.Shape();
            s.moveTo(-1.3, -0.42); s.lineTo(-0.1, -0.42); s.lineTo(0, -0.24);
            s.lineTo(0.1, -0.42); s.lineTo(1.3, -0.42); s.lineTo(1.3, 0.42);
            s.lineTo(0.1, 0.42); s.lineTo(0, 0.24); s.lineTo(-0.1, 0.42);
            s.lineTo(-1.3, 0.42); s.closePath();
            const g = new THREE.ExtrudeGeometry(s, { depth: 0.35, bevelEnabled: false });
            g.center();
            g.rotateX(-Math.PI / 2); // üst normal +Y, uzunluk X
            main = new THREE.Mesh(g, mat(col));
            inner.add(main);
            inner.add(new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.42, 0.9), weldMat));
        } else if (shape.includes("charpy") || typeStr.includes("charpy") || typeStr.includes("darbe") || typeStr.includes("cvn")) {
            // Standart set 3 adet çubuktan oluşur; görsel olarak 3'lü istif
            // (fiziksel numune sayısı = 3 × marker) gösterilir.
            const setGroup = new THREE.Group();
            const mkBar = () => {
                const s = new THREE.Shape();
                s.moveTo(-1.4, -0.3); s.lineTo(-0.08, -0.3); s.lineTo(0, -0.16);
                s.lineTo(0.08, -0.3); s.lineTo(1.4, -0.3); s.lineTo(1.4, 0.3);
                s.lineTo(-1.4, 0.3); s.closePath();
                const g = new THREE.ExtrudeGeometry(s, { depth: 0.6, bevelEnabled: false });
                g.center();
                g.rotateX(-Math.PI / 2); // üst normal +Y, uzunluk X
                const bar = new THREE.Group();
                bar.add(new THREE.Mesh(g, mat(col)));
                const notch = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.15, 0.62), weldMat);
                notch.position.set(0, -0.32, 0); // çentik ağzı kupona dönük
                bar.add(notch);
                return bar;
            };
            const bars = [mkBar(), mkBar(), mkBar()];
            bars[0].position.y = 0.5; bars[0].scale.setScalar(0.82);
            bars[2].position.y = -0.5; bars[2].scale.setScalar(0.82);
            bars.forEach(b => setGroup.add(b));
            inner.add(setGroup);
            main = bars[1];
        } else if (shape.includes("macro") || shape.includes("hardness") || typeStr.includes("makro") || typeStr.includes("macro") || typeStr.includes("sertlik")) {
            main = new THREE.Mesh(new THREE.BoxGeometry(1.8, 1.0, 0.5), mat(0x334155));
            inner.add(main);
            const w = new THREE.Mesh(new THREE.BoxGeometry(0.5, 1.02, 0.52), mat(0xd97706, 0x78350f, 0.25));
            inner.add(w);
        } else if (shape.includes("discard") || typeStr.includes("discard") || typeStr.includes("atık")) {
            main = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.4, 0.35), mat(0x64748b));
            inner.add(main);
        } else if (shape.includes("ctod")) {
            const s = new THREE.Shape();
            s.moveTo(-2.0, -0.8); s.lineTo(-0.2, -0.8); s.lineTo(0, 0.1);
            s.lineTo(0.2, -0.8); s.lineTo(2.0, -0.8); s.lineTo(2.0, 0.8);
            s.lineTo(-2.0, 0.8); s.closePath();
            const g = new THREE.ExtrudeGeometry(s, { depth: 0.7, bevelEnabled: false });
            g.center();
            g.rotateX(-Math.PI / 2); // üst normal +Y, uzunluk X
            main = new THREE.Mesh(g, mat(0x14b8a6));
            inner.add(main);
        } else {
            // Eğme çubukları: root/face/side
            const isSide = shape.includes("side") || typeStr.includes("side") || typeStr.includes("yan");
            const w = 2.4, h = isSide ? 0.45 : 0.75;
            main = new THREE.Mesh(new THREE.BoxGeometry(w, h, isSide ? 0.7 : 0.38),
                mat(isSide ? 0x6366f1 : (shape.includes("face") || typeStr.includes("face") || typeStr.includes("yüz")) ? 0x8b5cf6 : 0x0284c7));
            inner.add(main);
            inner.add(new THREE.Mesh(new THREE.BoxGeometry(0.2, h + 0.04, isSide ? 0.72 : 0.4), weldMat));
        }

        const sc = this._specimenScale(sp);
        inner.scale.set(sc.x, sc.y, sc.z);
        inner.traverse(o => { if (o.isMesh) o.userData.specimen = sp; });
        group.add(inner);

        // Etiketler
        // CVN bir SET'tir: marker başına 3 fiziksel çubuk ("×3" öne yazılır,
        // böylece kısaltmada kaybolmaz).
        const isCvnSet = /charpy|cvn|darbe/i.test(String(sp.type || "")) || /charpy|cvn/i.test(String(sp.shape_type || ""));
        const badgeText = `${isCvnSet ? "×3 " : ""}${sp.clock || ""} ${sp.type || "Numune"}`.trim();
        const badge = this._makeLabel(badgeText, isCvnSet ? "#7c2d12" : "#0f172a", isCvnSet ? "#fbbf24" : "#f8fafc");
        badge.position.y = 1.4;
        group.add(badge);
        const dimStr = (sp.dimensions && sp.dimensions.display_str) ? sp.dimensions.display_str : "";
        if (dimStr) {
            const dim = this._makeLabel(`Ölçü: ${dimStr}`, "#451a03", "#fbbf24", true);
            dim.position.y = -1.0;
            dim.visible = this.showDimensions;
            dim.userData.isDim = true;
            group.add(dim);
        }
        group.userData.inner = inner;
        return group;
    }

    _makeLabel(text, bg, fg, small = false) {
        const c = document.createElement("canvas");
        c.width = small ? 320 : 300; c.height = 64;
        const g = c.getContext("2d");
        g.fillStyle = bg; g.fillRect(4, 4, c.width - 8, 56);
        g.strokeStyle = fg; g.lineWidth = 2; g.strokeRect(4, 4, c.width - 8, 56);
        g.fillStyle = fg; g.font = `bold ${small ? 17 : 19}px sans-serif`;
        g.textAlign = "center"; g.textBaseline = "middle";
        const t = String(text).length > 34 ? String(text).slice(0, 33) + "…" : String(text);
        g.fillText(t, c.width / 2, 33);
        const tex = new THREE.CanvasTexture(c);
        const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false }));
        sp.scale.set(small ? 3.6 : 3.4, 0.8, 1);
        return sp;
    }

    buildCavityMesh(sp) {
        const g = new THREE.BoxGeometry(1.6, 0.3, 0.7);
        const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: 0x030712, roughness: 0.9, metalness: 0.1 }));
        m.add(new THREE.LineSegments(new THREE.EdgesGeometry(g), new THREE.LineBasicMaterial({ color: 0x38bdf8 })));
        return m;
    }

    // ================= Yerleşim (Y-ekseni boru konvansiyonu) =================
    _clearSpecimenLayer() {
        // Numune katmanı jointGroup içindedir (dikişle birlikte döner);
        // eski jointGroup rebuild'de sahneden ayrılır, burada diziler sıfırlanır.
        const parent = this.jointGroup || this.scene;
        if (!parent) return;
        const disp = window.disposeObject3D || function () {};
        [...this.specimenMeshes, ...this.cavityMeshes, ...this.guideLines, ...(this.clockRefMeshes || [])]
            .forEach(o => { disp(o); parent.remove(o); });
        this.specimenMeshes = []; this.cavityMeshes = []; this.guideLines = []; this.clockRefMeshes = [];
    }

    _tfScale() {
        const tf = parseFloat((this.currentConfig || {}).fittingThicknessMm) || 9.5;
        return Math.max(0.4, Math.min(2.2, tf / 9.5));
    }

    layoutForecastSpecimens() {
        if (!this.scene || !this.jointGroup) return;
        this._clearSpecimenLayer();
        const list = this.forecastSpecimens || [];
        if (!list.length) return;
        const cfg = this.currentConfig || {};
        if ((cfg.productForm || "pipe") === "plate") this._layoutPlate(list);
        else if (cfg.manufacturingType === "hot_tap") this._layoutHotTap(list);
        else this._layoutGirth(list);
        this._applyExplosionImmediate();
    }

    // Üst-yüzey paralelliği: objenin lokal +Y'sini (üst normal) yüzey normaline
    // hizalar, ardından normal etrafında döndürerek lokal X'i (uzun eksen)
    // teğet yöne (transverse) oturtur. Kutu numuneler zaten +Y üstlüdür.
    _orientTopParallel(obj, normal, tangentDir) {
        const n = normal.clone().normalize();
        const q1 = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), n);
        obj.quaternion.copy(q1);
        if (!tangentDir) return;
        const t = tangentDir.clone().addScaledVector(n, -tangentDir.dot(n));
        if (t.lengthSq() < 1e-8) return;
        t.normalize();
        const xDir = new THREE.Vector3(1, 0, 0).applyQuaternion(q1);
        const angle = Math.atan2(xDir.clone().cross(t).dot(n), xDir.dot(t));
        obj.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(n, angle));
    }

    // Saat ↔ dünya-yukarı telafisi: jointGroup standart rotasyonunda (5G/6G/1G)
    // halka düzlemi döndüğü için backend saat açısı doğrudan kullanılamaz.
    // Dünya +Y'nin joint-yerelindeki karşılığının halka düzlemine izdüşümü
    // 12:00 yönüdür; saat yönü (12→3) korunarak döndürülür.
    _ringZeroXZ() {
        // XZ düzlemindeki halkalar (girth, fillet) için 12:00 birim vektörü
        const v = new THREE.Vector3(0, 0, 1);
        if (this.jointGroup) {
            const upLocal = new THREE.Vector3(0, 1, 0)
                .applyQuaternion(this.jointGroup.quaternion.clone().invert());
            v.set(upLocal.x, 0, upLocal.z);
            if (v.lengthSq() < 1e-6) v.set(0, 0, 1); // 2G: boru düşey, kadran üstten
        }
        return v.normalize();
    }

    _ringDirXZ(deg, zero) {
        // Standart saat yönü: rapor (PDF) kadranı ile birebir — 0°=12:00 üst,
        // 90°=03:00 sağ (varsayılan kamera). Ry(-rad) ile CW döngü sağlanır.
        const rad = (parseFloat(deg) || 0) * Math.PI / 180;
        return zero.clone().applyMatrix4(new THREE.Matrix4().makeRotationY(-rad));
    }

    _ringZeroPhi() {
        // YZ düzlemindeki halkalar (branşman eyeri, pad dış halka) için 12:00:
        // builder eğrilerinde phi=0 → +Y olduğundan dünya-yukarı izdüşümü alınır.
        const u = new THREE.Vector3(0, 1, 0);
        if (this.jointGroup) {
            const upLocal = new THREE.Vector3(0, 1, 0)
                .applyQuaternion(this.jointGroup.quaternion.clone().invert());
            u.set(0, upLocal.y, upLocal.z);
            if (u.lengthSq() < 1e-6) u.set(0, 1, 0);
        }
        return u.normalize();
    }

    _phiFromDirYZ(dir, zero) {
        // dir (YZ birim) → builder phi konvansiyonunda açı (phi=0:+Y, art yön +Y→+Z)
        const ang = (v) => Math.atan2(v.z, v.y);
        return ang(dir) - ang(zero);
    }

    _addSpecimen(sp, basePos, normal, tangentDir) {
        const grp = this.buildSpecimenGroup(sp);
        const inner = grp.userData.inner;
        // Transverse oryantasyon + üst-yüzey paralelliği
        this._orientTopParallel(inner, normal, tangentDir);
        grp.position.copy(basePos);
        const dist = 6.2;
        const exploded = basePos.clone().addScaledVector(normal, dist).add(new THREE.Vector3(0, 1.6, 0));
        grp.userData.basePos = basePos.clone();
        grp.userData.explodedPos = exploded;
        grp.userData.specimen = sp;
        // Dikişle aynı grupta: standart rotasyonunda (5G/6G/1G) birlikte döner
        (this.jointGroup || this.scene).add(grp);
        this.specimenMeshes.push(grp);

        const cav = this.buildCavityMesh(sp);
        cav.position.copy(basePos);
        this._orientTopParallel(cav, normal, tangentDir);
        (this.jointGroup || this.scene).add(cav);
        this.cavityMeshes.push(cav);

        const lg = new THREE.BufferGeometry().setFromPoints([basePos.clone(), basePos.clone()]);
        const line = new THREE.Line(lg, new THREE.LineDashedMaterial({
            color: this._specColor(sp), dashSize: 0.35, gapSize: 0.22, transparent: true, opacity: 0.85
        }));
        line.computeLineDistances();
        line.visible = false;
        (this.jointGroup || this.scene).add(line);
        this.guideLines.push(line);
    }

    _makeClockSprite(text) {
        const c = document.createElement("canvas");
        c.width = 64; c.height = 64;
        const g = c.getContext("2d");
        g.beginPath(); g.arc(32, 32, 28, 0, Math.PI * 2);
        g.fillStyle = "rgba(2,6,23,0.85)"; g.fill();
        g.lineWidth = 3; g.strokeStyle = "#f59e0b"; g.stroke();
        g.fillStyle = "#fbbf24"; g.font = "bold 30px sans-serif";
        g.textAlign = "center"; g.textBaseline = "middle";
        g.fillText(text, 32, 34);
        const tex = new THREE.CanvasTexture(c);
        const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false }));
        sp.scale.set(0.9, 0.9, 1.0);
        sp.renderOrder = 20;
        return sp;
    }

    // Kaynaklı alan çevresine 12/3/6/9 referans rozetleri (rapor kadranı ile aynı yön).
    _addClockReferences(R, zero) {
        const parent = this.jointGroup || this.scene;
        [["12", 0], ["3", 90], ["6", 180], ["9", 270]].forEach(([lbl, deg]) => {
            const dir = this._ringDirXZ(deg, zero);
            const sp = this._makeClockSprite(lbl);
            sp.position.set(dir.x * (R + 1.4), 0, dir.z * (R + 1.4));
            parent.add(sp);
            this.clockRefMeshes = this.clockRefMeshes || [];
            this.clockRefMeshes.push(sp);
        });
    }

    _layoutGirth(list) {
        const R = this.pipeRadius || 3.5;
        const axisY = new THREE.Vector3(0, 1, 0); // çevresel dikişe transverse yön
        const zero = this._ringZeroXZ();
        this._addClockReferences(R, zero);
        list.forEach(sp => {
            const dir = this._ringDirXZ(sp.angle_deg, zero);
            // Y-ekseni boru: halka XZ düzleminde, y=0
            const pos = new THREE.Vector3(dir.x * R, 0, dir.z * R);
            this._addSpecimen(sp, pos, dir, axisY);
        });
    }

    _layoutPlate(list) {
        // Plaka kuponu (position_3d buildPlateJoint ile aynı ölçüler):
        // plakalar XY düzleminde, kalınlık Z; dikiş Y boyunca (x=0).
        // Numuneler dikiş doğrultusu (Y) boyunca dizilir, plaka yüzeyi
        // (z = plateT/2) üzerinde transverse (uzun eksen X) oturur.
        const tCfg = parseFloat((this.currentConfig || {}).thicknessMm) || 10.0;
        const plateT = Math.min(Math.max((tCfg / 10.0) * 0.8, 0.4), 2.0);
        const plateH = 8.0;
        const L = plateH - 0.6, n = list.length;
        const plateN = new THREE.Vector3(0, 0, 1);
        const transverseX = new THREE.Vector3(1, 0, 0);
        // Genişlik + kesim payı oranına göre ağırlıklı eksenel yerleşim
        const weights = list.map(sp => {
            const d = sp.dimensions || {};
            return (parseFloat(d.width_mm || d.reduced_width_mm) || 25.4) + 4.0;
        });
        const totalW = weights.reduce((a, b) => a + b, 0) || 1;
        let acc = 0;
        list.forEach((sp, i) => {
            const w = weights[i];
            const frac = n === 1 ? 0.5 : (acc + w / 2) / totalW;
            acc += w;
            const y = -L / 2 + frac * L;
            const pos = new THREE.Vector3(0, y, plateT / 2 + 0.25);
            this._addSpecimen(sp, pos, plateN, transverseX);
            // Patlatmada üst üste binmeyi önlemek için Y yönünde yelpaze
            const grp = this.specimenMeshes[this.specimenMeshes.length - 1];
            if (grp && n > 1) grp.userData.explodedPos.y += (i - (n - 1) / 2) * 1.4;
        });
    }

    _layoutHotTap(list) {
        const R = this.pipeRadius || 3.5;
        const fit = (this.currentConfig || {}).hotTapFitting || "split_tee";
        const isPad = (fit === "reinforcement_pad" || fit === "saddle");
        const isSplitTee = (fit === 'split_tee');
        const branchR = R * this.hotTapBranchRatio(isSplitTee ? 0.52 : 0.5);
        // shortcut: split-tee'de builder ile aynı dinamik kovan boyu (max(8.4, 3×D))
        const sleeveLen = isSplitTee ? Math.max(8.4, branchR * 2 * 3.0) : 8.4;
        const sleeveR = R + 0.55 * this._tfScale();
        const axisY = new THREE.Vector3(0, 1, 0);
        const zeroXZ = this._ringZeroXZ();
        const zeroPhi = this._ringZeroPhi();

        // Boyuna dikiş numunelerini kanatlara ayır (03:00 / 09:00 hatları)
        const longBySide = { pos: [], neg: [] };
        list.forEach(sp => {
            if (!String(sp.weld_seam || "").toLowerCase().includes("longitudinal")) return;
            const r = (parseFloat(sp.angle_deg) || 0) * Math.PI / 180;
            (Math.sin(r) >= 0 ? longBySide.pos : longBySide.neg).push(sp);
        });
        const longIndex = new Map();
        [["pos", 1], ["neg", -1]].forEach(([k, side]) => longBySide[k].forEach((sp, i) =>
            longIndex.set(sp, { i, m: longBySide[k].length, side })));

        // Pad/semer dış halka ölçüsü (builder ile aynı formül)
        const bWall = parseFloat((this.currentConfig || {}).branchWallMm);
        const bOd = parseFloat((this.currentConfig || {}).branchDiameterMm);
        const idScene = (!isNaN(bWall) && bWall > 0 && !isNaN(bOd) && bOd > 2 * bWall)
            ? 2 * branchR * (1 - 2 * bWall / bOd) : null;
        const padROut = (fit === "saddle" && idScene !== null)
            ? (branchR + idScene) / 1.3
            : branchR * (fit === "saddle" ? 2.3 : 1.95);
        const padYOff = fit === "saddle" ? 1.3 : 1.0;

        list.forEach(sp => {
            const seam = String(sp.weld_seam || "").toLowerCase();
            const aDeg = parseFloat(sp.angle_deg) || 0;
            const a = aDeg * Math.PI / 180;
            if (seam.includes("longitudinal")) {
                // Dikiş Y boyunca (x≈0 merkez hattı), z=±sleeveR kovan yüzeyi;
                // numuneler hat boyunca dizilir, uzun eksen X (transverse).
                const li = longIndex.get(sp) || { i: 0, m: 1, side: 1 };
                const span = sleeveLen - 1.6;
                const y = li.m === 1 ? 0 : -span / 2 + (li.i + 0.5) * (span / li.m);
                const x = (li.i % 2 === 0 ? 0.12 : -0.12);
                const pos = new THREE.Vector3(x, y, li.side * sleeveR);
                this._addSpecimen(sp, pos, new THREE.Vector3(0, 0, li.side), new THREE.Vector3(1, 0, 0));
            } else if (seam.includes("sleeve_branch") || seam.includes("sb_fillet") || seam.includes("sb-")) {
                // Manşon-branşman köşe halkası: X-ekseni etrafında halka
                // (builder jWeld: x=sleeveR, yarıçap brR+0.30), saat telafili
                const jr = branchR + 0.30;
                const cy = zeroPhi.y * Math.cos(a) - zeroPhi.z * Math.sin(a);
                const cz = zeroPhi.y * Math.sin(a) + zeroPhi.z * Math.cos(a);
                const pos = new THREE.Vector3(sleeveR, cy * jr, cz * jr);
                this._addSpecimen(sp, pos, new THREE.Vector3(0, cy, cz).normalize(), new THREE.Vector3(1, 0, 0));
            } else if (seam.includes("branch") || seam.includes("groove")) {
                // Branşman eyeri: builder eyer eğrisi üzerinde; üst normal =
                // header yüzey normali, uzun eksen = eğriye transverse (n × teğet)
                const ty = zeroPhi.y * Math.cos(a) - zeroPhi.z * Math.sin(a);
                const tz = zeroPhi.y * Math.sin(a) + zeroPhi.z * Math.cos(a);
                const phiB = Math.atan2(tz, ty);
                let p;
                try { p = this.branchSaddlePoint(R, branchR, phiB, 0.1); }
                catch (_) { p = new THREE.Vector3(R + 0.3, branchR * Math.cos(phiB), branchR * Math.sin(phiB)); }
                const n = this.headerSurfaceNormal ? this.headerSurfaceNormal(p) : new THREE.Vector3(1, 0, 0);
                let curveTan = new THREE.Vector3(0, 1, 0);
                try {
                    const e = 0.05;
                    curveTan = this.branchSaddlePoint(R, branchR, phiB + e, 0.1)
                        .sub(this.branchSaddlePoint(R, branchR, phiB - e, 0.1));
                    if (curveTan.lengthSq() < 1e-10) curveTan = new THREE.Vector3(0, 1, 0);
                } catch (_) { /* varsayılan */ }
                const transverse = n.clone().cross(curveTan);
                if (transverse.lengthSq() < 1e-8) transverse.set(0, 1, 0);
                this._addSpecimen(sp, p, n, transverse);
            } else if (isPad) {
                // Pad/semer dış çevre halkası: builder createCurvedWeldRing aynası
                const ty = zeroPhi.y * Math.cos(a) - zeroPhi.z * Math.sin(a);
                const tz = zeroPhi.y * Math.sin(a) + zeroPhi.z * Math.cos(a);
                const hyp = Math.max(Math.hypot(ty, tz), 1e-6);
                const yW = padROut * (ty / hyp) * padYOff;
                const sW = padROut * (tz / hyp);
                const th = sW / R;
                const pos = new THREE.Vector3((R + 0.12) * Math.cos(th), yW, (R + 0.12) * Math.sin(th));
                this._addSpecimen(sp, pos, new THREE.Vector3(Math.cos(th), 0, Math.sin(th)).normalize(), axisY);
            } else {
                // fillet_ring / default (kovan uç halkaları y=±sleeveLen/2), saat telafili
                const half = list.filter(q => String(q.weld_seam || "").toLowerCase().includes("fillet")).indexOf(sp);
                const yRing = (half % 2 === 0) ? sleeveLen / 2 : -sleeveLen / 2;
                const dir = this._ringDirXZ(aDeg, zeroXZ);
                const pos = new THREE.Vector3(dir.x * (R + 0.3), yRing, dir.z * (R + 0.3));
                this._addSpecimen(sp, pos, dir, axisY);
                void fit;
            }
        });
    }

    // ================= Patlatma / highlight / picking =================
    setExplosionProgress(v) {
        this.targetProgress = Math.max(0, Math.min(1, v));
        this.isExploded = this.targetProgress > 0.05;
    }
    toggleExplode() {
        this.isExploded = !this.isExploded;
        this.targetProgress = this.isExploded ? 1 : 0;
        return this.isExploded;
    }
    toggleDimensions() {
        this.showDimensions = !this.showDimensions;
        this.specimenMeshes.forEach(g => g.traverse(o => {
            if (o.isSprite && o.userData.isDim) o.visible = this.showDimensions;
        }));
        return this.showDimensions;
    }
    resetCamera() {
        this.cameraRadius = 26; this.cameraTheta = Math.PI / 4; this.cameraPhi = Math.PI / 3;
        this.updateCameraOrbit();
    }

    highlightType(t) {
        if (!this.specimenMeshes) return;
        if (!t) {
            this.specimenMeshes.forEach(g => g.traverse(o => {
                if (o.isMesh) { o.material.transparent = false; o.material.opacity = 1; }
                if (o.isSprite) o.visible = !o.userData.isDim || this.showDimensions;
            }));
            return;
        }
        const target = String(t).toLowerCase();
        const match = (sp) => {
            const a = String(sp.type || "").toLowerCase(), b = String(sp.shape_type || "").toLowerCase(), c = String(sp.id || "").toLowerCase();
            if (target === "tensile" || target.includes("çekme")) return a.includes("tensile") || b.includes("tensile") || c.includes("-t");
            if (target.includes("nick") || target.includes("kırılma")) return a.includes("nick") || b.includes("nick") || c.includes("-nb");
            if (target.includes("root")) return a.includes("root") || b.includes("root") || c.includes("-rb");
            if (target.includes("face")) return a.includes("face") || b.includes("face") || c.includes("-fb");
            if (target.includes("side")) return a.includes("side") || b.includes("side") || c.includes("-sb");
            if (target.includes("charpy") || target.includes("darbe") || target.includes("cvn")) return a.includes("charpy") || b.includes("charpy") || c.includes("cvn");
            if (target.includes("macro") || target.includes("makro") || target.includes("hardness") || target.includes("sertlik")) return a.includes("makro") || a.includes("macro") || b.includes("macro") || c.includes("-mac");
            if (target.includes("ctod")) return a.includes("ctod") || b.includes("ctod");
            if (target.includes("discard") || target.includes("atık")) return b.includes("discard");
            return a.includes(target) || b.includes(target);
        };
        this.specimenMeshes.forEach(g => {
            const hit = match(g.userData.specimen || {});
            g.traverse(o => {
                if (o.isMesh) { o.material.transparent = true; o.material.opacity = hit ? 1 : 0.15; }
                if (o.isSprite) o.visible = hit && (!o.userData.isDim || this.showDimensions);
            });
        });
    }

    focusSpecimen(spId) {
        const t = this.specimenMeshes.find(m => m.userData?.specimen?.id === spId);
        if (t?.userData?.explodedPos && this.camera) {
            const p = t.userData.explodedPos;
            this.centerTarget = p.clone();
            this.updateCameraOrbit();
        }
    }

    updateForecastHUD() {
        const n = (this.forecastSpecimens || []).length;
        // Rozet Hızlı Önizleme başlığına aittir; modal örneği onu EZMEMELİ.
        const section = this.container && this.container.closest
            ? this.container.closest("#pwps-3d-first-glance-section")
            : null;
        const badge = section ? section.querySelector("#pwps-3d-fitting-badge") : null;
        if (badge && !badge.dataset.locked) badge.textContent = `${n} numune • dikiş üzerinde`;
    }

    _bindSpecimenPicking() {
        if (this._clickBound || !this.renderer) return;
        this._clickBound = true;
        const el = this.renderer.domElement;
        el.addEventListener("click", (e) => {
            const rect = el.getBoundingClientRect();
            this.mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
            this.mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
            this.raycaster.setFromCamera(this.mouse, this.camera);
            const objs = [];
            this.specimenMeshes.forEach(g => g.traverse(o => { if (o.isMesh && o.userData.specimen) objs.push(o); }));
            const hit = this.raycaster.intersectObjects(objs, false);
            if (hit.length && this.onSpecimenClicked) this.onSpecimenClicked(hit[0].object.userData.specimen);
        });
        el.addEventListener("mousemove", (e) => {
            const rect = el.getBoundingClientRect();
            this.mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
            this.mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
        });
    }

    _checkHover() {
        if (!this.camera || !this.specimenMeshes.length) return;
        this.raycaster.setFromCamera(this.mouse, this.camera);
        const objs = [];
        this.specimenMeshes.forEach(g => g.traverse(o => { if (o.isMesh && o.userData.specimen) objs.push(o); }));
        const hit = this.raycaster.intersectObjects(objs, false);
        const el = this.renderer?.domElement;
        if (hit.length) {
            if (el) el.style.cursor = "pointer";
            let grp = hit[0].object;
            while (grp && !this.specimenMeshes.includes(grp) && grp.parent) grp = grp.parent;
            if (this.hoveredSpecimen && this.hoveredSpecimen !== grp) this.hoveredSpecimen.scale.set(1, 1, 1);
            this.hoveredSpecimen = grp;
            if (grp) grp.scale.set(1.06, 1.06, 1.06);
        } else {
            if (el) el.style.cursor = "default";
            if (this.hoveredSpecimen) { this.hoveredSpecimen.scale.set(1, 1, 1); this.hoveredSpecimen = null; }
        }
    }

    _applyExplosionImmediate() {
        this.specimenMeshes.forEach(m => {
            m.position.lerpVectors(m.userData.basePos, m.userData.explodedPos, this.targetProgress);
        });
    }

    animate() {
        this.animationId = requestAnimationFrame(this.animate);
        if (document.hidden) return;
        if (this.container && (this.container.clientWidth === 0 || this.container.clientHeight === 0)) return;
        const speed = 0.09;
        this.explosionProgress += (this.targetProgress - this.explosionProgress) * speed;
        this.specimenMeshes.forEach((m, idx) => {
            m.position.lerpVectors(m.userData.basePos, m.userData.explodedPos, this.explosionProgress);
            const line = this.guideLines[idx];
            if (line) {
                const p = line.geometry.attributes.position;
                p.setXYZ(1, m.position.x, m.position.y, m.position.z);
                p.needsUpdate = true;
                line.computeLineDistances();
                line.visible = this.explosionProgress > 0.04;
            }
        });
        this._checkHover();
        if (this.camera) this.camera.lookAt(this.centerTarget || new THREE.Vector3(0, 0, 0));
        this.renderer.render(this.scene, this.camera);
    }
}

window.PqrForecastViewer3D = PqrForecastViewer3D;

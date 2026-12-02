/**
 * 2D Parametric SVG Weld Joint Simulator
 * Accurately renders bevel geometry, root face, root gap, and stacked pass layers.
 */

function _esc(v) {
    return String(v ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

function _layerPrefix(p) {
    const n = Number(p && p.layer_index);
    return (Number.isFinite(n) && n > 0) ? `L${n}·` : "";
}

// Yoğun paso modunda: kaynak alanının yanında isim listesi + her pasodan leader line/ok.
function _densePassLegend(items, geo) {
    const { width, height, centerX } = geo;
    const panelX = 405;
    const panelW = width - panelX - 12;
    const n = items.length;
    const cols = n > 32 ? 3 : (n > 16 ? 2 : 1);
    const rowsPerCol = Math.ceil(n / cols);
    const colW = panelW / cols;
    const rowsTop = 48;
    const rowH = Math.min(18, (height - rowsTop - 12) / Math.max(1, rowsPerCol));
    let out = "";
    // Leader lines (önce çizilir, panel üstüne gelir)
    items.forEach((it, i) => {
        const col = Math.floor(i / rowsPerCol);
        const row = i % rowsPerCol;
        const lx = panelX + col * colW;
        const ly = rowsTop + row * rowH + rowH / 2;
        const ex = lx - 8;
        const mx = ex - 22;
        const sx = (it.sx != null) ? it.sx : (centerX + it.wTop + 2);
        out += `<polyline points="${sx.toFixed(1)},${it.midY.toFixed(1)} ${mx.toFixed(1)},${it.midY.toFixed(1)} ${mx.toFixed(1)},${ly.toFixed(1)} ${ex.toFixed(1)},${ly.toFixed(1)}" fill="none" stroke="${it.color}" stroke-width="0.7" opacity="0.45"/>`;
        out += `<circle cx="${sx.toFixed(1)}" cy="${it.midY.toFixed(1)}" r="1.5" fill="${it.color}"/>`;
        out += `<polygon points="${ex.toFixed(1)},${ly.toFixed(1)} ${(ex - 4).toFixed(1)},${(ly - 2).toFixed(1)} ${(ex - 4).toFixed(1)},${(ly + 2).toFixed(1)}" fill="${it.color}"/>`;
    });
    out += `<rect x="${panelX}" y="24" width="${panelW}" height="${height - 36}" rx="6" fill="#020617" stroke="#334155" stroke-width="1"/>`;
    out += `<text x="${panelX + 10}" y="36" fill="#7dd3fc" font-size="9" font-weight="bold" font-family="monospace">PASO LİSTESİ (${n})</text>`;
    items.forEach((it, i) => {
        const col = Math.floor(i / rowsPerCol);
        const row = i % rowsPerCol;
        const lx = panelX + col * colW;
        const ly = rowsTop + row * rowH + rowH / 2;
        const maxChars = Math.max(8, Math.floor((colW - 30) / 3.6));
        const raw = String(it.label || "");
        const label = raw.length > maxChars ? raw.slice(0, maxChars - 1) + "…" : raw;
        const fs = Math.max(6.2, Math.min(8, rowH * 0.62)).toFixed(1);
        out += `<g style="cursor:pointer" onclick="window.jointSim.selectPass(${it.idx})">`;
        out += `<rect x="${(lx + 6).toFixed(1)}" y="${(ly - 3.2).toFixed(1)}" width="7" height="7" rx="1" fill="${it.color}"/>`;
        out += `<text x="${(lx + 17).toFixed(1)}" y="${(ly + 2.4).toFixed(1)}" fill="#e2e8f0" font-size="${fs}" font-family="monospace">${_esc(label)}</text>`;
        out += `<text x="${(lx + colW - 8).toFixed(1)}" y="${(ly + 2.4).toFixed(1)}" text-anchor="end" fill="#94a3b8" font-size="6.5" font-family="monospace">${_esc(it.thick)}</text>`;
        out += `</g>`;
    });
    return out;
}

class JointSimulator2D {
    constructor(containerId) {
        this.container = document.getElementById(containerId);
        this.selectedPassIndex = null;
        this.onPassSelected = null;
        this.lastConfig = null;
        this.hotTapView = "fillet"; // "fillet" or "longitudinal"
        this.onHotTapViewChange = null;

        // Render initial default bevel immediately so container is never empty
        if (this.container) {
            this.render({
                thicknessMm: 8.18,
                bevelAngle: 30,
                rootGapMm: 1.6,
                rootFaceMm: 1.6,
                manufacturingType: "girth_weld",
                passes: []
            });
        }
    }

    // Fitting başına Table B.3 kaynak listesi (2D seçici + backend hot_tap_view değerleri)
    static weldOptionsForFitting(fit) {
        if (fit === "reinforcement_pad" || fit === "saddle") {
            return [
                { value: "fillet", label: "Fillet Weld — Dış Köşe (Ana Boru)" },
                { value: "longitudinal", label: "Fillet Weld — İç Köşe (Boğaz)" },
                { value: "branch", label: "Branch Groove (Branşman Oluk)" }
            ];
        }
        if (fit === "full_encirclement_sleeve") {
            return [
                { value: "fillet", label: "Fillet Weld (Çevresel Köşe Halka)" },
                { value: "longitudinal", label: "Longitudinal Groove Seam (Boyuna Alın)" },
                { value: "branch", label: "Branch Groove (Branşman Oluk)" },
                { value: "sb_fillet", label: "Sleeve-to-Branch Fillet (Manşon-Branşman Köşe)" }
            ];
        }
        if (fit === "reinforcing_sleeve") {
            return [
                { value: "longitudinal", label: "Longitudinal Groove Seam (Boyuna Alın)" },
                { value: "branch", label: "Branch Groove (Branşman Oluk)" },
                { value: "fillet", label: "Branch Fillet W1 (Branşman Köşe)" }
            ];
        }
        return [
            { value: "fillet", label: "Fillet Weld (Çevresel Köşe) + Temper" },
            { value: "longitudinal", label: "Longitudinal Groove Seam (Boyuna Alın)" }
        ];
    }

    setHotTapView(view) {
        this.hotTapView = view;
        const sel = document.getElementById("hot-tap-weld-select");
        if (sel && [...sel.options].some(o => o.value === view)) sel.value = view;
        const cfg = this.lastConfig || { manufacturingType: "hot_tap", thicknessMm: 8.18 };
        cfg.manufacturingType = "hot_tap";
        this.render(cfg);

        if (typeof this.onHotTapViewChange === "function") {
            this.onHotTapViewChange(view);
        }
    }

    updateJoint(partialConfig) {
        const merged = { ...(this.lastConfig || {}), ...partialConfig };
        this.render(merged);
    }

    render(config) {
        if (!this.container) return;
        this.lastConfig = { ...config };

        try {
            const isHotTap = config.manufacturingType === "hot_tap" ||
                             (typeof config.category === "string" && config.category.includes("Annex B"));

        const tabsEl = document.getElementById("hot-tap-view-tabs");
        const simBadge = document.getElementById("joint-sim-badge");

        // API 1104 Section 10: Tamir ağzı görünümü
        const isRepair = config.manufacturingType === "repair_weld" || !!config.repairType;
        if (isRepair) {
            if (tabsEl) tabsEl.classList.add("hidden");
            if (simBadge) simBadge.textContent = "Tamir Ağzı (Sec.10)";
            this.renderRepairJoint(config);
            return;
        }

        if (tabsEl) {
            if (isHotTap) {
                tabsEl.classList.remove("hidden");
                if (simBadge) simBadge.textContent = "Hot-Tap Kesit";
            } else {
                tabsEl.classList.add("hidden");
                if (simBadge) simBadge.textContent = "2D Kesit";
            }
        }

        if (isHotTap) {
            const fit = config.fitting || "split_tee";
            const isPadOrSaddle = (fit === "reinforcement_pad" || fit === "saddle");
            if (this.hotTapView === "branch") {
                this.renderHotTapBranchGroove(config);
            } else if (this.hotTapView === "sb_fillet" || (fit === "reinforcing_sleeve" && this.hotTapView === "fillet")) {
                this.renderHotTapSleeveBranchFillet(config);
            } else if (this.hotTapView === "longitudinal") {
                if (isPadOrSaddle) {
                    this.renderHotTapPadBranch(config);
                } else {
                    this.renderHotTapLongitudinal(config);
                }
            } else {
                if (isPadOrSaddle) {
                    this.renderHotTapPadOuterFillet(config);
                } else {
                    this.renderHotTapFillet(config);
                }
            }
            return;
        }

        const isFilletStandard = !isHotTap && (
            config.weldCategory === "fillet" ||
            /[1-6]F/i.test(String(config.position || "")) ||
            /fillet|köşe/i.test(String(config.jointType || ""))
        );

        if (isFilletStandard) {
            if (simBadge) simBadge.textContent = "2D Köşe Kesit";
            this.renderStandardFilletJoint(config);
            return;
        }

        this.renderButtJoint(config);
        } catch (err) {
            // Hot-tap'te V-alın ağzına DÜŞME: fillet görünümü butt olarak gösterilmemeli.
            console.error("2D kesit çizim hatası (hot-tap dalı):", err, config);
            const hot = !!(config && (config.manufacturingType === "hot_tap" || String(config.category || "").includes("Annex B")));
            try {
                if (hot) {
                    this.container.innerHTML = `<div class="p-4 text-xs text-rose-300 font-mono">2D kesit çizilemedi (${_esc(err?.message || err)}). Görünümü değiştirip tekrar deneyin.</div>`;
                } else {
                    this.renderButtJoint({ ...(config || {}), manufacturingType: "girth_weld", category: "Category I" });
                }
            } catch (_) {}
        }
    }

    renderRepairJoint(config) {
        const { repairType = "full_thickness", repairAreaLengthMm = 100, passes = [], weldCategory = "groove", position = "" } = config || {};
        const isFilletRepair = weldCategory === "fillet" || /[1-6]F/i.test(String(position || ""));
        const width = 540, height = 265;
        const wallH = 112;
        const gx = width / 2;
        const wallTop = 64, wallBottom = wallTop + wallH;
        let groove, passOverlay = "";

        if (isFilletRepair) {
            const cornerX = gx, cornerY = wallBottom;
            const leg = 68;
            const repairList = Array.isArray(passes) && passes.length ? passes : [{ pass_number: 1, pass_type: "root" }, { pass_number: 2, pass_type: "cap" }];
            const denseColor = { root: "#10b981", hot: "#14b8a6", fill: "#0369a1", cap: "#0ea5e9", temper_bead: "#f59e0b" };
            for (let i = repairList.length - 1; i >= 0; i--) {
                const p = repairList[i];
                const f = (i + 1) / repairList.length;
                const L = leg * f;
                const col = denseColor[p.pass_type] || "#dc2626";
                passOverlay += `<polygon points="${cornerX},${cornerY} ${cornerX + L},${cornerY} ${cornerX},${cornerY - L}" fill="${col}" fill-opacity="0.72" stroke="#ffffff" stroke-width="0.9" class="cursor-pointer" onclick="window.jointSim.selectPass(${i})"><title>${_esc(p.pass_name || "Tamir Pasosu")} — P${p.pass_number || i + 1}</title></polygon>`;
            }
            const rtTr = { full_thickness: "Tam Kazı", internal_partial: "Kök Tarafı", external_partial: "Yüzey Tarafı", cover_pass: "Kapak Tamiri", back_weld: "Kök Tamiri" }[repairType] || repairType;
            this.container.innerHTML = `
            <svg viewBox="0 0 ${width} ${height}" class="w-full h-auto select-none">
                <rect x="12" y="10" width="285" height="22" rx="4" fill="#022c22" stroke="#10b981" stroke-width="1" />
                <text x="22" y="25" fill="#6ee7b7" font-size="11" font-weight="bold" font-family="sans-serif">KÖŞE TAMİR AĞZI: ${rtTr} (ASME IX / Sec.10)</text>
                <rect x="60" y="${wallBottom}" width="420" height="26" fill="#1e293b" stroke="#475569" stroke-width="1.5" />
                <rect x="${cornerX - 24}" y="${wallTop - 16}" width="24" height="${wallBottom - (wallTop - 16)}" fill="#334155" stroke="#64748b" stroke-width="1.5" />
                <polygon points="${cornerX},${cornerY} ${cornerX + leg},${cornerY} ${cornerX},${cornerY - leg}" fill="rgba(220,38,38,0.16)" stroke="#dc2626" stroke-width="1.5" stroke-dasharray="4,2" />
                ${passOverlay}
                <text x="${cornerX + 76}" y="${wallBottom - 36}" fill="#f87171" font-size="10.5" font-weight="bold" font-family="sans-serif">Köşe Tamir Kazısı — Alan: ${repairAreaLengthMm} mm</text>
                <text x="40" y="${wallBottom + 46}" fill="#94a3b8" font-size="10" font-family="sans-serif">Köşe tamir prosedürü: kazı derinliği + NDT doğrulaması + temper/kapak paso kontrolü.</text>
            </svg>`;
            return;
        }

        let boxX = gx - 40, boxWTop = 80, boxWBot = 80, boxY = wallTop, boxH = wallH;
        if (repairType === "full_thickness") {
            boxX = gx - 40; boxWTop = 80; boxWBot = 28; boxY = wallTop; boxH = wallH;
            groove = `<polygon points="${gx - 40},${wallTop} ${gx + 40},${wallTop} ${gx + 14},${wallBottom} ${gx - 14},${wallBottom}" fill="rgba(220,38,38,0.16)" stroke="#dc2626" stroke-width="1.5"/>`;
        } else if (repairType === "external_partial") {
            boxY = wallTop; boxH = wallH / 2;
            groove = `<rect x="${gx - 40}" y="${boxY}" width="80" height="${boxH}" fill="rgba(220,38,38,0.16)" stroke="#dc2626" stroke-width="1.5"/>`;
        } else if (repairType === "internal_partial") {
            boxY = wallTop + wallH / 2; boxH = wallH / 2;
            groove = `<rect x="${gx - 40}" y="${boxY}" width="80" height="${boxH}" fill="rgba(220,38,38,0.16)" stroke="#dc2626" stroke-width="1.5"/>`;
        } else if (repairType === "cover_pass") {
            boxX = gx - 44; boxWTop = 88; boxWBot = 88; boxY = wallTop; boxH = wallH / 4;
            groove = `<rect x="${gx - 44}" y="${boxY}" width="88" height="${boxH}" fill="rgba(220,38,38,0.16)" stroke="#dc2626" stroke-width="1.5"/>`;
        } else { // back_weld
            boxY = wallBottom - wallH / 4; boxH = wallH / 4;
            groove = `<rect x="${gx - 40}" y="${boxY}" width="80" height="${boxH}" fill="rgba(220,38,38,0.16)" stroke="#dc2626" stroke-width="1.5"/>`;
        }

        if (Array.isArray(passes) && passes.length > 0) {
            const denseColor = { root: "#10b981", hot: "#14b8a6", fill: "#0369a1", cap: "#0ea5e9", temper_bead: "#f59e0b" };
            const n = passes.length;
            const bandH = boxH / n;
            passes.forEach((p, i) => {
                const yB = boxY + boxH - i * bandH;
                const yT = yB - bandH;
                const tB = (boxY + boxH - yB) / boxH;
                const tT = (boxY + boxH - yT) / boxH;
                const hwB = (boxWBot + (boxWTop - boxWBot) * tB) / 2;
                const hwT = (boxWBot + (boxWTop - boxWBot) * tT) / 2;
                const col = denseColor[p.pass_type] || "#0369a1";
                const isSel = this.selectedPassIndex === i;
                passOverlay += `<polygon points="${(gx - hwB).toFixed(1)},${yB.toFixed(1)} ${(gx + hwB).toFixed(1)},${yB.toFixed(1)} ${(gx + hwT).toFixed(1)},${yT.toFixed(1)} ${(gx - hwT).toFixed(1)},${yT.toFixed(1)}" fill="${isSel ? "#f59e0b" : col}" fill-opacity="0.82" stroke="#f8fafc" stroke-width="0.8" class="cursor-pointer" onclick="window.jointSim.selectPass(${i})"><title>${_esc(p.pass_name || p.pass_type)} — P${p.pass_number || i + 1}</title></polygon>`;
            });
        }

        const rtTr = { full_thickness: "Tam Kalınlık", internal_partial: "İç Kısmi", external_partial: "Dış Kısmi", cover_pass: "Kapak Pasosu", back_weld: "Arka/Kök" }[repairType] || repairType;
        this.container.innerHTML = `
        <svg viewBox="0 0 ${width} ${height}" class="w-full h-auto select-none">
            <rect x="12" y="10" width="250" height="22" rx="4" fill="#022c22" stroke="#10b981" stroke-width="1" />
            <text x="22" y="25" fill="#6ee7b7" font-size="11" font-weight="bold" font-family="sans-serif">TAMİR AĞZI: ${rtTr} (API 1104 Sec.10)</text>
            <rect x="40" y="${wallTop}" width="${width - 80}" height="${wallH}" fill="#1e293b" stroke="#475569" stroke-width="1.5" />
            <line x1="40" y1="${wallTop + wallH / 2}" x2="${width - 40}" y2="${wallTop + wallH / 2}" stroke="#334155" stroke-width="0.8" stroke-dasharray="4,4" />
            ${groove}
            ${passOverlay}
            <text x="${gx - 70}" y="${wallTop - 8}" fill="#f87171" font-size="10.5" font-weight="bold" font-family="sans-serif">Tamir Ağzı (Excavation) — min. 50 mm</text>
            <text x="40" y="${wallTop + wallH + 20}" fill="#94a3b8" font-size="10" font-family="sans-serif">Table 9 Essential Variables: process/filler VEYA uygulama yöntemi, tamir tipi, kazı yeri, pah ±%25.</text>
            <text x="40" y="${wallTop + wallH + 36}" fill="#94a3b8" font-size="10" font-family="sans-serif">Table 11 kuponları: tamir tipi ve et kalınlığına göre Çekme/Kök/Yüz/Yan Eğme. Alan: ${repairAreaLengthMm} mm.</text>
        </svg>`;
    }

    renderStandardFilletJoint(config) {
        const {
            thicknessMm = 8.18,
            productForm = "pipe",
            position = "5F",
            passes = []
        } = config || {};
        let tVal = typeof thicknessMm === "string" ? parseFloat(thicknessMm.replace(",", ".")) : Number(thicknessMm);
        if (isNaN(tVal) || tVal <= 0) tVal = 8.18;

        const legMm = Math.max(4.0, Math.min(tVal, 16.0));
        const throatMm = 0.707 * legMm;
        const width = 540, height = 280;
        const baseY = 205;
        const baseH = 30;
        const cornerX = 240;
        const webW = 30;
        const legPx = Math.max(46, Math.min(86, legMm * 6.5));
        const list = Array.isArray(passes) && passes.length > 0
            ? passes
            : [{ pass_number: 1, pass_type: "root", pass_name: "Kök Pasosu" }, { pass_number: 2, pass_type: "fill", pass_name: "Dolgu" }, { pass_number: 3, pass_type: "cap", pass_name: "Kapak" }];
        const denseColor = { root: "#10b981", hot: "#14b8a6", fill: "#0369a1", cap: "#0ea5e9", temper_bead: "#f59e0b" };

        let passesSvg = "";
        for (let i = list.length - 1; i >= 0; i--) {
            const p = list[i];
            const f = (i + 1) / list.length;
            const L = legPx * f;
            const isSel = this.selectedPassIndex === i;
            const col = isSel ? "#f59e0b" : (denseColor[p.pass_type] || "#0369a1");
            const pNum = Number(p.pass_number) || (i + 1);
            passesSvg += `
                <polygon id="pass-path-${i}" points="${cornerX},${baseY} ${cornerX + L},${baseY} ${cornerX},${baseY - L}"
                         fill="${col}" stroke="${isSel ? "#ffffff" : "#0f172a"}" stroke-width="1.4"
                         class="cursor-pointer transition-opacity hover:opacity-90"
                         onclick="window.jointSim.selectPass(${i})">
                    <title>${_esc(p.pass_name || p.pass_type)} — P${pNum}</title>
                </polygon>`;
        }

        // Throat line (0.707 * leg from corner to hypotenuse)
        const throatEndX = cornerX + legPx * 0.5;
        const throatEndY = baseY - legPx * 0.5;
        const memberTopLabel = productForm === "pipe" ? "FLANŞ / MANŞON / BRANŞMAN" : "DİK PLAKA (WEB)";
        const memberBotLabel = productForm === "pipe" ? "ANA BORU CİDARI (HEADER)" : "TABAN PLAKASI (BASE PLATE)";

        this.container.innerHTML = `
        <svg viewBox="0 0 ${width} ${height}" class="w-full h-auto select-none">
            <defs>
                <pattern id="filletMetalHatch" width="10" height="10" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
                    <line x1="0" y1="0" x2="0" y2="10" stroke="#94a3b8" stroke-width="1" opacity="0.35" />
                </pattern>
            </defs>
            <rect x="12" y="10" width="210" height="22" rx="4" fill="#022c22" stroke="#10b981" stroke-width="1" />
            <text x="117" y="25" text-anchor="middle" fill="#34d399" font-size="10" font-family="monospace" font-weight="bold">
                KÖŞE KESİT (${_esc(position || "5F")}) · t = ${tVal.toFixed(1)} mm
            </text>

            <!-- Base Horizontal Member -->
            <rect x="70" y="${baseY}" width="400" height="${baseH}" fill="url(#filletMetalHatch)" stroke="#475569" stroke-width="2" />
            <text x="270" y="${baseY + 19}" text-anchor="middle" fill="#94a3b8" font-size="10" font-family="monospace" font-weight="bold">${memberBotLabel}</text>

            <!-- Vertical Member -->
            <rect x="${cornerX - webW}" y="48" width="${webW}" height="${baseY - 48}" fill="url(#filletMetalHatch)" stroke="#475569" stroke-width="2" />
            <text x="${cornerX - webW - 10}" y="115" text-anchor="end" fill="#94a3b8" font-size="9.5" font-family="monospace" font-weight="bold">${memberTopLabel}</text>

            <!-- Fillet Weld Layers -->
            ${passesSvg}

            <!-- Throat Dimension a = 0.707 * leg -->
            <line x1="${cornerX}" y1="${baseY}" x2="${throatEndX}" y2="${throatEndY}" stroke="#fbbf24" stroke-width="1.5" stroke-dasharray="3,2" />
            <text x="${throatEndX + 12}" y="${throatEndY - 8}" fill="#fbbf24" font-size="10" font-family="monospace" font-weight="bold">
                Boğaz (a) ≈ ${throatMm.toFixed(1)} mm
            </text>

            <!-- Leg z Dimension -->
            <line x1="${cornerX}" y1="${baseY + 40}" x2="${cornerX + legPx}" y2="${baseY + 40}" stroke="#38bdf8" stroke-width="1.3" />
            <polygon points="${cornerX},${baseY + 40} ${cornerX + 5},${baseY + 37} ${cornerX + 5},${baseY + 43}" fill="#38bdf8" />
            <polygon points="${cornerX + legPx},${baseY + 40} ${cornerX + legPx - 5},${baseY + 37} ${cornerX + legPx - 5},${baseY + 43}" fill="#38bdf8" />
            <text x="${cornerX + legPx / 2}" y="${baseY + 54}" text-anchor="middle" fill="#38bdf8" font-size="9.5" font-family="monospace" font-weight="bold">
                Bacak (z) ≈ ${legMm.toFixed(1)} mm · a = 0.707·z
            </text>
        </svg>`;
    }

    renderButtJoint(config) {
        const {
            thicknessMm = 8.18,
            bevelAngle = 30,
            rootFaceMm = 1.6,
            rootGapMm = 1.6,
            passes = []
        } = config;

        // Clean thickness, gap, face, bevel parsing (robust against comma decimals like "8,18")
        let tVal = typeof thicknessMm === "string" ? parseFloat(thicknessMm.replace(",", ".")) : Number(thicknessMm);
        if (isNaN(tVal) || tVal <= 0) tVal = 8.18;

        let gVal = typeof rootGapMm === "string" ? parseFloat(rootGapMm.replace(",", ".")) : Number(rootGapMm);
        if (isNaN(gVal) || gVal < 0) gVal = 1.6;

        let fVal = typeof rootFaceMm === "string" ? parseFloat(rootFaceMm.replace(",", ".")) : Number(rootFaceMm);
        if (isNaN(fVal) || fVal < 0) fVal = 1.6;

        let bVal = typeof bevelAngle === "string" ? parseFloat(bevelAngle.replace(",", ".")) : Number(bevelAngle);
        if (isNaN(bVal) || bVal <= 0) bVal = 30.0;

        // Viewbox dimensions - 100% positive coordinate space to prevent browser/container boundary clipping
        const totalPasses = passes.length;
        const dense = totalPasses > 6;   // çok paso: isimler yanda liste + leader line
        const width = dense ? 760 : 540;
        // Yoğun modda kaynağı dikeyde büyüt: çok pasoda her paso yeterli yükseklik alsın.
        const scale = dense ? Math.min(220 / tVal, 15) : Math.min(200 / (tVal * 2.2), 15);
        const weldH = tVal * scale;
        const height = dense ? Math.max(300, weldH + 120) : 280;
        const baselineY = dense ? height - 60 : 220; // Bottom surface of pipe (ID)
        const topY = baselineY - weldH; // Top surface of pipe (OD)
        
        const gapPx = gVal * scale;
        const facePx = fVal * scale;
        const rad = (bVal * Math.PI) / 180;
        
        // Calculate groove top opening
        const bevelWidth = Math.max(0, (tVal - fVal)) * Math.tan(rad) * scale;
        // Yoğun mod: geniş ağız + sağdaki liste paneli çakışmasın diye merkezi dinamik seç.
        const centerX = dense ? Math.min(250, Math.max(140, bevelWidth + 80)) : 295;
        const leftRootX = centerX - (gapPx / 2);
        const rightRootX = centerX + (gapPx / 2);
        
        const leftTopX = leftRootX - bevelWidth;
        const rightTopX = rightRootX + bevelWidth;

        // Base Metal Plates
        const leftPlateWidth = dense ? 60 : 140;
        const rightPlateWidth = dense ? 60 : 140;

        // SVG Path definition with 100% positive coordinates (0 to 540)
        let svg = `
        <svg viewBox="0 0 ${width} ${height}" class="w-full h-auto select-none">
            <defs>
                <pattern id="metalHatch" width="10" height="10" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
                    <line x1="0" y1="0" x2="0" y2="10" stroke="#94a3b8" stroke-width="1" opacity="0.4" />
                </pattern>
                <linearGradient id="weldBeadGradient" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.85"/>
                    <stop offset="100%" stop-color="#0284c7" stop-opacity="0.95"/>
                </linearGradient>
                <linearGradient id="weldActiveGradient" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#f59e0b" stop-opacity="0.95"/>
                    <stop offset="100%" stop-color="#d97706" stop-opacity="1.0"/>
                </linearGradient>
            </defs>

            <!-- Top Left HUD Quick-Info for Thickness (Double protection against clipping) -->
            <g class="joint-quick-info">
                <rect x="12" y="10" width="140" height="22" rx="4" fill="#022c22" stroke="#10b981" stroke-width="1" />
                <text x="82" y="24" text-anchor="middle" fill="#34d399" font-size="10" font-family="monospace" font-weight="bold">
                    Et Kalınlığı: ${tVal.toFixed(2).replace(/\.?0+$/, '')} mm
                </text>
            </g>

            <!-- Grid & Dimensions -->
            <line x1="20" y1="${baselineY}" x2="${width - 20}" y2="${baselineY}" stroke="#64748b" stroke-dasharray="4,4" stroke-width="1" />
            <line x1="20" y1="${topY}" x2="${width - 20}" y2="${topY}" stroke="#64748b" stroke-dasharray="4,4" stroke-width="1" />

            <!-- Left Base Metal Plate -->
            <path d="M ${leftTopX - leftPlateWidth} ${topY}
                     L ${leftTopX} ${topY}
                     L ${leftRootX} ${baselineY - facePx}
                     L ${leftRootX} ${baselineY}
                     L ${leftTopX - leftPlateWidth} ${baselineY} Z"
                  fill="url(#metalHatch)" stroke="#475569" stroke-width="2" />

            <!-- Right Base Metal Plate -->
            <path d="M ${rightTopX} ${topY}
                     L ${rightTopX + rightPlateWidth} ${topY}
                     L ${rightTopX + rightPlateWidth} ${baselineY}
                     L ${rightRootX} ${baselineY}
                     L ${rightRootX} ${baselineY - facePx} Z"
                  fill="url(#metalHatch)" stroke="#475569" stroke-width="2" />

            <!-- Joint Centerline -->
            <line x1="${centerX}" y1="${topY - 25}" x2="${centerX}" y2="${baselineY + 25}" stroke="#ef4444" stroke-dasharray="6,3" stroke-width="1" />

            <!-- Layered Weld Passes -->
            <g id="weld-passes-group">
        `;

        // Render passes inside the groove. Aynı layer_index'e sahip pasolar (split-pass bead'leri)
        // dikeyde üst üste değil, katman içinde YAN YANA gösterilir.
        if (totalPasses > 0) {
            const legendItems = [];
            const denseColor = { root: "#10b981", hot: "#14b8a6", fill: "#0369a1", cap: "#0ea5e9", temper_bead: "#f59e0b" };
            const widthAtY = (y) => Math.min(Math.max(0, (baselineY - facePx) - y) * Math.tan(rad), bevelWidth) + (gapPx / 2);

            // Layer grupları: expanded bead'ler aynı layer_index'i paylaşır.
            const layerMap = new Map();
            passes.forEach((p, idx) => {
                const li = Number(p.layer_index);
                const key = (Number.isFinite(li) && li > 0) ? li : (idx + 1);
                if (!layerMap.has(key)) layerMap.set(key, []);
                layerMap.get(key).push({ p, idx });
            });
            const layers = Array.from(layerMap.entries())
                .sort((a, b) => a[0] - b[0])
                .map(([key, items]) => ({ key, items }));

            const layerThickness = (items) => {
                const v = items.map(it => Number(it.p.layer_thickness_mm)).find(v => !isNaN(v) && v > 0);
                return v || (tVal / Math.max(1, layers.length));
            };
            const rawLayerTh = layers.map(l => layerThickness(l.items));
            const sumLayerTh = rawLayerTh.reduce((a, b) => a + b, 0) || tVal;
            const layerHeights = rawLayerTh.map(th => (th / sumLayerTh) * weldH);

            let currentY = baselineY;
            layers.forEach((layer, li) => {
                const hPx = layerHeights[li];
                const yBottom = currentY;
                const yTop = currentY - hPx;
                currentY = yTop;
                const wBot = widthAtY(yBottom);
                const wTop = widthAtY(yTop);
                const m = layer.items.length;
                const isTopLayer = li === layers.length - 1;

                layer.items.forEach((item, j) => {
                    const { p, idx } = item;
                    const isSelected = this.selectedPassIndex === idx;
                    const pType = p.pass_type || (idx === 0 ? "root" : (idx === totalPasses - 1 ? "cap" : "fill"));
                    const typeColor = denseColor[pType] || "#0369a1";
                    const fillGrad = isSelected ? "url(#weldActiveGradient)" : (dense ? typeColor : "url(#weldBeadGradient)");
                    const strokeColor = isSelected ? "#ffffff" : "#0369a1";

                    const u0 = j / m, u1 = (j + 1) / m;
                    const xb0 = centerX - wBot + 2 * wBot * u0;
                    const xb1 = centerX - wBot + 2 * wBot * u1;
                    const xt0 = centerX - wTop + 2 * wTop * u0;
                    const xt1 = centerX - wTop + 2 * wTop * u1;
                    const isSingleCap = isTopLayer && m === 1;
                    const crownPeak = topY - (2.0 * scale);

                    const d = isSingleCap
                        ? `M ${xb0} ${yBottom} L ${xb1} ${yBottom} L ${xt1} ${yTop} Q ${centerX} ${crownPeak} ${xt0} ${yTop} Z`
                        : `M ${xb0} ${yBottom} L ${xb1} ${yBottom} L ${xt1} ${yTop} L ${xt0} ${yTop} Z`;

                    const layerNum = Number(p.layer_index);
                    const layerPrefix = (Number.isFinite(layerNum) && layerNum > 0) ? `L${layerNum}·` : `L${layer.key}·`;
                    const passNo = Number(p.pass_number) || (idx + 1);
                    const thickVal = Number(p.layer_thickness_mm);
                    const layerThicknessText = (!isNaN(thickVal) && thickVal > 0)
                        ? thickVal.toFixed(1) + "mm"
                        : layerThickness(layer.items).toFixed(1) + "mm";
                    const cx = (xb0 + xb1) / 2;
                    const sliceW = Math.abs(xb1 - xb0);
                    legendItems.push({
                        idx, midY: yBottom - hPx / 2, wTop: sliceW / 2, sx: xb1 + 2, color: typeColor,
                        label: `${layerPrefix}P${passNo}${m > 1 ? ` B${j + 1}/${m}` : ""} ${p.pass_name || pType}`,
                        thick: layerThicknessText,
                    });

                    svg += `
                    <path id="pass-path-${idx}"
                          d="${d}"
                          fill="${fillGrad}"
                          stroke="${strokeColor}"
                          stroke-width="1.5"
                          class="cursor-pointer transition-all duration-200 hover:opacity-90"
                          onclick="window.jointSim.selectPass(${idx})"
                    >
                        <title>${_esc(p.pass_name)} - ${_esc(p.filler_metal)} (Katman: ${layerThicknessText}, ${p.amperage}A, ${p.voltage}V, ${p.heat_input_kj_mm} kJ/mm${(Number(p.bead_count) > 1 ? `, yan yana ${p.bead_count} paso` : "")})</title>
                    </path>
                    ${(() => {
                        const beadCount = Number(p.bead_count) || 1;
                        if (beadCount <= 1 || m > 1) return "";
                        let bl = "";
                        for (let k = 1; k < beadCount; k++) {
                            const u = k / beadCount;
                            const xb = centerX - wBot + 2 * wBot * u;
                            const xt = centerX - wTop + 2 * wTop * u;
                            bl += `<line x1="${xb.toFixed(1)}" y1="${yBottom.toFixed(1)}" x2="${xt.toFixed(1)}" y2="${yTop.toFixed(1)}" stroke="#fbbf24" stroke-width="0.9" stroke-dasharray="3,2" />`;
                        }
                        return bl;
                    })()}
                    ${(() => {
                        const label = `${layerPrefix}P${passNo}`;
                        const fs = Math.max(5.5, Math.min(dense ? 8.5 : 10, sliceW * 0.30, hPx * 0.62));
                        const showThick = !dense && hPx >= 10;
                        if (hPx < 4 || sliceW < 10) return "";
                        return `<text x="${cx.toFixed(1)}" y="${(yBottom - hPx / 2 + Math.max(2, hPx * 0.32)).toFixed(1)}" text-anchor="middle" fill="${isSelected ? '#ffffff' : '#f8fafc'}" font-size="${fs.toFixed(1)}" font-weight="bold" class="pointer-events-none select-none">${label}${showThick ? `<tspan font-size="${Math.max(5.5, fs - 1.5).toFixed(1)}" fill="${isSelected ? '#fef3c7' : '#bae6fd'}"> (${layerThicknessText})</tspan>` : ""}</text>`;
                    })()}
                    `;
                });
            });

            if (dense && legendItems.length) {
                svg += _densePassLegend(legendItems, { width, height, centerX });
            }
        }

        // Dimension annotations
        const formattedT = tVal.toFixed(2).replace(/\.?0+$/, '') + ' mm';
        const formattedGap = gVal.toFixed(1) + ' mm';
        const formattedFace = fVal.toFixed(1) + ' mm';

        const plateLeftEdgeX = leftTopX - leftPlateWidth;
        const dimLineX = Math.max(88, plateLeftEdgeX - 18);
        const badgeX = Math.max(6, dimLineX - 80);

        svg += `
            </g>
            <!-- Dimension Labels -->
            <!-- Root Gap -->
            <line x1="${leftRootX}" y1="${baselineY + 12}" x2="${rightRootX}" y2="${baselineY + 12}" stroke="#38bdf8" stroke-width="1.2" />
            <polygon points="${leftRootX},${baselineY + 12} ${leftRootX + 4},${baselineY + 9} ${leftRootX + 4},${baselineY + 15}" fill="#38bdf8" />
            <polygon points="${rightRootX},${baselineY + 12} ${rightRootX - 4},${baselineY + 9} ${rightRootX - 4},${baselineY + 15}" fill="#38bdf8" />
            <text x="${centerX}" y="${baselineY + 26}" text-anchor="middle" fill="#38bdf8" font-size="9" font-family="monospace" font-weight="bold">
                Kök Boşluğu: ${formattedGap}
            </text>

            <!-- Root Face -->
            ${fVal > 0 ? `
            <line x1="${rightRootX + 6}" y1="${baselineY - facePx}" x2="${rightTopX + 24}" y2="${baselineY - facePx}" stroke="#818cf8" stroke-dasharray="2,2" stroke-width="0.9" />
            <line x1="${rightRootX + 6}" y1="${baselineY}" x2="${rightTopX + 24}" y2="${baselineY}" stroke="#818cf8" stroke-dasharray="2,2" stroke-width="0.9" />
            <line x1="${rightTopX + 18}" y1="${baselineY - facePx}" x2="${rightTopX + 18}" y2="${baselineY}" stroke="#818cf8" stroke-width="1.3" />
            <text x="${rightTopX + 24}" y="${baselineY - facePx / 2 + 3}" fill="#818cf8" font-size="9" font-family="monospace" font-weight="bold">
                Kök Yüzü: ${formattedFace}
            </text>` : ""}

            <!-- Bevel Angle -->
            <path d="M ${rightTopX - 15} ${topY} A 18 18 0 0 1 ${rightRootX + 8} ${topY + 22}" fill="none" stroke="#f59e0b" stroke-width="1" stroke-dasharray="2,2" />
            <text x="${rightTopX + 8}" y="${topY - 6}" fill="#f59e0b" font-size="9.5" font-family="monospace" font-weight="bold">
                Pah (Yarım): ${bVal}° (Toplam: ${(bVal * 2).toFixed(0)}°)
            </text>

            <!-- Wall Thickness t (Dimension line with witness lines and full decimal badge in positive space) -->
            <g class="thickness-dimension">
                <!-- Witness Extension Lines -->
                <line x1="${dimLineX - 5}" y1="${topY}" x2="${plateLeftEdgeX + 15}" y2="${topY}" stroke="#10b981" stroke-dasharray="3,3" stroke-width="1" opacity="0.6" />
                <line x1="${dimLineX - 5}" y1="${baselineY}" x2="${plateLeftEdgeX + 15}" y2="${baselineY}" stroke="#10b981" stroke-dasharray="3,3" stroke-width="1" opacity="0.6" />
                
                <!-- Vertical Dimension Line with Arrowheads -->
                <line x1="${dimLineX}" y1="${topY}" x2="${dimLineX}" y2="${baselineY}" stroke="#10b981" stroke-width="1.5" />
                <polygon points="${dimLineX - 3},${topY + 6} ${dimLineX},${topY} ${dimLineX + 3},${topY + 6}" fill="#10b981" />
                <polygon points="${dimLineX - 3},${baselineY - 6} ${dimLineX},${baselineY} ${dimLineX + 3},${baselineY - 6}" fill="#10b981" />
                
                <!-- Thickness Badge - Positioned in completely positive space (x >= 6) with no clipping -->
                <rect x="${badgeX}" y="${(topY + baselineY) / 2 - 12}" width="76" height="24" rx="4" fill="#022c22" stroke="#10b981" stroke-width="1.2" />
                <text x="${badgeX + 38}" y="${(topY + baselineY) / 2 + 4}" text-anchor="middle" fill="#34d399" font-size="11" font-weight="bold" font-family="monospace">
                    t = ${formattedT}
                </text>
            </g>
        </svg>
        `;

        this.container.innerHTML = svg;
    }

    renderHotTapFillet(config) {
        const {
            thicknessMm = 8.18,
            fitting = "split_tee",
            passes = []
        } = config;

        let thVal = typeof thicknessMm === "string" ? parseFloat(thicknessMm.replace(",", ".")) : Number(thicknessMm);
        if (isNaN(thVal) || thVal <= 0) thVal = 8.18;

        let tfVal = typeof config.fittingThicknessMm !== "undefined"
            ? parseFloat(String(config.fittingThicknessMm).replace(",", "."))
            : (typeof config.fitting_thickness_mm !== "undefined"
                ? parseFloat(String(config.fitting_thickness_mm).replace(",", "."))
                : 9.5);
        if (isNaN(tfVal) || tfVal <= 0) tfVal = 9.5;

        const isPad = (fitting === "reinforcement_pad");
        const isSaddle = (fitting === "saddle");
        const isTypeA = (fitting === "reinforcing_sleeve");
        const isFullSleeve = (fitting === "full_encirclement_sleeve");

        // ASME B31.8 Figure I-1.1-4 Calculations:
        // Gap: ~1.6 mm clearance gap; bacak 1.0t+gap … 1.4t+gap (t = boru cidarı)
        const gapMm = 1.6;
        const legMin = (1.0 * thVal) + gapMm;
        const legMax = (1.4 * thVal) + gapMm;
        const filletLegMm = Math.max(legMin, Math.min(tfVal, 1.2 * thVal + gapMm));
        // End face = 1.4 × kovan hesap cidarı (max); girilmezse boru cidarı kullanılır
        const tReqIn = parseFloat(String(config.sleeveReqThicknessMm ?? config.sleeve_required_thickness_mm ?? "").replace(",", "."));
        const tReqVal = (!isNaN(tReqIn) && tReqIn > 0) ? tReqIn : thVal;
        const maxEndFace = 1.4 * tReqVal;
        const needsTaper = (tfVal > maxEndFace);
        const endFaceMm = needsTaper ? maxEndFace : tfVal;
        // Boğaz: a = 0.707 × bacak (Fig: effective throat 0.7t–1.0t)
        const throatMm = Math.round(0.707 * filletLegMm * 100) / 100;
        // Dikey bacak endFace ile sınırlı (ince tf'de üst köşe kenardan kopmaz)
        const legVmm = Math.min(filletLegMm, endFaceMm);
        // Paso bantları (backend fillet dizilimiyle aynı tip-renk haritası)
        const ftList = (Array.isArray(passes) && passes.length > 0) ? passes
            : [{ pass_type: "root" }, { pass_type: "fill" }, { pass_type: "cap" }];
        const ftN = ftList.length;
        const ftThickOf = (p) => {
            const v = Number(p.layer_thickness_mm);
            if (!isNaN(v) && v > 0) return v;
            if (p.pass_type === "root" || p.pass_type === "cap") return 1.8;
            if (p.pass_type === "temper_bead") return 1.5;
            return 2.0;
        };
        const ftTotalT = ftList.reduce((a, p) => a + ftThickOf(p), 0) || 1;
        const ftFillOf = (t) => t === "root" ? "#065f46" : (t === "hot" ? "#047857" : (t === "cap" ? "#0ea5e9" : (t === "temper_bead" ? "#f59e0b" : "#0369a1")));
        const ftPtOf = (p, i) => p.pass_type || (i === 0 ? "root" : (i === ftN - 1 ? "cap" : "fill"));
        const ftF = (P) => `${P[0].toFixed(1)},${P[1].toFixed(1)}`;
        const ftBands = (A, B, C, labX, anchor) => {
            let acc = 0, s = "";
            ftList.forEach((p, i) => {
                const f0 = acc; acc += ftThickOf(p) / ftTotalT; const f1 = acc;
                const q = (M, f) => [A[0] + (M[0] - A[0]) * f, A[1] + (M[1] - A[1]) * f];
                const b1 = q(B, f0), b2 = q(B, f1), c2 = q(C, f1), c1 = q(C, f0);
                const sel = this.selectedPassIndex === i;
                const ftLayerNum = Number(p.layer_index);
                const ftLayerPrefix = (Number.isFinite(ftLayerNum) && ftLayerNum > 0) ? `L${ftLayerNum}·` : "";
                const ftHi = p.heat_input_kj_mm;
                const ftHiTxt = (ftHi !== null && ftHi !== undefined && ftHi !== "") ? ` – ${ftHi} kJ/mm` : "";
                const ftBeadTxt = (Number(p.bead_count) > 1) ? ` – yan yana ${p.bead_count} paso` : "";
                s += `<polygon points="${ftF(b1)} ${ftF(b2)} ${ftF(c2)} ${ftF(c1)}" fill="${ftFillOf(ftPtOf(p, i))}" stroke="${sel ? "#ffffff" : "#e2e8f0"}" stroke-width="${sel ? 1.6 : 0.7}" opacity="0.92" onclick="window.jointSim.selectPass(${i})" style="cursor:pointer"><title>${_layerPrefix(p)}P${i + 1} ${ftPtOf(p, i)}${ftHiTxt}${ftBeadTxt}</title></polygon>`;
                // P1.2 Split-pass: yan yana bead sınırları
                if (Number(p.bead_count) > 1) {
                    for (let k = 1; k < Number(p.bead_count); k++) {
                        const u = k / Number(p.bead_count);
                        const e1 = [b1[0] + (c1[0] - b1[0]) * u, b1[1] + (c1[1] - b1[1]) * u];
                        const e2 = [b2[0] + (c2[0] - b2[0]) * u, b2[1] + (c2[1] - b2[1]) * u];
                        s += `<line x1="${e1[0].toFixed(1)}" y1="${e1[1].toFixed(1)}" x2="${e2[0].toFixed(1)}" y2="${e2[1].toFixed(1)}" stroke="#fbbf24" stroke-width="0.8" stroke-dasharray="3,2"/>`;
                    }
                }
                if (ftN <= 4) {
                    const fm = f0 + (f1 - f0) / 2, my = A[1] + (B[1] - A[1]) * fm;
                    s += `<text x="${labX}" y="${(my + 2.5).toFixed(1)}" text-anchor="${anchor}" fill="#e2e8f0" font-size="7" font-family="monospace" font-weight="bold">${_layerPrefix(p)}P${i + 1}</text>`;
                }
            });
            if (ftN > 4) {
                s += `<text x="${labX}" y="${((A[1] + B[1]) / 2 + 2.5).toFixed(1)}" text-anchor="${anchor}" fill="#e2e8f0" font-size="7" font-family="monospace" font-weight="bold">P1–P${ftN}</text>`;
            }
            s += `<line x1="${B[0]}" y1="${B[1]}" x2="${C[0]}" y2="${C[1]}" stroke="#f8fafc" stroke-width="1.2" opacity="0.9" />`;
            return s;
        };

        const width = 540;
        const height = 280;
        const scale = Math.min(180 / ((thVal + tfVal) * 1.5), 11);

        const baselineY = 230; // ID of carrier pipe
        const carrierTopY = baselineY - (thVal * scale); // OD of carrier pipe
        const sleeveTopY = carrierTopY - (tfVal * scale); // Top of sleeve plate
        const sleeveLeftX = 35;
        const sleeveRightX = 250;
        const filletToeX = sleeveRightX + (filletLegMm * scale);

        // Taper coordinates if tf > 1.4 th
        const taperFaceTopY = carrierTopY - (endFaceMm * scale);
        const taperStartX = sleeveRightX - ((tfVal - endFaceMm) * scale); // 45 degree taper: dx = dy

        let fittingTitle = "SPLIT-TEE";
        if (isPad) fittingTitle = "REINFORCEMENT PAD (Dairesel)";
        else if (isSaddle) fittingTitle = "WELDING SADDLE (Semer)";
        else if (isFullSleeve) fittingTitle = "FULL ENCIRCLEMENT SLEEVE (Tip B)";
        else if (isTypeA) fittingTitle = "REINFORCING SLEEVE (Tip A)";

        let svg = `
        <svg viewBox="0 0 ${width} ${height}" class="w-full h-auto select-none">
            <defs>
                <pattern id="pipeHatchF" width="10" height="10" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
                    <line x1="0" y1="0" x2="0" y2="10" stroke="#64748b" stroke-width="1" opacity="0.35" />
                </pattern>
                <pattern id="sleeveHatchF" width="10" height="10" patternTransform="rotate(-45 0 0)" patternUnits="userSpaceOnUse">
                    <line x1="0" y1="0" x2="0" y2="10" stroke="#38bdf8" stroke-width="1" opacity="0.35" />
                </pattern>
                <linearGradient id="temperBeadGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#fbbf24" stop-opacity="0.95"/>
                    <stop offset="100%" stop-color="#d97706" stop-opacity="1.0"/>
                </linearGradient>
                <linearGradient id="filletPassGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.85"/>
                    <stop offset="100%" stop-color="#0284c7" stop-opacity="0.95"/>
                </linearGradient>
            </defs>

            <!-- Top HUD Badges -->
            <g class="joint-quick-info">
                <rect x="12" y="10" width="170" height="22" rx="4" fill="#451a03" stroke="#f59e0b" stroke-width="1" />
                <text x="97" y="24" text-anchor="middle" fill="#fbbf24" font-size="9.5" font-family="monospace" font-weight="bold">
                    ${isTypeA ? "Tip A: Açık Uç (Open End)" : (isPad || isSaddle ? "Dış Köşe & Temper" : "Çevresel Köşe & Temper")}
                </text>
                <rect x="190" y="10" width="140" height="22" rx="4" fill="#022c22" stroke="#10b981" stroke-width="1" />
                <text x="260" y="24" text-anchor="middle" fill="#34d399" font-size="9.5" font-family="monospace" font-weight="bold">
                    Boru: t<tspan baseline-shift="sub" font-size="7">h</tspan> = ${thVal.toFixed(1)} mm
                </text>
                <rect x="338" y="10" width="155" height="22" rx="4" fill="#1e1b4b" stroke="#6366f1" stroke-width="1" />
                <text x="415" y="24" text-anchor="middle" fill="#a5b4fc" font-size="9.5" font-family="monospace" font-weight="bold">
                    Fitting: t<tspan baseline-shift="sub" font-size="7">f</tspan> = ${tfVal.toFixed(1)} mm
                </text>
            </g>

            <!-- Carrier Pipe Base (Ana Boru) -->
            <rect x="20" y="${carrierTopY}" width="${width - 40}" height="${baselineY - carrierTopY}" fill="#1e293b" stroke="#475569" stroke-width="1.5" />
            <rect x="20" y="${carrierTopY}" width="${width - 40}" height="${baselineY - carrierTopY}" fill="url(#pipeHatchF)" />
            <text x="${width / 2}" y="${baselineY - 8}" text-anchor="middle" fill="#94a3b8" font-size="10.5" font-weight="bold" font-family="sans-serif">
                TAŞIYICI ANA BORU (CARRIER PIPE) - t<tspan baseline-shift="sub" font-size="7">h</tspan> = ${thVal.toFixed(1)} mm
            </text>

            <!-- Sleeve / Pad Body Path -->
            ${needsTaper ? `
            <!-- Fitting with ASME B31.8 Fig. I-1.1-4 45-deg End Chamfer / Taper -->
            <path d="M ${sleeveLeftX} ${sleeveTopY}
                     L ${taperStartX} ${sleeveTopY}
                     L ${sleeveRightX} ${taperFaceTopY}
                     L ${sleeveRightX} ${carrierTopY}
                     L ${sleeveLeftX} ${carrierTopY} Z"
                  fill="#0f172a" stroke="#38bdf8" stroke-width="1.5" />
            <path d="M ${sleeveLeftX} ${sleeveTopY}
                     L ${taperStartX} ${sleeveTopY}
                     L ${sleeveRightX} ${taperFaceTopY}
                     L ${sleeveRightX} ${carrierTopY}
                     L ${sleeveLeftX} ${carrierTopY} Z"
                  fill="url(#sleeveHatchF)" />
            ` : `
            <!-- Fitting Flat End Face -->
            <path d="M ${sleeveLeftX} ${sleeveTopY}
                     L ${sleeveRightX} ${sleeveTopY}
                     L ${sleeveRightX} ${carrierTopY}
                     L ${sleeveLeftX} ${carrierTopY} Z"
                  fill="#0f172a" stroke="#38bdf8" stroke-width="1.5" />
            <path d="M ${sleeveLeftX} ${sleeveTopY}
                     L ${sleeveRightX} ${sleeveTopY}
                     L ${sleeveRightX} ${carrierTopY}
                     L ${sleeveLeftX} ${carrierTopY} Z"
                  fill="url(#sleeveHatchF)" />
            `}

            <text x="${(sleeveLeftX + sleeveRightX - 30) / 2}" y="${(sleeveTopY + carrierTopY) / 2 + 4}" text-anchor="middle" fill="#38bdf8" font-size="10" font-weight="bold">
                ${fittingTitle} (t<tspan baseline-shift="sub" font-size="7">f</tspan> = ${tfVal.toFixed(1)} mm)
            </text>

            <!-- 1/4" NPT Weep Hole on Reinforcement Pad / Saddle -->
            ${(isPad || isSaddle) ? `
            <rect x="110" y="${sleeveTopY}" width="16" height="${carrierTopY - sleeveTopY}" fill="#020617" stroke="#f59e0b" stroke-width="1.2" stroke-dasharray="2 2" />
            <line x1="118" y1="${sleeveTopY}" x2="118" y2="${carrierTopY}" stroke="#d97706" stroke-width="1" />
            <line x1="118" y1="${sleeveTopY}" x2="118" y2="${sleeveTopY - 26}" stroke="#f59e0b" stroke-width="1.2" />
            <polygon points="118,${sleeveTopY} 115,${sleeveTopY - 6} 121,${sleeveTopY - 6}" fill="#f59e0b" />
            <rect x="35" y="${sleeveTopY - 54}" width="168" height="28" rx="4" fill="#1e1b4b" stroke="#6366f1" stroke-width="1.2" />
            <text x="119" y="${sleeveTopY - 41}" text-anchor="middle" fill="#a5b4fc" font-size="8.5" font-family="monospace" font-weight="bold">
                1/4" NPT WEEP HOLE (Havalık)
            </text>
            <text x="119" y="${sleeveTopY - 30}" text-anchor="middle" fill="#c7d2fe" font-size="7.5">
                ASME B31.8 §831.4.1(h) Gaz Tahliyesi
            </text>
            ` : ''}

            <!-- 45-degree Chamfer Taper Callout if required -->
            ${needsTaper ? `
            <line x1="${(taperStartX + sleeveRightX) / 2}" y1="${(sleeveTopY + taperFaceTopY) / 2}" x2="${sleeveRightX + 10}" y2="${sleeveTopY - 35}" stroke="#f59e0b" stroke-width="1.2" />
            <polygon points="${(taperStartX + sleeveRightX) / 2},${(sleeveTopY + taperFaceTopY) / 2} ${(taperStartX + sleeveRightX) / 2 - 5},${(sleeveTopY + taperFaceTopY) / 2 - 5} ${(taperStartX + sleeveRightX) / 2 + 3},${(sleeveTopY + taperFaceTopY) / 2 - 6}" fill="#f59e0b" />
            <rect x="${sleeveRightX - 30}" y="${sleeveTopY - 58}" width="180" height="24" rx="4" fill="#451a03" stroke="#f59e0b" stroke-width="1" />
            <text x="${sleeveRightX + 60}" y="${sleeveTopY - 42}" text-anchor="middle" fill="#fbbf24" font-size="8" font-family="monospace" font-weight="bold">
                ASME I-1.1-4: 45° Pah (t<tspan baseline-shift="sub" font-size="7">f</tspan> &gt; 1.4×t<tspan baseline-shift="sub" font-size="7">req</tspan>=${(1.4 * tReqVal).toFixed(1)})
            </text>
            ` : ''}

            <!-- WELD PASSES OR TYPE A OPEN END NOTATION -->
            ${isTypeA ? `
            <!-- TYPE A OPEN END: NO CIRCUMFERENTIAL FILLET WELD PER ASME B31.8 §851.4.2(c)(1) -->
            <rect x="${sleeveRightX + 15}" y="${carrierTopY - 45}" width="245" height="52" rx="5" fill="#450a0a" stroke="#ef4444" stroke-width="1.5" />
            <text x="${sleeveRightX + 137}" y="${carrierTopY - 30}" text-anchor="middle" fill="#fca5a5" font-size="9" font-family="monospace" font-weight="bold">
                ASME B31.8 §851.4 - TİP A: AÇIK UÇ (OPEN END)
            </text>
            <text x="${sleeveRightX + 137}" y="${carrierTopY - 18}" text-anchor="middle" fill="#fecaca" font-size="8">
                Çevresel Köşe Kaynağı YAPILMAZ!
            </text>
            <text x="${sleeveRightX + 137}" y="${carrierTopY - 6}" text-anchor="middle" fill="#cbd5e1" font-size="7.5">
                (Yalnızca Altlık Lamalı Boyuna Alın Dikişi Uygulanır)
            </text>
            <line x1="${sleeveRightX}" y1="${carrierTopY - 2}" x2="${sleeveRightX + 12}" y2="${carrierTopY - 2}" stroke="#ef4444" stroke-width="2" stroke-dasharray="3 2" />
            ` : `
            <!-- Circumferential Fillet Weld Passes (dinamik üçgen: yatay leg, dikey endFace) -->
            ${ftBands([sleeveRightX, carrierTopY], [sleeveRightX, carrierTopY - legVmm * scale], [filletToeX, carrierTopY], filletToeX + 5, "start")}

            <!-- TEMPER BEAD (Tavlama Pasosu) - Deposited at the toe on carrier pipe surface -->
            <ellipse cx="${filletToeX - 5}" cy="${carrierTopY - 3}" rx="14" ry="7" fill="url(#temperBeadGrad)" stroke="#f59e0b" stroke-width="2" />
            <text x="${filletToeX - 5}" y="${carrierTopY - 1}" text-anchor="middle" fill="#000000" font-size="8" font-weight="bold">TB</text>

            <!-- Temper Bead CAD Callout Leader -->
            <line x1="${filletToeX + 9}" y1="${carrierTopY - 3}" x2="${filletToeX + 50}" y2="${carrierTopY - 45}" stroke="#f59e0b" stroke-width="1.5" />
            <polygon points="${filletToeX + 9},${carrierTopY - 3} ${filletToeX + 17},${carrierTopY - 8} ${filletToeX + 14},${carrierTopY}" fill="#f59e0b" />
            <rect x="${filletToeX + 50}" y="${carrierTopY - 60}" width="165" height="32" rx="4" fill="#451a03" stroke="#f59e0b" stroke-width="1.2" />
            <text x="${filletToeX + 58}" y="${carrierTopY - 47}" fill="#fbbf24" font-size="9" font-family="monospace" font-weight="bold">
                TEMPER BEAD (Tavlama)
            </text>
            <text x="${filletToeX + 58}" y="${carrierTopY - 35}" fill="#fde68a" font-size="8">
                HAZ Sertlik Kırıcı (≤350 HV10)
            </text>

            <!-- Dimension / Throat Callout -->
            <line x1="${sleeveRightX}" y1="${carrierTopY + 8}" x2="${sleeveRightX}" y2="${carrierTopY + 22}" stroke="#94a3b8" stroke-width="1" />
            <line x1="${filletToeX}" y1="${carrierTopY + 8}" x2="${filletToeX}" y2="${carrierTopY + 22}" stroke="#94a3b8" stroke-width="1" />
            <line x1="${sleeveRightX}" y1="${carrierTopY + 16}" x2="${filletToeX}" y2="${carrierTopY + 16}" stroke="#38bdf8" stroke-width="1.2" />
            <text x="${(sleeveRightX + filletToeX) / 2}" y="${baselineY + 30}" text-anchor="middle" fill="#38bdf8" font-size="8.5" font-family="monospace" font-weight="bold">
                Leg: ${filletLegMm.toFixed(1)}×${legVmm.toFixed(1)} (aralık ${legMin.toFixed(1)}-${legMax.toFixed(1)}) • a=0.707×leg=${throatMm.toFixed(1)}
            </text>
            `}
        </svg>
        `;

        this.container.innerHTML = svg;
    }

    renderHotTapLongitudinal(config) {
        const {
            thicknessMm = 8.18,
            fitting = "split_tee",
            bevelAngle = 30,
            rootFaceMm = 1.6,
            rootGapMm = 2.4,
            standoffMm = 1.5,
            passes = []
        } = config || {};

        // Run pipe (carrier pipe) wall thickness th
        let thVal = typeof config.headerThicknessMm !== "undefined"
            ? parseFloat(String(config.headerThicknessMm).replace(",", "."))
            : (typeof thicknessMm === "string" ? parseFloat(thicknessMm.replace(",", ".")) : Number(thicknessMm));
        if (isNaN(thVal) || thVal <= 0) thVal = 8.18;

        // Fitting sleeve wall thickness tf
        let tfVal = typeof config.fittingThicknessMm !== "undefined"
            ? parseFloat(String(config.fittingThicknessMm).replace(",", "."))
            : (typeof config.fitting_thickness_mm !== "undefined"
                ? parseFloat(String(config.fitting_thickness_mm).replace(",", "."))
                : 9.5);
        if (isNaN(tfVal) || tfVal <= 0) tfVal = 9.5;

        // Bevel angle alpha (deg)
        let bVal = typeof bevelAngle === "string" ? parseFloat(bevelAngle.replace(",", ".")) : Number(bevelAngle);
        if (isNaN(bVal) || bVal <= 0) bVal = 30.0;

        // Root gap b (mm)
        let gVal = typeof rootGapMm === "string" ? parseFloat(rootGapMm.replace(",", ".")) : Number(rootGapMm);
        if (isNaN(gVal) || gVal < 0) gVal = 2.4;

        // Root face c (mm)
        let fVal = typeof rootFaceMm === "string" ? parseFloat(rootFaceMm.replace(",", ".")) : Number(rootFaceMm);
        if (isNaN(fVal) || fVal < 0) fVal = 1.6;

        // Standoff / clearance fit gap (mm)
        let sVal = typeof standoffMm === "string" ? parseFloat(standoffMm.replace(",", ".")) : Number(standoffMm);
        if (isNaN(sVal) || sVal < 0.5) sVal = 1.5;

        const isTypeA = (fitting === "reinforcing_sleeve");
        const isFullSleeve = (fitting === "full_encirclement_sleeve");
        const isSplitTee = (fitting === "split_tee");

        let fittingTitle = "SPLIT-TEE";
        if (isFullSleeve) fittingTitle = "FULL ENCIRCLEMENT SLEEVE (Tip B)";
        else if (isTypeA) fittingTitle = "REINFORCING SLEEVE (Tip A)";

        // Total SVG ViewBox: 720 x 340 (Dual-view: Context Assembly on left, Macro Detail on right)
        const width = 720;
        const height = 340;

        // Macro Detail geometry (Right side: X from 180 to 695)
        const macroCenterX = 450;
        const scale = Math.min(130 / (tfVal + thVal + 6.0), 9.0);
        const rad = (bVal * Math.PI) / 180;

        // Vertical stack
        const baselineY = 275; // Carrier pipe ID bottom
        const carrierTopY = baselineY - (thVal * scale); // Carrier pipe OD
        const standoffPx = Math.max(7, sVal * scale);
        const sleeveBotY = carrierTopY - standoffPx; // Sleeve ID
        const sleeveTopY = sleeveBotY - (tfVal * scale); // Sleeve OD

        // Backing strip (Altlık Laması ~30 mm x 4 mm)
        const stripWPx = Math.max(90, Math.min(130, 30.0 * scale));
        const stripHPx = Math.max(16, Math.min(22, 4.0 * scale));
        const stripLeftX = macroCenterX - (stripWPx / 2);
        const stripRightX = macroCenterX + (stripWPx / 2);

        // Bevel geometry
        const gapPx = Math.max(16, Math.min(26, gVal * scale));
        const facePx = Math.max(7, Math.min(14, fVal * scale));
        const bevelHeightPx = Math.max(0, (tfVal * scale) - facePx);
        const bevelWidthPx = bevelHeightPx * Math.tan(rad);

        const leftRootX = macroCenterX - (gapPx / 2);
        const rightRootX = macroCenterX + (gapPx / 2);
        const leftTopX = leftRootX - bevelWidthPx;
        const rightTopX = rightRootX + bevelWidthPx;

        const leftPlateX = 180;
        const rightPlateX = 690;

        // Obtain or synthesize realistic pass list
        let passList = (Array.isArray(passes) && passes.length > 0) ? [...passes] : [];
        if (passList.length === 0) {
            if (tfVal <= 8.0) {
                passList = [
                    { pass_name: "Kök (Lama Üzeri)", pass_type: "root", process: "SMAW", filler_metal: "E7016", diameter_mm: 2.5, amperage: 85, voltage: 22, heat_input_kj_mm: 0.85, layer_thickness_mm: 2.4, bead_count: 1 },
                    { pass_name: "Sıcak Paso", pass_type: "hot", process: "SMAW", filler_metal: "E7018", diameter_mm: 3.2, amperage: 115, voltage: 23, heat_input_kj_mm: 1.05, layer_thickness_mm: 2.6, bead_count: 1 },
                    { pass_name: "Kapak Pasosu", pass_type: "cap", process: "SMAW", filler_metal: "E7018", diameter_mm: 3.2, amperage: 120, voltage: 23, heat_input_kj_mm: 1.10, layer_thickness_mm: 2.8, bead_count: 1 }
                ];
            } else if (tfVal <= 12.0) {
                passList = [
                    { pass_name: "Kök (Lama Üzeri)", pass_type: "root", process: "SMAW", filler_metal: "E7016", diameter_mm: 2.5, amperage: 85, voltage: 22, heat_input_kj_mm: 0.85, layer_thickness_mm: 2.2, bead_count: 1 },
                    { pass_name: "Sıcak Paso", pass_type: "hot", process: "SMAW", filler_metal: "E7018", diameter_mm: 3.2, amperage: 115, voltage: 23, heat_input_kj_mm: 1.05, layer_thickness_mm: 2.4, bead_count: 1 },
                    { pass_name: "Dolgu Pasosu", pass_type: "fill", process: "SMAW", filler_metal: "E7018", diameter_mm: 3.2, amperage: 130, voltage: 24, heat_input_kj_mm: 1.18, layer_thickness_mm: 2.5, bead_count: 1 },
                    { pass_name: "Kapak Pasosu", pass_type: "cap", process: "SMAW", filler_metal: "E7018", diameter_mm: 3.2, amperage: 120, voltage: 23, heat_input_kj_mm: 1.10, layer_thickness_mm: 2.6, bead_count: 1 }
                ];
            } else if (tfVal <= 16.0) {
                passList = [
                    { pass_name: "Kök (Lama Üzeri)", pass_type: "root", process: "SMAW", filler_metal: "E7016", diameter_mm: 2.5, amperage: 85, voltage: 22, heat_input_kj_mm: 0.85, layer_thickness_mm: 2.0, bead_count: 1 },
                    { pass_name: "Sıcak Paso", pass_type: "hot", process: "SMAW", filler_metal: "E7018", diameter_mm: 3.2, amperage: 115, voltage: 23, heat_input_kj_mm: 1.05, layer_thickness_mm: 2.2, bead_count: 1 },
                    { pass_name: "Dolgu 1", pass_type: "fill", process: "SMAW", filler_metal: "E7018", diameter_mm: 3.2, amperage: 130, voltage: 24, heat_input_kj_mm: 1.18, layer_thickness_mm: 2.4, bead_count: 1 },
                    { pass_name: "Dolgu 2 (Split)", pass_type: "fill", process: "SMAW", filler_metal: "E7018", diameter_mm: 3.2, amperage: 135, voltage: 24, heat_input_kj_mm: 1.22, layer_thickness_mm: 2.4, bead_count: 2 },
                    { pass_name: "Kapak Pasosu", pass_type: "cap", process: "SMAW", filler_metal: "E7018", diameter_mm: 3.2, amperage: 120, voltage: 23, heat_input_kj_mm: 1.10, layer_thickness_mm: 2.5, bead_count: 2 }
                ];
            } else {
                passList = [
                    { pass_name: "Kök (Lama Üzeri)", pass_type: "root", process: "SMAW", filler_metal: "E7016", diameter_mm: 2.5, amperage: 85, voltage: 22, heat_input_kj_mm: 0.85, layer_thickness_mm: 2.0, bead_count: 1 },
                    { pass_name: "Sıcak Paso", pass_type: "hot", process: "SMAW", filler_metal: "E7018", diameter_mm: 3.2, amperage: 115, voltage: 23, heat_input_kj_mm: 1.05, layer_thickness_mm: 2.2, bead_count: 1 },
                    { pass_name: "Dolgu 1", pass_type: "fill", process: "SMAW", filler_metal: "E7018", diameter_mm: 3.2, amperage: 130, voltage: 24, heat_input_kj_mm: 1.18, layer_thickness_mm: 2.3, bead_count: 1 },
                    { pass_name: "Dolgu 2 (Split)", pass_type: "fill", process: "SMAW", filler_metal: "E7018", diameter_mm: 3.2, amperage: 135, voltage: 24, heat_input_kj_mm: 1.20, layer_thickness_mm: 2.4, bead_count: 2 },
                    { pass_name: "Dolgu 3 (Split)", pass_type: "fill", process: "SMAW", filler_metal: "E7018", diameter_mm: 3.2, amperage: 135, voltage: 24, heat_input_kj_mm: 1.20, layer_thickness_mm: 2.4, bead_count: 2 },
                    { pass_name: "Kapak Pasosu", pass_type: "cap", process: "SMAW", filler_metal: "E7018", diameter_mm: 3.2, amperage: 120, voltage: 23, heat_input_kj_mm: 1.10, layer_thickness_mm: 2.5, bead_count: 2 }
                ];
            }
        }

        const totalPasses = passList.length;
        const rawThicknesses = passList.map(p => {
            const val = typeof p.layer_thickness_mm === "number" ? p.layer_thickness_mm : parseFloat(p.layer_thickness_mm);
            return (!isNaN(val) && val > 0) ? val : null;
        });
        const allHaveThickness = rawThicknesses.every(t => t !== null);

        const grooveTotalH = tfVal * scale;
        let passHeightsPx = [];
        if (allHaveThickness) {
            const sumT = rawThicknesses.reduce((a, b) => a + b, 0);
            const ratio = grooveTotalH / (sumT > 0 ? sumT : tfVal);
            passHeightsPx = rawThicknesses.map(t => t * ratio);
        } else {
            const avgH = grooveTotalH / totalPasses;
            passHeightsPx = passList.map(() => avgH);
        }

        const widthAtY = (y) => {
            if (y >= sleeveBotY - facePx) {
                return gapPx / 2;
            }
            const rel = Math.min(1.0, Math.max(0, (sleeveBotY - facePx - y) / Math.max(1, bevelHeightPx)));
            return (gapPx / 2) + (bevelWidthPx * rel);
        };

        const passTypeOf = (p, idx) => {
            if (p.pass_type) return p.pass_type;
            if (idx === 0) return "root";
            if (idx === 1 && totalPasses > 2) return "hot";
            if (idx === totalPasses - 1) return "cap";
            return "fill";
        };

        const passFillOf = (pType, isSelected) => {
            if (isSelected) return "url(#passActiveGrad)";
            if (pType === "root") return "url(#passRootGrad)";
            if (pType === "hot") return "url(#passHotGrad)";
            if (pType === "cap") return "url(#passCapGrad)";
            return "url(#passFillGrad)";
        };

        // Assembly Context View (Left side circular pipe and sleeve shells)
        const cxPipe = 80;
        const cyPipe = 185;
        const rPipeIn = 42;
        const rPipeOut = 50;
        const rSleeveIn = 52.5;
        const rSleeveOut = 60;

        let assemblySvg = `
            <!-- ASSEMBLY CONTEXT VIEW (LEFT) -->
            <g id="assembly-context">
                <rect x="12" y="10" width="138" height="22" rx="4" fill="#0f172a" stroke="#334155" stroke-width="1" />
                <text x="81" y="24" text-anchor="middle" fill="#94a3b8" font-size="9" font-family="monospace" font-weight="bold">GENEL MONTAJ KESİTİ</text>

                <!-- Pipe fluid cross section -->
                <circle cx="${cxPipe}" cy="${cyPipe}" r="${rPipeIn}" fill="#0369a1" fill-opacity="0.25" stroke="#0284c7" stroke-width="1" stroke-dasharray="3,2" />
                <text x="${cxPipe}" y="${cyPipe + 3}" text-anchor="middle" fill="#38bdf8" font-size="8" font-family="sans-serif" font-weight="bold">CANLI HAT</text>

                <!-- Carrier Pipe Wall -->
                <circle cx="${cxPipe}" cy="${cyPipe}" r="${rPipeOut}" fill="none" stroke="#64748b" stroke-width="${rPipeOut - rPipeIn}" />

                <!-- Bottom Sleeve Half (180 to 360 deg) -->
                <path d="M ${cxPipe - rSleeveOut} ${cyPipe}
                         A ${rSleeveOut} ${rSleeveOut} 0 0 0 ${cxPipe + rSleeveOut} ${cyPipe}
                         L ${cxPipe + rSleeveIn} ${cyPipe}
                         A ${rSleeveIn} ${rSleeveIn} 0 0 1 ${cxPipe - rSleeveIn} ${cyPipe} Z"
                      fill="#1e293b" stroke="#38bdf8" stroke-width="1.2" />

                <!-- Top Sleeve Half -->
                ${isSplitTee ? `
                <!-- Split-Tee Top Half with Extruded Branch Neck -->
                <path d="M ${cxPipe - rSleeveOut} ${cyPipe}
                         A ${rSleeveOut} ${rSleeveOut} 0 0 1 ${cxPipe - 16} ${cyPipe - rSleeveOut + 2}
                         L ${cxPipe - 16} ${cyPipe - rSleeveOut - 35}
                         L ${cxPipe + 16} ${cyPipe - rSleeveOut - 35}
                         L ${cxPipe + 16} ${cyPipe - rSleeveOut + 2}
                         A ${rSleeveOut} ${rSleeveOut} 0 0 1 ${cxPipe + rSleeveOut} ${cyPipe}
                         L ${cxPipe + rSleeveIn} ${cyPipe}
                         A ${rSleeveIn} ${rSleeveIn} 0 0 0 ${cxPipe - rSleeveIn} ${cyPipe} Z"
                      fill="#1e293b" stroke="#38bdf8" stroke-width="1.2" />
                <rect x="${cxPipe - 11}" y="${cyPipe - rSleeveOut - 35}" width="22" height="35" fill="#0284c7" fill-opacity="0.2" />
                <text x="${cxPipe}" y="${cyPipe - rSleeveOut - 18}" text-anchor="middle" fill="#a5b4fc" font-size="7.5" font-weight="bold">Branşman</text>
                ` : `
                <!-- Full Encirclement Sleeve Top Half -->
                <path d="M ${cxPipe - rSleeveOut} ${cyPipe}
                         A ${rSleeveOut} ${rSleeveOut} 0 0 1 ${cxPipe + rSleeveOut} ${cyPipe}
                         L ${cxPipe + rSleeveIn} ${cyPipe}
                         A ${rSleeveIn} ${rSleeveIn} 0 0 0 ${cxPipe - rSleeveIn} ${cyPipe} Z"
                      fill="#1e293b" stroke="#38bdf8" stroke-width="1.2" />
                `}

                <!-- Two Longitudinal Seams with Backing Strips at 9 and 3 o'clock -->
                <rect x="${cxPipe - rSleeveOut - 2}" y="${cyPipe - 5}" width="6" height="10" fill="#10b981" rx="1" />
                <line x1="${cxPipe - rSleeveOut}" y1="${cyPipe}" x2="${cxPipe - rSleeveIn}" y2="${cyPipe}" stroke="#f59e0b" stroke-width="2.5" />

                <rect x="${cxPipe + rSleeveIn - 2}" y="${cyPipe - 5}" width="6" height="10" fill="#10b981" rx="1" />
                <line x1="${cxPipe + rSleeveIn}" y1="${cyPipe}" x2="${cxPipe + rSleeveOut}" y2="${cyPipe}" stroke="#f59e0b" stroke-width="2.5" />

                <!-- Zoom Magnifier Circle on Right Seam -->
                <circle cx="${cxPipe + rSleeveOut}" cy="${cyPipe}" r="14" fill="none" stroke="#f59e0b" stroke-width="1.5" stroke-dasharray="3,2" />
                <text x="${cxPipe + rSleeveOut}" y="${cyPipe + 22}" text-anchor="middle" fill="#fbbf24" font-size="7.5" font-weight="bold">Boyuna Dikiş</text>

                <!-- Zoom Cones expanding into macro detail -->
                <line x1="${cxPipe + rSleeveOut + 14}" y1="${cyPipe - 8}" x2="${leftPlateX - 5}" y2="85" stroke="#f59e0b" stroke-width="1" stroke-dasharray="2,2" opacity="0.6" />
                <line x1="${cxPipe + rSleeveOut + 14}" y1="${cyPipe + 8}" x2="${leftPlateX - 5}" y2="280" stroke="#f59e0b" stroke-width="1" stroke-dasharray="2,2" opacity="0.6" />
            </g>
        `;

        let svg = `
        <svg viewBox="0 0 ${width} ${height}" class="w-full h-auto select-none">
            <defs>
                <pattern id="pipeHatchL" width="10" height="10" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
                    <line x1="0" y1="0" x2="0" y2="10" stroke="#64748b" stroke-width="1" opacity="0.4" />
                </pattern>
                <pattern id="sleeveHatchL" width="10" height="10" patternTransform="rotate(-45 0 0)" patternUnits="userSpaceOnUse">
                    <line x1="0" y1="0" x2="0" y2="10" stroke="#38bdf8" stroke-width="1" opacity="0.35" />
                </pattern>
                <linearGradient id="backingGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#059669" stop-opacity="0.95"/>
                    <stop offset="100%" stop-color="#047857" stop-opacity="1.0"/>
                </linearGradient>
                <linearGradient id="passRootGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#f59e0b" stop-opacity="0.95"/>
                    <stop offset="100%" stop-color="#d97706" stop-opacity="1.0"/>
                </linearGradient>
                <linearGradient id="passHotGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#ef4444" stop-opacity="0.95"/>
                    <stop offset="100%" stop-color="#dc2626" stop-opacity="1.0"/>
                </linearGradient>
                <linearGradient id="passFillGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.90"/>
                    <stop offset="100%" stop-color="#0284c7" stop-opacity="0.95"/>
                </linearGradient>
                <linearGradient id="passCapGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#34d399" stop-opacity="0.95"/>
                    <stop offset="100%" stop-color="#059669" stop-opacity="1.0"/>
                </linearGradient>
                <linearGradient id="passActiveGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#fbbf24" stop-opacity="1.0"/>
                    <stop offset="100%" stop-color="#f59e0b" stop-opacity="1.0"/>
                </linearGradient>
            </defs>

            ${assemblySvg}

            <!-- MACRO DETAIL VIEW (RIGHT) -->
            <!-- Top Status Badges -->
            <g class="joint-quick-info">
                <rect x="180" y="10" width="180" height="22" rx="4" fill="#064e3b" stroke="#10b981" stroke-width="1" />
                <text x="270" y="24" text-anchor="middle" fill="#34d399" font-size="9" font-family="monospace" font-weight="bold">
                    ${fittingTitle} Boyuna Alın
                </text>
                <rect x="368" y="10" width="150" height="22" rx="4" fill="#022c22" stroke="#10b981" stroke-width="1" />
                <text x="443" y="24" text-anchor="middle" fill="#34d399" font-size="9" font-family="monospace" font-weight="bold">
                    Boru: t<tspan baseline-shift="sub" font-size="7">h</tspan> = ${thVal.toFixed(1)} mm
                </text>
                <rect x="526" y="10" width="164" height="22" rx="4" fill="#1e1b4b" stroke="#6366f1" stroke-width="1" />
                <text x="608" y="24" text-anchor="middle" fill="#a5b4fc" font-size="9" font-family="monospace" font-weight="bold">
                    Kovan: t<tspan baseline-shift="sub" font-size="7">f</tspan> = ${tfVal.toFixed(1)} mm
                </text>
            </g>

            <!-- Carrier Pipe Base (Taşıyıcı Canlı Boru) -->
            <rect x="${leftPlateX}" y="${carrierTopY}" width="${rightPlateX - leftPlateX}" height="${baselineY - carrierTopY}" fill="#1e293b" stroke="#475569" stroke-width="1.5" />
            <rect x="${leftPlateX}" y="${carrierTopY}" width="${rightPlateX - leftPlateX}" height="${baselineY - carrierTopY}" fill="url(#pipeHatchL)" />
            
            <!-- Pressurized Flow Indicator Line -->
            <line x1="${leftPlateX + 15}" y1="${(carrierTopY + baselineY) / 2}" x2="${rightPlateX - 15}" y2="${(carrierTopY + baselineY) / 2}" stroke="#38bdf8" stroke-dasharray="8 4" stroke-width="1.2" opacity="0.6" />
            <text x="${macroCenterX}" y="${(carrierTopY + baselineY) / 2 + 3.5}" text-anchor="middle" fill="#cbd5e1" font-size="9.5" font-weight="bold" font-family="sans-serif">
                TAŞIYICI ANA BORU (BASINÇLI CANLI HAT) — t<tspan baseline-shift="sub" font-size="7">h</tspan> = ${thVal.toFixed(1)} mm
            </text>

            <!-- Backing Strip (Altlık Laması ~30x4 mm): Sits between sleeve root and carrier pipe -->
            <rect x="${stripLeftX}" y="${sleeveBotY}" width="${stripWPx}" height="${stripHPx}" rx="2.5" fill="url(#backingGrad)" stroke="#10b981" stroke-width="1.5" />
            <text x="${macroCenterX}" y="${sleeveBotY + (stripHPx / 2) + 3.5}" text-anchor="middle" fill="#ecfdf5" font-size="8.5" font-weight="bold" font-family="monospace">
                ALTLIK LAMASI (30×4 mm)
            </text>

            <!-- Left Sleeve Half -->
            <path d="M ${leftPlateX} ${sleeveTopY}
                     L ${leftTopX} ${sleeveTopY}
                     L ${leftRootX} ${sleeveBotY - facePx}
                     L ${leftRootX} ${sleeveBotY}
                     L ${leftPlateX} ${sleeveBotY} Z"
                  fill="#0f172a" stroke="#38bdf8" stroke-width="1.5" />
            <path d="M ${leftPlateX} ${sleeveTopY}
                     L ${leftTopX} ${sleeveTopY}
                     L ${leftRootX} ${sleeveBotY - facePx}
                     L ${leftRootX} ${sleeveBotY}
                     L ${leftPlateX} ${sleeveBotY} Z"
                  fill="url(#sleeveHatchL)" />
            <text x="${(leftPlateX + leftTopX) / 2}" y="${(sleeveTopY + sleeveBotY) / 2 + 4}" text-anchor="middle" fill="#38bdf8" font-size="9" font-weight="bold">
                SOL KOVAN YARISI (t<tspan baseline-shift="sub" font-size="7">f</tspan> = ${tfVal.toFixed(1)})
            </text>

            <!-- Right Sleeve Half -->
            <path d="M ${rightTopX} ${sleeveTopY}
                     L ${rightPlateX} ${sleeveTopY}
                     L ${rightPlateX} ${sleeveBotY}
                     L ${rightRootX} ${sleeveBotY}
                     L ${rightRootX} ${sleeveBotY - facePx} Z"
                  fill="#0f172a" stroke="#38bdf8" stroke-width="1.5" />
            <path d="M ${rightTopX} ${sleeveTopY}
                     L ${rightPlateX} ${sleeveTopY}
                     L ${rightPlateX} ${sleeveBotY}
                     L ${rightRootX} ${sleeveBotY}
                     L ${rightRootX} ${sleeveBotY - facePx} Z"
                  fill="url(#sleeveHatchL)" />
            <text x="${(rightTopX + rightPlateX) / 2}" y="${(sleeveTopY + sleeveBotY) / 2 + 4}" text-anchor="middle" fill="#38bdf8" font-size="9" font-weight="bold">
                SAĞ KOVAN YARISI (t<tspan baseline-shift="sub" font-size="7">f</tspan> = ${tfVal.toFixed(1)})
            </text>

            <!-- Seam Centerline -->
            <line x1="${macroCenterX}" y1="${sleeveTopY - 20}" x2="${macroCenterX}" y2="${sleeveBotY + stripHPx + 6}" stroke="#ef4444" stroke-dasharray="6,3" stroke-width="1" opacity="0.85" />

            <!-- Dynamic Weld Passes Group -->
            <g id="longitudinal-weld-passes">
        `;

        // Render realistic stacked weld beads
        let currentY = sleeveBotY;
        passList.forEach((p, idx) => {
            const hPx = passHeightsPx[idx];
            const yBot = currentY;
            const yTop = currentY - hPx;
            currentY = yTop;

            const wBot = widthAtY(yBot);
            const wTop = widthAtY(yTop);

            const isSelected = this.selectedPassIndex === idx;
            const pType = passTypeOf(p, idx);
            const fillGrad = passFillOf(pType, isSelected);
            const strokeColor = isSelected ? "#ffffff" : (pType === "root" ? "#b45309" : (pType === "cap" ? "#065f46" : "#0369a1"));
            const strokeW = isSelected ? 2.2 : 1.1;

            const layerNum = Number(p.layer_index);
            const layerPrefix = (Number.isFinite(layerNum) && layerNum > 0) ? `L${layerNum}·` : "";
            const layerThk = (typeof p.layer_thickness_mm === "number" && p.layer_thickness_mm > 0)
                ? p.layer_thickness_mm.toFixed(1) + "mm"
                : ((tfVal / totalPasses).toFixed(1) + "mm");

            const beadCount = Number(p.bead_count) || 1;

            let beadPath = "";
            const penPx = 3.5;
            const crownHPx = Math.max(8, 2.2 * scale);

            if (idx === 0) {
                // Root Pass: penetrating into backing strip, fusing bevel root faces
                beadPath = `M ${(macroCenterX - wBot).toFixed(1)} ${yBot.toFixed(1)}
                            Q ${macroCenterX} ${(yBot + penPx).toFixed(1)} ${(macroCenterX + wBot).toFixed(1)} ${yBot.toFixed(1)}
                            L ${(macroCenterX + wTop).toFixed(1)} ${yTop.toFixed(1)}
                            Q ${macroCenterX} ${(yTop - 2.0).toFixed(1)} ${(macroCenterX - wTop).toFixed(1)} ${yTop.toFixed(1)} Z`;
            } else if (idx === totalPasses - 1) {
                // Cap Pass: crowned reinforcement bead overlapping sleeve bevel shoulders by toe reinforcement width
                const toeExtPx = Math.max(5, 2.0 * scale);
                beadPath = `M ${(macroCenterX - wBot).toFixed(1)} ${yBot.toFixed(1)}
                            Q ${macroCenterX} ${(yBot - 1.5).toFixed(1)} ${(macroCenterX + wBot).toFixed(1)} ${yBot.toFixed(1)}
                            L ${(macroCenterX + wTop + toeExtPx).toFixed(1)} ${yTop.toFixed(1)}
                            Q ${macroCenterX} ${(yTop - crownHPx).toFixed(1)} ${(macroCenterX - wTop - toeExtPx).toFixed(1)} ${yTop.toFixed(1)} Z`;
            } else {
                // Hot and Fill passes
                beadPath = `M ${(macroCenterX - wBot).toFixed(1)} ${yBot.toFixed(1)}
                            Q ${macroCenterX} ${(yBot - 1.5).toFixed(1)} ${(macroCenterX + wBot).toFixed(1)} ${yBot.toFixed(1)}
                            L ${(macroCenterX + wTop).toFixed(1)} ${yTop.toFixed(1)}
                            Q ${macroCenterX} ${(yTop - 2.0).toFixed(1)} ${(macroCenterX - wTop).toFixed(1)} ${yTop.toFixed(1)} Z`;
            }

            // Split bead lines
            let beadSplitLines = "";
            if (beadCount > 1) {
                for (let k = 1; k < beadCount; k++) {
                    const u = k / beadCount;
                    const xb = macroCenterX - wBot + (2 * wBot) * u;
                    const xt = macroCenterX - wTop + (2 * wTop) * u;
                    beadSplitLines += `<line x1="${xb.toFixed(1)}" y1="${yBot.toFixed(1)}" x2="${xt.toFixed(1)}" y2="${yTop.toFixed(1)}" stroke="#fde047" stroke-width="1.2" stroke-dasharray="3,2" />`;
                }
            }

            const pName = _esc(p.pass_name || `Paso ${idx + 1}`);
            const pProc = _esc(p.process || "SMAW");
            const pFiller = _esc(p.filler_metal || "E7018");
            const pDia = p.diameter_mm ? `Ø${p.diameter_mm}mm` : "";
            const pAmp = p.amperage ? `${p.amperage}A` : "";
            const pVolt = p.voltage ? `${p.voltage}V` : "";
            const pHi = (p.heat_input_kj_mm !== null && p.heat_input_kj_mm !== undefined && p.heat_input_kj_mm !== "")
                ? `${p.heat_input_kj_mm} kJ/mm`
                : "";
            const pSplit = (beadCount > 1) ? ` | Yan yana ${beadCount} paso (Split-bead)` : "";
            const titleText = `${layerPrefix}P${idx + 1}: ${pName} [${pProc}] ${pFiller} ${pDia} | ${pAmp} ${pVolt} | Q: ${pHi} | Katman: ${layerThk}${pSplit}`;

            svg += `
            <g class="cursor-pointer transition-transform duration-150 hover:opacity-95" onclick="window.jointSim.selectPass(${idx})">
                <path id="hot-tap-pass-${idx}"
                      d="${beadPath}"
                      fill="${fillGrad}"
                      stroke="${strokeColor}"
                      stroke-width="${strokeW}"
                >
                    <title>${titleText}</title>
                </path>
                ${beadSplitLines}
                <text x="${macroCenterX}" y="${((yBot + yTop) / 2 + 3.5).toFixed(1)}"
                      text-anchor="middle"
                      fill="${isSelected ? '#000000' : '#ffffff'}"
                      font-size="${totalPasses > 5 ? 8.5 : 9.5}"
                      font-weight="bold"
                      font-family="sans-serif"
                      class="pointer-events-none select-none">
                    ${layerPrefix}P${idx + 1} <tspan font-size="${totalPasses > 5 ? 6.5 : 7.5}" fill="${isSelected ? '#451a03' : '#e0f2fe'}">(${pType === 'root' ? 'Kök' : (pType === 'hot' ? 'Sıcak' : (pType === 'cap' ? 'Kapak' : 'Dolgu'))})</tspan>
                </text>
            </g>
            `;
        });

        svg += `
            </g>

            <!-- Clearance Standoff Gap Annotation (Left Flank) -->
            <line x1="230" y1="${sleeveBotY}" x2="230" y2="${carrierTopY}" stroke="#38bdf8" stroke-width="1.2" />
            <polygon points="230,${sleeveBotY} 227,${sleeveBotY + 4} 233,${sleeveBotY + 4}" fill="#38bdf8" />
            <polygon points="230,${carrierTopY} 227,${carrierTopY - 4} 233,${carrierTopY - 4}" fill="#38bdf8" />
            <text x="238" y="${(sleeveBotY + carrierTopY) / 2 + 3}" fill="#38bdf8" font-size="7.5" font-family="monospace">
                Montaj Boşluğu: ~${sVal.toFixed(1)} mm
            </text>

            <!-- Backing Strip Safety Callout (API 1104 Annex B) -->
            <line x1="${stripRightX}" y1="${sleeveBotY + (stripHPx / 2)}" x2="${stripRightX + 35}" y2="${sleeveBotY + stripHPx + 22}" stroke="#10b981" stroke-width="1.5" />
            <polygon points="${stripRightX},${sleeveBotY + (stripHPx / 2)} ${stripRightX + 6},${sleeveBotY + (stripHPx / 2) - 3} ${stripRightX + 4},${sleeveBotY + (stripHPx / 2) + 4}" fill="#10b981" />
            <rect x="${stripRightX + 35}" y="${sleeveBotY + stripHPx + 6}" width="168" height="30" rx="4" fill="#064e3b" stroke="#10b981" stroke-width="1" />
            <text x="${stripRightX + 41}" y="${sleeveBotY + stripHPx + 19}" fill="#34d399" font-size="8.5" font-family="monospace" font-weight="bold">
                ALTLIK LAMASI KORUMASI
            </text>
            <text x="${stripRightX + 41}" y="${sleeveBotY + stripHPx + 30}" fill="#a7f3d0" font-size="7.5">
                API 1104 §B.4: Arkın ana boruya teması yasak
            </text>

            <!-- Bevel Angle Arc Dimension -->
            <path d="M ${rightTopX - 10} ${sleeveTopY} A 16 16 0 0 1 ${rightRootX + 10} ${sleeveTopY + 16}" fill="none" stroke="#f59e0b" stroke-width="1.2" stroke-dasharray="2,2" />
            <text x="${rightTopX + 8}" y="${sleeveTopY - 6}" fill="#f59e0b" font-size="9" font-family="monospace" font-weight="bold">
                Ağız Açısı: ${bVal}° (Dahil 2α=${(bVal * 2).toFixed(0)}°)
            </text>

            <!-- Root Gap Dimension Line (On Backing Strip Top) -->
            <line x1="${leftRootX}" y1="${sleeveBotY + 8}" x2="${rightRootX}" y2="${sleeveBotY + 8}" stroke="#f8fafc" stroke-width="1.2" />
            <polygon points="${leftRootX},${sleeveBotY + 8} ${leftRootX + 4},${sleeveBotY + 6} ${leftRootX + 4},${sleeveBotY + 10}" fill="#f8fafc" />
            <polygon points="${rightRootX},${sleeveBotY + 8} ${rightRootX - 4},${sleeveBotY + 6} ${rightRootX - 4},${sleeveBotY + 10}" fill="#f8fafc" />
            <text x="${macroCenterX}" y="${sleeveBotY - 4}" text-anchor="middle" fill="#f8fafc" font-size="8" font-family="monospace" font-weight="bold">
                Kök Boşluğu: ${gVal.toFixed(1)} mm
            </text>

            <!-- Sleeve Thickness tf Dimension Witness Lines (Right Side) -->
            <line x1="${rightPlateX - 8}" y1="${sleeveTopY}" x2="710" y2="${sleeveTopY}" stroke="#6366f1" stroke-dasharray="2,2" stroke-width="1" opacity="0.6" />
            <line x1="${rightPlateX - 8}" y1="${sleeveBotY}" x2="710" y2="${sleeveBotY}" stroke="#6366f1" stroke-dasharray="2,2" stroke-width="1" opacity="0.6" />
            <line x1="705" y1="${sleeveTopY}" x2="705" y2="${sleeveBotY}" stroke="#6366f1" stroke-width="1.4" />
            <polygon points="705,${sleeveTopY} 702,${sleeveTopY + 5} 708,${sleeveTopY + 5}" fill="#6366f1" />
            <polygon points="705,${sleeveBotY} 702,${sleeveBotY - 5} 708,${sleeveBotY - 5}" fill="#6366f1" />
            <text x="705" y="${(sleeveTopY + sleeveBotY) / 2 + 3}" text-anchor="end" fill="#a5b4fc" font-size="8" font-family="monospace" transform="rotate(-90 705 ${(sleeveTopY + sleeveBotY) / 2})">tf = ${tfVal.toFixed(1)}</text>
        </svg>
        `;

        this.container.innerHTML = svg;
    }

    renderHotTapPadBranch(config) {
        const {
            thicknessMm = 8.18,
            fitting = "reinforcement_pad",
            passes = []
        } = config;

        let tVal = typeof thicknessMm === "string" ? parseFloat(thicknessMm.replace(",", ".")) : Number(thicknessMm);
        if (isNaN(tVal) || tVal <= 0) tVal = 8.18;

        let tfVal = typeof config.fittingThicknessMm !== "undefined"
            ? parseFloat(String(config.fittingThicknessMm).replace(",", "."))
            : (typeof config.fitting_thickness_mm !== "undefined"
                ? parseFloat(String(config.fitting_thickness_mm).replace(",", "."))
                : 9.5);
        if (isNaN(tfVal) || tfVal <= 0) tfVal = 9.5;

        const isSaddle = (fitting === "saddle");
        const padThickness = tfVal;
        const width = 540;
        const height = 280;
        const scale = Math.min(180 / ((tVal + tfVal) * 1.5), 11);

        const baselineY = 240;
        const carrierTopY = baselineY - (tVal * scale);
        const padTopY = carrierTopY - (padThickness * scale);

        const centerX = 270;
        const branchInnerR = 38;
        const branchWall = 16;
        const branchOuterR = branchInnerR + branchWall; // 54
        const branchTopY = 48;
        const padLeftX = 40;
        const padRightX = width - 40;

        const leftCollarX = centerX - branchOuterR; // 216
        const rightCollarX = centerX + branchOuterR; // 324
        const filletLeg = Math.min(padThickness * scale * 0.95, 24);

        // ---- Saddle iç köşe: Fig I-1.1-2(a) CAD kesiti, SAĞ yarı (üst W3 aktif + paso bantları) ----
        // Ayak boyu = gerçek ID (OD−2B); OD kelepçeli branchDiameterMm'den gelir.
        if (isSaddle) {
            const bIn = parseFloat(String(config.branchThicknessMm ?? config.branch_thickness_mm ?? tfVal).replace(",", "."));
            const branchBmm = (!isNaN(bIn) && bIn > 0) ? bIn : tfVal;
            const odIn = parseFloat(String(config.branchDiameterMm ?? config.branch_diameter_mm ?? "").replace(",", "."));
            const branchOdMm = (!isNaN(odIn) && odIn > 0) ? odIn : null;
            this.container.innerHTML = this.saddleInnerSection({ tVal, tfVal, passes, branchBmm, branchOdMm });
            return;
        }

        let svg = `
        <svg viewBox="0 0 ${width} ${height}" class="w-full h-auto select-none">
            <defs>
                <pattern id="pipeHatchPB" width="10" height="10" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
                    <line x1="0" y1="0" x2="0" y2="10" stroke="#64748b" stroke-width="1" opacity="0.35" />
                </pattern>
                <pattern id="padHatchPB" width="10" height="10" patternTransform="rotate(-45 0 0)" patternUnits="userSpaceOnUse">
                    <line x1="0" y1="0" x2="0" y2="10" stroke="#38bdf8" stroke-width="1" opacity="0.35" />
                </pattern>
                <pattern id="branchHatchPB" width="10" height="10" patternTransform="rotate(30 0 0)" patternUnits="userSpaceOnUse">
                    <line x1="0" y1="0" x2="0" y2="10" stroke="#94a3b8" stroke-width="1" opacity="0.4" />
                </pattern>
                <linearGradient id="innerFilletGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.9"/>
                    <stop offset="100%" stop-color="#0284c7" stop-opacity="1.0"/>
                </linearGradient>
            </defs>

            <!-- Top HUD Badges -->
            <g class="joint-quick-info">
                <rect x="12" y="10" width="225" height="22" rx="4" fill="#1e1b4b" stroke="#6366f1" stroke-width="1" />
                <text x="124" y="24" text-anchor="middle" fill="#a5b4fc" font-size="9.5" font-family="monospace" font-weight="bold">
                    ${isSaddle ? "Saddle W3 + Oluk (Fig I-1.1-2(a))" : "Fillet — Ped İç Köşe/Boğaz (Table B.3)"}
                </text>
                <rect x="245" y="10" width="135" height="22" rx="4" fill="#022c22" stroke="#10b981" stroke-width="1" />
                <text x="312" y="24" text-anchor="middle" fill="#34d399" font-size="9.5" font-family="monospace" font-weight="bold">
                    Boru: t<tspan baseline-shift="sub" font-size="7">h</tspan> = ${tVal.toFixed(1)} mm
                </text>
                <rect x="388" y="10" width="140" height="22" rx="4" fill="#451a03" stroke="#f59e0b" stroke-width="1" />
                <text x="458" y="24" text-anchor="middle" fill="#fbbf24" font-size="9.5" font-family="monospace" font-weight="bold">
                    Ped: t<tspan baseline-shift="sub" font-size="7">f</tspan> = ${tfVal.toFixed(1)} mm
                </text>
            </g>

            <!-- Carrier Pipe Base (Ana Boru) - with Center Hole Cut for Branch Bore -->
            <!-- Left Pipe Section -->
            <rect x="20" y="${carrierTopY}" width="${leftCollarX - 20}" height="${baselineY - carrierTopY}" fill="#1e293b" stroke="#475569" stroke-width="1.5" />
            <rect x="20" y="${carrierTopY}" width="${leftCollarX - 20}" height="${baselineY - carrierTopY}" fill="url(#pipeHatchPB)" />
            <!-- Right Pipe Section -->
            <rect x="${rightCollarX}" y="${carrierTopY}" width="${width - 20 - rightCollarX}" height="${baselineY - carrierTopY}" fill="#1e293b" stroke="#475569" stroke-width="1.5" />
            <rect x="${rightCollarX}" y="${carrierTopY}" width="${width - 20 - rightCollarX}" height="${baselineY - carrierTopY}" fill="url(#pipeHatchPB)" />
            
            <text x="105" y="${baselineY - 8}" text-anchor="middle" fill="#94a3b8" font-size="10" font-weight="bold">
                ANA BORU (CARRIER PIPE)
            </text>
            <text x="${width - 105}" y="${baselineY - 8}" text-anchor="middle" fill="#94a3b8" font-size="10" font-weight="bold">
                t<tspan baseline-shift="sub" font-size="7">h</tspan> = ${tVal.toFixed(1)} mm
            </text>

            <!-- Reinforcement Pad Plate (Takviye Pedi Gövdesi) -->
            <!-- Left Pad Wing -->
            <rect x="${padLeftX}" y="${padTopY}" width="${leftCollarX - padLeftX}" height="${carrierTopY - padTopY}" fill="#0f172a" stroke="#38bdf8" stroke-width="1.5" />
            <rect x="${padLeftX}" y="${padTopY}" width="${leftCollarX - padLeftX}" height="${carrierTopY - padTopY}" fill="url(#padHatchPB)" />
            <!-- Right Pad Wing -->
            <rect x="${rightCollarX}" y="${padTopY}" width="${padRightX - rightCollarX}" height="${carrierTopY - padTopY}" fill="#0f172a" stroke="#38bdf8" stroke-width="1.5" />
            <rect x="${rightCollarX}" y="${padTopY}" width="${padRightX - rightCollarX}" height="${carrierTopY - padTopY}" fill="url(#padHatchPB)" />

            <text x="${(padLeftX + leftCollarX) / 2}" y="${(padTopY + carrierTopY) / 2 + 4}" text-anchor="middle" fill="#38bdf8" font-size="9" font-weight="bold">
                ${isSaddle ? "SEMER" : "TAKVIYE PEDI"} (t<tspan baseline-shift="sub" font-size="7">f</tspan> = ${tfVal.toFixed(1)})
            </text>
            ${isSaddle ? `<path d="M ${padLeftX} ${carrierTopY + 3} Q ${centerX} ${carrierTopY + 16} ${padRightX} ${carrierTopY + 3}" fill="none" stroke="#38bdf8" stroke-width="1" stroke-dasharray="4 3" opacity="0.7" />
            <text x="${centerX}" y="${carrierTopY + 26}" text-anchor="middle" fill="#38bdf8" font-size="8" font-family="monospace">Şekillendirilmiş etek header eğriliğini sarar — Fig I-1.1-2(a)</text>` : ""}

            <!-- Vertical Branch Pipe (Branşman Nozul Borusu) -->
            <!-- Left Branch Wall -->
            <rect x="${leftCollarX}" y="${branchTopY}" width="${branchWall}" height="${carrierTopY - branchTopY}" fill="#1e293b" stroke="#94a3b8" stroke-width="1.5" />
            <rect x="${leftCollarX}" y="${branchTopY}" width="${branchWall}" height="${carrierTopY - branchTopY}" fill="url(#branchHatchPB)" />
            <!-- Right Branch Wall -->
            <rect x="${centerX + branchInnerR}" y="${branchTopY}" width="${branchWall}" height="${carrierTopY - branchTopY}" fill="#1e293b" stroke="#94a3b8" stroke-width="1.5" />
            <rect x="${centerX + branchInnerR}" y="${branchTopY}" width="${branchWall}" height="${carrierTopY - branchTopY}" fill="url(#branchHatchPB)" />
            <!-- Branch Center Hollow Bore -->
            <rect x="${centerX - branchInnerR}" y="${branchTopY}" width="${branchInnerR * 2}" height="${baselineY - branchTopY}" fill="#020617" opacity="0.85" />
            <text x="${centerX}" y="${(branchTopY + carrierTopY) / 2}" text-anchor="middle" fill="#64748b" font-size="10" font-family="monospace">
                BRANŞMAN DELGİSİ
            </text>

<!-- Inner Fillet Welds: nozul-semer/ped birleşimi (W3, taç üstü) + nozul dibi oluk (Same as Fig I-1) -->
            <!-- Left W3 -->
            <path d="M ${leftCollarX} ${padTopY - filletLeg}
                     Q ${leftCollarX - filletLeg * 0.25} ${padTopY - filletLeg * 0.25} ${leftCollarX - filletLeg} ${padTopY}
                     L ${leftCollarX} ${padTopY} Z"
                   fill="url(#innerFilletGrad)" stroke="#0284c7" stroke-width="1.5" />
            <text x="${leftCollarX - filletLeg / 2}" y="${padTopY - filletLeg / 2 + 3}" text-anchor="middle" fill="#ffffff" font-size="8.5" font-weight="bold">${isSaddle ? "W3" : "İç Köşe"}</text>

            <!-- Right W3 -->
            <path d="M ${rightCollarX} ${padTopY - filletLeg}
                     Q ${rightCollarX + filletLeg * 0.25} ${padTopY - filletLeg * 0.25} ${rightCollarX + filletLeg} ${padTopY}
                     L ${rightCollarX} ${padTopY} Z"
                   fill="url(#innerFilletGrad)" stroke="#0284c7" stroke-width="1.5" />
            <text x="${rightCollarX + filletLeg / 2}" y="${padTopY - filletLeg / 2 + 3}" text-anchor="middle" fill="#ffffff" font-size="8.5" font-weight="bold">${isSaddle ? "W3" : "İç Köşe"}</text>
            <text x="${centerX}" y="${padTopY - filletLeg - 8}" text-anchor="middle" fill="#38bdf8" font-size="8" font-family="monospace">${isSaddle ? "W3 min = M/8 — Nozul dibi oluk: Same as Fig I-1 (N + W1)" : "İç köşe boğaz kaynağı (Table B.3 fillet satırı)"}</text>

            <!-- M (semer sac kalınlığı) etiket -->
            <text x="${leftCollarX}" y="${padTopY + 20}" text-anchor="end" fill="#38bdf8" font-size="8" font-family="monospace">M = ${tfVal.toFixed(1)} mm</text>
            ${isSaddle ? `<text x="${rightCollarX}" y="${padTopY + 20}" text-anchor="start" fill="#38bdf8" font-size="8" font-family="monospace">H = ${tVal.toFixed(1)} mm</text>` : ""}

            <!-- 1/4" NPT Tell-Tale Weep Hole on Left Pad Wing -->
            <rect x="110" y="${padTopY}" width="16" height="${carrierTopY - padTopY}" fill="#020617" stroke="#f59e0b" stroke-width="1.2" stroke-dasharray="2 2" />
            <line x1="118" y1="${padTopY}" x2="118" y2="${carrierTopY}" stroke="#d97706" stroke-width="1" />
            
            <!-- Weep Hole Leader Line and Box -->
            <line x1="118" y1="${padTopY}" x2="118" y2="${padTopY - 35}" stroke="#f59e0b" stroke-width="1.2" />
            <polygon points="118,${padTopY} 115,${padTopY - 6} 121,${padTopY - 6}" fill="#f59e0b" />
            <rect x="35" y="${padTopY - 65}" width="170" height="30" rx="4" fill="#1e1b4b" stroke="#6366f1" stroke-width="1.2" />
            <text x="120" y="${padTopY - 51}" text-anchor="middle" fill="#a5b4fc" font-size="8.5" font-family="monospace" font-weight="bold">
                1/4" NPT WEEP HOLE (Havalık)
            </text>
            <text x="120" y="${padTopY - 39}" text-anchor="middle" fill="#c7d2fe" font-size="7.5">
                ASME B31.8 §831.4.1(h) Sızıntı Kontrolü
            </text>

            <!-- Inner Fillet Dimension Callout -->
            <line x1="${rightCollarX + filletLeg}" y1="${padTopY + 8}" x2="${rightCollarX + filletLeg}" y2="${padTopY + 28}" stroke="#38bdf8" stroke-width="1" />
            <line x1="${rightCollarX}" y1="${padTopY + 8}" x2="${rightCollarX}" y2="${padTopY + 28}" stroke="#38bdf8" stroke-width="1" />
            <line x1="${rightCollarX}" y1="${padTopY + 20}" x2="${rightCollarX + filletLeg}" y2="${padTopY + 20}" stroke="#38bdf8" stroke-width="1" />
            <text x="${rightCollarX + filletLeg / 2}" y="${padTopY + 34}" text-anchor="middle" fill="#38bdf8" font-size="8.5" font-family="monospace">
                Leg: ${(padThickness).toFixed(1)} mm
            </text>
        </svg>
        `;

        this.container.innerHTML = svg;
    }

    // Semer yan profili: branşmandan header'a inen KAVİSLİ KÖPRÜ (M bandı) —
    // referans detaydaki gibi içbükey iç yüz + paralel dışbükey dış yüz, arada
    // kama boşluk. İki eğri varyantı:
    //   o.arc=true  → B: eliptik yay (rx≠ry, 24 segment), iki uçta teğet-sürekli
    //   o.arc=false → A: SABİT R (o.Rpx) gerçek daire yayları: düz kol + R yayı
    //                 + düz kol; üstte yatay top land, ayakta 2M+ foot land
    // Pah durumunda (not b) pah kenarı keskin kalır.
    // s: -1 sol / +1 sağ; o: {padOuter, colIn, collarT, padTopY,
    // carrierTopY, collarTopY, tapered, cut, arc, Rpx}
    saddleSideD(s, o) {
        const plateH = Math.max(1, o.carrierTopY - o.padTopY);
        const rFoot = Math.min(o.collarT / 2, plateH * 0.4);
        const rTop = o.collarT / 4;
        const rTopIn = rTop;
        const colOut = o.colIn + s * o.collarT;   // yaka dış yüzü (top land dış ucu)
        const footLand = 2 * o.collarT;           // B kolu ayak alt alnı
        const Rpx = o.arc ? 0 : o.Rpx;            // A kolu sabit yay yarıçapı (px)
        const innerToeX = o.arc ? (o.padOuter - s * footLand) : (o.colIn + s * Rpx);
        const f = (n) => (Math.round(n * 10) / 10);
        // Eliptik yay örnekleyici: S'de yatay teğet → E'de dikey teğet (dış süpürme)
        const ellOut = (sx, sy, ex, ey) => {
            const a = ex - sx, b = sy - ey;
            let p = "";
            for (let k = 1; k <= 24; k++) {
                const t = k / 24 * Math.PI / 2;
                p += `L ${f(sx + a * Math.sin(t))},${f(sy - b * (1 - Math.cos(t)))} `;
            }
            return p;
        };
        // Eliptik yay: dikey teğetle başla (yaka üst iç) → yatay teğetle bit (ayak)
        const ellIn = (sx, sy, ex, ey) => {
            const a = s * (sx - ex), b = ey - sy;
            let p = "";
            for (let k = 1; k <= 24; k++) {
                const t = k / 24 * Math.PI / 2;
                p += `L ${f(sx - s * a * (1 - Math.cos(t)))},${f(sy + b * Math.sin(t))} `;
            }
            return p;
        };
        // Ayak: taban + düz alın + üst yuvarlak/pah
        let d = `M ${f(o.padOuter)},${f(o.carrierTopY)} `;
        let topEdgeX;
        if (o.tapered) {
            // Pah köşeli kalır (not b)
            d += `L ${f(o.padOuter)},${f(o.padTopY + o.cut)} L ${f(o.padOuter - s * o.cut)},${f(o.padTopY)} `;
            topEdgeX = o.padOuter - s * o.cut;
        } else {
            d += `L ${f(o.padOuter)},${f(o.padTopY + rFoot)} Q ${f(o.padOuter)},${f(o.padTopY)} ${f(o.padOuter - s * rFoot)},${f(o.padTopY)} `;
            // A kolu: branşmandaki teğet boyuna simetrik — üst kenarda M boyu düz
            let runM = 0;
            if (!o.arc) {
                const avail = -s * (colOut - o.padOuter) - rFoot - 2;  // merkeze doğru kullanılabilir üst kenar
                runM = Math.min(o.collarT, Math.max(0, avail));
                if (runM > 0.5) d += `L ${f(o.padOuter - s * (rFoot + runM))},${f(o.padTopY)} `;
            }
            topEdgeX = o.padOuter - s * (rFoot + runM);
        }
        // DIŞ süpürme: T1'e düz kol, SABİT R daire yayı ile yaka yüzüne
        if (o.arc) {
            d += ellOut(topEdgeX, o.padTopY, colOut, o.collarTopY + rTop);
        } else {
            const T1x = colOut + s * Rpx, T2y = o.padTopY - Rpx;
            d += `L ${f(T1x)},${f(o.padTopY)} `;
            d += `A ${f(Rpx)} ${f(Rpx)} 0 0 ${s === 1 ? 1 : 0} ${f(colOut)},${f(T2y)} `;
        }
        // Yaka üst yuvarlağı + top land (yatay, üst W3 oturağı)
        d += `Q ${f(colOut)},${f(o.collarTopY)} ${f(colOut - s * rTop)},${f(o.collarTopY)} `;
        d += `L ${f(o.colIn)},${f(o.collarTopY)} `;
        // İç üst köşe yuvarlağı (küçük; üst W3 altında kalır)
        d += `Q ${f(o.colIn)},${f(o.collarTopY)} ${f(o.colIn)},${f(o.collarTopY + rTopIn)} `;
        // İÇ süpürme: iç yüzden T3'e düz kol, SABİT R daire yayı ile ayak alnına
        if (o.arc) {
            d += ellIn(o.colIn, o.collarTopY + rTopIn, innerToeX, o.carrierTopY);
        } else {
            const T3y = o.carrierTopY - Rpx;
            d += `L ${f(o.colIn)},${f(T3y)} `;
            d += `A ${f(Rpx)} ${f(Rpx)} 0 0 ${s === 1 ? 0 : 1} ${f(innerToeX)},${f(o.carrierTopY)} `;
        }
        d += `Z`;   // ayak alt alnı (foot land) ile kapanır
        return d;
    }

    // Saddle iç köşe kesiti — ASME B31.8 Fig I-1.1-2(a) CAD:
    // semer header'ı sarar, yaka branşman etrafında yükselir; üst W3 (yaka×branşman)
    // aktif pasolu, alt ayak W3 ölçülü. Her iki kaynak da W3'tür (W3 = min(M,H)).
    saddleInnerSection({ tVal, tfVal, passes, branchBmm = 9.5, branchOdMm = null, arc = false }) {
        const width = 540, height = 300;
        const cutX = 150;                            // kesim ekseni: SAĞ yarı çizilir
        const cxT = (cutX + 520) / 2;                // içerik orta noktası (etiketter)
        const W3mm = Math.min(tfVal, tVal);          // Fig I-1.1-2: W3 = M, ancak H'yi geçemez
        const throat = Math.round(0.707 * W3mm * 100) / 100;
        const tapered = tfVal > tVal;                // not (b): M>H ise etek H'ye pahlanır
        // Dinamik yerleşim (mm tabanlı). Ayak boyu = gerçek ID (OD−2B), yaka iç
        // yüzü = branşman OD; A kolu R-sürümlü (gerçek daire yayları).
        const ARC_R = 40;                            // sabit eğim yarıçapı (mm)
        const bWallMm = Math.max(2, branchBmm);
        const odValid = (typeof branchOdMm === "number" && branchOdMm > 2 * bWallMm);
        const boreHalfMm = odValid ? (branchOdMm - 2 * bWallMm) / 2 : bWallMm * 1.875;
        const bOutMm = odValid ? branchOdMm / 2 : boreHalfMm + bWallMm;
        const idMm = 2 * boreHalfMm;                 // ayak boyu = iç çap
        const odFallback = !odValid && branchOdMm !== null;
        const wrapMm = 12;                           // şematik etek sargı boyu (B kolu)
        const ReffMm = Math.min(ARC_R, idMm);        // R, ayak boyunu aşamaz
        const rShrunk = ReffMm < ARC_R;
        const scaleS = Math.min(11,
            170 / (tVal + tfVal + ReffMm + tfVal / 4 + W3mm),
            340 / (bOutMm + idMm + W3mm + 6));
        const Rpx = ReffMm * scaleS;
        const baselineY = 244;
        const carrierTopY = baselineY - (tVal * scaleS);
        const padTopY = carrierTopY - (tfVal * scaleS);
        const w3Px = Math.max(10, W3mm * scaleS);
        const collarT = Math.max(8, tfVal * scaleS);  // yaka duvar kalınlığı = M
        const rTop = collarT / 4;
        const collarH = Math.max(w3Px * 1.6, 24);
        let collarTopY = arc ? padTopY - collarH : padTopY - Rpx - rTop;  // A: R-sürümlü
        const branchTopY = arc ? collarTopY - w3Px - 10 : 56;             // A: uzun branşman
        const bwPx = Math.max(8, bWallMm * scaleS);   // branşman cidar kalınlığı (B)
        const boreHalf = boreHalfMm * scaleS;         // delik yarı genişliği
        const bOut = bOutMm * scaleS;
        const colIn = cutX + bOut;                   // yaka iç yüzü = branşman OD (sağ)
        const colOut = colIn + collarT;              // yaka dış yüzü
        const rFootPx = Math.min(collarT / 2, tfVal * scaleS * 0.4);
        const skirtHalf = arc
            ? bOut + collarT + w3Px + wrapMm * scaleS
            : bOut + idMm * scaleS;                  // A: ayak = ID
        const padOuter = Math.max(colIn + collarT + 8, Math.min(516 - w3Px, cutX + skirtHalf));
        const cut = tapered ? (tfVal - tVal) * scaleS : 0;
        const innerToeX = arc ? padOuter - 2 * collarT : colIn + Rpx;  // A: yay teğeti
        const weepW = Math.min(13, Math.max(8, 2 * collarT - 8));
        const weepX = innerToeX + 4;                   // havalık: sağlam bölgede, tam boy

        const list = (Array.isArray(passes) && passes.length > 0) ? passes
            : [{ pass_type: "root" }, { pass_type: "fill" }, { pass_type: "cap" }];
        const nPass = list.length;
        const thickOf = (p) => {
            const v = Number(p.layer_thickness_mm);
            if (!isNaN(v) && v > 0) return v;
            if (p.pass_type === "root" || p.pass_type === "cap") return 1.8;
            return 2.0;
        };
        const totalT = list.reduce((a, p) => a + thickOf(p), 0) || 1;
        const fillOf = (t) => t === "root" ? "#065f46" : (t === "hot" ? "#047857" : (t === "cap" ? "#0ea5e9" : (t === "temper_bead" ? "#f59e0b" : "#0369a1")));
        const ptOf = (p, i) => p.pass_type || (i === 0 ? "root" : (i === nPass - 1 ? "cap" : "fill"));
        const F = (P) => `${P[0].toFixed(1)},${P[1].toFixed(1)}`;
        // Üçgen köşe A'dan B-C kenarına bant dilimleri (kök→kapak).
        // Dar üçgende 5+ etiket binmesin diye: ≤4 pasoda tek tek, fazlasında aralık etiketi.
        const bands = (A, B, C, labX, anchor) => {
            let acc = 0, s = "";
            const showAll = nPass <= 4;
            list.forEach((p, i) => {
                const f0 = acc; acc += thickOf(p) / totalT; const f1 = acc;
                const q = (M, f) => [A[0] + (M[0] - A[0]) * f, A[1] + (M[1] - A[1]) * f];
                const b1 = q(B, f0), b2 = q(B, f1), c2 = q(C, f1), c1 = q(C, f0);
                const sel = this.selectedPassIndex === i;
                s += `<polygon points="${F(b1)} ${F(b2)} ${F(c2)} ${F(c1)}" fill="${fillOf(ptOf(p, i))}" stroke="${sel ? "#ffffff" : "#e2e8f0"}" stroke-width="${sel ? 1.6 : 0.7}" opacity="0.92" onclick="window.jointSim.selectPass(${i})" style="cursor:pointer"><title>P${i + 1} ${ptOf(p, i)}</title></polygon>`;
                if (showAll) {
                    const fm = f0 + (f1 - f0) / 2, my = A[1] + (B[1] - A[1]) * fm;
                    s += `<text x="${labX}" y="${(my + 2.5).toFixed(1)}" text-anchor="${anchor}" fill="#e2e8f0" font-size="7" font-family="monospace" font-weight="bold">${_layerPrefix(p)}P${i + 1}</text>`;
                }
            });
            if (!showAll) {
                s += `<text x="${labX}" y="${((A[1] + B[1]) / 2 + 2.5).toFixed(1)}" text-anchor="${anchor}" fill="#e2e8f0" font-size="7" font-family="monospace" font-weight="bold">P1–P${nPass}</text>`;
            }
            s += `<line x1="${B[0]}" y1="${B[1]}" x2="${C[0]}" y2="${C[1]}" stroke="#f8fafc" stroke-width="1.2" opacity="0.9" />`;
            return s;
        };

        const hdrCL = (carrierTopY + baselineY) / 2;
        // Tek-parça semer konturu — SAĞ yarı (kanat + yaka birleşik)
        const geoBase = { collarT, collarH, padTopY, carrierTopY, collarTopY, tapered, cut, arc: !!arc, Rpx };
        const dR = this.saddleSideD(1, { ...geoBase, padOuter: padOuter, colIn: colIn });
        return `
        <svg viewBox="0 0 ${width} ${height}" class="w-full h-auto select-none">
            <defs>
                <pattern id="sdlPipeH" width="9" height="9" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
                    <line x1="0" y1="0" x2="0" y2="9" stroke="#64748b" stroke-width="1" opacity="0.45" />
                </pattern>
                <pattern id="sdlPadH" width="9" height="9" patternTransform="rotate(-45 0 0)" patternUnits="userSpaceOnUse">
                    <line x1="0" y1="0" x2="0" y2="9" stroke="#38bdf8" stroke-width="1" opacity="0.4" />
                </pattern>
                <pattern id="sdlBrH" width="9" height="9" patternTransform="rotate(30 0 0)" patternUnits="userSpaceOnUse">
                    <line x1="0" y1="0" x2="0" y2="9" stroke="#94a3b8" stroke-width="1" opacity="0.5" />
                </pattern>
            </defs>
            <g>
                <rect x="12" y="10" width="212" height="22" rx="4" fill="#1e1b4b" stroke="#6366f1" stroke-width="1" />
                <text x="118" y="24" text-anchor="middle" fill="#a5b4fc" font-size="9" font-family="monospace" font-weight="bold">İç Köşe W3 ½-kesit (Fig I-1.1-2(a))</text>
                <rect x="230" y="10" width="140" height="22" rx="4" fill="#022c22" stroke="#10b981" stroke-width="1" />
                <text x="300" y="24" text-anchor="middle" fill="#34d399" font-size="8.5" font-family="monospace" font-weight="bold">H(th)=${tVal.toFixed(1)} • M(tf)=${tfVal.toFixed(1)}</text>
                <rect x="376" y="10" width="152" height="22" rx="4" fill="#451a03" stroke="#f59e0b" stroke-width="1" />
                <text x="452" y="24" text-anchor="middle" fill="#fbbf24" font-size="8.5" font-family="monospace" font-weight="bold">W3=${W3mm.toFixed(1)} • a=${throat.toFixed(1)}</text>
            </g>
            <text x="${cxT}" y="44" text-anchor="middle" fill="#38bdf8" font-size="8" font-family="monospace">W3 = min(M,H) • min boğaz a = 0.707×W3 — not (a)</text>
            ${odFallback ? `<text x="${cxT}" y="55" text-anchor="middle" fill="#fbbf24" font-size="7.5" font-family="monospace">OD&lt;2B: şematik oranla çizildi — branşman çapını kontrol edin</text>` : ""}
            ${(!arc && rShrunk) ? `<text x="${cxT}" y="${odFallback ? 65 : 55}" text-anchor="middle" fill="#fbbf24" font-size="7.5" font-family="monospace">R ayak boyuna göre küçültüldü (R=${ReffMm.toFixed(1)})</text>` : ""}
            <!-- Header (ana boru) : eksenden sağa -->
            <rect x="${cutX}" y="${carrierTopY}" width="${width - 20 - cutX}" height="${baselineY - carrierTopY}" fill="#1e293b" stroke="#475569" stroke-width="1.5" />
            <rect x="${cutX}" y="${carrierTopY}" width="${width - 20 - cutX}" height="${baselineY - carrierTopY}" fill="url(#sdlPipeH)" />
            <text x="${cxT}" y="${baselineY - 6}" text-anchor="middle" fill="#94a3b8" font-size="9" font-weight="bold">HEADER</text>
            <!-- Semer: tek-parça kontur — SAĞ yarı -->
            <path d="${dR}" fill="#0f172a" stroke="#38bdf8" stroke-width="1.5" stroke-linejoin="round" />
            <path d="${dR}" fill="url(#sdlPadH)" />
            ${tapered ? `<text x="${padOuter - w3Px - 8}" y="${carrierTopY + 12}" text-anchor="end" fill="#fbbf24" font-size="7" font-family="monospace" font-weight="bold">taper→H (b)</text>` : ""}
            <text x="${(colIn + collarT + padOuter) / 2}" y="${(padTopY + carrierTopY) / 2 + 1}" text-anchor="middle" fill="#38bdf8" font-size="8.5" font-weight="bold">SEMER</text>
            <text x="${(colIn + collarT + padOuter) / 2}" y="${(padTopY + carrierTopY) / 2 + 13}" text-anchor="middle" fill="#38bdf8" font-size="8" font-family="monospace">M=${tfVal.toFixed(1)}</text>
            <!-- Branşman sağ duvarı + sağ yarı delik -->
            <rect x="${cutX + boreHalf}" y="${branchTopY}" width="${bwPx}" height="${carrierTopY - branchTopY}" fill="#1e293b" stroke="#94a3b8" stroke-width="1.5" />
            <rect x="${cutX + boreHalf}" y="${branchTopY}" width="${bwPx}" height="${carrierTopY - branchTopY}" fill="url(#sdlBrH)" />
            <rect x="${cutX}" y="${branchTopY}" width="${boreHalf}" height="${carrierTopY - branchTopY}" fill="#020617" opacity="0.85" />
            <!-- Stab-on oturma: branşman header üst yüzeyine oturur, delik burada biter -->
            <line x1="${cutX}" y1="${carrierTopY}" x2="${cutX + boreHalf}" y2="${carrierTopY}" stroke="#f8fafc" stroke-width="1.6" />
            <text x="${cutX + 4}" y="${carrierTopY + 12}" fill="#f8fafc" font-size="7" font-family="monospace">oturma (set-on)</text>
            <text x="${cutX + boreHalf / 2}" y="${(branchTopY + collarTopY) / 2}" text-anchor="middle" fill="#64748b" font-size="7.5" font-family="monospace">BRANŞMAN</text>
            <!-- Kesim ekseni (nokta-çizgi) + yarım kesit notu -->
            <line x1="${cutX}" y1="${branchTopY - 8}" x2="${cutX}" y2="${baselineY + 4}" stroke="#ef4444" stroke-width="1.2" stroke-dasharray="8 2 2 2" />
            <text x="${cutX + 6}" y="${carrierTopY + 24}" fill="#f8fafc" font-size="7.5" font-family="monospace">yarım kesit (eksende kesildi)</text>
            <line x1="${cutX}" y1="${hdrCL}" x2="${width - 20}" y2="${hdrCL}" stroke="#ef4444" stroke-width="1" stroke-dasharray="8 2 2 2" opacity="0.8" />
            <!-- ÜST W3: aktif pasolu (yaka×branşman) -->
            ${bands([colIn, collarTopY], [colIn, collarTopY - w3Px], [colIn + w3Px, collarTopY], colIn + w3Px + 5, "start")}
            <text x="${colIn + w3Px / 2}" y="${collarTopY + 11}" text-anchor="middle" fill="#ffffff" font-size="8" font-weight="bold">W3</text>
            <!-- ALT W3: ayak (ölçülü) -->
            <polygon points="${padOuter},${carrierTopY} ${padOuter},${carrierTopY - w3Px} ${padOuter + w3Px},${carrierTopY}" fill="#0284c7" stroke="#e2e8f0" stroke-width="1.1" opacity="0.75" />
            <text x="${padOuter + w3Px / 2}" y="${carrierTopY + 13}" text-anchor="middle" fill="#e2e8f0" font-size="8" font-weight="bold">W3</text>
            <ellipse cx="${padOuter + w3Px}" cy="${carrierTopY - 3}" rx="11" ry="6" fill="#f59e0b" stroke="#92400e" stroke-width="1.4" />
            <text x="${padOuter + w3Px}" y="${carrierTopY - 1}" text-anchor="middle" fill="#000" font-size="7" font-weight="bold">TB</text>
            <!-- Havalandırma deliği (dar kanatta yazı gizlenir) -->
            <rect x="${weepX}" y="${padTopY}" width="${weepW}" height="${carrierTopY - padTopY}" fill="#020617" stroke="#f59e0b" stroke-width="1.1" stroke-dasharray="2 2" />
            ${padOuter - colIn - collarT > 60 ? `<text x="${weepX + weepW / 2}" y="${arc ? padTopY - 5 : padTopY - 12}" text-anchor="middle" fill="#fbbf24" font-size="7" font-family="monospace" font-weight="bold">1/4" NPT (c)</text>` : ""}
            <text x="${cxT}" y="${baselineY + 15}" text-anchor="middle" fill="#94a3b8" font-size="8" font-family="monospace">Nozul dibi oluk detayı → Branch Groove görünümü (Fig I-1.1-1)</text>
            <text x="${cxT}" y="${baselineY + 28}" text-anchor="middle" fill="#64748b" font-size="7.5" font-family="monospace">(a) eşit bacak, min boğaz 0.707×W3 • (b) M&gt;H ise pah • (c) havalık §831.4.1(h)</text>
        </svg>`;
    }

    renderHotTapBranchGroove(config) {
        // Set-on bransman (Fig I-1.1-1 + yuklenen detay): header surekli, bransman OD ustune oturur.
        // Dis yanda tek pah (bevelAngle inputtan), kok temas noktasinda, kapak dista; her paso L/R aynali.
        // N = Fig I-1.1-1 (1.59-3.18, radyal); stand-off ayri input (1.0-3.0mm dikey).
        const { thicknessMm = 8.18, fitting = "saddle", passes = [] } = config;
        const num = (v, fb) => {
            const n = typeof v === "string" ? parseFloat(v.replace(",", ".")) : Number(v);
            return (isNaN(n) || n <= 0) ? fb : n;
        };
        const headerTh = num(config.headerThicknessMm ?? config.header_thickness_mm, num(thicknessMm, 8.18));
        const tfVal = num(config.fittingThicknessMm ?? config.fitting_thickness_mm, 9.5);
        const branchB = num(config.branchThicknessMm ?? config.branch_thickness_mm, tfVal);  // B: kullanici girdisi, GERCEK oran (capsiz)
        const tGroove = Math.min(branchB, 9.5);      // paso tabani (backend pwps.py ile ayni)
        const rootGap = num(config.rootGapMm ?? config.root_gap_mm, 1.6);
        const standoff = Math.max(1.0, Math.min(3.0, num(config.standoffMm ?? config.standoff_mm, 2.0)));
        const bevelDeg = Math.max(20, Math.min(60, num(config.bevelAngle ?? config.bevel_angle, 30)));
        const isSaddle = (fitting === "saddle");
        const fitName = fitting === "reinforcement_pad" ? "Takviye Pedi" : (fitting === "full_encirclement_sleeve" ? "Tam Saran Kovan" : (isSaddle ? "Semer" : "Manşon"));
        const hasBacking = Boolean(config.backingUsed ?? config.backing_used ?? config.backing ?? false);
        const hasBackgouge = Boolean(config.backgougedRoot ?? config.backgouged_root ?? false);
        const nException = (hasBacking || hasBackgouge);
        const w1Min = Math.max(3 * branchB / 8, 6.35);
        const width = 540, height = 396;
        const bevelRad0 = Math.max(20, Math.min(60, num(config.bevelAngle ?? config.bevel_angle, 30))) * Math.PI / 180;
        const w1Min0 = Math.max(3 * branchB / 8, 6.35);
        // otomatik sigdirma: dikey (H+B) + yatay (pah acilimi + W1) butcesi; H:B orani birebir
        const scale = Math.max(1.2, Math.min(9, 190 / (headerTh + branchB + 8), 300 / (branchB / Math.tan(bevelRad0) + branchB + w1Min0 + 20)));
        const baselineY = 228;
        const carrierTopY = baselineY - (headerTh * scale);
        const centerX = 270;
        const bPx = Math.max(6, branchB * scale);                 // B duvari (dinamik, kullanici girdisinden)
        const nPx = Math.max(2, Math.min(8, rootGap * scale * 0.7));  // N radyal kok araligi (dinamik, sematik min 2px)
        const boreHalf = Math.max(7, bPx * 0.45);                // header delik yari genisligi (dar)
        const branchTopY = 58;
        const bevelRad = bevelDeg * Math.PI / 180;

        const w1Px = Math.max(8, w1Min * scale);  // W1 yatay bacak: gercek olcu, clamp yok (CAD)
        const list = (Array.isArray(passes) && passes.length > 0) ? passes : [{ pass_type: "root" }, { pass_type: "fill" }, { pass_type: "cap" }];
        const nPass = list.length;
        const thickOf = (p, i) => {
            const v = Number(p.layer_thickness_mm);
            if (!isNaN(v) && v > 0) return v;
            if (p.pass_type === "root") return 1.8;
            if (p.pass_type === "cap") return 1.8;
            return 2.0;
        };
        const totalT = list.reduce((a, p, i) => a + thickOf(p, i), 0) || 1;
        const fillOf = (t) => t === "root" ? "#065f46" : (t === "hot" ? "#047857" : (t === "cap" ? "#0ea5e9" : (t === "temper_bead" ? "#f59e0b" : "#0369a1")));
        // Yarim kesit (CAD referansi): sube deligi solda, tek duvar, sagda W1 ucgeni.
        // Alt uc header ustune oturur; A=kok ic-alt kosede (ic cidara temas),
        // B=pah ustu DIS CIDAR uzerinde (tam B boyu temas), C=header topugu (bacak = W1).
        // Bantlar kokten baslar (tek liste); aci yay + notlarda referans olarak yasar.
        const seatY = carrierTopY;  // bransman alt ucu header ust yuzeyinde (oturma)
        const boreCx = centerX - 70;                       // sube ekseni
        const ix = boreCx + boreHalf + nPx;                // duvar ic yuzu (N araligi delik kenarindan)
        const ox = ix + bPx;                               // duvar dis yuzu
        const P1 = [ix, seatY];                            // kok (ic-alt kose)
        const Bpt = [ox, seatY - bPx];                     // pah ustu dis cidar uzerinde
        const Cpt = [ox + w1Px, seatY];                    // header topugu (bacak = W1)
        const ptOf = (p, i) => p.pass_type || (i === 0 ? "root" : (i === nPass - 1 ? "cap" : "fill"));
        let acc = 0, layers = "", labels = "";
        list.forEach((p, i) => {
            const frac = thickOf(p, i) / totalT;
            const f0 = acc; acc += frac; const f1 = acc;
            const pt = ptOf(p, i);
            const isCap = (i === nPass - 1);
            const fname = _esc(String(p.filler_metal || p.filler || "").split(" ")[0]);
            const A = P1, B = Bpt, C = Cpt;
            const q = (M, f) => [A[0] + (M[0] - A[0]) * f, A[1] + (M[1] - A[1]) * f];
            const b1 = q(B, f0), b2 = q(B, f1), c2 = q(C, f1), c1 = q(C, f0);
            const F = (P) => `${P[0].toFixed(1)},${P[1].toFixed(1)}`;
            if (isCap) {
                // Dis kapak icbukey: gorunur yuz (b2->c2) ice cokuk yay;
                // topuklar header ustune (c2) ve pah yuzune (b2) basar
                const mx = (b2[0] + c2[0]) / 2, my = (b2[1] + c2[1]) / 2;
                const len = Math.max(1, Math.hypot(c2[0] - b2[0], c2[1] - b2[1]));
                const sag = len * 0.14;
                const dmx = A[0] - mx, dmy = A[1] - my;
                const dl = Math.max(1, Math.hypot(dmx, dmy));
                const cx = mx + dmx / dl * sag, cy = my + dmy / dl * sag;
                layers += `<path d="M ${F(b1)} L ${F(c1)} L ${F(c2)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${F(b2)} Z" fill="${fillOf(pt)}" stroke="#e2e8f0" stroke-width="0.7" opacity="0.92" />`;
                layers += `<circle cx="${c2[0].toFixed(1)}" cy="${c2[1].toFixed(1)}" r="1.8" fill="#f8fafc" />`;
                layers += `<circle cx="${b2[0].toFixed(1)}" cy="${b2[1].toFixed(1)}" r="1.8" fill="#f8fafc" />`;
            } else {
                layers += `<polygon points="${F(b1)} ${F(b2)} ${F(c2)} ${F(c1)}" fill="${fillOf(pt)}" stroke="#e2e8f0" stroke-width="0.7" opacity="0.92" />`;
            }
            const fmid = f0 + frac / 2;
            const ly = A[1] + (B[1] - A[1]) * fmid;
            labels += `<text x="${(C[0] + 5).toFixed(1)}" y="${ly.toFixed(1)}" fill="#e2e8f0" font-size="7" font-family="monospace" font-weight="bold">P${i + 1}${fname ? " " + fname : ""}</text>`;
        });
        // Bransman duvari: alt uc duz biter, header ustune oturur (pah sembolu kaynak yuzunde + yayda)
        const wallPoly = `${ix},${branchTopY} ${ox},${branchTopY} ${ox},${seatY} ${ix},${seatY}`;
        const R = { A: P1, B: Bpt, C: Cpt, ox };
        const hdrX = 20, hdrW = width - 40;
        const ah = (x, y, dx, dy, c) => `<polygon points="${x},${y} ${x + dx},${y + dy} ${x + dx},${y - dy}" fill="${c}" />`;
        this.container.innerHTML = `
        <svg viewBox="0 0 ${width} ${height}" class="w-full h-auto select-none">
            <defs>
                <pattern id="hdrHatch" width="9" height="9" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
                    <line x1="0" y1="0" x2="0" y2="9" stroke="#64748b" stroke-width="1" opacity="0.45" />
                </pattern>
                <pattern id="brHatch" width="9" height="9" patternTransform="rotate(30 0 0)" patternUnits="userSpaceOnUse">
                    <line x1="0" y1="0" x2="0" y2="9" stroke="#94a3b8" stroke-width="1" opacity="0.5" />
                </pattern>
                <marker id="bvA" markerWidth="7" markerHeight="7" refX="3.5" refY="3.5" orient="auto"><path d="M0,0 L7,3.5 L0,7" fill="none" stroke="#e2e8f0" stroke-width="1" /></marker>
            </defs>
            <g>
                <rect x="12" y="10" width="300" height="22" rx="4" fill="#1e1b4b" stroke="#6366f1" stroke-width="1" />
                <text x="162" y="24" text-anchor="middle" fill="#a5b4fc" font-size="9.5" font-family="monospace" font-weight="bold">Branch Groove — ${fitName} (Fig I-1.1-1 / Weld #1)</text>
                <rect x="318" y="10" width="108" height="22" rx="4" fill="#022c22" stroke="#10b981" stroke-width="1" />
                <text x="372" y="24" text-anchor="middle" fill="#34d399" font-size="8.5" font-family="monospace" font-weight="bold">H=${headerTh.toFixed(1)} B=${branchB.toFixed(1)}</text>
                <rect x="432" y="10" width="96" height="22" rx="4" fill="#451a03" stroke="#f59e0b" stroke-width="1" />
                <text x="480" y="24" text-anchor="middle" fill="#fbbf24" font-size="8.5" font-family="monospace" font-weight="bold">${nPass} paso · CJP</text>
            </g>
            <line x1="${boreCx}" y1="34" x2="${boreCx}" y2="${baselineY + 14}" stroke="#818cf8" stroke-width="1" stroke-dasharray="7 3 1.5 3" opacity="0.8" />
            <rect x="${hdrX}" y="${carrierTopY.toFixed(1)}" width="${hdrW}" height="${(baselineY - carrierTopY).toFixed(1)}" fill="#1e293b" stroke="#475569" stroke-width="1.5" />
            <rect x="${hdrX}" y="${carrierTopY.toFixed(1)}" width="${hdrW}" height="${(baselineY - carrierTopY).toFixed(1)}" fill="url(#hdrHatch)" />
            <rect x="${boreCx - boreHalf}" y="${branchTopY}" width="${(ix - boreCx + boreHalf).toFixed(1)}" height="${(baselineY - branchTopY).toFixed(1)}" fill="#020617" opacity="0.85" />
            <path d="M ${boreCx - boreHalf} ${baselineY} Q ${boreCx} ${baselineY + 10} ${boreCx + boreHalf} ${baselineY}" fill="none" stroke="#64748b" stroke-width="1.2" />
            <polygon points="${wallPoly}" fill="#1e293b" stroke="#cbd5e1" stroke-width="1.5" />
            <polygon points="${wallPoly}" fill="url(#brHatch)" />
            <line x1="${ix - 40}" y1="${branchTopY + 30}" x2="${ix + bPx / 2}" y2="${branchTopY + 44}" stroke="#e2e8f0" stroke-width="1" />
            <polygon points="${ix + bPx / 2},${branchTopY + 44} ${ix + bPx / 2 - 5},${branchTopY + 38} ${ix + bPx / 2 + 1},${branchTopY + 45}" fill="#e2e8f0" />
            <text x="${ix - 44}" y="${branchTopY + 28}" text-anchor="end" fill="#e2e8f0" font-size="9" font-weight="bold">Branch</text>
            <line x1="${width - 30}" y1="${baselineY - 30}" x2="${width - 70}" y2="${carrierTopY + (baselineY - carrierTopY) / 2}" stroke="#e2e8f0" stroke-width="1" />
            <polygon points="${width - 70},${carrierTopY + (baselineY - carrierTopY) / 2} ${width - 64},${carrierTopY + (baselineY - carrierTopY) / 2 - 4} ${width - 63},${carrierTopY + (baselineY - carrierTopY) / 2 + 3}" fill="#e2e8f0" />
            <text x="${width - 26}" y="${baselineY - 32}" text-anchor="end" fill="#e2e8f0" font-size="9" font-weight="bold">Header</text>
            <rect x="${(P1[0] - 3).toFixed(1)}" y="${seatY - bPx - 18}" width="${(Cpt[0] - P1[0] + 6).toFixed(1)}" height="${(bPx + 26).toFixed(1)}" fill="none" stroke="#f59e0b" stroke-width="1.2" stroke-dasharray="5 3" rx="3" />
            <text x="${(P1[0] + Cpt[0]) / 2}" y="${seatY - bPx - 22}" text-anchor="middle" fill="#fbbf24" font-size="8" font-family="monospace" font-weight="bold">1 no'lu kaynak — CJP tam nüfuziyet (Fig B.7/B.12 Weld #1)</text>
            ${layers}
            ${labels}
            <line x1="${ox + 4}" y1="${seatY - bPx}" x2="${ox + 4 + 26 * Math.sin(bevelRad)}" y2="${seatY - bPx + 26 * Math.cos(bevelRad)}" stroke="#e2e8f0" stroke-width="1" stroke-dasharray="3 2" marker-end="url(#bvA)" />
            <text x="${ox + 8 + 26 * Math.sin(bevelRad)}" y="${seatY - bPx + 26 * Math.cos(bevelRad) + 3}" fill="#e2e8f0" font-size="8" font-family="monospace" font-weight="bold">${bevelDeg}° min (ağız ref.)</text>
            <line x1="${ox}" y1="${carrierTopY + 10}" x2="${Cpt[0]}" y2="${carrierTopY + 10}" stroke="#38bdf8" stroke-width="1.2" />
            <line x1="${ox}" y1="${carrierTopY}" x2="${ox}" y2="${carrierTopY + 13}" stroke="#38bdf8" stroke-width="1" />
            <line x1="${Cpt[0]}" y1="${carrierTopY}" x2="${Cpt[0]}" y2="${carrierTopY + 13}" stroke="#38bdf8" stroke-width="1" />
            ${ah(ox, carrierTopY + 10, 5, 2.4, "#38bdf8")}${ah(Cpt[0], carrierTopY + 10, -5, 2.4, "#38bdf8")}
            <text x="${Cpt[0] + 4}" y="${carrierTopY + 13}" fill="#38bdf8" font-size="8" font-family="monospace" font-weight="bold">W1=${w1Min.toFixed(2)}</text>
            <line x1="${boreCx + boreHalf}" y1="${seatY - 6}" x2="${ix}" y2="${seatY - 6}" stroke="#f59e0b" stroke-width="1.2" />
            <line x1="${boreCx + boreHalf}" y1="${seatY - 9}" x2="${boreCx + boreHalf}" y2="${seatY - 3}" stroke="#f59e0b" stroke-width="1" />
            <line x1="${ix}" y1="${seatY - 9}" x2="${ix}" y2="${seatY - 3}" stroke="#f59e0b" stroke-width="1" />
            ${ah(boreCx + boreHalf, seatY - 6, 4, 2, "#f59e0b")}${ah(ix, seatY - 6, -4, 2, "#f59e0b")}
            <rect x="${boreCx - 28}" y="${seatY - 30}" width="56" height="12" rx="3" fill="#0f172a" stroke="#f59e0b" stroke-width="0.8" />
            <text x="${boreCx}" y="${seatY - 21}" text-anchor="middle" fill="#fbbf24" font-size="7.5" font-family="monospace" font-weight="bold">N=${rootGap.toFixed(2)}${nException ? "*" : ""}</text>
            <line x1="${width - 40}" y1="${carrierTopY}" x2="${width - 40}" y2="${baselineY}" stroke="#38bdf8" stroke-width="1.2" />
            <line x1="${width - 44}" y1="${carrierTopY}" x2="${width - 36}" y2="${carrierTopY}" stroke="#38bdf8" stroke-width="1" />
            <line x1="${width - 44}" y1="${baselineY}" x2="${width - 36}" y2="${baselineY}" stroke="#38bdf8" stroke-width="1" />
            <polygon points="${width - 40},${carrierTopY} ${width - 43},${carrierTopY + 6} ${width - 37},${carrierTopY + 6}" fill="#38bdf8" />
            <polygon points="${width - 40},${baselineY} ${width - 43},${baselineY - 6} ${width - 37},${baselineY - 6}" fill="#38bdf8" />
            <text x="${width - 46}" y="${(carrierTopY + baselineY) / 2}" text-anchor="end" fill="#38bdf8" font-size="8" font-family="monospace" font-weight="bold">H=${headerTh.toFixed(1)}</text>
            <text x="${centerX}" y="${baselineY + 15}" text-anchor="middle" fill="#38bdf8" font-size="8.5" font-family="monospace" font-weight="bold">W1 min = ${w1Min.toFixed(2)} mm (3B/8, min 6.35) — Table B.3 Branch groove</text>
            <g>
                <rect x="20" y="${baselineY + 22}" width="${width - 40}" height="136" rx="6" fill="#0f172a" stroke="#f59e0b" stroke-width="1" opacity="0.98" />
                <text x="32" y="${baselineY + 38}" fill="#fbbf24" font-size="8.5" font-family="monospace" font-weight="bold">GENERAL NOTES — Fig I-1.1-1 (Openings Without Reinforcement):</text>
                <text x="32" y="${baselineY + 53}" fill="${isSaddle ? "#fbbf24" : "#64748b"}" font-size="8" font-family="monospace" font-weight="${isSaddle ? "bold" : "normal"}">(a) Saddle kullanılıyorsa bu bağlantı tipinin üzerine geçirilir.${isSaddle ? " — BU İŞTE UYGULANIR" : ""}</text>
                <text x="32" y="${baselineY + 68}" fill="#cbd5e1" font-size="8" font-family="monospace">(b) W1 = 3B/8, min 1/4 in. (6.35 mm) — B = branşman duvarı (${branchB.toFixed(1)} mm) → W1min ${w1Min.toFixed(2)} mm.</text>
                <text x="32" y="${baselineY + 83}" fill="#cbd5e1" font-size="8" font-family="monospace">(c) N = 1/16 in. (1.59 mm) min – 1/8 in. (3.18 mm) max${nException ? "; backweld/backing var — sınır uygulanmaz." : ", backweld/backing yoksa uygulanır."}</text>
                <text x="32" y="${baselineY + 98}" fill="#cbd5e1" font-size="7.5" font-family="monospace">Pah: ${bevelDeg}° min tek dış pah (branşman ucu kaynak ağızlı); alt uç header üstüne oturur; B=${branchB.toFixed(1)} H=${headerTh.toFixed(1)} (gerçek oran).</text>
                <text x="32" y="${baselineY + 111}" fill="#cbd5e1" font-size="7.5" font-family="monospace">Bu oluk kaynağı tam nüfuziyetlidir (CJP); kök iç cidarda (A), pah üstü dış cidarda (B, tam B boyu), topuk headerda (C); içbükey kapak dışta biter.</text>
                <text x="32" y="${baselineY + 124}" fill="#64748b" font-size="7.5" font-family="monospace">API 1104 Fig B.7/B.12: boyalı bantlar 1 no'lu kaynak pasolarıdır (tek liste, yarım kesit).</text>
            </g>
        </svg>`;
    }

    renderHotTapSleeveBranchFillet(config) {
        // Manşon-branşman birleşim köşesi (yalnızca full sleeve): yatay manşon levhası + nozul + 2 köşe üçgeni
        const { fittingThicknessMm, fitting_thickness_mm } = config;
        let tfVal = parseFloat(String(fittingThicknessMm ?? fitting_thickness_mm ?? 9.5).replace(",", "."));
        if (isNaN(tfVal) || tfVal <= 0) tfVal = 9.5;
        const width = 540, height = 280;
        const sleeveY = 150, sleeveT = Math.max(10, tfVal * 1.1);
        const centerX = 270, nozzleHalf = 46, nozzleTopY = 52;
        const leg = 22;
        this.container.innerHTML = `
        <svg viewBox="0 0 ${width} ${height}" class="w-full h-auto select-none">
            <g>
                <rect x="12" y="10" width="300" height="22" rx="4" fill="#1e1b4b" stroke="#6366f1" stroke-width="1" />
                <text x="162" y="24" text-anchor="middle" fill="#a5b4fc" font-size="9.5" font-family="monospace" font-weight="bold">Branşman Köşe W1 (sleeve-to-branch fillet)</text>
                <rect x="320" y="10" width="120" height="22" rx="4" fill="#022c22" stroke="#10b981" stroke-width="1" />
                <text x="380" y="24" text-anchor="middle" fill="#34d399" font-size="9.5" font-family="monospace" font-weight="bold">tf = ${tfVal.toFixed(1)} mm</text>
            </g>
            <rect x="30" y="${sleeveY}" width="${width - 60}" height="${sleeveT}" fill="#0f172a" stroke="#38bdf8" stroke-width="1.5" />
            <text x="90" y="${sleeveY + sleeveT / 2 + 4}" fill="#38bdf8" font-size="9" font-weight="bold">MANŞON BOĞAZI</text>
            <rect x="${centerX - nozzleHalf}" y="${nozzleTopY}" width="${nozzleHalf}" height="${sleeveY - nozzleTopY}" fill="#1e293b" stroke="#94a3b8" stroke-width="1.5" />
            <rect x="${centerX}" y="${nozzleTopY}" width="${nozzleHalf}" height="${sleeveY - nozzleTopY}" fill="#1e293b" stroke="#94a3b8" stroke-width="1.5" />
            <rect x="${centerX - nozzleHalf + 10}" y="${nozzleTopY}" width="${nozzleHalf * 2 - 20}" height="${sleeveY - nozzleTopY}" fill="#020617" opacity="0.7" />
            <text x="${centerX}" y="${nozzleTopY + 20}" text-anchor="middle" fill="#64748b" font-size="9" font-family="monospace">BRANŞMAN</text>
            <polygon points="${centerX - nozzleHalf},${sleeveY} ${centerX - nozzleHalf - leg},${sleeveY} ${centerX - nozzleHalf},${sleeveY - leg}" fill="#0284c7" stroke="#e2e8f0" stroke-width="1.2" />
            <polygon points="${centerX + nozzleHalf},${sleeveY} ${centerX + nozzleHalf + leg},${sleeveY} ${centerX + nozzleHalf},${sleeveY - leg}" fill="#0284c7" stroke="#e2e8f0" stroke-width="1.2" />
            <text x="${centerX - nozzleHalf - leg / 2}" y="${sleeveY - 8}" text-anchor="middle" fill="#ffffff" font-size="8.5" font-weight="bold">Köşe 1</text>
            <text x="${centerX + nozzleHalf + leg / 2}" y="${sleeveY - 8}" text-anchor="middle" fill="#ffffff" font-size="8.5" font-weight="bold">Köşe 2</text>
            <text x="${centerX}" y="${sleeveY + sleeveT + 24}" text-anchor="middle" fill="#38bdf8" font-size="9" font-family="monospace">Manşon-branşman köşe dikişi: ana boruya temas yok (delinme riski yok)</text>
        </svg>`;
    }

    renderHotTapPadOuterFillet(config) {
        // Takviye pedi / semer dış köşe görünümü: etek + 2 dış köşe üçgeni + taşıyıcı ayak ucu TB işaretleri
        const { thicknessMm = 8.18, fitting = "reinforcement_pad", passes = [] } = config;
        let tVal = typeof thicknessMm === "string" ? parseFloat(thicknessMm.replace(",", ".")) : Number(thicknessMm);
        if (isNaN(tVal) || tVal <= 0) tVal = 8.18;
        let tfVal = parseFloat(String(config.fittingThicknessMm ?? config.fitting_thickness_mm ?? 9.5).replace(",", "."));
        if (isNaN(tfVal) || tfVal <= 0) tfVal = 9.5;
        const isSaddle = (fitting === "saddle");
        const width = 540, height = 300;
        // ---- Saddle dış köşe: Fig I-1.1-2(a) ayak detayı, SAĞ yarı (alt W3 aktif + paso bantları) ----
        // Ayak boyu = gerçek ID (OD−2B); OD kelepçeli branchDiameterMm'den gelir.
        if (isSaddle) {
            const bIn = parseFloat(String(config.branchThicknessMm ?? config.branch_thickness_mm ?? tfVal).replace(",", "."));
            const branchBmm = (!isNaN(bIn) && bIn > 0) ? bIn : tfVal;
            const odIn = parseFloat(String(config.branchDiameterMm ?? config.branch_diameter_mm ?? "").replace(",", "."));
            const branchOdMm = (!isNaN(odIn) && odIn > 0) ? odIn : null;
            this.container.innerHTML = this.saddleOuterSection({ tVal, tfVal, passes, branchBmm, branchOdMm });
            return;
        }
        // Split-tee ile ayni dinamik (ASME B31.8 Fig I-1.1-4): gap + legMin/legMax + taper
        const gapMm = 1.6;
        const legMin = (1.0 * tVal) + gapMm;
        const legMax = (1.4 * tVal) + gapMm;
        const filletLegMm = Math.max(legMin, Math.min(tfVal, 1.2 * tVal + gapMm));
        const maxEndFace = 1.4 * tVal;
        const needsTaper = (tfVal > maxEndFace);
        const endFaceMm = needsTaper ? maxEndFace : tfVal;
        const scale = Math.min(180 / ((tVal + tfVal) * 1.5), 11);
        const baselineY = 240;
        const carrierTopY = baselineY - (tVal * scale);
        const skirtTopY = carrierTopY - (tfVal * scale);
        const taperFaceTopY = carrierTopY - (endFaceMm * scale);
        const centerX = 270;
        const skirtHalf = 165;
        const branchHalf = 54;
        const leg = filletLegMm * scale;          // yatay bacak (px) — split-tee ile ayni formul
        // Dikey bacak endFace ile sınırlı (pah dahil): ince tf'de üst köşe kenardan kopmaz.
        // İkizkenar zorunlu değil — kalınlıklara göre dinamik üçgen.
        const legVmm = Math.min(filletLegMm, endFaceMm);
        const legV = legVmm * scale;
        const toeL = centerX - skirtHalf - leg, toeR = centerX + skirtHalf + leg;
        const figRef = "Fig I-1.1-2(b) Pad";
        // Paso bantları (saddle bölümleriyle aynı tip-renk haritası, tıklanabilir)
        const padList = (Array.isArray(passes) && passes.length > 0) ? passes
            : [{ pass_type: "root" }, { pass_type: "fill" }, { pass_type: "cap" }, { pass_type: "temper_bead" }];
        const padN = padList.length;
        const padThickOf = (p) => {
            const v = Number(p.layer_thickness_mm);
            if (!isNaN(v) && v > 0) return v;
            if (p.pass_type === "root" || p.pass_type === "cap") return 1.8;
            if (p.pass_type === "temper_bead") return 1.5;
            return 2.0;
        };
        const padTotalT = padList.reduce((a, p) => a + padThickOf(p), 0) || 1;
        const padFillOf = (t) => t === "root" ? "#065f46" : (t === "hot" ? "#047857" : (t === "cap" ? "#0ea5e9" : (t === "temper_bead" ? "#f59e0b" : "#0369a1")));
        const padPtOf = (p, i) => p.pass_type || (i === 0 ? "root" : (i === padN - 1 ? "cap" : "fill"));
        const padF = (P) => `${P[0].toFixed(1)},${P[1].toFixed(1)}`;
        const padBands = (A, B, C, labX, anchor) => {
            let acc = 0, s = "";
            padList.forEach((p, i) => {
                const f0 = acc; acc += padThickOf(p) / padTotalT; const f1 = acc;
                const q = (M, f) => [A[0] + (M[0] - A[0]) * f, A[1] + (M[1] - A[1]) * f];
                const b1 = q(B, f0), b2 = q(B, f1), c2 = q(C, f1), c1 = q(C, f0);
                const sel = this.selectedPassIndex === i;
                s += `<polygon points="${padF(b1)} ${padF(b2)} ${padF(c2)} ${padF(c1)}" fill="${padFillOf(padPtOf(p, i))}" stroke="${sel ? "#ffffff" : "#e2e8f0"}" stroke-width="${sel ? 1.6 : 0.7}" opacity="0.92" onclick="window.jointSim.selectPass(${i})" style="cursor:pointer"><title>P${i + 1} ${padPtOf(p, i)}</title></polygon>`;
                if (padN <= 4) {
                    const fm = f0 + (f1 - f0) / 2, my = A[1] + (B[1] - A[1]) * fm;
                    s += `<text x="${labX}" y="${(my + 2.5).toFixed(1)}" text-anchor="${anchor}" fill="#e2e8f0" font-size="7" font-family="monospace" font-weight="bold">${_layerPrefix(p)}P${i + 1}</text>`;
                }
            });
            if (padN > 4) {
                s += `<text x="${labX}" y="${((A[1] + B[1]) / 2 + 2.5).toFixed(1)}" text-anchor="${anchor}" fill="#e2e8f0" font-size="7" font-family="monospace" font-weight="bold">P1–P${padN}</text>`;
            }
            s += `<line x1="${B[0]}" y1="${B[1]}" x2="${C[0]}" y2="${C[1]}" stroke="#f8fafc" stroke-width="1.2" opacity="0.9" />`;
            return s;
        };
        const skirtShape = (x0, x1, toeDir) => {
            const topY = needsTaper ? taperFaceTopY : skirtTopY;
            const taperCut = needsTaper ? (tfVal - endFaceMm) * scale : 0;
            if (!needsTaper)
                return `<rect x="${Math.min(x0, x1)}" y="${skirtTopY}" width="${Math.abs(x1 - x0)}" height="${carrierTopY - skirtTopY}" fill="#0f172a" stroke="#38bdf8" stroke-width="1.5" />`;
            const outer = toeDir < 0 ? x0 : x1, inner = toeDir < 0 ? x1 : x0;
            return `<polygon points="${outer + (toeDir < 0 ? taperCut : -taperCut)},${skirtTopY} ${inner},${skirtTopY} ${inner},${carrierTopY} ${outer},${carrierTopY} ${outer},${taperFaceTopY}" fill="#0f172a" stroke="#38bdf8" stroke-width="1.5" />`;
        };
        this.container.innerHTML = `
        <svg viewBox="0 0 ${width} ${height}" class="w-full h-auto select-none">
            <g>
                <rect x="12" y="10" width="200" height="22" rx="4" fill="#1e1b4b" stroke="#6366f1" stroke-width="1" />
                <text x="112" y="24" text-anchor="middle" fill="#a5b4fc" font-size="9" font-family="monospace" font-weight="bold">Dış Köşe ×2 (${figRef})</text>
                <rect x="218" y="10" width="100" height="22" rx="4" fill="#022c22" stroke="#10b981" stroke-width="1" />
                <text x="268" y="24" text-anchor="middle" fill="#34d399" font-size="8.5" font-family="monospace" font-weight="bold">th=${tVal.toFixed(1)}</text>
                <rect x="324" y="10" width="100" height="22" rx="4" fill="#1e1b4b" stroke="#6366f1" stroke-width="1" />
                <text x="374" y="24" text-anchor="middle" fill="#a5b4fc" font-size="8.5" font-family="monospace" font-weight="bold">tf=${tfVal.toFixed(1)}</text>
                <rect x="430" y="10" width="98" height="22" rx="4" fill="#451a03" stroke="#f59e0b" stroke-width="1" />
                <text x="479" y="24" text-anchor="middle" fill="#fbbf24" font-size="8.5" font-family="monospace" font-weight="bold">TB uçta</text>
            </g>
<rect x="20" y="${carrierTopY}" width="${width - 40}" height="${baselineY - carrierTopY}" fill="#1e293b" stroke="#475569" stroke-width="1.5" />
            <text x="105" y="${baselineY - 8}" text-anchor="middle" fill="#94a3b8" font-size="10" font-weight="bold">ANA BORU (CARRIER PIPE)</text>
            ${skirtShape(centerX - skirtHalf, centerX - branchHalf, -1)}
            ${skirtShape(centerX + branchHalf, centerX + skirtHalf, 1)}
            ${needsTaper ? `<text x="${centerX + skirtHalf + 8}" y="${skirtTopY - 8}" fill="#fbbf24" font-size="7.5" font-family="monospace" font-weight="bold">45° pah (tf>1.4th, I-1.1-4)</text>` : ``}
            <text x="${centerX}" y="${(skirtTopY + carrierTopY) / 2}" text-anchor="middle" fill="#38bdf8" font-size="9" font-weight="bold">TAKVİYE PEDİ</text>
            <rect x="${centerX - branchHalf}" y="48" width="${branchHalf}" height="${carrierTopY - 48}" fill="#1e293b" stroke="#475569" stroke-width="1" opacity="0.55" />
            <rect x="${centerX}" y="48" width="${branchHalf}" height="${carrierTopY - 48}" fill="#1e293b" stroke="#475569" stroke-width="1" opacity="0.55" />
            <rect x="${centerX - 52}" y="${skirtTopY}" width="10" height="${carrierTopY - skirtTopY}" fill="#020617" stroke="#f59e0b" stroke-width="1" stroke-dasharray="2 2" />
            <text x="${centerX - 47}" y="${skirtTopY - 6}" text-anchor="middle" fill="#fbbf24" font-size="7" font-family="monospace" font-weight="bold">1/4" NPT</text>
            ${padBands([centerX - skirtHalf, carrierTopY], [centerX - skirtHalf, carrierTopY - legV], [toeL, carrierTopY], toeL - 5, "end")}
            ${padBands([centerX + skirtHalf, carrierTopY], [centerX + skirtHalf, carrierTopY - legV], [toeR, carrierTopY], toeR + 5, "start")}
            <ellipse cx="${toeL + 4}" cy="${carrierTopY - 3}" rx="13" ry="6.5" fill="#f59e0b" stroke="#92400e" stroke-width="1.5" />
            <text x="${toeL + 4}" y="${carrierTopY - 1}" text-anchor="middle" fill="#000000" font-size="7.5" font-weight="bold">TB</text>
            <ellipse cx="${toeR - 4}" cy="${carrierTopY - 3}" rx="13" ry="6.5" fill="#f59e0b" stroke="#92400e" stroke-width="1.5" />
            <text x="${toeR - 4}" y="${carrierTopY - 1}" text-anchor="middle" fill="#000000" font-size="7.5" font-weight="bold">TB</text>
            <text x="${centerX - skirtHalf - leg / 2}" y="${carrierTopY - legV - 6}" text-anchor="middle" fill="#ffffff" font-size="8.5" font-weight="bold">W2-1</text>
            <text x="${centerX + skirtHalf + leg / 2}" y="${carrierTopY - legV - 6}" text-anchor="middle" fill="#ffffff" font-size="8.5" font-weight="bold">W2-2</text>
            <line x1="${centerX - skirtHalf}" y1="${carrierTopY + 8}" x2="${toeL}" y2="${carrierTopY + 8}" stroke="#94a3b8" stroke-width="1" />
            <line x1="${centerX - skirtHalf}" y1="${carrierTopY + 5}" x2="${centerX - skirtHalf}" y2="${carrierTopY + 11}" stroke="#94a3b8" stroke-width="1" />
            <line x1="${toeL}" y1="${carrierTopY + 5}" x2="${toeL}" y2="${carrierTopY + 11}" stroke="#94a3b8" stroke-width="1" />
            <text x="${centerX}" y="${carrierTopY + 20}" text-anchor="middle" fill="#38bdf8" font-size="8" font-family="monospace" font-weight="bold">Bacak ${filletLegMm.toFixed(1)}×${legVmm.toFixed(1)} (aralık ${legMin.toFixed(1)}–${legMax.toFixed(1)})</text>
            <text x="${centerX}" y="${baselineY + 34}" text-anchor="middle" fill="#38bdf8" font-size="9" font-family="monospace">W2 min = M/2 (min 6.35 mm) — Table B.3 Fillet satırı: 4NB + 4RB + 4 Makro</text>
        </svg>`;
    }

    // Saddle dış köşe detayı — Fig I-1.1-2(a) ayak görünümü:
    // ALT W3 (etek×header) aktif pasolu; üst yaka W3 bağlam olarak ölçülü.
    saddleOuterSection({ tVal, tfVal, passes, branchBmm = 9.5, branchOdMm = null, arc = false }) {
        const width = 540, height = 300;
        const cutX = 150;                            // kesim ekseni: SAĞ yarı çizilir
        const cxT = (cutX + 520) / 2;
        const W3mm = Math.min(tfVal, tVal);          // W3 = M, ancak H'yi geçemez
        const throat = Math.round(0.707 * W3mm * 100) / 100;
        const tapered = tfVal > tVal;                // not (b)
        // Dinamik yerleşim (mm tabanlı). Ayak boyu = gerçek ID (OD−2B), yaka iç
        // yüzü = branşman OD; A kolu R-sürümlü (gerçek daire yayları).
        const ARC_R = 40;                            // sabit eğim yarıçapı (mm)
        const bWallMm = Math.max(2, branchBmm);
        const odValid = (typeof branchOdMm === "number" && branchOdMm > 2 * bWallMm);
        const bOutMm = odValid ? branchOdMm / 2 : bWallMm * 2.875;
        const idMm = odValid ? branchOdMm - 2 * bWallMm : 2 * (bOutMm - bWallMm);
        const odFallback = !odValid && branchOdMm !== null;
        const wrapMm = 12;                           // şematik etek sargı boyu (B kolu)
        const ReffMm = Math.min(ARC_R, idMm);        // R, ayak boyunu aşamaz
        const rShrunk = ReffMm < ARC_R;
        const scaleS = Math.min(11,
            190 / ((tVal + tfVal) * 1.4 + W3mm * 2.0 + ReffMm),
            340 / (bOutMm + idMm + W3mm + 6));
        const Rpx = ReffMm * scaleS;
        const baselineY = 244;
        const carrierTopY = baselineY - (tVal * scaleS);
        const padTopY = carrierTopY - (tfVal * scaleS);
        const w3Px = Math.max(10, W3mm * scaleS);
        const bOut = bOutMm * scaleS;
        const colIn = cutX + bOut;
        const collarT = Math.max(8, tfVal * scaleS);
        const rTop = collarT / 4;
        const rFootPx = Math.min(collarT / 2, tfVal * scaleS * 0.4);
        const collarH = Math.max(w3Px * 1.2, 20);
        let collarTopY = arc ? padTopY - collarH : padTopY - Rpx - rTop;  // A: R-sürümlü
        const ghostTopY = 64;
        const cut = tapered ? (tfVal - tVal) * scaleS : 0;
        const skirtHalf = arc
            ? bOut + collarT + w3Px + wrapMm * scaleS
            : bOut + idMm * scaleS;                      // A: ayak = ID
        const padOuter = Math.max(colIn + collarT + 8, Math.min(516 - w3Px, cutX + skirtHalf));
        const innerToeX = arc ? padOuter - 2 * collarT : colIn + Rpx;  // A: yay teğeti
        const weepW = Math.min(13, Math.max(8, 2 * collarT - 8));
        const weepX = innerToeX + 4;                   // havalık: sağlam bölgede, tam boy

        const list = (Array.isArray(passes) && passes.length > 0) ? passes
            : [{ pass_type: "root" }, { pass_type: "fill" }, { pass_type: "cap" }, { pass_type: "temper_bead" }];
        const nPass = list.length;
        const thickOf = (p) => {
            const v = Number(p.layer_thickness_mm);
            if (!isNaN(v) && v > 0) return v;
            if (p.pass_type === "root" || p.pass_type === "cap") return 1.8;
            if (p.pass_type === "temper_bead") return 1.5;
            return 2.0;
        };
        const totalT = list.reduce((a, p) => a + thickOf(p), 0) || 1;
        const fillOf = (t) => t === "root" ? "#065f46" : (t === "hot" ? "#047857" : (t === "cap" ? "#0ea5e9" : (t === "temper_bead" ? "#f59e0b" : "#0369a1")));
        const ptOf = (p, i) => p.pass_type || (i === 0 ? "root" : (i === nPass - 1 ? "cap" : "fill"));
        const F = (P) => `${P[0].toFixed(1)},${P[1].toFixed(1)}`;
        const bands = (A, B, C, labX, anchor) => {
            let acc = 0, s = "";
            list.forEach((p, i) => {
                const f0 = acc; acc += thickOf(p) / totalT; const f1 = acc;
                const q = (M, f) => [A[0] + (M[0] - A[0]) * f, A[1] + (M[1] - A[1]) * f];
                const b1 = q(B, f0), b2 = q(B, f1), c2 = q(C, f1), c1 = q(C, f0);
                const sel = this.selectedPassIndex === i;
                s += `<polygon points="${F(b1)} ${F(b2)} ${F(c2)} ${F(c1)}" fill="${fillOf(ptOf(p, i))}" stroke="${sel ? "#ffffff" : "#e2e8f0"}" stroke-width="${sel ? 1.6 : 0.7}" opacity="0.92" onclick="window.jointSim.selectPass(${i})" style="cursor:pointer"><title>P${i + 1} ${ptOf(p, i)}</title></polygon>`;
                if (nPass <= 4) {
                    const fm = f0 + (f1 - f0) / 2, my = A[1] + (B[1] - A[1]) * fm;
                    s += `<text x="${labX}" y="${(my + 2.5).toFixed(1)}" text-anchor="${anchor}" fill="#e2e8f0" font-size="7" font-family="monospace" font-weight="bold">${_layerPrefix(p)}P${i + 1}</text>`;
                }
            });
            if (nPass > 4) {
                s += `<text x="${labX}" y="${((A[1] + B[1]) / 2 + 2.5).toFixed(1)}" text-anchor="${anchor}" fill="#e2e8f0" font-size="7" font-family="monospace" font-weight="bold">P1–P${nPass}</text>`;
            }
            s += `<line x1="${B[0]}" y1="${B[1]}" x2="${C[0]}" y2="${C[1]}" stroke="#f8fafc" stroke-width="1.2" opacity="0.9" />`;
            return s;
        };

        const hdrCL = (carrierTopY + baselineY) / 2;
        // Tek-parça semer konturu — SAĞ yarı (kanat + yaka birleşik)
        const geoBase = { collarT, collarH, padTopY, carrierTopY, collarTopY, tapered, cut, arc: !!arc, Rpx };
        const dR = this.saddleSideD(1, { ...geoBase, padOuter: padOuter, colIn: colIn });
        return `
        <svg viewBox="0 0 ${width} ${height}" class="w-full h-auto select-none">
            <defs>
                <pattern id="sdoPipeH" width="9" height="9" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
                    <line x1="0" y1="0" x2="0" y2="9" stroke="#64748b" stroke-width="1" opacity="0.45" />
                </pattern>
                <pattern id="sdoPadH" width="9" height="9" patternTransform="rotate(-45 0 0)" patternUnits="userSpaceOnUse">
                    <line x1="0" y1="0" x2="0" y2="9" stroke="#38bdf8" stroke-width="1" opacity="0.4" />
                </pattern>
            </defs>
            <g>
                <rect x="12" y="10" width="212" height="22" rx="4" fill="#1e1b4b" stroke="#6366f1" stroke-width="1" />
                <text x="118" y="24" text-anchor="middle" fill="#a5b4fc" font-size="9" font-family="monospace" font-weight="bold">Dış Köşe W3 ½-kesit (Fig I-1.1-2(a))</text>
                <rect x="230" y="10" width="140" height="22" rx="4" fill="#022c22" stroke="#10b981" stroke-width="1" />
                <text x="300" y="24" text-anchor="middle" fill="#34d399" font-size="8.5" font-family="monospace" font-weight="bold">H(th)=${tVal.toFixed(1)} • M(tf)=${tfVal.toFixed(1)}</text>
                <rect x="376" y="10" width="152" height="22" rx="4" fill="#451a03" stroke="#f59e0b" stroke-width="1" />
                <text x="452" y="24" text-anchor="middle" fill="#fbbf24" font-size="8.5" font-family="monospace" font-weight="bold">W3=${W3mm.toFixed(1)} • a=${throat.toFixed(1)}</text>
            </g>
            <text x="${cxT}" y="44" text-anchor="middle" fill="#38bdf8" font-size="8" font-family="monospace">W3 = min(M,H) • min boğaz a = 0.707×W3 — not (a)</text>
            ${odFallback ? `<text x="${cxT}" y="55" text-anchor="middle" fill="#fbbf24" font-size="7.5" font-family="monospace">OD&lt;2B: şematik oranla çizildi — branşman çapını kontrol edin</text>` : ""}
            ${(!arc && rShrunk) ? `<text x="${cxT}" y="${odFallback ? 65 : 55}" text-anchor="middle" fill="#fbbf24" font-size="7.5" font-family="monospace">R ayak boyuna göre küçültüldü (R=${ReffMm.toFixed(1)})</text>` : ""}
            <!-- Header : eksenden sağa -->
            <rect x="${cutX}" y="${carrierTopY}" width="${width - 20 - cutX}" height="${baselineY - carrierTopY}" fill="#1e293b" stroke="#475569" stroke-width="1.5" />
            <rect x="${cutX}" y="${carrierTopY}" width="${width - 20 - cutX}" height="${baselineY - carrierTopY}" fill="url(#sdoPipeH)" />
            <text x="${cxT}" y="${baselineY - 6}" text-anchor="middle" fill="#94a3b8" font-size="9" font-weight="bold">HEADER</text>
            <!-- Semer: tek-parça kontur — SAĞ yarı -->
            <path d="${dR}" fill="#0f172a" stroke="#38bdf8" stroke-width="1.5" stroke-linejoin="round" />
            <path d="${dR}" fill="url(#sdoPadH)" />
            <path d="M ${cutX} ${carrierTopY + 3} Q ${(cutX + padOuter) / 2} ${carrierTopY + 14} ${padOuter} ${carrierTopY + 3}" fill="none" stroke="#38bdf8" stroke-width="1" stroke-dasharray="4 3" opacity="0.7" />
            ${tapered ? `<text x="${padOuter - w3Px - 8}" y="${carrierTopY + 12}" text-anchor="end" fill="#fbbf24" font-size="7" font-family="monospace" font-weight="bold">taper→H (b)</text>` : ""}
            <text x="${(colIn + collarT + padOuter) / 2}" y="${(padTopY + carrierTopY) / 2 + 1}" text-anchor="middle" fill="#38bdf8" font-size="8.5" font-weight="bold">SEMER ETEĞİ</text>
            <text x="${(colIn + collarT + padOuter) / 2}" y="${(padTopY + carrierTopY) / 2 + 13}" text-anchor="middle" fill="#38bdf8" font-size="8" font-family="monospace">M=${tfVal.toFixed(1)}</text>
            <!-- Branşman hayaleti sağ yarı (bağlam) ve üst W3 (ölçülü) -->
            <rect x="${cutX}" y="${ghostTopY}" width="${bOut}" height="${carrierTopY - ghostTopY}" fill="#1e293b" stroke="#475569" stroke-width="1" opacity="0.45" />
            <!-- Stab-on oturma: branşman header üst yüzeyine oturur -->
            <line x1="${cutX}" y1="${carrierTopY}" x2="${colIn}" y2="${carrierTopY}" stroke="#f8fafc" stroke-width="1.4" opacity="0.9" />
            <text x="${cutX + 4}" y="${carrierTopY + 12}" fill="#f8fafc" font-size="7" font-family="monospace">oturma (set-on)</text>
            <polygon points="${colIn},${collarTopY} ${colIn},${collarTopY - w3Px * 0.55} ${colIn + w3Px * 0.55},${collarTopY}" fill="none" stroke="#94a3b8" stroke-width="1.1" stroke-dasharray="3 2" />
            <text x="${colIn + 4}" y="${collarTopY - 8}" fill="#94a3b8" font-size="7.5" font-family="monospace">üst W3 → İç Köşe görünümü</text>
            <!-- Kesim ekseni (nokta-çizgi) + yarım kesit notu -->
            <line x1="${cutX}" y1="${ghostTopY - 8}" x2="${cutX}" y2="${baselineY + 4}" stroke="#ef4444" stroke-width="1.2" stroke-dasharray="8 2 2 2" />
            <text x="${cutX + 6}" y="${carrierTopY + 24}" fill="#f8fafc" font-size="7.5" font-family="monospace">yarım kesit (eksende kesildi)</text>
            <line x1="${cutX}" y1="${hdrCL}" x2="${width - 20}" y2="${hdrCL}" stroke="#ef4444" stroke-width="1" stroke-dasharray="8 2 2 2" opacity="0.8" />
            <!-- ALT W3: aktif pasolu (etek×header) -->
            ${bands([padOuter, carrierTopY], [padOuter, carrierTopY - w3Px], [padOuter + w3Px, carrierTopY], padOuter + w3Px + 5, "start")}
            <text x="${padOuter + w3Px / 2}" y="${carrierTopY + 13}" text-anchor="middle" fill="#ffffff" font-size="8" font-weight="bold">W3</text>
            <ellipse cx="${padOuter + w3Px}" cy="${carrierTopY - 3}" rx="11" ry="6" fill="#f59e0b" stroke="#92400e" stroke-width="1.4" />
            <text x="${padOuter + w3Px}" y="${carrierTopY - 1}" text-anchor="middle" fill="#000" font-size="7" font-weight="bold">TB</text>
            <!-- Havalandırma deliği (dar kanatta yazı gizlenir) -->
            <rect x="${weepX}" y="${padTopY}" width="${weepW}" height="${carrierTopY - padTopY}" fill="#020617" stroke="#f59e0b" stroke-width="1.1" stroke-dasharray="2 2" />
            ${padOuter - colIn - collarT > 60 ? `<text x="${weepX + weepW / 2}" y="${arc ? padTopY - 5 : padTopY - 12}" text-anchor="middle" fill="#fbbf24" font-size="7" font-family="monospace" font-weight="bold">1/4" NPT (c)</text>` : ""}
            <text x="${cxT}" y="${baselineY + 15}" text-anchor="middle" fill="#38bdf8" font-size="8" font-family="monospace">Ayak bacağı W3=${W3mm.toFixed(1)} mm • Table B.3 Fillet: 4NB + 4RB + 4 Makro</text>
            <text x="${cxT}" y="${baselineY + 28}" text-anchor="middle" fill="#64748b" font-size="7.5" font-family="monospace">(a) eşit bacak, min boğaz 0.707×W3 • (b) M&gt;H ise pah • (c) havalık §831.4.1(h)</text>
        </svg>`;
    }

    selectPass(index) {
        this.selectedPassIndex = index;
        if (typeof this.onPassSelected === "function") {
            this.onPassSelected(index);
        }
    }
}

window.JointSimulator2D = JointSimulator2D;

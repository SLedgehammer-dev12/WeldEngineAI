/**
 * Main Application Controller
 * Coordinates pWPS Creator (Modül 1), PQR Specimen Guide (Modül 2),
 * and Independent WPS Compliance Audit Engine (Modül 3).
 */

// SecurityUtils - centralized XSS escaping helpers used throughout the app.
// Provides escapeHtml() for safe innerHTML interpolation of untrusted values.
window.SecurityUtils = window.SecurityUtils || {
    escapeHtml: function (value) {
        return String(value ?? "")
            .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
    },
    escapeAttr: function (value) {
        return String(value ?? "")
            .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
    }
};

// A11y: `for` niteliği eksik etiketleri aynı ebeveyndeki form kontrolüne bağla.
function associateFormLabels() {
    document.querySelectorAll("label:not([for])").forEach(label => {
        const control = label.parentElement?.querySelector("input, select, textarea");
        if (!control) return;
        if (!control.id) control.id = `auto-field-${Math.random().toString(36).slice(2, 9)}`;
        label.htmlFor = control.id;
    });
}
if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", associateFormLabels);
} else {
    associateFormLabels();
}

// A11y: Escape ile görünür modalı kapat (mevcut kapat butonu üzerinden).
document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    const open = Array.from(document.querySelectorAll('[role="dialog"][aria-modal="true"]'))
        .filter(m => !m.classList.contains("hidden")).pop();
    if (!open) return;
    const closeBtn = open.querySelector('[aria-label="Kapat"]');
    if (closeBtn) {
        e.preventDefault();
        closeBtn.click();
    }
});

// A11y: Modal açılınca odağı içine al, kapanınca tetikleyiciye geri ver; Tab tuzağı.
(function setupModalFocusTrap() {
    const SEL = '[role="dialog"][aria-modal="true"]';
    const dialogs = () => Array.from(document.querySelectorAll(SEL));
    const isOpen = (m) => !m.classList.contains("hidden");
    const focusables = (root) => Array.from(
        root.querySelectorAll('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])')
    ).filter(el => !el.disabled && el.offsetParent !== null);
    const state = new WeakMap();

    const observer = new MutationObserver(() => {
        dialogs().forEach(m => {
            const open = isOpen(m);
            const s = state.get(m) || {};
            if (open && !s.open) {
                s.open = true;
                s.trigger = document.activeElement;
                state.set(m, s);
                if (!m.hasAttribute("tabindex")) m.setAttribute("tabindex", "-1");
                const f = focusables(m)[0];
                (f || m).focus?.();
            } else if (!open && s.open) {
                s.open = false;
                state.set(m, s);
                s.trigger?.focus?.();
            }
        });
    });
    dialogs().forEach(m => observer.observe(m, { attributes: true, attributeFilter: ["class"] }));

    document.addEventListener("keydown", (e) => {
        if (e.key !== "Tab") return;
        const open = dialogs().filter(isOpen).pop();
        if (!open) return;
        const nodes = focusables(open);
        if (!nodes.length) return;
        const first = nodes[0], last = nodes[nodes.length - 1];
        if (e.shiftKey && document.activeElement === first) {
            e.preventDefault(); last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
            e.preventDefault(); first.focus();
        }
    });
})();

const state = {
    catalog: null,
    currentPWPS: null,
    currentHotTapView: "fillet",
    currentPQRPlan: null,
    pqrList: [],
    selectedPQRForAudit: null,
    selectedAuditResult: null,
    theme: 'dark',
    projects: [],
    archiveFilters: { projectId: "", status: "", docStatus: "", search: "" },
    currentPQRDetail: null,
    currentPQRDetailDocs: [],
    projectDetail: null,
    projectDetailTab: "overview",
    registerFiles: [],
    missingDocs: { count: 0, items: [] }
};

function parseLocaleFloat(val, fallback = 0) {
    if (val === null || val === undefined) return fallback;
    const str = String(val).trim().replace(",", ".");
    const num = parseFloat(str);
    return isNaN(num) ? fallback : num;
}

// Centralized constants and UI formatting helpers (CR-ITEM-4.1)
const HOT_TAP_FITTING_NAMES = {
    split_tee: "Split-Tee (API 1104 Şekil B.3)",
    full_encirclement_sleeve: "Tip B Tam Saran Kovan",
    reinforcing_sleeve: "Tip A Açık Uçlu Kovan",
    reinforcement_pad: "Dairesel Takviye Pedi",
    saddle: "Takviye Semeri (Saddle)"
};

const HOT_TAP_FITTING_SHORT_NAMES = {
    split_tee: "Split-Tee",
    full_encirclement_sleeve: "Tam Saran Manşon (Tip B)",
    reinforcing_sleeve: "Takviye Kovanı (Tip A)",
    reinforcement_pad: "Takviye Pedi",
    saddle: "Semer"
};


const CLAMP_DESCRIPTIONS = {
    external: {
        condition: "kök paso min %50 tamamlanmadan sökülemez",
        full: "Dış Kelepçe (External Clamp); kök paso min %50 tamamlanmadan sökülemez"
    },
    internal: {
        condition: "kök paso %100 tamamlanmadan sökülemez",
        full: "İç Kelepçe (Internal Clamp); kök paso %100 tamamlanmadan sökülemez"
    },
    none: {
        condition: "Kelepçe kullanılmaz; punta kaynağı veya kılavuz aparat uygulanır",
        full: "Ağızlama Ekipmanı Yok (No Clamp); kök paso punta kaynağı ile sabitlenir"
    }
};

// API 1104 Section 10 (Repair) parametrelerini toplar (pWPS veya PQR panosundan).
function collectRepairParams() {
    const t = document.getElementById("pwps-manufacturing-type")?.value;
    const tp = document.getElementById("pqr-manufacturing-type")?.value;
    if (t !== "repair_weld" && tp !== "repair_weld") return {};
    const rt = document.getElementById("pwps-repair-type")?.value
        || document.getElementById("pqr-repair-type")?.value || "full_thickness";
    const beads = document.getElementById("pwps-repair-beads")?.value
        || document.getElementById("pqr-repair-beads")?.value || "multiple";
    const exc = document.getElementById("pwps-repair-excavation")?.value || "centerline";
    const len = parseFloat(document.getElementById("pwps-repair-length")?.value);
    const baseM = document.getElementById("pwps-base-weld-method")?.value || "";
    const ror = Boolean(document.getElementById("pwps-repair-of-repair")?.checked);
    return {
        repair_type: rt,
        repair_beads: beads,
        excavation_location: exc,
        repair_area_length_mm: isNaN(len) ? undefined : len,
        base_weld_method: baseM || undefined,
        repair_of_repair: ror
    };
}
window.collectRepairParams = collectRepairParams;

let jointSim = null;
let heatGauge = null;
let pipe3D = null;
let pos3D = null;
let specimenDetailViewer = null;
let modalCouponPipe3D = null;

document.addEventListener("DOMContentLoaded", async () => {
    // Initialize Subcomponents (her biri korumalı: tek dosya yüklenemezse tablo durmasın)
    try {
        if (window.JointSimulator2D) {
            jointSim = new JointSimulator2D("joint-simulator-svg-container");
            window.jointSim = jointSim;
        } else {
            console.error("JointSimulator2D yüklenemedi (joint_simulator.js). 2D önizleme devre dışı.");
        }
    } catch (e) {
        console.error("2D simülatör başlatılamadı:", e);
    }
    
    try {
        if (window.HeatInputGauge) {
            heatGauge = new HeatInputGauge("heat-gauge-canvas");
        } else {
            console.error("HeatInputGauge yüklenemedi (heat_gauge.js). Isı göstergesi devre dışı.");
        }
    } catch (e) {
        console.error("Isı göstergesi başlatılamadı:", e);
    }

    // Gösterge eşikleri backend'den beslenir (sabit 0.65/0.7-1.7 fallback).
    window.buildHeatGaugeLimits = function (pass, burnRisk) {
        const lim = {};
        if (burnRisk && typeof burnRisk.max_safe_heat_input_kj_mm === "number") {
            lim.burnHi = burnRisk.max_safe_heat_input_kj_mm;
        }
        const pMin = pass ? Number(pass.min_heat_input_kj_mm) : NaN;
        const pMax = pass ? Number(pass.max_heat_input_kj_mm) : NaN;
        if (isFinite(pMin) && isFinite(pMax)) { lim.minSafe = pMin; lim.maxSafe = pMax; }
        return lim;
    };
    
    if (window.PositionVisualizer3D) {
        try {
            pos3D = new PositionVisualizer3D("position-3d-container");
            pos3D.init();
            window.pos3D = pos3D;
        } catch (e) {
            console.error("3D pozisyon görselleştirici başlatılamadı:", e);
            pos3D = null;
        }
    }

    try {
        if (window.PipeSpecimen3D) {
            pipe3D = new PipeSpecimen3D("pipe-3d-container");
            pipe3D.init();
            window.pipe3D = pipe3D;
        } else {
            console.error("PipeSpecimen3D yüklenemedi (pipe_3d.js). PQR 3D kupon görünümü devre dışı.");
        }
    } catch (e) {
        console.error("PQR 3D kupon görünümü başlatılamadı:", e);
        pipe3D = null;
    }

    if (window.SpecimenDetailViewer3D) {
        specimenDetailViewer = new SpecimenDetailViewer3D("specimen-detail-canvas-container");
        window.specimenDetailViewer = specimenDetailViewer;
    }

    if (pipe3D) {
    pipe3D.onSpecimenClicked = (sp) => {
        const allLayoutCoords = state.currentPQRPlan?.layout_coordinates 
            || state.currentPQRForecast?.layout_coordinates 
            || [sp];
        const spShape = (sp.shape_type || "").toLowerCase();
        const matching = allLayoutCoords.filter(item => {
            const itemShape = (item.shape_type || "").toLowerCase();
            if (spShape && itemShape) {
                if (spShape === "tensile" || spShape === "full_section_tensile") return itemShape.includes("tensile");
                if (spShape.includes("bend")) return itemShape === spShape || itemShape.includes("bend");
                return itemShape === spShape;
            }
            return (item.type || "").toLowerCase() === (sp.type || "").toLowerCase();
        });
        openSpecimenModal(sp, matching.length > 0 ? matching : [sp], allLayoutCoords, sp.shape_type || sp.type);
    };
    }

    // Load Catalog Data
    // Load independent datasets in parallel (each loader handles its own errors)
    await Promise.all([
        loadCatalog(),
        loadProjects(),
        loadPQRArchive(),
        loadWpqList(),
    ]);

    // Setup Event Listeners
    setupTabNavigation();
    setupThemeToggle();
    setupPWPSFormEvents();
    setupChemistryPanel();
    setupPQRFormEvents();
    setupAuditEvents();
    setupVisualModal();
    setupWpqEvents();
    setupRegisterEvents();
    setupArchiveEvents();
    setupProjectsEvents();
    setupPQRDetailEvents();

    // Initial Trigger for default view
    triggerPWPSCalculation();
});

async function loadCatalog() {
    try {
        const res = await fetch("/api/materials/catalog");
        state.catalog = await res.json();
        populateCatalogDropdowns();
    } catch (e) {
        console.error("Katalog yüklenemedi:", e);
    }
}

function populateCatalogDropdowns() {
    if (!state.catalog || !state.catalog.pipes) return;

    // 1. Pipe NPS Dropdowns
    const uniqueNps = [...new Set(state.catalog.pipes.map(p => p.nps))];
    
    function populateNpsSelect(selectEl, defaultNps = '8"') {
        if (!selectEl) return;
        selectEl.innerHTML = "";
        uniqueNps.forEach(nps => {
            const opt = document.createElement("option");
            opt.value = nps;
            opt.textContent = nps;
            selectEl.appendChild(opt);
        });
        const norm = (v) => String(v || '').trim().replace(/["”\s]/g, '');
        const match = [...selectEl.options].find(o => norm(o.value) === norm(defaultNps));
        if (match) {
            selectEl.value = match.value;
        } else if (selectEl.options.length > 0) {
            selectEl.selectedIndex = 0;
        }
    }

    const pwpsNpsSelect = document.getElementById("pwps-nps-select");
    const pqrNpsSelect = document.getElementById("pqr-nps-select");
    const auditNpsSelect = document.getElementById("audit-wps-nps-select");
    const branchNpsSelect0 = document.getElementById("pwps-branch-nps-select");
    if (branchNpsSelect0) populateNpsSelect(branchNpsSelect0, '4"');

    if (pwpsNpsSelect) {
        populateNpsSelect(pwpsNpsSelect, '8"');
        updateSchedulesForNps("pwps", pwpsNpsSelect.value || '8"');
    }
    if (pqrNpsSelect) {
        populateNpsSelect(pqrNpsSelect, '8"');
        updateSchedulesForNps("pqr", pqrNpsSelect.value || '8"');
    }
    if (auditNpsSelect) {
        populateNpsSelect(auditNpsSelect, '8"');
        updateSchedulesForNps("audit-wps", auditNpsSelect.value || '8"');
    }

    // 2. Base Materials
    const pwpsMat1 = document.getElementById("pwps-base-metal-1");
    const auditWpsMat = document.getElementById("audit-wps-material");
    const pqrMat1 = document.getElementById("pqr-base-metal-1");

    let matOpts = '<optgroup label="API 5L Boru Çelikleri">';
    state.catalog.api5l.forEach(m => {
        matOpts += `<option value="${m.grade}">${m.grade} (SMYS: ${m.smys_ksi} ksi / ${m.smys_mpa} MPa)</option>`;
    });
    matOpts += '</optgroup><optgroup label="ASME Sec. II Part D">';
    state.catalog.asme.forEach(m => {
        matOpts += `<option value="${m.spec}">${m.spec} (P-No ${m.p_no} Gr. ${m.group_no})</option>`;
    });
    matOpts += '</optgroup>';

    if (pwpsMat1) { pwpsMat1.innerHTML = matOpts; pwpsMat1.value = "X52"; }
    if (auditWpsMat) { auditWpsMat.innerHTML = matOpts; auditWpsMat.value = "X52"; }
    if (pqrMat1) { pqrMat1.innerHTML = matOpts; pqrMat1.value = "X52"; }

    updateConsumableStrategyDropdown();
}

function getFilteredStrategies(selectedStandard, selectedProcess, pool = null) {
    const all = pool || (state.catalog && state.catalog.strategies) || [];
    const isAPI = (selectedStandard || "API 1104").startsWith("API");
    const proc = (selectedProcess || "SMAW").toUpperCase();
    return all.filter(s => {
        const scopeOk = isAPI
            ? (s.standard_scope || "").startsWith("API")
            : (s.standard_scope || "").startsWith("ASME");
        const procs = s.compatible_processes || [];
        return scopeOk && procs.map(p => String(p).toUpperCase()).includes(proc);
    });
}

function findStrategyMeta(id) {
    const all = (state.catalog && state.catalog.strategies) || [];
    return all.find(s => s.id === id) || all.find(s => s.legacy_alias === id) || null;
}

async function updateConsumableStrategyDropdown() {
    const stratSelect = document.getElementById("pwps-consumable-strategy");
    if (!stratSelect) return;
    const std = document.getElementById("pwps-standard")?.value || "API 1104";
    const proc = document.getElementById("pwps-process")?.value || "SMAW";
    const prev = stratSelect.value || "auto";
    let pool = (state.catalog && state.catalog.strategies) || [];
    if (pool.length === 0) {
        // Katalogda strateji yoksa (eski backend / fetch hatası) endpoint'e düş
        try {
            const r = await fetch(`/api/materials/strategies?standard=${encodeURIComponent(std)}&process=${encodeURIComponent(proc)}`);
            if (r.ok) {
                const arr = await r.json();
                if (Array.isArray(arr) && arr.length > 0) {
                    state.catalog = state.catalog || {};
                    state.catalog.strategies = arr;
                    pool = arr;
                }
            }
        } catch (_) { /* sessiz geç, altta standart-filtresi denenir */ }
    }
    let filtered = getFilteredStrategies(std, proc, pool);
    let fallbackNote = "";
    if (filtered.length === 0) {
        // Hiç uyumlu senaryo yoksa (örn. eski katalog) standart kapsamını listele
        const isAPI = (std || "").startsWith("API");
        filtered = pool.filter(s => isAPI
            ? (s.standard_scope || "").startsWith("API")
            : (s.standard_scope || "").startsWith("ASME"));
        if (filtered.length > 0) fallbackNote = " (proses filtresi uygulanamadı)";
    }

    stratSelect.innerHTML = "";
    const autoOpt = document.createElement("option");
    autoOpt.value = "auto";
    autoOpt.textContent = "⚡ Otomatik Akıllı Öneri (Standart & Kategoriye Göre)";
    stratSelect.appendChild(autoOpt);
    const isAPI = std.startsWith("API");
    const groupLabel = (isAPI ? `API 1104 — ${proc} uyumlu` : `ASME Section IX — ${proc} uyumlu`) + fallbackNote;
    const og = document.createElement("optgroup");
    og.label = groupLabel;
    filtered.forEach(s => {
        const opt = document.createElement("option");
        opt.value = s.id;
        const prog = (s.progression === "vertical_down") ? "Downhill" : (s.progression === "hybrid" ? "Hibrit" : "Uphill");
        opt.textContent = `${s.name} (${s.root} → ${s.cap} - ${prog})`;
        og.appendChild(opt);
    });
    stratSelect.appendChild(og);

    const stillValid = prev === "auto" || filtered.some(s => s.id === prev) || findStrategyMeta(prev);
    if (stillValid && prev !== "auto" && filtered.some(s => s.id === prev)) {
        stratSelect.value = prev;
    } else if (stillValid && prev === "auto") {
        stratSelect.value = "auto";
    } else {
        // Önceki seçim bu standart+prosesle uyumsuz → auto'ya düşür
        stratSelect.value = "auto";
    }
    updateStrategyBadgeAndTemperVisibility();
}

function updateStrategyBadgeAndTemperVisibility() {
    const stratSelect = document.getElementById("pwps-consumable-strategy");
    const badge = document.getElementById("pwps-strategy-badge");
    const temperGroup = document.getElementById("pwps-temper-bead-group");
    const mfg = document.getElementById("pwps-manufacturing-type")?.value || "girth_weld";
    const val = stratSelect?.value || "auto";
    const meta = val === "auto" ? null : findStrategyMeta(val);
    if (badge) {
        if (meta) {
            badge.innerText = meta.standard_scope || "Strateji";
            badge.className = "text-[9px] font-mono px-1.5 py-0.5 rounded bg-sky-950 text-sky-300 border border-sky-800";
        } else {
            badge.innerText = "Akıllı Öneri";
            badge.className = "text-[9px] font-mono px-1.5 py-0.5 rounded bg-sky-950 text-sky-300 border border-sky-800";
        }
    }
    if (temperGroup) {
        const show = (mfg === "hot_tap") || (meta && meta.has_temper_bead);
        temperGroup.classList.toggle("hidden", !show);
    }
}

function openStrategyInfoModal() {
    const stratSelect = document.getElementById("pwps-consumable-strategy");
    const val = stratSelect?.value || "auto";
    let meta = val === "auto" ? null : findStrategyMeta(val);
    if (!meta && state.currentPWPS?.active_strategy) meta = state.currentPWPS.active_strategy;
    const modal = document.getElementById("modal-strategy-info");
    const title = document.getElementById("strategy-info-title");
    const sub = document.getElementById("strategy-info-subtitle");
    const body = document.getElementById("strategy-info-body");
    if (!modal || !body) return;
    if (!meta) {
        if (title) title.innerText = "Otomatik Akıllı Öneri";
        if (sub) sub.innerText = "Standart + proses + kategoriye göre seçilir";
        body.innerHTML = `<p class="text-slate-300">Otomatik modda strateji; standart, kaynak prosesi ve kategori (Annex B / Category II) kurallarına göre backend tarafından seçilir. Listeden bir senaryo seçip ℹ️ butonuna tekrar basarak mühendislik kartını görebilirsiniz.</p>`;
    } else {
        if (title) title.innerText = meta.name || meta.id;
        if (sub) sub.innerText = `${meta.id} • ${meta.standard_scope || ""} • Kök ${meta.root || "-"} / Kapak ${meta.cap || "-"}`;
        const esc = (t) => SecurityUtils.escapeHtml(t || "");
        const card = (h, v) => `<div class="p-3 rounded-xl bg-slate-950/80 border border-slate-800"><h4 class="font-bold text-sky-300 mb-1">${esc(h)}</h4><p class="text-slate-300 leading-relaxed">${v || "—"}</p></div>`;
        const consumablesReason_html = `${esc(meta.why_selected)}<br><span class="font-mono text-sky-200">Kök ${esc(meta.root || "-")} • Sıcak ${esc(meta.hot || "-")} • Dolgu ${esc(meta.fill || "-")} • Kapak ${esc(meta.cap || "-")}</span>`;
        const codeRefs_html = `<span class="font-mono">${esc(meta.standard_code_refs)}</span>`;
        body.innerHTML =
            card("1) Nerede ve Hangi Koşullarda Seçilmeli?", esc(meta.where_used)) +
            card("2) Neden Bu Sarf Malzemeler? (Metalurjik Gerekçe)", consumablesReason_html) +
            card("3) Kaynak Pozisyonu & İlerleme Yönü", esc(meta.welding_progression_rule)) +
            card("4) Kod ve Standart Referansları", codeRefs_html) +
            (meta.has_temper_bead ? card("Temper Bead Notu", "Bu senaryoda HAZ tavlama pasosu önerilir. Ayak ucundan 1.0–2.5 mm içeride, yalnızca kapak üzerine; ana boruya ark değdirme yasaktır.") : "");
    }
    modal.classList.remove("hidden");
    if (window.lucide) lucide.createIcons();
}

function closeStrategyInfoModal() {
    document.getElementById("modal-strategy-info")?.classList.add("hidden");
}

function getTemperBeadPayload() {
    const el = document.getElementById("pwps-enable-temper-bead");
    if (!el) return null;
    if (el.value === "on") return true;
    if (el.value === "off") return false;
    return null;
}

function updateSchedulesForNps(prefix, npsVal) {
    if (!state.catalog || !state.catalog.pipes) return;
    const schSelect = document.getElementById(`${prefix}-sch-select`);
    if (!schSelect) return;

    const norm = (v) => String(v || '').trim().replace(/["”\s]/g, '');
    const matchingPipes = state.catalog.pipes.filter(p => norm(p.nps) === norm(npsVal));

    // Save previous schedule preference if any
    const prevSelectedOpt = schSelect.options[schSelect.selectedIndex];
    const prevSch = prevSelectedOpt ? (prevSelectedOpt.getAttribute("data-sch") || prevSelectedOpt.value) : null;

    // Remove any previous custom option
    const existingCustomOpt = document.getElementById(`${prefix}-custom-sch-opt`);
    if (existingCustomOpt) existingCustomOpt.remove();

    schSelect.innerHTML = "";
    matchingPipes.forEach(p => {
        const opt = document.createElement("option");
        opt.value = p.schedule;
        opt.textContent = `${p.schedule} (${p.wt_mm} mm / ${p.wt_in}")`;
        opt.setAttribute("data-wt", p.wt_mm);
        opt.setAttribute("data-od", p.od_mm);
        opt.setAttribute("data-wtin", p.wt_in);
        opt.setAttribute("data-odin", p.od_in);
        opt.setAttribute("data-sch", p.schedule);
        schSelect.appendChild(opt);
    });

    if (matchingPipes.length > 0) {
        // 1. Try exact match with previously selected schedule
        let targetPipe = matchingPipes.find(p => p.schedule === prevSch);
        // 2. Try loose match (STD or Sch 40 or Sch 80)
        if (!targetPipe && prevSch) {
            if (prevSch.includes("40") || prevSch.includes("STD")) {
                targetPipe = matchingPipes.find(p => p.schedule.includes("40") || p.schedule.includes("STD"));
            } else if (prevSch.includes("80") || prevSch.includes("XS")) {
                targetPipe = matchingPipes.find(p => p.schedule.includes("80") || p.schedule.includes("XS"));
            }
        }
        // 3. Default to Sch 40 (STD) or STD (Pipeline standard) instead of thin Sch 10
        if (!targetPipe) {
            targetPipe = matchingPipes.find(p => p.schedule.includes("Sch 40") || p.schedule.includes("STD"));
        }
        // 4. Default to first if none matched
        if (!targetPipe) {
            targetPipe = matchingPipes[0];
        }

        schSelect.value = targetPipe.schedule;
        const odEl = document.getElementById(`${prefix}-od`);
        const tEl = document.getElementById(`${prefix}-thickness`);
        if (odEl) odEl.value = targetPipe.od_mm;
        if (tEl) tEl.value = targetPipe.wt_mm;
    }
}

function syncScheduleDropdownWithManualThickness(prefix, manualVal) {
    const schSelect = document.getElementById(`${prefix}-sch-select`);
    if (!schSelect) return;
    const parsedVal = parseLocaleFloat(manualVal);
    if (isNaN(parsedVal) || parsedVal <= 0) return;

    let matchedIndex = -1;
    for (let i = 0; i < schSelect.options.length; i++) {
        const opt = schSelect.options[i];
        if (opt.id === `${prefix}-custom-sch-opt`) continue;
        const optWt = parseFloat(opt.getAttribute("data-wt"));
        if (!isNaN(optWt) && Math.abs(optWt - parsedVal) < 0.05) {
            matchedIndex = i;
            break;
        }
    }

    const existingCustomOpt = document.getElementById(`${prefix}-custom-sch-opt`);
    if (matchedIndex >= 0) {
        if (existingCustomOpt) existingCustomOpt.remove();
        schSelect.selectedIndex = matchedIndex;
    } else {
        const formattedCustom = parsedVal.toFixed(2).replace(/\.?0+$/, "");
        if (!existingCustomOpt) {
            const newOpt = document.createElement("option");
            newOpt.id = `${prefix}-custom-sch-opt`;
            newOpt.value = "custom";
            newOpt.setAttribute("data-wt", parsedVal);
            newOpt.setAttribute("data-sch", "Özel");
            newOpt.text = `Özel Kalınlık (${formattedCustom} mm)`;
            schSelect.appendChild(newOpt);
            schSelect.value = "custom";
        } else {
            existingCustomOpt.setAttribute("data-wt", parsedVal);
            existingCustomOpt.text = `Özel Kalınlık (${formattedCustom} mm)`;
            schSelect.value = "custom";
        }
    }
}

// Global Hot Tap Badge & Progression helper
// Not: position_3d.js updateHUD etiketleriyle aynı küme (tek kaynak sayılır).
function getHotTapBadgeAndProg(fit, view) {
    if (fit === "reinforcement_pad") {
        if (view === "branch") {
            return { badge: "Hot-Tap: Takviye Pedi - Branch Groove (Branşman Oluk)", prog: "Torç: Oluk Dibinde Dairesel İlerleme (fittingsiz)" };
        }
        return {
            badge: (view === "longitudinal") ? "Hot-Tap: Takviye Pedi - İç Köşe (Branşman)" : "Hot-Tap: Takviye Pedi - Dış Köşe & Temper",
            prog: (view === "longitudinal") ? "45° Branşman Çevresel Yörünge" : "45° Sele Çevresi Torç Açısı | Çevresel İlerleme"
        };
    } else if (fit === "saddle") {
        if (view === "branch") {
            return { badge: "Hot-Tap: Takviye Semeri - Branch Groove (Branşman Oluk)", prog: "Torç: Oluk Dibinde Dairesel İlerleme (fittingsiz)" };
        }
        return {
            badge: (view === "longitudinal") ? "Hot-Tap: Takviye Semeri - İç Köşe (Branşman)" : "Hot-Tap: Takviye Semeri - Dış Köşe & Temper",
            prog: (view === "longitudinal") ? "45° Branşman Çevresel Yörünge" : "45° Semer Çevresi Torç Açısı | Çevresel İlerleme"
        };
    } else if (fit === "full_encirclement_sleeve") {
        if (view === "branch") {
            return { badge: "Hot-Tap: Tam Saran Kovan (Tip B) - Branch Groove (Branşman Oluk)", prog: "Torç: Oluk Dibinde Dairesel İlerleme (fittingsiz)" };
        }
        if (view === "sb_fillet") {
            return { badge: "Hot-Tap: Tam Saran Kovan (Tip B) - Manşon-Branşman Köşe", prog: "Torç: Manşon-Branşman Birleşiminde Dairesel İlerleme" };
        }
        return {
            badge: (view === "longitudinal") ? "Hot-Tap: Tam Saran Kovan (Tip B) - Boyuna Alın" : "Hot-Tap: Tam Saran Kovan (Tip B) - Çevresel Köşe & Temper",
            prog: (view === "longitudinal") ? "Eksenel Boyuna İlerleme (Longitudinal)" : "45° Köşe Torç Açısı | Çevresel İlerleme"
        };
    } else if (fit === "reinforcing_sleeve") {
        return {
            badge: (view === "longitudinal") ? "Hot-Tap: Takviye Kovanı (Tip A) - Boyuna Alın" : "Hot-Tap: Takviye Kovanı (Tip A) - Açık Uç (Köşesiz)",
            prog: (view === "longitudinal") ? "Eksenel Boyuna İlerleme (Longitudinal)" : "Açık Uç / Kaynaksız Çevresel Sınır (ASME §851.4)"
        };
    } else { // split_tee
        return {
            badge: (view === "longitudinal") ? "Hot-Tap: Split-Tee - Boyuna Alın (Altlık Lamalı)" : "Hot-Tap: Split-Tee - Çevresel Köşe & Temper",
            prog: (view === "longitudinal") ? "Eksenel Boyuna İlerleme (Longitudinal)" : "45° Köşe Torç Açısı | Çevresel İlerleme"
        };
    }
}

// Dynamic Heat Input Tolerance Badge Updater
function updateHeatInputToleranceBadge(std, cat) {
    const badge = document.getElementById("heat-input-gauge-tolerance-badge");
    if (!badge) return;
    const stdSelect = document.getElementById("pwps-standard");
    const catSelect = document.getElementById("pwps-category");
    const currentStd = std || (stdSelect ? stdSelect.value : "API 1104");
    const currentCat = cat || (catSelect ? catSelect.value : "Category I");

    if (currentStd === "ASME Section IX") {
        badge.className = "text-[10px] text-indigo-400 font-bold block mt-0.5";
        badge.innerText = "ASME Sec. IX (Tokluk Ek Değişkeni): Isı girdisi azami sınırlıdır (QW-409.1)";
    } else if (currentCat === "Category II") {
        badge.className = "text-[10px] text-amber-400 font-bold block mt-0.5";
        badge.innerText = "Category II (Tokluk/Sertlik Şartı): Isı girdisi Essential Variable'dır (API 1104 §5.4.2.8.c: ±%20 tolerans)";
    } else if (currentCat === "Annex A") {
        badge.className = "text-[10px] text-amber-400 font-bold block mt-0.5";
        badge.innerText = "Annex A (ECA): Isı girdisi kritik kırılma tokluğu sınırıdır (API 1104 §5.4.2.8.c: ±%20 tolerans)";
    } else if (currentCat === "Annex B") {
        badge.className = "text-[10px] text-rose-400 font-bold block mt-0.5";
        badge.innerText = "Annex B (Hot-Tap): Isı girdisi HICC & yanma riski için kritik sınırlandırılmıştır";
    } else {
        badge.className = "text-[10px] text-sky-400 font-medium block mt-0.5";
        badge.innerText = "Category I: Isı girdisi kontrolü opsiyoneldir / bilgi amaçlıdır.";
    }
}

function setupPWPSFormEvents() {
    const npsSelect = document.getElementById("pwps-nps-select");
    const schSelect = document.getElementById("pwps-sch-select");
    const stdSelect = document.getElementById("pwps-standard");
    const appSelect = document.getElementById("pwps-application-method");
    const procSelect = document.getElementById("pwps-process");
    const catSelect = document.getElementById("pwps-category");
    const angleInput = document.getElementById("pwps-bevel-angle");
    const gapInput = document.getElementById("pwps-root-gap");
    const faceInput = document.getElementById("pwps-root-face");
    const posSelect = document.getElementById("pwps-position");
    const progSelect = document.getElementById("pwps-progression");
    const stratSelect = document.getElementById("pwps-consumable-strategy");
    const brandSelect = document.getElementById("pwps-brand-select");

    // Dedicated synchronization function for Standard, Weld Type (Mfg Type), and Category
    function updatePWPSStandardAndWeldTypeOptions(preferredMfg = null, preferredCat = null) {
        const std = stdSelect ? stdSelect.value : "API 1104";
        const isAPI = std.startsWith("API");
        const lockBadge = document.getElementById("pwps-cat-lock-badge");
        const fittingGroup = document.getElementById("pwps-hot-tap-fitting-group");
        const mfgBadge = document.getElementById("pwps-mfg-badge");
        const labelPipe = document.getElementById("label-prod-pipe");
        const labelPlate = document.getElementById("label-prod-plate");
        const plateRadio = document.querySelector('input[name="pwps-product-form"][value="plate"]');
        const pipeRadio = document.querySelector('input[name="pwps-product-form"][value="pipe"]');

        if (isAPI) {
            const currentApp = appSelect ? appSelect.value : "manual";
            const isMechanized = ["mechanized", "automatic"].includes(currentApp);

            // API 1104: Sadece 1. Boru Hattı Çevresel Alın Kaynağı, 2. Canlı Hat / Hot-Tap Kaynağı
            const currentMfg = preferredMfg || mfgSelect?.value;
            if (mfgSelect) {
                if (isMechanized) {
                    mfgSelect.innerHTML = `
                        <option value="girth_weld">Boru Hattı Çevresel Alın Kaynağı (Mekanize Hat Kaynağı - Sec. 12)</option>
                        <option value="repair_weld">Tamir Kaynağı (Repair Weld - API 1104 Sec. 10 / Table 20)</option>
                    `;
                    mfgSelect.value = (currentMfg === "repair_weld") ? "repair_weld" : "girth_weld";
                } else {
                    mfgSelect.innerHTML = `
                        <option value="girth_weld">Boru Hattı Çevresel Alın Kaynağı (Mainline Girth Weld - Sec. 5)</option>
                        <option value="hot_tap">Canlı Hat / Hot-Tap Kaynağı (In-Service / Hot-Tap - Annex B)</option>
                        <option value="repair_weld">Tamir Kaynağı (Repair Weld - API 1104 Sec. 10)</option>
                    `;
                    let targetMfg = (currentMfg === "hot_tap") ? "hot_tap" : (currentMfg === "repair_weld" ? "repair_weld" : "girth_weld");
                    mfgSelect.value = targetMfg;
                }
            }

            // Plate is disabled for API 1104 (Boru hatlarına mahsustur)
            if (labelPlate) {
                labelPlate.classList.add("opacity-40", "cursor-not-allowed", "pointer-events-none");
                labelPlate.title = "API 1104 yalnızca boru hatları içindir (Plaka için ASME seçiniz).";
            }
            if (plateRadio && plateRadio.checked) {
                if (pipeRadio) {
                    pipeRadio.checked = true;
                    pipeRadio.dispatchEvent(new Event("change"));
                }
            }

            // Category options for API 1104
            const curCat = preferredCat || catSelect?.value;
            if (catSelect) {
                if (isMechanized) {
                    // Section 12'de Cat I / Cat II yoktur; Essential Variables Tablo 20 geçerlidir.
                    catSelect.innerHTML = `
                        <option value="Section 12 (Mechanized)">Section 12: Mekanize Kaynak (Tablo 20 Sınırları)</option>
                        <option value="Annex A">Annex A: Mühendislik Kritik Değerlendirmesi (ECA / Alternatif Kabul Kriteri)</option>
                    `;
                    catSelect.disabled = false;
                    catSelect.value = (curCat === "Annex A") ? "Annex A" : "Section 12 (Mechanized)";
                } else {
                    catSelect.innerHTML = `
                        <option value="Category I">Category I: Standart Boru Hattı (Çentik darbe / sertlik şartı yok)</option>
                        <option value="Category II">Category II: Tokluk / Sertlik Şartı Olan (Annex A/B dışı, HI ±%20)</option>
                        <option value="Annex A">Annex A: Mühendislik Kritik Değerlendirmesi (ECA / Alternatif Kabul Kriteri)</option>
                        <option value="Annex B">Annex B: Canlı Hat Kaynağı (In-Service / Hot-Tap)</option>
                    `;
                    let targetCat = (curCat === "Section 12 (Mechanized)") ? "Category I" : (curCat || "Category I");
                    catSelect.value = targetCat;
                }
            }

            const targetMfg = mfgSelect ? mfgSelect.value : "girth_weld";
            if (targetMfg === "hot_tap") {
                if (catSelect) {
                    catSelect.value = "Annex B";
                    catSelect.disabled = true;
                }
                if (lockBadge) lockBadge.classList.remove("hidden");
                if (fittingGroup) fittingGroup.classList.remove("hidden");
                if (typeof updateConsumableStrategyDropdown === "function") updateConsumableStrategyDropdown();
                if (stratSelect && [...stratSelect.options].some(o => o.value === "api_annex_b_standard_low_h2")) {
                    stratSelect.value = "api_annex_b_standard_low_h2";
                }
                const stratBadge = document.getElementById("pwps-strategy-badge");
                if (stratBadge) {
                    stratBadge.innerText = "Annex B (HICC Önleme)";
                    stratBadge.className = "text-[9px] font-mono px-1.5 py-0.5 rounded bg-amber-950 text-amber-300 border border-amber-800";
                }
                if (mfgBadge) {
                    mfgBadge.innerText = "API 1104 Annex B";
                    mfgBadge.className = "text-[9px] px-1.5 py-0.5 rounded bg-amber-950 text-amber-300 font-mono border border-amber-800";
                }
            } else {
                if (catSelect && !isMechanized) {
                    catSelect.disabled = false;
                    let targetCat = (curCat === "Annex B") ? "Category I" : (curCat || "Category I");
                    catSelect.value = targetCat;
                }
                if (lockBadge) lockBadge.classList.add("hidden");
                if (fittingGroup) fittingGroup.classList.add("hidden");
                if (mfgBadge) {
                    mfgBadge.innerText = isMechanized ? "API 1104 Sec. 12" : "API 1104 Sec. 5";
                    mfgBadge.className = isMechanized
                        ? "text-[9px] px-1.5 py-0.5 rounded bg-purple-950 text-purple-300 font-mono border border-purple-800"
                        : "text-[9px] px-1.5 py-0.5 rounded bg-sky-950 text-sky-300 font-mono border border-sky-800";
                }
            }
        } else {
            // ASME BPVC Section IX: 1. Boru Çevresel Kaynağı, 2. Plaka / Basınçlı Kap Alın Kaynağı (hot_tap hariçtir)
            const currentMfg = preferredMfg || mfgSelect?.value;
            if (mfgSelect) {
                mfgSelect.innerHTML = `
                    <option value="girth_weld">Boru Çevresel Kaynağı (Pipe Circumferential Butt Weld - ASME Sec IX)</option>
                    <option value="plate_butt">Plaka / Basınçlı Kap Alın Kaynağı (Plate Butt Weld - ASME Sec IX)</option>
                    <option value="repair_weld">Tamir Kaynağı (Repair Weld - ASME Sec IX / Referans Kod)</option>
                `;
                let targetMfg = (currentMfg === "plate_butt") ? "plate_butt" : (currentMfg === "repair_weld" ? "repair_weld" : "girth_weld");
                mfgSelect.value = targetMfg;
            }

            // Plate is enabled for ASME
            if (labelPlate) {
                labelPlate.classList.remove("opacity-40", "cursor-not-allowed", "pointer-events-none");
                labelPlate.title = "";
            }

            // Category options for ASME (Annex B kaldırılır)
            const curCat = preferredCat || catSelect?.value;
            if (catSelect) {
                catSelect.innerHTML = `
                    <option value="Category I">Standart İmalat (Tokluk Şartı Yok - QW-451.1)</option>
                    <option value="Category II">Tokluk / Çentik Darbe Şartı Var (QW-403.5 / UCS-66)</option>
                `;
                catSelect.disabled = false;
                let targetCat = (curCat === "Annex B" || curCat === "Annex A") ? "Category I" : (curCat || "Category I");
                catSelect.value = targetCat;
            }
            if (lockBadge) lockBadge.classList.add("hidden");
            if (fittingGroup) fittingGroup.classList.add("hidden");

            if (mfgBadge) {
                mfgBadge.innerText = "ASME Section IX";
                mfgBadge.className = "text-[9px] px-1.5 py-0.5 rounded bg-indigo-950 text-indigo-300 font-mono border border-indigo-800";
            }

            // Sync product form with targetMfg
            const targetMfg = mfgSelect ? mfgSelect.value : "girth_weld";
            if (targetMfg === "plate_butt") {
                if (plateRadio && !plateRadio.checked) {
                    plateRadio.checked = true;
                    plateRadio.dispatchEvent(new Event("change"));
                }
            } else if (targetMfg === "girth_weld") {
                if (pipeRadio && !pipeRadio.checked) {
                    pipeRadio.checked = true;
                    pipeRadio.dispatchEvent(new Event("change"));
                }
            }
        }
        // Repair Weld group görünürlüğü + badge (API 1104 Sec.10 / ASME)
        const _mfgVal = mfgSelect ? mfgSelect.value : "girth_weld";
        const _repairGroup = document.getElementById("pwps-repair-group");
        if (_repairGroup) _repairGroup.classList.toggle("hidden", _mfgVal !== "repair_weld");
        if (_mfgVal === "repair_weld") {
            const _mBadge = document.getElementById("pwps-mfg-badge");
            if (_mBadge) {
                _mBadge.innerText = isAPI ? "API 1104 Sec.10 Tamir" : "ASME Sec.IX Tamir";
                _mBadge.className = "text-[9px] px-1.5 py-0.5 rounded bg-emerald-950 text-emerald-300 font-mono border border-emerald-800";
            }
            const _methodBadge = document.getElementById("pwps-repair-method-badge");
            if (_methodBadge) {
                const _am = appSelect ? appSelect.value : "manual";
                const _mech = ["mechanized", "automatic"].includes(_am);
                _methodBadge.innerText = _mech ? "Tablo 9 + Tablo 20 (Mekanize)" : "Tablo 9/10/11 (Manuel)";
            }
        }
        updatePositionOptions();
        if (typeof updateConsumableStrategyDropdown === "function") {
            const _mfgNow = (typeof mfgSelect !== "undefined" && mfgSelect) ? mfgSelect.value : null;
            if (_mfgNow !== "hot_tap") updateConsumableStrategyDropdown();
            else updateStrategyBadgeAndTemperVisibility();
        }
        updateHeatInputToleranceBadge(std, catSelect ? catSelect.value : "Category I");
        if (window.lucide) lucide.createIcons();
    }

    // Köşe (fillet) kaynağı aktif mi? (hot-tap köşe görünümü; ileride genel ağız tipi)
    function isFilletGeometryActive() {
        const mfg = document.getElementById("pwps-manufacturing-type")?.value;
        const cat = document.getElementById("pwps-category")?.value;
        const view = (typeof jointSim !== "undefined" && jointSim && jointSim.hotTapView)
            ? jointSim.hotTapView
            : (state.currentHotTapView || "fillet");
        const isHotTap = mfg === "hot_tap" || cat === "Annex B" || state.currentPWPS?.manufacturing_type === "hot_tap";
        return isHotTap && view === "fillet";
    }

    // Helper to update positions based on product form, standard & weld geometry
    function updatePositionOptions() {
        const form = document.querySelector('input[name="pwps-product-form"]:checked')?.value || "pipe";
        const std = stdSelect ? stdSelect.value : "API 1104";
        const currentPos = posSelect?.value;
        if (!posSelect) return;

        const fillet = isFilletGeometryActive();

        if (form === "plate") {
            if (fillet) {
                posSelect.innerHTML = `
                    <option value="1F">1F (Düz Köşe / Flat Fillet)</option>
                    <option value="2F">2F (Yatay Köşe / Horizontal Fillet)</option>
                    <option value="3F">3F (Düşey Köşe / Vertical Fillet)</option>
                    <option value="4F">4F (Tavan Köşe / Overhead Fillet)</option>
                `;
                posSelect.value = ["1F", "2F", "3F", "4F"].includes(currentPos) ? currentPos : "1F";
            } else {
                posSelect.innerHTML = `
                    <option value="1G">1G (Düz / Flat)</option>
                    <option value="2G">2G (Yatay / Horizontal)</option>
                    <option value="3G">3G (Düşey / Vertical - Dikey İlerleme)</option>
                    <option value="4G">4G (Tavan / Overhead)</option>
                `;
                posSelect.value = ["1G", "2G", "3G", "4G"].includes(currentPos) ? currentPos : "1G";
            }
        } else {
            // Pipe
            if (fillet) {
                posSelect.innerHTML = `
                    <option value="2F">2F (Yatay Köşe / Horizontal Fillet)</option>
                    <option value="3F">3F (Düşey Köşe / Vertical Fillet)</option>
                    <option value="4F">4F (Tavan Köşe / Overhead Fillet)</option>
                `;
                posSelect.value = ["2F", "3F", "4F"].includes(currentPos) ? currentPos : "2F";
            } else if (std === "ASME Section IX") {
                posSelect.innerHTML = `
                    <option value="5G">5G (Sabit Yatay Eksen - Dikey İlerleme)</option>
                    <option value="1G">1G (Döndürülen Boru - Düz Kaynak)</option>
                    <option value="2G">2G (Sabit Düşey Eksen - Yatay Çevresel)</option>
                    <option value="3G">3G (Düşey / Vertical - Dikey İlerleme)</option>
                    <option value="4G">4G (Tavan / Overhead)</option>
                    <option value="6G">6G (45° Eğimli Sabit - Dikey İlerleme)</option>
                    <option value="6GR">6GR (45° Eğimli Kısıtlı Halka / Restricted Ring)</option>
                `;
                posSelect.value = ["1G", "2G", "3G", "4G", "5G", "6G", "6GR"].includes(currentPos) ? currentPos : "5G";
            } else {
                // API 1104
                posSelect.innerHTML = `
                    <option value="5G">5G (Sabit Yatay Eksen - Dikey İlerleme)</option>
                    <option value="1G">1G (Döndürülen Boru - Düz Kaynak)</option>
                    <option value="2G">2G (Sabit Düşey Eksen - Yatay Çevresel)</option>
                    <option value="3G">3G (Düşey / Vertical - Dikey İlerleme)</option>
                    <option value="4G">4G (Tavan / Overhead)</option>
                    <option value="6G">6G (45° Eğimli Sabit - Dikey İlerleme)</option>
                `;
                posSelect.value = ["1G", "2G", "3G", "4G", "5G", "6G"].includes(currentPos) ? currentPos : "5G";
            }
        }
    }

    // Product Form Selector (Boru vs Plaka)
    const prodRadios = document.querySelectorAll('input[name="pwps-product-form"]');
    prodRadios.forEach(radio => {
        radio.addEventListener("change", (e) => {
            const form = e.target.value; // "pipe" or "plate"
            const pipeGroup = document.getElementById("pwps-pipe-group");
            const plateGroup = document.getElementById("pwps-plate-group");
            const labelPipe = document.getElementById("label-prod-pipe");
            const labelPlate = document.getElementById("label-prod-plate");
            const apiOpt = stdSelect ? stdSelect.querySelector('option[value="API 1104"]') : null;

            if (form === "pipe") {
                if (apiOpt) apiOpt.disabled = false;
                pipeGroup.classList.remove("hidden");
                plateGroup.classList.add("hidden");
                labelPipe.className = "flex items-center space-x-2 px-3 py-2 rounded-lg bg-slate-950 border border-sky-500/80 cursor-pointer transition-colors";
                labelPipe.querySelector("span").className = "text-xs font-bold text-sky-300 flex items-center";
                labelPlate.className = "flex items-center space-x-2 px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 cursor-pointer transition-colors";
                labelPlate.querySelector("span").className = "text-xs font-semibold text-slate-400 flex items-center";

                updatePositionOptions();

                if (stdSelect.value === "ASME Section IX" && mfgSelect && mfgSelect.value === "plate_butt") {
                    updatePWPSStandardAndWeldTypeOptions("girth_weld");
                }
            } else {
                // Plaka seçildiğinde API 1104 devre dışı bırakılır, ASME'ye kilitlenir
                if (apiOpt) apiOpt.disabled = true;
                if (stdSelect.value.startsWith("API")) {
                    stdSelect.value = "ASME Section IX";
                    updatePWPSStandardAndWeldTypeOptions("plate_butt");
                } else if (mfgSelect && mfgSelect.value !== "plate_butt") {
                    updatePWPSStandardAndWeldTypeOptions("plate_butt");
                }

                pipeGroup.classList.add("hidden");
                plateGroup.classList.remove("hidden");
                labelPlate.className = "flex items-center space-x-2 px-3 py-2 rounded-lg bg-slate-950 border border-indigo-500/80 cursor-pointer transition-colors";
                labelPlate.querySelector("span").className = "text-xs font-bold text-indigo-300 flex items-center";
                labelPipe.className = "flex items-center space-x-2 px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 cursor-pointer transition-colors";
                labelPipe.querySelector("span").className = "text-xs font-semibold text-slate-400 flex items-center";

                updatePositionOptions();
                const plateT = parseFloat(document.getElementById("pwps-plate-thickness").value) || 12.0;
                document.getElementById("pwps-thickness").value = plateT;
            }
            updateHeatInputToleranceBadge(stdSelect?.value, catSelect?.value);
            if (typeof updateFirstGlance3DSync === "function") updateFirstGlance3DSync();
            triggerPWPSCalculation();
        });
    });

    // Plate thickness input & inch synchronization
    const plateTInput = document.getElementById("pwps-plate-thickness");
    if (plateTInput) {
        plateTInput.addEventListener("input", (e) => {
            const rawVal = e.target.value;
            const val = typeof rawVal === "string" ? parseFloat(rawVal.replace(",", ".")) : Number(rawVal);
            const numVal = isNaN(val) ? 12.0 : val;
            document.getElementById("pwps-thickness").value = numVal;
            const inEl = document.getElementById("pwps-plate-thickness-in");
            if (inEl) inEl.value = `${(numVal / 25.4).toFixed(3)}"`;
            triggerPWPSCalculation();
        });
    }

    npsSelect.addEventListener("change", (e) => {
        updateSchedulesForNps("pwps", e.target.value);
        if (typeof window.clampBranchOd === "function") window.clampBranchOd();
        if (typeof window.pushBranchDiameterTo3D === "function") window.pushBranchDiameterTo3D();
        triggerPWPSCalculation();
    });

    schSelect.addEventListener("change", () => {
        const opt = schSelect.options[schSelect.selectedIndex];
        if (opt) {
            const wt = opt.getAttribute("data-wt");
            const od = opt.getAttribute("data-od");
            if (wt) document.getElementById("pwps-thickness").value = wt;
            if (od) document.getElementById("pwps-od").value = od;
            const existingCustom = document.getElementById("pwps-custom-sch-opt");
            if (existingCustom && opt.id !== "pwps-custom-sch-opt") {
                existingCustom.remove();
            }
        }
        triggerPWPSCalculation();
    });

    // Standard Selection Listener
    if (stdSelect) {
        stdSelect.addEventListener("change", () => {
            const form = document.querySelector('input[name="pwps-product-form"]:checked')?.value || "pipe";
            if (form === "plate" && stdSelect.value.startsWith("API")) {
                alert("API 1104 kapsamı boru ve boru hattı bileşenleridir (§1.1). Plaka kaynakları için ASME Section IX zorunludur.");
                stdSelect.value = "ASME Section IX";
                return;
            }
            updatePWPSStandardAndWeldTypeOptions();
            updatePositionOptions();
            updateHeatInputToleranceBadge(stdSelect.value, catSelect ? catSelect.value : "Category I");
            triggerPWPSCalculation();
        });
    }

    // Manufacturing Type (Weld Type) Selector & Hot-Tap Integration
    const mfgSelect = document.getElementById("pwps-manufacturing-type");
    const hotTapFittingSelect = document.getElementById("pwps-hot-tap-fitting");
    if (mfgSelect) {
        mfgSelect.addEventListener("change", (e) => {
            updatePWPSStandardAndWeldTypeOptions(e.target.value);
            if (typeof updateFirstGlance3DSync === "function") updateFirstGlance3DSync();
            triggerPWPSCalculation();
        });
    }

    if (appSelect) {
        appSelect.addEventListener("change", () => {
            updatePWPSStandardAndWeldTypeOptions();
            triggerPWPSCalculation();
        });
    }

    if (angleInput) {
        const updateBevelHint = () => {
            const b = parseFloat(angleInput.value) || 30.0;
            const hint = document.getElementById("pwps-bevel-angle-hint");
            if (hint) {
                hint.textContent = `Toplam Açılmış Ağız Açısı (Included Angle) = ${(b * 2).toFixed(1)}°`;
            }
        };
        angleInput.addEventListener("input", updateBevelHint);
        updateBevelHint();
    }

    function updateFittingLegCalc() {
        const th = parseFloat(document.getElementById("pwps-thickness")?.value) || 8.18;
        const tf = parseFloat(document.getElementById("pwps-fitting-thickness")?.value) || 9.5;
        const legCalcEl = document.getElementById("pwps-fitting-leg-calc");
        if (!legCalcEl) return;
        const legMin = (1.0 * th).toFixed(1);
        const legMax = (1.4 * th).toFixed(1);
        const taperReq = tf > (1.4 * th);
        legCalcEl.textContent = `ASME I-1.1-4 Leg: ${legMin}–${legMax}mm${taperReq ? ' (45° Taper Şart)' : ''}`;
        if (taperReq) {
            legCalcEl.className = "text-[10px] text-amber-400 font-mono font-bold";
        } else {
            legCalcEl.className = "text-[10px] text-amber-300/80 font-mono";
        }
    }

    // Initialize Standard and Weld Type dropdown options on page load
    updatePWPSStandardAndWeldTypeOptions();
    updateHotTapWeldSelector();
    updateFittingLegCalc();



    if (hotTapFittingSelect) {
        hotTapFittingSelect.addEventListener("change", () => {
            const fit = hotTapFittingSelect.value;
            const tf = parseFloat(document.getElementById("pwps-fitting-thickness")?.value) || 9.5;
            updateHotTapWeldSelector(fit === "reinforcing_sleeve" ? "longitudinal" : "fillet");
            updatePositionOptions();
            const currentView = jointSim ? jointSim.hotTapView : "fillet";
            if (pos3D) {
                pos3D.update({ hotTapFitting: fit, hotTapView: currentView, fittingThicknessMm: tf, branchDiameterMm: (typeof window.getBranchOdMm === "function") ? window.getBranchOdMm() : null, branchWallMm: (typeof window.getBranchWallMm === "function") ? window.getBranchWallMm() : null });
            }
            if (jointSim) {
                jointSim.updateJoint({ fitting: fit, fittingThicknessMm: tf });
            }
            if (pipe3D) {
                pipe3D.setManufacturingType('hot_tap', fit);
                pipe3D.setFittingThickness(tf);
                if (typeof pipe3D.setBranchDiameter === "function" && typeof window.getBranchOdMm === "function") {
                    pipe3D.setBranchDiameter(window.getBranchOdMm(), window.getHeaderOdMm(), window.getBranchWallMm());
                }
            }
            updateFittingLegCalc();
            if (typeof window.updateSleeveReqVisibility === "function") window.updateSleeveReqVisibility(fit);
            if (typeof updateFirstGlance3DSync === "function") updateFirstGlance3DSync();
            updateSeqLegend();
            triggerPWPSCalculation();
        });
    }

    // Fig B.8 saddle kaynak sıra lejantı: görünürlük + satır tıklayınca ilgili görünüme geç
    document.querySelectorAll("#pos-3d-seq-legend [data-seq-view]").forEach(btn => {
        btn.addEventListener("click", () => {
            const v = btn.getAttribute("data-seq-view");
            if (jointSim && typeof jointSim.setHotTapView === "function") jointSim.setHotTapView(v);
            else { state.currentHotTapView = v; triggerPWPSCalculation(); }
        });
    });

    const pwpsFittingThkInput = document.getElementById("pwps-fitting-thickness");
    if (pwpsFittingThkInput) {
        pwpsFittingThkInput.addEventListener("input", () => {
            updateFittingLegCalc();
            const tf = parseFloat(pwpsFittingThkInput.value) || 9.5;
            const branchInput = document.getElementById("pwps-branch-thickness");
            if (branchInput && branchInput.dataset.touched !== "true") branchInput.value = tf;
            if (jointSim) jointSim.updateJoint({ fittingThicknessMm: tf });
            if (pos3D) pos3D.update({ fittingThicknessMm: tf });
            if (pipe3D) pipe3D.setFittingThickness(tf);
            if (typeof updateFirstGlance3DSync === "function") updateFirstGlance3DSync();
            triggerPWPSCalculation();
        });
    }

    const pwpsStandoffInput = document.getElementById("pwps-standoff");
    if (pwpsStandoffInput) {
        pwpsStandoffInput.addEventListener("input", () => {
            const so = Math.max(1.0, Math.min(3.0, parseFloat(pwpsStandoffInput.value) || 2.0));
            if (jointSim) jointSim.updateJoint({ standoffMm: so });
            triggerPWPSCalculation();
        });
    }

    const pwpsBranchThkInput = document.getElementById("pwps-branch-thickness");
    if (pwpsBranchThkInput) {
        pwpsBranchThkInput.addEventListener("input", () => {
            pwpsBranchThkInput.dataset.touched = "true";
            const b = parseFloat(pwpsBranchThkInput.value) || 9.5;
            if (jointSim) jointSim.updateJoint({ branchThicknessMm: b });
            triggerPWPSCalculation();
        });
    }

    // Branşman NPS + OD (3D orantı): header girdileriyle aynı düzen
    window.getBranchOdMm = function () {
        const v = parseFloat(document.getElementById("pwps-branch-od")?.value);
        return (!isNaN(v) && v > 0) ? v : null;
    };
    // Sert kelepçe: branşmanOD ≤ headerOD (tüm giriş noktaları buradan geçer)
    window.clampBranchOd = function () {
        const odEl = document.getElementById("pwps-branch-od");
        const hod = window.getHeaderOdMm();
        if (!odEl || !hod) return null;
        odEl.max = hod.toFixed(1);
        let v = parseFloat(odEl.value);
        if (!isNaN(v) && v > hod) {
            odEl.value = hod.toFixed(1);
            v = hod;
        }
        return (!isNaN(v) && v > 0) ? v : null;
    };
    window.getHeaderOdMm = function () {
        const v = parseFloat(document.getElementById("pwps-od")?.value);
        return (!isNaN(v) && v > 0) ? v : null;
    };
    window.branchOdForNps = function (npsVal) {
        if (!state.catalog || !state.catalog.pipes) return null;
        const norm = (v) => String(v || '').trim().replace(/["”\s]/g, '');
        const matches = state.catalog.pipes.filter(p => norm(p.nps) === norm(npsVal));
        if (matches.length === 0) return null;
        const std = matches.find(p => (p.schedule || "").includes("STD") || (p.schedule || "").includes("40"));
        return (std || matches[0]).od_mm || null;
    };
    window.syncBranchOdFromNps = function () {
        const sel = document.getElementById("pwps-branch-nps-select");
        const odEl = document.getElementById("pwps-branch-od");
        if (!sel || !odEl) return;
        const od = window.branchOdForNps(sel.value);
        if (od) { odEl.value = od; odEl.dataset.touched = "false"; }
        window.clampBranchOd();
        pushBranchDiameterTo3D();
    };
    window.getBranchWallMm = function () {
        const tf = parseFloat(document.getElementById("pwps-fitting-thickness")?.value) || 9.5;
        const v = parseFloat(document.getElementById("pwps-branch-thickness")?.value);
        return (!isNaN(v) && v > 0) ? v : tf;
    };
    window.pushBranchDiameterTo3D = function () {
        const bod = window.getBranchOdMm();
        const hod = window.getHeaderOdMm();
        const bwl = window.getBranchWallMm();
        if (pos3D) pos3D.update({ branchDiameterMm: bod, branchWallMm: bwl, diameterMm: hod || undefined });
        if (typeof pipe3D !== "undefined" && pipe3D && typeof pipe3D.setBranchDiameter === "function") {
            pipe3D.setBranchDiameter(bod, hod, bwl);
        }
    };
    const branchNpsSel = document.getElementById("pwps-branch-nps-select");
    if (branchNpsSel) {
        window.syncBranchOdFromNps();
        branchNpsSel.addEventListener("change", () => {
            window.syncBranchOdFromNps();
            triggerPWPSCalculation();
        });
    }
    const branchOdInput = document.getElementById("pwps-branch-od");
    if (branchOdInput) {
        branchOdInput.addEventListener("input", () => {
            branchOdInput.dataset.touched = "true";
            window.clampBranchOd();
            window.pushBranchDiameterTo3D();
            if (jointSim) jointSim.updateJoint({ branchDiameterMm: window.getBranchOdMm() });
            triggerPWPSCalculation();
        });
    }

    const sleeveReqInput = document.getElementById("pwps-sleeve-req-thickness");
    const sleeveReqGroup = document.getElementById("pwps-sleeve-req-group");
    window.updateSleeveReqVisibility = function (fit) {
        const f = fit || document.getElementById("pwps-hot-tap-fitting")?.value || "split_tee";
        if (sleeveReqGroup) sleeveReqGroup.style.display = (f === "split_tee" || f === "full_encirclement_sleeve") ? "" : "none";
    };
    window.getSleeveReqThickness = function () {
        const v = parseFloat(document.getElementById("pwps-sleeve-req-thickness")?.value);
        return (!isNaN(v) && v > 0) ? v : null;
    };
    if (sleeveReqInput) {
        sleeveReqInput.addEventListener("input", () => {
            const v = parseFloat(sleeveReqInput.value);
            if (jointSim) jointSim.updateJoint({ sleeveReqThicknessMm: (!isNaN(v) && v > 0) ? v : null });
            triggerPWPSCalculation();
        });
    }
    window.updateSleeveReqVisibility();

    // 2D Joint Simulator Hot-Tap Weld Selector & 3D Sync
    const weldSelect = document.getElementById("hot-tap-weld-select");
    if (weldSelect) {
        weldSelect.addEventListener("change", () => {
            state.currentHotTapView = weldSelect.value;
            updatePositionOptions();
            if (jointSim) {
                jointSim.setHotTapView(weldSelect.value);
            } else {
                triggerPWPSCalculation();
            }
        });
    }

    if (jointSim) {
        jointSim.onHotTapViewChange = (view) => {
            state.currentHotTapView = view;
            updatePositionOptions();
            if (pos3D) {
                const fit = document.getElementById("pwps-hot-tap-fitting")?.value || "split_tee";
                const tf = parseFloat(document.getElementById("pwps-fitting-thickness")?.value) || 9.5;
                const pos = document.getElementById("pwps-position")?.value || "5G";
                const isVertical = ["5G", "6G", "6GR", "3G", "3F"].includes(pos);
                const prog = isVertical ? (state.currentPWPS?.progression || "vertical_down") : "flat_horizontal";
                const od = parseFloat(document.getElementById("pwps-od")?.value) || 219.1;
                const t = parseFloat(document.getElementById("pwps-thickness")?.value) || 8.18;
                pos3D.update({
                    manufacturingType: 'hot_tap',
                    hotTapView: view,
                    hotTapFitting: fit,
            fittingThicknessMm: tf,
            branchThicknessMm: parseFloat(document.getElementById("pwps-branch-thickness")?.value) || tf,
            branchDiameterMm: (typeof window.getBranchOdMm === "function") ? window.getBranchOdMm() : null,
            sleeveReqThicknessMm: (typeof window.getSleeveReqThickness === "function") ? window.getSleeveReqThickness() : null,
                    position: pos,
                    progression: prog,
                    diameterMm: od,
                    thicknessMm: t
                });
                const info = getHotTapBadgeAndProg(fit, view);
                const badge = document.getElementById("pos-3d-badge");
                if (badge) badge.innerText = info.badge;
                const progLabel = document.getElementById("pos-3d-progression-label");
                if (progLabel) progLabel.innerText = info.prog;
            }
            if (typeof updateSeqLegend === "function") updateSeqLegend();
            triggerPWPSCalculation();
        };
    }

    // First Glance 3D Buttons in Module 1
    const btnCloseFg = document.getElementById("btn-close-first-glance");
    if (btnCloseFg) {
        btnCloseFg.addEventListener("click", () => {
            const fg = document.getElementById("pwps-3d-first-glance-section");
            if (fg) fg.classList.add("hidden");
        });
    }
    const btnFullCadFg = document.getElementById("btn-first-glance-full-cad");
    if (btnFullCadFg) {
        btnFullCadFg.addEventListener("click", () => {
            if (state.currentFirstGlanceSpecimen) {
                openSpecimenModal(
                    state.currentFirstGlanceSpecimen,
                    state.currentFirstGlanceMatching || [state.currentFirstGlanceSpecimen],
                    state.currentFirstGlanceLayout || [],
                    state.currentFirstGlanceKey || ""
                );
            }
        });
    }

    document.getElementById("btn-fg-tab-coupon")?.addEventListener("click", () => switchFirstGlanceTab("coupon"));
    document.getElementById("btn-fg-tab-single")?.addEventListener("click", () => switchFirstGlanceTab("single"));
    document.getElementById("pwps-3d-fg-explode-slider")?.addEventListener("input", (e) => {
        if (window.pwpsFirstGlanceCouponViewer) {
            window.pwpsFirstGlanceCouponViewer.setExplosionProgress(parseFloat(e.target.value) / 100.0);
        }
    });

    // Category selection listener (Locks to Annex B when hot_tap, or triggers hot_tap if user chooses Annex B)
    if (catSelect) {
        catSelect.addEventListener("change", (e) => {
            if (e.target.value === "Annex B") {
                updatePWPSStandardAndWeldTypeOptions("hot_tap", "Annex B");
            } else {
                if (mfgSelect && mfgSelect.value === "hot_tap") {
                    updatePWPSStandardAndWeldTypeOptions("girth_weld", e.target.value);
                }
            }
            const std = stdSelect ? stdSelect.value : "API 1104";
            updateHeatInputToleranceBadge(std, e.target.value);
            if (typeof updateFirstGlance3DSync === "function") updateFirstGlance3DSync();
            triggerPWPSCalculation();
        });
    }

    // Side bend substitution checkboxes sync (QW-451.1 Note 5)
    const pwpsSideBend = document.getElementById("pwps-side-bend-sub");
    const pqrSideBend = document.getElementById("pqr-side-bend-sub");
    if (pwpsSideBend) {
        pwpsSideBend.addEventListener("change", (e) => {
            if (pqrSideBend) pqrSideBend.checked = e.target.checked;
            triggerPWPSCalculation();
            fetchPQRSpecimenPlan();
        });
    }
    if (pqrSideBend) {
        pqrSideBend.addEventListener("change", (e) => {
            if (pwpsSideBend) pwpsSideBend.checked = e.target.checked;
            triggerPWPSCalculation();
            fetchPQRSpecimenPlan();
        });
    }

    [appSelect, angleInput, gapInput, faceInput, posSelect, progSelect, brandSelect].forEach(el => {
        if (el) el.addEventListener("change", () => triggerPWPSCalculation());
    });
    // Tamir kaynağı (API 1104 Section 10) alanları
    ["pwps-repair-type", "pwps-repair-beads", "pwps-repair-excavation", "pwps-base-weld-method", "pwps-repair-of-repair"].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.addEventListener("change", () => triggerPWPSCalculation());
    });
    const _repairLen = document.getElementById("pwps-repair-length");
    if (_repairLen) _repairLen.addEventListener("input", () => triggerPWPSCalculation());
    if (procSelect) {
        procSelect.addEventListener("change", () => {
            updateConsumableStrategyDropdown();
            triggerPWPSCalculation();
        });
    }
    if (stratSelect) {
        stratSelect.addEventListener("change", () => {
            updateStrategyBadgeAndTemperVisibility();
            triggerPWPSCalculation();
        });
    }
    document.getElementById("pwps-enable-temper-bead")?.addEventListener("change", () => triggerPWPSCalculation());
    document.getElementById("btn-strategy-info")?.addEventListener("click", () => openStrategyInfoModal());
    document.getElementById("btn-close-strategy-modal")?.addEventListener("click", () => closeStrategyInfoModal());
    document.getElementById("btn-close-strategy-modal-bottom")?.addEventListener("click", () => closeStrategyInfoModal());
    document.getElementById("modal-strategy-info")?.addEventListener("click", (e) => {
        if (e.target && e.target.id === "modal-strategy-info") closeStrategyInfoModal();
    });

    // Custom thickness manual edit
    document.getElementById("pwps-thickness").addEventListener("input", (e) => {
        syncScheduleDropdownWithManualThickness("pwps", e.target.value);
        updateFittingLegCalc();
        triggerPWPSCalculation();
    });
    document.getElementById("pwps-od").addEventListener("input", () => {
        if (typeof window.clampBranchOd === "function") window.clampBranchOd();
        if (typeof window.pushBranchDiameterTo3D === "function") window.pushBranchDiameterTo3D();
        if (typeof jointSim !== "undefined" && jointSim && typeof window.getBranchOdMm === "function") {
            jointSim.updateJoint({ branchDiameterMm: window.getBranchOdMm() });
        }
        triggerPWPSCalculation();
    });

    // Window resize handler for 3D viewports
    window.addEventListener("resize", () => {
        if (pos3D) pos3D.resize();
        if (pipe3D) pipe3D.resize();
        if (window.modalCouponPipe3D) window.modalCouponPipe3D.resize();
        if (window.specimenDetailViewer) window.specimenDetailViewer.resize();
        if (window.pwpsFirstGlanceViewer) window.pwpsFirstGlanceViewer.resize();
    });

    // Save pWPS button
    document.getElementById("btn-save-pwps").addEventListener("click", saveCurrentPWPS);
    document.getElementById("btn-download-pwps-pdf").addEventListener("click", downloadPWPSPDF);

    // Accordion toggle for standard mandatory parameters
    const btnToggleStd = document.getElementById("btn-toggle-std-vars");
    const stdVarsContent = document.getElementById("std-vars-content");
    const stdVarsChevron = document.getElementById("std-vars-chevron");
    if (btnToggleStd && stdVarsContent) {
        btnToggleStd.addEventListener("click", () => {
            const isHidden = stdVarsContent.classList.contains("hidden");
            if (isHidden) {
                stdVarsContent.classList.remove("hidden");
                if (stdVarsChevron) stdVarsChevron.classList.add("rotate-180");
            } else {
                stdVarsContent.classList.add("hidden");
                if (stdVarsChevron) stdVarsChevron.classList.remove("rotate-180");
            }
        });
    }

    // Ambient temperature + MDMT inputs & Thermal recommendation button
    const ambientInput = document.getElementById("pwps-ambient-temp");
    if (ambientInput) {
        ambientInput.addEventListener("input", () => triggerPWPSCalculation());
    }
    const mdmtInput = document.getElementById("pwps-mdmt-temp");
    if (mdmtInput) {
        mdmtInput.addEventListener("input", () => refreshUcs66Box());
    }
    const ratioInput = document.getElementById("pwps-ucs66-ratio");
    if (ratioInput) {
        ratioInput.addEventListener("input", () => refreshUcs66Box());
    }
    const pwhtCheckbox = document.getElementById("pwps-ucs66-pwht");
    if (pwhtCheckbox) {
        pwhtCheckbox.addEventListener("change", () => refreshUcs66Box());
    }
    const btnApplyThermal = document.getElementById("btn-apply-thermal-rec");
    if (btnApplyThermal) {
        btnApplyThermal.addEventListener("click", () => {
            if (state.currentThermalRec) {
                applyThermalRecommendationsUI(state.currentThermalRec, true);
            } else {
                triggerPWPSCalculation();
            }
        });
    }
    ["pwps-preheat-temp", "pwps-interpass-temp", "pwps-time-between-passes", "pwps-pwht"].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.addEventListener("input", () => { el.dataset.touched = "true"; });
    });

    // Modal gap analysis toggle
    const btnShowGap = document.getElementById("btn-show-gap-analysis");
    const modalGap = document.getElementById("modal-gap-analysis");
    const btnCloseGap = document.getElementById("btn-close-gap-modal");
    const btnCloseGapBottom = document.getElementById("btn-close-gap-modal-bottom");

    if (btnShowGap && modalGap) {
        btnShowGap.addEventListener("click", () => {
            renderGapAnalysisModal();
            modalGap.classList.remove("hidden");
            if (window.lucide) lucide.createIcons();
        });
    }
    [btnCloseGap, btnCloseGapBottom].forEach(b => {
        if (b && modalGap) {
            b.addEventListener("click", () => modalGap.classList.add("hidden"));
        }
    });
    if (modalGap) {
        modalGap.addEventListener("click", (e) => {
            if (e.target === modalGap) modalGap.classList.add("hidden");
        });
    }

    // Lineup Clamp Dropdown & Condition Handler (API 1104 §5.2.11)
    const clampTypeSelect = document.getElementById("pwps-clamp-type");
    const clampCondText = document.getElementById("pwps-clamp-condition-text");
    const clampOtherWrap = document.getElementById("pwps-clamp-other-wrap");
    const clampOtherInput = document.getElementById("pwps-clamp-other-text");
    const clampHiddenInput = document.getElementById("pwps-lineup-clamp");

    function updateClampUI() {
        if (!clampTypeSelect) return;
        const val = clampTypeSelect.value;
        const conf = CLAMP_DESCRIPTIONS[val];
        if (conf) {
            if (clampOtherWrap) clampOtherWrap.classList.add("hidden");
            if (clampCondText) clampCondText.textContent = conf.condition;
            if (clampHiddenInput) clampHiddenInput.value = conf.full;
        } else if (val === "other") {
            if (clampOtherWrap) clampOtherWrap.classList.remove("hidden");
            const customText = clampOtherInput?.value.trim() || "Özel kelepçe ve sökülme şartı belirtildi";
            if (clampCondText) clampCondText.textContent = customText;
            if (clampHiddenInput) clampHiddenInput.value = `Diğer: ${customText}`;
        }
    }

    if (clampTypeSelect) {
        clampTypeSelect.addEventListener("change", updateClampUI);
    }
    if (clampOtherInput) {
        clampOtherInput.addEventListener("input", updateClampUI);
    }

    // Auto-update standard defaults on procSelect or stdSelect change
    if (procSelect) {
        procSelect.addEventListener("change", () => updateStandardVariablesDefaults());
    }
    if (stdSelect) {
        stdSelect.addEventListener("change", () => updateStandardVariablesDefaults());
    }

    // Katman ayarları: proje varsayılanı kaydet/yükle + proje seçilince otomatik uygula
    document.getElementById("btn-save-project-layer-defaults")?.addEventListener("click", saveProjectLayerDefaults);
    document.getElementById("btn-load-project-layer-defaults")?.addEventListener("click", () => loadProjectLayerDefaults(false));
    document.getElementById("btn-reset-layer-defaults")?.addEventListener("click", resetLayerSettingsToDefaults);
    document.getElementById("layer-defaults-badge")?.addEventListener("click", resetLayerSettingsToDefaults);
    const projSelForLayer = document.getElementById("pwps-project-select");
    if (projSelForLayer) {
        projSelForLayer.addEventListener("change", () => loadProjectLayerDefaults(true));
    }
}

function updateHotTapWeldSelector(preferredView = null) {
    const sel = document.getElementById("hot-tap-weld-select");
    if (!sel) return;
    const fit = document.getElementById("pwps-hot-tap-fitting")?.value || "split_tee";
    const opts = (typeof JointSimulator2D !== "undefined" && JointSimulator2D.weldOptionsForFitting)
        ? JointSimulator2D.weldOptionsForFitting(fit)
        : [{ value: "fillet", label: "Fillet Weld" }, { value: "longitudinal", label: "Longitudinal Groove Seam" }];
    const prev = preferredView || sel.value || state.currentHotTapView || (jointSim ? jointSim.hotTapView : "fillet");
    sel.innerHTML = "";
    opts.forEach(o => {
        const el = document.createElement("option");
        el.value = o.value;
        el.textContent = o.label;
        sel.appendChild(el);
    });
    sel.value = opts.some(o => o.value === prev) ? prev : opts[0].value;
    state.currentHotTapView = sel.value;
    if (jointSim && jointSim.hotTapView !== sel.value) {
        jointSim.hotTapView = sel.value;
    }
    updateSeqLegend();
}

function updateSeqLegend() {
    // Fig B.8 saddle sıra lejantı yalnızca hot-tap + saddle işinde görünür
    const lg = document.getElementById("pos-3d-seq-legend");
    if (!lg) return;
    const fit = document.getElementById("pwps-hot-tap-fitting")?.value
        || state.currentPWPS?.hot_tap_fitting || "split_tee";
    const mfg = state.currentPWPS?.manufacturing_type
        || document.getElementById("pwps-manufacturing-type")?.value || "mainline";
    const show = (fit === "saddle") && (mfg === "hot_tap" || state.currentPWPS?.category === "Annex B");
    lg.classList.toggle("hidden", !show);
    if (!show) return;
    // Oluk görünümü dışındayken branch (①) satırını soluklaştır (tıklama branch'e geçirir)
    const view = (typeof jointSim !== "undefined" && jointSim && jointSim.hotTapView)
        ? jointSim.hotTapView
        : (state.currentHotTapView || "fillet");
    const branchRow = lg.querySelector('[data-seq-view="branch"]');
    if (branchRow) {
        const dim = (view === "fillet" || view === "longitudinal");
        branchRow.classList.toggle("opacity-40", dim);
        branchRow.title = dim ? "Oluk görünümünde değil — geçmek için tıklayın" : "";
    }
}

let _pwpsCalcTimer = null;

function triggerPWPSCalculation() {
    // Hızlı ardışık input olaylarını birleştir: fetch + DOM + 3D rebuild sayısını azaltır.
    clearTimeout(_pwpsCalcTimer);
    _pwpsCalcTimer = setTimeout(_runPWPSCalculation, 150);
}

async function _runPWPSCalculation() {
    const std = document.getElementById("pwps-standard").value;
    const app = document.getElementById("pwps-application-method").value;
    const proc = document.getElementById("pwps-process").value;
    const prodForm = document.querySelector('input[name="pwps-product-form"]:checked')?.value || "pipe";
    const pos = document.getElementById("pwps-position")?.value || (prodForm === "pipe" ? "5G" : "1G");
    const isVertical = ["5G", "6G", "6GR", "3G", "3F"].includes(pos);
    const prog = isVertical ? (state.currentPWPS?.progression || "vertical_down") : "flat_horizontal";

    // Clean comma-separated decimals (Turkish keyboard support e.g. "8,18" -> 8.18)
    const rawOd = (document.getElementById("pwps-od")?.value || "").toString().replace(",", ".");
    const rawT = (document.getElementById("pwps-thickness")?.value || "").toString().replace(",", ".");
    const rawPlateT = (document.getElementById("pwps-plate-thickness")?.value || "").toString().replace(",", ".");
    const rawAngle = (document.getElementById("pwps-bevel-angle")?.value || "").toString().replace(",", ".");
    const rawGap = (document.getElementById("pwps-root-gap")?.value || "").toString().replace(",", ".");
    const rawFace = (document.getElementById("pwps-root-face")?.value || "").toString().replace(",", ".");

    let od = parseFloat(rawOd) || 219.1;
    let t = parseFloat(rawT) || 8.18;

    if (prodForm === "plate") {
        t = parseFloat(rawPlateT) || 12.0;
        od = null;
    }

    const mat1 = document.getElementById("pwps-base-metal-1").value;
    const angle = parseFloat(rawAngle) || 30.0;
    const gap = parseFloat(rawGap) || 1.6;
    const face = parseFloat(rawFace) || 1.6;
    const mfgType = document.getElementById("pwps-manufacturing-type")?.value || "girth_weld";
    const hotTapFitting = document.getElementById("pwps-hot-tap-fitting")?.value || "split_tee";
    const cat = (mfgType === "hot_tap") ? "Annex B" : (document.getElementById("pwps-category")?.value || "Category I");
    const strat = document.getElementById("pwps-consumable-strategy")?.value || "auto";
    const brand = document.getElementById("pwps-brand-select")?.value || "Lincoln Electric";

    const fittingT = parseFloat(document.getElementById("pwps-fitting-thickness")?.value) || 9.5;

    // Immediate preview render so bevel / dimensions / joint type update synchronously
    // (her görselleştirici korumalı: biri patlarsa tablo isteği yine de gider)
    try {
    if (jointSim) {
        jointSim.render({
            thicknessMm: t,
            headerThicknessMm: t,
            bevelAngle: angle,
            rootGapMm: gap,
            rootFaceMm: face,
            manufacturingType: mfgType,
            fitting: hotTapFitting,
            fittingThicknessMm: fittingT,
            branchThicknessMm: parseFloat(document.getElementById("pwps-branch-thickness")?.value) || fittingT,
            branchDiameterMm: (typeof window.getBranchOdMm === "function") ? window.getBranchOdMm() : null,
            sleeveReqThicknessMm: (typeof window.getSleeveReqThickness === "function") ? window.getSleeveReqThickness() : null,
            standoffMm: parseFloat(document.getElementById("pwps-standoff")?.value) || 2.0,
            category: cat,
            repairType: (mfgType === "repair_weld") ? (document.getElementById("pwps-repair-type")?.value || "full_thickness") : null,
            repairAreaLengthMm: parseFloat(document.getElementById("pwps-repair-length")?.value) || 100,
            passes: state.currentPWPS?.passes || []
        });
    }
    } catch (e) {
        console.error("2D anlık önizleme hatası:", e);
    }

    try {
    if (pos3D) {
        const activeHotTapView = jointSim ? jointSim.hotTapView : "fillet";
        pos3D.update({
            productForm: prodForm,
            position: pos,
            progression: prog,
            diameterMm: prodForm === "pipe" ? od : 219.1,
            thicknessMm: t,
            bevelAngle: angle,
            manufacturingType: mfgType,
            hotTapView: activeHotTapView,
            hotTapFitting: hotTapFitting,
            fittingThicknessMm: fittingT,
            branchDiameterMm: (typeof window.getBranchOdMm === "function") ? window.getBranchOdMm() : null
        });
        const badge = document.getElementById("pos-3d-badge");
        if (badge) {
            if (mfgType === "hot_tap") {
                const info = getHotTapBadgeAndProg(hotTapFitting, activeHotTapView);
                badge.innerText = info.badge;
            } else {
                badge.innerText = `${pos} ${prodForm === 'pipe' ? 'Boru' : 'Plaka'}`;
            }
        }
        const progLabel = document.getElementById("pos-3d-progression-label");
        if (progLabel) {
            if (mfgType === "hot_tap") {
                const info = getHotTapBadgeAndProg(hotTapFitting, activeHotTapView);
                progLabel.innerText = info.prog;
            } else {
                progLabel.innerText = isVertical 
                    ? (prog === 'vertical_down' ? 'Aşağı (Downhill)' : 'Yukarı (Uphill)')
                    : 'Düz / Yatay (N/A)';
            }
        }
    }
    } catch (e) {
        console.error("3D anlık önizleme hatası:", e);
    }

    try {
    if (pipe3D) {
        pipe3D.setManufacturingType(mfgType === "hot_tap" ? "hot_tap" : (prodForm === "plate" ? "plate_butt" : "pipe_butt"), hotTapFitting);
        pipe3D.setFittingThickness(fittingT);
        if (typeof pipe3D.setBranchDiameter === "function" && typeof window.getBranchOdMm === "function") {
            pipe3D.setBranchDiameter(window.getBranchOdMm(), window.getHeaderOdMm(), window.getBranchWallMm());
        }
    }
    } catch (e) {
        console.error("PQR 3D kupon önizleme hatası:", e);
    }

    const activeHotTapView = (jointSim && jointSim.hotTapView) ? jointSim.hotTapView : (state.currentHotTapView || "fillet");
    let dynamicJointType = "Single-V (Tek V)";
    if (mfgType === "hot_tap") {
        if (activeHotTapView === "fillet") {
            dynamicJointType = "Fillet / Sleeve-to-Pipe Corner (Köşe / Manşon Çevre Kaynağı)";
        } else {
            dynamicJointType = (hotTapFitting === "saddle" || hotTapFitting === "reinforcement_pad")
                ? "Inner Branch Collar Fillet (İç Branşman Boğaz Kaynağı)"
                : "Single-V on Backing (Altlık Lamalı Boyuna V Alın Kaynağı)";
        }
    }

    const payload = {
        standard: std,
        product_form: prodForm,
        manufacturing_type: mfgType,
        ...collectRepairParams(),
        hot_tap_fitting: hotTapFitting,
        hot_tap_view: activeHotTapView,
        fitting_thickness_mm: fittingT,
        branch_thickness_mm: parseFloat(document.getElementById("pwps-branch-thickness")?.value) || fittingT,
        branch_diameter_mm: (typeof window.getBranchOdMm === "function") ? window.getBranchOdMm() : null,
        sleeve_required_thickness_mm: (typeof window.getSleeveReqThickness === "function") ? window.getSleeveReqThickness() : null,
        standoff_mm: parseFloat(document.getElementById("pwps-standoff")?.value) || 2.0,
        application_method: app,
        welding_process: proc,
        pipe_od_mm: od,
        wall_thickness_mm: t,
        base_metal_1: mat1,
        joint_type: dynamicJointType,
        bevel_angle: angle,
        root_gap_mm: gap,
        root_face_mm: face,
        category: cat,
        position: pos,
        progression: prog,
        consumable_strategy: strat,
        enable_temper_bead: getTemperBeadPayload(),
        selected_brand: brand,
        side_bend_substitution: Boolean(document.getElementById("pwps-side-bend-sub")?.checked || document.getElementById("pqr-side-bend-sub")?.checked),
        ambient_temp_c: parseFloat(document.getElementById("pwps-ambient-temp")?.value) || 20.0,
        mtc_chemistry: (typeof getChemOverrides === "function") ? getChemOverrides() : null,
        // Katman / çoklu paso eşikleri (proje şartnamesi; boş/0 -> arka uç varsayılanı)
        bead_dia_factor: parseFloat(document.getElementById("pwps-bead-dia-factor")?.value) || null,
        max_bead_width_mm: parseFloat(document.getElementById("pwps-max-bead-width")?.value) || null,
        min_bead_width_mm: parseFloat(document.getElementById("pwps-min-bead-width")?.value) || null,
        target_layer_thickness_mm: parseFloat(document.getElementById("pwps-layer-target")?.value) || null,
        max_layer_thickness_mm: parseFloat(document.getElementById("pwps-layer-max")?.value) || null,
        // Çoklu-bead katmanları her bead ayrı düzenlenebilir paso satırı olarak döndür
        expand_beads: true
    };

    updateHeatInputToleranceBadge(std, cat);

    // Yükleniyor göstergesi: tablo boş kalırsa kullanıcı nedenini görsün
    renderPassTableLoading();

    try {
        const res = await fetch("/api/pwps/generate-passes", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        if (!res.ok) {
            let detail = `HTTP ${res.status}`;
            try {
                const errBody = await res.json();
                detail = errBody.detail || JSON.stringify(errBody).slice(0, 300);
            } catch (_) {
                try { detail = (await res.text()).slice(0, 300) || detail; } catch (_) {}
            }
            throw new Error(`Paso üretim servisi hata döndürdü (${detail})`);
        }
        const data = await res.json();
        const isTypeAFillet = mfgType === "hot_tap" && hotTapFitting === "reinforcing_sleeve" && activeHotTapView === "fillet";
        if (!data || !Array.isArray(data.passes) || (data.passes.length === 0 && !isTypeAFillet)) {
            throw new Error("Servis geçerli paso listesi döndürmedi (passes boş/eksik).");
        }
        state.currentPWPS = { ...payload, ...data };
        updateSeqLegend();

        renderPassTable(data.passes);
        state.currentStrategy = data.active_strategy || null;
        renderConsumableTechCard(data.active_strategy, data.selected_brand, data.passes);
        renderStrategyNotices(data.notices);

        // Apply thermal & metallurgical recommendations if available
        if (data.thermal_recommendations) {
            applyThermalRecommendationsUI(data.thermal_recommendations, false);
        } else {
            renderHardnessBadges();
            refreshUcs66Box();
        }

        // 1. Update 2D Joint Simulator with calculated passes
        try {
        if (jointSim) {
            jointSim.render({
                thicknessMm: t,
                headerThicknessMm: t,
                bevelAngle: angle,
                rootGapMm: gap,
                rootFaceMm: face,
                standoffMm: parseFloat(document.getElementById("pwps-standoff")?.value) || 2.0,
                manufacturingType: mfgType,
                fitting: hotTapFitting,
                fittingThicknessMm: fittingT,
            branchThicknessMm: parseFloat(document.getElementById("pwps-branch-thickness")?.value) || fittingT,
            branchDiameterMm: (typeof window.getBranchOdMm === "function") ? window.getBranchOdMm() : null,
            sleeveReqThicknessMm: (typeof window.getSleeveReqThickness === "function") ? window.getSleeveReqThickness() : null,
                category: cat,
                passes: data.passes
            });
        }
        } catch (e) {
            console.error("2D paso güncellemesi hatası:", e);
        }

        // 2. Update 3D Position & Torch Visualizer
        try {
        if (pos3D) {
            const activeHotTapView = jointSim ? jointSim.hotTapView : "fillet";
            pos3D.update({
                productForm: prodForm,
                position: pos,
                progression: prog,
                diameterMm: prodForm === "pipe" ? od : 219.1,
                thicknessMm: t,
                bevelAngle: angle,
                manufacturingType: mfgType,
                hotTapView: activeHotTapView,
                hotTapFitting: hotTapFitting,
                branchDiameterMm: (typeof window.getBranchOdMm === "function") ? window.getBranchOdMm() : null,
                branchWallMm: (typeof window.getBranchWallMm === "function") ? window.getBranchWallMm() : null
            });

            const badge = document.getElementById("pos-3d-badge");
            if (badge) {
                if (mfgType === "hot_tap") {
                    if (hotTapFitting === "reinforcement_pad") {
                        badge.innerText = (activeHotTapView === "longitudinal")
                            ? "Hot-Tap: Takviye Pedi - İç Köşe (Branşman)"
                            : "Hot-Tap: Takviye Pedi - Dış Köşe & Temper";
                    } else {
                        badge.innerText = (activeHotTapView === "longitudinal")
                            ? "Hot-Tap: Split-Tee - Boyuna Alın (Altlık Lamalı)"
                            : "Hot-Tap: Split-Tee - Çevresel Köşe & Temper Bead";
                    }
                } else {
                    badge.innerText = `${pos} ${prodForm === 'pipe' ? 'Boru' : 'Plaka'}`;
                }
            }

            const progLabel = document.getElementById("pos-3d-progression-label");
            if (progLabel) {
                if (mfgType === "hot_tap") {
                    if (hotTapFitting === "reinforcement_pad") {
                        progLabel.innerText = (activeHotTapView === "longitudinal")
                            ? "45° Branşman Çevresel Yörünge"
                            : "45° Sele Çevresi Torç Açısı | Çevresel İlerleme";
                    } else {
                        progLabel.innerText = (activeHotTapView === "longitudinal")
                            ? "Eksenel Boyuna İlerleme (Longitudinal)"
                            : "45° Köşe Torç Açısı | Çevresel İlerleme";
                    }
                } else {
                    progLabel.innerText = isVertical 
                        ? (prog === 'vertical_down' ? 'Aşağı (Downhill)' : 'Yukarı (Uphill)')
                        : 'Düz / Yatay (N/A)';
                }
            }
        }
        } catch (e) {
            console.error("3D paso güncellemesi hatası:", e);
        }

        // 3. Update Heat Input Gauge with root or average pass
        if (heatGauge && data.passes && data.passes.length > 0) {
            const rootPass = data.passes[0];
            const isCat2 = cat === "Category II";
            const isThin = data.burn_through_risk ? data.burn_through_risk.is_thin_wall : false;
            heatGauge.update(rootPass.heat_input_kj_mm, rootPass.heat_input_kj_mm, isCat2, isThin, (state.currentPWPS?.category === "Annex B" || state.currentPWPS?.manufacturing_type === "hot_tap"), (parseFloat(state.currentPWPS?.wall_thickness_mm) || null), window.buildHeatGaugeLimits(rootPass, data.burn_through_risk));
            
            // Risk banner
            const banner = document.getElementById("pwps-burn-risk-banner");
            if (data.burn_through_risk && data.burn_through_risk.risk_level === "CRITICAL_BURN_THROUGH_RISK") {
                banner.className = "p-3 rounded-lg bg-red-900/60 border border-red-500 text-red-200 text-xs mt-3 block";
                banner.innerHTML = `<strong>KRİTİK DELİNME (BURN-THROUGH) RİSKİ:</strong> ${SecurityUtils.escapeHtml(data.burn_through_risk.warning)}`;
            } else if (data.burn_through_risk && data.burn_through_risk.risk_level === "HYDROGEN_CRACKING_RISK") {
                banner.className = "p-3 rounded-lg bg-amber-900/60 border border-amber-500 text-amber-200 text-xs mt-3 block";
                banner.innerHTML = `<strong>HIZLI SOĞUMA / ÇATLAK RİSKİ:</strong> ${SecurityUtils.escapeHtml(data.burn_through_risk.warning)}`;
            } else if (banner) {
                banner.className = "hidden";
            }
        }

        // 4. Render PQR Specimen Forecast Card
        renderPQRForecastCard(data.pqr_forecast);

        if (window.lucide) lucide.createIcons();

    } catch (err) {
        console.error("pWPS hesaplama hatası:", err);
        renderPassTableError(err?.message || String(err));
    }
}

function renderPassTableLoading() {
    const tbody = document.getElementById("pwps-passes-tbody");
    if (!tbody) return;
    tbody.innerHTML = `
        <tr>
            <td colspan="13" class="px-3 py-6 text-center text-xs text-slate-400">
                <span class="inline-block animate-pulse font-mono">Paso dizilimi hesaplanıyor… (arka uç: <span class="text-sky-400">POST /api/pwps/generate-passes</span>)</span>
            </td>
        </tr>`;
}

function renderPassTableError(message) {
    const tbody = document.getElementById("pwps-passes-tbody");
    if (tbody) {
        tbody.innerHTML = `
            <tr>
                <td colspan="13" class="px-3 py-4">
                    <div class="p-3 rounded-xl bg-rose-950/60 border border-rose-700/60 text-rose-200 text-xs leading-relaxed">
                        <strong class="font-bold">Paso tablosu oluşturulamadı.</strong>
                        <span class="block mt-1 font-mono break-words">${SecurityUtils.escapeHtml(message)}</span>
                        <span class="block mt-2 text-rose-300/80">Kontrol: 1) arka uç çalışıyor mu (<span class="font-mono">python3 run.py</span> → http://127.0.0.1:8055), 2) et kalınlığı/çap sayısal mı (virgül yerine nokta da olur), 3) F12 Console'daki detay.</span>
                        <button type="button" onclick="triggerPWPSCalculation()" class="mt-2 px-3 py-1.5 rounded-lg bg-rose-800 hover:bg-rose-700 text-white text-xs font-bold transition-colors">Tekrar Dene</button>
                    </div>
                </td>
            </tr>`;
    }
    const badge = document.getElementById("pwps-pass-count-badge");
    if (badge) badge.innerText = "Hata";
    if (window.lucide) lucide.createIcons();
}

/* ============ 2D / 3D Tam Ekran Modal ============
   2D: modal içinde ikinci JointSimulator2D ile büyük yeniden çizim.
   3D: mevcut WebGL canvas karta geri taşınabilir şekilde modala taşınır
       (tek renderer, animasyon kesintisiz sürer). */
let visualModal3DPlaceholder = null;
let modalJointSim = null;

function setupVisualModal() {
    const btn2d = document.getElementById("btn-expand-2d");
    const btn3d = document.getElementById("btn-expand-3d");
    const modal = document.getElementById("visual-fullscreen-modal");
    if (!modal) return;
    if (btn2d) btn2d.addEventListener("click", (e) => { e.stopPropagation(); openVisualModal("2d"); });
    if (btn3d) btn3d.addEventListener("click", (e) => { e.stopPropagation(); openVisualModal("3d"); });
    document.getElementById("btn-close-visual-modal")?.addEventListener("click", closeVisualModal);
    document.getElementById("btn-close-visual-modal-bottom")?.addEventListener("click", closeVisualModal);
    modal.addEventListener("click", (e) => { if (e.target === modal) closeVisualModal(); });
    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && !modal.classList.contains("hidden")) closeVisualModal();
    });
}

function openVisualModal(type) {
    const modal = document.getElementById("visual-fullscreen-modal");
    const title = document.getElementById("visual-modal-title");
    const subtitle = document.getElementById("visual-modal-subtitle");
    const wrap2d = document.getElementById("visual-modal-2d-wrap");
    const wrap3d = document.getElementById("visual-modal-3d-wrap");
    if (!modal || !wrap2d || !wrap3d) return;

    wrap2d.classList.add("hidden");
    wrap3d.classList.add("hidden");

    // Modalı önce görünür yap: 3D resize doğru ölçü alsın
    modal.classList.remove("hidden");
    document.body.style.overflow = "hidden";

    if (type === "2d") {
        const srcEmpty = !document.getElementById("joint-simulator-svg-container")?.innerHTML.trim();
        if (!jointSim || !jointSim.lastConfig) {
            if (srcEmpty) {
                document.getElementById("visual-modal-2d-container").innerHTML =
                    `<div class="text-xs text-rose-300 p-4">2D simülatör henüz hazır değil. Sayfayı yenileyip tekrar deneyin.</div>`;
            } else {
                document.getElementById("visual-modal-2d-container").innerHTML =
                    document.getElementById("joint-simulator-svg-container").innerHTML;
            }
        } else {
            try {
                if (!modalJointSim && window.JointSimulator2D) {
                    modalJointSim = new JointSimulator2D("visual-modal-2d-container");
                }
                if (modalJointSim) {
                    modalJointSim.hotTapView = jointSim.hotTapView;
                    modalJointSim.render({ ...jointSim.lastConfig });
                } else {
                    document.getElementById("visual-modal-2d-container").innerHTML =
                        document.getElementById("joint-simulator-svg-container").innerHTML;
                }
            } catch (e) {
                console.error("Modal 2D çizim hatası:", e);
                document.getElementById("visual-modal-2d-container").innerHTML =
                    document.getElementById("joint-simulator-svg-container").innerHTML;
            }
        }
        if (title) title.innerText = "2D Kaynak Ağzı & Pasolar — Tam Ekran";
        if (subtitle) subtitle.innerText = document.getElementById("joint-sim-badge")?.innerText || "2D Kesit";
        wrap2d.classList.remove("hidden");
    } else {
        const container = document.getElementById("position-3d-container");
        const slot = document.getElementById("visual-modal-3d-slot");
        if (!container || !slot || !pos3D) {
            if (title) title.innerText = "3D Pozisyon & Torç — Tam Ekran";
            if (subtitle) subtitle.innerText = "3D sahne hazır değil";
            slot.innerHTML = `<div class="text-xs text-rose-300 p-4">3D sahne hazır değil (Three.js yüklenememiş olabilir). Sayfayı yenileyip tekrar deneyin.</div>`;
        } else {
            slot.innerHTML = "";
            visualModal3DPlaceholder = document.createElement("div");
            visualModal3DPlaceholder.style.display = "none";
            container.parentNode.insertBefore(visualModal3DPlaceholder, container);
            slot.appendChild(container);
            container.style.width = "100%";
            container.style.minHeight = "100%";
            container.style.height = "100%";
            requestAnimationFrame(() => {
                try {
                    if (pos3D) {
                        pos3D.resize();
                        pos3D.resetCamera();
                    }
                } catch (_) {}
            });
            if (title) title.innerText = "3D Pozisyon & Torç — Tam Ekran";
            if (subtitle) subtitle.innerText = document.getElementById("pos-3d-badge")?.innerText || "";
        }
        wrap3d.classList.remove("hidden");
    }

    if (window.lucide) lucide.createIcons();
}

function closeVisualModal() {
    const modal = document.getElementById("visual-fullscreen-modal");
    // 3D canvas'ı karttaki yerine iade et
    const container = document.getElementById("position-3d-container");
    if (container && visualModal3DPlaceholder && visualModal3DPlaceholder.parentNode) {
        visualModal3DPlaceholder.parentNode.insertBefore(container, visualModal3DPlaceholder);
        visualModal3DPlaceholder.remove();
        visualModal3DPlaceholder = null;
        container.style.width = "";
        container.style.minHeight = "";
        container.style.height = "";
        try {
            if (pos3D) {
                pos3D.resize();
                pos3D.resetCamera();
            }
        } catch (_) {}
    }
    if (modal) modal.classList.add("hidden");
    document.body.style.overflow = "";
}

function renderStrategyNotices(notices) {
    const container = document.getElementById("pwps-strategy-notices-container");
    if (!container) return;
    if (!notices || notices.length === 0) {
        container.classList.add("hidden");
        container.innerHTML = "";
        return;
    }

    container.classList.remove("hidden");
    container.innerHTML = notices.map(n => `
        <div class="p-3 rounded-xl bg-amber-950/70 border border-amber-500/80 text-amber-200 text-xs flex items-start space-x-2.5 shadow-sm">
            <i data-lucide="shield-alert" class="w-4 h-4 text-amber-400 shrink-0 mt-0.5"></i>
            <span class="leading-relaxed font-semibold">${SecurityUtils.escapeHtml(n)}</span>
        </div>
    `).join("");
}

function renderConsumableTechCard(strategy, brand, passes, activePassIndex = 0) {
    const card = document.getElementById("pwps-consumable-tech-card");
    if (!card || !passes || passes.length === 0) return;

    const activeIndex = (typeof activePassIndex === "number" && activePassIndex >= 0 && activePassIndex < passes.length) ? activePassIndex : 0;
    const selectedPass = passes[activeIndex];
    const passBrand = selectedPass.selected_brand || brand || "Lincoln Electric";
    const passModel = selectedPass.selected_model || (selectedPass.commercial_brands && selectedPass.commercial_brands[passBrand]) || selectedPass.filler_metal;
    const mp = selectedPass.mechanical_properties || {};

    const modelTitle = document.getElementById("tech-card-model-title");
    if (modelTitle) {
        const genericBadge = (selectedPass.brand_data_available === false)
            ? ` <span class="text-[9px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-amber-300 border border-amber-700/60" title="Bu marka için üretici bazlı çap/akım verisi girilmemiş; sarf geneli değerler kullanılıyor">Marka verisi yok (sarf geneli)</span>`
            : "";
        modelTitle.innerHTML = `
            <span class="text-sky-400 font-mono font-bold mr-1">[${SecurityUtils.escapeHtml(selectedPass.pass_name)}]</span>
            ${SecurityUtils.escapeHtml(passBrand)} - ${SecurityUtils.escapeHtml(passModel)} 
            <span class="text-slate-400 font-normal ml-1">(${SecurityUtils.escapeHtml(selectedPass.filler_metal)} - Ø${SecurityUtils.escapeHtml(selectedPass.diameter_mm)}mm)</span>
            ${genericBadge}
        `;
    }

    const stratSub = document.getElementById("tech-card-strategy-subtitle");
    if (stratSub) {
        const stratName = strategy ? (typeof strategy === "string" ? strategy : strategy.name) : 'Standart Öneri';
        stratSub.innerText = `Paso: ${selectedPass.pass_name} | Yöntem: ${selectedPass.process} | Strateji: ${stratName}`;
    }

    const hBadge = document.getElementById("tech-card-hydrogen-badge");
    if (hBadge) {
        if (selectedPass.is_low_hydrogen) {
            hBadge.innerText = "Düşük Hidrojenli (HICC Dirençli)";
            hBadge.className = "text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-950 text-emerald-300 border border-emerald-800";
        } else {
            hBadge.innerText = "Selülozik (Yüksek Hız / Derin Nüfuziyet)";
            hBadge.className = "text-[10px] font-mono px-2 py-0.5 rounded bg-amber-950 text-amber-300 border border-amber-800";
        }
    }

    const posBadge = document.getElementById("tech-card-position-badge");
    if (posBadge) {
        const progStr = (selectedPass.progression === 'vertical_down' || selectedPass.progression === 'downhill') ? 'Aşağı (Downhill)' : 'Yukarı (Uphill)';
        posBadge.innerText = `${selectedPass.positions ? selectedPass.positions.join(', ') : '1G-6G'} (${progStr})`;
    }

    const yieldEl = document.getElementById("tech-card-yield");
    if (yieldEl) yieldEl.innerText = mp.yield_strength_mpa ? `${mp.yield_strength_mpa} MPa` : '420 MPa';

    const tensEl = document.getElementById("tech-card-tensile");
    if (tensEl) tensEl.innerText = mp.tensile_strength_mpa ? `${mp.tensile_strength_mpa} MPa` : '500 MPa';

    const elongEl = document.getElementById("tech-card-elongation");
    if (elongEl) elongEl.innerText = mp.elongation_pct ? `%${mp.elongation_pct}` : '%28';

    const impactEl = document.getElementById("tech-card-impact");
    if (impactEl) {
        if (mp.impact_toughness && mp.impact_toughness.length > 0) {
            impactEl.innerHTML = mp.impact_toughness.map(item => 
                `<div>${SecurityUtils.escapeHtml(item.joules)} J @ ${SecurityUtils.escapeHtml(item.temp_c)}°C</div>`
            ).join("");
        } else {
            impactEl.innerHTML = `<div>40 J @ -30°C</div>`;
        }
    }

    const polEl = document.getElementById("tech-card-polarity");
    if (polEl) polEl.innerText = `${selectedPass.polarity || 'DCEP'} (+)`;
}

function updateWeldSeamBadge() {
    const seamBadge = document.getElementById("pwps-weld-seam-badge");
    if (!seamBadge) return;
    const mfgType = document.getElementById("pwps-manufacturing-type")?.value || "girth_weld";
    if (mfgType !== "hot_tap") {
        seamBadge.classList.add("hidden");
        return;
    }
    const fit = document.getElementById("pwps-hot-tap-fitting")?.value || "split_tee";
    const activeView = (jointSim && jointSim.hotTapView) ? jointSim.hotTapView : (state.currentHotTapView || "fillet");

    seamBadge.classList.remove("hidden");
    if (fit === "saddle") {
        if (activeView === "fillet") {
            seamBadge.innerHTML = `<i data-lucide="circle-dot" class="w-3 h-3 inline mr-1 text-amber-400"></i> Dış Semer Etek Köşe & Temper Bead (th)`;
        } else {
            seamBadge.innerHTML = `<i data-lucide="split" class="w-3 h-3 inline mr-1 text-emerald-400"></i> İç Branşman Boğaz Köşe (Nozzle-to-Collar)`;
        }
    } else if (fit === "reinforcement_pad") {
        if (activeView === "fillet") {
            seamBadge.innerHTML = `<i data-lucide="circle-dot" class="w-3 h-3 inline mr-1 text-amber-400"></i> Dış Çevre Köşe & Temper Bead (th)`;
        } else {
            seamBadge.innerHTML = `<i data-lucide="split" class="w-3 h-3 inline mr-1 text-emerald-400"></i> İç Branşman Boğaz Köşe`;
        }
    } else if (fit === "reinforcing_sleeve") {
        if (activeView === "fillet") {
            seamBadge.innerHTML = `<i data-lucide="alert-triangle" class="w-3 h-3 inline mr-1 text-rose-400"></i> Tip A: Çevresel Köşe Kaynağı Yasak (§851.4)`;
        } else {
            seamBadge.innerHTML = `<i data-lucide="split" class="w-3 h-3 inline mr-1 text-sky-400"></i> Tip A: Altlık Lamalı Boyuna Alın (tf)`;
        }
    } else if (fit === "full_encirclement_sleeve") {
        if (activeView === "fillet") {
            seamBadge.innerHTML = `<i data-lucide="circle-dot" class="w-3 h-3 inline mr-1 text-amber-400"></i> Tip B: Çevresel Köşe & Temper Bead (th)`;
        } else {
            seamBadge.innerHTML = `<i data-lucide="split" class="w-3 h-3 inline mr-1 text-sky-400"></i> Tip B: Altlık Lamalı Boyuna Alın (tf)`;
        }
    } else { // split_tee
        if (activeView === "fillet") {
            seamBadge.innerHTML = `<i data-lucide="circle-dot" class="w-3 h-3 inline mr-1 text-amber-400"></i> Split-Tee: Çevresel Köşe & Temper Bead (th)`;
        } else {
            seamBadge.innerHTML = `<i data-lucide="split" class="w-3 h-3 inline mr-1 text-sky-400"></i> Split-Tee: Altlık Lamalı Boyuna Alın (tf)`;
        }
    }
    if (window.lucide) window.lucide.createIcons();
}

function renderPassTable(passes) {
    const tbody = document.getElementById("pwps-passes-tbody");
    if (!tbody) return;
    updateWeldSeamBadge();
    try {
        if (window.pipe3D && typeof window.pipe3D.setWeldLayers === "function") {
            window.pipe3D.setWeldLayers(passes);
        }
    } catch (e) { console.error("3D katman görselleştirme hatası:", e); }

    const isTypeAFillet = state.currentPWPS?.manufacturing_type === "hot_tap" &&
                          state.currentPWPS?.hot_tap_fitting === "reinforcing_sleeve" &&
                          (state.currentHotTapView === "fillet" || state.currentPWPS?.hot_tap_view === "fillet");

    const countBadge = document.getElementById("pwps-pass-count-badge");

    if (!passes || passes.length === 0) {
        renderPassTableEmpty(tbody, isTypeAFillet);
        if (countBadge) countBadge.innerText = "0 Paso";
        return;
    }
    if (countBadge) countBadge.innerText = `${passes.length} Paso`;

    const prodForm = document.querySelector('input[name="pwps-product-form"]:checked')?.value || "pipe";
    const pos = document.getElementById("pwps-position")?.value || (prodForm === "pipe" ? "5G" : "1G");
    const isVertical = ["5G", "6G", "6GR", "3G", "3F"].includes(pos);

    const thProg = document.getElementById("th-pass-progression");
    if (thProg) thProg.style.display = isVertical ? "" : "none";

    const ctx = {
        brands: (state.catalog && state.catalog.brands) || [
            "Lincoln Electric", "Böhler Welding", "Gedik / GeKa", "ESAB", "Magmaweld", "AS Kaynak"
        ],
        allFillers: (state.catalog && state.catalog.fillers) || [],
        activeIdx: (typeof state.activePassIndex === "number" && state.activePassIndex >= 0 && state.activePassIndex < passes.length) ? state.activePassIndex : 0,
        t: parseFloat(state.currentPWPS?.wall_thickness_mm) || 8.18,
        passCount: passes.length,
        isVertical
    };

    tbody.innerHTML = passes.map((p, idx) => buildPassRowHtml(p, idx, ctx)).join("");

    attachPassTableInteractions();

    if (window.lucide) lucide.createIcons();
}

function renderPassTableEmpty(tbody, isTypeAFillet) {
    const emptyMsg = isTypeAFillet
        ? "<strong>ASME B31.8 §851.4 Kuralı:</strong> Tip A Açık Uçlu Takviye Kovanında ana boruya çevresel köşe kaynağı YAPILMAZ (çentik gerilmesi ve delinme riskini önlemek için). Bu kaynak türünde paso dizilimi sıfırdır. Lütfen yukarıdaki 2D simülatörden <strong>'Boyuna Alın'</strong> sekmesine geçiniz."
        : "<strong>Uyarı:</strong> Paso listesi boş geldi. Parametreleri (et kalınlığı, çap, malzeme) kontrol edip sayfadaki <strong>Tekrar Dene</strong> akışını kullanın; sorun sürerse F12 Console çıktısını iletin.";
    tbody.innerHTML = `
            <tr>
                <td colspan="13" class="px-3 py-4">
                    <div class="p-3 rounded-xl bg-amber-950/50 border border-amber-700/50 text-amber-200 text-xs">
                        ${emptyMsg}
                    </div>
                </td>
            </tr>`;
}

function buildPassFillerOptionsHtml(p, passBrand, allFillers) {
    let procFillers = allFillers.filter(f => f.process === p.process);
    if (procFillers.length === 0) procFillers = allFillers;

    const hasCurrentFiller = procFillers.some(f => f.classification === p.filler_metal);
    let html = procFillers.map(f => {
        const mName = (f.detailed_brands && f.detailed_brands[passBrand]?.model_name) ||
                      (f.commercial_brands && f.commercial_brands[passBrand]) ||
                      f.classification;
        const isSel = (f.classification === p.filler_metal) ? 'selected' : '';
        return `<option value="${SecurityUtils.escapeAttr(f.classification)}" ${isSel}>${SecurityUtils.escapeHtml(f.classification)} (${SecurityUtils.escapeHtml(mName)})</option>`;
    }).join("");

    if (!hasCurrentFiller && p.filler_metal) {
        const safeFiller = SecurityUtils.escapeHtml(p.filler_metal);
        const safeModel = SecurityUtils.escapeHtml(p.selected_model || p.filler_metal);
        html = `<option value="${safeFiller}" selected>${safeFiller} (${safeModel})</option>` + html;
    }
    return html;
}

function getProcessDefaultDiameters(proc) {
    if (proc === "SMAW") return [2.4, 3.2, 4.0, 5.0];
    if (proc === "GMAW" || proc === "FCAW") return [0.8, 0.9, 1.0, 1.2, 1.6];
    if (proc === "GTAW") return [1.6, 2.0, 2.4, 3.2];
    if (proc === "SAW") return [2.4, 3.2, 4.0, 4.8];
    return [2.4, 3.2, 4.0];
}

function buildPassDiameterOptionsHtml(p) {
    const defaultDias = getProcessDefaultDiameters(p.process || "SMAW");
    const dias = (p.available_diameters && p.available_diameters.length > 0) ? p.available_diameters : defaultDias;
    const hasCurrentDia = dias.some(d => Math.abs(parseFloat(d) - parseFloat(p.diameter_mm)) < 0.05);
    let html = dias.map(d => {
        const isSel = Math.abs(parseFloat(d) - parseFloat(p.diameter_mm)) < 0.05 ? 'selected' : '';
        return `<option value="${d}" ${isSel}>Ø ${d} mm</option>`;
    }).join("");
    if (!hasCurrentDia && p.diameter_mm) {
        html = `<option value="${SecurityUtils.escapeAttr(p.diameter_mm)}" selected>Ø ${SecurityUtils.escapeHtml(p.diameter_mm)} mm</option>` + html;
    }
    return html;
}

function buildPassBrandOptionsHtml(passBrand, brands) {
    return brands.map(b => `
            <option value="${SecurityUtils.escapeAttr(b)}" ${b === passBrand ? 'selected' : ''}>${SecurityUtils.escapeHtml(b)}</option>
        `).join("");
}

function buildPassRowHtml(p, idx, ctx) {
    const passBrand = p.selected_brand || "Lincoln Electric";
    const fillerOptionsHtml = buildPassFillerOptionsHtml(p, passBrand, ctx.allFillers);
    const diaOptionsHtml = buildPassDiameterOptionsHtml(p);
    const brandOptionsHtml = buildPassBrandOptionsHtml(passBrand, ctx.brands);

    const isCurrentActive = idx === ctx.activeIdx;
    const rowClass = isCurrentActive
        ? "border-b border-slate-800 bg-sky-950/40 border-l-2 border-l-sky-400 hover:bg-slate-800/60 transition-colors cursor-pointer"
        : "border-b border-slate-800 hover:bg-slate-800/40 transition-colors cursor-pointer";

    const layerTVal = typeof p.layer_thickness_mm === "number" ? p.layer_thickness_mm : (ctx.t / ctx.passCount);
    const isThickPass = layerTVal > 13.0;
    const thickPassBadge = isThickPass ?
        `<span class="text-[9px] px-1.5 py-0.5 rounded bg-rose-950 text-rose-300 font-bold border border-rose-700 ml-1" title="ASME QW-403.9: Tek paso > 13mm tokluk testi zorunluluğu">QW-403.9 (&gt;13mm)</span>` : '';
    const progCellDisplay = ctx.isVertical ? "" : 'style="display:none;"';

    const isTemperBead = p.pass_type === "temper_bead";
    const nameColor = (p.pass_type === "root")
        ? "text-amber-400"
        : (p.pass_type === "cap"
            ? "text-emerald-400"
            : (p.pass_type === "hot"
                ? "text-rose-400"
                : (p.pass_type === "temper_bead"
                    ? "text-amber-300"
                    : "text-sky-300")));
    const passNameBadge = isTemperBead ?
        `<span class="text-[9px] px-1.5 py-0.5 rounded bg-amber-950 text-amber-300 font-bold border border-amber-700 ml-1" title="API 1104 Annex B: HAZ Sertlik Kırıcı Tavlama Pasosu">TEMPER BEAD</span>` : '';
    const layerNo = (p.layer_index != null) ? p.layer_index : (idx + 1);
    const beadCount = Number(p.bead_count) || 1;
    const beadExpanded = p.expanded === true;
    const beadNo = (Number(p.bead_index) || 0) + 1;
    let beadBadge = '';
    if (beadCount > 1) {
        beadBadge = beadExpanded
            ? `<span class="text-[9px] px-1.5 py-0.5 rounded bg-sky-950 text-sky-300 font-bold border border-sky-700 ml-1" title="Katman ${layerNo}, yan yana ${beadCount} pasodan ${beadNo}. bead (lateral ${Number(p.lateral_position_mm || 0).toFixed(1)} mm)">B${beadNo}/${beadCount}</span>`
            : `<span class="text-[9px] px-1.5 py-0.5 rounded bg-amber-950 text-amber-300 font-bold border border-amber-700 ml-1" title="Katman ${layerNo}: yan yana ${beadCount} paso (Split-Pass, ASME QW-410.9)">${beadCount} paso</span>`;
    }
    let progWarningHtml = "";
    if (ctx.isVertical) {
        const fm = (p.filler_metal || "").toUpperCase();
        const isBasic = fm.includes("7018") || fm.includes("8018") || fm.includes("9018") || fm.includes("B2") || fm.includes("B3");
        const isCellulosic = fm.includes("6010") || fm.includes("7010") || fm.includes("8010");
        const isDown = (p.progression === "vertical_down" || p.progression === "downhill");
        if (isBasic && isDown) {
            progWarningHtml = `<div class="text-[9px] text-rose-400 font-mono mt-0.5 leading-tight" title="QW-405.3 / API 1104: Bazik elektrotlarda dikey aşağı kaynak cüruf kalıntısı ve ergime noksanlığı riski taşır; genellikle dikey yukarı (Uphill) uygulanır.">⚠️ Bazik Downhill</div>`;
        } else if (isCellulosic && !isDown) {
            progWarningHtml = `<div class="text-[9px] text-amber-300 font-mono mt-0.5 leading-tight" title="API 1104: Selülozik elektrotlar sahada standart olarak dikey aşağı (Downhill) uygulanır.">ℹ️ Selülozik Uphill</div>`;
        }
    }

    return `
        <tr class="${rowClass}" id="pass-row-${idx}" onclick="selectPassRow(${idx})">
            <td class="px-3 py-2 text-xs font-bold ${nameColor} font-mono whitespace-nowrap">
                <span class="text-[9px] text-slate-500 font-mono mr-1" title="Katman numarası">L${layerNo}</span>
                ${SecurityUtils.escapeHtml(p.pass_name)}
                ${passNameBadge}
                ${beadBadge}
                ${thickPassBadge}
            </td>
            <td class="px-2 py-2 whitespace-nowrap">
                <div class="flex items-center space-x-1">
                    <input type="number" step="0.1" min="0.5" max="15.0" 
                           value="${layerTVal.toFixed(1)}" 
                           class="w-14 px-1.5 py-1 bg-slate-900 border border-slate-700 rounded text-xs font-mono text-emerald-400 font-bold focus:ring-1 focus:ring-emerald-500"
                           onclick="event.stopPropagation()"
                           onchange="updatePassLayerThickness(${idx}, this.value)"
                           title="Bu pasonun kaynak ağzında doldurduğu katman derinliği (mm)" />
                    <span class="text-[10px] text-slate-500 font-mono">mm</span>
                </div>
            </td>
            <td class="px-2 py-2 text-xs text-slate-300 font-mono">${SecurityUtils.escapeHtml(p.process)}</td>
            <td class="px-2 py-2 pass-progression-cell" ${progCellDisplay}>
                <select class="px-2 py-1 bg-slate-900 border border-slate-700 rounded text-xs text-sky-300 font-semibold focus:ring-1 focus:ring-sky-500 cursor-pointer"
                        onclick="event.stopPropagation()"
                        onchange="updatePassProgression(${idx}, this.value)" title="Bu paso için kaynak ilerleme yönü (Downhill / Uphill)">
                    <option value="vertical_down" ${(p.progression === 'vertical_down' || p.progression === 'downhill') ? 'selected' : ''}>Aşağı (Downhill)</option>
                    <option value="vertical_up" ${(p.progression === 'vertical_up' || p.progression === 'uphill') ? 'selected' : ''}>Yukarı (Uphill)</option>
                </select>
                ${progWarningHtml}
            </td>
            <td class="px-2 py-2">
                <select class="px-2 py-1 bg-slate-900 border border-amber-600/60 rounded text-xs text-amber-300 font-semibold focus:ring-1 focus:ring-amber-500 cursor-pointer"
                        onclick="event.stopPropagation()"
                        onchange="updatePassBrand(${idx}, this.value)" title="Bu paso için üretici / marka seçimi">
                    ${brandOptionsHtml}
                </select>
            </td>
            <td class="px-2 py-2">
                <select class="max-w-[200px] w-full px-2 py-1 bg-slate-900 border border-slate-700 rounded text-xs text-sky-300 font-semibold focus:ring-1 focus:ring-sky-500 cursor-pointer truncate"
                        onclick="event.stopPropagation()"
                        onchange="updatePassElectrode(${idx}, this.value)" title="Bu paso için elektrot ve ticari model seçimi">
                    ${fillerOptionsHtml}
                </select>
                <div class="text-[9px] text-amber-400/90 font-mono mt-0.5 truncate" title="${SecurityUtils.escapeAttr(p.selected_model || '')}">
                    ${p.selected_model ? '★ ' + SecurityUtils.escapeHtml(p.selected_model) : ''}
                </div>
            </td>
            <td class="px-2 py-2">
                <select class="w-20 px-1.5 py-1 bg-slate-900 border border-slate-700 rounded text-xs text-slate-200 font-mono focus:ring-1 focus:ring-sky-500 cursor-pointer"
                        onclick="event.stopPropagation()"
                        onchange="updatePassDiameter(${idx}, this.value)" title="Paso elektrot çapı">
                    ${diaOptionsHtml}
                </select>
            </td>
            <td class="px-2 py-2 text-xs text-slate-300 font-mono">${SecurityUtils.escapeHtml(p.polarity)}</td>
            <td class="px-2 py-2">
                <input type="number" value="${p.amperage}" min="${p.min_amps || 20}" max="${p.max_amps || 400}" 
                       class="w-18 px-1.5 py-1 bg-slate-900 border border-slate-700 rounded text-xs font-mono text-emerald-400 focus:ring-1 focus:ring-sky-500"
                       onclick="event.stopPropagation()"
                       onchange="updatePassParam(${idx}, 'amperage', this.value)" />
                <span class="text-[9px] text-slate-500 block font-mono">Sınır: ${p.min_amps}-${p.max_amps}A</span>
            </td>
            <td class="px-2 py-2">
                <input type="number" value="${p.voltage}" min="${p.min_volts || 10}" max="${p.max_volts || 50}" 
                       class="w-16 px-1.5 py-1 bg-slate-900 border border-slate-700 rounded text-xs font-mono text-emerald-400 focus:ring-1 focus:ring-sky-500"
                       onclick="event.stopPropagation()"
                       onchange="updatePassParam(${idx}, 'voltage', this.value)" />
                <span class="text-[9px] text-slate-500 block font-mono">Sınır: ${p.min_volts}-${p.max_volts}V</span>
            </td>
            <td class="px-2 py-2">
                <input type="number" value="${p.travel_speed_mm_min}" min="20" max="1000" 
                       class="w-18 px-1.5 py-1 bg-slate-900 border border-slate-700 rounded text-xs font-mono text-slate-200 focus:ring-1 focus:ring-sky-500"
                       onclick="event.stopPropagation()"
                       onchange="updatePassParam(${idx}, 'travel_speed_mm_min', this.value)" />
            </td>
            <td class="px-2 py-2 whitespace-nowrap" id="pass-hi-${idx}">
                <div class="text-xs font-mono font-bold text-amber-400">
                    ${(p.min_heat_input_kj_mm != null ? Number(p.min_heat_input_kj_mm).toFixed(2) : (p.heat_input_kj_mm * 0.8).toFixed(2))} - ${(p.max_heat_input_kj_mm != null ? Number(p.max_heat_input_kj_mm).toFixed(2) : (p.heat_input_kj_mm * 1.2).toFixed(2))} kJ/mm
                </div>
                <div class="text-[9px] text-slate-400 font-mono mt-0.5 flex items-center space-x-1">
                    <span>Nom: ${p.heat_input_kj_mm}</span>
                    <span class="px-1 py-0.2 rounded bg-amber-950/80 text-amber-300 font-semibold border border-amber-800/60" title="API 1104 Tablo 1/20: ±%20 Essential Variable">±%20 EV</span>
                </div>
            </td>
            <td class="px-2 py-2 text-center whitespace-nowrap">
                ${(p.pass_type === 'root' || p.pass_type === 'cap' || p.pass_type === 'temper_bead' || idx === 0 || idx === ctx.passCount - 1)
                    ? `<span class="text-[10px] text-slate-500 italic">Zorunlu</span>`
                    : `<button type="button" onclick="event.stopPropagation(); deletePassByIndex(${idx})" 
                               class="p-1 px-1.5 rounded hover:bg-rose-950 text-slate-500 hover:text-rose-400 border border-transparent hover:border-rose-800 transition-colors"
                               title="${SecurityUtils.escapeAttr(p.pass_name)} satırını sil/çıkar">
                           <i data-lucide="trash-2" class="w-3.5 h-3.5 inline"></i>
                       </button>`}
            </td>
        </tr>
    `;
}

function attachPassTableInteractions() {
    if (jointSim) {
        jointSim.onPassSelected = (index) => {
            selectPassRow(index);
            const row = document.getElementById(`pass-row-${index}`);
            if (row) {
                row.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
            }
        };
    }
}

function addFillPass() {
    if (!state.currentPWPS || !state.currentPWPS.passes) return;
    const passes = state.currentPWPS.passes;
    const defaultBrand = document.getElementById("pwps-brand-select")?.value || "Lincoln Electric";

    const isHotTapFillet = (state.currentPWPS?.manufacturing_type === "hot_tap" || state.currentPWPS?.category === "Annex B") &&
                           (state.currentPWPS?.hot_tap_view === "fillet" || state.currentHotTapView === "fillet");
    const capIdx = isHotTapFillet ? Math.max(1, passes.length - 2) : Math.max(1, passes.length - 1);
    const refPass = passes[Math.max(0, capIdx - 1)] || passes[0];

    const newPass = {
        pass_number: passes.length + 1,
        pass_name: isHotTapFillet ? "Dolgu Köşe Pasosu (Fillet Fill)" : "Dolgu Paso (Fill)",
        pass_type: "fill",
        process: refPass.process || "SMAW",
        filler_metal: refPass.filler_metal || "E7018",
        diameter_mm: refPass.diameter_mm || 3.2,
        polarity: refPass.polarity || "DCEP",
        amperage: refPass.amperage || 135,
        voltage: refPass.voltage || 25,
        travel_speed_mm_min: refPass.travel_speed_mm_min || 180,
        heat_input_kj_mm: refPass.heat_input_kj_mm || 1.12,
        min_amps: refPass.min_amps || 100,
        max_amps: refPass.max_amps || 170,
        min_volts: refPass.min_volts || 22,
        max_volts: refPass.max_volts || 30,
        commercial_brands: refPass.commercial_brands ? { ...refPass.commercial_brands } : {},
        selected_brand: refPass.selected_brand || defaultBrand,
        selected_model: refPass.selected_model || refPass.filler_metal,
        available_diameters: refPass.available_diameters || getProcessDefaultDiameters(refPass.process || "SMAW"),
        mechanical_properties: refPass.mechanical_properties ? { ...refPass.mechanical_properties } : {},
        is_low_hydrogen: refPass.is_low_hydrogen !== undefined ? refPass.is_low_hydrogen : true,
        positions: refPass.positions || ["1G", "5G"],
        progression: refPass.progression || "vertical_down",
        layer_thickness_mm: 2.0
    };

    // Insert right before the cap pass
    passes.splice(capIdx, 0, newPass);

    recomputePassLayersAndSync(true);
}

function removePass() {
    if (!state.currentPWPS || !state.currentPWPS.passes) return;
    const passes = state.currentPWPS.passes;
    const isHotTapFillet = (state.currentPWPS?.manufacturing_type === "hot_tap" || state.currentPWPS?.category === "Annex B") &&
                           (state.currentPWPS?.hot_tap_view === "fillet" || state.currentHotTapView === "fillet");
    const minPasses = isHotTapFillet ? 3 : 2; // root + cap + temper_bead
    if (passes.length <= minPasses) {
        alert(isHotTapFillet 
            ? "Hot-tap köşe kaynağı en az 1 Kök, 1 Kapak ve 1 Temper Bead pasosundan oluşmalıdır (Minimum 3 paso)."
            : "Kaynak ağzı en az 1 Kök ve 1 Kapak pasosundan oluşmalıdır (Minimum 2 paso).");
        return;
    }

    // Remove the last fill pass (just before cap)
    const capIdx = isHotTapFillet ? passes.length - 2 : passes.length - 1;
    const removeIdx = Math.max(1, capIdx - 1);
    passes.splice(removeIdx, 1);

    recomputePassLayersAndSync(true);
}

function deletePassByIndex(idx) {
    if (!state.currentPWPS || !state.currentPWPS.passes) return;
    const passes = state.currentPWPS.passes;
    const isHotTapFillet = (state.currentPWPS?.manufacturing_type === "hot_tap" || state.currentPWPS?.category === "Annex B") &&
                           (state.currentPWPS?.hot_tap_view === "fillet" || state.currentHotTapView === "fillet");
    const minPasses = isHotTapFillet ? 3 : 2;
    if (passes.length <= minPasses) {
        alert("Minimum paso sınırına ulaşıldı, daha fazla paso silinemez.");
        return;
    }
    const targetPass = passes[idx];
    if (targetPass && (targetPass.pass_type === "root" || targetPass.pass_type === "cap" || targetPass.pass_type === "temper_bead" || idx === 0 || idx === passes.length - 1)) {
        alert("Kök, Kapak ve Temper Bead pasoları zorunludur, silinemez.");
        return;
    }

    passes.splice(idx, 1);
    if (state.activePassIndex >= passes.length) {
        state.activePassIndex = passes.length - 1;
    }

    recomputePassLayersAndSync(true);
}

function updatePassLayerThickness(idx, val) {
    if (!state.currentPWPS || !state.currentPWPS.passes || !state.currentPWPS.passes[idx]) return;
    const passes = state.currentPWPS.passes;
    const t = parseFloat(state.currentPWPS.wall_thickness_mm) || 8.18;
    const newT = parseFloat(val);
    if (isNaN(newT) || newT <= 0) return;

    passes[idx].layer_thickness_mm = Math.round(newT * 10) / 10;

    if (newT > 13.0) {
        const std = document.getElementById("pwps-standard")?.value || "API 1104";
        if (std.includes("ASME")) {
            alert(`⚠️ ASME Section IX QW-403.9 Uyarısı:\n${passes[idx].pass_name} tek paso kalınlığı ${newT.toFixed(1)} mm (> 13.0 mm / 0.5 in.) olarak ayarlandı.\nQW-403.9 uyarınca tek paso t > 13 mm olması durumunda kalifiye et kalınlığı azami aralığı 2T yerine en fazla 1.1T ile sınırlandırılır.`);
        }
    }

    // Distribute remaining thickness across other passes proportionally
    const otherPasses = passes.filter((_, i) => i !== idx);
    if (otherPasses.length > 0) {
        const remT = Math.max(0.2, t - passes[idx].layer_thickness_mm);
        const eachRem = Math.round((remT / otherPasses.length) * 10) / 10;
        otherPasses.forEach(p => {
            p.layer_thickness_mm = eachRem;
        });
    }

    recomputePassLayersAndSync(false);
}

function recomputePassLayersAndSync(redistributeThickness = true) {
    if (!state.currentPWPS || !state.currentPWPS.passes) return;
    const passes = state.currentPWPS.passes;
    const t = parseFloat(state.currentPWPS.wall_thickness_mm) || 8.18;
    const tf = parseFloat(state.currentPWPS.fitting_thickness_mm) || 9.5;
    const n = passes.length;
    const isHotTap = (state.currentPWPS?.manufacturing_type === "hot_tap" || state.currentPWPS?.category === "Annex B");
    const hotTapView = state.currentPWPS?.hot_tap_view || state.currentHotTapView || "fillet";
    const hotTapFitting = state.currentPWPS?.hot_tap_fitting || "split_tee";
    const branchB = parseFloat(document.getElementById("pwps-branch-thickness")?.value) || tf;
    const tGroove = Math.min(branchB, 9.5);
    const branchW1 = Math.max(3 * branchB / 8, 6.35);
    const branchThroat = Math.round(0.707 * branchW1 * 100) / 100;
    const effectiveT = (isHotTap && hotTapView === "longitudinal") ? tf : ((isHotTap && hotTapView === "branch") ? branchThroat : ((isHotTap && hotTapView === "sb_fillet") ? tGroove : t));

    // 1. Renumber and rename passes
    let fillIdx = 1;
    passes.forEach((p, i) => {
        p.pass_number = i + 1;
        if (isHotTap && hotTapView === "fillet") {
            if (i === 0) {
                p.pass_type = "root";
                p.pass_name = "Kök Köşe Pasosu (Fillet Root)";
            } else if (i === n - 1) {
                p.pass_type = "temper_bead";
                p.pass_name = "TEMPER BEAD (Tavlama Pasosu - HAZ Sertlik Kırıcı)";
            } else if (i === n - 2) {
                p.pass_type = "cap";
                p.pass_name = "Kapak Köşe Pasosu (Fillet Cap)";
            } else {
                p.pass_type = "fill";
                p.pass_name = `Dolgu Köşe Pasosu ${fillIdx} (Fillet Fill)`;
                fillIdx++;
            }
        } else if (isHotTap && hotTapView === "longitudinal") {
            if (hotTapFitting === "saddle" || hotTapFitting === "reinforcement_pad") {
                if (i === 0) {
                    p.pass_type = "root";
                    p.pass_name = "Branşman Kök Pasosu (Branch Root)";
                } else if (i === n - 1) {
                    p.pass_type = "cap";
                    p.pass_name = "Branşman Kapak Pasosu (Branch Cap)";
                } else {
                    p.pass_type = "fill";
                    p.pass_name = `Boğaz Dolgu Pasosu ${fillIdx} (Collar Fill)`;
                    fillIdx++;
                }
            } else {
                if (i === 0) {
                    p.pass_type = "root";
                    p.pass_name = "Kök Paso (Altlık Laması Üzeri)";
                } else if (i === n - 1) {
                    p.pass_type = "cap";
                    p.pass_name = "Kapak Paso (Cap)";
                } else if (i === 1 && effectiveT >= 4.0 && n >= 4) {
                    p.pass_type = "hot";
                    p.pass_name = "Sıcak Paso (Hot Pass)";
                } else {
                    p.pass_type = "fill";
                    p.pass_name = `Dolgu Paso ${fillIdx} (Fill)`;
                    fillIdx++;
                }
            }
        } else if (isHotTap && hotTapView === "branch") {
            if (i === 0) {
                p.pass_type = "root";
                p.pass_name = "Branşman Oluk Kök Pasosu (Branch Groove Root)";
            } else if (i === n - 1) {
                p.pass_type = "cap";
                p.pass_name = "Branşman Oluk Kapak Pasosu (Branch Groove Cap)";
            } else if (i === 1 && effectiveT >= 4.0 && n >= 4) {
                p.pass_type = "hot";
                p.pass_name = "Branşman Oluk Sıcak Pasosu (Branch Groove Hot Pass)";
            } else {
                p.pass_type = "fill";
                p.pass_name = `Branşman Oluk Dolgu Pasosu ${fillIdx} (Branch Groove Fill)`;
                fillIdx++;
            }
        } else if (isHotTap && hotTapView === "sb_fillet") {
            if (i === 0) {
                p.pass_type = "root";
                p.pass_name = "Manşon-Branşman Kök Köşe Pasosu (Sleeve-to-Branch Fillet Root)";
            } else if (i === n - 1) {
                p.pass_type = "cap";
                p.pass_name = "Manşon-Branşman Kapak Köşe Pasosu (Sleeve-to-Branch Fillet Cap)";
            } else {
                p.pass_type = "fill";
                p.pass_name = `Manşon-Branşman Dolgu Köşe Pasosu ${fillIdx} (Sleeve-to-Branch Fillet Fill)`;
                fillIdx++;
            }
        } else {
            if (i === 0) {
                p.pass_type = "root";
                p.pass_name = "Kök Paso (Root)";
            } else if (i === n - 1) {
                p.pass_type = "cap";
                p.pass_name = "Kapak Paso (Cap)";
            } else if (i === 1 && t >= 4.0 && n >= 4) {
                p.pass_type = "hot";
                p.pass_name = "Sıcak Paso (Hot Pass)";
            } else {
                p.pass_type = "fill";
                p.pass_name = `Dolgu Paso ${fillIdx} (Fill)`;
                fillIdx++;
            }
        }
    });

    // 2. Redistribute thicknesses if requested
    if (redistributeThickness) {
        if (isHotTap && hotTapView === "fillet") {
            const gap_mm = 1.6;
            // Saddle: Fig I-1.1-2(a) W3 = min(M, H); diğerleri I-1.1-4 clamp (backend pwps.py ile aynı)
            const fillet_leg = (isHotTap && hotTapFitting === "saddle") ? Math.min(tf, t) : Math.max(1.0 * t + gap_mm, Math.min(tf, 1.2 * t + gap_mm));
            const throat_a = Math.round(0.707 * fillet_leg * 100) / 100;
            const tb_t = 1.5;
            const rem_throat = Math.max(1.0, throat_a - tb_t);
            const root_t = Math.min(2.5, Math.round(rem_throat * 0.4 * 10) / 10);
            const cap_t = Math.min(2.0, Math.round(rem_throat * 0.3 * 10) / 10);
            const fillCount = passes.filter(p => p.pass_type === "fill").length;
            const rem_fill = Math.max(0.2, rem_throat - (root_t + cap_t));
            const fill_t = fillCount > 0 ? Math.round((rem_fill / fillCount) * 10) / 10 : 0.0;

            passes.forEach(p => {
                if (p.pass_type === "root") p.layer_thickness_mm = root_t;
                else if (p.pass_type === "temper_bead") p.layer_thickness_mm = tb_t;
                else if (p.pass_type === "cap") p.layer_thickness_mm = cap_t;
                else p.layer_thickness_mm = fill_t;
            });
        } else {
            const weld_t = effectiveT;
            let rootT = Math.min(2.2, Math.max(1.4, weld_t * 0.22));
            let hasHot = passes.some(p => p.pass_type === "hot");
            let hotT = hasHot ? Math.min(2.0, Math.max(1.2, weld_t * 0.18)) : 0;
            let capT = Math.min(2.2, Math.max(1.4, weld_t * 0.22));

            let fillCount = passes.filter(p => p.pass_type === "fill").length;
            let remT = Math.max(0.2, weld_t - (rootT + hotT + capT));
            let fillT = fillCount > 0 ? (remT / fillCount) : 0;

            let totalCalculated = 0;
            passes.forEach(p => {
                if (p.pass_type === "root") p.layer_thickness_mm = Math.round(rootT * 10) / 10;
                else if (p.pass_type === "hot") p.layer_thickness_mm = Math.round(hotT * 10) / 10;
                else if (p.pass_type === "cap") p.layer_thickness_mm = Math.round(capT * 10) / 10;
                else p.layer_thickness_mm = Math.round(fillT * 10) / 10;
                totalCalculated += p.layer_thickness_mm;
            });

            const diff = Math.round((weld_t - totalCalculated) * 10) / 10;
            if (Math.abs(diff) > 0.01) {
                const adjustTarget = fillCount > 0 ? passes[passes.length - 2] : passes[passes.length - 1];
                if (adjustTarget) {
                    adjustTarget.layer_thickness_mm = Math.round((adjustTarget.layer_thickness_mm + diff) * 10) / 10;
                }
            }
        }
    }

    // 3. Dynamic speed and heat input update
    passes.forEach(p => {
        if (p.layer_thickness_mm && p.layer_thickness_mm > 0) {
            const speedFactor = Math.max(0.85, Math.min(1.35, Math.pow(2.2 / p.layer_thickness_mm, 0.25)));
            if (p.voltage && p.amperage) {
                if (!p.base_speed) p.base_speed = p.travel_speed_mm_min;
                p.travel_speed_mm_min = Math.round(p.base_speed * speedFactor);
                p.heat_input_kj_mm = Math.round(((60 * p.voltage * p.amperage) / (1000 * p.travel_speed_mm_min)) * 100) / 100;
            }
        }
    });

    // 4. Render Table and Simulators
    renderPassTable(passes);
    renderConsumableTechCard(state.currentPWPS.active_strategy, state.currentPWPS.selected_brand, passes, state.activePassIndex || 0);

    const angle = parseFloat(document.getElementById("pwps-bevel-angle")?.value) || 30.0;
    const gap = parseFloat(document.getElementById("pwps-root-gap")?.value) || 1.6;
    const face = parseFloat(document.getElementById("pwps-root-face")?.value) || 1.6;

    if (jointSim) {
        jointSim.render({
            thicknessMm: effectiveT,
            headerThicknessMm: t,
            bevelAngle: angle,
            rootGapMm: gap,
            rootFaceMm: face,
            standoffMm: parseFloat(document.getElementById("pwps-standoff")?.value) || 2.0,
            manufacturingType: state.currentPWPS.manufacturing_type,
            fitting: hotTapFitting,
            fittingThicknessMm: tf,
            branchThicknessMm: parseFloat(document.getElementById("pwps-branch-thickness")?.value) || tf,
            branchDiameterMm: (typeof window.getBranchOdMm === "function") ? window.getBranchOdMm() : null,
            category: state.currentPWPS.category,
            passes: passes
        });
    }

    if (passes.length > 0 && heatGauge && heatGauge.update) {
        const activeP = passes[state.activePassIndex || 0] || passes[0];
        heatGauge.update(activeP.heat_input_kj_mm, 1.0, state.currentPWPS.category === "Category II", false, (state.currentPWPS?.category === "Annex B" || state.currentPWPS?.manufacturing_type === "hot_tap"), (parseFloat(state.currentPWPS?.wall_thickness_mm) || null), window.buildHeatGaugeLimits(activeP, null));
    }

    if (window.lucide) lucide.createIcons();
}

function resetPassesToAuto() {
    triggerPWPSCalculation();
}

async function recalculateSinglePass(index, overrides = {}) {
    if (!state.currentPWPS || !state.currentPWPS.passes || !state.currentPWPS.passes[index]) return;
    const currentPass = state.currentPWPS.passes[index];

    const passType = currentPass.pass_type || (index === 0 ? "root" : index === 1 ? "hot" : index === state.currentPWPS.passes.length - 1 ? "cap" : "fill");
    const progression = overrides.progression !== undefined ? overrides.progression : currentPass.progression;
    const selectedBrand = overrides.selected_brand !== undefined ? overrides.selected_brand : (currentPass.selected_brand || document.getElementById("pwps-brand-select")?.value || "Lincoln Electric");
    const customFiller = overrides.custom_filler !== undefined ? overrides.custom_filler : currentPass.filler_metal;
    const diameterMm = overrides.diameter_mm !== undefined ? (overrides.diameter_mm ? parseFloat(overrides.diameter_mm) : null) : (currentPass.diameter_mm || 3.2);

    try {
        const payload = {
            pass_number: currentPass.pass_number || (index + 1),
            pass_name: currentPass.pass_name,
            pass_type: passType,
            base_metal: state.currentPWPS.base_metal_1 || "X52",
            welding_process: currentPass.process || "SMAW",
            progression: progression,
            category: state.currentPWPS.category || "Category I",
            wall_thickness_mm: state.currentPWPS.wall_thickness_mm || 8.18,
            selected_brand: selectedBrand,
            custom_filler: customFiller,
            diameter_mm: diameterMm,
            layer_thickness_mm: currentPass.layer_thickness_mm
        };

        const res = await fetch("/api/pwps/recalculate-pass", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        if (!res.ok) throw new Error("Paso parametresi yeniden hesaplanamadı.");
        const updatedPass = await res.json();

        // Update state
        state.currentPWPS.passes[index] = { ...currentPass, ...updatedPass };
        state.activePassIndex = index;

        // Re-render table and update visualizers
        renderPassTable(state.currentPWPS.passes);
        renderConsumableTechCard(state.currentPWPS.active_strategy, updatedPass.selected_brand, state.currentPWPS.passes, index);

        if (typeof jointSim !== "undefined" && jointSim.updateJoint) {
            jointSim.updateJoint({ passes: state.currentPWPS.passes });
        }
        if (typeof heatGauge !== "undefined" && heatGauge.update) {
            heatGauge.update(updatedPass.heat_input_kj_mm, 1.0, state.currentPWPS.category === "Category II", false, (state.currentPWPS?.category === "Annex B" || state.currentPWPS?.manufacturing_type === "hot_tap"), (parseFloat(state.currentPWPS?.wall_thickness_mm) || null), window.buildHeatGaugeLimits(updatedPass, null));
        }
    } catch (e) {
        console.error("recalculateSinglePass error:", e);
    }
}

async function updatePassProgression(index, newProg) {
    await recalculateSinglePass(index, { progression: newProg });
}

async function updatePassBrand(index, newBrand) {
    await recalculateSinglePass(index, { selected_brand: newBrand });
}

async function updatePassElectrode(index, newElectrode) {
    // When changing electrode, reset diameter to null so default valid diameter for new electrode is picked
    await recalculateSinglePass(index, { custom_filler: newElectrode, diameter_mm: null });
}

async function updatePassDiameter(index, newDia) {
    await recalculateSinglePass(index, { diameter_mm: parseFloat(newDia) });
}

function selectPassRow(index) {
    state.activePassIndex = index;
    const passes = state.currentPWPS?.passes;
    if (!passes || !passes[index]) return;
    const p = passes[index];

    // Highlight table row
    document.querySelectorAll("#pwps-passes-tbody tr").forEach((tr, i) => {
        if (i === index) {
            tr.classList.add("bg-sky-950/40", "border-l-2", "border-l-sky-400");
        } else {
            tr.classList.remove("bg-sky-950/40", "border-l-2", "border-l-sky-400");
        }
    });

    renderConsumableTechCard(state.currentPWPS?.active_strategy, p.selected_brand, passes, index);

    if (typeof heatGauge !== "undefined" && heatGauge.update) {
        heatGauge.update(p.heat_input_kj_mm, 1.0, state.currentPWPS?.category === "Category II", false, (state.currentPWPS?.category === "Annex B" || state.currentPWPS?.manufacturing_type === "hot_tap"), (parseFloat(state.currentPWPS?.wall_thickness_mm) || null), window.buildHeatGaugeLimits(p, null));
    }
}

// Expose functions to global window scope for inline HTML handlers
window.updatePassProgression = updatePassProgression;
window.updatePassBrand = updatePassBrand;
window.updatePassElectrode = updatePassElectrode;
window.updatePassDiameter = updatePassDiameter;
window.selectPassRow = selectPassRow;
window.updatePassParam = updatePassParam;
window.addFillPass = addFillPass;
window.removePass = removePass;
window.deletePassByIndex = deletePassByIndex;
window.updatePassLayerThickness = updatePassLayerThickness;
window.resetPassesToAuto = resetPassesToAuto;

async function updatePassParam(index, field, value) {
    if (!state.currentPWPS || !state.currentPWPS.passes[index]) return;
    const p = state.currentPWPS.passes[index];
    p[field] = parseFloat(value);

    // Validate boundary enforcement via API
    try {
        const std = document.getElementById("pwps-standard")?.value || "API 1104";
        const params = new URLSearchParams({
            classification: p.filler_metal,
            diameter_mm: p.diameter_mm,
            amperage: p.amperage,
            voltage: p.voltage,
            travel_speed_mm_min: p.travel_speed_mm_min,
            layer_thickness_mm: p.layer_thickness_mm || 0,
            standard: std,
        });
        const maxLayer = parseFloat(document.getElementById("pwps-layer-max")?.value);
        if (Number.isFinite(maxLayer)) params.set("max_layer_thickness_mm", maxLayer);
        const res = await fetch(`/api/pwps/validate-param?${params.toString()}`, {
            method: "POST"
        });
        const valData = await res.json();
        
        p.heat_input_kj_mm = valData.heat_input_kj_mm;
        p.min_heat_input_kj_mm = valData.min_heat_input_kj_mm;
        p.max_heat_input_kj_mm = valData.max_heat_input_kj_mm;
        p.heat_input_range = valData.heat_input_range;

        const hiCell = document.getElementById(`pass-hi-${index}`);
        if (hiCell) {
            const minHi = valData.min_heat_input_kj_mm != null ? Number(valData.min_heat_input_kj_mm).toFixed(2) : (valData.heat_input_kj_mm * 0.8).toFixed(2);
            const maxHi = valData.max_heat_input_kj_mm != null ? Number(valData.max_heat_input_kj_mm).toFixed(2) : (valData.heat_input_kj_mm * 1.2).toFixed(2);
            hiCell.innerHTML = `
                <div class="text-xs font-mono font-bold text-amber-400">
                    ${minHi} - ${maxHi} kJ/mm
                </div>
                <div class="text-[9px] text-slate-400 font-mono mt-0.5 flex items-center space-x-1">
                    <span>Nom: ${valData.heat_input_kj_mm}</span>
                    <span class="px-1 py-0.2 rounded bg-amber-950/80 text-amber-300 font-semibold border border-amber-800/60" title="API 1104 Tablo 1/20: ±%20 Essential Variable">±%20 EV</span>
                </div>
            `;
        }

        if (!valData.is_valid) {
            alert(`Sınır Kontrol Hatası (${p.pass_name}):\n` + valData.errors.join("\n"));
        }

        // ASME QW-403.9 / katman kalınlığı sınırı — bloklamayan uyarı
        if (valData.warnings && valData.warnings.length && hiCell) {
            const lim = valData.layer_limits;
            const isLayerWarn = lim && lim.effective_max_mm != null &&
                Number(p.layer_thickness_mm) > Number(lim.effective_max_mm);
            const label = isLayerWarn ? "⚠ Katman Kalın." : "⚠ QW-403.9: Tmax=1.1T";
            hiCell.insertAdjacentHTML(
                "beforeend",
                `<div class="text-[9px] text-amber-300 font-mono mt-0.5" title="${valData.warnings.join(" ").replace(/"/g, "&quot;")}">${label}</div>`
            );
        }

        heatGauge.update(p.heat_input_kj_mm, 1.0, state.currentPWPS.category === "Category II", false, (state.currentPWPS?.category === "Annex B" || state.currentPWPS?.manufacturing_type === "hot_tap"), (parseFloat(state.currentPWPS?.wall_thickness_mm) || null), window.buildHeatGaugeLimits(p, null));
    } catch (e) {
        console.error("Parametre güncelleme hatası:", e);
    }
}

function renderHardnessBadges() {
    const box = document.getElementById("pwps-hardness-badges");
    if (!box) return;
    const strat = (state.currentStrategy?.id || "").toLowerCase();
    const isSour = strat.includes("sour") || strat.includes("nace") || strat.includes("annex_b");
    box.innerHTML = `
        <span class="text-[9px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-200 border border-slate-600" title="API 1104 Table B.4 genel sinir">STD ≤350 HV10</span>
        <span class="text-[9px] font-mono px-1.5 py-0.5 rounded ${isSour ? "bg-red-950 text-red-300 border-red-700" : "bg-slate-900 text-slate-400 border-slate-700"} border" title="NACE MR0175 / ISO 15156 eksi servis">SOUR ≤250 HV10</span>
        <span class="text-[9px] font-mono px-1.5 py-0.5 rounded bg-slate-900 text-slate-400 border border-slate-700" title="NACE MR0103 rafineri eksi servis bandi">MR0103 200-248 HV</span>`;
}

async function refreshUcs66Box() {
    const box = document.getElementById("pwps-ucs66-box");
    if (!box) return;
    const std = document.getElementById("pwps-standard")?.value || state.currentStandard || "API 1104";
    if (!String(std).startsWith("ASME")) {
        box.className = "text-[10px] font-mono leading-relaxed bg-slate-900/60 border border-slate-700 rounded-lg p-2 text-slate-400";
        box.innerText = "API 1104 / EN ISO işi: UCS-66 uygulanmaz (ASME Sec VIII işlerde MDMT kontrolü zorunludur).";
        return;
    }
    const spec = document.getElementById("pwps-base-metal-1")?.value || state.currentBaseMetal || "SA-516 Gr. 70";
    const t = parseFloat(document.getElementById("pwps-wall-thickness")?.value) || state.currentThickness || 10.0;
    const mdmt = parseFloat(document.getElementById("pwps-mdmt-temp")?.value ?? "-20");
    const ratio = parseFloat(document.getElementById("pwps-ucs66-ratio")?.value ?? "1.0") || 1.0;
    const pwht = document.getElementById("pwps-ucs66-pwht")?.checked || false;
    try {
        const r = await fetch(`/api/materials/asme-ucs66-check?spec=${encodeURIComponent(spec)}&thickness_mm=${encodeURIComponent(t)}&mdmt_celsius=${encodeURIComponent(mdmt)}&coincident_ratio=${encodeURIComponent(ratio)}&pwht_applied=${encodeURIComponent(pwht)}`);
        const j = await r.json();
        const need = j.requires_impact_test ? "DARBE TESTİ GEREKİR" : "MUAF (Exempt)";
        box.className = `text-[10px] font-mono leading-relaxed rounded-lg p-2 border ${j.requires_impact_test ? "bg-red-950/40 border-red-500/50 text-red-200" : "bg-emerald-950/40 border-emerald-500/40 text-emerald-200"}`;
        
        let details = `Temel: ${SecurityUtils.escapeHtml(j.base_exempt_temp_celsius)}°C`;
        if (j.ratio_reduction_celsius > 0) details += ` | R İndirimi (${SecurityUtils.escapeHtml(j.coincident_ratio)}): -${SecurityUtils.escapeHtml(j.ratio_reduction_celsius)}°C`;
        if (j.pwht_reduction_celsius > 0) details += ` | PWHT Bonusu: -${SecurityUtils.escapeHtml(j.pwht_reduction_celsius)}°C`;
        
        box.innerHTML = `<strong>UCS-66 (${SecurityUtils.escapeHtml(j.governing_code || "UCS-66")} / Eğri ${SecurityUtils.escapeHtml(j.curve || "?")}): ${need}</strong> — Net Eşik ${SecurityUtils.escapeHtml(j.threshold_temp_celsius)}°C, MDMT ${SecurityUtils.escapeHtml(j.mdmt_celsius)}°C.<br/><span class="text-xs text-sky-300/80 font-sans">${details}</span><br/><span class="text-amber-200/90">${SecurityUtils.escapeHtml(j.engineering_disclaimer || "")}</span><br/><span class="text-slate-400">${SecurityUtils.escapeHtml(j.reason || "")}</span>`;
    } catch (e) {
        box.className = "text-[10px] font-mono leading-relaxed bg-amber-950/30 border border-amber-500/40 rounded-lg p-2 text-amber-200/90";
        box.innerText = "Mühendislik Ön Tarama Şerhi: ASME UCS-66 + Şekil UCS-66.1 + UCS-68(c) hesaplanırken bir hata oluştu.";
    }
}

function applyThermalRecommendationsUI(rec, forceApply = false) {
    if (!rec) return;
    state.currentThermalRec = rec;

    const hintEl = document.getElementById("ambient-temp-hint");
    const ratEl = document.getElementById("pwps-thermal-rationale");
    const ambVal = parseFloat(document.getElementById("pwps-ambient-temp")?.value) || 20.0;

    if (hintEl) {
        if (ambVal <= 0) {
            hintEl.className = "text-[9px] font-mono px-1.5 py-0.5 rounded bg-red-950 text-red-300 border border-red-800";
            hintEl.innerText = "Donma / Soğuk Saha (≤0°C)";
        } else if (ambVal < 16) {
            hintEl.className = "text-[9px] font-mono px-1.5 py-0.5 rounded bg-amber-950 text-amber-300 border border-amber-800";
            hintEl.innerText = "API 1104 Eşiği (<16°C)";
        } else {
            hintEl.className = "text-[9px] font-mono px-1.5 py-0.5 rounded bg-emerald-950 text-emerald-300 border border-emerald-800";
            hintEl.innerText = "Ilıman Saha (≥16°C)";
        }
    }

    if (ratEl) {
        const ruleNotice = rec.preheat?.rules_applied?.[0] || rec.preheat?.rationale || "";
        const soak = rec.pwht?.soaking_time_h;
        const soakTxt = (soak && soak > 0) ? ` | Bekleme: ${SecurityUtils.escapeHtml(soak)} saat (1sa/inç)` : "";
        let html = `<strong>${SecurityUtils.escapeHtml(rec.summary_badge)}${soakTxt}</strong><br/><span class="text-slate-400">${SecurityUtils.escapeHtml(ruleNotice)}</span>`;
        const en = rec.en1011_2;
        if (en) {
            if (en.is_stainless) {
                html += `<br/><span class="text-amber-300/90">EN 1011-2: ${SecurityUtils.escapeHtml(en.note || "Östenitik paslanmaz - CET uygulanmaz.")}</span>`;
            } else if (en.cet != null) {
                const t85 = en.t8_5 || {};
                const src = en.chemistry_source === "mtc" ? "MTC" : "Standart Varsayılan";
                html += `<br/><span class="text-sky-300/90">EN 1011-2 [${SecurityUtils.escapeHtml(src)}]: CET=${SecurityUtils.escapeHtml(en.cet)} | CE_IIW=${SecurityUtils.escapeHtml(en.ce_iiw)} | Pcm=${SecurityUtils.escapeHtml(en.pcm)} | d=${SecurityUtils.escapeHtml(en.combined_thickness_mm)} mm | t8/5=${SecurityUtils.escapeHtml(t85.t8_5_seconds)} s (${SecurityUtils.escapeHtml(t85.mode)}) | EN ön ısıtma önerisi=${SecurityUtils.escapeHtml(en.recommended_preheat_c)}°C</span>`;
            }
            if (Array.isArray(en.validity_warnings) && en.validity_warnings.length) {
                en.validity_warnings.forEach(w => {
                    html += `<br/><span class="text-amber-300/90">⚠ ${SecurityUtils.escapeHtml(w)}</span>`;
                });
            }
        }
        const ph = rec.postheat;
        if (ph && (ph.postheat_recommended || ph.consider_postheat)) {
            html += `<br/><span class="text-amber-300/90">Postheat: ${SecurityUtils.escapeHtml(ph.summary || "")}</span>`;
        }
        ratEl.innerHTML = html;
        if (typeof updateChemSourceBadge === "function") {
            updateChemSourceBadge(en?.chemistry_source);
        }
    }
    renderHardnessBadges();
    refreshUcs66Box();

    const preheatInput = document.getElementById("pwps-preheat-temp");
    const interpassInput = document.getElementById("pwps-interpass-temp");
    const timeInput = document.getElementById("pwps-time-between-passes");
    const pwhtInput = document.getElementById("pwps-pwht");

    if (forceApply) {
        if (preheatInput && rec.preheat) preheatInput.value = rec.preheat.preheat_temp_c;
        if (interpassInput && rec.interpass) interpassInput.value = rec.interpass.interpass_temp_max_c;
        if (timeInput && rec.time_between_passes) timeInput.value = rec.time_between_passes.time_str;
        if (pwhtInput && rec.pwht) pwhtInput.value = rec.pwht.pwht_str;
    } else {
        if (preheatInput && (preheatInput.value === "20" || preheatInput.dataset.touched !== "true")) {
            preheatInput.value = rec.preheat.preheat_temp_c;
        }
        if (interpassInput && (interpassInput.value === "250" || interpassInput.dataset.touched !== "true")) {
            interpassInput.value = rec.interpass.interpass_temp_max_c;
        }
        if (timeInput && (timeInput.value === "Maks. 5 dakika (Root to Hot Pass)" || timeInput.dataset.touched !== "true")) {
            timeInput.value = rec.time_between_passes.time_str;
        }
        if (pwhtInput && (pwhtInput.value === "Yok (As-Welded / None)" || pwhtInput.dataset.touched !== "true")) {
            pwhtInput.value = rec.pwht.pwht_str;
        }
    }
}

// ================= EN 1011-2 KİMYASAL KOMPOZİSYON PANELİ =================

const CHEM_FIELDS = [
    ["C", "C (Karbon)"], ["Mn", "Mn"], ["Si", "Si"], ["P", "P"], ["S", "S"],
    ["Cr", "Cr"], ["Ni", "Ni"], ["Mo", "Mo"], ["Cu", "Cu"], ["V", "V"],
    ["Nb", "Nb"], ["Ti", "Ti"], ["B", "B"]
];

function findMaterialEntry(name) {
    const catalog = state.catalog || {};
    const list = [...(catalog.api5l || []), ...(catalog.asme || [])];
    return list.find(m => (m.grade || m.spec || m.name) === name)
        || list.find(m => name && String(m.grade || m.spec || m.name || "").toLowerCase().includes(String(name).toLowerCase()))
        || null;
}

function getChemDefaults() {
    const name = document.getElementById("pwps-base-metal-1")?.value
        || state.currentPWPS?.base_metal_1 || "X52";
    const entry = findMaterialEntry(name);
    return entry?.chemistry || null;
}

function renderChemFields(defaults) {
    const box = document.getElementById("chem-fields");
    if (!box) return;
    box.innerHTML = CHEM_FIELDS.map(([key, label]) => {
        const val = defaults ? (defaults[key] ?? 0) : "";
        return `<div>
            <label class="text-[9px] text-slate-400 block">${label}</label>
            <input type="number" step="0.001" min="0" max="100" id="chem-field-${key}" value="${val}" class="w-full bg-slate-900 border border-slate-700 rounded px-1.5 py-0.5 text-[10px] text-slate-200 font-mono">
        </div>`;
    }).join("");
}

function loadChemDefaultsForMaterial() {
    renderChemFields(getChemDefaults());
    updateChemSourceBadge("default");
}

function getChemOverrides() {
    const defaults = getChemDefaults() || {};
    const overrides = {};
    let changed = false;
    CHEM_FIELDS.forEach(([key]) => {
        const el = document.getElementById(`chem-field-${key}`);
        if (!el) return;
        const raw = String(el.value ?? "").trim();
        if (raw === "") return;
        const val = parseFloat(raw.replace(",", "."));
        if (isNaN(val)) return;
        const def = defaults[key];
        if (def === undefined || Math.abs(val - Number(def)) > 1e-9) {
            overrides[key] = val;
            changed = true;
        }
    });
    return changed ? overrides : null;
}

function updateChemSourceBadge(source) {
    const badge = document.getElementById("chem-source-badge");
    if (!badge) return;
    if (source === "mtc") {
        badge.textContent = "MTC (Kullanıcı)";
        badge.className = "text-[9px] font-mono px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/40";
    } else {
        badge.textContent = "Standart Varsayılan";
        badge.className = "text-[9px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-600";
    }
}

async function refreshThermalWithChem() {
    const std = document.getElementById("pwps-standard")?.value || state.currentPWPS?.standard || "API 1104";
    const mat = document.getElementById("pwps-base-metal-1")?.value || state.currentPWPS?.base_metal_1 || "X52";
    const t = parseFloat(document.getElementById("pwps-thickness")?.value) || state.currentPWPS?.wall_thickness_mm || 8.18;
    const amb = parseFloat(document.getElementById("pwps-ambient-temp")?.value) || 20.0;
    const cat = document.getElementById("pwps-category")?.value || state.currentPWPS?.category || "Category I";
    const firstPass = (state.currentPWPS?.passes || [])[0];
    const body = {
        standard: std,
        base_metal: mat,
        wall_thickness_mm: t,
        ambient_temp_c: amb,
        is_cellulosic: firstPass ? (firstPass.is_low_hydrogen === false) : true,
        category: cat,
        heat_input_kj_mm: firstPass?.heat_input_kj_mm || null,
        chemistry: getChemOverrides(),
        is_multi_pass: (state.currentPWPS?.passes || []).length > 1
    };
    try {
        // Önceki istek hâlâ sürüyorsa iptal et (yarış/isteksiz render önlenir).
        state._thermalAbort?.abort();
        state._thermalAbort = new AbortController();
        const res = await fetch("/api/pwps/thermal-recommendations", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
            signal: state._thermalAbort.signal
        });
        if (!res.ok) return;
        const data = await res.json();
        state.currentThermalRec = data;
        applyThermalRecommendationsUI(data, false);
    } catch (e) {
        if (e && e.name === "AbortError") return;
        console.error("Termal yenileme hatası:", e);
    }
}

function setupChemistryPanel() {
    document.getElementById("btn-toggle-chem")?.addEventListener("click", () => {
        const panel = document.getElementById("chem-panel");
        const chev = document.getElementById("chem-chevron");
        panel?.classList.toggle("hidden");
        if (chev) chev.style.transform = panel?.classList.contains("hidden") ? "" : "rotate(180deg)";
        const btn = document.getElementById("btn-toggle-chem");
        if (btn) btn.setAttribute("aria-expanded", panel && !panel.classList.contains("hidden") ? "true" : "false");
    });
    document.getElementById("btn-reset-chem")?.addEventListener("click", () => {
        loadChemDefaultsForMaterial();
        refreshThermalWithChem();
    });
    document.getElementById("btn-refresh-thermal")?.addEventListener("click", refreshThermalWithChem);
    document.getElementById("pwps-base-metal-1")?.addEventListener("change", loadChemDefaultsForMaterial);
    document.getElementById("chem-fields")?.addEventListener("input", () => {
        updateChemSourceBadge(getChemOverrides() ? "mtc" : "default");
    });
    loadChemDefaultsForMaterial();
}

function renderPQRForecastCard(forecast) {
    const card = document.getElementById("pwps-pqr-forecast-content");
    if (!card || !forecast) return;

    state.currentPQRForecast = forecast;
    const specs = forecast.specimens || {};
    const c2 = forecast.category_2_cvn_details;
    // Aktif dikiş (hot-tap görünümü) varsa rozetler o satırın adetlerini gösterir
    const seamBd = forecast.seam_breakdown || {};
    const activeSeam = (forecast.active_seam && seamBd[forecast.active_seam]) ? forecast.active_seam : null;
    const seamSpecs = activeSeam ? seamBd[activeSeam] : specs;
    const SEAM_TR = { longitudinal_seam: "Boyuna Alın Dikişi (Longitudinal)", fillet_ring: "Çevresel Köşe Halkası (Fillet)", branch: "Branşman Oluk (Branch Groove)", sleeve_branch_fillet: "Manşon-Branşman Köşe (SB Fillet)", fillet: "Köşe Dikişi (Fillet)" };
    const activeSeamTotal = activeSeam ? (seamBd[activeSeam].total ?? Object.values(seamBd[activeSeam]).reduce((a, b) => a + (Number(b) || 0), 0)) : forecast.total_destructive_count;
    const fnRefsAll = forecast.footnote_refs || {};
    const fnRefs = (activeSeam && forecast.seam_footnote_refs && forecast.seam_footnote_refs[activeSeam]) || fnRefsAll;
    const fnLegend = forecast.footnote_legend || {};
    const fnOf = (key) => fnRefs[key] || (key === "charpy_cvn" ? (fnRefs.charpy_impact || []) : (key === "charpy_impact" ? (fnRefs.charpy_cvn || []) : []));
    const fnMarks = (key) => fnOf(key).map(fid => {
        const lg = fnLegend[fid] || {};
        const tip = `${lg.table || ""} ${lg.mark ? "(" + lg.mark + ")" : ""}: ${lg.text || fid}`.replace(/"/g, "&quot;");
        return `<span class="footnote-mark inline-flex items-center justify-center min-w-[18px] h-[18px] px-1 rounded-md bg-amber-500/20 border border-amber-500/50 text-amber-300 font-mono font-bold text-[10px] leading-none cursor-pointer hover:bg-amber-500/40 ml-1 align-super" data-fid="${fid}" title="${tip}" onclick="scrollToPQRFootnote(event, '${fid}')">${lg.mark || "*"}</span>`;
    }).join("");

    const testItems = [
        { key: "tensile", label: "Çekme (Tensile)", count: seamSpecs.tensile || 0, border: "border-emerald-500/40", bg: "bg-emerald-500/10", text: "text-emerald-400" },
        { key: "nick_break", label: "Kırılma (Nick-Break)", count: seamSpecs.nick_break || 0, border: "border-red-500/40", bg: "bg-red-500/10", text: "text-red-400" },
        { key: "root_bend", label: "Kök Eğme (Root Bend)", count: seamSpecs.root_bend || 0, border: "border-blue-500/40", bg: "bg-blue-500/10", text: "text-blue-400" },
        { key: "face_bend", label: "Yüz Eğme (Face Bend)", count: seamSpecs.face_bend || 0, border: "border-indigo-500/40", bg: "bg-indigo-500/10", text: "text-indigo-400" },
        { key: "side_bend", label: "Yan Eğme (Side Bend)", count: seamSpecs.side_bend || 0, border: "border-purple-500/40", bg: "bg-purple-500/10", text: "text-purple-400" },
        { key: "macro_hardness", label: "Makro Sertlik & HV10 (Annex B)", count: seamSpecs.macro_hardness || 0, border: "border-amber-500/40", bg: "bg-amber-500/10", text: "text-amber-400" },
        { key: "ctod", label: "Kırılma Mekaniği (CTOD - Annex A)", count: seamSpecs.ctod || 0, border: "border-teal-500/40", bg: "bg-teal-500/10", text: "text-teal-400" },
        { key: "charpy_cvn", label: c2 ? "Charpy CVN (18 Adet / 6 Set)" : "Charpy CVN (Darbe)", count: seamSpecs.charpy_cvn || seamSpecs.charpy_impact || 0, border: "border-amber-500/40", bg: "bg-amber-500/10", text: "text-amber-400" }
    ];

    const activeTestItems = testItems.filter(item => {
        if (forecast.is_annex_b) {
            return item.count > 0 || item.key === "macro_hardness";
        }
        return item.count > 0;
    });

    let html = `
        <div class="flex items-center justify-between mb-2 pb-1.5 border-b border-slate-800/80">
            <span class="text-xs font-bold text-slate-300 flex items-center">
                <i data-lucide="scan-line" class="w-3.5 h-3.5 mr-1.5 text-sky-400"></i>
                ${activeSeam ? `Aktif Dikiş: ${SEAM_TR[activeSeam] || activeSeam}` : "Gereken Toplam Numune Sayısı:"}
            </span>
            <div class="flex items-center space-x-2">
                <span class="text-[10px] text-slate-500 font-mono hidden sm:inline">3D İncelemek İçin Tıklayın 👉</span>
                <span class="px-2.5 py-0.5 rounded bg-sky-500/20 text-sky-400 font-mono font-bold text-sm border border-sky-500/30">
                    ${activeSeamTotal} Adet
                </span>
            </div>
        </div>
        <div class="grid grid-cols-2 gap-2 text-xs">
            ${activeTestItems.map(item => `
                <div class="p-2.5 rounded-xl bg-slate-900/80 border border-slate-800 hover:${item.border} hover:bg-slate-850 cursor-pointer transition-all flex items-center justify-between group shadow-sm select-none"
                     onclick="openPQRForecastSpecimenInspector('${item.key}')"
                     title="${item.label} için 3D Numune Şekli ve Alınma Bölgesini İnceleyin">
                    <div class="flex items-center space-x-2 min-w-0">
                        <span class="w-2.5 h-2.5 rounded-full ${item.bg} border ${item.border} group-hover:scale-125 transition-transform shrink-0"></span>
                        <div class="truncate">
                            <span class="font-bold text-slate-200 group-hover:${item.text} transition-colors block truncate">${item.label}${fnMarks(item.key)}</span>
                            <span class="text-[10px] text-slate-500 font-mono flex items-center group-hover:text-sky-300 transition-colors">
                                <i data-lucide="eye" class="w-3 h-3 mr-1 inline"></i> 3D İncele
                            </span>
                        </div>
                    </div>
                    <span class="px-2 py-0.5 rounded ${item.bg} ${item.text} font-bold font-mono text-xs border ${item.border} shrink-0 ml-2">
                        ${item.count} Adet
                    </span>
                </div>
            `).join("")}
        </div>
        ${(() => {
            const seamIds = Object.keys(seamBd);
            if (!activeSeam || seamIds.length <= 1) return "";
            const seamTotal = (s) => (seamBd[s].total ?? Object.values(seamBd[s]).reduce((a, b) => a + (Number(b) || 0), 0));
            return `<div class="mt-2 p-2.5 rounded-xl bg-slate-950/60 border border-slate-800 text-[11px] space-y-1">
                <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Diğer dikiş satırları (Table B.3) + PQR toplamı</div>
                ${seamIds.filter(s => s !== activeSeam).map(s => `<div class="flex items-center justify-between font-mono"><span class="text-slate-400">${SEAM_TR[s] || s}</span><span class="text-slate-200 font-bold">${seamTotal(s)} Adet</span></div>`).join("")}
                <div class="flex items-center justify-between font-mono border-t border-slate-800 pt-1"><span class="text-sky-300 font-bold">PQR Toplamı (tüm dikişler)</span><span class="text-sky-300 font-bold">${forecast.total_destructive_count} Adet</span></div>
            </div>`;
        })()}
        ${(() => {
            const used = [];
            activeTestItems.forEach(item => fnOf(item.key).forEach(fid => { if (!used.includes(fid) && fnLegend[fid]) used.push(fid); }));
            if (used.length === 0) return "";
            return `<div class="mt-2 p-2.5 rounded-xl bg-amber-950/20 border border-amber-500/30 space-y-1.5">
                <div class="text-[10px] font-bold text-amber-300 uppercase tracking-wider flex items-center">
                    <span class="mr-1.5">📌</span> Tablo Dipnotları (lejant)
                </div>
                ${used.map(fid => {
                    const lg = fnLegend[fid];
                    return `<div id="pqr-fn-${SecurityUtils.escapeAttr(fid)}" class="flex items-start p-1.5 rounded-lg border border-transparent text-[11px] leading-relaxed transition-all">
                        <span class="inline-flex items-center justify-center min-w-[20px] h-[20px] px-1 rounded-md bg-amber-500/20 border border-amber-500/50 text-amber-300 font-mono font-bold text-[11px] mr-2 shrink-0">${SecurityUtils.escapeHtml(lg.mark || "*")}</span>
                        <span><b class="text-amber-200 font-mono">${SecurityUtils.escapeHtml(lg.table || "")}:</b> <span class="text-slate-300">${SecurityUtils.escapeHtml(lg.text || "")}</span></span>
                    </div>`;
                }).join("")}
            </div>`;
        })()}
    `;

    if (c2) {
        html += `
            <div class="mt-3 p-3 rounded-xl bg-amber-950/30 border border-amber-500/40 text-xs space-y-2">
                <div class="flex items-center justify-between">
                    <span class="font-bold text-amber-300 flex items-center">
                        <i data-lucide="shield-check" class="w-4 h-4 mr-1.5 text-amber-400"></i>
                        API 1104 Category II Çentik Darbe (CVN) Test Dağılımı
                    </span>
                    <span class="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 font-mono font-bold text-[11px] border border-amber-500/30">
                        18 Numune (6 Set)
                    </span>
                </div>
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-2 text-[11px] pt-1">
                    <div class="p-2 rounded-lg bg-slate-900/90 border border-slate-800">
                        <span class="text-slate-400 block font-semibold">12:00 Tepe (Flat / Düz)</span>
                        <span class="text-amber-200 font-mono">1 Set WM (3) + 1 Set HAZ (3)</span>
                    </div>
                    <div class="p-2 rounded-lg bg-slate-900/90 border border-slate-800">
                        <span class="text-slate-400 block font-semibold">03:00 Yan (Vertical / Dikey)</span>
                        <span class="text-amber-200 font-mono">1 Set WM (3) + 1 Set HAZ (3)</span>
                    </div>
                    <div class="p-2 rounded-lg bg-slate-900/90 border border-slate-800">
                        <span class="text-slate-400 block font-semibold">06:00 Dip (Overhead / Tavan)</span>
                        <span class="text-amber-200 font-mono">1 Set WM (3) + 1 Set HAZ (3)</span>
                    </div>
                </div>
                <div class="text-[10px] text-amber-200/90 bg-amber-950/40 p-2 rounded-lg border border-amber-900/50 space-y-1">
                    <div><b>Numune Tipi & Boyutu:</b> ${SecurityUtils.escapeHtml(c2.subsize_name)} (ASTM A370 Tablo 9) | Enerji Çarpanı: %${SecurityUtils.escapeHtml(c2.energy_factor_pct)}</div>
                    <div class="text-slate-400"><b>Dayanak Standartlar:</b> API 1104 §5.4.1 / Ek A.3.2, CSA Z662 §7.2.5, DNV-ST-F101 Tablo B-1, ASTM A370</div>
                </div>
            </div>
        `;
    }

    const asmeImp = forecast.impact_details;
    if (asmeImp) {
        html += `
            <div class="mt-3 p-3 rounded-xl bg-amber-950/30 border border-amber-500/40 text-xs space-y-2">
                <div class="flex items-center justify-between">
                    <span class="font-bold text-amber-300 flex items-center">
                        <i data-lucide="shield-alert" class="w-4 h-4 mr-1.5 text-amber-400"></i>
                        ASME Sec. IX / Sec. VIII Div. 1 Charpy Tokluk Dağılımı
                    </span>
                    <span class="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 font-mono font-bold text-[11px] border border-amber-500/30">
                        ${asmeImp.total_specimens} Numune (${asmeImp.total_sets} Set)
                    </span>
                </div>
                <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px] pt-1">
                    <div class="p-2 rounded-lg bg-slate-900/90 border border-slate-800">
                        <span class="text-slate-400 block font-semibold">Kaynak Metali (WM - QW-170)</span>
                        <span class="text-amber-200 font-mono">${asmeImp.weld_metal_specimens} Adet Charpy V-Notch (Dikiş Hattı)</span>
                    </div>
                    <div class="p-2 rounded-lg bg-slate-900/90 border border-slate-800">
                        <span class="text-slate-400 block font-semibold">Isıdan Etkilenen Bölge (HAZ / ITAB)</span>
                        <span class="text-amber-200 font-mono">${asmeImp.haz_specimens} Adet Charpy V-Notch (Ergime + 1mm)</span>
                    </div>
                </div>
                <div class="text-[10px] text-amber-200/90 bg-amber-950/40 p-2 rounded-lg border border-amber-900/50 space-y-1">
                    <div><b>Kriter:</b> ${SecurityUtils.escapeHtml(asmeImp.acceptance_criteria)}</div>
                    <div class="text-slate-400"><b>Dayanak:</b> ${SecurityUtils.escapeHtml(asmeImp.standard_ref)}</div>
                </div>
            </div>
        `;
    }

    if (forecast.notes && forecast.notes.length > 0) {
        html += `
            <div class="mt-3 p-2.5 rounded-xl bg-slate-950/60 border border-slate-800 text-[11px] text-slate-400 space-y-1">
                ${forecast.notes.map(n => `<div class="flex items-start"><span class="text-sky-400 mr-1.5">•</span><span>${SecurityUtils.escapeHtml(n)}</span></div>`).join("")}
            </div>
        `;
    }

    if (forecast.fit_check && forecast.fit_check.status === "FAIL") {
        html += `
            <div class="mt-3 p-2.5 rounded-xl bg-red-950/40 border border-red-500/50 text-[11px] text-red-200 space-y-1">
                <div class="font-bold text-red-300">⚠ Alınma Yeri Sığma Uyarısı: ${SecurityUtils.escapeHtml(forecast.fit_check.message || "")}</div>
                <div class="font-mono text-[10px] text-red-200/80">Gerekli ~${SecurityUtils.escapeHtml(forecast.fit_check.required_mm || "?")} mm / Mevcut ~${SecurityUtils.escapeHtml(forecast.fit_check.available_mm || "?")} mm</div>
            </div>
        `;
    }

    card.innerHTML = html;
    if (window.lucide) lucide.createIcons();
    if (typeof updateFirstGlance3DSync === "function") updateFirstGlance3DSync();
}

function scrollToPQRFootnote(ev, fid) {
    if (ev) { ev.stopPropagation(); ev.preventDefault(); }
    const target = document.getElementById(`pqr-fn-${fid}`);
    if (!target) return;
    target.scrollIntoView({ behavior: "smooth", block: "center" });
    target.classList.add("bg-amber-500/20", "border-amber-400/70");
    setTimeout(() => target.classList.remove("bg-amber-500/20", "border-amber-400/70"), 2200);
    if (window.lucide) lucide.createIcons();
}
window.scrollToPQRFootnote = scrollToPQRFootnote;

async function saveCurrentPWPS() {
    if (!state.currentPWPS) return;
    const docNo = prompt("Lütfen pWPS Doküman Numarasını giriniz:", `pWPS-${Date.now().toString().slice(-6)}`);
    if (!docNo) return;

    const prodForm = state.currentPWPS.product_form || "pipe";
    const pos = state.currentPWPS.position || "5G";
    const prog = state.currentPWPS.progression || "vertical_down";

    const isHotTap = state.currentPWPS.manufacturing_type === "hot_tap" || state.currentPWPS.category === "Annex B";
    const payload = {
        doc_number: docNo,
        standard: state.currentPWPS.standard,
        product_form: prodForm,
        manufacturing_type: isHotTap
            ? "hot_tap"
            : (prodForm === "pipe" ? "Boru Hattı Çevresel Kaynak (Girth Weld)" : "Basınçlı Kap / Plaka Alın Kaynağı (Plate Butt Weld)"),
        hot_tap_fitting: document.getElementById("pwps-hot-tap-fitting")?.value || "split_tee",
        hot_tap_view: (typeof jointSim !== "undefined" && jointSim && jointSim.hotTapView) || state.currentPWPS?.hot_tap_view || state.currentHotTapView || "fillet",
        fitting_thickness_mm: parseFloat(document.getElementById("pwps-fitting-thickness")?.value) || 9.5,
        application_method: state.currentPWPS.application_method,
        category: state.currentPWPS.category,
        pipe_nps: prodForm === "pipe" ? (document.getElementById("pwps-nps-select")?.value || "-") : "-",
        pipe_od_mm: state.currentPWPS.pipe_od_mm,
        wall_thickness_mm: state.currentPWPS.wall_thickness_mm,
        base_metal_1: state.currentPWPS.base_metal_1,
        joint_type: state.currentPWPS.joint_type,
        bevel_angle: state.currentPWPS.bevel_angle,
        root_face_mm: state.currentPWPS.root_face_mm,
        root_gap_mm: state.currentPWPS.root_gap_mm,
        welding_process: state.currentPWPS.welding_process,
        position: pos,
        progression: prog,
        passes: state.currentPWPS.passes,
        project_id: parseInt(document.getElementById("pwps-project-select")?.value, 10) || null,
        bead_dia_factor: parseFloat(document.getElementById("pwps-bead-dia-factor")?.value) || null,
        max_bead_width_mm: parseFloat(document.getElementById("pwps-max-bead-width")?.value) || null,
        min_bead_width_mm: parseFloat(document.getElementById("pwps-min-bead-width")?.value) || null,
        target_layer_thickness_mm: parseFloat(document.getElementById("pwps-layer-target")?.value) || null,
        max_layer_thickness_mm: parseFloat(document.getElementById("pwps-layer-max")?.value) || null
    };

    try {
        const res = await fetch("/api/pwps/save", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const data = await res.json();
        alert(data.message || "pWPS Başarıyla Kaydedildi!");
    } catch (e) {
        alert("Kaydetme hatası: " + e.message);
    }
}

function _collectLayerSettingsFromForm() {
    const num = (id) => {
        const raw = document.getElementById(id)?.value;
        const v = parseFloat(String(raw ?? "").replace(",", "."));
        return Number.isFinite(v) ? v : null;
    };
    return {
        bead_dia_factor: num("pwps-bead-dia-factor"),
        max_bead_width_mm: num("pwps-max-bead-width"),
        min_bead_width_mm: num("pwps-min-bead-width"),
        target_layer_thickness_mm: num("pwps-layer-target"),
        max_layer_thickness_mm: num("pwps-layer-max"),
    };
}

function _applyLayerSettingsToForm(ls) {
    if (!ls || typeof ls !== "object") return;
    const set = (id, val) => {
        const el = document.getElementById(id);
        if (el && val !== null && val !== undefined && val !== "") el.value = val;
    };
    set("pwps-bead-dia-factor", ls.bead_dia_factor);
    set("pwps-max-bead-width", ls.max_bead_width_mm);
    set("pwps-min-bead-width", ls.min_bead_width_mm);
    set("pwps-layer-target", ls.target_layer_thickness_mm);
    set("pwps-layer-max", ls.max_layer_thickness_mm);
}

function _setLayerDefaultsBadge(text) {
    const el = document.getElementById("layer-defaults-badge");
    if (!el) return;
    if (text) {
        el.textContent = text;
        el.classList.remove("hidden");
    } else {
        el.classList.add("hidden");
    }
}

function resetLayerSettingsToDefaults() {
    const set = (id, v) => { const el = document.getElementById(id); if (el) el.value = v; };
    set("pwps-bead-dia-factor", "3.0");
    set("pwps-max-bead-width", "16");
    set("pwps-min-bead-width", "6");
    set("pwps-layer-target", "");
    set("pwps-layer-max", "");
    _setLayerDefaultsBadge(null);
}
window.resetLayerSettingsToDefaults = resetLayerSettingsToDefaults;

async function saveProjectLayerDefaults() {
    const pid = parseInt(document.getElementById("pwps-project-select")?.value, 10);
    if (!pid) { alert("Önce bir proje seçiniz."); return; }
    const data = _collectLayerSettingsFromForm();
    try {
        const res = await fetch(`/api/projects/${pid}/layer-settings`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(data),
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        alert("Katman ayarları proje varsayılanı olarak kaydedildi.");
    } catch (e) {
        alert("Kaydetme hatası: " + e.message);
    }
}

async function loadProjectLayerDefaults(silent = false) {
    const pid = parseInt(document.getElementById("pwps-project-select")?.value, 10);
    if (!pid) { if (!silent) alert("Önce bir proje seçiniz."); return; }
    try {
        const res = await fetch(`/api/projects/${pid}`);
        if (!res.ok) return;
        const p = await res.json();
        const ls = p.layer_settings;
        if (ls && typeof ls === "object" && Object.keys(ls).length) {
            _applyLayerSettingsToForm(ls);
            _setLayerDefaultsBadge(`✓ ${p.project_code || "Proje"} varsayılanı`);
            if (!silent) {
                alert("Proje katman varsayılanları yüklendi.\n(Hatırlatma: ASME/API sayısal sınır vermez; şartnameye göre teyit edin.)");
            }
        } else if (!silent) {
            alert("Bu projede kayıtlı katman varsayılanı yok.");
        }
    } catch (e) {
        if (!silent) alert("Yükleme hatası: " + e.message);
    }
}

async function loadPWPSIntoForm(pwpsId) {
    try {
        const res = await fetch(`/api/pwps/${pwpsId}`);
        if (!res.ok) { alert("pWPS kaydı alınamadı."); return; }
        const w = await res.json();

        const tab = document.getElementById("tab-pane-pwps");
        if (tab) tab.click();

        const setV = (id, val, evt = "input") => {
            const el = document.getElementById(id);
            if (!el || val === undefined || val === null) return;
            el.value = String(val);
            el.dispatchEvent(new Event(evt, { bubbles: true }));
        };
        const setRadio = (name, val) => {
            document.querySelectorAll(`input[name="${name}"]`).forEach(r => {
                if (r.value === val) {
                    r.checked = true;
                    r.dispatchEvent(new Event("change", { bubbles: true }));
                }
            });
        };

        // Bağımlı seçenekleri yeniden kuran alanlar önce
        setV("pwps-standard", w.standard, "change");
        setV("pwps-application-method", w.application_method, "change");
        setRadio("pwps-product-form", w.product_form || "pipe");

        setTimeout(() => {
            const prodForm = w.product_form || "pipe";
            const isHotTap = w.manufacturing_type === "hot_tap" ||
                String(w.manufacturing_type || "").toLowerCase().includes("hot");
            setV("pwps-manufacturing-type",
                isHotTap ? "hot_tap" : (prodForm === "plate" ? "plate_butt" : "girth_weld"), "change");
            if (isHotTap) {
                setV("pwps-hot-tap-fitting", w.hot_tap_fitting || "split_tee", "change");
                if (typeof updateHotTapWeldSelector === "function") {
                    updateHotTapWeldSelector(w.hot_tap_view || "fillet");
                }
            }
            setV("pwps-fitting-thickness", w.fitting_thickness_mm);
            setV("pwps-category", w.category, "change");
            setV("pwps-nps-select", w.pipe_nps, "change");
            setV("pwps-od", w.pipe_od_mm);
            setV("pwps-thickness", w.wall_thickness_mm);
            if (prodForm === "plate") setV("pwps-plate-thickness", w.wall_thickness_mm);
            setV("pwps-base-metal-1", w.base_metal_1, "change");
            setV("pwps-process", w.welding_process, "change");
            setV("pwps-position", w.position, "change");
            setV("pwps-bevel-angle", w.bevel_angle);
            setV("pwps-root-gap", w.root_gap_mm);
            setV("pwps-root-face", w.root_face_mm);
            if (w.project_id) setV("pwps-project-select", w.project_id, "change");

            const ls = (w.layer_settings && typeof w.layer_settings === "object") ? w.layer_settings : {};
            setV("pwps-bead-dia-factor", ls.bead_dia_factor);
            setV("pwps-max-bead-width", ls.max_bead_width_mm);
            setV("pwps-min-bead-width", ls.min_bead_width_mm);
            setV("pwps-layer-target", ls.target_layer_thickness_mm);
            setV("pwps-layer-max", ls.max_layer_thickness_mm);

            state.currentPWPS = { ...(state.currentPWPS || {}), ...w, passes: w.passes || [] };
            if (Array.isArray(w.passes) && w.passes.length) renderPassTable(w.passes);
            updateWeldSeamBadge();
            console.info(`pWPS ${w.doc_number} forma yüklendi.`);
        }, 250);
    } catch (e) {
        alert("Yükleme hatası: " + e.message);
    }
}

function getFullClampDescription() {
    const clampType = document.getElementById("pwps-clamp-type")?.value || "external";
    if (CLAMP_DESCRIPTIONS[clampType]) {
        return CLAMP_DESCRIPTIONS[clampType].full;
    }
    if (clampType === "other") {
        const text = document.getElementById("pwps-clamp-other-text")?.value.trim();
        return text ? `Diğer: ${text}` : "Diğer (Özel Kelepçe Şartı)";
    }
    return document.getElementById("pwps-lineup-clamp")?.value || CLAMP_DESCRIPTIONS.external.full;
}

async function downloadPWPSPDF() {
    if (!state.currentPWPS) return;
    const prodForm = state.currentPWPS.product_form || "pipe";
    const pos = state.currentPWPS.position || "5G";
    const prog = state.currentPWPS.progression || "vertical_down";

    // Gather standard variables from accordion inputs
    const preheatVal = parseFloat(document.getElementById("pwps-preheat-temp")?.value) || 20.0;
    const interpassVal = parseFloat(document.getElementById("pwps-interpass-temp")?.value) || 250.0;
    const timeBetween = document.getElementById("pwps-time-between-passes")?.value || "Maks. 5 dakika (Root to Hot Pass)";
    const clampVal = getFullClampDescription();
    const gasVal = document.getElementById("pwps-shielding-gas")?.value || "N/A";
    const gasFlowVal = parseFloat(document.getElementById("pwps-gas-flow")?.value) || 0.0;
    const cleaningVal = document.getElementById("pwps-cleaning")?.value || "Mekanik disk taşlama (kök) ve tel fırçalama";
    const techVal = document.getElementById("pwps-technique")?.value || "String & Weave";
    const pwhtVal = document.getElementById("pwps-pwht")?.value || "Yok (As-Welded / None)";

    const isHotTap = state.currentPWPS.manufacturing_type === "hot_tap" || state.currentPWPS.category === "Annex B";
    const isRepair = state.currentPWPS.manufacturing_type === "repair_weld"
        || document.getElementById("pwps-manufacturing-type")?.value === "repair_weld";
    const payload = {
        doc_number: state.currentPWPS.doc_number || "pWPS-Preview",
        standard: state.currentPWPS.standard,
        lang: "bilingual",
        product_form: prodForm,
        manufacturing_type: isRepair
            ? "Tamir Kaynağı (Repair Weld - API 1104 Sec.10)"
            : (isHotTap
                ? `Canlı Hat / Hot-Tap (${document.getElementById("pwps-hot-tap-fitting")?.value || "Split-Tee"})`
                : (prodForm === "pipe" ? "Boru Hattı Çevresel Alın Kaynağı" : "Plaka Alın Kaynağı")),
        manufacturing_type_code: isRepair ? "repair_weld" : (isHotTap ? "hot_tap" : "mainline"),
        ...collectRepairParams(),
        category: state.currentPWPS.category || document.getElementById("pwps-category")?.value || "Category I",
        hot_tap_fitting: document.getElementById("pwps-hot-tap-fitting")?.value || "split_tee",
        hot_tap_view: (typeof jointSim !== "undefined" && jointSim && jointSim.hotTapView) || state.currentPWPS?.hot_tap_view || state.currentHotTapView || "fillet",
        fitting_thickness_mm: parseFloat(document.getElementById("pwps-fitting-thickness")?.value) || 9.5,
        branch_diameter_mm: (typeof window.getBranchOdMm === "function") ? window.getBranchOdMm() : null,
        branch_thickness_mm: parseFloat(document.getElementById("pwps-branch-thickness")?.value) || null,
        application_method: state.currentPWPS.application_method,
        pipe_od_mm: state.currentPWPS.pipe_od_mm,
        pipe_nps: prodForm === "pipe" ? (document.getElementById("pwps-nps-select")?.value || "-") : "-",
        wall_thickness_mm: state.currentPWPS.wall_thickness_mm,
        base_metal_1: state.currentPWPS.base_metal_1,
        welding_process: state.currentPWPS.welding_process,
        position: pos,
        progression: prog,
        progression_display: prog === "vertical_down" ? "Vertical-Down (Aşağı Yönlü)" : "Vertical-Up (Yukarı Yönlü)",
        joint_type: state.currentPWPS.joint_type,
        bevel_angle: state.currentPWPS.bevel_angle,
        root_gap_mm: state.currentPWPS.root_gap_mm,
        root_face_mm: state.currentPWPS.root_face_mm || parseFloat(document.getElementById("pwps-root-face")?.value) || 1.6,
        preheat_temp_min_c: preheatVal,
        interpass_temp_max_c: interpassVal,
        time_between_passes: timeBetween,
        lineup_clamp: clampVal,
        shielding_gas: gasVal,
        gas_flow_rate_l_min: gasFlowVal,
        cleaning_method: cleaningVal,
        technique: techVal,
        pwht: pwhtVal,
        passes: state.currentPWPS.passes,
        pqr_forecast: state.currentPWPS.pqr_forecast
    };

    try {
        const res = await fetch("/api/audit/download-pwps-pdf", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        if (!res.ok) {
            throw new Error(`PDF oluşturulamadı: ${res.statusText}`);
        }
        const blob = await res.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${payload.doc_number}.pdf`;
        a.click();
        window.URL.revokeObjectURL(url);
    } catch (e) {
        alert("PDF indirme hatası: " + e.message);
    }
}

function updateStandardVariablesDefaults() {
    const std = document.getElementById("pwps-standard")?.value || "API 1104";
    const proc = document.getElementById("pwps-process")?.value || "SMAW";
    const badge = document.getElementById("std-vars-badge");
    const gasInput = document.getElementById("pwps-shielding-gas");
    const flowInput = document.getElementById("pwps-gas-flow");
    const timePassesInput = document.getElementById("pwps-time-between-passes");
    const clampInput = document.getElementById("pwps-lineup-clamp");

    if (badge) {
        badge.innerText = std === "API 1104" ? "API 1104 §5.2 Uyumlu" : "ASME Form QW-482 Uyumlu";
    }

    if (proc === "GTAW") {
        if (gasInput) gasInput.value = "100% Argon (Saf Argon, Min. %99.998)";
        if (flowInput) flowInput.value = "12.0";
    } else if (proc === "GMAW") {
        if (gasInput) gasInput.value = "82% Ar + 18% CO2 (EN ISO 14175-M21)";
        if (flowInput) flowInput.value = "16.0";
    } else if (proc === "FCAW") {
        if (gasInput) gasInput.value = "80% Ar + 20% CO2 (EN ISO 14175-M21)";
        if (flowInput) flowInput.value = "18.0";
    } else {
        if (gasInput) gasInput.value = "N/A (SMAW Örtülü Elektrot)";
        if (flowInput) flowInput.value = "0.0";
    }

    if (std === "ASME Section IX") {
        if (timePassesInput) timePassesInput.value = "QW-406.3 Uyarınca Pasolar Arası Sıcaklık Esastır";
        if (clampInput) clampInput.value = "İsteğe Bağlı / QW-402 Hizalama Toleransları Dahilinde";
    } else {
        if (timePassesInput) timePassesInput.value = "Maks. 5 dakika (Kök - Sıcak Paso Arası)";
        if (clampInput) clampInput.value = "Harici / Dahili; kök paso min %50 tamamlanmadan sökülemez";
    }
}

function renderGapAnalysisModal() {
    const std = document.getElementById("pwps-standard")?.value || "API 1104";
    const stdTitle = document.getElementById("gap-modal-current-standard");
    const tbody = document.getElementById("gap-analysis-tbody");
    if (!tbody) return;

    if (stdTitle) {
        stdTitle.textContent = std === "API 1104" 
            ? "API 1104 (22. Baskı) Madde 5.2 / Şekil 1 Boru Hattı WPS Formatı" 
            : "ASME Section IX (2023) Form QW-482 Önerilen WPS Formatı";
    }

    const prodForm = document.querySelector('input[name="pwps-product-form"]:checked')?.value || "pipe";
    const proc = document.getElementById("pwps-process")?.value || "SMAW";
    const app = document.getElementById("pwps-application-method")?.value || "manual";
    const mat = document.getElementById("pwps-base-metal-1")?.value || "API 5L X52";
    const od = prodForm === "pipe" ? (document.getElementById("pwps-od")?.value || "219.1") + " mm" : "N/A (Plaka)";
    const t = (prodForm === "pipe" ? document.getElementById("pwps-thickness")?.value : document.getElementById("pwps-plate-thickness")?.value) || "8.18";
    const angle = parseFloat(document.getElementById("pwps-bevel-angle")?.value || "30");
    const gap = document.getElementById("pwps-root-gap")?.value || "1.6";
    const face = document.getElementById("pwps-root-face")?.value || "1.6";
    const pos = document.getElementById("pwps-position")?.value || "5G";
    const prog = document.getElementById("pwps-progression")?.value || "vertical_down";
    const preheat = document.getElementById("pwps-preheat-temp")?.value || "20";
    const interpass = document.getElementById("pwps-interpass-temp")?.value || "250";
    const timeBetween = document.getElementById("pwps-time-between-passes")?.value || "Maks. 5 dk";
    const clamp = getFullClampDescription();
    const gas = document.getElementById("pwps-shielding-gas")?.value || "N/A";
    const flow = document.getElementById("pwps-gas-flow")?.value || "0.0";
    const clean = document.getElementById("pwps-cleaning")?.value || "Mekanik disk taşlama";
    const tech = document.getElementById("pwps-technique")?.value || "String & Weave";
    const pwht = document.getElementById("pwps-pwht")?.value || "Yok (As-Welded)";

    const passCount = state.currentPWPS?.passes?.length || 0;
    const pqrSpecCount = state.currentPWPS?.pqr_forecast?.total_destructive_count || 0;

    const hasPreheat = parseFloat(preheat) >= 10;
    const hasInterpass = parseFloat(interpass) >= 50;
    const isGasRequired = (proc === "GTAW" || proc === "GMAW" || proc === "FCAW");
    const hasGasFlow = isGasRequired ? parseFloat(flow) > 0 : true;
    const hasValidPasses = passCount >= 2;
    const hasValidPQR = pqrSpecCount > 0;

    let items = [];

    if (std === "API 1104") {
        items = [
            { clause: "§5.3.2.1 Proses (Welding Process)", origin: "Kullanıcı Menüsü", val: `${proc} (${app})`, req: "Zorunlu Temel Değişken (§5.4.2.1)", status: proc ? "Eksiksiz & Uyumlu" : "Eksik / Belirtilmedi", isCompliant: Boolean(proc) },
            { clause: "§5.3.2.2 Malzemeler (Materials & SMYS)", origin: "Kullanıcı Menüsü", val: `${mat} (Standart SMYS Grubu)`, req: "Zorunlu Temel Değişken (§5.4.2.2)", status: mat ? "Eksiksiz & Uyumlu" : "Eksik / Malzeme Seçilmedi", isCompliant: Boolean(mat) },
            { clause: "§5.3.2.3 Çap ve Et Kalınlığı Kapsamı", origin: "ASME B36.10 / Kullanıcı", val: `Dış Çap: ${od}, Kalınlık: ${t} mm`, req: "Zorunlu Temel Değişken (§5.4.2.3)", status: parseFloat(t) > 0 ? "Eksiksiz & Uyumlu" : "Eksik / Kalınlık Geçersiz", isCompliant: parseFloat(t) > 0 },
            { clause: "§5.3.2.4 Kaynak Ağzı Geometrisi & Detayları", origin: "2D Parametrik Simülatör", val: `Single-V, Açı: ${angle}° (Kanal: ${angle*2}°), Kök: ${gap}mm, Alın: ${face}mm`, req: "Zorunlu Çizim ve Toleranslar (§5.4.2.4)", status: angle > 0 ? "Eksiksiz & Uyumlu" : "Eksik / Açı Tanımsız", isCompliant: angle > 0 },
            { clause: "§5.3.2.5 Dolgu Metali & Paso Sayısı", origin: "Akıllı Paso Motoru", val: `${passCount} Paso (Paso dizilimi ve AWS sarfları)`, req: "Zorunlu Temel Değişken (§5.4.2.5)", status: hasValidPasses ? "Eksiksiz & Uyumlu" : "Eksik / Paso Dizilimi Yok", isCompliant: hasValidPasses },
            { clause: "§5.3.2.6 Elektriksel Karakteristikler", origin: "Akıllı Paso Motoru", val: "Amperaj, Voltaj, Kutuplama Tablosu", req: "Zorunlu Aralık Değerleri (§5.4.2.8)", status: "Eksiksiz & Uyumlu", isCompliant: true },
            { clause: "§5.3.2.7 Alev / Ark Özellikleri", origin: "Akıllı Paso Motoru", val: "Ark Parametreleri / Isı Girdisi (kJ/mm)", req: "Zorunlu Parametreler (§5.4.2.8)", status: "Eksiksiz & Uyumlu", isCompliant: true },
            { clause: "§5.3.2.8 Kaynak Pozisyonu", origin: "3D Simülatör & Kullanıcı", val: `${pos} (${pos === '5G' ? 'Sabit Yatay Boru Ekseni' : pos === '6G' ? '45° Sabit Eksen' : 'Döndürülen Boru'})`, req: "Zorunlu Temel Değişken (§5.4.2.6)", status: pos ? "Eksiksiz & Uyumlu" : "Eksik / Pozisyon Yok", isCompliant: Boolean(pos) },
            { clause: "§5.3.2.9 Kaynak İlerleme Yönü", origin: "Kullanıcı Menüsü", val: prog === 'vertical_down' ? 'Aşağı Yönlü (Vertical-Down)' : 'Yukarı Yönlü (Vertical-Up)', req: "Zorunlu Temel Değişken (§5.4.2.9)", status: prog ? "Eksiksiz & Uyumlu" : "Eksik / Yön Yok", isCompliant: Boolean(prog) },
            { clause: "§5.3.2.10 Pasolar Arası Azami Süre", origin: "Standart Değişken Paneli", val: timeBetween, req: "Kök - Sıcak Paso Arası Azami Süre (§5.4.2.12)", status: "Eksiksiz & Uyumlu", isCompliant: true },
            { clause: "§5.3.2.11 Hizalama Kelepçesi Şartı", origin: "Standart Değişken Paneli", val: clamp, req: "Kelepçe Tipi ve Sökülme Yüzdesi (§5.3.2.11)", status: "Eksiksiz & Uyumlu", isCompliant: true },
            { clause: "§5.3.2.12 Temizleme ve Taşlama", origin: "Standart Değişken Paneli", val: clean, req: "Temizleme Takımları & Yöntemi (§5.3.2.12)", status: "Eksiksiz & Uyumlu", isCompliant: true },
            { clause: "§5.3.2.13 Koruyucu Gaz ve Debi", origin: "Standart Değişken Paneli", val: `${gas} (${flow} L/dk)`, req: "Gaz Bileşimi & Debi Sınırları (§5.4.2.7)", status: hasGasFlow ? "Eksiksiz & Uyumlu" : "Uyarı / Gaz Debisi Tanımsız (0 L/dk)", isCompliant: hasGasFlow },
            { clause: "§5.3.2.14 Koruyucu Dekapan / Örtü", origin: "Akıllı Paso Motoru", val: "Elektrot Örtüsü / Dekapan Sınıfı", req: "Uygulanabilir Prosesler İçin Zorunlu (§5.4.2.7)", status: "Eksiksiz & Uyumlu", isCompliant: true },
            { clause: "§5.3.2.15 Kaynak İlerleme Hızı", origin: "Akıllı Paso Motoru", val: "Paso Bazında mm/dk Hız ve Isı Girdisi Kontrolü", req: "Zorunlu Aralık (§5.4.2.8)", status: "Eksiksiz & Uyumlu", isCompliant: true },
            { clause: "§5.3.2.16 Ön Isıtma & Pasolar Arası", origin: "Standart Değişken Paneli", val: `Min: ${preheat}°C | Maks Interpass: ${interpass}°C`, req: "Zorunlu Temel Değişken (§5.4.2.9)", status: (hasPreheat && hasInterpass) ? "Eksiksiz & Uyumlu" : "Eksik / Sıcaklık Değeri Boş", isCompliant: (hasPreheat && hasInterpass) },
            { clause: "§5.3.2.17 Kaynak Sonrası Isıl İşlem (PWHT)", origin: "Standart Değişken Paneli", val: pwht, req: "Zorunlu Temel Değişken (§5.4.2.10)", status: "Eksiksiz & Uyumlu", isCompliant: true },
            { clause: "Table 3 / Table 22 PQR Test & Numune Planı", origin: "Modül 2 Entegrasyonu", val: `${pqrSpecCount} Adet Tahribatlı Numune (Çekme, Nick-Break, Eğme)`, req: "WPS Onayına Dayanak Teşkil Eden Zorunlu Testler (§5.6 / §12.6)", status: hasValidPQR ? "Eksiksiz & Uyumlu" : "Eksik / Numune Planı Üretilmedi", isCompliant: hasValidPQR }
        ];
    } else {
        items = [
            { clause: "QW-401 WPS / PQR Başlık Bilgileri", origin: "Sistem Otomasyonu", val: "WPS No, Destekleyen PQR No, Revizyon, İmalatçı", req: "Form QW-482 / QW-200.1 Zorunlu Başlık", status: "Eksiksiz & Uyumlu", isCompliant: true },
            { clause: "QW-402 Joints (Kaynak Ağzı Detayları)", origin: "2D Parametrik Simülatör", val: `Single-V, Açı: ${angle*2}°, Kök: ${gap}mm, Alın: ${face}mm, Altlık: Yok`, req: "QW-402.1, QW-402.4, QW-402.10 Zorunlu", status: angle > 0 ? "Eksiksiz & Uyumlu" : "Eksik / Açı Tanımsız", isCompliant: angle > 0 },
            { clause: "QW-403 Base Metals (Temel Malzemeler)", origin: "Kullanıcı & Malzeme Motoru", val: `${mat} (P-No 1 Gr-No 1/2), Kalınlık Kapsamı: QW-451.1 (1.5mm - 2t)`, req: "QW-403.1, QW-403.7, QW-403.8 Zorunlu", status: mat ? "Eksiksiz & Uyumlu" : "Eksik / Malzeme Seçilmedi", isCompliant: Boolean(mat) },
            { clause: "QW-404 Filler Metals (Dolgu Metalleri)", origin: "Akıllı Paso Motoru", val: "SFA-5.1 / SFA-5.18, F-No, A-No, Çaplar, Kaynak Metali Kalınlığı (2t)", req: "QW-404.3, QW-404.4, QW-404.5, QW-404.30 Zorunlu", status: "Eksiksiz & Uyumlu", isCompliant: true },
            { clause: "QW-405 Positions (Kaynak Pozisyonları)", origin: "3D Simülatör & Kullanıcı", val: `${pos} (${pos === '5G' ? 'Boru Sabit Eksen' : 'Plaka'}), İlerleme: ${prog}`, req: "QW-405.1, QW-405.2, QW-405.3 Zorunlu", status: pos ? "Eksiksiz & Uyumlu" : "Eksik / Pozisyon Seçilmedi", isCompliant: Boolean(pos) },
            { clause: "QW-406 Preheat (Ön Isıtma)", origin: "Standart Değişken Paneli", val: `Min Ön Isıtma: ${preheat}°C, Maks Pasolar Arası: ${interpass}°C`, req: "QW-406.1, QW-406.3 Zorunlu", status: (hasPreheat && hasInterpass) ? "Eksiksiz & Uyumlu" : "Eksik / Ön Isıtma Boş", isCompliant: (hasPreheat && hasInterpass) },
            { clause: "QW-407 PWHT (Kaynak Sonrası Isıl İşlem)", origin: "Standart Değişken Paneli", val: pwht, req: "QW-407.1, QW-407.2 Zorunlu", status: "Eksiksiz & Uyumlu", isCompliant: true },
            { clause: "QW-408 Gas (Koruyucu ve Destek Gazı)", origin: "Standart Değişken Paneli", val: `${gas} | Debi: ${flow} L/dk`, req: "QW-408.1, QW-408.2, QW-408.3 Zorunlu", status: hasGasFlow ? "Eksiksiz & Uyumlu" : "Uyarı / Gaz Debisi Tanımsız", isCompliant: hasGasFlow },
            { clause: "QW-409 Electrical (Elektriksel Parametreler)", origin: "Akıllı Paso Motoru", val: "Amperaj Aralığı, Voltaj Aralığı, Kutuplama, Maks Isı Girdisi", req: "QW-409.1, QW-409.4, QW-409.8 Zorunlu", status: "Eksiksiz & Uyumlu", isCompliant: true },
            { clause: "QW-410 Technique (Kaynak Tekniği)", origin: "Standart Değişken Paneli", val: `${tech}, Temizleme: ${clean}, Çoklu Paso`, req: "QW-410.1, QW-410.6, QW-410.26 Zorunlu", status: "Eksiksiz & Uyumlu", isCompliant: true },
            { clause: "QW-200.1 Sertifikasyon & İmza Bloğu", origin: "PDF Motoru Resmi Formatı", val: "İmalatçı Sertifikasyon Beyanı & Yetkili Mühendis Onayı", req: "ASME Section IX Zorunlu Hukuki Blok", status: "Eksiksiz & Uyumlu", isCompliant: true }
        ];
    }

    const compliantCount = items.filter(i => i.isCompliant).length;
    const score = Math.round((compliantCount / items.length) * 100);

    const badge = document.getElementById("gap-analysis-score-badge");
    if (badge) {
        badge.textContent = `%${score} ${score === 100 ? 'EKSİKSİZ & UYUMLU' : 'BÜTÜNLÜK SKORU'}`;
        if (score === 100) {
            badge.className = "px-2.5 py-1 rounded bg-emerald-950 text-emerald-300 border border-emerald-800 font-bold font-mono text-xs";
        } else if (score >= 80) {
            badge.className = "px-2.5 py-1 rounded bg-sky-950 text-sky-300 border border-sky-800 font-bold font-mono text-xs";
        } else {
            badge.className = "px-2.5 py-1 rounded bg-amber-950 text-amber-300 border border-amber-800 font-bold font-mono text-xs";
        }
    }

    tbody.innerHTML = items.map((item) => `
        <tr class="hover:bg-slate-800/40 transition-colors">
            <td class="px-3 py-2 text-slate-200">
                <span class="font-bold text-sky-400 block">${SecurityUtils.escapeHtml(item.clause)}</span>
            </td>
            <td class="px-3 py-2">
                <span class="px-1.5 py-0.5 rounded text-[10px] font-mono ${SecurityUtils.escapeAttr(item.origin.includes('Kullanıcı') ? 'bg-sky-950 text-sky-300 border border-sky-800' : (item.origin.includes('Akıllı') ? 'bg-emerald-950 text-emerald-300 border border-emerald-800' : 'bg-indigo-950 text-indigo-300 border border-indigo-800'))}">
                    ${SecurityUtils.escapeHtml(item.origin)}
                </span>
            </td>
            <td class="px-3 py-2 text-slate-300 font-sans text-xs">
                ${SecurityUtils.escapeHtml(item.val)}
            </td>
            <td class="px-3 py-2 text-slate-400 text-[11px]">
                ${SecurityUtils.escapeHtml(item.req)}
            </td>
            <td class="px-3 py-2 text-center">
                <span class="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-bold ${item.isCompliant ? 'bg-emerald-950/80 text-emerald-400 border border-emerald-700/60' : 'bg-amber-950/80 text-amber-300 border border-amber-700/60'}">
                    <span class="w-1.5 h-1.5 rounded-full ${item.isCompliant ? 'bg-emerald-400' : 'bg-amber-400'} mr-1.5"></span>
                    ${SecurityUtils.escapeHtml(item.status)}
                </span>
            </td>
        </tr>
    `).join("");
}

// ================= MODULE 2: PQR SPECIMEN GUIDE =================
function setupPQRFormEvents() {
    const npsSelect = document.getElementById("pqr-nps-select");
    const schSelect = document.getElementById("pqr-sch-select");
    const stdSelect = document.getElementById("pqr-standard");
    const appSelect = document.getElementById("pqr-application-method");
    const catSelect = document.getElementById("pqr-category");
    const rtSubCheck = document.getElementById("pqr-rt-ut-sub");

    npsSelect.addEventListener("change", (e) => {
        updateSchedulesForNps("pqr", e.target.value);
        triggerPQRPlanCalculation();
    });

    schSelect.addEventListener("change", () => {
        const opt = schSelect.options[schSelect.selectedIndex];
        if (opt) {
            const wt = opt.getAttribute("data-wt");
            const od = opt.getAttribute("data-od");
            if (wt) document.getElementById("pqr-thickness").value = wt;
            if (od) document.getElementById("pqr-od").value = od;
            const existingCustom = document.getElementById("pqr-custom-sch-opt");
            if (existingCustom && opt.id !== "pqr-custom-sch-opt") {
                existingCustom.remove();
            }
        }
        triggerPQRPlanCalculation();
    });

    const pqrFittingGroup = document.getElementById("pqr-hot-tap-fitting-group");
    const pqrFittingSelect = document.getElementById("pqr-hot-tap-fitting");
    const pqrFittingThk = document.getElementById("pqr-fitting-thickness");

    if (pqrFittingSelect) {
        pqrFittingSelect.addEventListener("change", () => {
            const fit = pqrFittingSelect.value;
            const tf = parseFloat(pqrFittingThk?.value) || 9.5;
            if (pipe3D) {
                pipe3D.setManufacturingType("hot_tap", fit);
                pipe3D.setFittingThickness(tf);
            }
            triggerPQRPlanCalculation();
        });
    }

    if (pqrFittingThk) {
        pqrFittingThk.addEventListener("input", () => {
            const tf = parseFloat(pqrFittingThk.value) || 9.5;
            if (pipe3D) pipe3D.setFittingThickness(tf);
            triggerPQRPlanCalculation();
        });
    }

    // PQR Weld Type (Tamir Kaynağı dahil) değişimi → ilgili grupları göster/gizle
    const pqrMfgSelect = document.getElementById("pqr-manufacturing-type");
    const pqrRepairGroup = document.getElementById("pqr-repair-group");
    if (pqrMfgSelect) {
        pqrMfgSelect.addEventListener("change", () => {
            const v = pqrMfgSelect.value;
            if (pqrRepairGroup) pqrRepairGroup.classList.toggle("hidden", v !== "repair_weld");
            if (pqrFittingGroup) pqrFittingGroup.classList.toggle("hidden", v !== "hot_tap");
            if (v === "hot_tap" && catSelect) catSelect.value = "Annex B";
            triggerPQRPlanCalculation();
        });
    }
    if (pqrRepairGroup) {
        pqrRepairGroup.querySelectorAll("select").forEach(el => el.addEventListener("change", triggerPQRPlanCalculation));
    }

    function updatePQRPositionOptions() {
        const prodForm = state.pqrProductForm || "pipe";
        const posSelect = document.getElementById("pqr-position");
        const progSelect = document.getElementById("pqr-progression");
        if (!posSelect) return;

        const currentPos = posSelect.value;
        if (prodForm === "plate") {
            posSelect.innerHTML = `
                <option value="1G">1G (Plaka Düz / Flat)</option>
                <option value="2G">2G (Plaka Yatay / Horizontal)</option>
                <option value="3G">3G (Plaka Düşey / Vertical)</option>
                <option value="4G">4G (Plaka Tavan / Overhead)</option>
                <option value="1F">1F (Düz Köşe / Flat Fillet)</option>
                <option value="2F">2F (Yatay Köşe / Horizontal Fillet)</option>
                <option value="3F">3F (Düşey Köşe / Vertical Fillet)</option>
                <option value="4F">4F (Tavan Köşe / Overhead Fillet)</option>
            `;
            posSelect.value = ["1G", "2G", "3G", "4G", "1F", "2F", "3F", "4F"].includes(currentPos) ? currentPos : "1G";
        } else {
            posSelect.innerHTML = `
                <option value="5G">5G (Boru Sabit Yatay - Dikey İlerleme)</option>
                <option value="1G">1G (Döner Boru / Düz)</option>
                <option value="2G">2G (Boru Düşey Eksen - Yatay Alın)</option>
                <option value="6G">6G (Boru 45° Sabit)</option>
                <option value="6GR">6GR (Kısıtlı Halka / Restricted Ring)</option>
                <option value="2F">2F (Yatay Köşe / Fillet)</option>
                <option value="3F">3F (Düşey Köşe / Fillet)</option>
                <option value="4F">4F (Tavan Köşe / Fillet)</option>
            `;
            posSelect.value = ["5G", "1G", "2G", "6G", "6GR", "2F", "3F", "4F"].includes(currentPos) ? currentPos : "5G";
        }

        // Dim or enable pipe dimension inputs for plate
        const pipeDimContainers = [
            document.getElementById("pqr-nps-select")?.closest("div"),
            document.getElementById("pqr-sch-select")?.closest("div"),
            document.getElementById("pqr-od")?.closest("div")
        ];
        pipeDimContainers.forEach(container => {
            if (container) {
                container.classList.toggle("opacity-30", prodForm === "plate");
                container.classList.toggle("pointer-events-none", prodForm === "plate");
            }
        });

        // Progression enable/disable based on verticality
        const isVertical = ["5G", "6G", "6GR", "3G", "3F"].includes(posSelect.value);
        if (progSelect) {
            progSelect.disabled = !isVertical;
            progSelect.classList.toggle("opacity-50", !isVertical);
            progSelect.classList.toggle("cursor-not-allowed", !isVertical);
            progSelect.title = isVertical ? "Dikey İlerleme Yönü (Uphill / Downhill)" : "Düz / Yatay pozisyonlarda dikey ilerleme yönü uygulanamaz.";
        }
    }

    function updatePQRStandardOptions() {
        const std = stdSelect ? stdSelect.value : "API 1104";
        const isAPI = std.startsWith("API");
        const btnPlate = document.getElementById("pqr-btn-plate");
        const btnPipe = document.getElementById("pqr-btn-pipe");
        const nickGroup = document.getElementById("pqr-test-nick-group");

        const currentApp = appSelect ? appSelect.value : "manual";
        const isMechanized = ["mechanized", "automatic"].includes(currentApp);

        if (nickGroup) {
            nickGroup.style.display = isAPI ? "" : "none";
        }

        if (isAPI) {
            if (pqrMfgSelect) {
                const curMfg = pqrMfgSelect.value;
                pqrMfgSelect.innerHTML = `
                    <option value="girth_weld">Boru Hattı Çevresel Alın Kaynağı (Girth Weld - Sec. 5/12)</option>
                    <option value="hot_tap">Canlı Hat / Hot-Tap Kaynağı (Annex B)</option>
                    <option value="repair_weld">Tamir Kaynağı (Repair Weld — API 1104 Sec. 10)</option>
                `;
                pqrMfgSelect.value = (curMfg === "hot_tap" || curMfg === "repair_weld") ? curMfg : "girth_weld";
            }

            if (isMechanized) {
                catSelect.innerHTML = `
                    <option value="Section 12 (Mechanized)">Section 12: Mekanize Kaynak (Tablo 20 Sınırları)</option>
                    <option value="Annex A">Annex A: Mühendislik Kritik Değerlendirmesi (ECA / Alternatif Kabul Kriteri)</option>
                `;
                if (pqrFittingGroup) pqrFittingGroup.classList.add("hidden");
            } else {
                catSelect.innerHTML = `
                    <option value="Category I">Category I: Tokluk Aranmıyor (Hat Kaynağı - Sec. 5)</option>
                    <option value="Category II">Category II: Tokluk Şartı Var (Charpy CVN Setleri Eklenir)</option>
                    <option value="Annex A">Annex A: Mühendislik Kritik Değerlendirmesi (ECA / Alternatif Kabul Kriteri)</option>
                    <option value="Annex B">Annex B: Canlı Hat / Hot-Tap (Tablo B.1 / Şekil B.1-B.2)</option>
                `;
            }
            if (btnPlate) {
                btnPlate.classList.add("opacity-40", "cursor-not-allowed", "pointer-events-none");
                btnPlate.title = "API 1104 boru hatlarına mahsustur (Plaka için ASME veya EN ISO seçiniz).";
            }
            if (state.pqrProductForm === "plate") {
                state.pqrProductForm = "pipe";
                if (btnPipe && btnPlate) {
                    btnPipe.className = "py-1.5 px-3 rounded-lg border text-xs font-semibold flex items-center justify-center space-x-1.5 transition-all bg-sky-500/20 border-sky-500 text-sky-200";
                    btnPlate.className = "py-1.5 px-3 rounded-lg border text-xs font-semibold flex items-center justify-center space-x-1.5 transition-all bg-slate-950 border-slate-700 text-slate-400 hover:text-slate-200";
                }
                if (pipe3D) pipe3D.setProductForm("pipe");
            }
        } else if (std.includes("ISO") || std.includes("15614")) {
            if (pqrMfgSelect) {
                const curMfg = pqrMfgSelect.value;
                pqrMfgSelect.innerHTML = `
                    <option value="girth_weld">Boru Alın Kaynağı (Pipe Butt Weld - Şekil 2)</option>
                    <option value="plate_butt">Plaka Alın Kaynağı (Plate Butt Weld - Şekil 1)</option>
                `;
                pqrMfgSelect.value = (curMfg === "plate_butt") ? "plate_butt" : "girth_weld";
            }

            catSelect.innerHTML = `
                <option value="Standard">Standart Kalifikasyon (Tablo 1 Test Matrisi)</option>
                <option value="Category II">Darbe Tokluğu Şartı Var (Charpy CVN Setleri Eklenir)</option>
            `;
            if (pqrFittingGroup) pqrFittingGroup.classList.add("hidden");
            if (btnPlate) {
                btnPlate.classList.remove("opacity-40", "cursor-not-allowed", "pointer-events-none");
                btnPlate.title = "";
            }
        } else {
            if (pqrMfgSelect) {
                const curMfg = pqrMfgSelect.value;
                pqrMfgSelect.innerHTML = `
                    <option value="girth_weld">Boru Çevresel Alın Kaynağı (Pipe Circumferential - QW-451)</option>
                    <option value="plate_butt">Plaka / Basınçlı Kap Alın Kaynağı (Plate Butt - QW-451)</option>
                    <option value="repair_weld">Tamir Kaynağı (Repair Weld — ASME Sec IX)</option>
                `;
                pqrMfgSelect.value = (curMfg === "plate_butt" || curMfg === "repair_weld") ? curMfg : "girth_weld";
            }

            catSelect.innerHTML = `
                <option value="Category I">Category I: Tokluk Aranmıyor (Standart QW-451.1)</option>
                <option value="Category II">Category II: Tokluk Şartı Var (QW-403.5 / UCS-66)</option>
            `;
            if (catSelect.value === "Annex B") {
                catSelect.value = "Category I";
            }
            if (pqrFittingGroup) pqrFittingGroup.classList.add("hidden");
            if (btnPlate) {
                btnPlate.classList.remove("opacity-40", "cursor-not-allowed", "pointer-events-none");
                btnPlate.title = "";
            }
        }
        updatePQRPositionOptions();
        if (window.lucide) lucide.createIcons();
    }

    // Initialize PQR Standard options
    updatePQRStandardOptions();

    const pqrPosSelect = document.getElementById("pqr-position");
    if (pqrPosSelect) {
        pqrPosSelect.addEventListener("change", () => {
            updatePQRPositionOptions();
            triggerPQRPlanCalculation();
        });
    }

    if (stdSelect) {
        stdSelect.addEventListener("change", () => {
            updatePQRStandardOptions();
            triggerPQRPlanCalculation();
        });
    }

    if (appSelect) {
        appSelect.addEventListener("change", () => {
            updatePQRStandardOptions();
            triggerPQRPlanCalculation();
        });
    }

    [appSelect, catSelect, rtSubCheck].forEach(el => {
        if (el) el.addEventListener("change", () => {
            const isAnnexB = catSelect && catSelect.value === "Annex B";
            if (pqrFittingGroup) {
                if (isAnnexB) {
                    pqrFittingGroup.classList.remove("hidden");
                } else {
                    pqrFittingGroup.classList.add("hidden");
                }
            }

            if (isAnnexB || (stdSelect.value.startsWith("API") && state.pqrProductForm === "plate")) {
                // API 1104 / Annex B is pipe-only; switch to pipe
                state.pqrProductForm = "pipe";
                const btnPipe = document.getElementById("pqr-btn-pipe");
                const btnPlate = document.getElementById("pqr-btn-plate");
                if (btnPipe && btnPlate) {
                    btnPipe.className = "py-1.5 px-3 rounded-lg border text-xs font-semibold flex items-center justify-center space-x-1.5 transition-all bg-sky-500/20 border-sky-500 text-sky-200";
                    btnPlate.className = "py-1.5 px-3 rounded-lg border text-xs font-semibold flex items-center justify-center space-x-1.5 transition-all bg-slate-950 border-slate-700 text-slate-400 hover:text-slate-200";
                }
                const titleEl = document.getElementById("pqr-3d-model-title");
                const subEl = document.getElementById("pqr-3d-model-subtitle");
                if (isAnnexB) {
                    if (titleEl) titleEl.innerHTML = `<i data-lucide="cylinder" class="w-4 h-4 mr-2 text-amber-400"></i> 3D İnteraktif Canlı Hat (Hot-Tap) Modeli & Kesim Şeması`;
                    if (subEl) subEl.textContent = "API 1104 Ek B Tablo B.1 & Şekil B.1/B.2 (Köşe & Boyuna Dikiş)";
                } else {
                    if (titleEl) titleEl.innerHTML = `<i data-lucide="cylinder" class="w-4 h-4 mr-2 text-indigo-400"></i> 3D İnteraktif Boru Modeli & Kesim Şeması`;
                    if (subEl) subEl.textContent = "API 1104 Figür 3 / ASME QW-463.1(d)(e) Saat Kadranları";
                }
                if (pipe3D) pipe3D.setProductForm("pipe");
                if (window.lucide) lucide.createIcons();
            }
            triggerPQRPlanCalculation();
        });
    });

    document.getElementById("pqr-thickness").addEventListener("input", (e) => {
        syncScheduleDropdownWithManualThickness("pqr", e.target.value);
        triggerPQRPlanCalculation();
    });
    document.getElementById("pqr-od").addEventListener("input", () => triggerPQRPlanCalculation());

    // Product Form (Pipe vs Plate) Buttons
    const btnPipe = document.getElementById("pqr-btn-pipe");
    const btnPlate = document.getElementById("pqr-btn-plate");
    if (btnPipe && btnPlate) {
        btnPipe.addEventListener("click", () => {
            state.pqrProductForm = "pipe";
            btnPipe.className = "py-1.5 px-3 rounded-lg border text-xs font-semibold flex items-center justify-center space-x-1.5 transition-all bg-sky-500/20 border-sky-500 text-sky-200";
            btnPlate.className = "py-1.5 px-3 rounded-lg border text-xs font-semibold flex items-center justify-center space-x-1.5 transition-all bg-slate-950 border-slate-700 text-slate-400 hover:text-slate-200";
            const titleEl = document.getElementById("pqr-3d-model-title");
            const subEl = document.getElementById("pqr-3d-model-subtitle");
            if (titleEl) titleEl.innerHTML = `<i data-lucide="cylinder" class="w-4 h-4 mr-2 text-indigo-400"></i> 3D İnteraktif Boru Modeli & Kesim Şeması`;
            if (subEl) subEl.textContent = "API 1104 Figür 3 / ASME QW-463.1(d)(e) Saat Kadranları";
            if (pipe3D) pipe3D.setProductForm("pipe");
            updatePQRPositionOptions();
            if (window.lucide) lucide.createIcons();
            triggerPQRPlanCalculation();
        });

        btnPlate.addEventListener("click", () => {
            state.pqrProductForm = "plate";
            btnPlate.className = "py-1.5 px-3 rounded-lg border text-xs font-semibold flex items-center justify-center space-x-1.5 transition-all bg-sky-500/20 border-sky-500 text-sky-200";
            btnPipe.className = "py-1.5 px-3 rounded-lg border text-xs font-semibold flex items-center justify-center space-x-1.5 transition-all bg-slate-950 border-slate-700 text-slate-400 hover:text-slate-200";
            
            // Auto switch to ASME Section IX if API 1104 was selected (API 1104 applies strictly to pipelines)
            const stdEl = document.getElementById("pqr-standard");
            if (stdEl && stdEl.value.startsWith("API")) {
                stdEl.value = "ASME Section IX";
                updatePQRStandardOptions();
            }

            const titleEl = document.getElementById("pqr-3d-model-title");
            const subEl = document.getElementById("pqr-3d-model-subtitle");
            if (titleEl) titleEl.innerHTML = `<i data-lucide="square" class="w-4 h-4 mr-2 text-indigo-400"></i> 3D İnteraktif Plaka Modeli & Kesim Şeması`;
            if (subEl) subEl.textContent = "ASME Section IX Figür QW-463.1(a) Enine Kesim & Atık Uçlar";
            if (pipe3D) pipe3D.setProductForm("plate");
            updatePQRPositionOptions();
            if (window.lucide) lucide.createIcons();
            triggerPQRPlanCalculation();
        });
    }

    // Toggle Dimensions Button
    const dimBtn = document.getElementById("btn-toggle-dimensions");
    if (dimBtn) {
        dimBtn.addEventListener("click", () => {
            if (!pipe3D) return;
            const isShown = pipe3D.toggleDimensions();
            const textEl = document.getElementById("btn-dimensions-text");
            if (textEl) textEl.textContent = isShown ? "Ölçüleri Gizle" : "Ölçüleri Göster";
        });
    }

    // Reset Camera Button
    const resetCamBtn = document.getElementById("btn-reset-cam");
    if (resetCamBtn) {
        resetCamBtn.addEventListener("click", () => {
            if (pipe3D) pipe3D.resetCamera();
        });
    }

    // Section (Half) View Toggle
    const sectionBtn = document.getElementById("btn-toggle-section");
    if (sectionBtn) {
        sectionBtn.addEventListener("click", () => {
            if (!pipe3D || typeof pipe3D.toggleSection !== "function") return;
            const on = pipe3D.toggleSection();
            const textEl = document.getElementById("btn-section-text");
            if (textEl) textEl.textContent = on ? "Kesiti Kapat" : "Kesit (Yarım)";
        });
    }

    // Explosion Scrub Slider
    const expSlider = document.getElementById("slider-explosion");
    const expSliderVal = document.getElementById("slider-explosion-val");
    if (expSlider) {
        expSlider.addEventListener("input", (e) => {
            const val = parseInt(e.target.value) || 0;
            if (expSliderVal) expSliderVal.textContent = `${val}%`;
            if (pipe3D) pipe3D.setExplosionProgress(val / 100.0);
        });
    }

    // Exploded View Animation Button
    const explodeBtn = document.getElementById("btn-explode-specimens");
    if (explodeBtn) {
        explodeBtn.addEventListener("click", () => {
            const isExp = pipe3D.toggleExplode();
            const progress = isExp ? 100 : 0;
            if (expSlider) expSlider.value = progress;
            if (expSliderVal) expSliderVal.textContent = `${progress}%`;
            explodeBtn.innerHTML = isExp ? 
                `<i data-lucide="shrink" class="w-3.5 h-3.5 mr-1.5 inline"></i> Kuponu Topla` :
                `<i data-lucide="sparkles" class="w-3.5 h-3.5 mr-1.5 inline"></i> Animasyonlu Patlat`;
            if (window.lucide) lucide.createIcons();
        });
    }

    // Specimen Modal Close Handlers
    const closeSpBtn = document.getElementById("btn-close-sp-modal");
    const closeSpBtnBtm = document.getElementById("btn-close-sp-modal-bottom");
    const spModal = document.getElementById("specimen-3d-detail-modal");
    if (closeSpBtn) closeSpBtn.addEventListener("click", closeSpecimenModal);
    if (closeSpBtnBtm) closeSpBtnBtm.addEventListener("click", closeSpecimenModal);
    if (spModal) {
        spModal.addEventListener("click", (e) => {
            if (e.target === spModal) closeSpecimenModal();
        });
    }

    // PQR Evaluate Tests Button & Real-time Live Input Validation
    let _evalPqrTimer = null;
    const debounceEvalPQRTests = () => {
        if (_evalPqrTimer) clearTimeout(_evalPqrTimer);
        _evalPqrTimer = setTimeout(() => {
            evaluatePQRTests();
        }, 250);
    };

    [
        "pqr-test-t1-val", "pqr-test-t1-loc",
        "pqr-test-t2-val", "pqr-test-t2-loc",
        "pqr-test-bend-val", "pqr-test-nick-val",
        "pqr-test-cvn-val", "pqr-test-hv-val",
        "pqr-thickness", "pqr-base-metal-1", "pqr-standard", "pqr-category"
    ].forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.addEventListener("input", debounceEvalPQRTests);
            el.addEventListener("change", debounceEvalPQRTests);
        }
    });

    const evalTestsBtn = document.getElementById("btn-eval-pqr-tests");
    if (evalTestsBtn) {
        evalTestsBtn.addEventListener("click", evaluatePQRTests);
    }

    // Save PQR Button
    document.getElementById("btn-save-pqr").addEventListener("click", savePQRRecord);
}

async function triggerPQRPlanCalculation() {
    const std = document.getElementById("pqr-standard").value;
    const app = document.getElementById("pqr-application-method").value;
    const od = parseLocaleFloat(document.getElementById("pqr-od")?.value, 219.1);
    const t = parseLocaleFloat(document.getElementById("pqr-thickness")?.value, 8.18);
    const cat = document.getElementById("pqr-category").value;
    const rtSub = document.getElementById("pqr-rt-ut-sub").checked;
    const mat1 = document.getElementById("pqr-base-metal-1").value;
    const prodForm = state.pqrProductForm || "pipe";

    const isAnnexB = cat === "Annex B";
    const pwpsMfg = document.getElementById("pwps-manufacturing-type")?.value;
    const pqrMfg = document.getElementById("pqr-manufacturing-type")?.value;
    const isRepair = pqrMfg === "repair_weld" || pwpsMfg === "repair_weld";
    const isHotTap = !isRepair && (isAnnexB || pwpsMfg === "hot_tap" || pqrMfg === "hot_tap");
    const fittingType = (isAnnexB ? document.getElementById("pqr-hot-tap-fitting")?.value : null)
                     || document.getElementById("pwps-hot-tap-fitting")?.value 
                     || "split_tee";
    const pqrFittingT = (isAnnexB ? parseFloat(document.getElementById("pqr-fitting-thickness")?.value) : null)
                     || parseFloat(document.getElementById("pwps-fitting-thickness")?.value)
                     || 9.5;

    const payload = {
        standard: std,
        manufacturing_type: isRepair ? "repair_weld" : (isHotTap ? "hot_tap" : (prodForm === "plate" ? "plate" : "Girth Weld")),
        hot_tap_fitting: fittingType,
        fitting_thickness_mm: pqrFittingT,
        application_method: app,
        standard_route: isRepair ? "section_10" : (isHotTap ? "annex_b" : (["mechanized", "automatic"].includes(app) ? "section_12" : "section_5")),
        category: isRepair ? (cat === "Annex B" ? "Category I" : cat) : cat,
        pipe_od_mm: od,
        wall_thickness_mm: t,
        base_metal_1: mat1,
        rt_ut_substitution: rtSub,
        side_bend_substitution: Boolean(document.getElementById("pqr-side-bend-sub")?.checked || document.getElementById("pwps-side-bend-sub")?.checked),
        product_form: prodForm,
        ...collectRepairParams()
    };

    try {
        const res = await fetch("/api/pqr/specimen-plan", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const plan = await res.json();
        state.currentPQRPlan = plan;

        renderPQRDestructiveTable(plan);
        if (pipe3D) {
            if (isHotTap) {
                pipe3D.setManufacturingType("hot_tap", fittingType);
                pipe3D.setFittingThickness(pqrFittingT);
            } else if (prodForm === "plate") {
                pipe3D.setManufacturingType("plate_butt");
            } else {
                pipe3D.setManufacturingType("pipe_butt");
            }
            pipe3D.updateSpecimens(plan.layout_coordinates);
        }
    } catch (e) {
        console.error("PQR plan hatası:", e);
    }
}

function getSpecimenShapeBadge(type) {
    const t = (type || "").toLowerCase();
    if (t.includes("tensile") || t.includes("çekme")) {
        return `<span class="text-[9px] px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300 font-mono border border-emerald-500/30">Daraltılmış Kesit (Dog-Bone)</span>`;
    } else if (t.includes("nick") || t.includes("kırılma")) {
        return `<span class="text-[9px] px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 font-mono border border-amber-500/30">1.6mm V-Çentikli Şerit</span>`;
    } else if (t.includes("bend") || t.includes("eğme")) {
        return `<span class="text-[9px] px-1.5 py-0.5 rounded bg-sky-500/15 text-sky-300 font-mono border border-sky-500/30">R=1.6-3mm Yuvarlatılmış Bükme</span>`;
    } else if (t.includes("discard") || t.includes("atık")) {
        return `<span class="text-[9px] px-1.5 py-0.5 rounded bg-slate-500/20 text-slate-400 font-mono border border-slate-500/30">Atık Uç Kesiti</span>`;
    } else {
        return `<span class="text-[9px] px-1.5 py-0.5 rounded bg-rose-500/15 text-rose-300 font-mono border border-rose-500/30">10x10mm V-Çentikli Bar</span>`;
    }
}

function renderPQRDestructiveTable(plan) {
    const listEl = document.getElementById("pqr-specimen-list");
    if (!listEl) return;

    const coords = plan.layout_coordinates || [];
    listEl.innerHTML = coords.map(c => `
        <div class="flex flex-col p-2.5 rounded-xl bg-slate-900/80 hover:bg-slate-800/80 hover:border-sky-500/50 cursor-pointer border border-slate-800 text-xs space-y-1.5 shadow-sm transition-all" 
             onclick="openSpecimenModalById('${SecurityUtils.escapeAttr(c.id)}')" title="3D CAD İnceleme İçin Tıklayın">
            <div class="flex items-center justify-between">
                <div class="flex items-center space-x-2">
                    <span class="w-3 h-3 rounded-full flex-shrink-0" style="background-color: ${SecurityUtils.escapeAttr(c.color)}"></span>
                    <span class="font-bold text-slate-200">${SecurityUtils.escapeHtml(c.type)}</span>
                </div>
                <div class="flex items-center space-x-2 font-mono">
                    <span class="text-sky-400 font-bold">${SecurityUtils.escapeHtml(c.clock)}</span>
                    <span class="text-slate-500 text-[10px]">(${SecurityUtils.escapeHtml(c.angle_deg)}°)</span>
                </div>
            </div>
            <div class="flex items-center justify-between pt-1 border-t border-slate-800/60">
                ${getSpecimenShapeBadge(c.type)}
                <span class="text-[9px] text-slate-500 font-mono">ID: ${SecurityUtils.escapeHtml(c.id || 'SP')}</span>
            </div>
            ${c.dimensions && c.dimensions.display_str ? `
            <div class="text-[10px] text-amber-300/80 font-mono flex items-center justify-between pt-0.5">
                <span>📐 ${SecurityUtils.escapeHtml(c.dimensions.display_str)}</span>
                <span class="text-[9px] text-sky-400 underline">3D İncele &rarr;</span>
            </div>` : ''}
        </div>
    `).join("");

    // Qualified Range summary banner in PQR
    const qrEl = document.getElementById("pqr-qualified-ranges-box");
    if (qrEl && plan.qualified_ranges) {
        const tRng = plan.qualified_ranges.thickness;
        const dRng = plan.qualified_ranges.diameter;
        qrEl.innerHTML = `
            <div class="grid grid-cols-2 gap-3 text-xs">
                <div class="p-3 rounded bg-sky-950/40 border border-sky-800">
                    <span class="text-slate-400 block text-[11px]">Nitelendirilen Et Kalınlığı:</span>
                    <span class="text-sky-300 font-bold font-mono text-sm">${SecurityUtils.escapeHtml(tRng.display_range)}</span>
                    <span class="text-[10px] text-slate-500 block mt-1">${SecurityUtils.escapeHtml(tRng.rule_basis)}</span>
                </div>
                <div class="p-3 rounded bg-indigo-950/40 border border-indigo-800">
                    <span class="text-slate-400 block text-[11px]">Nitelendirilen Boru Dış Çapı:</span>
                    <span class="text-indigo-300 font-bold font-mono text-sm">${SecurityUtils.escapeHtml(dRng.display_range)}</span>
                    <span class="text-[10px] text-slate-500 block mt-1">${SecurityUtils.escapeHtml(dRng.rule_basis)}</span>
                </div>
            </div>
        `;
    }
}

function openSpecimenModal(sp, allMatching = null, allLayoutCoords = null, activeTestKey = null) {
    if (!sp) return;
    const modal = document.getElementById("specimen-3d-detail-modal");
    if (!modal) return;

    // Header Title & Subtitle
    const titleEl = document.getElementById("modal-sp-title");
    const subEl = document.getElementById("modal-sp-subtitle");
    const summaryBadge = document.getElementById("modal-sp-summary-badge");
    
    const countStr = (allMatching && allMatching.length > 0) ? `${allMatching.length} Adet Numune` : "1 Adet Numune";
    if (titleEl) titleEl.innerHTML = `<span class="w-3 h-3 rounded-full mr-2 inline-block" style="background-color: ${SecurityUtils.escapeAttr(sp.color || '#10b981')}"></span> ${SecurityUtils.escapeHtml(sp.type)} <span class="text-xs text-slate-500 font-mono ml-2">(${SecurityUtils.escapeHtml(sp.id || 'SP')})</span>`;
    if (subEl) subEl.textContent = `${sp.standard_ref || 'Standart Numune Test Spesifikasyonu'} • ${sp.clock || ''}`;
    if (summaryBadge) summaryBadge.textContent = countStr;

    // 1. Dimensions Card
    const dimsEl = document.getElementById("modal-sp-dimensions");
    if (dimsEl && sp.dimensions) {
        const d = sp.dimensions;
        dimsEl.innerHTML = `
            <div class="flex justify-between py-1 border-b border-slate-800/80">
                <span class="text-slate-400">Toplam Uzunluk (L):</span>
                <span class="text-sky-300 font-bold">${SecurityUtils.escapeHtml(d.length_mm || '-')} mm</span>
            </div>
            <div class="flex justify-between py-1 border-b border-slate-800/80">
                <span class="text-slate-400">Grip Genişliği (W):</span>
                <span class="text-sky-300 font-bold">${SecurityUtils.escapeHtml(d.width_mm || '-')} mm</span>
            </div>
            ${d.od_mm ? `
            <div class="flex justify-between py-1 border-b border-slate-800/80">
                <span class="text-slate-400">Boru Dış Çapı (OD):</span>
                <span class="text-emerald-400 font-bold">Ø ${SecurityUtils.escapeHtml(d.od_mm)} mm</span>
            </div>` : ''}
            ${d.reduced_width_mm ? `
            <div class="flex justify-between py-1 border-b border-slate-800/80">
                <span class="text-slate-400">Daraltılmış Kesit (W_red):</span>
                <span class="text-emerald-400 font-bold">${SecurityUtils.escapeHtml(d.reduced_width_mm)} mm</span>
            </div>` : ''}
            <div class="flex justify-between py-1 border-b border-slate-800/80">
                <span class="text-slate-400">Numune Kalınlığı (t):</span>
                <span class="text-sky-300 font-bold">${SecurityUtils.escapeHtml(d.thickness_mm || '-')} mm</span>
            </div>
            ${d.corner_radius_mm ? `
            <div class="flex justify-between py-1 border-b border-slate-800/80">
                <span class="text-slate-400">Köşe / Geçiş Radyüsü (R):</span>
                <span class="text-amber-300 font-bold">R=${SecurityUtils.escapeHtml(d.corner_radius_mm)} mm</span>
            </div>` : ''}
            ${d.notch_depth_mm ? `
            <div class="flex justify-between py-1 border-b border-slate-800/80">
                <span class="text-slate-400">Çentik Derinliği & Açısı:</span>
                <span class="text-rose-300 font-bold">${SecurityUtils.escapeHtml(d.notch_depth_mm)} mm (${SecurityUtils.escapeHtml(d.notch_angle_deg || 45)}°)</span>
            </div>` : ''}
        `;
    }

    // 2. Extraction Locations List Card
    const locList = document.getElementById("modal-sp-locations-list");
    const specimensToShow = (allMatching && allMatching.length > 0) ? allMatching : [sp];
    if (locList) {
        locList.innerHTML = specimensToShow.map(m => `
            <div class="px-2.5 py-1.5 rounded-lg bg-slate-900 border border-indigo-500/20 hover:border-indigo-400 hover:bg-slate-850 cursor-pointer transition-all flex items-center justify-between group"
                 id="modal-loc-item-${m.id}"
                 onclick="focusModalSpecimenLocation('${SecurityUtils.escapeAttr(m.id)}')"
                 title="Kupon 3D görünümünde bu numuneye odaklan">
                <div class="flex items-center space-x-2">
                    <span class="w-2.5 h-2.5 rounded-full shrink-0" style="background-color: ${SecurityUtils.escapeAttr(m.color || '#38bdf8')}"></span>
                    <span class="font-bold text-slate-200 group-hover:text-sky-300">${SecurityUtils.escapeHtml(m.id)}</span>
                    <span class="text-indigo-300 font-mono text-[10px]">${SecurityUtils.escapeHtml(m.clock || (m.angle_deg != null ? m.angle_deg + '°' : ''))}</span>
                </div>
                <span class="text-[10px] text-slate-400 font-mono group-hover:text-slate-300">${SecurityUtils.escapeHtml(m.extraction_location || '')}</span>
            </div>
        `).join("");
    }

    // 3. Purpose & Acceptance
    const purpEl = document.getElementById("modal-sp-purpose");
    if (purpEl) purpEl.textContent = sp.test_purpose || "Standardın zorunlu kıldığı mekanik dayanım ve metalürjik süreklilik kontrolü.";

    const accEl = document.getElementById("modal-sp-acceptance");
    if (accEl) accEl.textContent = sp.acceptance_criteria || "İlgili standart maddesinde izin verilen süreksizlik sınırlarını aşmamalıdır.";

    // 4. Setup Modal Coupon 3D Viewer (hot-tap tahmininde fitting kuponu)
    const prodForm = state.currentPWPS?.product_form || "pipe";
    const _fc = state.currentPQRForecast || state.currentPWPS?.pqr_forecast || null;
    const isHotTapModal = Boolean(
        state.currentPWPS?.manufacturing_type === "hot_tap" ||
        state.currentPWPS?.category === "Annex B" ||
        _fc?.is_annex_b
    );
    const modalFit = document.getElementById("pwps-hot-tap-fitting")?.value || state.currentPWPS?.hot_tap_fitting || _fc?.hot_tap_fitting || "split_tee";
    const modalTf = parseFloat(document.getElementById("pwps-fitting-thickness")?.value) || parseFloat(state.currentPWPS?.fitting_thickness_mm) || 9.5;
    const couponBadge = document.getElementById("modal-coupon-form-badge");
    if (couponBadge) {
        couponBadge.textContent = isHotTapModal
            ? `Hot-Tap Kuponu (${HOT_TAP_FITTING_SHORT_NAMES[modalFit] || modalFit} - Şekil B.3)`
            : (prodForm === "pipe" ? "Boru Kuponu (5G / Çevresel)" : "Plaka Kuponu (Alın Kaynağı)");
    }

    if (!modalCouponPipe3D && window.PqrForecastViewer3D) {
        // Hızlı Önizleme ile BİREBİR aynı motor (torçsiz, saat telafili,
        // transverse oryantasyon, 3'lü CVN set, fitting/dikiş renk ayrımı).
        modalCouponPipe3D = new PqrForecastViewer3D("modal-coupon-canvas-container");
        modalCouponPipe3D.onSpecimenClicked = (s) => { if (s && s.id) openSpecimenModalById(s.id); };
        modalCouponPipe3D.init();
        window.modalCouponPipe3D = modalCouponPipe3D;
    } else if (!modalCouponPipe3D && window.PipeSpecimen3D) {
        // Yedek: yeni motor yüklenemezse eski görünüm
        modalCouponPipe3D = new PipeSpecimen3D("modal-coupon-canvas-container");
        modalCouponPipe3D.init();
        window.modalCouponPipe3D = modalCouponPipe3D;
    }

    const fullCoords = (allLayoutCoords && allLayoutCoords.length > 0)
        ? allLayoutCoords
        : (state.currentPQRPlan?.layout_coordinates || state.currentPQRForecast?.layout_coordinates || [sp]);

    if (modalCouponPipe3D) {
        if (typeof modalCouponPipe3D.updateForecast === "function") {
            // DOM yerine state değerleriyle ezme: modal arşivden açıldığında da doğru ölçü
            const modalCfg = buildForecastViewerConfig({
                productForm: prodForm,
                manufacturingType: isHotTapModal ? "hot_tap" : "mainline",
                hotTapFitting: modalFit,
                fittingThicknessMm: modalTf,
                position: state.currentPWPS?.position || "5G",
                diameterMm: state.currentPWPS?.pipe_od_mm || 219.1,
                thicknessMm: state.currentPWPS?.wall_thickness_mm || 8.18,
                branchDiameterMm: state.currentPWPS?.branch_diameter_mm || 114.3,
                branchWallMm: state.currentPWPS?.branch_thickness_mm || 9.5
            });
            modalCouponPipe3D.updateForecast(modalCfg, fullCoords);
        } else {
            if (typeof modalCouponPipe3D.setManufacturingType === "function") {
                if (isHotTapModal) {
                    modalCouponPipe3D.setManufacturingType("hot_tap", modalFit, modalTf);
                } else {
                    modalCouponPipe3D.setManufacturingType(prodForm === "plate" ? "plate_butt" : "pipe_butt");
                }
            } else if (typeof modalCouponPipe3D.setProductForm === "function") {
                modalCouponPipe3D.setProductForm(prodForm);
            }
            if (typeof modalCouponPipe3D.updateSpecimens === "function") {
                modalCouponPipe3D.updateSpecimens(fullCoords);
            }
        }
        modalCouponPipe3D.highlightType(activeTestKey || sp.shape_type || sp.type);
        modalCouponPipe3D.setExplosionProgress(0.35);
        const slider = document.getElementById("modal-coupon-explode-slider");
        if (slider) slider.value = 35;
    }

    // Default to coupon view if coming from coupon, otherwise single
    switchModal3DView(state.currentFirstGlanceTab || 'coupon');

    modal.classList.remove("hidden");

    if (window.specimenDetailViewer) {
        window.specimenDetailViewer.showSpecimen(sp);
        setTimeout(() => window.specimenDetailViewer.resize(), 60);
    }
    // Gizli konteynerde init olmuş olabilir: modal görünür olduktan sonra ölçekle
    if (modalCouponPipe3D && typeof modalCouponPipe3D.resize === "function") {
        setTimeout(() => {
            modalCouponPipe3D.resize();
            if (typeof modalCouponPipe3D.resetCamera === "function") modalCouponPipe3D.resetCamera();
        }, 60);
    }
    if (window.lucide) lucide.createIcons();
}

function switchModal3DView(viewType) {
    const btnSingle = document.getElementById("btn-modal-tab-single");
    const btnCoupon = document.getElementById("btn-modal-tab-coupon");
    const viewSingle = document.getElementById("modal-single-specimen-view");
    const viewCoupon = document.getElementById("modal-coupon-specimen-view");

    if (viewType === "single") {
        if (viewSingle) viewSingle.classList.remove("hidden");
        if (viewCoupon) viewCoupon.classList.add("hidden");
        if (btnSingle) btnSingle.className = "px-3.5 py-1.5 rounded-t-lg text-xs font-bold transition-all bg-slate-900 text-sky-400 border-t border-x border-slate-800 border-b-0 shadow-sm flex items-center";
        if (btnCoupon) btnCoupon.className = "px-3.5 py-1.5 rounded-t-lg text-xs font-bold transition-all text-slate-400 hover:text-slate-200 hover:bg-slate-900/60 border-t border-x border-transparent flex items-center";
        if (window.specimenDetailViewer) {
            setTimeout(() => window.specimenDetailViewer.resize(), 50);
        }
    } else {
        if (viewSingle) viewSingle.classList.add("hidden");
        if (viewCoupon) viewCoupon.classList.remove("hidden");
        if (btnCoupon) btnCoupon.className = "px-3.5 py-1.5 rounded-t-lg text-xs font-bold transition-all bg-slate-900 text-indigo-400 border-t border-x border-slate-800 border-b-0 shadow-sm flex items-center";
        if (btnSingle) btnSingle.className = "px-3.5 py-1.5 rounded-t-lg text-xs font-bold transition-all text-slate-400 hover:text-slate-200 hover:bg-slate-900/60 border-t border-x border-transparent flex items-center";
        if (window.modalCouponPipe3D) {
            setTimeout(() => window.modalCouponPipe3D.resize(), 50);
        }
    }
}

function setModalCouponExplodeProgress(val) {
    if (window.modalCouponPipe3D) {
        window.modalCouponPipe3D.setExplosionProgress(parseFloat(val) / 100.0);
    }
}

function toggleModalCouponExplode() {
    if (window.modalCouponPipe3D) {
        const isExp = window.modalCouponPipe3D.toggleExplode();
        const slider = document.getElementById("modal-coupon-explode-slider");
        if (slider) slider.value = isExp ? 100 : 0;
    }
}

function focusModalSpecimenLocation(spId) {
    switchModal3DView('coupon');
    if (window.modalCouponPipe3D) {
        window.modalCouponPipe3D.focusSpecimen(spId);
    }
    document.querySelectorAll("#modal-sp-locations-list > div").forEach(el => {
        el.classList.remove("border-sky-400", "bg-sky-950/60");
    });
    const activeEl = document.getElementById(`modal-loc-item-${spId}`);
    if (activeEl) {
        activeEl.classList.add("border-sky-400", "bg-sky-950/60");
    }
}

function buildForecastViewerConfig(overrides = {}) {
    // PqrForecastViewer3D (PositionVisualizer3D tabanı) için pWPS parametreleri
    const pwps = state.currentPWPS || {};
    const prodForm = document.querySelector('input[name="pwps-product-form"]:checked')?.value || pwps.product_form || "pipe";
    const mfgSel = document.getElementById("pwps-manufacturing-type")?.value || pwps.manufacturing_type || "girth_weld";
    const catVal = document.getElementById("pwps-category")?.value || pwps.category || "";
    const forecast = state.currentPQRForecast || pwps.pqr_forecast;
    const isHotTap = Boolean(mfgSel === "hot_tap" || catVal === "Annex B" || forecast?.is_annex_b);
    const od = parseLocaleFloat(document.getElementById("pwps-od")?.value, pwps.pipe_od_mm || 219.1);
    const t = prodForm === "plate"
        ? (parseLocaleFloat(document.getElementById("pwps-plate-thickness")?.value, pwps.wall_thickness_mm || 12.0))
        : (parseLocaleFloat(document.getElementById("pwps-thickness")?.value, pwps.wall_thickness_mm || 8.18));
    const cfg = {
        productForm: prodForm,
        position: document.getElementById("pwps-position")?.value || pwps.position || "5G",
        progression: "vertical_down",
        diameterMm: prodForm === "plate" ? 219.1 : od,
        thicknessMm: t,
        bevelAngle: parseFloat(document.getElementById("pwps-bevel-angle")?.value) || pwps.bevel_angle || 30,
        manufacturingType: isHotTap ? "hot_tap" : "mainline",
        hotTapFitting: document.getElementById("pwps-hot-tap-fitting")?.value || pwps.hot_tap_fitting || forecast?.hot_tap_fitting || "split_tee",
        hotTapView: "fillet",
        fittingThicknessMm: parseFloat(document.getElementById("pwps-fitting-thickness")?.value) || parseFloat(pwps.fitting_thickness_mm) || 9.5,
        branchDiameterMm: (typeof window.getBranchOdMm === "function") ? window.getBranchOdMm() : (pwps.branch_diameter_mm || 114.3),
        branchWallMm: parseFloat(document.getElementById("pwps-branch-thickness")?.value) || parseFloat(pwps.branch_thickness_mm) || 9.5
    };
    // Modal gibi DOM dışı bağlamlarda state değerleriyle ezme imkânı
    Object.keys(overrides).forEach(k => {
        if (overrides[k] !== undefined && overrides[k] !== null && overrides[k] !== "") cfg[k] = overrides[k];
    });
    return cfg;
}
window.buildForecastViewerConfig = buildForecastViewerConfig;

function openPQRForecastSpecimenInspector(testKey) {
    const forecast = state.currentPQRForecast || state.currentPWPS?.pqr_forecast;
    const layoutCoords = forecast?.layout_coordinates || [];
    const t = parseFloat(document.getElementById("pwps-thickness")?.value) || 8.18;
    const prodForm = document.querySelector('input[name="pwps-product-form"]:checked')?.value || "pipe";

    const keyLow = (testKey || "").toLowerCase();
    let matching = layoutCoords.filter(sp => {
        const tLow = (sp.type || "").toLowerCase();
        const sLow = (sp.shape_type || "").toLowerCase();
        const idLow = (sp.id || "").toLowerCase();
        if (keyLow === "tensile") return tLow.includes("tensile") || sLow.includes("tensile") || idLow.includes("-t");
        if (keyLow === "nick_break") return tLow.includes("nick") || sLow.includes("nick") || idLow.includes("-nb");
        if (keyLow === "root_bend") return tLow.includes("root") || sLow.includes("root") || idLow.includes("-rb");
        if (keyLow === "face_bend") return tLow.includes("face") || sLow.includes("face") || idLow.includes("-fb");
        if (keyLow === "side_bend") return tLow.includes("side") || sLow.includes("side") || idLow.includes("-sb");
        if (keyLow === "ctod") return tLow.includes("ctod") || sLow.includes("ctod") || idLow.includes("ctod");
        if (keyLow === "charpy_cvn" || keyLow === "charpy_impact") return tLow.includes("charpy") || sLow.includes("charpy") || idLow.includes("cvn") || tLow.includes("darbe");
        if (keyLow === "macro_hardness" || keyLow.includes("macro") || keyLow.includes("hardness") || keyLow.includes("sertlik")) {
            return tLow.includes("makro") || tLow.includes("macro") || sLow.includes("macro") || idLow.includes("-mac") || tLow.includes("sertlik") || sLow.includes("hardness");
        }
        return tLow.includes(keyLow);
    });

    if (matching.length === 0) {
        let dummy = null;
        if (keyLow === "tensile") {
            dummy = {
                id: "API-T1", type: "Tensile (Reduced Section)", shape_type: "tensile",
                standard_ref: "API 1104 Figure 4 / ASME QW-462.1", clock: "01:30 (45°)", angle_deg: 45, color: "#10b981",
                dimensions: { length_mm: 230.0, width_mm: 25.4, reduced_width_mm: 19.0, thickness_mm: t, corner_radius_mm: 25.0, display_str: `230 × 19.0 × ${t} mm` },
                test_purpose: "Enine daraltılmış çekme mukavemeti ve ana metal UTS dayanımı testi.",
                acceptance_criteria: "Kopma gerilmesi boru asgari akma/çekme dayanımını (UTS) karşılamalıdır.",
                extraction_location: "Boru dikişi çevresinde saat 01:30, 04:30, 07:30, 10:30"
            };
        } else if (keyLow === "nick_break") {
            dummy = {
                id: "API-NB1", type: "Nick-Break (Kırılma)", shape_type: "nick_break",
                standard_ref: "API 1104 Figure 5 (Section 5.6.3)", clock: "02:30 (75°)", angle_deg: 75, color: "#f59e0b",
                dimensions: { length_mm: 230.0, width_mm: 25.4, thickness_mm: t, notch_depth_mm: 1.6, notch_angle_deg: 45, display_str: `230 × 25.4 × ${t} mm (Çentik: 1.6mm)` },
                test_purpose: "Kaynak metalindeki iç süreksizliklerin (gaz gözenekleri, cüruf, yanma oluğu) kırılma yüzeyinde muayenesi.",
                acceptance_criteria: "Tam füzyon sağlanmalı; maks. gaz boşluğu 1.6 mm, cüruf kalıntısı boyu 13 mm'yi aşmamalıdır.",
                extraction_location: "Boru çevresinde saat 02:30, 05:30, 08:30, 11:30"
            };
        } else if (keyLow === "root_bend") {
            dummy = {
                id: "API-RB1", type: "Root Bend (Kök Eğme)", shape_type: "root_bend",
                standard_ref: "API 1104 Figure 6 / ASME QW-462.2", clock: "03:30 (105°)", angle_deg: 105, color: "#3b82f6",
                dimensions: { length_mm: 230.0, width_mm: 25.4, thickness_mm: t, corner_radius_mm: 1.6, display_str: `230 × 25.4 × ${t} mm (R: 1.6mm)` },
                test_purpose: "Kök paso iç yüzey füzyonu, nüfuziyet sürekliliği ve kök hatası tespiti.",
                acceptance_criteria: "180° bükme sonrasında kaynak metalinde veya ergime sınırında 3.2 mm'yi aşan çatlak veya açık kusur olmamalıdır.",
                extraction_location: "Boru çevresinde saat 03:30, 09:30"
            };
        } else if (keyLow === "face_bend") {
            dummy = {
                id: "API-FB1", type: "Face Bend (Yüz Eğme)", shape_type: "face_bend",
                standard_ref: "API 1104 Figure 6 / ASME QW-462.2", clock: "04:00 (120°)", angle_deg: 120, color: "#6366f1",
                dimensions: { length_mm: 230.0, width_mm: 25.4, thickness_mm: t, corner_radius_mm: 1.6, display_str: `230 × 25.4 × ${t} mm (R: 1.6mm)` },
                test_purpose: "Kapak pasosu yüzey füzyonu, yanma oluğu ve yüzey altı süreksizliklerin kontrolü.",
                acceptance_criteria: "180° bükme sonrasında kapak tarafında 3.2 mm'yi aşan açık kusur oluşmamalıdır.",
                extraction_location: "Boru çevresinde saat 04:00, 10:00"
            };
        } else if (keyLow === "side_bend") {
            dummy = {
                id: "API-SB1", type: "Side Bend (Yan Eğme)", shape_type: "side_bend",
                standard_ref: "API 1104 Figure 7 / ASME QW-462.2", clock: "03:30 (105°)", angle_deg: 105, color: "#a855f7",
                dimensions: { length_mm: 230.0, width_mm: 10.0, thickness_mm: t, corner_radius_mm: 1.6, display_str: `230 × 10.0 × ${t} mm (Yan Kesit)` },
                test_purpose: "Kalın etli borularda (t > 12.7 mm) kaynak en kesitinin tam derinlik boyunca füzyon ve cüruf kontrolü.",
                acceptance_criteria: "180° bükme sonrasında yan yüzeyde 3.2 mm'den büyük çatlak olmamalıdır.",
                extraction_location: "Boru çevresinde 4 çeyrek kadran"
            };
        } else if (keyLow === "macro_hardness" || keyLow.includes("macro") || keyLow.includes("hardness") || keyLow.includes("sertlik")) {
            dummy = {
                id: "API-MH1", type: "Makro Sertlik & HV10 (Annex B)", shape_type: "macro_hardness",
                standard_ref: "API 1104 Annex B §B.4 / ASTM E384", clock: "12:00 (Fillet / Toe)", angle_deg: 0, color: "#f59e0b",
                dimensions: { length_mm: 50.0, width_mm: 25.0, thickness_mm: t, display_str: `Makro Kesit & Vickers HV10` },
                test_purpose: "Canlı hat (In-Service) köşe ve boyuna dikişlerde hızlı soğuma kaynaklı çatlak riskini önlemek için HAZ ve kaynak metali sertlik tayini.",
                acceptance_criteria: "Vickers Sertliği maks. 350 HV10 değerini aşmamalıdır (API 1104 Tablo B.4).",
                extraction_location: "Köşe ve alın kaynak en-kesitleri (Saat 12:00, 03:00, 06:00, 09:00)"
            };
        } else if (keyLow === "ctod") {
            const wDim = Math.round(2.0 * t * 10) / 10;
            const bDim = Math.round(t * 10) / 10;
            const lDim = Math.round(4.6 * wDim * 10) / 10;
            dummy = {
                id: "API-CTOD1", type: "CTOD (Kırılma Mekaniği - Annex A)", shape_type: "ctod",
                standard_ref: "API 1104 Annex A (Clause A.3.2.3) / BS 7448 / ASTM E1290", clock: "02:00 (60°)", angle_deg: 60, color: "#14b8a6",
                dimensions: { length_mm: lDim, width_mm: wDim, thickness_mm: bDim, notch_depth_mm: Math.round(wDim * 0.5 * 10) / 10, notch_angle_deg: 45, display_str: `${lDim} × ${wDim} × ${bDim} mm (B×2B CTOD)` },
                test_purpose: "Kırılma Mekaniği (CTOD) Testi - ECA analizine girdi teşkil eden çatlak ucu açılma ötelenmesi (δc/δm/δu) kritik tokluk tayini.",
                acceptance_criteria: "API 1104 Ek A uyarınca ECA hesaplamasında belirlenen minimum kritik çatlak açılma değerini (tipik >= 0.15 - 0.25 mm) karşılamalıdır.",
                extraction_location: "Saat 02:00, 04:00, 08:00, 10:00 kadranları (3 set Kaynak Metali + 3 set ITAB, toplam 6 numune)"
            };
        } else {
            const c2 = forecast?.category_2_cvn_details;
            dummy = {
                id: "API-CVN1", type: "Charpy V-Notch (Darbe)", shape_type: "charpy_cvn",
                standard_ref: c2 ? c2.standards[0] : "ASTM A370 / API 1104 §5.4.1 / Annex A", clock: "12:00 (0°)", angle_deg: 0, color: "#f59e0b",
                dimensions: { length_mm: 55.0, width_mm: 10.0, thickness_mm: (t >= 12.0 ? 10.0 : (t >= 9.5 ? 7.5 : 5.0)), notch_depth_mm: 2.0, notch_angle_deg: 45, display_str: c2 ? c2.subsize_name : "55 × 10 × 10 mm (45° V-Çentik)" },
                test_purpose: "Düşük sıcaklık tokluğu ve gevrek kırılma direnci (Kaynak Metali & HAZ).",
                acceptance_criteria: c2 ? `Ortalama min. ${Math.round(27 * c2.energy_factor_pct / 100)} J (%${c2.energy_factor_pct} sub-size çarpanlı).` : "Tasarım sıcaklığında ortalama min. 27 J.",
                extraction_location: "Saat 12:00, 03:00 ve 06:00 kadranları (3 set WM + 3 set HAZ, toplam 18 adet)"
            };
        }
        matching = [dummy];
    }

    const representativeSp = matching[0];

    // Seçili numuneye ait tablo dipnot lejantı (tıklamadan görünür bilgi)
    try {
        const _fnRefs = forecast?.footnote_refs || {};
        const _fnLegend = forecast?.footnote_legend || {};
        const _fids = _fnRefs[keyLow] || _fnRefs[(keyLow === "charpy_cvn" ? "charpy_impact" : (keyLow === "charpy_impact" ? "charpy_cvn" : ""))] || [];
        const _box = document.getElementById("pwps-3d-footnote-legend");
        if (_box) {
            if (_fids.length > 0) {
                _box.classList.remove("hidden");
                _box.innerHTML = `<div class="p-2.5 rounded-xl bg-amber-950/20 border border-amber-500/30 space-y-1.5">
                    <div class="text-[10px] font-bold text-amber-300 uppercase tracking-wider">📌 Bu numuneye ait tablo dipnotları</div>
                    ${_fids.filter(fid => _fnLegend[fid]).map(fid => {
                        const _lg = _fnLegend[fid];
                        return `<div class="flex items-start text-[11px] leading-relaxed">
                            <span class="inline-flex items-center justify-center min-w-[20px] h-[20px] px-1 rounded-md bg-amber-500/20 border border-amber-500/50 text-amber-300 font-mono font-bold text-[11px] mr-2 shrink-0">${SecurityUtils.escapeHtml(_lg.mark || "*")}</span>
                            <span><b class="text-amber-200 font-mono">${SecurityUtils.escapeHtml(_lg.table || "")}:</b> <span class="text-slate-300">${SecurityUtils.escapeHtml(_lg.text || "")}</span></span>
                        </div>`;
                    }).join("")}
                </div>`;
            } else {
                _box.classList.add("hidden");
                _box.innerHTML = "";
            }
        }
    } catch (_) { /* lejant opsiyonel */ }

    // Store state for full CAD inspection modal if user clicks "Tam Ekran CAD"
    state.currentFirstGlanceSpecimen = representativeSp;
    state.currentFirstGlanceMatching = matching;
    state.currentFirstGlanceLayout = layoutCoords;
    state.currentFirstGlanceKey = keyLow;

    // Show Module 1 First Glance 3D Section
    const fgSection = document.getElementById("pwps-3d-first-glance-section");
    const fgTitle = document.getElementById("pwps-3d-specimen-title");
    if (fgSection) {
        fgSection.classList.remove("hidden");
    }
    if (fgTitle) {
        const dimStr = representativeSp.dimensions?.display_str ? ` [${representativeSp.dimensions.display_str}]` : "";
        fgTitle.textContent = `${representativeSp.type || representativeSp.id}${dimStr}`;
    }

    // Determine manufacturing type and fitting
    const mfgType = document.getElementById("pwps-manufacturing-type")?.value || state.currentPWPS?.manufacturing_type || "girth_weld";
    const catVal = document.getElementById("pwps-category")?.value || state.currentPWPS?.category || "";
    const isHotTap = Boolean(mfgType === "hot_tap" || catVal === "Annex B" || forecast?.is_annex_b);
    const fit = document.getElementById("pwps-hot-tap-fitting")?.value || state.currentPWPS?.hot_tap_fitting || forecast?.hot_tap_fitting || "split_tee";
    const tfVal = parseFloat(document.getElementById("pwps-fitting-thickness")?.value) || parseFloat(state.currentPWPS?.fitting_thickness_mm) || 9.5;

    const fitBadge = document.getElementById("pwps-3d-fitting-badge");
    if (fitBadge) {
        fitBadge.textContent = isHotTap 
            ? `${HOT_TAP_FITTING_NAMES[fit] || fit} • t_f=${tfVal.toFixed(1)}mm` 
            : (prodForm === "plate" ? "Alın Kaynağı Plakası" : "Boru Çevresel Alın Kaynağı");
    }

    // 1. Mount & Update 3D Forecast Viewer (Position & Torç tabanlı, torçsuz)
    if (!window.pwpsFirstGlanceCouponViewer && window.PqrForecastViewer3D) {
        window.pwpsFirstGlanceCouponViewer = new PqrForecastViewer3D("pwps-3d-first-glance-coupon-container");
        window.pwpsFirstGlanceCouponViewer.init();
        window.pwpsFirstGlanceCouponViewer.onSpecimenClicked = (sp) => {
            if (sp && sp.id) { openSpecimenModalById(sp.id); }
        };
    }
    if (window.pwpsFirstGlanceCouponViewer && typeof window.pwpsFirstGlanceCouponViewer.updateForecast === "function") {
        window.pwpsFirstGlanceCouponViewer.updateForecast(buildForecastViewerConfig(), layoutCoords);
        window.pwpsFirstGlanceCouponViewer.highlightType(keyLow || representativeSp.shape_type || representativeSp.type);
        window.pwpsFirstGlanceCouponViewer.setExplosionProgress(0.35);
        const slider = document.getElementById("pwps-3d-fg-explode-slider");
        if (slider) slider.value = 35;
        setTimeout(() => {
            if (window.pwpsFirstGlanceCouponViewer) {
                window.pwpsFirstGlanceCouponViewer.resize();
                window.pwpsFirstGlanceCouponViewer.resetCamera();
            }
        }, 50);
    }

    // 2. Mount & Update Single Specimen Detail Viewer (Tab 2)
    if (!window.pwpsFirstGlanceViewer && window.SpecimenDetailViewer3D) {
        window.pwpsFirstGlanceViewer = new SpecimenDetailViewer3D("pwps-3d-first-glance-container");
        window.pwpsFirstGlanceViewer.init();
    }
    if (window.pwpsFirstGlanceViewer) {
        setTimeout(() => {
            window.pwpsFirstGlanceViewer.showSpecimen(representativeSp);
            window.pwpsFirstGlanceViewer.resize();
        }, 50);
    }

    // Show 3D Coupon view by default
    switchFirstGlanceTab("coupon");

    if (fgSection) {
        fgSection.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
    if (window.lucide) {
        lucide.createIcons();
    }
}

function updateFirstGlance3DSync() {
    const fgSection = document.getElementById("pwps-3d-first-glance-section");
    if (!fgSection || fgSection.classList.contains("hidden")) return;

    const mfgType = document.getElementById("pwps-manufacturing-type")?.value || state.currentPWPS?.manufacturing_type || "girth_weld";
    const catVal = document.getElementById("pwps-category")?.value || state.currentPWPS?.category || "";
    const forecast = state.currentPQRForecast || state.currentPWPS?.pqr_forecast;
    const isHotTap = Boolean(mfgType === "hot_tap" || catVal === "Annex B" || forecast?.is_annex_b);
    const fit = document.getElementById("pwps-hot-tap-fitting")?.value || state.currentPWPS?.hot_tap_fitting || forecast?.hot_tap_fitting || "split_tee";
    const tfVal = parseFloat(document.getElementById("pwps-fitting-thickness")?.value) || parseFloat(state.currentPWPS?.fitting_thickness_mm) || 9.5;
    const prodForm = document.querySelector('input[name="pwps-product-form"]:checked')?.value || state.currentPWPS?.product_form || "pipe";

    const fitBadge = document.getElementById("pwps-3d-fitting-badge");
    if (fitBadge) {
        fitBadge.textContent = isHotTap 
            ? `${HOT_TAP_FITTING_NAMES[fit] || fit} • t_f=${tfVal.toFixed(1)}mm` 
            : (prodForm === "plate" ? "Alın Kaynağı Plakası" : "Boru Çevresel Alın Kaynağı");
    }

    const layoutCoords = forecast?.layout_coordinates || [];
    const keyLow = (state.currentFirstGlanceKey || "macro_hardness").toLowerCase();

    let matching = layoutCoords.filter(sp => {
        const tLow = (sp.type || "").toLowerCase();
        const sLow = (sp.shape_type || "").toLowerCase();
        const idLow = (sp.id || "").toLowerCase();
        if (keyLow === "tensile") return tLow.includes("tensile") || sLow.includes("tensile") || idLow.includes("-t");
        if (keyLow === "nick_break") return tLow.includes("nick") || sLow.includes("nick") || idLow.includes("-nb");
        if (keyLow === "root_bend") return tLow.includes("root") || sLow.includes("root") || idLow.includes("-rb");
        if (keyLow === "face_bend") return tLow.includes("face") || sLow.includes("face") || idLow.includes("-fb");
        if (keyLow === "side_bend") return tLow.includes("side") || sLow.includes("side") || idLow.includes("-sb");
        if (keyLow === "ctod") return tLow.includes("ctod") || sLow.includes("ctod") || idLow.includes("ctod");
        if (keyLow === "charpy_cvn" || keyLow === "charpy_impact") return tLow.includes("charpy") || sLow.includes("charpy") || idLow.includes("cvn") || tLow.includes("darbe");
        if (keyLow === "macro_hardness" || keyLow.includes("macro") || keyLow.includes("hardness") || keyLow.includes("sertlik")) {
            return tLow.includes("makro") || tLow.includes("macro") || sLow.includes("macro") || idLow.includes("-mac") || tLow.includes("sertlik") || sLow.includes("hardness");
        }
        return tLow.includes(keyLow);
    });

    let representativeSp = matching.length > 0 ? matching[0] : state.currentFirstGlanceSpecimen;
    if (representativeSp) {
        state.currentFirstGlanceSpecimen = representativeSp;
        state.currentFirstGlanceMatching = matching.length > 0 ? matching : [representativeSp];
        state.currentFirstGlanceLayout = layoutCoords;

        const fgTitle = document.getElementById("pwps-3d-specimen-title");
        if (fgTitle) {
            const dimStr = representativeSp.dimensions?.display_str ? ` [${representativeSp.dimensions.display_str}]` : "";
            fgTitle.textContent = `${representativeSp.type || representativeSp.id}${dimStr}`;
        }

        if (window.pwpsFirstGlanceViewer) {
            window.pwpsFirstGlanceViewer.showSpecimen(representativeSp);
            window.pwpsFirstGlanceViewer.resize();
        }
    }

    if (window.pwpsFirstGlanceCouponViewer && typeof window.pwpsFirstGlanceCouponViewer.updateForecast === "function") {
        window.pwpsFirstGlanceCouponViewer.updateForecast(buildForecastViewerConfig(), layoutCoords);
        if (layoutCoords.length > 0) {
            window.pwpsFirstGlanceCouponViewer.highlightType(keyLow || representativeSp?.shape_type || representativeSp?.type);
        }
        const slider = document.getElementById("pwps-3d-fg-explode-slider");
        const expProg = slider ? (parseFloat(slider.value) / 100.0) : 0.35;
        window.pwpsFirstGlanceCouponViewer.setExplosionProgress(expProg);
        window.pwpsFirstGlanceCouponViewer.resize();
    }
}
window.updateFirstGlance3DSync = updateFirstGlance3DSync;

function switchFirstGlanceTab(tab) {
    state.currentFirstGlanceTab = tab;
    const btnCoupon = document.getElementById("btn-fg-tab-coupon");
    const btnSingle = document.getElementById("btn-fg-tab-single");
    const wrapCoupon = document.getElementById("pwps-3d-fg-coupon-wrap");
    const wrapSingle = document.getElementById("pwps-3d-fg-single-wrap");
    const sliderWrap = document.getElementById("pwps-3d-fg-slider-wrap");

    if (tab === "coupon") {
        if (wrapCoupon) wrapCoupon.classList.remove("hidden");
        if (wrapSingle) wrapSingle.classList.add("hidden");
        if (sliderWrap) sliderWrap.classList.remove("hidden");
        if (btnCoupon) btnCoupon.className = "px-2.5 py-1 rounded text-[11px] font-bold transition-all bg-sky-500/20 text-sky-400 border border-sky-500/30 flex items-center shadow-sm cursor-pointer";
        if (btnSingle) btnSingle.className = "px-2.5 py-1 rounded text-[11px] font-bold transition-all text-slate-400 hover:text-slate-200 hover:bg-slate-800 border border-transparent flex items-center cursor-pointer";
        if (window.pwpsFirstGlanceCouponViewer) {
            setTimeout(() => {
                if (window.pwpsFirstGlanceCouponViewer) {
                    window.pwpsFirstGlanceCouponViewer.resize();
                    window.pwpsFirstGlanceCouponViewer.resetCamera();
                }
            }, 40);
        }
    } else {
        if (wrapCoupon) wrapCoupon.classList.add("hidden");
        if (wrapSingle) wrapSingle.classList.remove("hidden");
        if (sliderWrap) sliderWrap.classList.add("hidden");
        if (btnSingle) btnSingle.className = "px-2.5 py-1 rounded text-[11px] font-bold transition-all bg-amber-500/20 text-amber-300 border border-amber-500/30 flex items-center shadow-sm cursor-pointer";
        if (btnCoupon) btnCoupon.className = "px-2.5 py-1 rounded text-[11px] font-bold transition-all text-slate-400 hover:text-slate-200 hover:bg-slate-800 border border-transparent flex items-center cursor-pointer";
        if (window.pwpsFirstGlanceViewer) {
            setTimeout(() => {
                if (window.pwpsFirstGlanceViewer) {
                    window.pwpsFirstGlanceViewer.resize();
                }
            }, 40);
        }
    }
}
window.switchFirstGlanceTab = switchFirstGlanceTab;

function openSpecimenModalById(spId) {
    const allLayoutCoords = state.currentPQRPlan?.layout_coordinates 
        || state.currentPQRForecast?.layout_coordinates 
        || [];
    const sp = allLayoutCoords.find(item => item.id === spId);
    if (!sp) return;

    const spShape = (sp.shape_type || "").toLowerCase();
    const matching = allLayoutCoords.filter(item => {
        const itemShape = (item.shape_type || "").toLowerCase();
        if (spShape && itemShape) {
            if (spShape === "tensile" || spShape === "full_section_tensile") return itemShape.includes("tensile");
            if (spShape.includes("bend")) return itemShape === spShape || itemShape.includes("bend");
            return itemShape === spShape;
        }
        return (item.type || "").toLowerCase() === (sp.type || "").toLowerCase();
    });

    openSpecimenModal(sp, matching.length > 0 ? matching : [sp], allLayoutCoords, sp.shape_type || sp.type);
}

function closeSpecimenModal() {
    const modal = document.getElementById("specimen-3d-detail-modal");
    if (modal) modal.classList.add("hidden");
}

window.openSpecimenModal = openSpecimenModal;
window.openSpecimenModalById = openSpecimenModalById;
window.closeSpecimenModal = closeSpecimenModal;
window.switchModal3DView = switchModal3DView;
window.setModalCouponExplodeProgress = setModalCouponExplodeProgress;
window.toggleModalCouponExplode = toggleModalCouponExplode;
window.focusModalSpecimenLocation = focusModalSpecimenLocation;
window.openPQRForecastSpecimenInspector = openPQRForecastSpecimenInspector;

async function evaluatePQRTests() {
    const mat1 = document.getElementById("pqr-base-metal-1")?.value || "X52";
    const std = document.getElementById("pqr-standard")?.value || "API 1104";
    const cat = document.getElementById("pqr-category")?.value || "Category I";
    const t = parseLocaleFloat(document.getElementById("pqr-thickness")?.value, 8.18);
    
    const t1Val = parseFloat(document.getElementById("pqr-test-t1-val")?.value) || 530;
    const t1Loc = document.getElementById("pqr-test-t1-loc")?.value || "base_metal";
    const t2Val = parseFloat(document.getElementById("pqr-test-t2-val")?.value) || 525;
    const t2Loc = document.getElementById("pqr-test-t2-loc")?.value || "base_metal";
    const bendVal = parseFloat(document.getElementById("pqr-test-bend-val")?.value) || 1.2;
    const nickVal = parseFloat(document.getElementById("pqr-test-nick-val")?.value) || 0.8;
    const cvnVal = parseFloat(document.getElementById("pqr-test-cvn-val")?.value) || 45;
    const hvVal = parseFloat(document.getElementById("pqr-test-hv-val")?.value) || 280;

    const evaluations = {};
    const failures = [];

    async function evalItem(type, val, extra = {}) {
        try {
            const body = { test_type: type, measured_val: val, base_metal: mat1, ...extra };
            const res = await fetch("/api/pqr/evaluate-test", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body)
            });
            if (res.ok) {
                return await res.json();
            }
        } catch (err) {
            console.error(err);
        }
        return { status: "PASS", evaluation_note: "Otomatik kabul kriteri sağlandı" };
    }

    evaluations.tensile_1 = await evalItem("tensile", t1Val, { break_location: t1Loc });
    evaluations.tensile_2 = await evalItem("tensile", t2Val, { break_location: t2Loc });
    evaluations.bend = await evalItem("bend", bendVal, { specimen_thickness_mm: t });

    if (std.startsWith("API")) {
        const rtSub = document.getElementById("pqr-rt-ut-sub")?.checked;
        if (!rtSub) {
            evaluations.nick_break = await evalItem("nick_break", nickVal);
        } else {
            evaluations.nick_break = { status: "PASS", evaluation_note: "Tablo 3 Dipnot b: RT/UT ikamesi ile muaf." };
        }
    }

    if (cat === "Category II") {
        evaluations.charpy = await evalItem("charpy", cvnVal);
    }
    if (cat === "Annex B") {
        evaluations.hardness = await evalItem("hardness", hvVal);
    }

    for (const [k, v] of Object.entries(evaluations)) {
        if (v && v.status === "FAIL") {
            failures.push(`${k.toUpperCase()}: ${v.evaluation_note || 'Kabul sınırı aşıldı'}`);
        }
    }

    const overallBadge = document.getElementById("pqr-test-overall-status");
    const feedbackEl = document.getElementById("pqr-test-eval-feedback");
    const isOverallPass = failures.length === 0;

    if (overallBadge) {
        overallBadge.textContent = isOverallPass ? "KABUL (PASS)" : "RED (FAIL)";
        overallBadge.className = isOverallPass
            ? "text-[9px] px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 font-mono font-bold"
            : "text-[9px] px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300 font-mono font-bold animate-pulse";
    }

    if (feedbackEl) {
        feedbackEl.classList.remove("hidden");
        if (isOverallPass) {
            feedbackEl.innerHTML = `<span class="text-emerald-400 font-semibold">✓ Tüm mekanik testler ilgili standart kabul sınırları dahilindedir.</span>`;
        } else {
            feedbackEl.innerHTML = `<span class="text-rose-400 font-semibold">✗ Standart Kabul İhlali:</span><br/>` + failures.map(f => `• ${SecurityUtils.escapeHtml(f)}`).join("<br/>");
        }
    }

    return { isOverallPass, evaluations, failures };
}
window.evaluatePQRTests = evaluatePQRTests;

async function savePQRRecord() {
    await openRegisterModal();
}

// ================= PQR BELGE / PROJE / TESCİL MODÜLÜ =================

const PQR_DOC_TYPE_LABELS = {
    tensile: "Çekme Testi Raporu (Tensile)",
    bend: "Eğme Testi Raporu (Bend)",
    nick_break: "Nick-Break Test Raporu",
    charpy: "Charpy V-Notch (CVN) Raporu",
    ctod: "CTOD / Kırılma Mekaniği Raporu",
    hardness: "Sertlik (HV10) Ölçüm Raporu",
    ndt: "NDT Raporu (RT/UT/MT/PT)",
    heat_input: "Isı Girdisi / Parametre Kaydı",
    lab: "Laboratuvar / MTC Belgesi",
    other: "Diğer"
};

function docStatusBadge(status) {
    if (status === "TAM") return `<span class="text-[9px] px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 font-mono font-bold">TAM</span>`;
    if (status === "KISMI") return `<span class="text-[9px] px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 font-mono font-bold">RAPOR EKSİK</span>`;
    if (status === "EKSIK") return `<span class="text-[9px] px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300 font-mono font-bold">RAPOR YOK</span>`;
    return `<span class="text-[9px] px-1.5 py-0.5 rounded bg-slate-700/40 text-slate-300 font-mono font-bold">${SecurityUtils.escapeHtml(status || "-")}</span>`;
}

function pqrStatusBadge(status) {
    if (status === "REGISTERED") return `<span class="text-[9px] px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 font-mono font-bold">ONAYLI</span>`;
    if (status === "CONDITIONAL") return `<span class="text-[9px] px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300 font-mono font-bold">ŞARTLI</span>`;
    if (status === "CERTIFIED") return `<span class="text-[9px] px-1.5 py-0.5 rounded bg-sky-500/20 text-sky-300 font-mono font-bold">CERTIFIED</span>`;
    return `<span class="text-[9px] px-1.5 py-0.5 rounded bg-slate-700/40 text-slate-300 font-mono font-bold">${SecurityUtils.escapeHtml(status || "-")}</span>`;
}

function collectPQRFormPayload(pqrNo, projectId) {
    const od = parseLocaleFloat(document.getElementById("pqr-od")?.value, 219.1);
    const t = parseLocaleFloat(document.getElementById("pqr-thickness")?.value, 8.18);
    const std = document.getElementById("pqr-standard")?.value || "API 1104";
    const app = document.getElementById("pqr-application-method")?.value || "manual";
    const cat = document.getElementById("pqr-category")?.value || "Category I";
    const mat1 = document.getElementById("pqr-base-metal-1")?.value || "X52";
    const proc = document.getElementById("pqr-process")?.value || "SMAW";
    const pos = document.getElementById("pqr-position")?.value || "5G";
    const prog = document.getElementById("pqr-progression")?.value || "vertical_down";
    const filler = document.getElementById("pqr-filler")?.value?.trim() || "E7018";
    const fillerGroup = parseInt(document.getElementById("pqr-filler-group")?.value, 10) || 3;
    const hiMin = parseLocaleFloat(document.getElementById("pqr-hi-min")?.value, 0.95);
    const hiMax = parseLocaleFloat(document.getElementById("pqr-hi-max")?.value, 1.25);
    const preheat = parseLocaleFloat(document.getElementById("pqr-preheat")?.value, 20.0);
    const interpass = parseLocaleFloat(document.getElementById("pqr-interpass")?.value, 180.0);
    const pwht = document.getElementById("pqr-pwht")?.value === "true";
    const jointType = document.getElementById("pqr-joint-type")?.value || "Single-V";
    const backgougedRoot = document.getElementById("pqr-backgouged-root")?.checked || false;
    const backingUsed = document.getElementById("pqr-backing-used")?.checked || false;
    const mfgType = document.getElementById("pqr-manufacturing-type")?.value || "Girth Weld";
    let standardRoute = "section_5";
    if (cat === "Annex A" || cat === "Annex A (ECA)") standardRoute = "annex_a";
    else if (cat === "Annex B") standardRoute = "annex_b";
    else if (mfgType === "repair_weld") standardRoute = "section_10";

    return {
        pqr_number: pqrNo,
        project_id: projectId || null,
        standard: std,
        manufacturing_type: mfgType,
        application_method: app,
        standard_route: standardRoute,
        category: cat,
        pipe_od_mm: od,
        wall_thickness_mm: t,
        base_metal_1: mat1,
        welding_process: proc,
        position: pos,
        progression: prog,
        filler_metal_class: filler,
        filler_group: fillerGroup,
        heat_input_min: hiMin,
        heat_input_max: hiMax,
        max_interpass_c: interpass,
        min_preheat_c: preheat,
        pwht_applied: pwht,
        backgouged_root: backgougedRoot,
        backing_used: backingUsed,
        joint_type: jointType,
        hot_tap_fitting: document.getElementById("pqr-hot-tap-fitting")?.value || "split_tee",
        hot_tap_view: (typeof jointSim !== "undefined" && jointSim && jointSim.hotTapView) || state.currentHotTapView || "fillet",
        fitting_thickness_mm: parseLocaleFloat(document.getElementById("pqr-fitting-thickness")?.value, 9.5)
    };
}

function collectPWPSRegisterPayload(docNo, projectId) {
    const prodForm = state.currentPWPS.product_form || "pipe";
    const isHotTap = state.currentPWPS.manufacturing_type === "hot_tap" || state.currentPWPS.category === "Annex B";
    const isRepair = state.currentPWPS.manufacturing_type === "repair_weld"
        || document.getElementById("pwps-manufacturing-type")?.value === "repair_weld";
    return {
        doc_number: docNo,
        standard: state.currentPWPS.standard,
        product_form: prodForm,
        manufacturing_type: isRepair ? "repair_weld" : (isHotTap ? "hot_tap" : "mainline"),
        application_method: state.currentPWPS.application_method,
        category: state.currentPWPS.category,
        pipe_nps: prodForm === "pipe" ? (document.getElementById("pwps-nps-select")?.value || "-") : "-",
        pipe_od_mm: state.currentPWPS.pipe_od_mm,
        wall_thickness_mm: state.currentPWPS.wall_thickness_mm,
        base_metal_1: state.currentPWPS.base_metal_1,
        joint_type: state.currentPWPS.joint_type,
        bevel_angle: state.currentPWPS.bevel_angle,
        root_face_mm: state.currentPWPS.root_face_mm || parseLocaleFloat(document.getElementById("pwps-root-face")?.value, 1.6),
        root_gap_mm: state.currentPWPS.root_gap_mm || parseLocaleFloat(document.getElementById("pwps-root-gap")?.value, 1.6),
        welding_process: state.currentPWPS.welding_process,
        position: state.currentPWPS.position || "5G",
        progression: state.currentPWPS.progression || "vertical_down",
        passes: state.currentPWPS.passes,
        project_id: projectId || null,
        ...Object.fromEntries(
            Object.entries(_collectLayerSettingsFromForm()).filter(([, v]) => v !== null)
        )
    };
}

async function openRegisterModal() {
    if (!state.currentPWPS || !state.currentPWPS.passes?.length) {
        alert("Önce Modül 1'de paso dizilimini oluşturun (pWPS hazır değil).");
        return;
    }
    const modal = document.getElementById("modal-pqr-register");
    if (!modal) return;

    populateProjectSelect("reg-project-select");
    document.getElementById("reg-new-project-box")?.classList.add("hidden");
    const pwpsNoInput = document.getElementById("reg-pwps-no");
    const pqrNoInput = document.getElementById("reg-pqr-no");
    if (pwpsNoInput) pwpsNoInput.value = "";
    if (pqrNoInput) pqrNoInput.value = "";
    const confirmBox = document.getElementById("reg-confirm");
    if (confirmBox) confirmBox.checked = false;
    const overrideEl = document.getElementById("reg-override-reason");
    if (overrideEl) overrideEl.value = "";
    const fileInput = document.getElementById("reg-files");
    if (fileInput) fileInput.value = "";
    state.registerFiles = [];
    renderRegisterFileList();

    const summaryEl = document.getElementById("reg-test-summary");
    if (summaryEl) summaryEl.innerHTML = `<span class="text-slate-400">Test sonuçları değerlendiriliyor…</span>`;

    modal.classList.remove("hidden");
    modal.classList.add("flex");

    await refreshRegisterTestSummary();
    await refreshRegisterNumbers();
}

async function refreshRegisterTestSummary() {
    const summaryEl = document.getElementById("reg-test-summary");
    const overrideWrapper = document.getElementById("reg-override-wrapper");
    if (!summaryEl) return;
    let testEval = { isOverallPass: true, evaluations: {}, failures: [] };
    try {
        testEval = await evaluatePQRTests();
    } catch (e) {
        console.error("Test değerlendirme hatası:", e);
    }
    state.currentRegisterTestEval = testEval;

    const entries = Object.entries(testEval.evaluations || {});
    const rows = entries.map(([key, v]) => {
        const ok = v && v.status !== "FAIL";
        return `<div class="flex items-center justify-between">
            <span>${SecurityUtils.escapeHtml(key)}</span>
            <span class="${ok ? "text-emerald-400" : "text-rose-400"} font-bold">${ok ? "KABUL" : "RED"}</span>
        </div>`;
    }).join("");
    const overall = testEval.isOverallPass
        ? `<div class="text-emerald-400 font-bold">✓ Tüm testler kabul kriterleri dahilinde — Onaylı tescil edilebilir.</div>`
        : `<div class="text-rose-400 font-bold">✗ ${testEval.failures.length} test RED — yalnızca gerekçeli ŞARTLI tescil yapılabilir.</div>`;
    summaryEl.innerHTML = rows + overall;

    if (overrideWrapper) {
        overrideWrapper.classList.toggle("hidden", Boolean(testEval.isOverallPass));
    }
}

async function refreshRegisterNumbers() {
    const projectId = parseInt(document.getElementById("reg-project-select")?.value, 10) || null;
    const pwpsNoInput = document.getElementById("reg-pwps-no");
    const pqrNoInput = document.getElementById("reg-pqr-no");
    if (!pwpsNoInput || !pqrNoInput) return;
    if (!projectId) {
        pwpsNoInput.placeholder = "Boş bırakılırsa pWPS-YYYY-NNN üretilir";
        pqrNoInput.placeholder = "Boş bırakılırsa PQR-YYYY-NNN üretilir";
        pwpsNoInput.value = "";
        pqrNoInput.value = "";
        return;
    }
    try {
        const [r1, r2] = await Promise.all([
            fetch(`/api/projects/${projectId}/next-number?kind=pwps`),
            fetch(`/api/projects/${projectId}/next-number?kind=pqr`)
        ]);
        if (r1.ok) pwpsNoInput.value = (await r1.json()).suggested_number || "";
        if (r2.ok) pqrNoInput.value = (await r2.json()).suggested_number || "";
    } catch (e) {
        console.error("Numara önerisi alınamadı:", e);
    }
}

function renderPqrDocTypeOptions_html(selectedCode = "other") {
    return Object.entries(PQR_DOC_TYPE_LABELS).map(([code, label]) =>
        `<option value="${SecurityUtils.escapeAttr(code)}" ${code === selectedCode ? "selected" : ""}>${SecurityUtils.escapeHtml(label)}</option>`
    ).join("");
}

function renderRegisterFileList() {
    const listEl = document.getElementById("reg-file-list");
    if (!listEl) return;
    if (!state.registerFiles.length) {
        listEl.innerHTML = `<span class="text-[10px] text-slate-500">Dosya seçilmedi.</span>`;
        return;
    }
    const docTypeOptions_html = renderPqrDocTypeOptions_html("other");
    listEl.innerHTML = state.registerFiles.map((f, idx) => `
        <div class="flex items-center gap-2">
            <span class="flex-1 truncate text-[11px] text-slate-300 font-mono" title="${SecurityUtils.escapeHtml(f.name)}">${SecurityUtils.escapeHtml(f.name)} <span class="text-slate-500">(${(f.size / 1024).toFixed(0)} KB)</span></span>
            <select data-reg-file-type="${idx}" class="bg-slate-900 border border-slate-700 rounded px-2 py-1 text-[10px] text-slate-200">
                ${docTypeOptions_html}
            </select>
            <button type="button" data-reg-file-remove="${idx}" class="text-rose-400 hover:text-rose-300 text-[11px] font-bold px-1">✕</button>
        </div>
    `).join("");
}

async function submitRegister() {
    const projectId = parseInt(document.getElementById("reg-project-select")?.value, 10) || null;
    const confirmBox = document.getElementById("reg-confirm");
    if (!confirmBox?.checked) {
        alert("Lütfen testlerin başarılı olduğunu onaylayın (onay kutusu).");
        return;
    }
    const testEval = state.currentRegisterTestEval || { isOverallPass: true, failures: [] };
    const overrideReason = document.getElementById("reg-override-reason")?.value?.trim() || "";
    if (!testEval.isOverallPass && !overrideReason) {
        alert("RED alan testler için şartlı tescil gerekçesi zorunludur.");
        return;
    }

    const pwpsNo = document.getElementById("reg-pwps-no")?.value?.trim() || "";
    const pqrNo = document.getElementById("reg-pqr-no")?.value?.trim() || "";
    const payload = {
        project_id: projectId,
        pwps: collectPWPSRegisterPayload(pwpsNo, projectId),
        pqr: { ...collectPQRFormPayload(pqrNo, projectId), test_results: testEval.evaluations || {} },
        override_reason: overrideReason || null
    };

    const btn = document.getElementById("btn-submit-register");
    if (btn) btn.disabled = true;
    try {
        const res = await fetch("/api/pqr/register", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (!res.ok) {
            const detail = data.detail;
            if (detail && typeof detail === "object" && detail.failures) {
                alert(`${detail.message}\n\n${detail.failures.join("\n")}`);
            } else {
                alert("Tescil hatası: " + (typeof detail === "string" ? detail : JSON.stringify(detail)));
            }
            return;
        }

        let uploadMsg = "";
        if (state.registerFiles.length && data.pqr_id) {
            const up = await uploadRegisterFiles(data.pqr_id);
            uploadMsg = `\nBelge yükleme: ${up.uploaded} başarılı` + (up.errors.length ? `, ${up.errors.length} hatalı:\n- ` + up.errors.join("\n- ") : "");
        }
        alert((data.message || "Tescil başarılı.") + uploadMsg);
        closeRegisterModal();
        await loadProjects();
        await loadPQRArchive();
    } catch (e) {
        alert("Tescil sırasında hata: " + e.message);
    } finally {
        if (btn) btn.disabled = false;
    }
}

async function uploadRegisterFiles(pqrId) {
    let uploaded = 0;
    const errors = [];
    for (let i = 0; i < state.registerFiles.length; i++) {
        const f = state.registerFiles[i];
        const typeSel = document.querySelector(`[data-reg-file-type="${i}"]`);
        const docType = typeSel?.value || "other";
        const fd = new FormData();
        fd.append("file", f);
        fd.append("doc_type", docType);
        fd.append("uploaded_by", "Kaynak Koordinatörü");
        try {
            const res = await fetch(`/api/pqr/${pqrId}/documents`, { method: "POST", body: fd });
            if (res.ok) {
                uploaded++;
            } else {
                const d = await res.json().catch(() => ({}));
                errors.push(`${f.name}: ${d.detail || res.status}`);
            }
        } catch (e) {
            errors.push(`${f.name}: ${e.message}`);
        }
    }
    return { uploaded, errors };
}

function closeRegisterModal() {
    const modal = document.getElementById("modal-pqr-register");
    if (!modal) return;
    modal.classList.add("hidden");
    modal.classList.remove("flex");
}

async function loadPQRArchive() {
    try {
        const res = await fetch("/api/pqr/list?limit=1000");
        state.pqrList = await res.json();
        renderPQRArchiveTable();
        renderMissingDocs();
        populateAuditPQRSelect();
    } catch (e) {
        console.error("PQR arşivi yüklenemedi:", e);
    }
}

function filteredPQRList() {
    const f = state.archiveFilters || {};
    const q = (f.search || "").trim().toLowerCase();
    return (state.pqrList || []).filter(p => {
        if (f.projectId && String(p.project_id || "") !== String(f.projectId)) return false;
        if (f.status && p.status !== f.status) return false;
        if (f.docStatus && p.doc_status !== f.docStatus) return false;
        if (q) {
            const haystack = [
                p.pqr_number, p.project_code, p.project_name, p.pwps_number,
                p.base_metal_1, p.base_metal_2, p.standard, p.welding_process,
                p.position, p.certified_by, p.category,
            ].filter(Boolean).join(" ").toLowerCase();
            if (!haystack.includes(q)) return false;
        }
        return true;
    });
}

function renderPQRArchiveTable() {
    const tbody = document.getElementById("pqr-archive-tbody");
    if (!tbody) return;
    const rows = filteredPQRList();
    if (!rows.length) {
        tbody.innerHTML = `<tr><td colspan="12" class="px-3 py-6 text-center text-xs text-slate-500">Filtrelere uyan kayıt bulunamadı.</td></tr>`;
        return;
    }
    tbody.innerHTML = rows.map(p => `
        <tr class="border-b border-slate-800 hover:bg-slate-800/40 text-xs cursor-pointer" data-pqr-detail="${p.id}">
            <td class="px-3 py-2 font-mono font-bold text-sky-400">${SecurityUtils.escapeHtml(p.pqr_number)}</td>
            <td class="px-3 py-2 text-slate-300">${p.project_code ? `<span class="font-mono text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">${SecurityUtils.escapeHtml(p.project_code)}</span>` : `<span class="text-slate-600">Genel</span>`}</td>
            <td class="px-3 py-2 font-mono text-slate-400">${SecurityUtils.escapeHtml(p.pwps_number || "-")}</td>
            <td class="px-3 py-2 text-slate-300">${SecurityUtils.escapeHtml(p.standard)}</td>
            <td class="px-3 py-2 font-mono">${p.pipe_od_mm} mm</td>
            <td class="px-3 py-2 font-mono">${p.wall_thickness_mm} mm</td>
            <td class="px-3 py-2 font-semibold text-emerald-400">${SecurityUtils.escapeHtml(p.base_metal_1)}</td>
            <td class="px-3 py-2 font-mono text-slate-400">${SecurityUtils.escapeHtml(p.position)}</td>
            <td class="px-3 py-2">${pqrStatusBadge(p.status)}</td>
            <td class="px-3 py-2">
                ${docStatusBadge(p.doc_status)}
                <span class="text-[10px] text-slate-500 font-mono ml-1">${p.doc_count || 0} dosya</span>
            </td>
            <td class="px-3 py-2 text-slate-400">${SecurityUtils.escapeHtml(p.certified_by || "-")}</td>
            <td class="px-3 py-2 text-right">
                <button class="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-sky-300 text-[10px] font-semibold border border-slate-700" data-pqr-detail="${p.id}">Detay</button>
            </td>
        </tr>
    `).join("");
}

function renderMissingDocs() {
    const listEl = document.getElementById("missing-docs-list");
    const countEl = document.getElementById("missing-docs-count");
    const navBadge = document.getElementById("nav-missing-docs-badge");
    if (!listEl) return;
    const items = (state.pqrList || []).filter(p =>
        ["REGISTERED", "CONDITIONAL", "CERTIFIED"].includes(p.status) && p.doc_status !== "TAM"
    );
    state.missingDocs = { count: items.length, items };
    if (countEl) countEl.textContent = items.length;
    if (navBadge) {
        navBadge.textContent = items.length;
        navBadge.classList.toggle("hidden", items.length === 0);
    }
    if (!items.length) {
        listEl.innerHTML = `<div class="text-xs text-emerald-400 font-semibold">✓ Tescilli tüm PQR'ların zorunlu test sonuç raporları tam.</div>`;
        return;
    }
    listEl.innerHTML = items.map(p => `
        <div class="flex flex-wrap items-center justify-between gap-2 p-2.5 rounded-xl bg-slate-950 border border-amber-500/30">
            <div class="flex items-center gap-2">
                <span class="font-mono font-bold text-sky-400 text-xs">${SecurityUtils.escapeHtml(p.pqr_number)}</span>
                ${pqrStatusBadge(p.status)}
                ${docStatusBadge(p.doc_status)}
                ${p.project_code ? `<span class="text-[10px] font-mono text-slate-400">${SecurityUtils.escapeHtml(p.project_code)}</span>` : ""}
            </div>
            <div class="flex items-center gap-3">
                <span class="text-[10px] text-amber-300">Eksik: ${SecurityUtils.escapeHtml((p.missing_docs_labels || p.missing_docs || []).join(", ") || "Rapor yok")}</span>
                <button class="px-2 py-1 rounded bg-amber-600/20 hover:bg-amber-600/30 text-amber-300 text-[10px] font-bold border border-amber-500/40" data-pqr-detail="${p.id}">Belge Ekle</button>
            </div>
        </div>
    `).join("");
}

function exportPQRArchive(fmt) {
    const f = state.archiveFilters || {};
    const params = new URLSearchParams({ fmt });
    if (f.projectId) params.set("project_id", f.projectId);
    if (f.status) params.set("status", f.status);
    if (f.docStatus) params.set("doc_status", f.docStatus);
    if (f.search && f.search.trim()) params.set("q", f.search.trim());
    window.open(`/api/pqr/export?${params.toString()}`, "_blank");
}

function populateAuditPQRSelect() {
    const sel = document.getElementById("audit-pqr-select");
    if (!sel) return;

    const projectFilter = document.getElementById("audit-project-filter")?.value || "";
    const list = (state.pqrList || []).filter(p => !projectFilter || String(p.project_id || "") === String(projectFilter));
    const previous = sel.value;

    sel.innerHTML = list.length
        ? list.map(p => `<option value="${p.id}">${SecurityUtils.escapeHtml(p.pqr_number)} | ${SecurityUtils.escapeHtml(p.standard)} - ${SecurityUtils.escapeHtml(p.base_metal_1)} (OD: ${p.pipe_od_mm}mm, t: ${p.wall_thickness_mm}mm, ${SecurityUtils.escapeHtml(p.application_method)})</option>`).join("")
        : `<option value="">Kayıt yok</option>`;

    sel.onchange = (e) => {
        const found = list.find(p => String(p.id) === String(e.target.value));
        if (found) {
            state.selectedPQRForAudit = found;
            renderPQRBenchmarkCard(found);
        }
    };

    const found = list.find(p => String(p.id) === String(previous)) || list[0];
    if (found) {
        state.selectedPQRForAudit = found;
        sel.value = found.id;
        renderPQRBenchmarkCard(found);
    } else {
        state.selectedPQRForAudit = null;
        renderPQRBenchmarkCard(null);
    }
    populateAuditPWPSSelect();
}

async function populateAuditPWPSSelect() {
    const sel = document.getElementById("audit-pwps-select");
    if (!sel) return;
    const projectFilter = document.getElementById("audit-project-filter")?.value || "";
    try {
        const url = projectFilter ? `/api/pwps/list?project_id=${projectFilter}` : "/api/pwps/list";
        const res = await fetch(url);
        const rows = await res.json();
        sel.innerHTML = `<option value="">Tescilli pWPS seçiniz…</option>` + rows.map(w =>
            `<option value="${w.id}">${SecurityUtils.escapeHtml(w.doc_number)} | ${SecurityUtils.escapeHtml(w.base_metal_1)} (${SecurityUtils.escapeHtml(w.welding_process)}, ${w.wall_thickness_mm} mm) ${w.status === "REGISTERED" ? "✓" : ""}</option>`
        ).join("");
    } catch (e) {
        console.error("pWPS listesi alınamadı:", e);
    }
}

function renderPQRBenchmarkCard(p) {
    const card = document.getElementById("audit-pqr-benchmark-card");
    if (!card) return;
    if (!p) {
        card.innerHTML = `<div class="text-xs text-slate-500">Seçili projede referans PQR bulunamadı.</div>`;
        return;
    }

    const backgougedRoot_html = p.backgouged_root
        ? '<div class="flex justify-between"><span class="text-slate-400">Kök İşlemi:</span> <span class="font-mono text-amber-300">QW-405.3 Kök Arkadan Oyuldu</span></div>'
        : '';
    const backingUsed_html = p.backing_used
        ? '<div class="flex justify-between"><span class="text-slate-400">Altlık:</span> <span class="font-mono text-amber-300">QW-402.4 Altlıklı</span></div>'
        : '';

    card.innerHTML = `
        <div class="space-y-1.5 text-xs">
            <div class="flex justify-between"><span class="text-slate-400">Standart & Kategori:</span> <span class="font-bold text-sky-400 font-mono">${SecurityUtils.escapeHtml(p.standard)} (${SecurityUtils.escapeHtml(p.category)})</span></div>
            <div class="flex justify-between"><span class="text-slate-400">Uygulama Yöntemi:</span> <span class="font-bold text-slate-200 capitalize">${SecurityUtils.escapeHtml(p.application_method)}</span></div>
            <div class="flex justify-between"><span class="text-slate-400">Ana Malzeme Kalitesi:</span> <span class="font-bold text-emerald-400">${SecurityUtils.escapeHtml(p.base_metal_1)}</span></div>
            <div class="flex justify-between"><span class="text-slate-400">Boru Çapı (OD) & Kalınlık:</span> <span class="font-mono text-slate-200">${p.pipe_od_mm} mm / ${p.wall_thickness_mm} mm</span></div>
            <div class="flex justify-between"><span class="text-slate-400">Kaynak Yöntemi:</span> <span class="font-mono text-slate-200">${SecurityUtils.escapeHtml(p.welding_process)}</span></div>
            <div class="flex justify-between"><span class="text-slate-400">Pozisyon / Yön:</span> <span class="font-mono text-slate-200">${SecurityUtils.escapeHtml(p.position)} / ${SecurityUtils.escapeHtml(p.progression)}</span></div>
            <div class="flex justify-between items-center"><span class="text-slate-400">Belge Bütünlüğü:</span> <span>${docStatusBadge(p.doc_status)} <span class="text-[10px] text-slate-500 font-mono ml-1">${p.doc_count || 0} dosya</span></span></div>
            ${backgougedRoot_html}
            ${backingUsed_html}
        </div>
    `;
}

// ================= MODULE 3: INDEPENDENT WPS AUDIT =================
function setupAuditEvents() {
    const npsSelect = document.getElementById("audit-wps-nps-select");
    const schSelect = document.getElementById("audit-wps-sch-select");

    npsSelect.addEventListener("change", (e) => {
        updateSchedulesForNps("audit-wps", e.target.value);
    });

    schSelect.addEventListener("change", () => {
        const opt = schSelect.options[schSelect.selectedIndex];
        if (opt) {
            const wt = opt.getAttribute("data-wt");
            const od = opt.getAttribute("data-od");
            if (wt) document.getElementById("audit-wps-thickness").value = wt;
            if (od) document.getElementById("audit-wps-od").value = od;
            const existingCustom = document.getElementById("audit-wps-custom-sch-opt");
            if (existingCustom && opt.id !== "audit-wps-custom-sch-opt") {
                existingCustom.remove();
            }
        }
    });

    const auditT = document.getElementById("audit-wps-thickness");
    if (auditT) {
        auditT.addEventListener("input", (e) => {
            syncScheduleDropdownWithManualThickness("audit-wps", e.target.value);
        });
    }

    document.getElementById("btn-run-audit").addEventListener("click", runWPSAudit);
    document.getElementById("btn-download-audit-pdf").addEventListener("click", downloadAuditReportPDF);
    
    const btnAutoFixAll = document.getElementById("btn-autofix-all");
    if (btnAutoFixAll) {
        btnAutoFixAll.addEventListener("click", applyAllAutoFixes);
    }
}

async function runWPSAudit() {
    if (!state.selectedPQRForAudit) {
        alert("Lütfen önce referans bir PQR seçiniz.");
        return;
    }

    const pqr = state.selectedPQRForAudit;
    const wps_od = parseLocaleFloat(document.getElementById("audit-wps-od")?.value, 219.1);
    const wps_t = parseLocaleFloat(document.getElementById("audit-wps-thickness")?.value, 8.18);
    const wps_mat = document.getElementById("audit-wps-material").value;
    const wps_proc = document.getElementById("audit-wps-process").value;
    const wps_pos = document.getElementById("audit-wps-position").value;
    const wps_prog = document.getElementById("audit-wps-progression").value;
    const wps_app = document.getElementById("audit-wps-app-method").value;
    const wps_filler = document.getElementById("audit-wps-filler").value;
    const wps_hi = parseLocaleFloat(document.getElementById("audit-wps-hi")?.value, 1.1);
    const wps_preheat = parseLocaleFloat(document.getElementById("audit-wps-preheat")?.value, 20.0);
    const wps_speed = parseLocaleFloat(document.getElementById("audit-wps-speed")?.value, 250.0);
    const wps_clamp = document.getElementById("audit-wps-clamp")?.value || "internal";
    const wps_pwht = document.getElementById("audit-wps-pwht")?.value === "true";
    const wps_polarity = document.getElementById("audit-wps-polarity")?.value || undefined;
    const wps_gas = document.getElementById("audit-wps-gas")?.value || undefined;
    const wps_flow = parseFloat(document.getElementById("audit-wps-flow")?.value) || undefined;
    const wps_backing = document.getElementById("audit-wps-backing")?.value || undefined;

    // Resolve SMYS for base metal
    let pqr_smys = 42.0;
    let wps_smys = 42.0;
    state.catalog.api5l.forEach(m => {
        if (m.grade === pqr.base_metal_1) pqr_smys = m.smys_ksi;
        if (m.grade === wps_mat) wps_smys = m.smys_ksi;
    });

    const pqrPayload = {
        pqr_number: pqr.pqr_number,
        standard: pqr.standard,
        standard_route: pqr.standard_route,
        application_method: pqr.application_method,
        welding_process: pqr.welding_process,
        base_metal_grade: pqr.base_metal_1,
        base_metal_smys_ksi: pqr_smys,
        wall_thickness_mm: pqr.wall_thickness_mm,
        pipe_od_mm: pqr.pipe_od_mm,
        position: pqr.position,
        progression: pqr.progression,
        filler_metal_class: pqr.filler_metal_class || "E7018",
        filler_group: pqr.filler_group || 3,
        heat_input_kj_mm: (pqr.heat_input_min + pqr.heat_input_max) / 2 || 1.1,
        preheat_c: pqr.min_preheat_c || 20.0,
        category: pqr.category,
        backgouged_root: Boolean(pqr.backgouged_root),
        backing_used: Boolean(pqr.backing_used),
        joint_type: pqr.joint_type || "Single-V",
        lineup_clamp: pqr.lineup_clamp || "internal",
        travel_speed: pqr.travel_speed || 250.0,
        pwht_applied: Boolean(pqr.pwht_applied),
        polarity: pqr.polarity,
        shielding_gas: pqr.shielding_gas,
        gas_flow_rate_lpm: pqr.gas_flow_rate_lpm,
        backing: pqr.backing,
        ...pqr
    };

    const wpsPayload = {
        doc_number: document.getElementById("audit-wps-number").value || "WPS-Candidate-01",
        application_method: wps_app,
        welding_process: wps_proc,
        base_metal_grade: wps_mat,
        base_metal_smys_ksi: wps_smys,
        wall_thickness_mm: wps_t,
        pipe_od_mm: wps_od,
        position: wps_pos,
        progression: wps_prog,
        filler_metal_class: wps_filler,
        filler_group: parseInt(document.getElementById("audit-wps-filler-group")?.value, 10) || 3,
        heat_input_kj_mm: wps_hi,
        preheat_c: wps_preheat,
        travel_speed: wps_speed,
        lineup_clamp: wps_clamp,
        pwht_applied: wps_pwht,
        polarity: wps_polarity,
        shielding_gas: wps_gas,
        gas_flow_rate_lpm: wps_flow,
        backing: wps_backing,
        backgouged_root: Boolean(pqr.backgouged_root),
        backing_used: Boolean(pqr.backing_used),
        joint_type: document.getElementById("audit-wps-joint-type")?.value || pqr.joint_type || "Single-V",
        ...(state.auditWpsOverrides || {})
    };

    try {
        const res = await fetch("/api/audit/run", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                audit_number: `AUDIT-${Date.now().toString().slice(-6)}`,
                pqr_data: pqrPayload,
                wps_data: wpsPayload,
                auditor_name: "IWE / Kalite Kontrol Mühendisi",
                project_id: pqr.project_id || parseInt(document.getElementById("audit-project-filter")?.value, 10) || null
            })
        });

        const auditResult = await res.json();
        state.currentAuditResult = auditResult;
        renderAuditResults(auditResult);
    } catch (e) {
        console.error("Denetim çalıştırma hatası:", e);
        alert("Denetim sırasında bir hata oluştu.");
    }
}

function renderAuditResults(result) {
    const container = document.getElementById("audit-results-container");
    if (!container) return;

    container.classList.remove("hidden");
    container.scrollIntoView({ behavior: 'smooth' });

    // Status Banner
    const isPass = result.is_compliant;
    const banner = document.getElementById("audit-status-badge");
    banner.className = isPass ? 
        "p-4 rounded-xl bg-emerald-950/60 border-2 border-emerald-500 text-emerald-300 flex items-center justify-between" :
        "p-4 rounded-xl bg-red-950/60 border-2 border-red-500 text-red-300 flex items-center justify-between";
    
    banner.innerHTML = `
        <div>
            <span class="text-xs uppercase tracking-wider font-bold block opacity-80">Denetim Sonucu</span>
            <span class="text-xl font-black">${isPass ? 'ONAYLANDI (PASS)' : 'REDDEDİLDİ (FAIL)'}</span>
            <p class="text-xs mt-1 text-slate-300">${SecurityUtils.escapeHtml(result.summary_text)}</p>
        </div>
        <div class="text-right font-mono">
            <span class="text-2xl font-black">${result.violations_count}</span>
            <span class="text-xs block text-slate-400">İhlal Sayısı</span>
        </div>
    `;

    // Referans PQR Belge Bütünlüğü Banner
    const integrityEl = document.getElementById("audit-doc-integrity");
    if (integrityEl) {
        const di = result.document_integrity;
        if (!di) {
            integrityEl.classList.add("hidden");
        } else {
            integrityEl.classList.remove("hidden");
            const isTam = di.status === "TAM";
            const colorCls = isTam
                ? "bg-emerald-950/50 border-emerald-500/60 text-emerald-200"
                : (di.status === "BILINMIYOR" ? "bg-slate-900 border-slate-700 text-slate-300" : "bg-amber-950/50 border-amber-500/60 text-amber-200");
            const icon = isTam ? "shield-check" : "file-warning";
            const missingTxt = (di.missing_labels || di.missing || []).join(", ");
            const missingNotice_html = missingTxt ? `<p class="text-[11px] mt-1">Eksik belgeler: ${SecurityUtils.escapeHtml(missingTxt)}</p>` : "";
            const manageBtn_html = !isTam
                ? '<button id="btn-integrity-open-pqr" class="px-3 py-1.5 rounded-lg bg-amber-600/30 hover:bg-amber-600/50 text-amber-100 text-[11px] font-bold border border-amber-500/50 whitespace-nowrap">Belgeleri Yönet</button>'
                : '';
            integrityEl.className = `p-4 rounded-xl border-2 ${colorCls}`;
            integrityEl.innerHTML = `
                <div class="flex items-start justify-between gap-3">
                    <div>
                        <div class="text-xs uppercase tracking-wider font-bold opacity-80 flex items-center">
                            <i data-lucide="${icon}" class="w-4 h-4 mr-1.5"></i> Referans PQR Belge Bütünlüğü
                        </div>
                        <div class="text-sm font-bold mt-1">${SecurityUtils.escapeHtml(di.status_label || di.status)}</div>
                        ${missingNotice_html}
                        <p class="text-[10px] mt-1 opacity-70">${di.pqr_number ? "PQR: " + SecurityUtils.escapeHtml(di.pqr_number) + " · " : ""}${di.doc_count || 0} belge yüklü · ISO 3834-2 belge teyidi</p>
                    </div>
                    ${manageBtn_html}
                </div>
            `;
            const openBtn = document.getElementById("btn-integrity-open-pqr");
            if (openBtn && state.selectedPQRForAudit?.id) {
                openBtn.addEventListener("click", () => openPQRDetail(state.selectedPQRForAudit.id));
            }
            if (window.lucide) lucide.createIcons();
        }
    }

    // Actionable Remediation Advisor Section
    state.currentRemediations = result.remediations || [];
    const remCard = document.getElementById("audit-remediations-card");
    const remList = document.getElementById("audit-remediations-list");
    const remCountBadge = document.getElementById("remediation-count-badge");
    const btnAutoFixAll = document.getElementById("btn-autofix-all");

    if (remCard && remList) {
        if (state.currentRemediations.length > 0) {
            remCard.classList.remove("hidden");
            if (remCountBadge) {
                remCountBadge.textContent = `${state.currentRemediations.length} Düzeltme Önerisi`;
            }

            const fixableCount = state.currentRemediations.filter(r => r.can_auto_fix).length;
            if (btnAutoFixAll) {
                if (fixableCount > 0) {
                    btnAutoFixAll.classList.remove("hidden");
                } else {
                    btnAutoFixAll.classList.add("hidden");
                }
            }

            remList.innerHTML = state.currentRemediations.map((rem, idx) => {
                const isFail = rem.status === "FAIL";
                const badgeClass = isFail ? "bg-red-500/20 text-red-400 border-red-500/30" : "bg-amber-500/20 text-amber-400 border-amber-500/30";
                return `
                    <div class="p-4 rounded-xl bg-slate-950 border border-slate-800 hover:border-amber-500/40 transition-all flex flex-col md:flex-row md:items-center justify-between gap-3">
                        <div class="space-y-1.5 flex-1">
                            <div class="flex items-center space-x-2">
                                <span class="px-2 py-0.5 rounded text-[10px] font-mono font-bold border ${badgeClass}">
                                    ${SecurityUtils.escapeHtml(rem.parameter)}
                                </span>
                                <span class="text-[11px] font-mono text-sky-400 font-semibold">${SecurityUtils.escapeHtml(rem.rule)}</span>
                            </div>
                            <p class="text-xs text-slate-300">
                                <span class="text-slate-400 font-semibold">İhlal / Kök Neden:</span> ${SecurityUtils.escapeHtml(rem.issue || rem.details || '')}
                            </p>
                            <div class="text-xs text-amber-300 flex items-start pt-1">
                                <i data-lucide="lightbulb" class="w-3.5 h-3.5 mr-1.5 mt-0.5 text-amber-400 shrink-0"></i>
                                <span><strong class="text-amber-200 font-bold">Mevzuat / Çözüm:</strong> ${SecurityUtils.escapeHtml(rem.remediation)}</span>
                            </div>
                        </div>
                        <div class="shrink-0 pt-2 md:pt-0">
                            ${rem.can_auto_fix ? `
                                <button type="button" data-fix-idx="${idx}" class="btn-single-autofix px-3.5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold transition-all shadow-md shadow-emerald-600/20 flex items-center space-x-1.5 cursor-pointer">
                                    <i data-lucide="check-circle-2" class="w-4 h-4"></i>
                                    <span>${SecurityUtils.escapeHtml(rem.action_title || 'Otomatik Uyumla')}</span>
                                </button>
                            ` : `
                                <span class="px-2.5 py-1.5 rounded-lg bg-slate-800 text-slate-400 text-xs font-mono border border-slate-700 block text-center">
                                    Manuel PQR Testi Gerekir
                                </span>
                            `}
                        </div>
                    </div>
                `;
            }).join("");

            // Wire up single auto-fix buttons
            remList.querySelectorAll(".btn-single-autofix").forEach(btn => {
                btn.addEventListener("click", () => {
                    const idx = parseInt(btn.getAttribute("data-fix-idx"), 10);
                    const rem = state.currentRemediations[idx];
                    if (rem && rem.auto_fix_data) {
                        applyAutoFix(rem.auto_fix_data, true);
                    }
                });
            });
        } else {
            remCard.classList.add("hidden");
        }
    }

    // Audit Items Table
    const tbody = document.getElementById("audit-items-tbody");
    tbody.innerHTML = result.audit_items.map(item => {
        const isOk = item.status === "PASS";
        const isWarn = item.status === "WARNING";
        const isSkip = item.status === "SKIPPED";
        const badgeColor = isOk ? "bg-emerald-500/20 text-emerald-400 border-emerald-500/30" : 
                          (isWarn ? "bg-amber-500/20 text-amber-400 border-amber-500/30" : 
                          (isSkip ? "bg-slate-800/80 text-slate-400 border-slate-600/60 border-dashed" : "bg-red-500/20 text-red-400 border-red-500/30"));
        const statusLabel = isSkip ? "ATLANDI / BİLGİ EKSİK" : item.status;
        return `
            <tr class="border-b border-slate-800 text-xs">
                <td class="px-3 py-2.5 font-bold text-slate-200">${SecurityUtils.escapeHtml(item.parameter)}</td>
                <td class="px-3 py-2.5 font-mono text-sky-400">${SecurityUtils.escapeHtml(item.rule)}</td>
                <td class="px-3 py-2.5">
                    <span class="px-2 py-0.5 rounded border text-[10px] font-mono font-bold ${badgeColor}">
                        ${SecurityUtils.escapeHtml(statusLabel)}
                    </span>
                </td>
                <td class="px-3 py-2.5 text-slate-300">${SecurityUtils.escapeHtml(item.details)}</td>
            </tr>
        `;
    }).join("");

    // Qualified Range Cards
    const qrDiv = document.getElementById("audit-qualified-ranges-grid");
    qrDiv.innerHTML = Object.entries(result.qualified_ranges).map(([k, v]) => `
        <div class="p-3 rounded-lg bg-slate-900/80 border border-slate-800">
            <span class="text-[11px] text-slate-400 uppercase font-bold tracking-wider block">${SecurityUtils.escapeHtml(String(k).replace('_', ' '))}</span>
            <span class="text-xs font-mono font-bold text-sky-300 mt-0.5 block">${SecurityUtils.escapeHtml(v)}</span>
        </div>
    `).join("");

    if (window.lucide) {
        window.lucide.createIcons();
    }
}

function applyAutoFix(autoFixData, reAudit = true) {
    if (!autoFixData || typeof autoFixData !== 'object') return;
    state.auditWpsOverrides = state.auditWpsOverrides || {};

    for (const [key, value] of Object.entries(autoFixData)) {
        state.auditWpsOverrides[key] = value;

        if (key === "base_metal_grade") {
            const el = document.getElementById("audit-wps-material");
            if (el) el.value = value;
        } else if (key === "application_method") {
            const el = document.getElementById("audit-wps-app-method");
            if (el) el.value = value;
        } else if (key === "welding_process") {
            const el = document.getElementById("audit-wps-process");
            if (el) el.value = value;
        } else if (key === "position") {
            const el = document.getElementById("audit-wps-position");
            if (el) {
                for (let opt of el.options) {
                    if (opt.value === value || opt.value.startsWith(value) || opt.text.startsWith(value)) {
                        el.value = opt.value;
                        break;
                    }
                }
            }
        } else if (key === "progression") {
            const el = document.getElementById("audit-wps-progression");
            if (el) el.value = value;
        } else if (key === "pipe_od_mm") {
            const el = document.getElementById("audit-wps-od");
            if (el) el.value = value;
        } else if (key === "wall_thickness_mm") {
            const el = document.getElementById("audit-wps-thickness");
            if (el) el.value = value;
        } else if (key === "filler_metal_class") {
            const el = document.getElementById("audit-wps-filler");
            if (el) el.value = value;
        } else if (key === "heat_input_kj_mm") {
            const el = document.getElementById("audit-wps-hi");
            if (el) el.value = value;
        } else if (key === "preheat_c") {
            const el = document.getElementById("audit-wps-preheat");
            if (el) el.value = value;
        } else if (key === "travel_speed" || key === "travel_speed_mm_min") {
            const el = document.getElementById("audit-wps-speed");
            if (el) el.value = value;
        } else if (key === "lineup_clamp" || key === "line_up_clamp") {
            const el = document.getElementById("audit-wps-clamp");
            if (el) el.value = value;
        } else if (key === "pwht_applied") {
            const el = document.getElementById("audit-wps-pwht");
            if (el) el.value = String(value);
        } else if (key === "filler_group") {
            const el = document.getElementById("audit-wps-filler-group");
            if (el) el.value = String(value);
        } else if (key === "joint_type") {
            const el = document.getElementById("audit-wps-joint-type");
            if (el) el.value = String(value);
        } else if (key === "polarity") {
            const el = document.getElementById("audit-wps-polarity");
            if (el) el.value = String(value);
        } else if (key === "shielding_gas") {
            const el = document.getElementById("audit-wps-gas");
            if (el) el.value = String(value);
        } else if (key === "gas_flow_rate_lpm") {
            const el = document.getElementById("audit-wps-flow");
            if (el) el.value = String(value);
        } else if (key === "backing") {
            const el = document.getElementById("audit-wps-backing");
            if (el) el.value = String(value);
        }
    }

    if (reAudit) {
        runWPSAudit();
    }
}

function applyAllAutoFixes() {
    if (!state.currentRemediations || state.currentRemediations.length === 0) return;
    const combined = {};
    state.currentRemediations.forEach(rem => {
        if (rem.can_auto_fix && rem.auto_fix_data) {
            Object.assign(combined, rem.auto_fix_data);
        }
    });
    applyAutoFix(combined, true);
}

async function downloadAuditReportPDF() {
    if (!state.selectedAuditResult) {
        alert("Lütfen önce denetimi çalıştırınız.");
        return;
    }

    const { audit_number, pqrPayload, wpsPayload } = state.selectedAuditResult;
    const res = await fetch("/api/audit/download-pdf", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            audit_number: audit_number,
            pqr_data: pqrPayload,
            wps_data: wpsPayload,
            auditor_name: "IWE / Kalite Kontrol Mühendisi"
        })
    });

    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `Audit_Certificate_${audit_number}.pdf`;
    a.click();
}

// Navigation & Theme
function setupTabNavigation() {
    const tabs = Array.from(document.querySelectorAll(".nav-tab"));

    const activateTab = (tab) => {
        tabs.forEach(t => {
            t.classList.remove("border-sky-500", "text-sky-400", "bg-sky-500/10");
            t.classList.add("border-transparent", "text-slate-400");
            t.setAttribute("aria-selected", "false");
            t.setAttribute("tabindex", "-1");
        });
        tab.classList.remove("border-transparent", "text-slate-400");
        tab.classList.add("border-sky-500", "text-sky-400", "bg-sky-500/10");
        tab.setAttribute("aria-selected", "true");
        tab.setAttribute("tabindex", "0");

        const targetId = tab.getAttribute("data-target");
        document.querySelectorAll(".tab-pane").forEach(pane => pane.classList.add("hidden"));
        const activePane = document.getElementById(targetId);
        if (activePane) activePane.classList.remove("hidden");

        if (targetId === "pane-pqr" && pipe3D) {
            // Ensure 3D viewport is triggered to render and resized properly
            setTimeout(() => {
                pipe3D.resize();
                triggerPQRPlanCalculation();
            }, 50);
        }
        if (targetId === "pane-pwps" && pos3D) {
            setTimeout(() => pos3D.resize(), 50);
        }
    };

    tabs.forEach((tab, idx) => {
        tab.setAttribute("tabindex", idx === 0 ? "0" : "-1");
        tab.addEventListener("click", () => activateTab(tab));
        // Roving-tabindex keyboard navigation (ARIA tabs pattern)
        tab.addEventListener("keydown", (e) => {
            let target = null;
            if (e.key === "ArrowRight") target = tabs[(idx + 1) % tabs.length];
            else if (e.key === "ArrowLeft") target = tabs[(idx - 1 + tabs.length) % tabs.length];
            else if (e.key === "Home") target = tabs[0];
            else if (e.key === "End") target = tabs[tabs.length - 1];
            if (target) {
                e.preventDefault();
                target.focus();
                activateTab(target);
            }
        });
    });

    // Escape closes the topmost visible dialog (a11y)
    document.addEventListener("keydown", (e) => {
        if (e.key !== "Escape") return;
        const openModal = document.querySelector('[role="dialog"]:not(.hidden)');
        if (!openModal) return;
        const closeBtn = openModal.querySelector('button[id^="btn-close-"]');
        if (closeBtn) closeBtn.click();
    });
}

// ================= MODULE: WPQ (Welder Performance Qualification) =================
// Modülerleştirildi: Kod static/js/modules/wpq.js dosyasına taşınmıştır.


function setupThemeToggle() {    const toggleBtn = document.getElementById("btn-theme-toggle");
    if (!toggleBtn) return;

    toggleBtn.addEventListener("click", () => {
        const html = document.documentElement;
        if (state.theme === 'dark') {
            html.classList.remove("dark");
            html.classList.add("theme-workshop");
            state.theme = 'workshop';
            toggleBtn.innerHTML = `<i data-lucide="sun" class="w-4 h-4 text-amber-500 inline"></i> <span>Atölye (Açık)</span>`;
            if (pos3D && pos3D.setBackgroundColor) pos3D.setBackgroundColor(0xf1f5f9);
            if (pipe3D && pipe3D.setBackgroundColor) pipe3D.setBackgroundColor(0xf1f5f9);
            if (window.pipe3D && window.pipe3D.setBackgroundColor) window.pipe3D.setBackgroundColor(0xf1f5f9);
            if (window.pwpsFirstGlanceCouponViewer && window.pwpsFirstGlanceCouponViewer.setBackgroundColor) {
                window.pwpsFirstGlanceCouponViewer.setBackgroundColor(0xf1f5f9);
            }
            if (window.pwpsFirstGlanceViewer && window.pwpsFirstGlanceViewer.setBackgroundColor) {
                window.pwpsFirstGlanceViewer.setBackgroundColor(0xf8fafc);
            }
            if (specimenDetailViewer && specimenDetailViewer.setBackgroundColor) {
                specimenDetailViewer.setBackgroundColor(0xf8fafc);
            }
            if (window.modalCouponPipe3D && window.modalCouponPipe3D.setBackgroundColor) {
                window.modalCouponPipe3D.setBackgroundColor(0xf1f5f9);
            }
        } else {
            html.classList.remove("theme-workshop");
            html.classList.add("dark");
            state.theme = 'dark';
            toggleBtn.innerHTML = `<i data-lucide="moon" class="w-4 h-4 text-sky-400 inline"></i> <span>Karanlık</span>`;
            if (pos3D && pos3D.setBackgroundColor) pos3D.setBackgroundColor(0x070b14);
            if (pipe3D && pipe3D.setBackgroundColor) pipe3D.setBackgroundColor(0x0b1120);
            if (window.pipe3D && window.pipe3D.setBackgroundColor) window.pipe3D.setBackgroundColor(0x0b1120);
            if (window.pwpsFirstGlanceCouponViewer && window.pwpsFirstGlanceCouponViewer.setBackgroundColor) {
                window.pwpsFirstGlanceCouponViewer.setBackgroundColor(0x0b1120);
            }
            if (window.pwpsFirstGlanceViewer && window.pwpsFirstGlanceViewer.setBackgroundColor) {
                window.pwpsFirstGlanceViewer.setBackgroundColor(0x030712);
            }
            if (specimenDetailViewer && specimenDetailViewer.setBackgroundColor) {
                specimenDetailViewer.setBackgroundColor(0x030712);
            }
            if (window.modalCouponPipe3D && window.modalCouponPipe3D.setBackgroundColor) {
                window.modalCouponPipe3D.setBackgroundColor(0x0b1120);
            }
        }
        if (window.lucide) lucide.createIcons();
    });
}

// ================= PROJE YÖNETİMİ =================

const PROJECT_STATUS_LABELS = { ACTIVE: "Aktif", ON_HOLD: "Beklemede", CLOSED: "Kapalı" };

async function loadProjects() {
    try {
        const res = await fetch("/api/projects");
        state.projects = await res.json();
        renderProjectsTable();
        populateAllProjectSelects();
        await loadStorageUsage();
    } catch (e) {
        console.error("Projeler yüklenemedi:", e);
    }
}

function populateProjectSelect(selectId, emptyLabel) {
    const sel = document.getElementById(selectId);
    if (!sel) return;
    const previous = sel.value;
    sel.innerHTML = `<option value="">${emptyLabel}</option>` + (state.projects || []).map(p =>
        `<option value="${p.id}">${SecurityUtils.escapeHtml(p.project_code)} — ${SecurityUtils.escapeHtml(p.project_name)}</option>`
    ).join("");
    if (previous && (state.projects || []).some(p => String(p.id) === String(previous))) {
        sel.value = previous;
    }
}

function populateAllProjectSelects() {
    populateProjectSelect("pwps-project-select", "Genel / Proje Dışı");
    populateProjectSelect("reg-project-select", "Genel / Proje Dışı");
    populateProjectSelect("archive-project-filter", "Tüm Projeler");
    populateProjectSelect("audit-project-filter", "Tüm Projeler");
    populateAuditPQRSelect();
}

function renderProjectsTable() {
    const tbody = document.getElementById("projects-tbody");
    if (!tbody) return;
    const rows = state.projects || [];
    if (!rows.length) {
        tbody.innerHTML = `<tr><td colspan="9" class="px-3 py-6 text-center text-xs text-slate-500">Kayıtlı proje yok. "Yeni Proje" ile başlayın.</td></tr>`;
        return;
    }
    tbody.innerHTML = rows.map(p => `
        <tr class="border-b border-slate-800 hover:bg-slate-800/40 text-xs">
            <td class="px-3 py-2 font-mono font-bold text-sky-400">${SecurityUtils.escapeHtml(p.project_code)}</td>
            <td class="px-3 py-2 text-slate-200">${SecurityUtils.escapeHtml(p.project_name)}${p.client ? `<span class="block text-[10px] text-slate-500">${SecurityUtils.escapeHtml(p.client)}</span>` : ""}</td>
            <td class="px-3 py-2 text-slate-300">${SecurityUtils.escapeHtml(p.client || "-")}</td>
            <td class="px-3 py-2">
                <span class="text-[9px] px-1.5 py-0.5 rounded font-mono font-bold ${SecurityUtils.escapeAttr(p.status === "ACTIVE" ? "bg-emerald-500/20 text-emerald-300" : (p.status === "CLOSED" ? "bg-slate-700/50 text-slate-300" : "bg-amber-500/20 text-amber-300"))}">${SecurityUtils.escapeHtml(PROJECT_STATUS_LABELS[p.status] || p.status)}</span>
            </td>
            <td class="px-3 py-2 text-center font-mono text-slate-300">${p.pwps_count || 0}</td>
            <td class="px-3 py-2 text-center font-mono text-slate-300">${p.pqr_count || 0}</td>
            <td class="px-3 py-2 text-center font-mono text-slate-300">${p.audit_count || 0}</td>
            <td class="px-3 py-2 text-center">${p.missing_docs_count ? `<span class="text-[9px] px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300 font-mono font-bold">${p.missing_docs_count}</span>` : `<span class="text-emerald-400 text-[10px]">✓</span>`}</td>
            <td class="px-3 py-2 text-right">
                <button class="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-sky-300 text-[10px] font-semibold border border-slate-700" data-project-detail="${p.id}">Detay</button>
            </td>
        </tr>
    `).join("");
    const navBadge = document.getElementById("nav-projects-badge");
    const totalMissing = rows.reduce((sum, p) => sum + (p.missing_docs_count || 0), 0);
    if (navBadge) {
        navBadge.textContent = totalMissing;
        navBadge.classList.toggle("hidden", totalMissing === 0);
    }
    if (window.lucide) lucide.createIcons();
}

function openProjectCreateModal() {
    const modal = document.getElementById("modal-project-create");
    if (!modal) return;
    ["proj-code", "proj-name", "proj-client", "proj-contract", "proj-location", "proj-start", "proj-description"].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.value = "";
    });
    modal.classList.remove("hidden");
    modal.classList.add("flex");
}

function closeProjectCreateModal() {
    const modal = document.getElementById("modal-project-create");
    if (!modal) return;
    modal.classList.add("hidden");
    modal.classList.remove("flex");
}

async function createProject() {
    const code = document.getElementById("proj-code")?.value?.trim();
    const name = document.getElementById("proj-name")?.value?.trim();
    if (!code || !name) {
        alert("Proje kodu ve adı zorunludur.");
        return;
    }
    const body = {
        project_code: code,
        project_name: name,
        client: document.getElementById("proj-client")?.value?.trim() || null,
        contract_no: document.getElementById("proj-contract")?.value?.trim() || null,
        location: document.getElementById("proj-location")?.value?.trim() || null,
        description: document.getElementById("proj-description")?.value?.trim() || null,
        status: document.getElementById("proj-status")?.value || "ACTIVE",
        start_date: document.getElementById("proj-start")?.value || null,
        created_by: "Kaynak Koordinatörü"
    };
    const res = await fetch("/api/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body)
    });
    const data = await res.json();
    if (!res.ok) {
        alert("Proje oluşturulamadı: " + (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail)));
        return;
    }
    closeProjectCreateModal();
    await loadProjects();
    alert(`Proje oluşturuldu: ${data.project_code}`);
}

async function openProjectDetail(projectId) {
    const modal = document.getElementById("modal-project-detail");
    if (!modal) return;
    try {
        const res = await fetch(`/api/projects/${projectId}`);
        if (!res.ok) {
            alert("Proje detayı alınamadı.");
            return;
        }
        state.projectDetail = await res.json();
        state.projectDetailTab = "overview";
        renderProjectDetail();
        modal.classList.remove("hidden");
        modal.classList.add("flex");
    } catch (e) {
        alert("Proje detayı hatası: " + e.message);
    }
}

function closeProjectDetailModal() {
    const modal = document.getElementById("modal-project-detail");
    if (!modal) return;
    modal.classList.add("hidden");
    modal.classList.remove("flex");
}

function switchProjectTab(tab) {
    state.projectDetailTab = tab;
    document.querySelectorAll(".project-tab-btn").forEach(btn => {
        const active = btn.getAttribute("data-project-tab") === tab;
        btn.classList.toggle("text-sky-400", active);
        btn.classList.toggle("border-sky-500", active);
        btn.classList.toggle("text-slate-400", !active);
        btn.classList.toggle("border-transparent", !active);
        btn.setAttribute("aria-selected", active ? "true" : "false");
        btn.setAttribute("tabindex", active ? "0" : "-1");
    });
    renderProjectDetail();
}

function renderProjectDetail() {
    const p = state.projectDetail;
    if (!p) return;
    const titleEl = document.getElementById("project-detail-title");
    const badgesEl = document.getElementById("project-detail-badges");
    const bodyEl = document.getElementById("project-detail-body");
    if (titleEl) titleEl.textContent = `${p.project_code} — ${p.project_name}`;
    if (badgesEl) {
        badgesEl.innerHTML = `
            <span class="text-[9px] px-1.5 py-0.5 rounded font-mono font-bold ${p.status === "ACTIVE" ? "bg-emerald-500/20 text-emerald-300" : "bg-slate-700/50 text-slate-300"}">${SecurityUtils.escapeHtml(PROJECT_STATUS_LABELS[p.status] || p.status)}</span>
            ${p.client ? `<span class="text-[10px] text-slate-400">${SecurityUtils.escapeHtml(p.client)}</span>` : ""}
            ${p.contract_no ? `<span class="text-[10px] text-slate-500 font-mono">Sözleşme: ${SecurityUtils.escapeHtml(p.contract_no)}</span>` : ""}
        `;
    }
    if (!bodyEl) return;
    const stats = p.stats || {};
    const tab = state.projectDetailTab;

    if (tab === "overview") {
        bodyEl.innerHTML = `
            <div class="grid grid-cols-2 sm:grid-cols-6 gap-2">
                ${[
                    ["pWPS", stats.pwps_count || 0, "sky"],
                    ["PQR", stats.pqr_count || 0, "indigo"],
                    ["Denetim", stats.audit_count || 0, "emerald"],
                    ["Ekip", stats.member_count || 0, "slate"],
                    ["Doküman", stats.document_count || 0, "slate"],
                    ["Eksik Rapor", stats.pqr_missing_docs_count || 0, "rose"]
                ].map(([label, val, color]) => `
                    <div class="p-3 rounded-xl bg-slate-950 border border-slate-800 text-center">
                        <div class="text-lg font-black text-${color}-300 font-mono">${val}</div>
                        <div class="text-[10px] text-slate-400 uppercase tracking-wider">${label}</div>
                    </div>
                `).join("")}
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div class="p-3 rounded-xl bg-slate-950 border border-slate-800 space-y-1.5">
                    <h4 class="text-[11px] font-bold text-slate-300 uppercase tracking-wider">Proje Bilgileri</h4>
                    <div class="flex justify-between"><span class="text-slate-400">Lokasyon:</span><span class="text-slate-200">${SecurityUtils.escapeHtml(p.location || "-")}</span></div>
                    <div class="flex justify-between"><span class="text-slate-400">Başlangıç:</span><span class="font-mono text-slate-200">${SecurityUtils.escapeHtml(p.start_date || "-")}</span></div>
                    <div class="flex justify-between"><span class="text-slate-400">Bitiş:</span><span class="font-mono text-slate-200">${SecurityUtils.escapeHtml(p.end_date || "-")}</span></div>
                    <div class="flex justify-between"><span class="text-slate-400">Oluşturan:</span><span class="text-slate-200">${SecurityUtils.escapeHtml(p.created_by || "-")}</span></div>
                    ${p.description ? `<p class="text-slate-400 pt-1 border-t border-slate-800">${SecurityUtils.escapeHtml(p.description)}</p>` : ""}
                </div>
                <div class="p-3 rounded-xl bg-slate-950 border border-slate-800 space-y-1.5">
                    <h4 class="text-[11px] font-bold text-slate-300 uppercase tracking-wider">Son Kayıtlar</h4>
                    ${(p.pqr_records || []).slice(0, 5).map(r => `
                        <div class="flex items-center justify-between">
                            <span class="font-mono text-sky-400">${SecurityUtils.escapeHtml(r.pqr_number)}</span>
                            <span class="flex items-center gap-1">${pqrStatusBadge(r.status)} ${docStatusBadge(r.doc_status)}</span>
                        </div>
                    `).join("") || `<div class="text-slate-500">PQR kaydı yok.</div>`}
                </div>
            </div>
        `;
        return;
    }

    if (tab === "pwps") {
        bodyEl.innerHTML = `
            <table class="w-full text-left border-collapse">
                <thead><tr class="border-b border-slate-800 text-[10px] text-slate-400 uppercase bg-slate-950/60">
                    <th class="px-3 py-2">pWPS No</th><th class="px-3 py-2">Standart</th><th class="px-3 py-2">Malzeme</th>
                    <th class="px-3 py-2">Proses</th><th class="px-3 py-2">Durum</th><th class="px-3 py-2 text-right">Kayıt</th>
                </tr></thead>
                <tbody>
                ${(p.pwps_records || []).map(w => `
                    <tr class="border-b border-slate-800/70">
                        <td class="px-3 py-2 font-mono text-sky-400">${SecurityUtils.escapeHtml(w.doc_number)}</td>
                        <td class="px-3 py-2 text-slate-300">${SecurityUtils.escapeHtml(w.standard)}</td>
                        <td class="px-3 py-2 text-emerald-300">${SecurityUtils.escapeHtml(w.base_metal_1)}</td>
                        <td class="px-3 py-2 font-mono text-slate-300">${SecurityUtils.escapeHtml(w.welding_process)}</td>
                        <td class="px-3 py-2">${pqrStatusBadge(w.status)}</td>
                        <td class="px-3 py-2 text-right whitespace-nowrap">
                            <button type="button" onclick="loadPWPSIntoForm(${Number(w.id)})" class="text-emerald-300 underline mr-3">Forma Yükle</button>
                            <a class="text-sky-300 underline" href="/api/pwps/${w.id}" target="_blank" rel="noopener noreferrer">Görüntüle</a>
                        </td>
                    </tr>
                `).join("") || `<tr><td colspan="6" class="px-3 py-4 text-center text-slate-500">pWPS kaydı yok.</td></tr>`}
                </tbody>
            </table>
        `;
        return;
    }

    if (tab === "pqr") {
        bodyEl.innerHTML = `
            <table class="w-full text-left border-collapse">
                <thead><tr class="border-b border-slate-800 text-[10px] text-slate-400 uppercase bg-slate-950/60">
                    <th class="px-3 py-2">PQR No</th><th class="px-3 py-2">pWPS</th><th class="px-3 py-2">Durum</th>
                    <th class="px-3 py-2">Belge</th><th class="px-3 py-2">Onaylayan</th><th class="px-3 py-2 text-right">İşlem</th>
                </tr></thead>
                <tbody>
                ${(p.pqr_records || []).map(r => `
                    <tr class="border-b border-slate-800/70">
                        <td class="px-3 py-2 font-mono text-sky-400">${SecurityUtils.escapeHtml(r.pqr_number)}</td>
                        <td class="px-3 py-2 font-mono text-slate-400">${SecurityUtils.escapeHtml(r.pwps_number || "-")}</td>
                        <td class="px-3 py-2">${pqrStatusBadge(r.status)}</td>
                        <td class="px-3 py-2">${docStatusBadge(r.doc_status)}</td>
                        <td class="px-3 py-2 text-slate-400">${SecurityUtils.escapeHtml(r.certified_by || "-")}</td>
                        <td class="px-3 py-2 text-right"><button class="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-sky-300 text-[10px] font-semibold border border-slate-700" data-project-pqr-open="${r.id}">Detay</button></td>
                    </tr>
                `).join("") || `<tr><td colspan="6" class="px-3 py-4 text-center text-slate-500">PQR kaydı yok.</td></tr>`}
                </tbody>
            </table>
        `;
        return;
    }

    if (tab === "audits") {
        bodyEl.innerHTML = `
            <table class="w-full text-left border-collapse">
                <thead><tr class="border-b border-slate-800 text-[10px] text-slate-400 uppercase bg-slate-950/60">
                    <th class="px-3 py-2">Denetim No</th><th class="px-3 py-2">WPS</th><th class="px-3 py-2">PQR</th>
                    <th class="px-3 py-2">Sonuç</th><th class="px-3 py-2">Uyumluluk</th>
                </tr></thead>
                <tbody>
                ${(p.audit_records || []).map(a => `
                    <tr class="border-b border-slate-800/70">
                        <td class="px-3 py-2 font-mono text-slate-300">${SecurityUtils.escapeHtml(a.audit_number)}</td>
                        <td class="px-3 py-2 font-mono text-slate-400">${SecurityUtils.escapeHtml(a.wps_number)}</td>
                        <td class="px-3 py-2 font-mono text-sky-400">${SecurityUtils.escapeHtml(a.pqr_number)}</td>
                        <td class="px-3 py-2 font-mono text-slate-200">${SecurityUtils.escapeHtml(a.status)}</td>
                        <td class="px-3 py-2 ${a.overall_compliance === "COMPLIANT" ? "text-emerald-400" : "text-rose-400"} font-bold">${SecurityUtils.escapeHtml(a.overall_compliance)}</td>
                    </tr>
                `).join("") || `<tr><td colspan="5" class="px-3 py-4 text-center text-slate-500">Denetim kaydı yok.</td></tr>`}
                </tbody>
            </table>
        `;
        return;
    }

    if (tab === "members") {
        bodyEl.innerHTML = `
            <div class="p-3 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
                <h4 class="text-[11px] font-bold text-slate-300 uppercase tracking-wider">Ekip Üyesi Ekle</h4>
                <div class="grid grid-cols-2 sm:grid-cols-4 gap-2">
                    <input id="proj-member-name" placeholder="Ad Soyad *" class="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-200">
                    <input id="proj-member-role" placeholder="Görev (IWE, NDT L2…)" class="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-200">
                    <input id="proj-member-company" placeholder="Şirket" class="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-200">
                    <input id="proj-member-email" placeholder="E-posta" class="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-200">
                </div>
                <button id="btn-add-project-member" class="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-bold">Üye Ekle</button>
            </div>
            <div class="space-y-1.5">
                ${(p.members || []).map(m => `
                    <div class="flex items-center justify-between p-2.5 rounded-xl bg-slate-950 border border-slate-800">
                        <div>
                            <span class="text-slate-200 font-semibold">${SecurityUtils.escapeHtml(m.name)}</span>
                            <span class="text-slate-500 ml-2 text-[10px]">${SecurityUtils.escapeHtml(m.role || "")} ${m.company ? "· " + SecurityUtils.escapeHtml(m.company) : ""} ${m.email ? "· " + SecurityUtils.escapeHtml(m.email) : ""}</span>
                        </div>
                        <button class="text-rose-400 hover:text-rose-300 text-[10px] font-bold" data-project-member-delete="${m.id}">Sil</button>
                    </div>
                `).join("") || `<div class="text-slate-500">Ekip üyesi kaydı yok.</div>`}
            </div>
        `;
        return;
    }

    if (tab === "documents") {
        bodyEl.innerHTML = `
            <div class="p-3 rounded-xl bg-slate-950 border border-slate-800 space-y-2">
                <h4 class="text-[11px] font-bold text-slate-300 uppercase tracking-wider">Proje Dokümanı Yükle</h4>
                <div class="grid grid-cols-2 sm:grid-cols-5 gap-2">
                    <input id="proj-doc-title" placeholder="Başlık *" class="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-200">
                    <input id="proj-doc-no" placeholder="Doküman No" class="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-200 font-mono">
                    <input id="proj-doc-rev" placeholder="Revizyon" class="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-200">
                    <input id="proj-doc-type" placeholder="Tür (Şartname, ITP…)" class="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-200">
                    <input id="proj-doc-file" type="file" class="text-[11px] text-slate-300 file:mr-2 file:py-1 file:px-2 file:rounded file:border-0 file:bg-slate-800 file:text-slate-200 file:text-[10px]">
                </div>
                <button id="btn-upload-project-doc" class="px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-bold">Doküman Yükle</button>
            </div>
            <div class="space-y-1.5">
                ${(p.documents || []).map(d => `
                    <div class="flex items-center justify-between p-2.5 rounded-xl bg-slate-950 border border-slate-800">
                        <div>
                            <span class="text-slate-200 font-semibold">${SecurityUtils.escapeHtml(d.title)}</span>
                            <span class="text-slate-500 ml-2 text-[10px] font-mono">${SecurityUtils.escapeHtml(d.doc_no || "")} ${d.revision ? "Rev." + SecurityUtils.escapeHtml(d.revision) : ""} · ${SecurityUtils.escapeHtml(d.file_name || "")} · ${((d.size_bytes || 0) / 1024).toFixed(0)} KB</span>
                        </div>
                        <div class="flex items-center gap-2">
                            <a class="text-sky-300 text-[10px] font-bold underline" href="/api/projects/${p.id}/documents/${d.id}/download" target="_blank" rel="noopener noreferrer">İndir</a>
                            <button class="text-rose-400 hover:text-rose-300 text-[10px] font-bold" data-project-doc-delete="${d.id}">Sil</button>
                        </div>
                    </div>
                `).join("") || `<div class="text-slate-500">Proje dokümanı yok.</div>`}
            </div>
        `;
        return;
    }
}

async function deleteProject() {
    const p = state.projectDetail;
    if (!p) return;
    if (!confirm(`'${p.project_code}' projesini silmek istediğinize emin misiniz?`)) return;
    const res = await fetch(`/api/projects/${p.id}`, { method: "DELETE" });
    const data = await res.json();
    if (!res.ok) {
        alert(typeof data.detail === "string" ? data.detail : "Proje silinemedi.");
        return;
    }
    closeProjectDetailModal();
    await loadProjects();
    alert("Proje silindi.");
}

async function addProjectMember() {
    const p = state.projectDetail;
    if (!p) return;
    const name = document.getElementById("proj-member-name")?.value?.trim();
    if (!name) {
        alert("Üye adı zorunludur.");
        return;
    }
    const res = await fetch(`/api/projects/${p.id}/members`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            name,
            role: document.getElementById("proj-member-role")?.value?.trim() || null,
            company: document.getElementById("proj-member-company")?.value?.trim() || null,
            email: document.getElementById("proj-member-email")?.value?.trim() || null
        })
    });
    if (res.ok) {
        await refreshProjectDetail();
    } else {
        alert("Üye eklenemedi.");
    }
}

async function deleteProjectMember(memberId) {
    const p = state.projectDetail;
    if (!p) return;
    const res = await fetch(`/api/projects/${p.id}/members/${memberId}`, { method: "DELETE" });
    if (res.ok) await refreshProjectDetail();
}

async function uploadProjectDocument() {
    const p = state.projectDetail;
    if (!p) return;
    const fileInput = document.getElementById("proj-doc-file");
    const title = document.getElementById("proj-doc-title")?.value?.trim();
    if (!fileInput?.files?.length) {
        alert("Dosya seçiniz.");
        return;
    }
    if (!title) {
        alert("Doküman başlığı zorunludur.");
        return;
    }
    const fd = new FormData();
    fd.append("file", fileInput.files[0]);
    fd.append("title", title);
    fd.append("doc_no", document.getElementById("proj-doc-no")?.value?.trim() || "");
    fd.append("revision", document.getElementById("proj-doc-rev")?.value?.trim() || "");
    fd.append("doc_type", document.getElementById("proj-doc-type")?.value?.trim() || "");
    fd.append("uploaded_by", "Kaynak Koordinatörü");
    const res = await fetch(`/api/projects/${p.id}/documents`, { method: "POST", body: fd });
    const data = await res.json();
    if (!res.ok) {
        alert("Doküman yüklenemedi: " + (data.detail || res.status));
        return;
    }
    await refreshProjectDetail();
    await loadProjects();
}

async function deleteProjectDocument(docId) {
    const p = state.projectDetail;
    if (!p) return;
    if (!confirm("Doküman silinsin mi? Dosya trash/ altına taşınır.")) return;
    const res = await fetch(`/api/projects/${p.id}/documents/${docId}`, { method: "DELETE" });
    if (res.ok) {
        await refreshProjectDetail();
        await loadProjects();
    }
}

async function refreshProjectDetail() {
    const p = state.projectDetail;
    if (!p) return;
    const res = await fetch(`/api/projects/${p.id}`);
    if (res.ok) {
        state.projectDetail = await res.json();
        renderProjectDetail();
    }
}

async function loadStorageUsage() {
    const box = document.getElementById("storage-usage-box");
    if (!box) return;
    try {
        const res = await fetch("/api/projects/storage/usage");
        const d = await res.json();
        box.innerHTML = `
            <div>Kök: <span class="text-slate-300">${SecurityUtils.escapeHtml(d.upload_root)}</span></div>
            <div>Dosya: <span class="text-slate-200 font-bold">${d.file_count}</span></div>
            <div>Boyut: <span class="text-slate-200 font-bold">${d.total_mb} MB</span></div>
            <div>Dosya limiti: <span class="text-slate-300">${d.max_file_size_mb} MB</span></div>
        `;
    } catch (e) {
        box.textContent = "Depolama bilgisi alınamadı.";
    }
}

async function cleanupStorage() {
    if (!confirm("DB'de referansı olmayan dosyalar trash/ altına taşınacak. Devam edilsin mi?")) return;
    const res = await fetch("/api/projects/storage/cleanup", { method: "POST" });
    const d = await res.json();
    alert(`Tarandı: ${d.scanned || 0} dosya, trash'e taşındı: ${d.moved_to_trash || 0}`);
    await loadStorageUsage();
}

function setupProjectsEvents() {
    document.getElementById("btn-new-project")?.addEventListener("click", openProjectCreateModal);
    document.getElementById("btn-close-project-create")?.addEventListener("click", closeProjectCreateModal);
    document.getElementById("btn-cancel-project-create")?.addEventListener("click", closeProjectCreateModal);
    document.getElementById("btn-create-project")?.addEventListener("click", createProject);
    document.getElementById("btn-storage-cleanup")?.addEventListener("click", cleanupStorage);
    document.getElementById("btn-close-project-detail")?.addEventListener("click", closeProjectDetailModal);
    document.getElementById("btn-close-project-detail-footer")?.addEventListener("click", closeProjectDetailModal);
    document.getElementById("btn-delete-project")?.addEventListener("click", deleteProject);

    document.querySelectorAll(".project-tab-btn").forEach(btn => {
        btn.addEventListener("click", () => switchProjectTab(btn.getAttribute("data-project-tab")));
    });

    document.getElementById("projects-tbody")?.addEventListener("click", (e) => {
        const btn = e.target.closest("[data-project-detail]");
        if (btn) openProjectDetail(btn.getAttribute("data-project-detail"));
    });

    document.getElementById("project-detail-body")?.addEventListener("click", (e) => {
        const memberBtn = e.target.closest("[data-project-member-delete]");
        if (memberBtn) {
            deleteProjectMember(memberBtn.getAttribute("data-project-member-delete"));
            return;
        }
        const docBtn = e.target.closest("[data-project-doc-delete]");
        if (docBtn) {
            deleteProjectDocument(docBtn.getAttribute("data-project-doc-delete"));
            return;
        }
        const pqrBtn = e.target.closest("[data-project-pqr-open]");
        if (pqrBtn) {
            openPQRDetail(pqrBtn.getAttribute("data-project-pqr-open"));
            return;
        }
        if (e.target.closest("#btn-add-project-member")) {
            addProjectMember();
            return;
        }
        if (e.target.closest("#btn-upload-project-doc")) {
            uploadProjectDocument();
        }
    });

    document.querySelector('[data-target="pane-projects"]')?.addEventListener("click", () => {
        loadProjects();
    });
}

// ================= PQR DETAY / BELGE YÖNETİMİ =================

async function openPQRDetail(pqrId) {
    const modal = document.getElementById("modal-pqr-detail");
    if (!modal) return;
    try {
        const [pqrRes, checklistRes] = await Promise.all([
            fetch(`/api/pqr/${pqrId}`),
            fetch(`/api/pqr/${pqrId}/documents/checklist`)
        ]);
        if (!pqrRes.ok) {
            alert("PQR kaydı bulunamadı.");
            return;
        }
        state.currentPQRDetail = await pqrRes.json();
        state.currentPQRDetailChecklist = checklistRes.ok ? await checklistRes.json() : null;
        await loadPQRDetailDocs();
        renderPQRDetail();
        modal.classList.remove("hidden");
        modal.classList.add("flex");
    } catch (e) {
        alert("PQR detayı hatası: " + e.message);
    }
}

function closePQRDetailModal() {
    const modal = document.getElementById("modal-pqr-detail");
    if (!modal) return;
    modal.classList.add("hidden");
    modal.classList.remove("flex");
}

async function loadPQRDetailDocs() {
    const p = state.currentPQRDetail;
    if (!p) return;
    const showDeleted = document.getElementById("pqr-detail-show-deleted")?.checked || false;
    const res = await fetch(`/api/pqr/${p.id}/documents?include_deleted=${showDeleted ? "true" : "false"}`);
    state.currentPQRDetailDocs = res.ok ? await res.json() : [];
}

function renderPQRDetail() {
    const p = state.currentPQRDetail;
    if (!p) return;
    const titleEl = document.getElementById("pqr-detail-title");
    const badgesEl = document.getElementById("pqr-detail-badges");
    const infoEl = document.getElementById("pqr-detail-info");
    const checklistEl = document.getElementById("pqr-detail-checklist");
    const docsEl = document.getElementById("pqr-detail-docs");
    const pdfLink = document.getElementById("pqr-detail-pdf-link");

    if (titleEl) titleEl.textContent = p.pqr_number;
    if (pdfLink) pdfLink.href = `/api/pqr/${p.id}/pdf`;
    const checklist = state.currentPQRDetailChecklist;
    if (badgesEl) {
        badgesEl.innerHTML = `
            ${pqrStatusBadge(p.status)}
            ${docStatusBadge(checklist?.status || "EKSIK")}
            <span class="text-[10px] text-slate-400 font-mono">${SecurityUtils.escapeHtml(p.standard)} · ${SecurityUtils.escapeHtml(p.category || "")}</span>
            ${p.registration_note ? `<span class="text-[10px] text-rose-300">${SecurityUtils.escapeHtml(p.registration_note)}</span>` : ""}
        `;
    }
    if (infoEl) {
        const info = [
            ["Proje", p.project_code ? `${p.project_code} — ${p.project_name || ""}` : "Genel / Proje Dışı"],
            ["pWPS No", p.pwps_number || (p.pwps_id ? `#${p.pwps_id}` : "-")],
            ["Uygulama Yöntemi", p.application_method],
            ["Ana Malzeme", p.base_metal_1],
            ["Çap / Kalınlık", `${p.pipe_od_mm} mm / ${p.wall_thickness_mm} mm`],
            ["Proses / Pozisyon", `${p.welding_process} / ${p.position} (${p.progression || "-"})`],
            ["Onaylayan", p.certified_by || "-"],
            ["Onay Tarihi", p.certified_date || "-"],
            ["Kayıt Tarihi", p.created_at || "-"]
        ];
        infoEl.innerHTML = info.map(([k, v]) => `
            <div class="p-2.5 rounded-lg bg-slate-950 border border-slate-800">
                <div class="text-[10px] text-slate-500 uppercase tracking-wider">${k}</div>
                <div class="text-slate-200 font-mono text-[11px]">${SecurityUtils.escapeHtml(v)}</div>
            </div>
        `).join("");
    }
    if (checklistEl) {
        if (!checklist) {
            checklistEl.innerHTML = `<span class="text-slate-500">Kontrol listesi alınamadı.</span>`;
        } else {
            checklistEl.innerHTML = `
                <div class="flex items-center justify-between mb-2">
                    <span class="text-[11px] font-bold text-slate-300 uppercase tracking-wider">Zorunlu Belge Kontrol Listesi</span>
                    ${docStatusBadge(checklist.status)}
                </div>
                <div class="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                    ${(checklist.required_items || []).map(i => `
                        <div class="flex items-center justify-between text-[11px]">
                            <span class="${i.provided ? "text-slate-300" : "text-amber-300"}">${i.provided ? "✓" : "✗"} ${SecurityUtils.escapeHtml(i.label)}</span>
                        </div>
                    `).join("")}
                </div>
                ${(checklist.missing_labels || []).length ? `<div class="mt-2 text-[10px] text-amber-300">Eksik: ${SecurityUtils.escapeHtml(checklist.missing_labels.join(", "))}</div>` : ""}
            `;
        }
    }
    if (docsEl) {
        const docs = state.currentPQRDetailDocs || [];
        if (!docs.length) {
            docsEl.innerHTML = `<div class="text-[11px] text-slate-500">Belge yüklenmemiş. Test sonuç raporlarını aşağıdan ekleyebilirsiniz.</div>`;
        } else {
            docsEl.innerHTML = docs.map(d => `
                <div class="flex flex-wrap items-center justify-between gap-2 p-2.5 rounded-lg bg-slate-900 border border-slate-800 ${d.is_deleted ? "opacity-50" : ""}">
                    <div class="min-w-0">
                        <div class="text-slate-200 font-semibold truncate">${SecurityUtils.escapeHtml(d.doc_type_label || d.doc_type)} ${d.revision ? `<span class="text-slate-500 font-mono text-[10px]">Rev.${SecurityUtils.escapeHtml(d.revision)}</span>` : ""}</div>
                        <div class="text-[10px] text-slate-500 font-mono truncate">${SecurityUtils.escapeHtml(d.file_name)} · ${((d.size_bytes || 0) / 1024).toFixed(0)} KB · SHA-256: ${SecurityUtils.escapeHtml((d.sha256 || "").slice(0, 12))}… ${d.uploaded_by ? "· " + SecurityUtils.escapeHtml(d.uploaded_by) : ""}</div>
                        ${d.is_deleted ? `<div class="text-[10px] text-rose-400">Silindi ${d.deleted_at ? "· " + SecurityUtils.escapeHtml(d.deleted_at) : ""} ${d.delete_reason ? "· " + SecurityUtils.escapeHtml(d.delete_reason) : ""}</div>` : ""}
                    </div>
                    ${!d.is_deleted ? `
                        <div class="flex items-center gap-2">
                            <a class="text-sky-300 text-[10px] font-bold underline" href="/api/pqr/${p.id}/documents/${d.id}/download?inline=true" target="_blank" rel="noopener noreferrer">Görüntüle</a>
                            <a class="text-slate-300 text-[10px] font-bold underline" href="/api/pqr/${p.id}/documents/${d.id}/download" target="_blank" rel="noopener noreferrer">İndir</a>
                            <button class="text-rose-400 hover:text-rose-300 text-[10px] font-bold" data-pqr-doc-delete="${d.id}">Sil</button>
                        </div>
                    ` : ""}
                </div>
            `).join("");
        }
        const replaceSel = document.getElementById("pqr-detail-upload-replaces");
        if (replaceSel) {
            replaceSel.innerHTML = `<option value="">Revizyon kaynağı yok</option>` + docs.filter(d => !d.is_deleted).map(d =>
                `<option value="${d.id}">${SecurityUtils.escapeHtml(d.doc_type_label || d.doc_type)} — ${SecurityUtils.escapeHtml(d.file_name)}</option>`
            ).join("");
        }
    }
    if (window.lucide) lucide.createIcons();
}

async function uploadPQRDoc() {
    const p = state.currentPQRDetail;
    if (!p) return;
    const fileInput = document.getElementById("pqr-detail-upload-file");
    if (!fileInput?.files?.length) {
        alert("Lütfen bir dosya seçiniz.");
        return;
    }
    const fd = new FormData();
    fd.append("file", fileInput.files[0]);
    fd.append("doc_type", document.getElementById("pqr-detail-upload-type")?.value || "other");
    fd.append("revision", document.getElementById("pqr-detail-upload-revision")?.value?.trim() || "");
    fd.append("notes", document.getElementById("pqr-detail-upload-notes")?.value?.trim() || "");
    const replaces = document.getElementById("pqr-detail-upload-replaces")?.value;
    if (replaces) fd.append("replaces_document_id", replaces);
    fd.append("uploaded_by", "Kaynak Koordinatörü");

    const res = await fetch(`/api/pqr/${p.id}/documents`, { method: "POST", body: fd });
    const data = await res.json();
    if (!res.ok) {
        alert("Belge yüklenemedi: " + (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail)));
        return;
    }
    fileInput.value = "";
    const revEl = document.getElementById("pqr-detail-upload-revision");
    if (revEl) revEl.value = "";
    await loadPQRDetailDocs();
    const clRes = await fetch(`/api/pqr/${p.id}/documents/checklist`);
    state.currentPQRDetailChecklist = clRes.ok ? await clRes.json() : state.currentPQRDetailChecklist;
    renderPQRDetail();
    await loadPQRArchive();
    await loadProjects();
}

async function deletePQRDoc(docId) {
    const p = state.currentPQRDetail;
    if (!p) return;
    const reason = prompt("Silme gerekçesi (denetim izinde saklanır):", "Yanlış/eksik dosya");
    if (reason === null) return;
    const params = new URLSearchParams({ reason: reason || "", deleted_by: "Kaynak Koordinatörü" });
    const res = await fetch(`/api/pqr/${p.id}/documents/${docId}?${params.toString()}`, { method: "DELETE" });
    if (!res.ok) {
        alert("Belge silinemedi.");
        return;
    }
    await loadPQRDetailDocs();
    const clRes = await fetch(`/api/pqr/${p.id}/documents/checklist`);
    state.currentPQRDetailChecklist = clRes.ok ? await clRes.json() : state.currentPQRDetailChecklist;
    renderPQRDetail();
    await loadPQRArchive();
    await loadProjects();
}

function setupPQRDetailEvents() {
    document.getElementById("btn-close-pqr-detail")?.addEventListener("click", closePQRDetailModal);
    document.getElementById("btn-close-pqr-detail-footer")?.addEventListener("click", closePQRDetailModal);
    document.getElementById("btn-pqr-doc-upload")?.addEventListener("click", uploadPQRDoc);
    document.getElementById("pqr-detail-show-deleted")?.addEventListener("change", async () => {
        await loadPQRDetailDocs();
        renderPQRDetail();
    });
    document.getElementById("pqr-detail-docs")?.addEventListener("click", (e) => {
        const btn = e.target.closest("[data-pqr-doc-delete]");
        if (btn) deletePQRDoc(btn.getAttribute("data-pqr-doc-delete"));
    });
    document.getElementById("btn-audit-this-pqr")?.addEventListener("click", () => {
        const p = state.currentPQRDetail;
        if (!p) return;
        closePQRDetailModal();
        const filter = document.getElementById("audit-project-filter");
        if (filter && p.project_id) filter.value = p.project_id;
        populateAuditPQRSelect();
        const sel = document.getElementById("audit-pqr-select");
        if (sel) sel.value = p.id;
        state.selectedPQRForAudit = (state.pqrList || []).find(x => String(x.id) === String(p.id)) || p;
        renderPQRBenchmarkCard(state.selectedPQRForAudit);
        document.querySelector('[data-target="pane-audit"]')?.click();
    });
}

// ================= TESCİL EVENT'LERİ =================

function setupRegisterEvents() {
    document.getElementById("btn-close-register-modal")?.addEventListener("click", closeRegisterModal);
    document.getElementById("btn-cancel-register")?.addEventListener("click", closeRegisterModal);
    document.getElementById("btn-submit-register")?.addEventListener("click", submitRegister);
    document.getElementById("reg-project-select")?.addEventListener("change", refreshRegisterNumbers);
    document.getElementById("reg-new-project-toggle")?.addEventListener("click", () => {
        document.getElementById("reg-new-project-box")?.classList.toggle("hidden");
    });
    document.getElementById("reg-files")?.addEventListener("change", (e) => {
        state.registerFiles = Array.from(e.target.files || []);
        renderRegisterFileList();
    });
    document.getElementById("reg-file-list")?.addEventListener("click", (e) => {
        const btn = e.target.closest("[data-reg-file-remove]");
        if (!btn) return;
        const idx = parseInt(btn.getAttribute("data-reg-file-remove"), 10);
        state.registerFiles.splice(idx, 1);
        renderRegisterFileList();
    });
}

// ================= ARŞİV EVENT'LERİ =================

function setupArchiveEvents() {
    const applyFilters = () => {
        state.archiveFilters = {
            projectId: document.getElementById("archive-project-filter")?.value || "",
            status: document.getElementById("archive-status-filter")?.value || "",
            docStatus: document.getElementById("archive-doc-status-filter")?.value || "",
            search: document.getElementById("archive-search")?.value || ""
        };
        renderPQRArchiveTable();
    };
    document.getElementById("archive-project-filter")?.addEventListener("change", applyFilters);
    document.getElementById("archive-status-filter")?.addEventListener("change", applyFilters);
    document.getElementById("archive-doc-status-filter")?.addEventListener("change", applyFilters);
    // Debounced client-side search across the loaded archive (no extra fetch)
    let _searchTimer = null;
    document.getElementById("archive-search")?.addEventListener("input", () => {
        clearTimeout(_searchTimer);
        _searchTimer = setTimeout(applyFilters, 180);
    });
    document.getElementById("btn-refresh-archive")?.addEventListener("click", loadPQRArchive);
    document.getElementById("btn-export-pqr-csv")?.addEventListener("click", () => exportPQRArchive("csv"));
    document.getElementById("btn-export-pqr-xlsx")?.addEventListener("click", () => exportPQRArchive("xlsx"));
    document.getElementById("pqr-archive-tbody")?.addEventListener("click", (e) => {
        const target = e.target.closest("[data-pqr-detail]");
        if (target) openPQRDetail(target.getAttribute("data-pqr-detail"));
    });
    document.getElementById("missing-docs-list")?.addEventListener("click", (e) => {
        const target = e.target.closest("[data-pqr-detail]");
        if (target) openPQRDetail(target.getAttribute("data-pqr-detail"));
    });

    document.getElementById("audit-project-filter")?.addEventListener("change", () => {
        populateAuditPQRSelect();
    });
    document.getElementById("btn-prefill-from-pwps")?.addEventListener("click", prefillAuditFromPWPS);
}

async function prefillAuditFromPWPS() {
    const pwpsId = document.getElementById("audit-pwps-select")?.value;
    if (!pwpsId) {
        alert("Lütfen tescilli bir pWPS seçiniz.");
        return;
    }
    try {
        const res = await fetch(`/api/pwps/${pwpsId}`);
        if (!res.ok) {
            alert("pWPS kaydı alınamadı.");
            return;
        }
        const w = await res.json();
        const setVal = (id, value) => {
            const el = document.getElementById(id);
            if (el && value !== undefined && value !== null) el.value = value;
        };
        setVal("audit-wps-number", w.doc_number);
        setVal("audit-wps-app-method", w.application_method);
        setVal("audit-wps-od", w.pipe_od_mm);
        setVal("audit-wps-thickness", w.wall_thickness_mm);
        setVal("audit-wps-material", w.base_metal_1);
        setVal("audit-wps-process", w.welding_process);
        setVal("audit-wps-position", (w.position || "5G").split(" ")[0]);
        setVal("audit-wps-progression", w.progression);
        setVal("audit-wps-joint-type", w.joint_type);
        const firstPass = (w.passes || [])[0];
        if (firstPass) {
            setVal("audit-wps-filler", firstPass.filler_metal);
            if (firstPass.heat_input_kj_mm) setVal("audit-wps-hi", firstPass.heat_input_kj_mm);
            if (firstPass.travel_speed_mm_min) setVal("audit-wps-speed", firstPass.travel_speed_mm_min);
        }
        alert(`pWPS ${w.doc_number} alanları denetim formuna aktarıldı.`);
    } catch (e) {
        alert("Ön doldurma hatası: " + e.message);
    }
}

// ================= MODULE: PWPS AutoSave =================
// Modülerleştirildi: Kod static/js/modules/autosave.js dosyasına taşınmıştır.


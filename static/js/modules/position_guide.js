/**
 * Live Welding Position Info Card & Visual Position Guide Modal (ASME IX QW-461 / ISO 6947)
 */
(function () {
    "use strict";

    function escapeHtml(v) {
        if (window.SecurityUtils && typeof window.SecurityUtils.escapeHtml === "function") {
            return window.SecurityUtils.escapeHtml(v == null ? "" : String(v));
        }
        return String(v == null ? "" : v)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    const POSITIONS = {
        "1G": {
            code: "1G",
            title: "Düz Alın (Flat Groove)",
            iso6947: "PA",
            axisLabel: "0° Yatay · Döner (Boru) / Düz (Plaka)",
            summary: "İş parçası yataydır (0°); boruda boru ekseni etrafında döndürülerek kaynak her zaman düz (12:00) konumda atılır.",
            qualification: "ASME IX QW-461.9: Yalnız 1G/1F kapsar · Dikey ilerleme yok.",
            forms: ["pipe", "plate"],
            category: "groove",
            angle: 0,
            rotated: true,
            vertical: false,
        },
        "2G": {
            code: "2G",
            title: "Yatay Alın (Horizontal Groove)",
            iso6947: "PC",
            axisLabel: "90° Düşey Eksen · Sabit",
            summary: "Boru ekseni dikey (90°), kaynak dikişi yatay düzlemdedir; plaka düşey konumda yatay dikiş atılır.",
            qualification: "ASME IX QW-461.9: 1G, 2G ve 1F, 2F kapsar · API 1104 §5: Sabit/döner yatay.",
            forms: ["pipe", "plate"],
            category: "groove",
            angle: 90,
            rotated: false,
            vertical: false,
        },
        "3G": {
            code: "3G",
            title: "Düşey Alın (Vertical Groove)",
            iso6947: "PF / PG",
            axisLabel: "90° Düşey Plaka · Dikey Dikiş",
            summary: "Plaka dikey konumda, kaynak dikişi dikey eksende yukarı (PF) veya aşağı (PG) ilerler.",
            qualification: "ASME IX QW-461.3: Plaka alın pozisyonu (boruda karşılığı 5G'dir).",
            forms: ["plate"],
            category: "groove",
            angle: 90,
            rotated: false,
            vertical: true,
        },
        "4G": {
            code: "4G",
            title: "Tavan Alın (Overhead Groove)",
            iso6947: "PE",
            axisLabel: "0° Tavan · Alttan Kaynak",
            summary: "Plaka yatay tavanda durur; kaynak yerçekimine karşı alttan yukarı doğru yapılır.",
            qualification: "ASME IX QW-461.3: Plaka tavan pozisyonu (boruda 5G tavan bölgesini içerir).",
            forms: ["plate"],
            category: "groove",
            angle: 0,
            overhead: true,
            rotated: false,
            vertical: false,
        },
        "5G": {
            code: "5G",
            title: "Sabit Yatay Boru Alın (Horizontal Fixed Pipe)",
            iso6947: "PF / PG · PH / PJ",
            axisLabel: "0° Yatay · Sabit Boru",
            summary: "Boru yatayda sabittir; kaynakçı saat 12→6 (PG) veya 6→12 (PF) boyunca düz, dikey ve tavan pozisyonlarını döner.",
            qualification: "ASME IX QW-461.9: 1G, 3G, 4G, 5G + 1F–5F kapsar · İlerleme paso bazında seçilir.",
            forms: ["pipe"],
            category: "groove",
            angle: 0,
            rotated: false,
            vertical: true,
        },
        "6G": {
            code: "6G",
            title: "45° Eğimli Sabit Boru (Inclined Fixed Pipe)",
            iso6947: "H-L045 / J-L045",
            axisLabel: "45° Eğimli · Sabit Boru",
            summary: "Boru ekseni zemine tam 45° sabit eğimlidir; boru çevresinde tüm pozisyon bileşenleri bir arada test edilir.",
            qualification: "ASME IX QW-461.9 & API 1104: Tüm alın ve köşe pozisyonlarını (1G–6G, 1F–6F) kapsar.",
            forms: ["pipe"],
            category: "groove",
            angle: 45,
            rotated: false,
            vertical: true,
        },
        "6GR": {
            code: "6GR",
            title: "45° Kısıtlı Halka Boru (T-/K-/Y-Connection)",
            iso6947: "H-L045 (Restricted)",
            axisLabel: "45° Eğimli · Kısıtlı Halka",
            summary: "45° eğimli sabit boruda kaynak kök/yüzeyine yakın kısıtlama halkası bulunur; T/K/Y branşmanları kalifiye eder.",
            qualification: "ASME IX QW-461.9 / AWS D1.1: Kısıtlı erişimli tüm alın & T/K/Y pozisyonlarını kapsar.",
            forms: ["pipe"],
            category: "groove",
            angle: 45,
            rotated: false,
            vertical: true,
            restricted: true,
        },
        "1F": {
            code: "1F",
            title: "Düz / Tekne Köşe (Flat Fillet)",
            iso6947: "PA",
            axisLabel: "45° Tekne (Plaka) / Döner (Boru)",
            summary: "Birleşim V-teknesi gibi 45° eğik tutulur (veya boru döndürülür) ki köşe dikişi düz havuzda yatay dökülsün.",
            qualification: "ASME IX QW-461.9: Yalnız 1F kapsar · Düşük akışkanlık riski.",
            forms: ["pipe", "plate"],
            category: "fillet",
            angle: 45,
            rotated: true,
            vertical: false,
        },
        "2F": {
            code: "2F",
            title: "Yatay Köşe (Horizontal Fillet)",
            iso6947: "PB",
            axisLabel: "90° Düşey Boru/Flanş · Yatay Dikiş",
            summary: "Alt parça yatay, dikey parça (veya boru) diktir; köşe kaynağı yatay eksende omuzda atılır.",
            qualification: "ASME IX QW-461.9: 1F ve 2F pozisyonlarını kapsar.",
            forms: ["pipe", "plate"],
            category: "fillet",
            angle: 90,
            rotated: false,
            vertical: false,
        },
        "3F": {
            code: "3F",
            title: "Düşey Köşe (Vertical Fillet)",
            iso6947: "PF / PG",
            axisLabel: "90° Düşey · Dikey Köşe Dikişi",
            summary: "İki dikey yüzeyin birleşiminde kaynak dikişi dikey olarak yukarı (PF) veya aşağı (PG) ilerler.",
            qualification: "ASME IX QW-461.9: 1F, 2F, 3F kapsar · İlerleme yönü esastır.",
            forms: ["pipe", "plate"],
            category: "fillet",
            angle: 90,
            rotated: false,
            vertical: true,
        },
        "4F": {
            code: "4F",
            title: "Tavan Köşe (Overhead Fillet)",
            iso6947: "PD",
            axisLabel: "Tavan · Alttan Köşe Kaynağı",
            summary: "Yatay tavan plakasına veya manşon altına dik inen elemanın köşe dikişi alttan yukarı atılır.",
            qualification: "ASME IX QW-461.9: 1F, 2F, 4F kapsar.",
            forms: ["pipe", "plate"],
            category: "fillet",
            angle: 0,
            overhead: true,
            rotated: false,
            vertical: false,
        },
        "5F": {
            code: "5F",
            title: "Sabit Yatay Boru Köşe (Fixed Pipe Fillet)",
            iso6947: "PH / PJ",
            axisLabel: "0° Yatay · Sabit Boru Köşesi",
            summary: "Boru yatayda sabittir (döndürülmez); manşon/flanş köşe dikişi boru çevresinde düz, dikey ve tavandan geçer.",
            qualification: "ASME IX QW-461.9 & API 1104 §5.4.2.5: 1F–5F kapsar (döner 1F ile kalifiye edilemez).",
            forms: ["pipe"],
            category: "fillet",
            angle: 0,
            rotated: false,
            vertical: true,
        },
        "6F": {
            code: "6F",
            title: "45° Eğimli Boru Köşe (Inclined Pipe Fillet)",
            iso6947: "H-L045 / J-L045",
            axisLabel: "45° Eğimli · Sabit Boru Köşesi",
            summary: "Boru veya manşon ekseni 45° sabit eğimlidir; en kapsamlı boru köşe kaynağı kalifikasyon pozisyonudur.",
            qualification: "ASME IX QW-461.9 & API 1104: Tüm köşe pozisyonlarını (1F–6F) kapsar.",
            forms: ["pipe"],
            category: "fillet",
            angle: 45,
            rotated: false,
            vertical: true,
        },
    };

    function getMeta(positionCode) {
        const raw = String(positionCode || "5G").toUpperCase();
        const m = raw.match(/(6GR|[1-6][GF])/);
        const key = m ? m[1] : "5G";
        return POSITIONS[key] || POSITIONS["5G"];
    }

    function renderSchematicSvg(positionCode, productForm = "pipe", width = 92, height = 66) {
        const meta = getMeta(positionCode);
        const isPlate = productForm === "plate" || ["3G", "4G"].includes(meta.code);
        const isFillet = meta.category === "fillet";
        const code = meta.code;

        // Gravity indicator on far left
        const gravitySvg = `
            <g stroke="#38bdf8" stroke-width="1.3" fill="#38bdf8">
                <line x1="9" y1="12" x2="9" y2="33" />
                <polygon points="9,36 6.2,30 11.8,30" />
            </g>
            <text x="9" y="46" text-anchor="middle" fill="#38bdf8" font-size="8" font-family="monospace" font-weight="bold">g</text>
        `;

        // Right-side progression or rotation glyphs
        let motionSvg = "";
        if (meta.rotated) {
            motionSvg = `
                <path d="M 76 15 A 7 7 0 1 1 70 25" fill="none" stroke="#10b981" stroke-width="1.4" />
                <polygon points="78,12 73,16 78,19" fill="#10b981" />
                <text x="75" y="34" text-anchor="middle" fill="#10b981" font-size="7" font-family="monospace" font-weight="bold">↻</text>
            `;
        } else if (meta.vertical) {
            motionSvg = `
                <g stroke="#10b981" stroke-width="1.3" fill="#10b981">
                    <line x1="82" y1="16" x2="82" y2="34" />
                    <polygon points="82,13 79.5,18 84.5,18" />
                    <polygon points="82,37 79.5,32 84.5,32" />
                </g>
            `;
        }

        let geometrySvg = "";
        const cx = 48, cy = 31;

        if (!isFillet && !isPlate) {
            // Pipe Groove (1G, 2G, 5G, 6G, 6GR)
            const rotDeg = (code === "2G") ? -90 : (code === "6G" || code === "6GR") ? -45 : 0;
            const ringSvg = meta.restricted
                ? `<rect x="26" y="-12" width="4" height="24" rx="1" fill="#ef4444" opacity="0.9" />`
                : "";
            geometrySvg = `
                <g transform="translate(${cx},${cy}) rotate(${rotDeg})">
                    <rect x="-22" y="-9" width="20" height="18" rx="1.5" fill="#475569" stroke="#94a3b8" stroke-width="1" />
                    <rect x="2" y="-9" width="20" height="18" rx="1.5" fill="#475569" stroke="#94a3b8" stroke-width="1" />
                    <rect x="-2.5" y="-10" width="5" height="20" rx="1" fill="#f59e0b" stroke="#fbbf24" stroke-width="0.9" />
                    ${ringSvg}
                    <line x1="-28" y1="0" x2="28" y2="0" stroke="#38bdf8" stroke-width="1" stroke-dasharray="3,2" />
                </g>
            `;
        } else if (!isFillet && isPlate) {
            // Plate Groove (1G, 2G, 3G, 4G)
            if (code === "1G" || code === "4G") {
                const beadY = code === "4G" ? cy + 5 : cy - 5;
                const plateY = code === "4G" ? cy - 6 : cy;
                geometrySvg = `
                    <rect x="24" y="${plateY}" width="21" height="7" fill="#475569" stroke="#94a3b8" stroke-width="1" />
                    <rect x="51" y="${plateY}" width="21" height="7" fill="#475569" stroke="#94a3b8" stroke-width="1" />
                    <polygon points="45,${plateY} 51,${plateY} 48,${beadY}" fill="#f59e0b" stroke="#fbbf24" stroke-width="0.8" />
                    <line x1="20" y1="${plateY + 3.5}" x2="76" y2="${plateY + 3.5}" stroke="#38bdf8" stroke-width="0.9" stroke-dasharray="3,2" />
                `;
            } else {
                // 2G or 3G vertical plate
                const seam = code === "2G"
                    ? `<rect x="28" y="${cy - 2.5}" width="40" height="5" fill="#f59e0b" />`
                    : `<rect x="${cx - 2.5}" y="11" width="5" height="40" fill="#f59e0b" />`;
                geometrySvg = `
                    <rect x="28" y="11" width="40" height="40" rx="1.5" fill="#475569" stroke="#94a3b8" stroke-width="1" />
                    ${seam}
                    <line x1="${cx}" y1="7" x2="${cx}" y2="55" stroke="#38bdf8" stroke-width="0.9" stroke-dasharray="3,2" />
                `;
            }
        } else {
            // Fillet (1F-6F) — Pipe collar or Plate T-joint schematic
            if (code === "1F") {
                // 45° V-trough / rolled 45° fillet
                geometrySvg = `
                    <g transform="translate(${cx},${cy + 4}) rotate(-45)">
                        <rect x="-18" y="0" width="36" height="6" fill="#475569" stroke="#94a3b8" stroke-width="1" />
                        <rect x="-3" y="-20" width="6" height="20" fill="#475569" stroke="#94a3b8" stroke-width="1" />
                        <polygon points="3,0 10,0 3,-7" fill="#f59e0b" stroke="#fbbf24" stroke-width="0.8" />
                    </g>
                `;
            } else if (code === "2F") {
                // Horizontal plate / vertical sleeve flange
                geometrySvg = `
                    <rect x="24" y="38" width="48" height="7" fill="#475569" stroke="#94a3b8" stroke-width="1" />
                    <rect x="44" y="12" width="8" height="26" fill="#475569" stroke="#94a3b8" stroke-width="1" />
                    <polygon points="52,38 60,38 52,30" fill="#f59e0b" stroke="#fbbf24" stroke-width="0.8" />
                    <polygon points="44,38 36,38 44,30" fill="#f59e0b" stroke="#fbbf24" stroke-width="0.8" />
                `;
            } else if (code === "4F") {
                // Overhead T-joint
                geometrySvg = `
                    <rect x="24" y="14" width="48" height="7" fill="#475569" stroke="#94a3b8" stroke-width="1" />
                    <rect x="44" y="21" width="8" height="24" fill="#475569" stroke="#94a3b8" stroke-width="1" />
                    <polygon points="52,21 60,21 52,29" fill="#f59e0b" stroke="#fbbf24" stroke-width="0.8" />
                    <polygon points="44,21 36,21 44,29" fill="#f59e0b" stroke="#fbbf24" stroke-width="0.8" />
                `;
            } else if (code === "3F") {
                // Vertical T-joint (3D-style front elevation)
                geometrySvg = `
                    <rect x="30" y="12" width="36" height="38" rx="1" fill="#475569" stroke="#94a3b8" stroke-width="1" />
                    <rect x="45" y="12" width="6" height="38" fill="#64748b" stroke="#cbd5e1" stroke-width="0.8" />
                    <rect x="51" y="13" width="3.5" height="36" fill="#f59e0b" />
                `;
            } else {
                // 5F (0° pipe collar) or 6F (45° pipe collar)
                const rotDeg = code === "6F" ? -45 : 0;
                geometrySvg = `
                    <g transform="translate(${cx},${cy}) rotate(${rotDeg})">
                        <rect x="-24" y="-7" width="48" height="14" rx="1.5" fill="#475569" stroke="#94a3b8" stroke-width="1" />
                        <rect x="-7" y="-12" width="14" height="24" rx="1" fill="#64748b" stroke="#cbd5e1" stroke-width="1" />
                        <polygon points="7,-7 13,-7 7,-12" fill="#f59e0b" />
                        <polygon points="7,7 13,7 7,12" fill="#f59e0b" />
                        <line x1="-28" y1="0" x2="28" y2="0" stroke="#38bdf8" stroke-width="0.9" stroke-dasharray="3,2" />
                    </g>
                `;
            }
        }

        const axisAngleText = meta.angle === 45 ? "45°" : (meta.angle === 90 ? "90°" : "0°");
        return `<svg viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" class="shrink-0 rounded bg-slate-900 border border-slate-800" aria-hidden="true">
            ${gravitySvg}
            ${geometrySvg}
            ${motionSvg}
            <text x="${cx}" y="61" text-anchor="middle" fill="#94a3b8" font-size="8" font-family="monospace" font-weight="bold">${escapeHtml(code)} · Eksen ${axisAngleText}</text>
        </svg>`;
    }

    function renderInfoCard(containerId, opts = {}) {
        const container = document.getElementById(containerId);
        if (!container) return;
        const pos = opts.position || "5G";
        const form = opts.productForm || "pipe";
        const meta = getMeta(pos);
        const guideBtnId = `${containerId}-guide-btn`;
        const svg_html = renderSchematicSvg(meta.code, form, 92, 66);

        container.innerHTML = `
            <div class="rounded-lg bg-slate-950/90 border border-slate-800 p-2.5 flex items-start gap-2.5 shadow-sm">
                ${svg_html}
                <div class="flex-1 min-w-0">
                    <div class="flex items-center justify-between gap-1.5 flex-wrap">
                        <div class="flex items-center gap-1.5 min-w-0">
                            <span class="px-1.5 py-0.5 rounded bg-sky-950 border border-sky-800 text-[10px] font-mono font-bold text-sky-300">${escapeHtml(meta.code)}</span>
                            <span class="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-700 text-[10px] font-mono text-slate-300">ISO: ${escapeHtml(meta.iso6947)}</span>
                        </div>
                        <button type="button" id="${escapeHtml(guideBtnId)}" class="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 text-[10px] font-bold text-sky-300 transition-colors cursor-pointer shrink-0">
                            Görsel Rehber
                        </button>
                    </div>
                    <p class="text-[11px] font-semibold text-slate-200 mt-1 truncate" title="${escapeHtml(meta.title)}">${escapeHtml(meta.title)} — <span class="text-amber-300 font-mono">${escapeHtml(meta.axisLabel)}</span></p>
                    <p class="text-[11px] text-slate-400 leading-snug mt-0.5">${escapeHtml(meta.summary)}</p>
                    <p class="text-[10px] text-emerald-300/90 font-mono mt-1 leading-snug">${escapeHtml(meta.qualification)}</p>
                </div>
            </div>
        `;

        const btn = document.getElementById(guideBtnId);
        if (btn) {
            btn.addEventListener("click", () => {
                openGuideModal({
                    selectId: opts.selectId || "pwps-position",
                    productForm: form,
                    weldCategory: opts.weldCategory || (meta.category === "fillet" ? "fillet" : "groove"),
                    currentPosition: meta.code,
                });
            });
        }
    }

    let _activeModalOpts = { selectId: "pwps-position", productForm: "pipe", weldCategory: "groove", currentPosition: "5G" };
    let _modalMode = "active";

    function renderGuideGrid() {
        const grid = document.getElementById("pos-guide-grid");
        const tabActive = document.getElementById("pos-guide-tab-active");
        const tabAll = document.getElementById("pos-guide-tab-all");
        if (!grid) return;

        if (tabActive && tabAll) {
            tabActive.className = _modalMode === "active"
                ? "px-3 py-1 rounded text-xs font-bold bg-sky-600 text-white"
                : "px-3 py-1 rounded text-xs font-semibold bg-slate-800 text-slate-300 hover:bg-slate-700";
            tabAll.className = _modalMode === "all"
                ? "px-3 py-1 rounded text-xs font-bold bg-sky-600 text-white"
                : "px-3 py-1 rounded text-xs font-semibold bg-slate-800 text-slate-300 hover:bg-slate-700";
        }

        const selEl = document.getElementById(_activeModalOpts.selectId);
        const validInSelect = selEl ? new Set(Array.from(selEl.options).map(o => o.value)) : null;

        const list = Object.values(POSITIONS).filter(meta => {
            if (_modalMode === "all") return true;
            if (validInSelect && validInSelect.size > 0) return validInSelect.has(meta.code);
            return meta.forms.includes(_activeModalOpts.productForm) && meta.category === _activeModalOpts.weldCategory;
        });

        grid.innerHTML = list.map(meta => {
            const isSelected = meta.code === _activeModalOpts.currentPosition;
            const disabled = validInSelect && validInSelect.size > 0 && !validInSelect.has(meta.code);
            const borderCls = isSelected
                ? "border-sky-500 ring-1 ring-sky-500/40 bg-slate-900"
                : "border-slate-800 hover:border-sky-600/70 bg-slate-950/90";
            const svg_html = renderSchematicSvg(meta.code, _activeModalOpts.productForm, 88, 64);
            const selected_html = isSelected ? '<span class="text-[10px] px-1.5 py-0.5 rounded bg-sky-950 text-sky-300 font-bold">Seçili</span>' : "";
            return `
                <button type="button" data-guide-pos="${escapeHtml(meta.code)}" ${disabled ? "disabled" : ""}
                    class="text-left rounded-lg border ${borderCls} p-3 flex items-start gap-2.5 transition-colors ${disabled ? "opacity-45 cursor-not-allowed" : "cursor-pointer"}">
                    ${svg_html}
                    <div class="flex-1 min-w-0">
                        <div class="flex items-center justify-between gap-1">
                            <span class="text-xs font-bold text-slate-100 font-mono">${escapeHtml(meta.code)} <span class="text-sky-400">(${escapeHtml(meta.iso6947)})</span></span>
                            ${selected_html}
                        </div>
                        <p class="text-[11px] font-semibold text-amber-300 mt-0.5">${escapeHtml(meta.axisLabel)}</p>
                        <p class="text-[11px] text-slate-400 leading-snug mt-0.5">${escapeHtml(meta.summary)}</p>
                    </div>
                </button>
            `;
        }).join("");

        grid.querySelectorAll("[data-guide-pos]").forEach(btn => {
            btn.addEventListener("click", () => {
                if (btn.disabled) return;
                const posCode = btn.getAttribute("data-guide-pos");
                const targetSel = document.getElementById(_activeModalOpts.selectId);
                if (targetSel && posCode) {
                    targetSel.value = posCode;
                    targetSel.dispatchEvent(new Event("change", { bubbles: true }));
                }
                closeGuideModal();
            });
        });
    }

    function openGuideModal(opts = {}) {
        const modal = document.getElementById("modal-position-guide");
        if (!modal) return;
        _activeModalOpts = { ..._activeModalOpts, ...opts };
        _modalMode = "active";
        renderGuideGrid();
        modal.classList.remove("hidden");
    }

    function closeGuideModal() {
        const modal = document.getElementById("modal-position-guide");
        if (modal) modal.classList.add("hidden");
    }

    document.addEventListener("DOMContentLoaded", () => {
        const modal = document.getElementById("modal-position-guide");
        if (!modal) return;
        document.getElementById("btn-close-pos-guide")?.addEventListener("click", closeGuideModal);
        document.getElementById("btn-close-pos-guide-bottom")?.addEventListener("click", closeGuideModal);
        document.getElementById("pos-guide-tab-active")?.addEventListener("click", () => { _modalMode = "active"; renderGuideGrid(); });
        document.getElementById("pos-guide-tab-all")?.addEventListener("click", () => { _modalMode = "all"; renderGuideGrid(); });
        modal.addEventListener("click", (e) => { if (e.target === modal) closeGuideModal(); });
        document.addEventListener("keydown", (e) => {
            if (e.key === "Escape" && !modal.classList.contains("hidden")) closeGuideModal();
        });
    });

    window.PositionGuide = {
        getMeta,
        renderSchematicSvg,
        renderInfoCard,
        openGuideModal,
        closeGuideModal,
    };
})();

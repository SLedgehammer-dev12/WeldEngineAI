/* =========================================================================
 * Independent WPS Audit Modülü (static/js/app.js içerisinden çıkarıldı)
 * ========================================================================= */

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
        if (window.showToast) window.showToast("Lütfen önce referans bir PQR seçiniz.", "warning");
        return;
    }
    if (window.setUxAsyncStatus) window.setUxAsyncStatus("Denetim çalıştırılıyor...");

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
        if (window.setUxAsyncStatus) window.setUxAsyncStatus("");
    } catch (e) {
        console.error("Denetim çalıştırma hatası:", e);
        if (window.setUxAsyncStatus) window.setUxAsyncStatus("");
        if (window.showToast) window.showToast("Denetim sırasında bir hata oluştu.", "error");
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
        if (window.showToast) window.showToast("Lütfen önce denetimi çalıştırınız.", "warning");
        return;
    }
    if (window.setUxAsyncStatus) window.setUxAsyncStatus("Denetim PDF'i hazırlanıyor...");
    try {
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
        if (window.showToast) window.showToast("Denetim raporu PDF olarak indirildi.", "success");
    } finally {
        if (window.setUxAsyncStatus) window.setUxAsyncStatus("");
    }
}

async function prefillAuditFromPWPS() {
    const pwpsId = document.getElementById("audit-pwps-select")?.value;
    if (!pwpsId) {
        if (window.showToast) window.showToast("Lütfen tescilli bir pWPS seçiniz.", "warning");
        return;
    }
    try {
        const res = await fetch(`/api/pwps/${pwpsId}`);
        if (!res.ok) {
            if (window.showToast) window.showToast("pWPS kaydı alınamadı.", "error");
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
        if (window.showToast) window.showToast(`pWPS ${w.doc_number} alanları denetim formuna aktarıldı.`, "success");
    } catch (e) {
        if (window.showToast) window.showToast("Ön doldurma hatası: " + e.message, "error");
    }
}

/* =========================================================================
 * Welder (WPQ) & Welding Operator (WOPQ) Qualification Modülü
 * ASME IX (QW-304/QW-305), API 1104 (§6/§12.6), EN ISO 9606-1 / 14732
 * ========================================================================= */

let _wpqRowsCache = [];
let _wpqRoleFilter = "all";

function _wpqRoleBadgeHtml(role) {
    return role === "operator"
        ? '<span class="px-1.5 py-0.5 rounded bg-indigo-950 border border-indigo-700 text-indigo-300 font-mono text-[10px] font-bold">WOPQ</span>'
        : '<span class="px-1.5 py-0.5 rounded bg-sky-950 border border-sky-700 text-sky-300 font-mono text-[10px] font-bold">WPQ</span>';
}

function _wpqContinuityBadgeHtml(cont) {
    const c = cont || {};
    const st = c.status || "UNKNOWN";
    const due = SecurityUtils.escapeHtml(c.next_due_date || "-");
    const days = typeof c.days_remaining === "number" ? c.days_remaining : null;
    if (st === "EXPIRED") {
        return `<span class="px-1.5 py-0.5 rounded bg-rose-950 border border-rose-700 text-rose-300 font-mono text-[10px] font-bold block w-fit">Süresi Dolmuş</span><span class="text-[10px] text-rose-400 font-mono">${due}</span>`;
    }
    if (st === "EXPIRING_SOON") {
        return `<span class="px-1.5 py-0.5 rounded bg-amber-950 border border-amber-700 text-amber-300 font-mono text-[10px] font-bold block w-fit">Yaklaşıyor (${days}g)</span><span class="text-[10px] text-slate-400 font-mono">${due}</span>`;
    }
    if (st === "ACTIVE") {
        return `<span class="px-1.5 py-0.5 rounded bg-emerald-950 border border-emerald-700 text-emerald-300 font-mono text-[10px] font-bold block w-fit">Aktif (${days}g)</span><span class="text-[10px] text-slate-400 font-mono">${due}</span>`;
    }
    return '<span class="text-[10px] text-slate-500 font-mono">Tarih Yok</span>';
}

function renderWpqTable() {
    const tbody = document.getElementById("wpq-tbody");
    if (!tbody) return;
    const filtered = _wpqRowsCache.filter(w => {
        if (_wpqRoleFilter === "all") return true;
        return (w.qualification_role || "welder") === _wpqRoleFilter;
    });
    if (filtered.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" class="px-3 py-4 text-center text-xs text-slate-500">Kayıtlı WPQ / WOPQ yok.</td></tr>';
        return;
    }

    tbody.innerHTML = filtered.map(w => {
        const role = w.qualification_role || "welder";
        const roleBadge_html = _wpqRoleBadgeHtml(role);
        const contBadge_html = _wpqContinuityBadgeHtml(w.continuity);
        const formRef = (w.qualified_summary && w.qualified_summary.form_reference) || (role === "operator" ? "WOPQ" : "WPQ");
        const qPos = (w.qualified_positions || []).map(SecurityUtils.escapeHtml).join(", ");
        const tStr = (w.qualified_thickness_min_mm == null && w.qualified_thickness_max_mm == null)
            ? "Sınırsız (WPS)"
            : `${w.qualified_thickness_min_mm ?? "-"} – ${w.qualified_thickness_max_mm ?? "Sınırsız"} mm`;
        const dStr = (w.qualified_diameter_min_mm == null && w.qualified_diameter_max_mm == null)
            ? (role === "operator" ? "Sınırsız" : "OD: Tümü")
            : `OD: ${w.qualified_diameter_min_mm ?? 0}–${w.qualified_diameter_max_mm ?? "∞"} mm`;
        const rowId = Number(w.id) || 0;
        const welderCode = SecurityUtils.escapeHtml(w.welder_id || "-");
        const welderName = SecurityUtils.escapeHtml(w.welder_name || "");
        const stdText = SecurityUtils.escapeHtml(w.standard || "-");
        const formText = SecurityUtils.escapeHtml(formRef);
        const procText = SecurityUtils.escapeHtml(w.welding_process || "-");
        const posText = SecurityUtils.escapeHtml(w.position || "-");

        return `
            <tr class="border-b border-slate-800/70 text-xs hover:bg-slate-800/40">
                <td class="px-3 py-2">
                    <div class="flex items-center gap-1.5">${roleBadge_html}<span class="font-bold text-slate-200 font-mono">${welderCode}</span></div>
                    <span class="block text-[10px] text-slate-500 mt-0.5">${welderName}</span>
                </td>
                <td class="px-3 py-2">
                    <div class="text-slate-300 font-semibold">${stdText}</div>
                    <div class="text-[10px] text-slate-400 font-mono">${formText}</div>
                </td>
                <td class="px-3 py-2 font-mono text-slate-300">${procText}</td>
                <td class="px-3 py-2">
                    <div class="font-mono text-sky-300 font-bold">${posText}</div>
                    <div class="font-mono text-emerald-300 text-[10px]">${qPos}</div>
                </td>
                <td class="px-3 py-2 font-mono text-slate-300">
                    <div>t: ${tStr}</div>
                    <div class="text-[10px] text-slate-400">${dStr}</div>
                </td>
                <td class="px-3 py-2">${contBadge_html}</td>
                <td class="px-3 py-2 text-right whitespace-nowrap">
                    <div class="inline-flex items-center gap-1">
                        <button type="button" data-wpq-act="continuity" data-wpq-id="${rowId}" title="+6 ay süreklilik onayla" class="px-1.5 py-1 rounded bg-emerald-950 hover:bg-emerald-900 border border-emerald-700 text-[10px] font-bold text-emerald-300">+6 Ay</button>
                        <button type="button" data-wpq-act="check" data-wpq-id="${rowId}" title="Aktif pWPS ile uyumluluğu kontrol et" class="px-1.5 py-1 rounded bg-sky-950 hover:bg-sky-900 border border-sky-700 text-[10px] font-bold text-sky-300">WPS Kontrol</button>
                        <a href="/api/wpq/${rowId}/pdf" target="_blank" rel="noopener noreferrer" class="px-1.5 py-1 rounded bg-slate-800 hover:bg-slate-700 border border-slate-700 text-[10px] font-bold text-amber-300">PDF</a>
                        <button type="button" data-wpq-act="delete" data-wpq-id="${rowId}" title="Kaydı sil" class="px-1.5 py-1 rounded bg-rose-950 hover:bg-rose-900 border border-rose-800 text-[10px] font-bold text-rose-300">Sil</button>
                    </div>
                </td>
            </tr>`;
    }).join("");

    tbody.querySelectorAll("[data-wpq-act]").forEach(btn => {
        btn.addEventListener("click", async () => {
            const act = btn.getAttribute("data-wpq-act");
            const id = parseInt(btn.getAttribute("data-wpq-id") || "0", 10);
            if (!id) return;
            if (act === "continuity") {
                await renewWpqContinuity(id);
            } else if (act === "check") {
                await checkWpqAgainstActivePwps(id);
            } else if (act === "delete") {
                await deleteWpqRecord(id);
            }
        });
    });
}

async function loadWpqList() {
    const tbody = document.getElementById("wpq-tbody");
    if (!tbody) return;
    try {
        const res = await fetch("/api/wpq/list");
        const rows = await res.json();
        _wpqRowsCache = Array.isArray(rows) ? rows : [];
        renderWpqTable();
    } catch (e) {
        tbody.innerHTML = '<tr><td colspan="7" class="px-3 py-4 text-center text-xs text-rose-400">WPQ listesi yüklenemedi.</td></tr>';
    }
}
window.loadWpqList = loadWpqList;

async function renewWpqContinuity(wpqId) {
    const res = await fetch(`/api/wpq/${wpqId}/continuity`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
    });
    if (res.ok) {
        const data = await res.json();
        if (window.showToast) window.showToast(`Süreklilik onaylandı. Yeni son tarih: ${data.expiry_date}`, "success");
        await loadWpqList();
    }
}

async function deleteWpqRecord(wpqId) {
    const res = await fetch(`/api/wpq/${wpqId}`, { method: "DELETE" });
    if (res.ok) {
        if (window.showToast) window.showToast("Kayıt silindi.", "info");
        await loadWpqList();
    }
}

async function checkWpqAgainstActivePwps(wpqId) {
    const banner = document.getElementById("wpq-check-banner");
    const prodForm = document.querySelector('input[name="pwps-product-form"]:checked')?.value || "pipe";
    const pos = document.getElementById("pwps-position")?.value || "5G";
    const proc = document.getElementById("pwps-process")?.value || "SMAW";
    const tVal = prodForm === "plate"
        ? (parseFloat(document.getElementById("pwps-plate-thickness")?.value) || 12.0)
        : (parseFloat(document.getElementById("pwps-thickness")?.value) || 8.18);
    const odVal = prodForm === "pipe" ? (parseFloat(document.getElementById("pwps-od")?.value) || 219.1) : null;

    const res = await fetch("/api/wpq/check", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            wpq_id: wpqId,
            position: pos,
            thickness_mm: tVal,
            od_mm: odVal,
            welding_process: proc,
        }),
    });
    if (!res.ok || !banner) return;
    const chk = await res.json();
    const jobDesc = `${SecurityUtils.escapeHtml(proc)} · ${SecurityUtils.escapeHtml(pos)} · t=${tVal.toFixed(1)}mm${odVal ? ` · OD=${odVal}mm` : ""}`;
    banner.classList.remove("hidden");
    if (chk.is_valid) {
        banner.className = "rounded-lg p-3 text-xs border bg-emerald-950/60 border-emerald-700 text-emerald-200";
        banner.innerHTML = `<strong>UYGUN (QUALIFIED):</strong> Seçili personel aktif pWPS işini (<code>${jobDesc}</code>) kaynatmaya yetkilidir.`;
    } else {
        const reasons_html = (chk.reasons || []).map(r => `<li>${SecurityUtils.escapeHtml(r)}</li>`).join("");
        banner.className = "rounded-lg p-3 text-xs border bg-rose-950/60 border-rose-700 text-rose-200";
        banner.innerHTML = `<strong>UYGUN DEĞİL (${jobDesc}):</strong><ul class="list-disc list-inside mt-1 space-y-0.5">${reasons_html}</ul>`;
    }
}

function setupWpqEvents() {
    const evalBtn = document.getElementById("btn-wpq-eval");
    const saveBtn = document.getElementById("btn-wpq-save");
    const resultBox = document.getElementById("wpq-result");
    const roleRadios = document.querySelectorAll('input[name="wpq-role"]');
    const testDateEl = document.getElementById("wpq-test-date");
    const contDateEl = document.getElementById("wpq-continuity-date");
    const todayStr = new Date().toISOString().slice(0, 10);
    if (testDateEl && !testDateEl.value) testDateEl.value = todayStr;
    if (contDateEl && !contDateEl.value) contDateEl.value = todayStr;

    const getRole = () => document.querySelector('input[name="wpq-role"]:checked')?.value || "welder";

    const syncRoleUi = (role) => {
        const isOp = role === "operator";
        const lWelder = document.getElementById("label-wpq-role-welder");
        const lOp = document.getElementById("label-wpq-role-operator");
        if (lWelder) lWelder.className = isOp
            ? "flex items-center space-x-2 px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-800 cursor-pointer transition-colors"
            : "flex items-center space-x-2 px-2.5 py-1.5 rounded-lg bg-slate-950 border border-sky-500/80 cursor-pointer transition-colors";
        if (lOp) lOp.className = isOp
            ? "flex items-center space-x-2 px-2.5 py-1.5 rounded-lg bg-slate-950 border border-indigo-500/80 cursor-pointer transition-colors"
            : "flex items-center space-x-2 px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-800 cursor-pointer transition-colors";
        document.getElementById("wpq-welder-vars")?.classList.toggle("hidden", isOp);
        document.getElementById("wpq-operator-vars")?.classList.toggle("hidden", !isOp);
        const idInput = document.getElementById("wpq-welder-id");
        if (idInput && (idInput.value === "W-001" || idInput.value === "OP-001")) {
            idInput.value = isOp ? "OP-001" : "W-001";
        }
        const procSel = document.getElementById("wpq-process");
        if (procSel && isOp && procSel.value === "SMAW") procSel.value = "SAW";
    };

    roleRadios.forEach(r => r.addEventListener("change", (e) => syncRoleUi(e.target.value)));
    syncRoleUi(getRole());

    document.querySelectorAll(".wpq-role-filter").forEach(btn => {
        btn.addEventListener("click", () => {
            _wpqRoleFilter = btn.getAttribute("data-wpq-filter") || "all";
            document.querySelectorAll(".wpq-role-filter").forEach(b => {
                const active = b.getAttribute("data-wpq-filter") === _wpqRoleFilter;
                b.className = active
                    ? "wpq-role-filter px-2.5 py-1 rounded text-[11px] font-bold bg-sky-600 text-white"
                    : "wpq-role-filter px-2.5 py-1 rounded text-[11px] font-semibold bg-slate-800 text-slate-300 hover:bg-slate-700";
            });
            renderWpqTable();
        });
    });

    const payload = () => ({
        qualification_role: getRole(),
        standard: document.getElementById("wpq-standard")?.value || "ASME Section IX",
        welding_process: document.getElementById("wpq-process")?.value || "SMAW",
        position: document.getElementById("wpq-position")?.value || "6G",
        progression: document.getElementById("wpq-progression")?.value || "vertical_down",
        coupon_thickness_mm: parseFloat(document.getElementById("wpq-coupon-t")?.value) || 10.0,
        coupon_od_mm: parseFloat(document.getElementById("wpq-coupon-od")?.value) || null,
        product_form: "pipe",
        backing_used: (document.getElementById("wpq-backing")?.value || "true") === "true",
        filler_f_number: document.getElementById("wpq-f-number")?.value || "F-4",
        equipment_type: document.getElementById("wpq-equipment")?.value || null,
        visual_control: document.getElementById("wpq-visual-control")?.value || "direct",
        auto_voltage_control: Boolean(document.getElementById("wpq-avc")?.checked),
        auto_joint_tracking: Boolean(document.getElementById("wpq-tracking")?.checked),
        test_date: testDateEl?.value || todayStr,
        last_continuity_date: contDateEl?.value || testDateEl?.value || todayStr,
    });

    const show = (obj) => {
        if (!resultBox) return;
        resultBox.classList.remove("hidden");
        const posStr = (obj.qualified_positions || []).map(SecurityUtils.escapeHtml).join(", ");
        const formStr = SecurityUtils.escapeHtml(obj.form_reference || "");
        const tText = (obj.qualified_thickness_min_mm == null && obj.qualified_thickness_max_mm == null)
            ? "Sınırsız (WPS sınırları)"
            : `${obj.qualified_thickness_min_mm} – ${obj.qualified_thickness_max_mm ?? "Sınırsız"} mm`;
        const dText = obj.qualified_diameter_min_mm ? `${obj.qualified_diameter_min_mm} mm` : "Tümü / Sınırsız";
        const extra_html = obj.qualification_role === "operator"
            ? `<div>Kontroller: ${SecurityUtils.escapeHtml(obj.operator_controls?.equipment_type || "-")} (${SecurityUtils.escapeHtml(obj.operator_controls?.visual_control || "direct")})</div>`
            : `<div>Altlık: ${SecurityUtils.escapeHtml(obj.qualified_backing || "-")}</div>`;
        const dueText = SecurityUtils.escapeHtml((obj.continuity && obj.continuity.next_due_date) || "-");
        resultBox.innerHTML = `<div class="text-emerald-300 font-bold mb-1">${formStr} — Pozisyonlar: ${posStr}</div>
            <div>Kalınlık: ${tText}</div>
            <div>OD min: ${dText}</div>
            ${extra_html}
            <div>Süreklilik Son Tarihi: ${dueText}</div>
            <div class="text-[10px] text-slate-500 mt-1">${SecurityUtils.escapeHtml(obj.rule_basis || "")}</div>`;
    };

    if (evalBtn) evalBtn.addEventListener("click", async () => {
        const res = await fetch("/api/wpq/evaluate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload()) });
        if (res.ok) show(await res.json());
    });

    if (saveBtn) saveBtn.addEventListener("click", async () => {
        const body = { ...payload(), welder_id: document.getElementById("wpq-welder-id")?.value || "W-001", welder_name: document.getElementById("wpq-welder-name")?.value || "" };
        const res = await fetch("/api/wpq/save", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
        if (res.ok) {
            const data = await res.json();
            show(data.qualified || {});
            await loadWpqList();
        }
    });

    document.querySelector('[data-target="pane-wpq"]')?.addEventListener("click", () => loadWpqList());
}
window.setupWpqEvents = setupWpqEvents;

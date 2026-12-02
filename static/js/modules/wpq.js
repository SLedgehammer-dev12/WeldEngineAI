/* =========================================================================
 * Welder Performance Qualification (WPQ) Modülü
 * ASME Section IX (QW-452) & API 1104 (Section 6) Kaynakçı Yeterlilik Yönetimi
 * ========================================================================= */

async function loadWpqList() {
    const tbody = document.getElementById("wpq-tbody");
    if (!tbody) return;
    try {
        const res = await fetch("/api/wpq/list");
        const rows = await res.json();
        if (!Array.isArray(rows) || rows.length === 0) {
            tbody.innerHTML = `<tr><td colspan="7" class="px-3 py-4 text-center text-xs text-slate-500">Kayıtlı WPQ yok.</td></tr>`;
            return;
        }
        tbody.innerHTML = rows.map(w => `
            <tr class="border-b border-slate-800/70 text-xs hover:bg-slate-800/40">
                <td class="px-3 py-2"><span class="font-bold text-slate-200">${SecurityUtils.escapeHtml(w.welder_id || "-")}</span><span class="block text-[10px] text-slate-500">${SecurityUtils.escapeHtml(w.welder_name || "")}</span></td>
                <td class="px-3 py-2 text-slate-300">${SecurityUtils.escapeHtml(w.standard || "-")}</td>
                <td class="px-3 py-2 font-mono text-slate-300">${SecurityUtils.escapeHtml(w.welding_process || "-")}</td>
                <td class="px-3 py-2 font-mono text-sky-300">${SecurityUtils.escapeHtml(w.position || "-")}</td>
                <td class="px-3 py-2 font-mono text-emerald-300">${(w.qualified_positions || []).map(SecurityUtils.escapeHtml).join(", ")}</td>
                <td class="px-3 py-2 font-mono text-slate-300">${w.qualified_thickness_min_mm ?? "-"} – ${w.qualified_thickness_max_mm ?? "-"}</td>
                <td class="px-3 py-2 font-mono text-slate-300">${w.qualified_diameter_min_mm ?? "Tümü"}</td>
            </tr>
        `).join("");
    } catch (e) {
        tbody.innerHTML = `<tr><td colspan="7" class="px-3 py-4 text-center text-xs text-rose-400">WPQ listesi yüklenemedi.</td></tr>`;
    }
}
window.loadWpqList = loadWpqList;

function setupWpqEvents() {
    const evalBtn = document.getElementById("btn-wpq-eval");
    const saveBtn = document.getElementById("btn-wpq-save");
    const resultBox = document.getElementById("wpq-result");

    const payload = () => ({
        standard: document.getElementById("wpq-standard")?.value || "ASME Section IX",
        welding_process: document.getElementById("wpq-process")?.value || "SMAW",
        position: document.getElementById("wpq-position")?.value || "6G",
        progression: document.getElementById("wpq-progression")?.value || "vertical_down",
        coupon_thickness_mm: parseFloat(document.getElementById("wpq-coupon-t")?.value) || 10.0,
        coupon_od_mm: parseFloat(document.getElementById("wpq-coupon-od")?.value) || null,
        product_form: "pipe",
    });

    const show = (obj) => {
        if (!resultBox) return;
        resultBox.classList.remove("hidden");
        resultBox.innerHTML = `<div class="text-emerald-300 font-bold mb-1">Kalifiye Pozisyonlar: ${(obj.qualified_positions || []).map(SecurityUtils.escapeHtml).join(", ")}</div>
            <div>Kalınlık: ${obj.qualified_thickness_min_mm} – ${obj.qualified_thickness_max_mm} mm</div>
            <div>OD min: ${obj.qualified_diameter_min_mm ? `${obj.qualified_diameter_min_mm} mm` : "Tümü"}</div>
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

    // WPQ sekmesine geçildiğinde listeyi tazele
    document.querySelector('[data-target="pane-wpq"]')?.addEventListener("click", () => loadWpqList());
}
window.setupWpqEvents = setupWpqEvents;

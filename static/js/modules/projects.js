/* =========================================================================
 * Proje Yönetimi & Depolama Modülü (static/js/app.js içerisinden çıkarıldı)
 * ========================================================================= */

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
        if (window.showToast) window.showToast("Proje kodu ve adı zorunludur.", "warning");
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
        if (window.showToast) window.showToast("Proje oluşturulamadı: " + (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail)), "error");
        return;
    }
    closeProjectCreateModal();
    await loadProjects();
    if (window.showToast) window.showToast(`Proje oluşturuldu: ${data.project_code}`, "success");
}

async function openProjectDetail(projectId) {
    const modal = document.getElementById("modal-project-detail");
    if (!modal) return;
    try {
        const res = await fetch(`/api/projects/${projectId}`);
        if (!res.ok) {
            if (window.showToast) window.showToast("Proje detayı alınamadı.", "error");
            return;
        }
        state.projectDetail = await res.json();
        state.projectDetailTab = "overview";
        renderProjectDetail();
        modal.classList.remove("hidden");
        modal.classList.add("flex");
    } catch (e) {
        if (window.showToast) window.showToast("Proje detayı hatası: " + e.message, "error");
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
        if (window.showToast) window.showToast(typeof data.detail === "string" ? data.detail : "Proje silinemedi.", "error");
        return;
    }
    closeProjectDetailModal();
    await loadProjects();
    if (window.showToast) window.showToast("Proje silindi.", "success");
}

async function addProjectMember() {
    const p = state.projectDetail;
    if (!p) return;
    const name = document.getElementById("proj-member-name")?.value?.trim();
    if (!name) {
        if (window.showToast) window.showToast("Üye adı zorunludur.", "warning");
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
        if (window.showToast) window.showToast("Proje üyesi eklendi.", "success");
    } else {
        if (window.showToast) window.showToast("Üye eklenemedi.", "error");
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
        if (window.showToast) window.showToast("Dosya seçiniz.", "warning");
        return;
    }
    if (!title) {
        if (window.showToast) window.showToast("Doküman başlığı zorunludur.", "warning");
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
        if (window.showToast) window.showToast("Doküman yüklenemedi: " + (data.detail || res.status), "error");
        return;
    }
    await refreshProjectDetail();
    await loadProjects();
    if (window.showToast) window.showToast("Doküman yüklendi.", "success");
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
    if (window.showToast) window.showToast(`Tarandı: ${d.scanned || 0} dosya, çöp kutusuna taşındı: ${d.moved_to_trash || 0}`, "info");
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

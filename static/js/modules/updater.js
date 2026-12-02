/**
 * WeldEngineAI Sürüm & Güncelleme Yönetimi Arayüzü
 * Backend: GET /api/system/version, GET /api/system/update-check, POST /api/system/update-download
 */
(function () {
    "use strict";

    let _latestInfo = null;

    function _renderCheckState(data) {
        _latestInfo = data || {};
        const badgeText = document.getElementById("update-badge-text");
        const dot = document.getElementById("update-status-dot");
        const curEl = document.getElementById("update-current-version");
        const latEl = document.getElementById("update-latest-version");
        const banner = document.getElementById("update-status-banner");
        const sigBadge = document.getElementById("update-sig-badge");
        const assetInfo = document.getElementById("update-asset-info");
        const notesEl = document.getElementById("update-release-notes");
        const dlBtn = document.getElementById("btn-update-download");
        const relLink = document.getElementById("link-update-releases");

        const curVer = data.current_version || "1.0.0";
        const latVer = data.latest_version || curVer;
        if (curEl) curEl.textContent = `v${curVer}`;

        if (relLink && data.html_url) {
            relLink.setAttribute("href", data.html_url);
        }
        if (sigBadge) {
            sigBadge.textContent = data.signature_enforced
                ? "SHA-256 + Ed25519 Zorunlu"
                : "SHA-256 (İmza Opsiyonel)";
        }

        if (data.status === "ok" && data.update_available) {
            if (badgeText) badgeText.textContent = `v${curVer} → v${latVer}`;
            if (dot) dot.className = "w-2 h-2 rounded-full bg-emerald-400 animate-pulse";
            if (latEl) latEl.textContent = `v${latVer} (Yeni)`;
            if (banner) {
                banner.textContent = `Yeni sürüm mevcut: v${latVer}`;
                banner.className = "font-semibold text-emerald-300";
            }
            if (dlBtn) dlBtn.classList.toggle("hidden", !data.asset);
        } else if (data.status === "ok") {
            if (badgeText) badgeText.textContent = `v${curVer}`;
            if (dot) dot.className = "w-1.5 h-1.5 rounded-full bg-emerald-500";
            if (latEl) latEl.textContent = `v${latVer} (Güncel)`;
            if (banner) {
                banner.textContent = "Uygulama güncel.";
                banner.className = "font-semibold text-sky-300";
            }
            if (dlBtn) dlBtn.classList.add("hidden");
        } else if (data.status === "no_releases") {
            if (badgeText) badgeText.textContent = `v${curVer}`;
            if (dot) dot.className = "w-1.5 h-1.5 rounded-full bg-slate-500";
            if (latEl) latEl.textContent = `v${curVer}`;
            if (banner) {
                banner.textContent = data.error_message || "Henüz yayınlanmış release yok.";
                banner.className = "font-semibold text-slate-300";
            }
            if (dlBtn) dlBtn.classList.add("hidden");
        } else {
            if (badgeText) badgeText.textContent = `v${curVer}`;
            if (dot) dot.className = "w-1.5 h-1.5 rounded-full bg-amber-400";
            if (latEl) latEl.textContent = "-";
            if (banner) {
                banner.textContent = data.error_message || "Güncelleme sunucusuna ulaşılamadı.";
                banner.className = "font-semibold text-amber-300";
            }
            if (dlBtn) dlBtn.classList.add("hidden");
        }

        if (assetInfo) {
            if (data.asset && data.asset.name) {
                const mb = ((data.asset.size || 0) / (1024 * 1024)).toFixed(1);
                assetInfo.textContent = `Platform Paketi: ${data.asset.name} (${mb} MB) · SHA-256: ${data.checksum_available ? "Mevcut" : "Yok"} · İmza (.sig): ${data.signature_available ? "Mevcut" : "Yok"}`;
                assetInfo.classList.remove("hidden");
            } else {
                assetInfo.classList.add("hidden");
            }
        }
        if (notesEl) {
            notesEl.textContent = (data.release_notes && data.release_notes.trim())
                ? data.release_notes
                : (data.error_message || "Sürüm notu bulunmuyor.");
        }
    }

    async function checkUpdates(silent = false) {
        const banner = document.getElementById("update-status-banner");
        if (!silent && banner) {
            banner.textContent = "GitHub Releases kontrol ediliyor…";
            banner.className = "font-semibold text-slate-300";
        }
        try {
            const res = await fetch("/api/system/update-check");
            if (!res.ok) return;
            const data = await res.json();
            _renderCheckState(data);
        } catch (e) {
            if (!silent && banner) {
                banner.textContent = "Güncelleme kontrolü sırasında bağlantı hatası.";
                banner.className = "font-semibold text-amber-300";
            }
        }
    }

    async function downloadUpdate() {
        const statusBox = document.getElementById("update-download-status");
        const dlBtn = document.getElementById("btn-update-download");
        if (dlBtn) dlBtn.disabled = true;
        if (statusBox) {
            statusBox.className = "p-3 rounded-lg border bg-slate-950 border-sky-700 text-sky-300 text-[11px] font-mono";
            statusBox.textContent = "Paket indiriliyor ve SHA-256 / imza doğrulaması yapılıyor…";
            statusBox.classList.remove("hidden");
        }
        try {
            const res = await fetch("/api/system/update-download", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ expected_version: _latestInfo?.latest_version || null }),
            });
            const data = await res.json();
            if (!res.ok) {
                if (statusBox) {
                    statusBox.className = "p-3 rounded-lg border bg-rose-950/60 border-rose-700 text-rose-200 text-[11px] font-mono";
                    statusBox.textContent = data.detail || "İndirme/doğrulama başarısız.";
                }
            } else if (statusBox) {
                statusBox.className = "p-3 rounded-lg border bg-emerald-950/60 border-emerald-700 text-emerald-200 text-[11px] font-mono";
                statusBox.textContent = `${data.message} Konum: ${data.file_path}`;
            }
        } catch (e) {
            if (statusBox) {
                statusBox.className = "p-3 rounded-lg border bg-rose-950/60 border-rose-700 text-rose-200 text-[11px] font-mono";
                statusBox.textContent = "İndirme isteği başarısız oldu.";
            }
        } finally {
            if (dlBtn) dlBtn.disabled = false;
        }
    }

    function openModal() {
        const modal = document.getElementById("modal-update-manager");
        if (!modal) return;
        modal.classList.remove("hidden");
        if (!_latestInfo) checkUpdates(false);
    }

    function closeModal() {
        document.getElementById("modal-update-manager")?.classList.add("hidden");
    }

    document.addEventListener("DOMContentLoaded", () => {
        const modal = document.getElementById("modal-update-manager");
        document.getElementById("btn-open-update-modal")?.addEventListener("click", openModal);
        document.getElementById("btn-close-update-modal")?.addEventListener("click", closeModal);
        document.getElementById("btn-close-update-modal-bottom")?.addEventListener("click", closeModal);
        document.getElementById("btn-update-check-now")?.addEventListener("click", () => checkUpdates(false));
        document.getElementById("btn-update-download")?.addEventListener("click", downloadUpdate);
        if (modal) {
            modal.addEventListener("click", (e) => { if (e.target === modal) closeModal(); });
            document.addEventListener("keydown", (e) => {
                if (e.key === "Escape" && !modal.classList.contains("hidden")) closeModal();
            });
        }
        // Açılışta hızlı yerel sürüm etiketi + arka planda sessiz kontrol
        fetch("/api/system/version")
            .then(r => r.ok ? r.json() : null)
            .then(v => {
                if (!v) return;
                const b = document.getElementById("update-badge-text");
                const c = document.getElementById("update-current-version");
                if (b) b.textContent = `v${v.version}`;
                if (c) c.textContent = `v${v.version}`;
            })
            .catch(() => {});
        setTimeout(() => checkUpdates(true), 1200);
    });

    window.WeldUpdater = { checkUpdates, downloadUpdate, openModal, closeModal };
})();

/* =========================================================================
 * WeldEngine UX, Accessibility, Non-Blocking Toast & Shortcuts Module
 * ========================================================================= */
(function () {
    "use strict";

    function escapeHtmlSafe(text) {
        if (window.SecurityUtils && typeof window.SecurityUtils.escapeHtml === "function") {
            return window.SecurityUtils.escapeHtml(text);
        }
        return String(text || "")
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;");
    }

    // 1. Non-blocking Industrial Toast System
    function showToast(message, type = "info", durationMs = 4500) {
        const region = document.getElementById("app-toast-region");
        if (!region) {
            console.info(`[Toast:${type}] ${message}`);
            return;
        }
        const tone = ["success", "warning", "error", "info"].includes(type) ? type : "info";
        const toast = document.createElement("div");
        toast.className = `eng-toast eng-toast--${tone}`;
        toast.setAttribute("role", tone === "error" ? "alert" : "status");

        const body = document.createElement("div");
        body.className = "flex-1 whitespace-pre-line";
        body.innerHTML = escapeHtmlSafe(String(message || ""));

        const closeBtn = document.createElement("button");
        closeBtn.type = "button";
        closeBtn.setAttribute("aria-label", "Bildirimi kapat");
        closeBtn.className = "text-slate-400 hover:text-slate-100 text-xs font-bold px-1";
        closeBtn.textContent = "×";
        closeBtn.addEventListener("click", () => toast.remove());

        toast.appendChild(body);
        toast.appendChild(closeBtn);
        region.appendChild(toast);

        const maxVisible = 4;
        while (region.children.length > maxVisible) {
            region.firstElementChild.remove();
        }

        if (durationMs > 0) {
            setTimeout(() => {
                if (toast.parentNode) toast.remove();
            }, durationMs);
        }
    }
    window.showToast = showToast;

    // 2. Async Operation Status Bar Indicator
    function setUxAsyncStatus(text) {
        const el = document.getElementById("ux-async-status");
        if (!el) return;
        if (!text) {
            el.textContent = "";
            el.classList.add("hidden");
        } else {
            el.textContent = text;
            el.classList.remove("hidden");
        }
    }
    window.setUxAsyncStatus = setUxAsyncStatus;

    // 3. Auto-associate <label> -> control id & default button[type="button"]
    function enhanceDomAccessibility() {
        let autoCounter = 0;
        document.querySelectorAll("label:not([for])").forEach(lbl => {
            let ctrl = lbl.querySelector("input, select, textarea");
            if (!ctrl && lbl.parentElement) {
                ctrl = lbl.parentElement.querySelector("input:not([type='hidden']), select, textarea");
            }
            if (ctrl) {
                if (!ctrl.id) {
                    autoCounter += 1;
                    ctrl.id = `ux-field-${autoCounter}`;
                }
                lbl.setAttribute("for", ctrl.id);
            }
        });

        document.querySelectorAll("button:not([type])").forEach(btn => {
            if (!btn.closest("form")) {
                btn.setAttribute("type", "button");
            }
        });
    }

    // 4. Contextual Help Popovers from [data-help]
    let activePopover = null;
    function closeHelpPopover() {
        if (activePopover) {
            activePopover.remove();
            activePopover = null;
        }
    }

    function setupHelpTooltips() {
        document.querySelectorAll("[data-help]").forEach(el => {
            if (el.dataset.helpBound === "1") return;
            el.dataset.helpBound = "1";
            const helpText = el.getAttribute("data-help") || "";
            if (!helpText) return;

            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "help-tip-btn";
            btn.textContent = "?";
            btn.setAttribute("aria-label", "Alan açıklaması");
            btn.addEventListener("click", (e) => {
                e.preventDefault();
                e.stopPropagation();
                if (activePopover && activePopover._owner === btn) {
                    closeHelpPopover();
                    return;
                }
                closeHelpPopover();
                const pop = document.createElement("div");
                pop.className = "help-popover";
                pop.setAttribute("role", "tooltip");
                pop.textContent = helpText;
                pop._owner = btn;
                document.body.appendChild(pop);
                const rect = btn.getBoundingClientRect();
                const top = Math.min(window.innerHeight - pop.offsetHeight - 12, rect.bottom + 6);
                const left = Math.min(window.innerWidth - pop.offsetWidth - 12, Math.max(12, rect.left - 24));
                pop.style.top = `${Math.max(12, top)}px`;
                pop.style.left = `${left}px`;
                activePopover = pop;
            });
            el.appendChild(btn);
        });

        document.addEventListener("click", (e) => {
            if (activePopover && !activePopover.contains(e.target)) {
                closeHelpPopover();
            }
        });
    }

    // 5. Inline Numeric Validation Highlight
    function setupNumericValidation() {
        const numericIds = [
            "pwps-od", "pwps-thickness", "pwps-plate-thickness",
            "pwps-bevel-angle", "pwps-root-gap", "pwps-root-face",
            "pqr-od", "pqr-thickness", "wpq-coupon-t", "wpq-coupon-od"
        ];
        numericIds.forEach(id => {
            const inp = document.getElementById(id);
            if (!inp) return;
            inp.addEventListener("input", () => {
                const raw = (inp.value || "").replace(",", ".").trim();
                if (!raw) {
                    inp.classList.remove("eng-input-invalid");
                    return;
                }
                const val = parseFloat(raw);
                const allowZero = (id === "pwps-root-gap" || id === "pwps-root-face" || id === "pwps-bevel-angle");
                const invalid = Number.isNaN(val) || (allowZero ? val < 0 : val <= 0);
                inp.classList.toggle("eng-input-invalid", invalid);
                if (invalid) {
                    inp.setAttribute("aria-invalid", "true");
                } else {
                    inp.removeAttribute("aria-invalid");
                }
            });
        });
    }

    // 6. Workflow Stepper & Context Sync
    function updateWorkflowBar(activeTarget) {
        const stepMap = {
            "pane-pwps": "wf-step-1",
            "pane-pqr": "wf-step-2",
            "pane-audit": "wf-step-3",
            "pane-archive": "wf-step-4",
            "pane-projects": "wf-step-4",
            "pane-wpq": "wf-step-4",
        };
        const activeId = stepMap[activeTarget] || "wf-step-1";
        ["wf-step-1", "wf-step-2", "wf-step-3", "wf-step-4"].forEach(id => {
            const el = document.getElementById(id);
            if (!el) return;
            const on = id === activeId;
            el.classList.toggle("text-sky-400", on);
            el.classList.toggle("font-semibold", on);
        });
    }
    window.updateWorkflowBar = updateWorkflowBar;

    function syncWorkflowContextSummary() {
        const ctxEl = document.getElementById("wf-active-context");
        if (!ctxEl) return;
        const std = document.getElementById("pwps-standard")?.value || "API 1104";
        const form = document.querySelector('input[name="pwps-product-form"]:checked')?.value === "plate" ? "Plaka" : "Boru";
        const pos = document.getElementById("pwps-position")?.value || "5G";
        const proc = document.getElementById("pwps-process")?.value || "SMAW";
        ctxEl.textContent = `${std} · ${form} · ${pos} · ${proc}`;
    }

    // 7. Help Modal & Keyboard Shortcuts (Alt+1..6, ?, Escape)
    function setupShortcutsAndHelp() {
        const modal = document.getElementById("modal-shortcuts-help");
        const openBtn = document.getElementById("btn-open-help-modal");
        const closeBtn = document.getElementById("btn-close-help-modal");
        const closeBtnBottom = document.getElementById("btn-close-help-modal-bottom");

        const openHelp = () => {
            if (modal) modal.classList.remove("hidden");
        };
        const closeHelp = () => {
            if (modal) modal.classList.add("hidden");
        };

        if (openBtn) openBtn.addEventListener("click", openHelp);
        if (closeBtn) closeBtn.addEventListener("click", closeHelp);
        if (closeBtnBottom) closeBtnBottom.addEventListener("click", closeHelp);
        if (modal) {
            modal.addEventListener("click", (e) => {
                if (e.target === modal) closeHelp();
            });
        }

        const tabOrder = [
            "tab-pane-pwps", "tab-pane-pqr", "tab-pane-audit",
            "tab-pane-projects", "tab-pane-archive", "tab-pane-wpq"
        ];
        document.querySelectorAll(".nav-tab").forEach(btn => {
            btn.addEventListener("click", () => {
                const target = btn.getAttribute("data-target");
                if (target) updateWorkflowBar(target);
            });
        });

        ["pwps-standard", "pwps-position", "pwps-process"].forEach(id => {
            const el = document.getElementById(id);
            if (el) el.addEventListener("change", syncWorkflowContextSummary);
        });
        document.querySelectorAll('input[name="pwps-product-form"]').forEach(r => {
            r.addEventListener("change", syncWorkflowContextSummary);
        });
        syncWorkflowContextSummary();

        document.addEventListener("keydown", (e) => {
            const tag = (document.activeElement && document.activeElement.tagName || "").toUpperCase();
            const isTyping = ["INPUT", "SELECT", "TEXTAREA"].includes(tag);

            if (e.key === "Escape") {
                closeHelpPopover();
                if (modal && !modal.classList.contains("hidden")) {
                    closeHelp();
                }
                return;
            }
            if (!isTyping && e.key === "?") {
                e.preventDefault();
                if (modal && modal.classList.contains("hidden")) openHelp();
                else closeHelp();
                return;
            }
            if (e.altKey && ["1", "2", "3", "4", "5", "6"].includes(e.key)) {
                const tabId = tabOrder[parseInt(e.key, 10) - 1];
                const tabBtn = tabId ? document.getElementById(tabId) : null;
                if (tabBtn) {
                    e.preventDefault();
                    tabBtn.click();
                    tabBtn.focus();
                }
            }
        });
    }

    document.addEventListener("DOMContentLoaded", () => {
        enhanceDomAccessibility();
        setupHelpTooltips();
        setupNumericValidation();
        setupShortcutsAndHelp();
        if (window.lucide && typeof window.lucide.createIcons === "function") {
            window.lucide.createIcons();
        }
    });
})();

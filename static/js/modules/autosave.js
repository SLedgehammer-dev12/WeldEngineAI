/* =========================================================================
 * pWPS Taslak Otomatik Kaydetme (localStorage) + Klavye Kısayolları
 * Bağımsız modül: yalnızca "pwps-*" form alanlarını ve localStorage'ı yönetir;
 * uygulamanın kendi state'ine dokunmaz, bu yüzden çakışma yaratmaz.
 *   Ctrl/Cmd + S : Taslağı hemen kaydet
 * ========================================================================= */
(function initPWPSAutoSave() {
    const STORAGE_KEY = 'weldengine.pwps.draft.v1';
    const MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000;
    const FIELD_SELECTOR = 'input[id^="pwps-"], select[id^="pwps-"], textarea[id^="pwps-"]';
    const GROUP_SELECTOR = 'input[type="radio"][name^="pwps-"], input[type="checkbox"][name^="pwps-"]';
    const CHECKED = '__CHECKED__';
    const UNCHECKED = '__UNCHECKED__';
    let saveTimer = null;

    function collect() {
        const fields = {};
        document.querySelectorAll(FIELD_SELECTOR).forEach(el => {
            if (el.type === 'radio') return;
            if (el.type === 'checkbox') { fields[el.id] = el.checked ? CHECKED : UNCHECKED; return; }
            fields[el.id] = el.value;
        });
        const groups = {};
        document.querySelectorAll(GROUP_SELECTOR).forEach(el => {
            if (el.type === 'radio') { if (el.checked) groups[el.name] = el.value; }
            else { groups[el.name] = el.checked ? CHECKED : UNCHECKED; }
        });
        return { fields: fields, groups: groups };
    }

    function save() {
        try {
            localStorage.setItem(STORAGE_KEY, JSON.stringify({ ts: Date.now(), data: collect() }));
            showIndicator('✓ Otomatik kaydedildi');
        } catch (e) { /* localStorage kapalı olabilir */ }
    }

    function scheduleSave() {
        clearTimeout(saveTimer);
        saveTimer = setTimeout(save, 800);
    }

    function restore() {
        let parsed;
        try {
            const raw = localStorage.getItem(STORAGE_KEY);
            if (!raw) return false;
            parsed = JSON.parse(raw);
        } catch (e) { return false; }
        if (!parsed || !parsed.data || (Date.now() - (parsed.ts || 0)) > MAX_AGE_MS) {
            try { localStorage.removeItem(STORAGE_KEY); } catch (e) { /* noop */ }
            return false;
        }
        const d = parsed.data;
        Object.entries(d.fields || {}).forEach(([id, val]) => {
            const el = document.getElementById(id);
            if (!el) return;
            if (val === CHECKED) el.checked = true;
            else if (val === UNCHECKED) el.checked = false;
            else el.value = val;
        });
        Object.entries(d.groups || {}).forEach(([name, val]) => {
            document.getElementsByName(name).forEach(el => {
                if (el.type === 'radio') el.checked = (el.value === val);
                else if (val === CHECKED) el.checked = true;
                else if (val === UNCHECKED) el.checked = false;
            });
        });
        showIndicator('✓ Taslak yüklendi');
        return true;
    }

    function showIndicator(text) {
        const el = document.getElementById('pwps-autosave-indicator');
        if (!el) return;
        el.textContent = text;
        el.classList.remove('hidden');
        clearTimeout(el._hideTimer);
        el._hideTimer = setTimeout(() => el.classList.add('hidden'), 2500);
    }

    function bind() {
        document.addEventListener('input', (e) => {
            const t = e.target;
            if (t && t.id && t.id.indexOf('pwps-') === 0) scheduleSave();
        }, true);
        document.addEventListener('change', (e) => {
            const t = e.target;
            if (t && ((t.id && t.id.indexOf('pwps-') === 0) || (t.name && t.name.indexOf('pwps-') === 0))) scheduleSave();
        }, true);
        document.addEventListener('keydown', (e) => {
            if ((e.ctrlKey || e.metaKey) && !e.shiftKey && (e.key === 's' || e.key === 'S')) {
                e.preventDefault();
                save();
            }
        });
    }

    // Katalog dropdown'ları dolduktan sonra taslağı geri yükle (yanlış eşleşmeyi önler).
    function afterAppReady(cb, tries) {
        const bm = document.getElementById('pwps-base-metal-1');
        const ready = bm && bm.options && bm.options.length > 1;
        if (ready || (tries || 0) <= 0) return cb();
        setTimeout(() => afterAppReady(cb, (tries || 40) - 1), 150);
    }

    bind();
    afterAppReady(() => {
        if (restore() && typeof window.triggerPWPSCalculation === 'function') {
            window.triggerPWPSCalculation();
        }
    }, 40);
})();

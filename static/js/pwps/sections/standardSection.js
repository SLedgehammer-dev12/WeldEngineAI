/**
 * PWPS Module: Standard & Weld Type Section
 * Handles: Standard selector, Application Method, Manufacturing Type, Category
 * Responsible for syncing dependent dropdowns and badges
 */

import { EventBus, PWPS_EVENTS } from '../events.js';
import { state } from '../state.js';
import { escapeHtml } from '../../utils/security.js';

export class StandardSection {
    constructor() {
        this.elements = {};
        this.unsubscribers = [];
    }

    /**
     * Safe innerHTML wrapper using SecurityUtils
     */
    _html(element, content) {
        if (typeof window !== 'undefined' && window.SecurityUtils) {
            window.SecurityUtils.safeInnerHTML(element, content);
        } else {
            element.innerHTML = content;
        }
    }

    init() {
        this._cacheElements();
        this._bindEvents();
        this._subscribeToState();
        this._syncInitial();
    }

    _cacheElements() {
        this.elements = {
            stdSelect: document.getElementById('pwps-standard'),
            appSelect: document.getElementById('pwps-application-method'),
            mfgSelect: document.getElementById('pwps-manufacturing-type'),
            catSelect: document.getElementById('pwps-category'),
            lockBadge: document.getElementById('pwps-cat-lock-badge'),
            mfgBadge: document.getElementById('pwps-mfg-badge'),
            repairGroup: document.getElementById('pwps-repair-group'),
            repairMethodBadge: document.getElementById('pwps-repair-method-badge'),
            fittingGroup: document.getElementById('pwps-hot-tap-fitting-group'),
            labelPipe: document.getElementById('label-prod-pipe'),
            labelPlate: document.getElementById('label-prod-plate'),
            plateRadio: document.querySelector('input[name="pwps-product-form"][value="plate"]'),
            pipeRadio: document.querySelector('input[name="pwps-product-form"][value="pipe"]')
        };
    }

    _bindEvents() {
        if (this.elements.stdSelect) {
            this.elements.stdSelect.addEventListener('change', () => this._onStandardChange());
        }
        if (this.elements.appSelect) {
            this.elements.appSelect.addEventListener('change', () => this._onApplicationMethodChange());
        }
        if (this.elements.mfgSelect) {
            this.elements.mfgSelect.addEventListener('change', (e) => this._onManufacturingTypeChange(e.target.value));
        }
        if (this.elements.catSelect) {
            this.elements.catSelect.addEventListener('change', () => this._onCategoryChange());
        }
    }

    _subscribeToState() {
        this.unsubscribers.push(
            state.subscribe((key) => {
                if (['standard', 'productForm', 'applicationMethod', 'manufacturingType', 'category'].includes(key)) {
                    this._syncUI();
                }
            })
        );
    }

    _syncInitial() {
        this._syncDropdowns();
        this._syncBadges();
    }

    _onStandardChange() {
        const std = this.elements.stdSelect?.value || 'API 1104';
        const form = document.querySelector('input[name="pwps-product-form"]:checked')?.value || 'pipe';
        
        if (form === 'plate' && std.startsWith('API')) {
            alert('API 1104 kapsamı boru ve boru hattı bileşenleridir (§1.1). Plaka kaynakları için ASME Section IX zorunludur.');
            this.elements.stdSelect.value = 'ASME Section IX';
            state.set('standard', 'ASME Section IX');
            return;
        }
        
        state.set('standard', std);
        this._syncDropdowns();
        EventBus.emit(PWPS_EVENTS.HEAT_INPUT_BADGE_UPDATE, { standard: std, category: state.get('category') });
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'standard' });
    }

    _onApplicationMethodChange() {
        state.set('applicationMethod', this.elements.appSelect?.value || 'manual');
        this._syncDropdowns();
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'applicationMethod' });
    }

    _onManufacturingTypeChange(value) {
        state.set('manufacturingType', value);
        this._syncDropdowns();
        this._syncBadges();
        EventBus.emit(PWPS_EVENTS.SYNC_3D, { manufacturingType: value });
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'manufacturingType' });
    }

    _onCategoryChange() {
        state.set('category', this.elements.catSelect?.value || 'Category I');
        EventBus.emit(PWPS_EVENTS.HEAT_INPUT_BADGE_UPDATE, { standard: state.get('standard'), category: state.get('category') });
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'category' });
    }

    _syncDropdowns() {
        const std = state.get('standard');
        const isAPI = std.startsWith('API');
        const isMechanized = ['mechanized', 'automatic'].includes(state.get('applicationMethod'));
        const form = state.get('productForm');
        const currentMfg = state.get('manufacturingType');
        const currentCat = state.get('category');

        if (isAPI) {
            this._syncAPIDropdowns(isMechanized, form, currentMfg, currentCat);
        } else {
            this._syncASMEDropdowns(form, currentMfg, currentCat);
        }
    }

    _syncAPIDropdowns(isMechanized, form, currentMfg, currentCat) {
        // Manufacturing type options
        if (this.elements.mfgSelect) {
            if (isMechanized) {
                this._html(this.elements.mfgSelect, `
                    <option value="girth_weld">Boru Hattı Çevresel Alın Kaynağı (Mekanize Hat Kaynağı - Sec. 12)</option>
                    <option value="repair_weld">Tamir Kaynağı (Repair Weld - API 1104 Sec. 10 / Table 20)</option>
                `);
                this.elements.mfgSelect.value = (currentMfg === 'repair_weld') ? 'repair_weld' : 'girth_weld';
            } else {
                this._html(this.elements.mfgSelect, `
                    <option value="girth_weld">Boru Hattı Çevresel Alın Kaynağı (Mainline Girth Weld - Sec. 5)</option>
                    <option value="hot_tap">Canlı Hat / Hot-Tap Kaynağı (In-Service / Hot-Tap - Annex B)</option>
                    <option value="repair_weld">Tamir Kaynağı (Repair Weld - API 1104 Sec. 10)</option>
                `);
                let targetMfg = (currentMfg === 'hot_tap') ? 'hot_tap' : (currentMfg === 'repair_weld' ? 'repair_weld' : 'girth_weld');
                this.elements.mfgSelect.value = targetMfg;
                state.set('manufacturingType', targetMfg);
            }
        }

        // Disable plate for API
        if (this.elements.labelPlate) {
            this.elements.labelPlate.classList.add('opacity-40', 'cursor-not-allowed', 'pointer-events-none');
            this.elements.labelPlate.title = 'API 1104 yalnızca boru hatları içindir (Plaka için ASME seçiniz).';
        }
        if (this.elements.plateRadio && this.elements.plateRadio.checked) {
            if (this.elements.pipeRadio) {
                this.elements.pipeRadio.checked = true;
                this.elements.pipeRadio.dispatchEvent(new Event('change'));
            }
        }

        // Category options
        if (this.elements.catSelect) {
            if (isMechanized) {
                this._html(this.elements.catSelect, `
                    <option value="Section 12 (Mechanized)">Section 12: Mekanize Kaynak (Tablo 20 Sınırları)</option>
                    <option value="Annex A">Annex A: Mühendislik Kritik Değerlendirmesi (ECA / Alternatif Kabul Kriteri)</option>
                `);
                this.elements.catSelect.disabled = false;
                this.elements.catSelect.value = (currentCat === 'Annex A') ? 'Annex A' : 'Section 12 (Mechanized)';
            } else {
                this._html(this.elements.catSelect, `
                    <option value="Category I">Category I: Standart Boru Hattı (Çentik darbe / sertlik şartı yok)</option>
                    <option value="Category II">Category II: Tokluk / Sertlik Şartı Olan (Annex A/B dışı, HI ±%20)</option>
                    <option value="Annex A">Annex A: Mühendislik Kritik Değerlendirmesi (ECA / Alternatif Kabul Kriteri)</option>
                    <option value="Annex B">Annex B: Canlı Hat Kaynağı (In-Service / Hot-Tap)</option>
                `);
                let targetCat = (currentCat === 'Section 12 (Mechanized)') ? 'Category I' : (currentCat || 'Category I');
                this.elements.catSelect.value = targetCat;
            }
        }

        // Hot-tap specific
        const targetMfg = this.elements.mfgSelect?.value || 'girth_weld';
        if (targetMfg === 'hot_tap') {
            if (this.elements.catSelect) {
                this.elements.catSelect.value = 'Annex B';
                this.elements.catSelect.disabled = true;
                state.set('category', 'Annex B');
            }
            if (this.elements.lockBadge) this.elements.lockBadge.classList.remove('hidden');
            if (this.elements.fittingGroup) this.elements.fittingGroup.classList.remove('hidden');
        } else {
            if (this.elements.catSelect && !isMechanized) {
                this.elements.catSelect.disabled = false;
                let targetCat = (currentCat === 'Annex B') ? 'Category I' : (currentCat || 'Category I');
                this.elements.catSelect.value = targetCat;
                state.set('category', targetCat);
            }
            if (this.elements.lockBadge) this.elements.lockBadge.classList.add('hidden');
            if (this.elements.fittingGroup) this.elements.fittingGroup.classList.add('hidden');
        }

        // Repair weld group
        if (this.elements.repairGroup) {
            this.elements.repairGroup.classList.toggle('hidden', targetMfg !== 'repair_weld');
        }
    }

    _syncASMEDropdowns(form, currentMfg, currentCat) {
        if (this.elements.mfgSelect) {
            this._html(this.elements.mfgSelect, `
                <option value="girth_weld">Boru Çevresel Kaynağı (Pipe Circumferential Butt Weld - ASME Sec IX)</option>
                <option value="plate_butt">Plaka / Basınçlı Kap Alın Kaynağı (Plate Butt Weld - ASME Sec IX)</option>
                <option value="repair_weld">Tamir Kaynağı (Repair Weld - ASME Sec IX / Referans Kod)</option>
            `);
            let targetMfg = (currentMfg === 'plate_butt') ? 'plate_butt' : (currentMfg === 'repair_weld' ? 'repair_weld' : 'girth_weld');
            this.elements.mfgSelect.value = targetMfg;
            state.set('manufacturingType', targetMfg);
        }

        // Enable plate for ASME
        if (this.elements.labelPlate) {
            this.elements.labelPlate.classList.remove('opacity-40', 'cursor-not-allowed', 'pointer-events-none');
            this.elements.labelPlate.title = '';
        }

        // Category options for ASME
        if (this.elements.catSelect) {
            this._html(this.elements.catSelect, `
                <option value="Category I">Standart İmalat (Tokluk Şartı Yok - QW-451.1)</option>
                <option value="Category II">Tokluk / Çentik Darbe Şartı Var (QW-403.5 / UCS-66)</option>
            `);
            this.elements.catSelect.disabled = false;
            let targetCat = (currentCat === 'Annex B' || currentCat === 'Annex A') ? 'Category I' : (currentCat || 'Category I');
            this.elements.catSelect.value = targetCat;
            state.set('category', targetCat);
        }

        if (this.elements.lockBadge) this.elements.lockBadge.classList.add('hidden');
        if (this.elements.fittingGroup) this.elements.fittingGroup.classList.add('hidden');

        // Sync product form with manufacturing type
        const targetMfg = this.elements.mfgSelect?.value || 'girth_weld';
        if (targetMfg === 'plate_butt' && this.elements.plateRadio && !this.elements.plateRadio.checked) {
            this.elements.plateRadio.checked = true;
            this.elements.plateRadio.dispatchEvent(new Event('change'));
        } else if (targetMfg === 'girth_weld' && this.elements.pipeRadio && !this.elements.pipeRadio.checked) {
            this.elements.pipeRadio.checked = true;
            this.elements.pipeRadio.dispatchEvent(new Event('change'));
        }
    }

    _syncBadges() {
        const std = state.get('standard');
        const isAPI = std.startsWith('API');
        const isMechanized = ['mechanized', 'automatic'].includes(state.get('applicationMethod'));
        const targetMfg = state.get('manufacturingType');

        if (this.elements.mfgBadge) {
            if (isAPI) {
                this.elements.mfgBadge.innerText = isMechanized ? 'API 1104 Sec. 12' : (targetMfg === 'hot_tap' ? 'API 1104 Annex B' : 'API 1104 Sec. 5');
                this.elements.mfgBadge.className = isMechanized
                    ? 'text-[9px] px-1.5 py-0.5 rounded bg-purple-950 text-purple-300 font-mono border border-purple-800'
                    : (targetMfg === 'hot_tap'
                        ? 'text-[9px] px-1.5 py-0.5 rounded bg-amber-950 text-amber-300 font-mono border border-amber-800'
                        : 'text-[9px] px-1.5 py-0.5 rounded bg-sky-950 text-sky-300 font-mono border border-sky-800');
            } else {
                this.elements.mfgBadge.innerText = 'ASME Section IX';
                this.elements.mfgBadge.className = 'text-[9px] px-1.5 py-0.5 rounded bg-indigo-950 text-indigo-300 font-mono border border-indigo-800';
            }
        }

        if (targetMfg === 'repair_weld' && this.elements.repairMethodBadge) {
            const am = state.get('applicationMethod');
            const mech = ['mechanized', 'automatic'].includes(am);
            this.elements.repairMethodBadge.innerText = mech ? 'Tablo 9 + Tablo 20 (Mekanize)' : 'Tablo 9/10/11 (Manuel)';
        }
    }

    _syncUI() {
        this._syncDropdowns();
        this._syncBadges();
    }

    destroy() {
        this.unsubscribers.forEach(unsub => unsub());
        this.unsubscribers = [];
    }
}
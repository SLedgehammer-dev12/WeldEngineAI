/**
 * PWPS Form - Main Orchestrator
 * Initializes and coordinates all PWPS form modules
 */

import { EventBus } from './events.js';
import { state } from './state.js';
import { escapeHtml } from './utils/security.js';
import { StandardSection } from './sections/standardSection.js';
import { ProductFormSection } from './sections/productFormSection.js';
import { PipeSection } from './sections/pipeSection.js';
import { HotTapSection } from './sections/hotTapSection.js';
import { PositionSection } from './sections/positionSection.js';
import { ConsumableSection } from './sections/consumableSection.js';
import { BevelThermalSection } from './sections/bevelThermalSection.js';
import { CalculationSection } from './sections/calculationSection.js';
import { UIRendererSection } from './sections/uiRendererSection.js';

class PWPSForm {
    constructor() {
        this.modules = {};
        this.initialized = false;
        this.autoSaveEnabled = true;
        this.autoSaveKey = 'pwps_form_draft';
        this.autoSaveInterval = 5000; // 5 seconds
        this.autoSaveTimer = null;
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

    /**
     * Save form state to localStorage
     */
    saveDraft() {
        if (!this.autoSaveEnabled) return;
        try {
            const payload = state.toAPIPayload();
            localStorage.setItem(this.autoSaveKey, JSON.stringify({
                payload,
                timestamp: Date.now(),
                version: '1.0'
            }));
            this._showAutoSaveIndicator('saved');
        } catch (e) {
            console.warn('Auto-save failed:', e);
        }
    }

    /**
     * Load form state from localStorage
     */
    loadDraft() {
        try {
            const saved = localStorage.getItem(this.autoSaveKey);
            if (!saved) return false;
            
            const draft = JSON.parse(saved);
            if (!draft.payload) return false;
            
            // Check if draft is recent (within 7 days)
            if (Date.now() - draft.timestamp > 7 * 24 * 60 * 60 * 1000) {
                this.clearDraft();
                return false;
            }
            
            // Restore state
            Object.keys(draft.payload).forEach(key => {
                if (state.get(key) !== undefined) {
                    state.set(key, draft.payload[key]);
                }
            });
            
            this._showAutoSaveIndicator('loaded');
            return true;
        } catch (e) {
            console.warn('Draft load failed:', e);
            return false;
        }
    }

    /**
     * Clear saved draft
     */
    clearDraft() {
        localStorage.removeItem(this.autoSaveKey);
    }

    /**
     * Show auto-save indicator
     */
    _showAutoSaveIndicator(status) {
        const indicator = document.getElementById('pwps-autosave-indicator');
        if (!indicator) return;
        
        if (status === 'saved') {
            indicator.textContent = '✓ Otomatik kaydedildi';
            indicator.className = 'text-xs text-emerald-400';
        } else if (status === 'loading') {
            indicator.textContent = '⟳ Yükleniyor...';
            indicator.className = 'text-xs text-sky-400';
        } else if (status === 'loaded') {
            indicator.textContent = '✓ Taslak yüklendi';
            indicator.className = 'text-xs text-emerald-400';
        }
        
        indicator.classList.remove('hidden');
        setTimeout(() => {
            indicator.classList.add('hidden');
        }, 3000);
    }

    /**
     * Start auto-save interval
     */
    startAutoSave() {
        if (this.autoSaveTimer) return;
        this.autoSaveTimer = setInterval(() => this.saveDraft(), this.autoSaveInterval);
    }

    /**
     * Stop auto-save interval
     */
    stopAutoSave() {
        if (this.autoSaveTimer) {
            clearInterval(this.autoSaveTimer);
            this.autoSaveTimer = null;
        }
    }

    /**
     * Setup keyboard shortcuts
     */
    setupKeyboardShortcuts() {
        document.addEventListener('keydown', (e) => {
            // Ctrl/Cmd + S: Save draft
            if ((e.ctrlKey || e.metaKey) && e.key === 's') {
                e.preventDefault();
                this.saveDraft();
                this._showAutoSaveIndicator('saved');
            }
            
            // Ctrl/Cmd + Shift + S: Force calculation
            if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key === 's') {
                e.preventDefault();
                EventBus.emit('pwps:trigger_calculation', { source: 'keyboard' });
            }
            
            // Ctrl/Cmd + L: Load draft
            if ((e.ctrlKey || e.metaKey) && e.key === 'l') {
                e.preventDefault();
                this.loadDraft();
            }
            
            // Ctrl/Cmd + D: Clear draft
            if ((e.ctrlKey || e.metaKey) && e.key === 'd') {
                e.preventDefault();
                this.clearDraft();
                this._showAutoSaveIndicator('saved');
            }
            
            // Escape: Clear selection
            if (e.key === 'Escape') {
                const active = document.activeElement;
                if (active && (active.tagName === 'INPUT' || active.tagName === 'SELECT' || active.tagName === 'TEXTAREA')) {
                    active.blur();
                }
            }
        });
    }

    init() {
        if (this.initialized) {
            console.warn('PWPSForm already initialized');
            return;
        }

        console.log('[PWPSForm] Initializing modules...');

        // Load saved draft before initializing modules
        this.loadDraft();

        // Initialize all modules in dependency order
        this.modules.standard = new StandardSection();
        this.modules.productForm = new ProductFormSection();
        this.modules.pipe = new PipeSection();
        this.modules.hotTap = new HotTapSection();
        this.modules.position = new PositionSection();
        this.modules.consumable = new ConsumableSection();
        this.modules.bevelThermal = new BevelThermalSection();
        this.modules.calculation = new CalculationSection();
        this.modules.uiRenderer = new UIRendererSection();

        // Initialize modules
        Object.values(this.modules).forEach(module => {
            if (module.init) module.init();
        });

        // Initialize global functions that are referenced by HTML
        this._initGlobalFunctions();

        // Setup auto-save and keyboard shortcuts
        this.startAutoSave();
        this.setupKeyboardShortcuts();

        // Initial calculation
        setTimeout(() => {
            EventBus.emit('pwps:trigger_calculation', { source: 'initial' });
        }, 500);

        this.initialized = true;
        console.log('[PWPSForm] All modules initialized');

        // Emit form ready event
        EventBus.emit('pwps:form_ready');
    }

    _initGlobalFunctions() {
        // Expose functions that are called from inline HTML onclick handlers
        window.PWPSForm = this;
        window.state = state;
        
        // Calculation trigger
        window.triggerPWPSCalculation = () => {
            EventBus.emit('pwps:trigger_calculation', { source: 'global' });
        };

        // First glance 3D sync
        window.updateFirstGlance3DSync = () => {
            const payload = state.toAPIPayload();
            EventBus.emit('pwps:sync_3d', { type: 'firstGlance', ...payload });
        };

        // Heat input badge
        window.updateHeatInputToleranceBadge = (std, cat) => {
            const badge = document.getElementById('pwps-hi-badge');
            if (!badge) return;
            
            const isAPI = std?.startsWith('API');
            const isMech = ['mechanized', 'automatic'].includes(state.get('applicationMethod'));
            const isCat2 = cat === 'Category II';
            const isAnnexA = cat === 'Annex A';
            const isAnnexB = cat === 'Annex B';
            
            let text = '';
            let cls = '';
            
            if (isAPI && isAnnexB) {
                text = 'Annex B: Belirtilen Aralık (Essential Variable)';
                cls = 'bg-amber-950 text-amber-300 border-amber-800';
            } else if (isAPI && isAnnexA) {
                text = 'Annex A: ±%10 (Essential Variable)';
                cls = 'bg-amber-950 text-amber-300 border-amber-800';
            } else if (isAPI && (isMech || isCat2)) {
                text = `API 1104: ±%20 (Essential Variable)`;
                cls = 'bg-rose-950 text-rose-300 border-rose-800';
            } else if (isAPI) {
                text = 'API 1104 §5.3.2.6: ±%20 (İzleme)';
                cls = 'bg-sky-950 text-sky-300 border-sky-800';
            } else {
                text = 'ASME QW-409.1: Artış Yasak (Tokluk Şartında) / İzleme';
                cls = 'bg-indigo-950 text-indigo-300 border-indigo-800';
            }
            
            badge.textContent = text;
            badge.className = `text-[9px] font-mono px-1.5 py-0.5 rounded ${cls} border`;
        };

        // Strategy badge & temper visibility
        window.updateStrategyBadgeAndTemperVisibility = () => {
            const stratSel = document.getElementById('pwps-consumable-strategy');
            const badge = document.getElementById('pwps-strategy-badge');
            if (!stratSel || !badge) return;
            
            const opt = stratSel.options[stratSel.selectedIndex];
            if (opt) {
                badge.textContent = opt.textContent || 'Otomatik';
                badge.className = `text-[9px] font-mono px-1.5 py-0.5 rounded border ${opt.dataset.badgeClass || 'bg-sky-950 text-sky-300 border-sky-800'}`;
            }
        };

        // Position options update
        window.updatePositionOptions = () => {
            const form = document.querySelector('input[name="pwps-product-form"]:checked')?.value || 'pipe';
            const std = document.getElementById('pwps-standard')?.value || 'API 1104';
            const posSelect = document.getElementById('pwps-position');
            const currentPos = posSelect?.value;
            
            if (!posSelect) return;
            
            if (form === 'plate') {
                this._html(posSelect, `
                    <option value="1G">1G (Düz / Flat)</option>
                    <option value="2G">2G (Yatay / Horizontal)</option>
                    <option value="3G">3G (Düşey / Vertical - Dikey İlerleme)</option>
                    <option value="4G">4G (Tavan / Overhead)</option>
                `);
                posSelect.value = ['1G','2G','3G','4G'].includes(currentPos) ? currentPos : '1G';
            } else if (std === 'ASME Section IX') {
                this._html(posSelect, `
                    <option value="5G">5G (Sabit Yatay Eksen - Dikey İlerleme)</option>
                    <option value="1G">1G (Döndürülen Boru - Düz Kaynak)</option>
                    <option value="2G">2G (Sabit Düşey Eksen - Yatay Çevresel)</option>
                    <option value="6G">6G (45° Eğimli Sabit - Dikey İlerleme)</option>
                    <option value="6GR">6GR (45° Eğimli Kısıtlı Halka / Restricted Ring)</option>
                `);
                posSelect.value = ['1G','2G','5G','6G','6GR'].includes(currentPos) ? currentPos : '5G';
            } else {
                this._html(posSelect, `
                    <option value="5G">5G (Sabit Yatay Eksen - Dikey İlerleme)</option>
                    <option value="1G">1G (Döndürülen Boru - Düz Kaynak)</option>
                    <option value="2G">2G (Sabit Düşey Eksen - Yatay Çevresel)</option>
                    <option value="6G">6G (45° Eğimli Sabit - Dikey İlerleme)</option>
                `);
                posSelect.value = ['1G','2G','5G','6G'].includes(currentPos) ? currentPos : '5G';
            }
        };

        // Update consumable strategy dropdown
        window.updateConsumableStrategyDropdown = () => {
            const stratSel = document.getElementById('pwps-consumable-strategy');
            if (!stratSel) return;
            
            const std = state.get('standard');
            const proc = state.get('weldingProcess');
            const cat = state.get('category');
            const isMech = ['mechanized', 'automatic'].includes(state.get('applicationMethod'));
            const isHotTap = state.get('manufacturingType') === 'hot_tap';
            
            // This mirrors the logic in app.js resolve_consumable_strategy
            // For now, keep the existing dropdown populated by app.js
            // The event system will handle the rest
        };

        // Update sleeve requirement visibility
        window.updateSleeveReqVisibility = (fit) => {
            const el = document.getElementById('pwps-sleeve-req');
            if (el) {
                el.classList.toggle('hidden', fit !== 'reinforcing_sleeve' && fit !== 'full_encirclement_sleeve');
            }
        };

        // Update sequence legend
        window.updateSeqLegend = () => {
            const legend = document.getElementById('pos-3d-seq-legend');
            if (!legend) return;
            
            const fit = state.get('hotTapFitting') || 'split_tee';
            const views = {
                split_tee: ['fillet', 'longitudinal'],
                full_encirclement_sleeve: ['fillet', 'longitudinal', 'branch', 'sb_fillet'],
                reinforcement_pad: ['fillet', 'longitudinal', 'branch'],
                saddle: ['fillet', 'longitudinal', 'branch'],
                reinforcing_sleeve: ['fillet', 'longitudinal']
            };
            
            const allowed = views[fit] || ['fillet', 'longitudinal'];
            
            legend.querySelectorAll('[data-seq-view]').forEach(btn => {
                const v = btn.getAttribute('data-seq-view');
                btn.style.display = allowed.includes(v) ? 'inline-flex' : 'none';
            });
        };

        // Push branch diameter to 3D
        window.pushBranchDiameterTo3D = () => {
            const bod = typeof window.getBranchOdMm === 'function' ? window.getBranchOdMm() : null;
            const hod = typeof window.getHeaderOdMm === 'function' ? window.getHeaderOdMm() : null;
            const bwl = typeof window.getBranchWallMm === 'function' ? window.getBranchWallMm() : null;
            
            if (window.pos3D) window.pos3D.update({ branchDiameterMm: bod, branchWallMm: bwl, diameterMm: hod || undefined });
            if (typeof window.pipe3D !== 'undefined' && window.pipe3D && typeof window.pipe3D.setBranchDiameter === 'function') {
                window.pipe3D.setBranchDiameter(bod, hod, bwl);
            }
        };

        // Branch OD helpers
        window.getHeaderOdMm = () => {
            const v = parseFloat(document.getElementById('pwps-od')?.value);
            return (!isNaN(v) && v > 0) ? v : null;
        };

        window.getBranchOdMm = () => {
            const v = parseFloat(document.getElementById('pwps-branch-od')?.value);
            return (!isNaN(v) && v > 0) ? v : null;
        };

        window.getBranchWallMm = () => {
            const tf = parseFloat(document.getElementById('pwps-fitting-thickness')?.value) || 9.5;
            const v = parseFloat(document.getElementById('pwps-branch-thickness')?.value);
            return (!isNaN(v) && v > 0) ? v : tf;
        };

        window.clampBranchOd = () => {
            const odEl = document.getElementById('pwps-branch-od');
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

        window.branchOdForNps = (npsVal) => {
            if (!state.getAll().catalog?.pipes) return null;
            const norm = (v) => String(v || '').trim().replace(/["”\s]/g, '');
            const matches = state.getAll().catalog.pipes.filter(p => norm(p.nps) === norm(npsVal));
            if (matches.length === 0) return null;
            const std = matches.find(p => (p.schedule || '').includes('STD') || (p.schedule || '').includes('40'));
            return (std || matches[0]).od_mm || null;
        };

        window.syncBranchOdFromNps = () => {
            const sel = document.getElementById('pwps-branch-nps-select');
            const odEl = document.getElementById('pwps-branch-od');
            if (!sel || !odEl) return;
            const od = window.branchOdForNps(sel.value);
            if (od) { odEl.value = od; odEl.dataset.touched = 'false'; }
            window.clampBranchOd();
            window.pushBranchDiameterTo3D();
        };

        // Hot-tap weld selector
        window.updateHotTapWeldSelector = (preferredView = null) => {
            const fit = state.get('hotTapFitting') || 'split_tee';
            const tf = state.get('fittingThickness');
            
            EventBus.emit('pwps:sync_3d', { 
                type: 'hotTapFitting', 
                fitting: fit, 
                view: preferredView || (window.jointSim?.hotTapView || 'fillet'),
                fittingThicknessMm: tf,
                branchDiameterMm: typeof window.getBranchOdMm === 'function' ? window.getBranchOdMm() : null,
                branchWallMm: typeof window.getBranchWallMm === 'function' ? window.getBranchWallMm() : null
            });
        };
    }

    destroy() {
        Object.values(this.modules).forEach(module => {
            if (module.destroy) module.destroy();
        });
        this.initialized = false;
    }
}

// Auto-initialize when DOM is ready
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        window.pwpsForm = new PWPSForm();
        window.pwpsForm.init();
    });
} else {
    window.pwpsForm = new PWPSForm();
    window.pwpsForm.init();
}

// Export for module systems
export { PWPSForm };
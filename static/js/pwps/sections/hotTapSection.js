/**
 * PWPS Module: Hot-Tap Section
 * Handles: Fitting type, fitting thickness, branch thickness, branch NPS/OD, standoff
 * Syncs with 3D visualizers (jointSim, pos3D, pipe3D)
 */

import { EventBus, PWPS_EVENTS } from '../events.js';
import { state } from '../state.js';

export class HotTapSection {
    constructor() {
        this.elements = {};
        this.unsubscribers = [];
    }

    init() {
        this._cacheElements();
        this._bindEvents();
        this._subscribeToState();
    }

    _cacheElements() {
        this.elements = {
            fittingSelect: document.getElementById('pwps-hot-tap-fitting'),
            fittingThicknessInput: document.getElementById('pwps-fitting-thickness'),
            branchThicknessInput: document.getElementById('pwps-branch-thickness'),
            branchNpsSelect: document.getElementById('pwps-branch-nps-select'),
            branchOdInput: document.getElementById('pwps-branch-od'),
            standoffInput: document.getElementById('pwps-standoff'),
            fittingGroup: document.getElementById('pwps-hot-tap-fitting-group'),
            legCalcEl: document.getElementById('pwps-fitting-leg-calc'),
            hintBox: document.getElementById('pwps-fitting-hint-box')
        };
    }

    _bindEvents() {
        if (this.elements.fittingSelect) {
            this.elements.fittingSelect.addEventListener('change', () => this._onFittingChange());
        }
        if (this.elements.fittingThicknessInput) {
            this.elements.fittingThicknessInput.addEventListener('input', () => this._onFittingThicknessChange());
        }
        if (this.elements.branchThicknessInput) {
            this.elements.branchThicknessInput.addEventListener('input', () => this._onBranchThicknessChange());
        }
        if (this.elements.branchNpsSelect) {
            this.elements.branchNpsSelect.addEventListener('change', () => this._onBranchNPSChange());
        }
        if (this.elements.branchOdInput) {
            this.elements.branchOdInput.addEventListener('input', () => this._onBranchODChange());
        }
        if (this.elements.standoffInput) {
            this.elements.standoffInput.addEventListener('input', () => this._onStandoffChange());
        }

        // Fig B.8 saddle legend buttons
        document.querySelectorAll('#pos-3d-seq-legend [data-seq-view]').forEach(btn => {
            btn.addEventListener('click', () => {
                const v = btn.getAttribute('data-seq-view');
                EventBus.emit(PWPS_EVENTS.SYNC_3D, { type: 'hotTapView', view: v });
            });
        });
    }

    _subscribeToState() {
        this.unsubscribers.push(
            state.subscribe((key) => {
                if (['manufacturingType', 'category'].includes(key)) {
                    this._updateVisibility();
                }
            })
        );
    }

    _onFittingChange() {
        const fit = this.elements.fittingSelect?.value || 'split_tee';
        const tf = state.get('fittingThickness');
        
        state.set('hotTapFitting', fit);
        this._updateFittingLegCalc();
        
        // Sync with 3D visualizers
        const currentView = window.jointSim?.hotTapView || 'fillet';
        EventBus.emit(PWPS_EVENTS.SYNC_3D, { 
            type: 'hotTapFitting', 
            fitting: fit, 
            view: currentView, 
            fittingThicknessMm: tf,
            branchDiameterMm: typeof window.getBranchOdMm === 'function' ? window.getBranchOdMm() : null,
            branchWallMm: typeof window.getBranchWallMm === 'function' ? window.getBranchWallMm() : null
        });
        
        if (typeof window.updateSleeveReqVisibility === 'function') {
            window.updateSleeveReqVisibility(fit);
        }
        
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'hotTapFitting' });
    }

    _onFittingThicknessChange() {
        const tf = parseFloat(this.elements.fittingThicknessInput?.value) || 9.5;
        state.set('fittingThickness', tf);
        this._updateFittingLegCalc();
        
        // Sync branch thickness if not manually touched
        if (this.elements.branchThicknessInput && this.elements.branchThicknessInput.dataset.touched !== 'true') {
            this.elements.branchThicknessInput.value = tf;
            state.set('branchThickness', tf);
        }
        
        // Sync with 3D visualizers
        EventBus.emit(PWPS_EVENTS.SYNC_3D, { 
            type: 'fittingThickness', 
            fittingThicknessMm: tf 
        });
        
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'fittingThickness' });
    }

    _onBranchThicknessChange() {
        this.elements.branchThicknessInput.dataset.touched = 'true';
        const b = parseFloat(this.elements.branchThicknessInput?.value) || 9.5;
        state.set('branchThickness', b);
        
        EventBus.emit(PWPS_EVENTS.SYNC_3D, { 
            type: 'branchThickness', 
            branchThicknessMm: b 
        });
        
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'branchThickness' });
    }

    _onBranchNPSChange() {
        if (typeof window.syncBranchOdFromNps === 'function') {
            window.syncBranchOdFromNps();
        }
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'branchNps' });
    }

    _onBranchODChange() {
        this.elements.branchOdInput.dataset.touched = 'true';
        if (typeof window.clampBranchOd === 'function') window.clampBranchOd();
        if (typeof window.pushBranchDiameterTo3D === 'function') window.pushBranchDiameterTo3D();
        
        const bod = typeof window.getBranchOdMm === 'function' ? window.getBranchOdMm() : null;
        state.set('branchOd', bod);
        
        EventBus.emit(PWPS_EVENTS.SYNC_3D, { 
            type: 'branchDiameter', 
            branchDiameterMm: bod 
        });
        
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'branchOd' });
    }

    _onStandoffChange() {
        const so = Math.max(1.0, Math.min(3.0, parseFloat(this.elements.standoffInput?.value) || 2.0));
        state.set('standoff', so);
        
        EventBus.emit(PWPS_EVENTS.SYNC_3D, { 
            type: 'standoff', 
            standoffMm: so 
        });
        
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'standoff' });
    }

    _updateFittingLegCalc() {
        if (!this.elements.legCalcEl) return;
        
        const th = state.get('thickness') || 8.18;
        const tf = state.get('fittingThickness') || 9.5;
        
        const legMin = (1.0 * th).toFixed(1);
        const legMax = (1.4 * th).toFixed(1);
        const taperReq = tf > (1.4 * th);
        
        this.elements.legCalcEl.textContent = `ASME I-1.1-4 Leg: ${legMin}–${legMax}mm${taperReq ? ' (45° Taper Şart)' : ''}`;
        this.elements.legCalcEl.className = taperReq
            ? 'text-[10px] text-amber-400 font-mono font-bold'
            : 'text-[10px] text-amber-300/80 font-mono';
    }

    _updateVisibility() {
        const mfgType = state.get('manufacturingType');
        const category = state.get('category');
        const isHotTap = (mfgType === 'hot_tap' || category === 'Annex B');
        
        if (this.elements.fittingGroup) {
            this.elements.fittingGroup.classList.toggle('hidden', !isHotTap);
        }
    }

    destroy() {
        this.unsubscribers.forEach(unsub => unsub());
        this.unsubscribers = [];
    }
}
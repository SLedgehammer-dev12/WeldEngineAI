/**
 * PWPS Module: Pipe Section
 * Handles: NPS, Schedule, OD, Wall Thickness inputs for pipe
 */

import { EventBus, PWPS_EVENTS } from '../events.js';
import { state } from '../state.js';

export class PipeSection {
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
            npsSelect: document.getElementById('pwps-nps-select'),
            schSelect: document.getElementById('pwps-sch-select'),
            odInput: document.getElementById('pwps-od'),
            thicknessInput: document.getElementById('pwps-thickness')
        };
    }

    _bindEvents() {
        if (this.elements.npsSelect) {
            this.elements.npsSelect.addEventListener('change', (e) => this._onNPSChange(e.target.value));
        }
        if (this.elements.schSelect) {
            this.elements.schSelect.addEventListener('change', () => this._onScheduleChange());
        }
        if (this.elements.odInput) {
            this.elements.odInput.addEventListener('input', () => this._onODChange());
        }
        if (this.elements.thicknessInput) {
            this.elements.thicknessInput.addEventListener('input', () => this._onThicknessChange());
        }
    }

    _subscribeToState() {
        this.unsubscribers.push(
            state.subscribe((key) => {
                if (key === 'nps' || key === 'schedule') {
                    this._updateScheduleOptions();
                }
            })
        );
    }

    _onNPSChange(nps) {
        state.set('nps', nps);
        this._updateScheduleOptions(nps);
        
        if (typeof window.clampBranchOd === 'function') window.clampBranchOd();
        if (typeof window.pushBranchDiameterTo3D === 'function') window.pushBranchDiameterTo3D();
        
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'nps' });
    }

    _onScheduleChange() {
        const opt = this.elements.schSelect?.options[this.elements.schSelect?.selectedIndex];
        if (opt) {
            const wt = opt.getAttribute('data-wt');
            const od = opt.getAttribute('data-od');
            if (wt) {
                state.set('thickness', parseFloat(wt));
                if (this.elements.thicknessInput) this.elements.thicknessInput.value = wt;
            }
            if (od) {
                state.set('od', parseFloat(od));
                if (this.elements.odInput) this.elements.odInput.value = od;
            }
            
            // Remove custom schedule option if exists
            const existingCustom = document.getElementById('pwps-custom-sch-opt');
            if (existingCustom && opt.id !== 'pwps-custom-sch-opt') {
                existingCustom.remove();
            }
        }
        
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'schedule' });
    }

    _onODChange() {
        const val = parseFloat(this.elements.odInput?.value);
        if (!isNaN(val) && val > 0) {
            state.set('od', val);
            if (typeof window.clampBranchOd === 'function') window.clampBranchOd();
            if (typeof window.pushBranchDiameterTo3D === 'function') window.pushBranchDiameterTo3D();
            EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'od' });
        }
    }

    _onThicknessChange() {
        const val = parseFloat(this.elements.thicknessInput?.value);
        if (!isNaN(val) && val > 0) {
            state.set('thickness', val);
            EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'thickness' });
        }
    }

    _updateScheduleOptions(nps = null) {
        if (!this.elements.npsSelect || !this.elements.schSelect) return;
        
        const targetNPS = nps || this.elements.npsSelect?.value;
        if (!targetNPS) return;

        // This will be populated by the catalog data loaded in app.js
        // The schedule options are set by updateSchedulesForNps function
        if (typeof window.updateSchedulesForNps === 'function') {
            window.updateSchedulesForNps('pwps', targetNPS);
        }
        
        // Also sync branch OD from NPS
        if (typeof window.syncBranchOdFromNps === 'function') {
            window.syncBranchOdFromNps();
        }
    }

    destroy() {
        this.unsubscribers.forEach(unsub => unsub());
        this.unsubscribers = [];
    }
}
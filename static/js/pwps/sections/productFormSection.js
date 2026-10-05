/**
 * PWPS Module: Product Form Section
 * Handles: Pipe vs Plate radio selector, syncs with standard/manufacturing type
 */

import { EventBus, PWPS_EVENTS } from '../events.js';
import { state } from '../state.js';

export class ProductFormSection {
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
            prodRadios: document.querySelectorAll('input[name="pwps-product-form"]'),
            pipeGroup: document.getElementById('pwps-pipe-group'),
            plateGroup: document.getElementById('pwps-plate-group'),
            labelPipe: document.getElementById('label-prod-pipe'),
            labelPlate: document.getElementById('label-prod-plate'),
            apiOpt: document.querySelector('#pwps-standard option[value="API 1104"]'),
            stdSelect: document.getElementById('pwps-standard'),
            mfgSelect: document.getElementById('pwps-manufacturing-type'),
            plateThicknessInput: document.getElementById('pwps-plate-thickness'),
            plateThicknessInInput: document.getElementById('pwps-plate-thickness-in')
        };
    }

    _bindEvents() {
        this.elements.prodRadios.forEach(radio => {
            radio.addEventListener('change', (e) => this._onProductFormChange(e.target.value));
        });

        if (this.elements.plateThicknessInput) {
            this.elements.plateThicknessInput.addEventListener('input', (e) => {
                const val = parseFloat(e.target.value.replace(',', '.')) || 12.0;
                state.set('plateThickness', val);
                state.set('thickness', val);
                if (this.elements.plateThicknessInInput) {
                    this.elements.plateThicknessInInput.value = `${(val / 25.4).toFixed(3)}"`;
                }
            });
        }
    }

    _subscribeToState() {
        this.unsubscribers.push(
            state.subscribe((key) => {
                if (key === 'productForm') {
                    this._updateUI(state.get('productForm'));
                }
            })
        );
    }

    _onProductFormChange(form) {
        state.set('productForm', form);
        
        if (form === 'pipe') {
            this._enablePipeMode();
        } else {
            this._enablePlateMode();
        }
        
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'productForm' });
    }

    _enablePipeMode() {
        if (this.elements.apiOpt) this.elements.apiOpt.disabled = false;
        if (this.elements.pipeGroup) this.elements.pipeGroup.classList.remove('hidden');
        if (this.elements.plateGroup) this.elements.plateGroup.classList.add('hidden');
        
        this._updateLabels(true);
        
        // Update position options for pipe
        EventBus.emit(PWPS_EVENTS.UI_UPDATE_REQUIRED, { type: 'positionOptions' });
        
        // If ASME and was plate_butt, switch to girth_weld
        if (state.get('standard') === 'ASME Section IX' && state.get('manufacturingType') === 'plate_butt') {
            state.set('manufacturingType', 'girth_weld');
            EventBus.emit(PWPS_EVENTS.MANUFACTURING_TYPE_CHANGED, { value: 'girth_weld' });
        }
    }

    _enablePlateMode() {
        if (this.elements.apiOpt) this.elements.apiOpt.disabled = true;
        
        // If API selected, force ASME
        if (state.get('standard').startsWith('API')) {
            state.set('standard', 'ASME Section IX');
            if (this.elements.stdSelect) this.elements.stdSelect.value = 'ASME Section IX';
        } else if (state.get('manufacturingType') !== 'plate_butt') {
            state.set('manufacturingType', 'plate_butt');
        }
        
        if (this.elements.pipeGroup) this.elements.pipeGroup.classList.add('hidden');
        if (this.elements.plateGroup) this.elements.plateGroup.classList.remove('hidden');
        
        this._updateLabels(false);
        
        // Update position options for plate
        EventBus.emit(PWPS_EVENTS.UI_UPDATE_REQUIRED, { type: 'positionOptions' });
        
        // Sync thickness
        const plateT = state.get('plateThickness');
        state.set('thickness', plateT);
    }

    _updateLabels(isPipe) {
        if (this.elements.labelPipe) {
            this.elements.labelPipe.className = isPipe
                ? 'flex items-center space-x-2 px-3 py-2 rounded-lg bg-slate-950 border border-sky-500/80 cursor-pointer transition-colors'
                : 'flex items-center space-x-2 px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 cursor-pointer transition-colors';
            if (this.elements.labelPipe.querySelector('span')) {
                this.elements.labelPipe.querySelector('span').className = isPipe
                    ? 'text-xs font-bold text-sky-300 flex items-center'
                    : 'text-xs font-semibold text-slate-400 flex items-center';
            }
        }
        
        if (this.elements.labelPlate) {
            this.elements.labelPlate.className = isPipe
                ? 'flex items-center space-x-2 px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 cursor-pointer transition-colors'
                : 'flex items-center space-x-2 px-3 py-2 rounded-lg bg-slate-950 border border-indigo-500/80 cursor-pointer transition-colors';
            if (this.elements.labelPlate.querySelector('span')) {
                this.elements.labelPlate.querySelector('span').className = isPipe
                    ? 'text-xs font-semibold text-slate-400 flex items-center'
                    : 'text-xs font-bold text-indigo-300 flex items-center';
            }
        }
    }

    _updateUI(form) {
        if (form === 'pipe') {
            this._enablePipeMode();
        } else {
            this._enablePlateMode();
        }
    }

    destroy() {
        this.unsubscribers.forEach(unsub => unsub());
        this.unsubscribers = [];
    }
}
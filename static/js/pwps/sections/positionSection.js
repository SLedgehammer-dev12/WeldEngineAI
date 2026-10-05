/**
 * PWPS Module: Position & Progression Section
 * Handles: Position selector, Progression selector based on product form & standard
 */

import { EventBus, PWPS_EVENTS } from '../events.js';
import { state } from '../state.js';
import { escapeHtml } from '../../utils/security.js';

export class PositionSection {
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
            posSelect: document.getElementById('pwps-position'),
            progSelect: document.getElementById('pwps-progression')
        };
    }

    _bindEvents() {
        if (this.elements.posSelect) {
            this.elements.posSelect.addEventListener('change', () => this._onPositionChange());
        }
        if (this.elements.progSelect) {
            this.elements.progSelect.addEventListener('change', () => this._onProgressionChange());
        }
    }

    _subscribeToState() {
        this.unsubscribers.push(
            state.subscribe((key) => {
                if (['productForm', 'standard'].includes(key)) {
                    this._updatePositionOptions();
                }
            })
        );
    }

    _syncInitial() {
        this._updatePositionOptions();
    }

    _onPositionChange() {
        state.set('position', this.elements.posSelect?.value || '5G');
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'position' });
    }

    _onProgressionChange() {
        state.set('progression', this.elements.progSelect?.value || 'vertical_down');
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'progression' });
    }

    _updatePositionOptions() {
        if (!this.elements.posSelect) return;
        
        const form = state.get('productForm');
        const std = state.get('standard');
        const currentPos = this.elements.posSelect.value;

        if (form === 'plate') {
            this._setPlatePositions(currentPos);
        } else {
            if (std === 'ASME Section IX') {
                this._setASMEPositions(currentPos);
            } else {
                this._setAPIPositions(currentPos);
            }
        }
    }

    _setPlatePositions(currentPos) {
        this._html(this.elements.posSelect, `
            <option value="1G">1G (Düz / Flat)</option>
            <option value="2G">2G (Yatay / Horizontal)</option>
            <option value="3G">3G (Düşey / Vertical - Dikey İlerleme)</option>
            <option value="4G">4G (Tavan / Overhead)</option>
        `);
        
        if (['1G', '2G', '3G', '4G'].includes(currentPos)) {
            this.elements.posSelect.value = currentPos;
            state.set('position', currentPos);
        } else {
            this.elements.posSelect.value = '1G';
            state.set('position', '1G');
        }
    }

    _setASMEPositions(currentPos) {
        this._html(this.elements.posSelect, `
            <option value="5G">5G (Sabit Yatay Eksen - Dikey İlerleme)</option>
            <option value="1G">1G (Döndürülen Boru - Düz Kaynak)</option>
            <option value="2G">2G (Sabit Düşey Eksen - Yatay Çevresel)</option>
            <option value="6G">6G (45° Eğimli Sabit - Dikey İlerleme)</option>
            <option value="6GR">6GR (45° Eğimli Kısıtlı Halka / Restricted Ring)</option>
        `);
        
        if (['1G', '2G', '5G', '6G', '6GR'].includes(currentPos)) {
            this.elements.posSelect.value = currentPos;
            state.set('position', currentPos);
        } else {
            this.elements.posSelect.value = '5G';
            state.set('position', '5G');
        }
    }

    _setAPIPositions(currentPos) {
        this._html(this.elements.posSelect, `
            <option value="5G">5G (Sabit Yatay Eksen - Dikey İlerleme)</option>
            <option value="1G">1G (Döndürülen Boru - Düz Kaynak)</option>
            <option value="2G">2G (Sabit Düşey Eksen - Yatay Çevresel)</option>
            <option value="6G">6G (45° Eğimli Sabit - Dikey İlerleme)</option>
        `);
        
        if (['1G', '2G', '5G', '6G'].includes(currentPos)) {
            this.elements.posSelect.value = currentPos;
            state.set('position', currentPos);
        } else {
            this.elements.posSelect.value = '5G';
            state.set('position', '5G');
        }
    }

    destroy() {
        this.unsubscribers.forEach(unsub => unsub());
        this.unsubscribers = [];
    }
}
/**
 * PWPS Module: Consumable Strategy Section
 * Handles: Strategy selector, Brand selector, pass-level overrides
 */

import { EventBus, PWPS_EVENTS } from '../events.js';
import { state } from '../state.js';

export class ConsumableSection {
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
            stratSelect: document.getElementById('pwps-consumable-strategy'),
            brandSelect: document.getElementById('pwps-brand-select'),
            strategyBadge: document.getElementById('pwps-strategy-badge')
        };
    }

    _bindEvents() {
        if (this.elements.stratSelect) {
            this.elements.stratSelect.addEventListener('change', () => this._onStrategyChange());
        }
        if (this.elements.brandSelect) {
            this.elements.brandSelect.addEventListener('change', () => this._onBrandChange());
        }
    }

    _subscribeToState() {
        this.unsubscribers.push(
            state.subscribe((key) => {
                if (['manufacturingType', 'category', 'standard', 'applicationMethod', 'weldingProcess'].includes(key)) {
                    this._updateStrategyDropdown();
                }
            })
        );
    }

    _onStrategyChange() {
        state.set('consumableStrategy', this.elements.stratSelect?.value || 'auto');
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'consumableStrategy' });
    }

    _onBrandChange() {
        state.set('brand', this.elements.brandSelect?.value || 'Lincoln Electric');
        EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'brand' });
    }

    _updateStrategyDropdown() {
        if (!this.elements.stratSelect || typeof window.updateConsumableStrategyDropdown !== 'function') return;
        
        const mfgType = state.get('manufacturingType');
        
        if (mfgType !== 'hot_tap') {
            window.updateConsumableStrategyDropdown();
        } else {
            if (typeof window.updateStrategyBadgeAndTemperVisibility === 'function') {
                window.updateStrategyBadgeAndTemperVisibility();
            }
        }
    }

    destroy() {
        this.unsubscribers.forEach(unsub => unsub());
        this.unsubscribers = [];
    }
}
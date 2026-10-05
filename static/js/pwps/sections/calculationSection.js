/**
 * PWPS Module: Calculation & Payload Section
 * Handles: Triggering calculation, building API payload, handling response
 */

import { EventBus, PWPS_EVENTS } from '../events.js';
import { state } from '../state.js';

export class CalculationSection {
    constructor() {
        this.unsubscribers = [];
        this.isCalculating = false;
    }

    init() {
        this._subscribeToEvents();
    }

    _subscribeToEvents() {
        this.unsubscribers.push(
            EventBus.on(PWPS_EVENTS.TRIGGER_CALCULATION, (data) => this._debouncedCalculate(data))
        );
    }

    _debouncedCalculate(data) {
        // Debounce calculation triggers
        if (this._debounceTimer) {
            clearTimeout(this._debounceTimer);
        }
        
        this._debounceTimer = setTimeout(() => {
            this._performCalculation(data);
        }, 150);
    }

    async _performCalculation(data) {
        if (this.isCalculating) return;
        
        this.isCalculating = true;
        
        try {
            const payload = state.toAPIPayload();
            
            // Show loading state
            EventBus.emit(PWPS_EVENTS.UI_UPDATE_REQUIRED, { type: 'calculation_loading', loading: true });
            
            const response = await fetch('/api/pwps/generate-passes', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            
            if (!response.ok) {
                const error = await response.json().catch(() => ({ detail: 'Calculation failed' }));
                throw new Error(error.detail || 'Calculation failed');
            }
            
            const result = await response.json();
            
            // Update state with results
            state.set('passes', result.passes || []);
            state.set('qualifiedRanges', result.qualified_ranges || {});
            state.set('notices', result.notices || []);
            state.set('calculationTimestamp', new Date().toISOString());
            
            // Emit completion event
            EventBus.emit(PWPS_EVENTS.CALCULATION_COMPLETE, { 
                result, 
                source: data?.source 
            });
            
            // Update UI
            EventBus.emit(PWPS_EVENTS.UI_UPDATE_REQUIRED, { 
                type: 'calculation_complete', 
                result 
            });
            
        } catch (err) {
            console.error('PWPS Calculation error:', err);
            EventBus.emit(PWPS_EVENTS.UI_UPDATE_REQUIRED, { 
                type: 'calculation_error', 
                error: err.message 
            });
            EventBus.emit(PWPS_EVENTS.VALIDATION_ERROR, { error: err.message });
        } finally {
            this.isCalculating = false;
            EventBus.emit(PWPS_EVENTS.UI_UPDATE_REQUIRED, { type: 'calculation_loading', loading: false });
        }
    }

    // Manual trigger for button clicks
    async calculateNow() {
        await this._performCalculation({ source: 'manual' });
    }

    destroy() {
        if (this._debounceTimer) {
            clearTimeout(this._debounceTimer);
        }
        this.unsubscribers.forEach(unsub => unsub());
        this.unsubscribers = [];
    }
}
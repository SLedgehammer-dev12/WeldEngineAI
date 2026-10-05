/**
 * Event Bus - Decoupled communication between PWPS modules
 * Uses a simple pub/sub pattern
 */

export const EventBus = {
    _events: new Map(),

    on(event, callback) {
        if (!this._events.has(event)) {
            this._events.set(event, new Set());
        }
        this._events.get(event).add(callback);
        return () => this.off(event, callback); // Return unsubscribe function
    },

    off(event, callback) {
        if (this._events.has(event)) {
            this._events.get(event).delete(callback);
        }
    },

    emit(event, data) {
        if (this._events.has(event)) {
            this._events.get(event).forEach(cb => {
                try {
                    cb(data);
                } catch (err) {
                    console.error(`EventBus error in ${event}:`, err);
                }
            });
        }
    },

    once(event, callback) {
        const wrapper = (data) => {
            callback(data);
            this.off(event, wrapper);
        };
        return this.on(event, wrapper);
    },

    clear() {
        this._events.clear();
    }
};

// Standard event names for PWPS modules
export const PWPS_EVENTS = {
    // Form section changes
    STANDARD_CHANGED: 'pwps:standard_changed',
    PRODUCT_FORM_CHANGED: 'pwps:product_form_changed',
    MANUFACTURING_TYPE_CHANGED: 'pwps:manufacturing_type_changed',
    APPLICATION_METHOD_CHANGED: 'pwps:application_method_changed',
    CATEGORY_CHANGED: 'pwps:category_changed',
    
    // Pipe inputs
    NPS_CHANGED: 'pwps:nps_changed',
    SCHEDULE_CHANGED: 'pwps:schedule_changed',
    OD_CHANGED: 'pwps:od_changed',
    THICKNESS_CHANGED: 'pwps:thickness_changed',
    
    // Plate inputs
    PLATE_THICKNESS_CHANGED: 'pwps:plate_thickness_changed',
    
    // Hot-tap
    HOT_TAP_FITTING_CHANGED: 'pwps:hot_tap_fitting_changed',
    FITTING_THICKNESS_CHANGED: 'pwps:fitting_thickness_changed',
    BRANCH_THICKNESS_CHANGED: 'pwps:branch_thickness_changed',
    BRANCH_NPS_CHANGED: 'pwps:branch_nps_changed',
    BRANCH_OD_CHANGED: 'pwps:branch_od_changed',
    STANDOFF_CHANGED: 'pwps:standoff_changed',
    
    // Position/Progression
    POSITION_CHANGED: 'pwps:position_changed',
    PROGRESSION_CHANGED: 'pwps:progression_changed',
    
    // Consumables
    CONSUMABLE_STRATEGY_CHANGED: 'pwps:consumable_strategy_changed',
    BRAND_CHANGED: 'pwps:brand_changed',
    
    // Calculation triggers
    TRIGGER_CALCULATION: 'pwps:trigger_calculation',
    CALCULATION_COMPLETE: 'pwps:calculation_complete',
    
    // 3D sync
    SYNC_3D: 'pwps:sync_3d',
    
    // UI updates
    UI_UPDATE_REQUIRED: 'pwps:ui_update_required',
    HEAT_INPUT_BADGE_UPDATE: 'pwps:heat_input_badge_update',
    
    // Form initialization
    FORM_READY: 'pwps:form_ready',
    
    // Error handling
    VALIDATION_ERROR: 'pwps:validation_error'
};
/**
 * Centralized State Management for PWPS Form
 * Single source of truth for all form values
 */

import { EventBus, PWPS_EVENTS } from './events.js';

export class PWPSState {
    constructor() {
        this._state = {
            // Standard & Scope
            standard: 'API 1104',
            productForm: 'pipe', // 'pipe' | 'plate'
            
            // Manufacturing & Application
            manufacturingType: 'girth_weld', // 'girth_weld' | 'hot_tap' | 'repair_weld' | 'plate_butt'
            applicationMethod: 'manual', // 'manual' | 'semiautomatic' | 'mechanized' | 'automatic'
            category: 'Category I', // 'Category I' | 'Category II' | 'Annex A' | 'Annex B' | 'Section 12 (Mechanized)'
            
            // Pipe parameters
            nps: '8"',
            schedule: 'STD',
            od: 219.1,
            thickness: 8.18,
            
            // Plate parameters
            plateThickness: 12.0,
            
            // Hot-tap specific
            hotTapFitting: 'split_tee', // 'split_tee' | 'reinforcement_pad' | 'saddle' | 'full_encirclement_sleeve' | 'reinforcing_sleeve'
            fittingThickness: 9.5,
            branchThickness: 9.5,
            branchNps: '2"',
            branchOd: null,
            standoff: 2.0,
            
            // Position & Progression
            position: '5G', // '1G' | '2G' | '3G' | '4G' | '5G' | '6G' | '6GR'
            progression: 'vertical_down', // 'vertical_down' | 'vertical_up' | 'hybrid'
            
            // Bevel
            bevelAngle: 30.0,
            rootGap: 3.0,
            rootFace: 1.6,
            
            // Consumables
            consumableStrategy: 'auto',
            brand: 'Lincoln Electric',
            passOverrides: {},
            
            // Process
            weldingProcess: 'SMAW',
            jointType: 'Single-V',
            fillerMetalClass: 'E7018',
            fillerGroup: 3,
            
            // Thermal
            preheatC: 20.0,
            maxInterpassC: 250.0,
            postheatApplied: false,
            postheatTempC: 150.0,
            pwhtApplied: false,
            
            // Electrical
            polarity: 'DCEP',
            currentType: 'DC',
            
            // Gas
            shieldingGas: '',
            gasFlowRate: null,
            
            // Backing
            backing: false,
            backingGas: 'None',
            
            // Waveform
            waveformControlled: false,
            
            // Temper bead
            temperBead: false,
            temperBeadPasses: 0,
            
            // Repair weld
            repairType: 'full_thickness',
            repairBeads: 'multiple',
            excavationLocation: 'centerline',
            repairAreaLengthMm: null,
            
            // Sour service
            serviceCondition: '',
            
            // Cleaning
            cleaningMethod: 'power_tool',
            
            // Technique
            technique: 'stringer',
            
            // Clamp
            lineupClamp: 'internal',
            
            // Travel speed
            travelSpeed: 250,
            
            // Pipe manufacturing
            pipeMfg: '',
            
            // Pass-level overrides
            passProgressions: {},
            passBrands: {},
            passDiameters: {},
            passFillers: {},
            customFillers: {},
            
            // Calculated/derived
            passes: [],
            qualifiedRanges: {},
            notices: [],
            calculationTimestamp: null
        };
        
        this._subscribers = new Set();
    }

    get(key) {
        return this._state[key];
    }

    getAll() {
        return { ...this._state };
    }

    set(key, value, options = {}) {
        const oldValue = this._state[key];
        if (oldValue === value) return false;
        
        this._state[key] = value;
        this._notify(key, value, oldValue, options);
        return true;
    }

    setMultiple(updates, options = {}) {
        let changed = false;
        for (const [key, value] of Object.entries(updates)) {
            if (this._state[key] !== value) {
                this._state[key] = value;
                changed = true;
            }
        }
        if (changed) {
            this._notifyMultiple(updates, options);
        }
        return changed;
    }

    // Subscribe to state changes
    subscribe(callback) {
        this._subscribers.add(callback);
        return () => this._subscribers.delete(callback);
    }

    _notify(key, newValue, oldValue, options = {}) {
        // Notify subscribers
        this._subscribers.forEach(cb => {
            try {
                cb(key, newValue, oldValue);
            } catch (err) {
                console.error(`State subscriber error for ${key}:`, err);
            }
        });

        // Emit to EventBus for cross-module communication
        if (!options.silent) {
            const eventMap = {
                'standard': PWPS_EVENTS.STANDARD_CHANGED,
                'productForm': PWPS_EVENTS.PRODUCT_FORM_CHANGED,
                'manufacturingType': PWPS_EVENTS.MANUFACTURING_TYPE_CHANGED,
                'applicationMethod': PWPS_EVENTS.APPLICATION_METHOD_CHANGED,
                'category': PWPS_EVENTS.CATEGORY_CHANGED,
                'nps': PWPS_EVENTS.NPS_CHANGED,
                'schedule': PWPS_EVENTS.SCHEDULE_CHANGED,
                'od': PWPS_EVENTS.OD_CHANGED,
                'thickness': PWPS_EVENTS.THICKNESS_CHANGED,
                'plateThickness': PWPS_EVENTS.PLATE_THICKNESS_CHANGED,
                'hotTapFitting': PWPS_EVENTS.HOT_TAP_FITTING_CHANGED,
                'fittingThickness': PWPS_EVENTS.FITTING_THICKNESS_CHANGED,
                'branchThickness': PWPS_EVENTS.BRANCH_THICKNESS_CHANGED,
                'branchNps': PWPS_EVENTS.BRANCH_NPS_CHANGED,
                'branchOd': PWPS_EVENTS.BRANCH_OD_CHANGED,
                'standoff': PWPS_EVENTS.STANDOFF_CHANGED,
                'position': PWPS_EVENTS.POSITION_CHANGED,
                'progression': PWPS_EVENTS.PROGRESSION_CHANGED,
                'consumableStrategy': PWPS_EVENTS.CONSUMABLE_STRATEGY_CHANGED,
                'brand': PWPS_EVENTS.BRAND_CHANGED,
            };
            
            const eventName = eventMap[key];
            if (eventName) {
                EventBus.emit(eventName, { key, value: newValue, oldValue });
            }
            
            // Always trigger calculation for relevant changes
            const calculationTriggers = new Set([
                'standard', 'productForm', 'manufacturingType', 'applicationMethod', 'category',
                'nps', 'schedule', 'od', 'thickness', 'plateThickness',
                'hotTapFitting', 'fittingThickness', 'branchThickness',
                'position', 'progression', 'weldingProcess', 'jointType',
                'fillerMetalClass', 'fillerGroup', 'preheatC', 'maxInterpassC',
                'postheatApplied', 'postheatTempC', 'pwhtApplied',
                'polarity', 'shieldingGas', 'gasFlowRate', 'backing',
                'backingGas', 'waveformControlled', 'temperBead',
                'consumableStrategy', 'brand'
            ]);
            
            if (calculationTriggers.has(key)) {
                EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: key });
            }
        }
    }

    _notifyMultiple(updates, options) {
        Object.keys(updates).forEach(key => {
            this._notify(key, updates[key], this._state[key], options);
        });
    }

    // Serialize for API calls
    toAPIPayload() {
        return {
            standard: this._state.standard,
            product_form: this._state.productForm,
            manufacturing_type: this._state.manufacturingType,
            application_method: this._state.applicationMethod,
            category: this._state.category,
            pipe_od_mm: this._state.od,
            wall_thickness_mm: this._state.thickness,
            plate_thickness_mm: this._state.plateThickness,
            base_metal_1: null, // populated from material selector
            base_metal_grade: null,
            base_metal_smys_ksi: null,
            welding_process: this._state.weldingProcess,
            position: this._state.position,
            progression: this._state.progression,
            filler_metal_class: this._state.fillerMetalClass,
            filler_group: this._state.fillerGroup,
            preheat_c: this._state.preheatC,
            max_interpass_c: this._state.maxInterpassC,
            pwht_applied: this._state.pwhtApplied,
            postheat_applied: this._state.postheatApplied,
            postheat_temp_c: this._state.postheatTempC,
            polarity: this._state.polarity,
            shielding_gas: this._state.shieldingGas,
            gas_flow_rate_l_min: this._state.gasFlowRate,
            backing: this._state.backing,
            backing_gas: this._state.backingGas,
            waveform_controlled: this._state.waveformControlled,
            joint_type: this._state.jointType,
            bevel_angle: this._state.bevelAngle,
            root_gap: this._state.rootGap,
            root_face: this._state.rootFace,
            cleaning_method: this._state.cleaningMethod,
            technique: this._state.technique,
            lineup_clamp: this._state.lineupClamp,
            travel_speed_mm_min: this._state.travelSpeed,
            pipe_mfg: this._state.pipeMfg,
            temper_bead: this._state.temperBead,
            temper_bead_passes: this._state.temperBeadPasses,
            temper_bead_heat_input_kj_mm: null,
            first_pass_heat_input_kj_mm: null,
            fill_pass_heat_input_kj_mm: null,
            passes: this._state.passes,
            // Hot-tap specific
            hot_tap_fitting: this._state.hotTapFitting,
            fitting_thickness_mm: this._state.fittingThickness,
            branch_thickness_mm: this._state.branchThickness,
            hot_tap_view: 'fillet', // from 3D view
            branch_diameter_mm: this._state.branchOd,
            standoff_mm: this._state.standoff,
            // Repair specific
            repair_type: this._state.repairType,
            repair_beads: this._state.repairBeads,
            excavation_location: this._state.excavationLocation,
            repair_area_length_mm: this._state.repairAreaLengthMm,
            // Sour service
            service_condition: this._state.serviceCondition,
            // Consumer overrides
            pass_progressions: this._state.passProgressions,
            pass_brands: this._state.passBrands,
            pass_diameters: this._state.passDiameters,
            pass_fillers: this._state.passFillers,
            custom_fillers: this._state.customFillers,
            selected_brand: this._state.brand,
            consumable_strategy: this._state.consumableStrategy
        };
    }

    // Reset to defaults
    reset() {
        const defaults = new PWPSState()._state;
        this._state = { ...defaults };
        this._notifyMultiple(defaults, { silent: false });
    }
}

// Singleton instance
export const state = new PWPSState();
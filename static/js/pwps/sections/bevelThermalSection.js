/**
 * PWPS Module: Bevel & Thermal Parameters Section
 * Handles: Bevel angle, root gap, root face, preheat, interpass, postheat, PWHT
 */

import { EventBus, PWPS_EVENTS } from '../events.js';
import { state } from '../state.js';

export class BevelThermalSection {
    constructor() {
        this.elements = {};
        this.unsubscribers = [];
    }

    init() {
        this._cacheElements();
        this._bindEvents();
        this._syncInitial();
    }

    _cacheElements() {
        this.elements = {
            angleInput: document.getElementById('pwps-bevel-angle'),
            angleHint: document.getElementById('pwps-bevel-angle-hint'),
            gapInput: document.getElementById('pwps-root-gap'),
            faceInput: document.getElementById('pwps-root-face'),
            preheatInput: document.getElementById('pwps-preheat'),
            interpassInput: document.getElementById('pwps-max-interpass'),
            postheatAppliedSelect: document.getElementById('pwps-postheat-applied'),
            postheatTempInput: document.getElementById('pwps-postheat-temp'),
            pwhtAppliedSelect: document.getElementById('pwps-pwht-applied')
        };
    }

    _bindEvents() {
        if (this.elements.angleInput) {
            const updateBevelHint = () => {
                const b = parseFloat(this.elements.angleInput.value) || 30.0;
                state.set('bevelAngle', b);
                if (this.elements.angleHint) {
                    this.elements.angleHint.textContent = `Toplam Açılmış Ağız Açısı (Included Angle) = ${(b * 2).toFixed(1)}°`;
                }
                EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'bevelAngle' });
            };
            this.elements.angleInput.addEventListener('input', updateBevelHint);
            updateBevelHint();
        }

        if (this.elements.gapInput) {
            this.elements.gapInput.addEventListener('input', () => {
                state.set('rootGap', parseFloat(this.elements.gapInput.value) || 3.0);
                EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'rootGap' });
            });
        }

        if (this.elements.faceInput) {
            this.elements.faceInput.addEventListener('input', () => {
                state.set('rootFace', parseFloat(this.elements.faceInput.value) || 1.6);
                EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'rootFace' });
            });
        }

        if (this.elements.preheatInput) {
            this.elements.preheatInput.addEventListener('input', () => {
                state.set('preheatC', parseFloat(this.elements.preheatInput.value) || 20.0);
                EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'preheatC' });
            });
        }

        if (this.elements.interpassInput) {
            this.elements.interpassInput.addEventListener('input', () => {
                state.set('maxInterpassC', parseFloat(this.elements.interpassInput.value) || 250.0);
                EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'maxInterpassC' });
            });
        }

        if (this.elements.postheatAppliedSelect) {
            this.elements.postheatAppliedSelect.addEventListener('change', () => {
                state.set('postheatApplied', this.elements.postheatAppliedSelect.value === 'true');
                EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'postheatApplied' });
            });
        }

        if (this.elements.postheatTempInput) {
            this.elements.postheatTempInput.addEventListener('input', () => {
                state.set('postheatTempC', parseFloat(this.elements.postheatTempInput.value) || 150.0);
                EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'postheatTempC' });
            });
        }

        if (this.elements.pwhtAppliedSelect) {
            this.elements.pwhtAppliedSelect.addEventListener('change', () => {
                state.set('pwhtApplied', this.elements.pwhtAppliedSelect.value === 'true');
                EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: 'pwhtApplied' });
            });
        }
    }

    _syncInitial() {
        // Initialize from state
        if (this.elements.angleInput) {
            this.elements.angleInput.value = state.get('bevelAngle');
        }
        if (this.elements.gapInput) {
            this.elements.gapInput.value = state.get('rootGap');
        }
        if (this.elements.faceInput) {
            this.elements.faceInput.value = state.get('rootFace');
        }
        if (this.elements.preheatInput) {
            this.elements.preheatInput.value = state.get('preheatC');
        }
        if (this.elements.interpassInput) {
            this.elements.interpassInput.value = state.get('maxInterpassC');
        }
        if (this.elements.postheatAppliedSelect) {
            this.elements.postheatAppliedSelect.value = state.get('postheatApplied') ? 'true' : 'false';
        }
        if (this.elements.postheatTempInput) {
            this.elements.postheatTempInput.value = state.get('postheatTempC');
        }
        if (this.elements.pwhtAppliedSelect) {
            this.elements.pwhtAppliedSelect.value = state.get('pwhtApplied') ? 'true' : 'false';
        }
    }

    destroy() {
        this.unsubscribers.forEach(unsub => unsub());
        this.unsubscribers = [];
    }
}
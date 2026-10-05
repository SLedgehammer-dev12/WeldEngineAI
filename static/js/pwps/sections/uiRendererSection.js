/**
 * PWPS Module: UI Renderer Section
 * Handles: Rendering pass table, notices, 3D sync, badges
 * Purely reactive - responds to events and updates DOM
 */

import { EventBus, PWPS_EVENTS } from '../events.js';
import { state } from '../state.js';
import { escapeHtml, safeInnerHTML } from '../../utils/security.js';

export class UIRendererSection {
    constructor() {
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
        this._subscribeToEvents();
    }

    _subscribeToEvents() {
        this.unsubscribers.push(
            EventBus.on(PWPS_EVENTS.UI_UPDATE_REQUIRED, (data) => this._handleUIUpdate(data))
        );
        
        this.unsubscribers.push(
            EventBus.on(PWPS_EVENTS.CALCULATION_COMPLETE, (data) => this._onCalculationComplete(data))
        );
        
        this.unsubscribers.push(
            EventBus.on(PWPS_EVENTS.HEAT_INPUT_BADGE_UPDATE, (data) => this._updateHeatInputBadge(data))
        );
        
        this.unsubscribers.push(
            EventBus.on(PWPS_EVENTS.SYNC_3D, (data) => this._sync3D(data))
        );
    }

    _handleUIUpdate(data) {
        switch (data.type) {
            case 'calculation_loading':
                this._setCalculationLoading(data.loading);
                break;
            case 'calculation_complete':
                this._renderResults(data.result);
                break;
            case 'calculation_error':
                this._renderError(data.error);
                break;
            case 'positionOptions':
                this._updatePositionOptions();
                break;
        }
    }

    _onCalculationComplete(data) {
        this._renderPassTable(data.result.passes || []);
        this._renderNotices(data.result.notices || []);
        this._updateStrategyBadge(data.result.strategy);
        this._updateFirstGlance3D(data.result);
    }

    _setCalculationLoading(isLoading) {
        const tbody = document.getElementById('pwps-passes-tbody');
        const calcBtn = document.getElementById('btn-pwps-calculate');
        
        if (isLoading) {
            if (tbody) {
                this._html(tbody, `<tr><td colspan="12" class="px-3 py-8 text-center text-xs text-slate-400">
                    <div class="flex items-center justify-center space-x-2">
                        <svg class="animate-spin h-5 w-5 text-sky-400" viewBox="0 0 24 24"><circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" fill="none"/><path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"/></svg>
                        <span>Hesaplanıyor...</span>
                    </div>
                </td></tr>`);
            }
            if (calcBtn) {
                calcBtn.disabled = true;
                this._html(calcBtn, '<i data-lucide="loader-2" class="w-4 h-4 animate-spin mr-2"></i> Hesaplanıyor...');
            }
        } else {
            if (calcBtn) {
                calcBtn.disabled = false;
                this._html(calcBtn, '<i data-lucide="calculator" class="w-4 h-4 mr-2"></i> Paso Hesapla ve Hesapla');
            }
        }
        
        if (window.lucide) window.lucide.createIcons();
    }

    _renderPassTable(passes) {
        const tbody = document.getElementById('pwps-passes-tbody');
        if (!tbody) return;
        
        if (!passes || passes.length === 0) {
            this._html(tbody, `<tr><td colspan="12" class="px-3 py-6 text-center text-xs text-slate-500">Paso verisi yok. Hesapla butonuna basın.</td></tr>`);
            return;
        }
        
        this._html(tbody, passes.map((p, idx) => {
            const sel = state.get('passOverrides') || {};
            const isSelected = sel.selectedIndex === idx;
            const override = sel[idx] || {};
            
            const progression = override.progression || p.progression || 'vertical_down';
            const brand = override.brand || p.brand || 'Lincoln Electric';
            const dia = override.diameter || p.diameter || '';
            const filler = override.filler || p.filler_classification || p.filler_metal_class || '';
            
            return `
                <tr class="${isSelected ? 'bg-sky-500/10' : ''} hover:bg-slate-800/50 transition-colors" data-pass-index="${idx}">
                    <td class="px-2 py-1.5 text-center text-[10px] font-mono text-slate-400">${idx + 1}</td>
                    <td class="px-2 py-1.5 text-[10px] text-slate-300">${p.pass_name || p.name || `Paso ${idx + 1}`}</td>
                    <td class="px-2 py-1.5 text-center">
                        <select class="pass-progression-select w-full bg-slate-900 border border-slate-700 rounded px-1.5 py-0.5 text-[10px] text-slate-200" data-idx="${idx}">
                            <option value="vertical_down" ${progression === 'vertical_down' ? 'selected' : ''}>Down</option>
                            <option value="vertical_up" ${progression === 'vertical_up' ? 'selected' : ''}>Up</option>
                            <option value="hybrid" ${progression === 'hybrid' ? 'selected' : ''}>Hybrid</option>
                        </select>
                    </td>
                    <td class="px-2 py-1.5 text-center">
                        <select class="pass-brand-select w-full bg-slate-900 border border-slate-700 rounded px-1.5 py-0.5 text-[10px] text-slate-200" data-idx="${idx}">
                            <option value="Lincoln Electric" ${brand === 'Lincoln Electric' ? 'selected' : ''}>Lincoln</option>
                            <option value="ESAB" ${brand === 'ESAB' ? 'selected' : ''}>ESAB</option>
                            <option value="Hobart" ${brand === 'Hobart' ? 'selected' : ''}>Hobart</option>
                            <option value="Hyundai" ${brand === 'Hyundai' ? 'selected' : ''}>Hyundai</option>
                            <option value="Kobe" ${brand === 'Kobe' ? 'selected' : ''}>Kobe</option>
                        </select>
                    </td>
                    <td class="px-2 py-1.5 text-center">
                        <input type="number" step="0.1" class="pass-diameter-input w-full bg-slate-900 border border-slate-700 rounded px-1.5 py-0.5 text-[10px] text-slate-200 font-mono text-center" data-idx="${idx}" value="${dia || ''}" placeholder="mm">
                    </td>
                    <td class="px-2 py-1.5 text-center text-[10px] text-slate-300 font-mono">${p.layer_thickness_mm ? p.layer_thickness_mm.toFixed(1) : ''}</td>
                    <td class="px-2 py-1.5 text-center text-[10px] text-slate-300 font-mono">${p.arc_energy_kj_mm ? p.arc_energy_kj_mm.toFixed(2) : ''}</td>
                    <td class="px-2 py-1.5 text-center text-[10px] text-slate-300 font-mono">${p.net_heat_input_kj_mm ? p.net_heat_input_kj_mm.toFixed(2) : ''}</td>
                    <td class="px-2 py-1.5 text-center text-[10px] text-slate-300 font-mono">${p.travel_speed_mm_min ? p.travel_speed_mm_min.toFixed(0) : ''}</td>
                    <td class="px-2 py-1.5 text-center text-[10px] text-slate-300 font-mono">${p.amperage || ''}</td>
                    <td class="px-2 py-1.5 text-center text-[10px] text-slate-300 font-mono">${p.voltage || ''}</td>
                    <td class="px-2 py-1.5 text-center">
                        <input type="text" class="pass-filler-input w-full bg-slate-900 border border-slate-700 rounded px-1.5 py-0.5 text-[10px] text-slate-200 font-mono" data-idx="${idx}" value="${filler || ''}" placeholder="E7018">
                    </td>
                </tr>
            `;
        }).join(''));
        
        // Bind pass-level event listeners
        this._bindPassListeners();
        
        if (window.lucide) window.lucide.createIcons();
    }

    _bindPassListeners() {
        // Progression
        document.querySelectorAll('.pass-progression-select').forEach(sel => {
            sel.addEventListener('change', (e) => {
                const idx = parseInt(e.target.dataset.idx);
                state.set('passOverrides', { ...state.get('passOverrides'), [idx]: { ...state.get('passOverrides')[idx], progression: e.target.value } });
                EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: `pass_${idx}_progression` });
            });
        });
        
        // Brand
        document.querySelectorAll('.pass-brand-select').forEach(sel => {
            sel.addEventListener('change', (e) => {
                const idx = parseInt(e.target.dataset.idx);
                state.set('passOverrides', { ...state.get('passOverrides'), [idx]: { ...state.get('passOverrides')[idx], brand: e.target.value } });
                EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: `pass_${idx}_brand` });
            });
        });
        
        // Diameter
        document.querySelectorAll('.pass-diameter-input').forEach(inp => {
            inp.addEventListener('change', (e) => {
                const idx = parseInt(e.target.dataset.idx);
                state.set('passOverrides', { ...state.get('passOverrides'), [idx]: { ...state.get('passOverrides')[idx], diameter: parseFloat(e.target.value) || null } });
                EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: `pass_${idx}_diameter` });
            });
        });
        
        // Filler
        document.querySelectorAll('.pass-filler-input').forEach(inp => {
            inp.addEventListener('change', (e) => {
                const idx = parseInt(e.target.dataset.idx);
                state.set('passOverrides', { ...state.get('passOverrides'), [idx]: { ...state.get('passOverrides')[idx], filler: e.target.value } });
                EventBus.emit(PWPS_EVENTS.TRIGGER_CALCULATION, { source: `pass_${idx}_filler` });
            });
        });
        
        // Row selection
        document.querySelectorAll('#pwps-passes-tbody tr[data-pass-index]').forEach(row => {
            row.addEventListener('click', (e) => {
                if (e.target.tagName === 'SELECT' || e.target.tagName === 'INPUT') return;
                const idx = parseInt(row.dataset.passIndex);
                const overrides = state.get('passOverrides') || {};
                overrides.selectedIndex = idx;
                state.set('passOverrides', overrides);
            });
        });
    }

    _renderNotices(notices) {
        const container = document.getElementById('pwps-notices');
        if (!container) return;
        
        if (!notices || notices.length === 0) {
            this._html(container, '<p class="text-slate-500 text-xs">Mühendislik notu yok.</p>');
            return;
        }
        
        this._html(container, notices.map(n => {
            const color = n.level === 'error' ? 'rose' : n.level === 'warning' ? 'amber' : 'sky';
            return `<div class="p-2 rounded-lg bg-${color}-950/50 border border-${color}-500/30 text-${color}-300 text-xs">${escapeHtml(n.message)}</div>`;
        }).join(''));
    }

    _updateStrategyBadge(result) {
        const badge = document.getElementById('pwps-strategy-badge');
        if (!badge || !result) return;
        
        badge.innerText = result.label || result.id || 'Seçili';
        badge.className = `text-[9px] font-mono px-1.5 py-0.5 rounded border ${result.badgeClass || 'bg-sky-950 text-sky-300 border-sky-800'}`;
    }

    _updateHeatInputBadge(data) {
        if (typeof window.updateHeatInputToleranceBadge === 'function') {
            window.updateHeatInputToleranceBadge(data.standard, data.category);
        }
    }

    _updatePositionOptions() {
        EventBus.emit(PWPS_EVENTS.UI_UPDATE_REQUIRED, { type: 'positionOptions' });
    }

    _renderResults(result) {
        // Already handled by CALCULATION_COMPLETE
    }

    _renderError(error) {
        const tbody = document.getElementById('pwps-passes-tbody');
        if (tbody) {
            this._html(tbody, `<tr><td colspan="12" class="px-3 py-6 text-center text-xs text-rose-400">Hata: ${escapeHtml(error)}</td></tr>`);
        }
    }

    _sync3D(data) {
        if (!data) return;
        
        const { type, ...params } = data;
        
        switch (type) {
            case 'hotTapFitting':
            case 'fittingThickness':
            case 'branchThickness':
            case 'branchDiameter':
            case 'standoff':
            case 'hotTapView':
                if (window.jointSim && typeof window.jointSim.updateJoint === 'function') {
                    window.jointSim.updateJoint(params);
                }
                if (window.pos3D && typeof window.pos3D.update === 'function') {
                    window.pos3D.update(params);
                }
                if (window.pipe3D) {
                    if (typeof window.pipe3D.setManufacturingType === 'function' && params.manufacturingType) {
                        window.pipe3D.setManufacturingType('hot_tap', params.fitting);
                    }
                    if (typeof window.pipe3D.setFittingThickness === 'function' && params.fittingThicknessMm) {
                        window.pipe3D.setFittingThickness(params.fittingThicknessMm);
                    }
                    if (typeof window.pipe3D.setBranchDiameter === 'function' && params.branchDiameterMm) {
                        const hod = typeof window.getHeaderOdMm === 'function' ? window.getHeaderOdMm() : null;
                        const bwl = typeof window.getBranchWallMm === 'function' ? window.getBranchWallMm() : null;
                        window.pipe3D.setBranchDiameter(params.branchDiameterMm, hod, bwl);
                    }
                }
                break;
            default:
                // Generic 3D sync
                if (window.jointSim && typeof window.jointSim.updateJoint === 'function') {
                    window.jointSim.updateJoint(params);
                }
                if (window.pos3D && typeof window.pos3D.update === 'function') {
                    window.pos3D.update(params);
                }
        }
    }

destroy() {
        this.unsubscribers.forEach(unsub => unsub());
        this.unsubscribers = [];
    }
}
/**
 * Dynamic Heat Input Radial Gauge Component
 * Features live needle motion, Category II ±20% tolerance brackets,
 * and Annex B Burn-Through danger limits.
 */

class HeatInputGauge {
    constructor(canvasId) {
        this.canvas = document.getElementById(canvasId);
        this.ctx = this.canvas ? this.canvas.getContext('2d') : null;
        this.currentValue = 1.0;
        this.targetValue = 1.0;
        this.minVal = 0.0;
        this.maxVal = 2.5; // kJ/mm
    }

    update(heatInputKjMm, targetRef = 1.0, isCategory2 = false, isThinWall = false, isAnnexB = false, wallThicknessMm = null, limits = null) {
        if (!this.ctx) return;
        this._lastArgs = [heatInputKjMm, targetRef, isCategory2, isThinWall, isAnnexB, wallThicknessMm, limits];
        this.targetValue = Math.min(Math.max(heatInputKjMm, this.minVal), this.maxVal);
        this.render(this.targetValue, targetRef, isCategory2, isThinWall, isAnnexB, wallThicknessMm, limits);
    }

    redraw() {
        if (this._lastArgs) {
            this.update(...this._lastArgs);
        }
    }

    render(val, targetRef, isCategory2, isThinWall, isAnnexB, wallThicknessMm, limits) {
        const ctx = this.ctx;
        const w = this.canvas.width;
        const h = this.canvas.height;
        const cx = w / 2;
        const cy = h * 0.72;
        const radius = w * 0.42;
        const isLight = document.documentElement.classList.contains("theme-workshop");

        ctx.clearRect(0, 0, w, h);

        const startAngle = Math.PI * 0.85;
        const endAngle = Math.PI * 2.15;
        const totalAngle = endAngle - startAngle;

        // Background Arc Track
        ctx.beginPath();
        ctx.arc(cx, cy, radius, startAngle, endAngle);
        ctx.lineWidth = 14;
        ctx.strokeStyle = isLight ? '#cbd5e1' : '#1e293b';
        ctx.stroke();

        // Color Zones
        // Safe zone: backend zarfı (min/max) varsa o kullanılır; yoksa eski sabitler (0.7-1.7 veya ref ±%20)
        const lim = limits || {};
        const minSafe = (typeof lim.minSafe === "number") ? lim.minSafe : (isCategory2 ? targetRef * 0.8 : 0.7);
        const maxSafe = (typeof lim.maxSafe === "number") ? lim.maxSafe : (isCategory2 ? targetRef * 1.2 : (isThinWall ? 1.0 : 1.7));

        const valToAngle = (v) => startAngle + (Math.min(Math.max(v, this.minVal), this.maxVal) / this.maxVal) * totalAngle;

        // Zone 1: Low (Caution)
        ctx.beginPath();
        ctx.arc(cx, cy, radius, startAngle, valToAngle(minSafe));
        ctx.strokeStyle = '#eab308'; // Amber
        ctx.stroke();

        // Zone 2: Safe (Green)
        ctx.beginPath();
        ctx.arc(cx, cy, radius, valToAngle(minSafe), valToAngle(maxSafe));
        ctx.strokeStyle = '#10b981'; // Emerald
        ctx.stroke();

        // Zone 3: Danger (Red)
        ctx.beginPath();
        ctx.arc(cx, cy, radius, valToAngle(maxSafe), endAngle);
        ctx.strokeStyle = '#ef4444'; // Red
        ctx.stroke();

        // Annex B Burn-Through Danger Line: backend max_safe_heat_input varsa o kullanılır (fallback 0.65)
        if (isAnnexB) {
            const burnHi = (lim && typeof lim.burnHi === "number") ? lim.burnHi : 0.65;
            if (burnHi >= this.minVal && burnHi <= this.maxVal) {
                const a = valToAngle(burnHi);
                const ix = cx + Math.cos(a) * (radius - 9);
                const iy = cy + Math.sin(a) * (radius - 9);
                const ox = cx + Math.cos(a) * (radius + 9);
                const oy = cy + Math.sin(a) * (radius + 9);
                ctx.beginPath();
                ctx.moveTo(ix, iy);
                ctx.lineTo(ox, oy);
                ctx.strokeStyle = '#f97316'; // Orange burn-through limit
                ctx.lineWidth = 3;
                ctx.stroke();
                ctx.beginPath();
                ctx.arc(cx, cy, radius, valToAngle(burnHi), endAngle);
                ctx.strokeStyle = 'rgba(249,115,22,0.45)';
                ctx.lineWidth = 14;
                ctx.stroke();
                // Label
                const lx = cx + Math.cos(a) * (radius + 16);
                const ly = cy + Math.sin(a) * (radius + 16);
                ctx.fillStyle = '#fb923c';
                ctx.font = 'bold 9px "JetBrains Mono", monospace';
                ctx.textAlign = 'center';
                ctx.fillText(burnHi.toFixed(2) + ' BURN-THROUGH', lx, ly);
            }
            ctx.lineWidth = 14;
        }

        // Needle
        const needleAngle = valToAngle(val);
        ctx.save();
        ctx.translate(cx, cy);
        ctx.rotate(needleAngle);

        ctx.beginPath();
        ctx.moveTo(0, -3);
        ctx.lineTo(radius - 16, 0);
        ctx.lineTo(0, 3);
        ctx.fillStyle = isLight ? '#0f172a' : '#f8fafc';
        ctx.shadowColor = isLight ? 'rgba(15, 23, 42, 0.2)' : '#000000';
        ctx.shadowBlur = isLight ? 2 : 6;
        ctx.fill();

        ctx.restore();

        // Center Pivot
        ctx.beginPath();
        ctx.arc(cx, cy, 7, 0, Math.PI * 2);
        ctx.fillStyle = isLight ? '#0284c7' : '#38bdf8';
        ctx.fill();

        // Labels
        ctx.fillStyle = isLight ? '#475569' : '#94a3b8';
        ctx.font = '10px "JetBrains Mono", monospace';
        ctx.textAlign = 'center';
        ctx.fillText('0.0', cx - radius * 0.75, cy + 18);
        ctx.fillText(`${this.maxVal.toFixed(1)} kJ/mm`, cx + radius * 0.65, cy + 18);

        // Digital Display
        ctx.fillStyle = isLight ? '#0f172a' : '#f8fafc';
        ctx.font = 'bold 20px "JetBrains Mono", monospace';
        ctx.fillText(`${val.toFixed(3)}`, cx, cy - 20);

        ctx.fillStyle = isLight ? '#475569' : '#64748b';
        ctx.font = '10px "Plus Jakarta Sans", sans-serif';
        ctx.fillText('ISIL GİRDİ (HEAT INPUT)', cx, cy - 42);
    }
}

window.HeatInputGauge = HeatInputGauge;

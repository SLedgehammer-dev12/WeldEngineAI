/**
 * Security Utilities - XSS Prevention
 * Centralized escape functions for safe DOM manipulation
 */

/**
 * Escape HTML special characters to prevent XSS
 * @param {any} value - Value to escape
 * @returns {string} Escaped string safe for innerHTML
 */
export function escapeHtml(value) {
    if (value === null || value === undefined) return '';
    return String(value)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

/**
 * Escape HTML for use in HTML attributes
 * @param {any} value - Value to escape
 * @returns {string} Escaped string safe for HTML attributes
 */
export function escapeAttr(value) {
    if (value === null || value === undefined) return '';
    return String(value)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

/**
 * Safe innerHTML assignment with automatic escaping
 * @param {HTMLElement} element - Target element
 * @param {string|number|any} content - Content to set (will be escaped)
 * @param {boolean} escape - Whether to escape (default: true)
 */
export function safeInnerHTML(element, content, escape = true) {
    if (!element) return;
    element.innerHTML = escape ? escapeHtml(content) : String(content ?? '');
}

/**
 * Safe textContent assignment (no escaping needed, but handles null)
 * @param {HTMLElement} element - Target element
 * @param {string|number|any} content - Content to set
 */
export function safeTextContent(element, content) {
    if (!element) return;
    element.textContent = String(content ?? '');
}

/**
 * Create HTML safely with tagged template literal
 * Usage: html`<div>${userInput}</div>` - auto-escapes interpolations
 * @param {TemplateStringsArray} strings - Template strings
 * @param {...any} values - Interpolated values
 * @returns {string} Safe HTML string
 */
export function html(strings, ...values) {
    let result = '';
    for (let i = 0; i < strings.length; i++) {
        result += strings[i];
        if (i < values.length) {
            result += escapeHtml(values[i]);
        }
    }
    return result;
}

/**
 * Sanitize a string for use in a CSS class/id
 * @param {string} value - Value to sanitize
 * @returns {string} Sanitized string
 */
export function sanitizeClassName(value) {
    if (!value) return '';
    return String(value).replace(/[^a-zA-Z0-9_-]/g, '_');
}

// Global export for non-module scripts (app.js)
if (typeof window !== 'undefined') {
    window.SecurityUtils = {
        escapeHtml,
        escapeAttr,
        safeInnerHTML,
        safeTextContent,
        html,
        sanitizeClassName
    };
}

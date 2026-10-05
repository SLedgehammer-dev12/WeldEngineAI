/**
 * Three.js Lazy Loader
 * Loads Three.js on-demand when 3D visualization is needed
 */

const THREEJS_CDN = 'https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js';
const THREEJS_INTEGRITY = 'sha384-088dc42c1554cfd5d03bef7bc7a9f03033e8b0f4795efb315b6b9aecdd577b281e875231b60aad0a419f418f5659d1ee';

let threeJsPromise = null;
let threeJsLoaded = false;

/**
 * Load Three.js dynamically
 * @returns {Promise<void>}
 */
export function loadThreeJS() {
    if (threeJsLoaded) return Promise.resolve();
    
    if (threeJsPromise) return threeJsPromise;
    
    threeJsPromise = new Promise((resolve, reject) => {
        // Check if already loaded
        if (typeof window.THREE !== 'undefined') {
            threeJsLoaded = true;
            resolve();
            return;
        }
        
        const script = document.createElement('script');
        script.src = THREEJS_CDN;
        script.integrity = THREEJS_INTEGRITY;
        script.crossOrigin = 'anonymous';
        script.onload = () => {
            threeJsLoaded = true;
            resolve();
        };
        script.onerror = () => {
            threeJsPromise = null;
            reject(new Error('Failed to load Three.js'));
        };
        document.head.appendChild(script);
    });
    
    return threeJsPromise;
}

/**
 * Check if Three.js is loaded
 */
export function isThreeJSLoaded() {
    return threeJsLoaded && typeof window.THREE !== 'undefined';
}

/**
 * Dispose Three.js resources for a scene
 * @param {THREE.Scene} scene - Scene to dispose
 * @param {THREE.WebGLRenderer} renderer - Renderer to dispose
 */
export function disposeThreeJS(scene, renderer) {
    if (scene) {
        scene.traverse(obj => {
            if (obj.geometry) obj.geometry.dispose();
            if (obj.material) {
                if (Array.isArray(obj.material)) {
                    obj.material.forEach(m => m.dispose());
                } else {
                    obj.material.dispose();
                }
            }
            if (obj.texture) obj.texture.dispose();
        });
    }
    
    if (renderer) {
        renderer.dispose();
        renderer.forceContextLoss();
        renderer.context = null;
    }
}

// Global export for classic scripts (app.js)
if (typeof window !== 'undefined') {
    window.loadThreeJS = loadThreeJS;
    window.isThreeJSLoaded = isThreeJSLoaded;
    window.disposeThreeJS = disposeThreeJS;
}

export { THREEJS_CDN, THREEJS_INTEGRITY };
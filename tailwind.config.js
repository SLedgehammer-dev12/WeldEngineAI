/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: 'class',
  content: ["./static/index.html", "./static/js/**/*.js"],
  safelist: [
    // dynamically constructed: `text-${color}-300` in app.js
    'text-sky-300', 'text-indigo-300', 'text-emerald-300', 'text-slate-300', 'text-rose-300',
  ],
  theme: {
    extend: {
      colors: {
        slate: { 850: '#111827', 950: '#070b14' }
      }
    }
  }
};

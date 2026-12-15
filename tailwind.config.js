/** Tailwind build config — replaces the runtime Play CDN.
 * Merges the inline configs previously in base.html, public_base.html and
 * landing.html. Rebuild with: npm run build:css
 * @type {import('tailwindcss').Config}
 */
module.exports = {
  content: [
    './core/templates/**/*.html',
    './core/static/**/*.js',
    './core/**/*.py',
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Plus Jakarta Sans', 'Noto Sans Bengali', 'Inter', 'sans-serif'],
      },
      keyframes: {
        shimmer: {
          '0%': { transform: 'translateX(-100%)' },
          '100%': { transform: 'translateX(400%)' },
        },
        fadeUp: {
          '0%': { opacity: '0', transform: 'translateY(16px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        floatSlow: {
          '0%, 100%': { transform: 'translateY(0px)' },
          '50%': { transform: 'translateY(-8px)' },
        },
        floatDelayed: {
          '0%, 100%': { transform: 'translateY(0px)' },
          '50%': { transform: 'translateY(6px)' },
        },
      },
      animation: {
        shimmer: 'shimmer 1.5s ease-in-out infinite',
        'fade-up': 'fadeUp 0.5s ease-out both',
        'float-slow': 'floatSlow 4.5s ease-in-out infinite',
        'float-delayed': 'floatDelayed 5.2s ease-in-out infinite',
      },
    },
  },
  plugins: [],
};

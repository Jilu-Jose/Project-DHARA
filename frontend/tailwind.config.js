/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: { DEFAULT: '#1E6B3A', dark: '#155029', tint: '#E3F1E6', soft: '#F3F8F3', line: '#D3E4D7' },
        accent: { DEFAULT: '#F57C20', dark: '#C85F0C', tint: '#FDE8D3' },
        warn: { DEFAULT: '#D84315', dark: '#A8320F', tint: '#FBDDD2' },
        ink: { DEFAULT: '#1F2A24', soft: '#4A5750', mute: '#6B7770' },
      },
      fontFamily: {
        sans: ['Inter', 'Noto Sans Devanagari', 'system-ui', 'sans-serif'],
        hindi: ['Noto Sans Devanagari', 'Inter', 'sans-serif'],
      },
      borderRadius: { card: '12px' },
      boxShadow: {
        card: '0 1px 2px rgba(31,42,36,.05), 0 6px 20px -8px rgba(30,107,58,.18)',
        pop: '0 12px 40px -8px rgba(31,42,36,.28)',
      },
    },
  },
  plugins: [],
};

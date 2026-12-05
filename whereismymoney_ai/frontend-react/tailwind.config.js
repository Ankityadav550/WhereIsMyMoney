/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#080D1A',
        surface: '#0F172A',
        card: '#131D33',
        elevated: '#192542',
        border: '#233252',
        accent: {
          DEFAULT: '#3B82F6',
          hover: '#2563EB',
          soft: 'rgba(59, 130, 246, 0.14)',
        },
        emerald: {
          DEFAULT: '#10B981',
          soft: 'rgba(16, 185, 129, 0.14)',
        },
        rose: {
          DEFAULT: '#F43F5E',
          soft: 'rgba(244, 63, 94, 0.14)',
        },
        amber: {
          DEFAULT: '#F59E0B',
          soft: 'rgba(245, 158, 11, 0.14)',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'monospace'],
      },
    },
  },
  plugins: [],
}

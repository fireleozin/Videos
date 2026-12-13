/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        fundo: '#0C0D12',
        painel: '#14151C',
        painel2: '#1B1C25',
        painel3: '#22232E',
        linha: '#262836',
        linha2: '#343748',
        texto: '#ECEDF4',
        texto2: '#A3A5B8',
        texto3: '#717389',
        violeta: { DEFAULT: '#7C5CFF', claro: '#A08BFF', escuro: '#6243F0', fundo: '#7C5CFF1F' },
        faixa: '#FFC233',
        verde: '#34D399',
        vermelho: '#F8717A',
      },
      fontFamily: {
        sans: ['"Inter Variable"', 'Inter', 'system-ui', 'Segoe UI', 'sans-serif'],
      },
      fontSize: {
        '2xs': ['11px', '14px'],
      },
      borderRadius: { card: '14px' },
      boxShadow: {
        flutua: '0 12px 40px -12px rgba(0,0,0,.6), 0 0 0 1px #343748',
      },
      keyframes: {
        entra: { from: { opacity: 0, transform: 'translateY(6px)' }, to: { opacity: 1, transform: 'none' } },
        brilho: { '0%': { backgroundPosition: '-400px 0' }, '100%': { backgroundPosition: '400px 0' } },
      },
      animation: {
        entra: 'entra .18s ease-out',
        brilho: 'brilho 1.4s linear infinite',
      },
    },
  },
  plugins: [],
}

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
        texto3: '#8E90A6',
        violeta: { DEFAULT: '#6D4DF2', claro: '#A794FF', escuro: '#5E3FE0', fundo: '#6D4DF21F', borda: '#7C5CFF' },
        /** Só para a marca, a palavra destacada da legenda e os marcadores de risada. */
        faixa: '#FFC233',
        /** Atenção (avisos âmbar). */
        atencao: '#F59E0B',
        verde: '#34D399',
        vermelho: '#F8717A',
      },
      fontFamily: {
        sans: ['"Inter Variable"', 'Inter', 'system-ui', 'Segoe UI', 'sans-serif'],
      },
      fontSize: {
        '2xs': ['12px', '16px'],
      },
      borderRadius: { card: '14px' },
      boxShadow: {
        flutua: '0 12px 40px -12px rgba(0,0,0,.6), 0 0 0 1px #343748',
      },
      keyframes: {
        entra: { from: { opacity: 0, transform: 'translateY(6px) scale(.98)' }, to: { opacity: 1, transform: 'none' } },
        brilho: { '0%': { backgroundPosition: '-400px 0' }, '100%': { backgroundPosition: '400px 0' } },
      },
      animation: {
        entra: 'entra .2s cubic-bezier(.2,.8,.2,1)',
        brilho: 'brilho 1.4s linear infinite',
      },
    },
  },
  plugins: [],
}

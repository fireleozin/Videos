/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // todas as cores vêm do tema ativo (variáveis CSS em index.css)
        fundo: 'rgb(var(--fundo) / <alpha-value>)', painel: 'rgb(var(--painel) / <alpha-value>)', painel2: 'rgb(var(--painel2) / <alpha-value>)', painel3: 'rgb(var(--painel3) / <alpha-value>)', linha: 'rgb(var(--linha) / <alpha-value>)', linha2: 'rgb(var(--linha2) / <alpha-value>)',
        /** borda de campos e controles (contraste >= 3:1) */
        contorno: 'rgb(var(--contorno) / <alpha-value>)',
        texto: 'rgb(var(--texto) / <alpha-value>)', texto2: 'rgb(var(--texto2) / <alpha-value>)', texto3: 'rgb(var(--texto3) / <alpha-value>)',
        primario: {
          DEFAULT: 'rgb(var(--primario) / <alpha-value>)', hover: 'rgb(var(--primario-hover) / <alpha-value>)', pressionado: 'rgb(var(--primario-pressionado) / <alpha-value>)', texto: 'rgb(var(--primario-texto) / <alpha-value>)', claro: 'rgb(var(--primario-claro) / <alpha-value>)', borda: 'rgb(var(--primario-borda) / <alpha-value>)',
          /** tinta do botão suave e do cartão escolhido (opacidade definida pelo tema) */
          fundo: 'rgb(var(--primario-fundo) / var(--primario-fundo-a))',
        },
        foco: 'rgb(var(--foco) / <alpha-value>)',
        sucesso: 'rgb(var(--sucesso) / <alpha-value>)', atencao: 'rgb(var(--atencao) / <alpha-value>)', erro: 'rgb(var(--erro) / <alpha-value>)', info: 'rgb(var(--info) / <alpha-value>)',
        /** cor da marca (logo); não usar para avisos */
        marca: 'rgb(var(--marca) / <alpha-value>)',
        tl: { fundo: 'rgb(var(--tl-fundo) / <alpha-value>)', corte: 'rgb(var(--tl-corte) / <alpha-value>)', 'corte-texto': 'rgb(var(--tl-corte-texto) / <alpha-value>)', fala: 'rgb(var(--tl-fala) / <alpha-value>)', 'fala-corte': 'rgb(var(--tl-fala-corte) / <alpha-value>)', 'fala-escolhido': 'rgb(var(--tl-fala-escolhido) / <alpha-value>)', risada: 'rgb(var(--tl-risada) / <alpha-value>)', grade: 'rgb(var(--tl-grade) / <alpha-value>)' },
        capitulo: { 1: 'rgb(var(--capitulo-1) / <alpha-value>)', 2: 'rgb(var(--capitulo-2) / <alpha-value>)', 3: 'rgb(var(--capitulo-3) / <alpha-value>)', 4: 'rgb(var(--capitulo-4) / <alpha-value>)', 5: 'rgb(var(--capitulo-5) / <alpha-value>)', 6: 'rgb(var(--capitulo-6) / <alpha-value>)' },
      },
      fontFamily: {
        sans: ['"Inter Variable"', 'Inter', 'system-ui', 'Segoe UI', 'sans-serif'],
        /** "placa de estrada": só títulos de página (h1) e números grandes */
        placa: ['"Barlow Condensed"', '"Arial Narrow"', '"Inter Variable"', 'sans-serif'],
      },
      screens: {
        /** janelas baixas (notebook 1280×720): barra lateral mais compacta */
        baixa: { raw: '(max-height: 800px)' },
      },
      fontSize: {
        '2xs': ['12px', '16px'],
      },
      borderRadius: { card: '14px' },
      boxShadow: {
        flutua: '0 12px 40px -12px rgba(0,0,0,.6), 0 0 0 1px rgb(var(--linha2))',
      },
      keyframes: {
        entra: { from: { opacity: 0, transform: 'translateY(6px) scale(.98)' }, to: { opacity: 1, transform: 'none' } },
        brilho: { '0%': { backgroundPosition: '-400px 0' }, '100%': { backgroundPosition: '400px 0' } },
        sino: { '0%,100%': { transform: 'rotate(0)' }, '25%': { transform: 'rotate(14deg)' }, '75%': { transform: 'rotate(-14deg)' } },
      },
      animation: {
        entra: 'entra .2s cubic-bezier(.2,.8,.2,1)',
        brilho: 'brilho 1.4s linear infinite',
        sino: 'sino .6s ease-in-out 3',
      },
    },
  },
  plugins: [],
}

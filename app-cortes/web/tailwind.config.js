/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // todas as cores vêm do tema ativo (variáveis CSS em index.css)
        fundo: 'rgb(var(--fundo) / <alpha-value>)', painel: 'rgb(var(--painel) / <alpha-value>)', painel2: 'rgb(var(--painel2) / <alpha-value>)', painel3: 'rgb(var(--painel3) / <alpha-value>)', linha: 'rgb(var(--linha) / <alpha-value>)', linha2: 'rgb(var(--linha2) / <alpha-value>)',
        /** borda de campos e controles (contraste >= 3:1) */
        contorno: {
          DEFAULT: 'rgb(var(--contorno) / <alpha-value>)',
          /** amostra de cor, campo tracejado e lugar de soltar arquivo: discreta no escuro, 3:1 no claro */
          fino: 'rgb(var(--contorno-fino) / <alpha-value>)',
        },
        texto: 'rgb(var(--texto) / <alpha-value>)', texto2: 'rgb(var(--texto2) / <alpha-value>)', texto3: 'rgb(var(--texto3) / <alpha-value>)',
        primario: {
          DEFAULT: 'rgb(var(--primario) / <alpha-value>)', hover: 'rgb(var(--primario-hover) / <alpha-value>)', pressionado: 'rgb(var(--primario-pressionado) / <alpha-value>)', texto: 'rgb(var(--primario-texto) / <alpha-value>)', claro: 'rgb(var(--primario-claro) / <alpha-value>)', borda: 'rgb(var(--primario-borda) / <alpha-value>)',
          /** tinta do botão suave e do cartão escolhido (opacidade definida pelo tema) */
          fundo: 'rgb(var(--primario-fundo) / var(--primario-fundo-a))',
          /** contorno do que é cheio na cor do tema (chave ligada, barra, sublinhado da aba): no claro é o tom escuro do tema */
          contorno: 'rgb(var(--primario-contorno) / <alpha-value>)',
          /** em cima do botão cheio: tecla de atalho e chapinha do ícone */
          tecla: 'rgb(var(--primario-tecla) / <alpha-value>)', chapa: 'rgb(var(--primario-chapa) / <alpha-value>)',
        },
        /** borda do cartão escolhido na revisão */
        selecionado: 'rgb(var(--selecionado) / var(--selecionado-a))',
        /** fundo dos campos de digitar, do botão desligado e do item marcado num grupo de botões */
        campo: 'rgb(var(--campo) / <alpha-value>)', desligado: 'rgb(var(--desligado) / <alpha-value>)', escolhido: 'rgb(var(--escolhido) / <alpha-value>)',
        /** em cima de vídeo ou miniatura: iguais no fundo claro e no escuro */
        video: { fundo: 'rgb(var(--video-fundo) / <alpha-value>)', texto: 'rgb(var(--video-texto) / <alpha-value>)', ok: 'rgb(var(--video-ok) / <alpha-value>)', atencao: 'rgb(var(--video-atencao) / <alpha-value>)', erro: 'rgb(var(--video-erro) / <alpha-value>)', destaque: 'rgb(var(--video-destaque) / <alpha-value>)' },
        /** véu atrás das janelas (a força vem do fundo escolhido) */
        veu: { DEFAULT: 'rgb(var(--veu) / var(--veu-a))', leve: 'rgb(var(--veu) / var(--veu-leve-a))' },
        /** barras que grudam no pé (barra) e no alto (barra-topo) da tela */
        barra: { DEFAULT: 'rgb(var(--fundo) / var(--barra-a))', topo: 'rgb(var(--fundo) / var(--barra-topo-a))' },
        foco: 'rgb(var(--foco) / <alpha-value>)',
        sucesso: 'rgb(var(--sucesso) / <alpha-value>)', atencao: 'rgb(var(--atencao) / <alpha-value>)', erro: 'rgb(var(--erro) / <alpha-value>)', info: 'rgb(var(--info) / <alpha-value>)',
        /** cor da marca (logo); não usar para avisos */
        marca: 'rgb(var(--marca) / <alpha-value>)',
        /** ícone do que ainda não aconteceu (rede em que falta postar): fraco, mas ainda 3:1 */
        apagado: 'rgb(var(--texto3) / var(--apagado-icone-a))',
        /** cor de apoio (2ª linha da chamada do Hoje); no tema Brasa é o bege do Rolo */
        apoio: 'rgb(var(--apoio) / <alpha-value>)',
        tl: { fundo: 'rgb(var(--tl-fundo) / <alpha-value>)', corte: 'rgb(var(--tl-corte) / <alpha-value>)', 'corte-par': 'rgb(var(--tl-corte) / var(--tl-par-a))', 'corte-texto': 'rgb(var(--tl-corte-texto) / <alpha-value>)', fala: 'rgb(var(--tl-fala) / <alpha-value>)', 'fala-corte': 'rgb(var(--tl-fala-corte) / <alpha-value>)', 'fala-escolhido': 'rgb(var(--tl-fala-escolhido) / <alpha-value>)', risada: 'rgb(var(--tl-risada) / <alpha-value>)', grade: 'rgb(var(--tl-grade) / <alpha-value>)',
          /** marca por cima da linha do tempo (losango da transição, anel do escolhido): branca no escuro, quase preta no claro */
          marca: 'rgb(var(--tl-marca) / <alpha-value>)', hilight: 'rgb(var(--tl-hilight) / <alpha-value>)', novo: 'rgb(var(--tl-novo) / <alpha-value>)', musica: 'rgb(var(--tl-musica) / <alpha-value>)', popup: 'rgb(var(--tl-popup) / <alpha-value>)', meme: 'rgb(var(--tl-meme) / <alpha-value>)', selo: 'rgb(var(--tl-selo) / <alpha-value>)', emoji: 'rgb(var(--tl-emoji) / <alpha-value>)', bipe: 'rgb(var(--tl-bipe) / <alpha-value>)' },
        /** camadas do editor de efeitos (o texto em cima é ef-texto) */
        ef: { texto: 'rgb(var(--ef-texto) / <alpha-value>)' },
        capitulo: { 1: 'rgb(var(--capitulo-1) / <alpha-value>)', 2: 'rgb(var(--capitulo-2) / <alpha-value>)', 3: 'rgb(var(--capitulo-3) / <alpha-value>)', 4: 'rgb(var(--capitulo-4) / <alpha-value>)', 5: 'rgb(var(--capitulo-5) / <alpha-value>)', 6: 'rgb(var(--capitulo-6) / <alpha-value>)' },
      },
      // bg-sucesso, bg-atencao/10...: no fundo claro a tinta é mais viva que a letra (no escuro é a mesma cor)
      backgroundColor: { sucesso: 'rgb(var(--sucesso-tinta) / <alpha-value>)', atencao: 'rgb(var(--atencao-tinta) / <alpha-value>)', erro: 'rgb(var(--erro-tinta) / <alpha-value>)', info: 'rgb(var(--info-tinta) / <alpha-value>)' },
      fontFamily: {
        sans: ['"Inter Variable"', 'Inter', 'system-ui', 'Segoe UI', 'sans-serif'],
        /** Sora: títulos (h1, h2, h3), números grandes e horários "de placar" */
        titulo: ['Sora', '"Inter Variable"', 'system-ui', 'sans-serif'],
      },
      fontSize: {
        '2xs': ['12px', '16px'],
        /** etiqueta em caixa alta acima de títulos e grupos (estilo do Rolo) */
        olho: ['12px', { lineHeight: '16px', letterSpacing: '0.08em', fontWeight: '700' }],
      },
      letterSpacing: { titulo: '-0.025em', placar: '-0.05em' },
      borderRadius: { card: '14px' },
      boxShadow: {
        flutua: '0 12px 40px -12px rgb(var(--sombra) / var(--sombra-a)), 0 0 0 1px rgb(var(--linha2))',
        // (nomes diferentes dos das cores: "shadow-primario" viraria "sombra na cor primária" no Tailwind)
        /** botão cheio na cor do tema: brilho em cima e, no fundo claro, um fio de contorno (amarelo no branco sumiria) */
        botao: '0 1px 0 #ffffff26 inset, inset 0 0 0 1px rgb(var(--primario-contorno) / var(--primario-contorno-a))',
        'botao-forte': 'inset 0 1px 0 #ffffff33, inset 0 0 0 1px rgb(var(--primario-contorno) / var(--primario-contorno-a))',
        /** só o fio de contorno (barra de progresso, bolinha de marcado) */
        fio: 'inset 0 0 0 1px rgb(var(--primario-contorno) / var(--primario-contorno-a))',
        /** alça de arrastar: a sombra pequena de sempre mais o fio */
        puxador: '0 1px 3px 0 rgb(var(--sombra) / .1), 0 1px 2px -1px rgb(var(--sombra) / .1), inset 0 0 0 1px rgb(var(--primario-contorno) / var(--primario-contorno-a))',
        /** item marcado num grupo de botões */
        marcado: '0 0 0 1px rgb(var(--escolhido-borda))',
        /** cartão escolhido na revisão (com border-selecionado) */
        selecao: '0 0 0 1px rgb(var(--selecionado) / var(--selecionado-fio-a))',
        /** celular da prévia: brilho na cor do tema no escuro, sombra neutra no claro */
        celular: 'var(--sombra-celular-forma) rgb(var(--sombra-celular) / var(--sombra-celular-a))',
      },
      keyframes: {
        entra: { from: { opacity: 0, transform: 'translateY(6px) scale(.98)' }, to: { opacity: 1, transform: 'none' } },
        brilho: { '0%': { backgroundPosition: '-400px 0' }, '100%': { backgroundPosition: '400px 0' } },
        vaivem: { '0%': { transform: 'translateX(-100%)' }, '100%': { transform: 'translateX(300%)' } },
        sino: { '0%,100%': { transform: 'rotate(0)' }, '25%': { transform: 'rotate(14deg)' }, '75%': { transform: 'rotate(-14deg)' } },
      },
      animation: {
        entra: 'entra .2s cubic-bezier(.2,.8,.2,1)',
        brilho: 'brilho 1.4s linear infinite',
        vaivem: 'vaivem 1.6s ease-in-out infinite',
        sino: 'sino .6s ease-in-out 3',
      },
    },
  },
  plugins: [
    // telas baixas (1366×768, 1280×720, escala 125–150% do Windows): o menu lateral aperta para caber inteiro.
    // Variantes próprias (e não "screens"): "screens" com altura desligaria os min-[...]/max-[...] de largura do app.
    ({ addVariant }) => {
      addVariant('baixa', '@media (max-height: 800px)')
      addVariant('curta', '@media (max-height: 740px)')
      addVariant('mini', '@media (max-height: 700px)')
    },
  ],
}

import type React from 'react'
import type { AparenciaLegenda } from '../api/types'

// Estilos de legenda desenhados em CSS para a prévia ao vivo e para a amostra de cada cartão da escolha. Imitam o
// que o motor desenha (cortes_app/legendas.py), com as mesmas fontes (servidas em /api/fontes; sem elas, parecidas).
export const ESTILOS_LEGENDA_NOVOS = new Set(['explosao', 'uma_palavra', 'minimalista', 'revelar', 'marca_texto', 'empilhado', 'neon', 'editorial', 'conversa'])

const AMARELO = '#FFC72C'
const F = {
  quadrinho: '"Bangers", "Barlow Condensed", Impact, sans-serif',
  anton: '"Anton", "Barlow Condensed", Impact, sans-serif',
  poppins: '"Poppins", "Inter Variable", Inter, sans-serif',
  montserrat: '"Montserrat", "Inter Variable", Inter, sans-serif',
  tiktok: '"TikTok Sans", "Inter Variable", Inter, sans-serif',
  inter: '"Inter Variable", Inter, sans-serif',
  serifa: '"Instrument Serif", Georgia, "Times New Roman", serif',
}
/** Tamanho do motor (unidades da legenda); na tela ≈ × 0,62 no vídeo de 1080. Os de antes usam a Aparência (96). */
const TAM: Record<string, number> = {
  explosao: 238, uma_palavra: 210, minimalista: 86, revelar: 118, marca_texto: 130, empilhado: 100, neon: 106, editorial: 74, conversa: 92,
}
const TAM_ANTIGOS = 155

/** O texto de exemplo: a prévia do celular mostra uma frase; a amostra do cartão, duas palavras. */
interface Texto {
  antes: string
  /** a palavra falada agora (a forte) */
  ativa: string
  depois: string
  /** o resto da frase, ainda não falado (revelar, empilhado) */
  resto: string
  /** frase em minúsculas (conversa, minimalista, editorial) */
  frase: [string, string, string]
}
const PREVIA: Texto = { antes: 'EU', ativa: 'NUNCA', depois: 'VI', resto: 'UMA CORRIDA DESSAS', frase: ['eu nunca vi', 'R$ 340', 'numa corrida'] }
const AMOSTRA: Texto = { antes: 'BOA', ativa: 'CORRIDA', depois: '', resto: 'MANO', frase: ['boa', 'corrida', 'mano'] }

function Conteudo({ estilo, l, k, t, amostra }: { estilo: string; l: AparenciaLegenda; k: number; t: Texto; amostra?: boolean }) {
  const fs = (TAM[estilo] ?? TAM_ANTIGOS) * 0.62 * k * (amostra ? 1 : l.tamanho_pct / 100)
  const contorno = (px: number, cor = '#000') => ({ WebkitTextStroke: `${Math.max(1, px * k)}px ${cor}`, paintOrder: 'stroke fill' as const })
  const sombra = `0 ${4 * k}px ${12 * k}px rgba(0,0,0,.55)`
  const esp = (s: string) => (s ? ` ${s}` : '')
  switch (estilo) {
    case 'conversa':
      return (
        <span className="relative inline-block" style={{ background: '#fff', color: '#141414', fontFamily: F.poppins, fontWeight: 600, fontSize: fs, lineHeight: 1.3,
          padding: `${14 * k}px ${26 * k}px`, borderRadius: 30 * k, maxWidth: amostra ? undefined : '80%', boxShadow: sombra, whiteSpace: amostra ? 'nowrap' : undefined }}>
          {amostra ? t.frase.join(' ') : 'eu nunca vi uma corrida dessas, mano'}
          <span aria-hidden style={{ position: 'absolute', right: 26 * k, bottom: -18 * k, borderLeft: `${22 * k}px solid transparent`, borderTop: `${20 * k}px solid #fff` }} />
        </span>
      )
    case 'empilhado': {
      const peq: React.CSSProperties = { fontFamily: F.anton, fontWeight: 400, fontSize: fs * 0.8, color: '#fff', lineHeight: 1.05, textShadow: sombra, ...contorno(4) }
      return (
        <span className="flex flex-col items-start">
          {!amostra && <span style={peq}>EU NUNCA TINHA</span>}
          {amostra && <span style={{ ...peq, fontSize: fs * 1.1 }}>{t.antes}</span>}
          <span style={{ ...peq, fontSize: fs * (amostra ? 1.9 : 3), color: AMARELO, lineHeight: 0.95, ...contorno(7) }}>{amostra ? t.ativa : 'VISTO'}</span>
          {!amostra && <span style={peq}>{t.resto}</span>}
        </span>
      )
    }
    case 'explosao':
      return (
        <span style={{ fontFamily: F.quadrinho, fontWeight: 400, fontSize: fs, lineHeight: 1, transform: 'rotate(-3deg) skewX(-4deg)', display: 'inline-block',
          whiteSpace: 'nowrap', textShadow: `${5 * k}px ${6 * k}px 0 #000`, ...contorno(9) }}>
          <span style={{ color: '#fff' }}>{amostra ? t.antes : t.ativa} </span><span style={{ color: AMARELO, fontSize: fs * 1.12 }}>{amostra ? t.ativa : t.depois}</span>
        </span>
      )
    case 'uma_palavra':
      return <span style={{ fontFamily: F.montserrat, fontWeight: 900, fontSize: fs, color: '#fff', lineHeight: 1, letterSpacing: '0.01em', textShadow: sombra, ...contorno(8) }}>{t.ativa}</span>
    case 'minimalista':
      return (
        <span style={{ fontFamily: F.tiktok, fontWeight: 800, fontSize: fs, color: '#fff', lineHeight: 1.2, whiteSpace: 'nowrap', textShadow: `0 ${2 * k}px ${8 * k}px rgba(0,0,0,.8)` }}>
          {amostra ? `${t.frase[0]} ${t.frase[1]}` : 'eu nunca vi'} <span style={{ opacity: 0.6 }}>{amostra ? t.frase[2] : 'isso'}</span>
        </span>
      )
    case 'revelar':
      // o que já foi dito fica branco, a palavra de agora amarela, o resto ainda apagado
      return (
        <span style={{ fontFamily: F.poppins, fontWeight: 800, fontSize: fs, lineHeight: 1.25, whiteSpace: amostra ? 'nowrap' : undefined, textShadow: sombra, ...contorno(5) }}>
          <span style={{ color: '#fff' }}>{t.antes} </span><span style={{ color: AMARELO }}>{t.ativa}</span>
          <span style={{ color: 'rgba(255,255,255,.42)' }}>{amostra ? esp(t.resto) : <> VI UMA<br />CORRIDA DESSAS</>}</span>
        </span>
      )
    case 'marca_texto':
      return (
        <span style={{ fontFamily: F.poppins, fontWeight: 900, fontSize: fs, lineHeight: 1.15, color: '#fff', whiteSpace: 'nowrap', textShadow: sombra, ...contorno(5) }}>
          {t.antes} <span style={{ background: AMARELO, color: '#111', WebkitTextStroke: 0, textShadow: 'none', padding: `0 ${12 * k}px`, borderRadius: 8 * k }}>{t.ativa}</span>{esp(t.depois)}
        </span>
      )
    case 'neon': {
      const brilho = (c: string) => `0 0 ${6 * k}px ${c}, 0 0 ${16 * k}px ${c}, 0 0 ${30 * k}px ${c}`
      return (
        <span style={{ fontFamily: F.tiktok, fontWeight: 800, fontSize: fs, lineHeight: 1.1, color: '#fff', whiteSpace: 'nowrap' }}>
          <span style={{ textShadow: brilho('#22E3FF') }}>{t.antes} </span>
          <span style={{ textShadow: brilho('#FF3EA5') }}>{t.ativa}</span>
          {t.depois && <span style={{ textShadow: brilho('#22E3FF') }}> {t.depois}</span>}
        </span>
      )
    }
    case 'editorial':
      return (
        <span style={{ fontFamily: F.inter, fontWeight: 500, fontSize: fs, lineHeight: 1.2, color: '#fff', whiteSpace: amostra ? 'nowrap' : undefined, textShadow: `0 ${2 * k}px ${8 * k}px rgba(0,0,0,.85)` }}>
          {t.frase[0]} <span style={{ fontFamily: F.serifa, fontStyle: 'italic', fontWeight: 400, fontSize: fs * 1.45, color: '#FFE7A3' }}>{t.frase[1]}</span> {t.frase[2]}
        </span>
      )
  }
  // estilos de antes (padrão, caixa, karaokê, pulo, ênfase): fonte e cores da Aparência
  const base: React.CSSProperties = {
    fontFamily: F.inter, fontWeight: /black/i.test(l.fonte) ? 900 : 700, fontSize: fs, lineHeight: 1.05, textTransform: 'uppercase', whiteSpace: 'nowrap',
    color: l.cor, ...(l.contorno ? { ...contorno(7), textShadow: sombra } : { textShadow: sombra }),
  }
  const ativa: React.CSSProperties =
    estilo === 'caixa' ? { background: 'rgba(0,0,0,.62)', color: l.cor_destaque, padding: `${4 * k}px ${14 * k}px`, borderRadius: 12 * k, WebkitTextStroke: 0 }
      // karaokê: a palavra "enchendo" de cor (o contorno some nela, senão a cor vazada fica borrada)
      : estilo === 'karaoke' ? { backgroundImage: `linear-gradient(90deg, ${l.cor_destaque} 55%, ${l.cor} 55%)`, WebkitBackgroundClip: 'text', backgroundClip: 'text',
          color: 'transparent', WebkitTextStroke: 0, filter: `drop-shadow(0 ${2 * k}px ${2 * k}px rgba(0,0,0,.9))` }
        : estilo === 'pulo' ? { color: l.cor_destaque, display: 'inline-block', transform: 'scale(1.12)', transformOrigin: 'left center' }
          : { color: l.cor_destaque }
  const antes: React.CSSProperties = estilo === 'karaoke' ? { color: l.cor_destaque } : estilo === 'caixa' ? { background: 'rgba(0,0,0,.62)', padding: `${4 * k}px ${14 * k}px`, borderRadius: 12 * k, WebkitTextStroke: 0 } : {}
  return (
    <span style={base}>
      <span style={antes}>{t.antes}</span> <span style={ativa}>{t.ativa}</span>{esp(t.depois)}
    </span>
  )
}

/** Legenda de exemplo no estilo novo, na prévia do celular. `k` = px da tela por px do vídeo de 1080. */
export function LegendaNova({ estilo, l, k, emoji }: { estilo: string; l: AparenciaLegenda; k: number; emoji?: boolean }) {
  const pos: React.CSSProperties = { top: `${l.pos_y_pct}%`, transform: 'translateY(-50%)' }
  const emojiEm = emoji ? <span aria-hidden className="mb-[2%] block" style={{ fontSize: 70 * k, lineHeight: 1 }}>😳</span> : null
  if (estilo === 'conversa') {
    // balão branco do Danilo (à direita) com o rabinho; a outra voz viria num balão rosa à esquerda
    return <div className="absolute inset-x-0 flex justify-end px-[9%]" style={pos}><Conteudo estilo={estilo} l={l} k={k} t={PREVIA} /></div>
  }
  if (estilo === 'empilhado') {
    // alinhado à esquerda (fora dos botões da direita)
    return (
      <div className="absolute flex flex-col items-start" style={{ ...pos, left: `${(100 / 1080) * 100}%` }}>
        {emojiEm}<Conteudo estilo={estilo} l={l} k={k} t={PREVIA} />
      </div>
    )
  }
  return (
    <div className="absolute inset-x-0 flex flex-col items-center px-[6%] text-center" style={pos}>
      {emojiEm}<Conteudo estilo={estilo} l={l} k={k} t={PREVIA} />
    </div>
  )
}

/** Amostra pequena do estilo (cartões da escolha da legenda): "BOA CORRIDA" no estilo, num quadro escuro. */
export function AmostraLegenda({ estilo, l, altura = 52 }: { estilo: string; l: AparenciaLegenda; altura?: number }) {
  // letra com ~40% da altura do quadro (o empilhado e a explosão já crescem sozinhos)
  const alvo = altura * (estilo === 'empilhado' ? 0.22 : estilo === 'explosao' ? 0.36 : estilo === 'conversa' || estilo === 'minimalista' || estilo === 'editorial' ? 0.28 : 0.34)
  const k = alvo / ((TAM[estilo] ?? TAM_ANTIGOS) * 0.62)
  return (
    <div aria-hidden className="flex items-center justify-center overflow-hidden rounded-lg bg-[linear-gradient(160deg,#3a3f52,#14161f_75%)] px-2"
      style={{ height: altura }}>
      <Conteudo estilo={estilo} l={l} k={k} t={AMOSTRA} amostra />
    </div>
  )
}

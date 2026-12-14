import type React from 'react'
import type { AparenciaLegenda } from '../api/types'

// Estilos novos de legenda (1.4.0) desenhados em CSS para a prévia ao vivo. Imitam o que o motor desenha
// (cortes_app/legendas.py): cada um tem a própria fonte; sem a fonte no navegador, usa uma parecida.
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
/** Tamanho no vídeo de 1080 (o do motor em unidades da legenda × 0,62 ≈ altura da letra na tela). */
const TAM: Record<string, number> = {
  explosao: 238, uma_palavra: 210, minimalista: 86, revelar: 118, marca_texto: 130, empilhado: 100, neon: 106, editorial: 74, conversa: 92,
}

/** Legenda de exemplo no estilo novo. `k` = px da tela por px do vídeo de 1080. Posição: a da Aparência. */
export function LegendaNova({ estilo, l, k, emoji }: { estilo: string; l: AparenciaLegenda; k: number; emoji?: boolean }) {
  const fs = TAM[estilo] * 0.62 * k * (l.tamanho_pct / 100)
  const contorno = (px: number, cor = '#000') => ({ WebkitTextStroke: `${Math.max(1, px * k)}px ${cor}`, paintOrder: 'stroke fill' as const })
  const sombra = `0 ${4 * k}px ${12 * k}px rgba(0,0,0,.55)`
  const pos: React.CSSProperties = { top: `${l.pos_y_pct}%`, transform: 'translateY(-50%)' }
  const emojiEm = (tam = 1) => emoji ? <span aria-hidden className="mb-[2%] block" style={{ fontSize: 70 * k * tam, lineHeight: 1 }}>😳</span> : null

  if (estilo === 'conversa') {
    // balão branco do Danilo (à direita) com o rabinho; a outra voz viria num balão rosa à esquerda
    return (
      <div className="absolute inset-x-0 flex justify-end px-[9%]" style={pos}>
        <span className="relative" style={{ background: '#fff', color: '#141414', fontFamily: F.poppins, fontWeight: 600, fontSize: fs, lineHeight: 1.3,
          padding: `${14 * k}px ${26 * k}px`, borderRadius: 30 * k, maxWidth: '80%', boxShadow: sombra }}>
          eu nunca vi uma corrida dessas, mano
          <span aria-hidden style={{ position: 'absolute', right: 26 * k, bottom: -18 * k, borderLeft: `${22 * k}px solid transparent`, borderTop: `${20 * k}px solid #fff` }} />
        </span>
      </div>
    )
  }
  if (estilo === 'empilhado') {
    // alinhado à esquerda (fora dos botões da direita): linha pequena, a palavra forte gigante e outra pequena
    const peq: React.CSSProperties = { fontFamily: F.anton, fontWeight: 700, fontSize: fs * 0.62, color: '#fff', lineHeight: 1.05, textShadow: sombra, ...contorno(4) }
    return (
      <div className="absolute flex flex-col items-start" style={{ ...pos, left: `${(100 / 1080) * 100}%` }}>
        {emojiEm(0.8)}
        <span style={peq}>EU NUNCA TINHA</span>
        <span style={{ ...peq, fontSize: fs * 1.55, color: AMARELO, lineHeight: 0.95, ...contorno(7) }}>VISTO</span>
        <span style={peq}>UMA CORRIDA DESSAS</span>
      </div>
    )
  }
  let conteudo: React.ReactNode
  switch (estilo) {
    case 'explosao':
      conteudo = (
        <span style={{ fontFamily: F.quadrinho, fontWeight: 700, fontStyle: 'italic', fontSize: fs, lineHeight: 1, transform: 'rotate(-3deg) skewX(-6deg)',
          display: 'inline-block', textShadow: `${5 * k}px ${6 * k}px 0 #000`, ...contorno(9) }}>
          <span style={{ color: '#fff' }}>NUNCA </span><span style={{ color: AMARELO, fontSize: fs * 1.12 }}>VI</span>
        </span>
      )
      break
    case 'uma_palavra':
      conteudo = <span style={{ fontFamily: F.montserrat, fontWeight: 900, fontSize: fs, color: '#fff', lineHeight: 1, letterSpacing: '0.01em', textShadow: sombra, ...contorno(8) }}>NUNCA</span>
      break
    case 'minimalista':
      conteudo = (
        <span style={{ fontFamily: F.tiktok, fontWeight: 800, fontSize: fs, color: '#fff', lineHeight: 1.2, textShadow: `0 ${2 * k}px ${8 * k}px rgba(0,0,0,.8)` }}>
          eu nunca vi <span style={{ opacity: 0.6 }}>isso</span>
        </span>
      )
      break
    case 'revelar':
      // frase em 2 linhas: o que já foi dito fica branco, a palavra de agora amarela, o resto ainda apagado
      conteudo = (
        <span style={{ fontFamily: F.poppins, fontWeight: 800, fontSize: fs, lineHeight: 1.25, textShadow: sombra, ...contorno(5) }}>
          <span style={{ color: '#fff' }}>EU </span><span style={{ color: AMARELO }}>NUNCA</span>
          <span style={{ color: 'rgba(255,255,255,.42)' }}> VI UMA<br />CORRIDA DESSAS</span>
        </span>
      )
      break
    case 'marca_texto':
      conteudo = (
        <span style={{ fontFamily: F.poppins, fontWeight: 900, fontSize: fs, lineHeight: 1.15, color: '#fff', textShadow: sombra, ...contorno(5) }}>
          EU <span style={{ background: AMARELO, color: '#111', WebkitTextStroke: 0, textShadow: 'none', padding: `0 ${12 * k}px`, borderRadius: 8 * k }}>NUNCA</span> VI
        </span>
      )
      break
    case 'neon': {
      const brilho = (c: string) => `0 0 ${6 * k}px ${c}, 0 0 ${16 * k}px ${c}, 0 0 ${30 * k}px ${c}`
      conteudo = (
        <span style={{ fontFamily: F.tiktok, fontWeight: 800, fontSize: fs, lineHeight: 1.1, color: '#fff' }}>
          <span style={{ textShadow: brilho('#22E3FF') }}>EU </span>
          <span style={{ textShadow: brilho('#FF3EA5') }}>NUNCA </span>
          <span style={{ textShadow: brilho('#22E3FF') }}>VI</span>
        </span>
      )
      break
    }
    case 'editorial':
      conteudo = (
        <span style={{ fontFamily: F.inter, fontWeight: 500, fontSize: fs, lineHeight: 1.2, color: '#fff', textShadow: `0 ${2 * k}px ${8 * k}px rgba(0,0,0,.85)` }}>
          eu nunca vi <span style={{ fontFamily: F.serifa, fontStyle: 'italic', fontWeight: 400, fontSize: fs * 1.45, color: '#FFE7A3' }}>R$ 340</span> numa corrida
        </span>
      )
      break
    default:
      return null
  }
  return (
    <div className="absolute inset-x-0 flex flex-col items-center px-[6%] text-center" style={pos}>
      {emojiEm()}
      {conteudo}
    </div>
  )
}


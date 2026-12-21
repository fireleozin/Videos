import { useLayoutEffect, useRef, useState } from 'react'
import type React from 'react'
import type { AparenciaLegenda } from '../api/types'

// Estilos de legenda desenhados em CSS para a prévia ao vivo e para a amostra de cada cartão da escolha. Imitam o
// que o motor desenha (cortes_app/legendas.py), com as mesmas fontes (servidas em /api/fontes; sem elas, parecidas).
export const ESTILOS_LEGENDA_NOVOS = new Set(['explosao', 'uma_palavra', 'minimalista', 'revelar', 'marca_texto', 'empilhado', 'neon', 'editorial', 'conversa', 'branca'])

const VERDE = '#3EE58A'   // dinheiro (o motor pinta valor em reais de verde)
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
  explosao: 238, uma_palavra: 210, minimalista: 86, revelar: 118, marca_texto: 130, empilhado: 100, neon: 106, editorial: 74, conversa: 92, branca: 92,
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
// 1.7.2: frases neutras (servem para qualquer canal: vlog, podcast, receita...)
const PREVIA: Texto = { antes: 'EU', ativa: 'NÃO', depois: 'ACREDITEI', resto: 'NO QUE ACONTECEU', frase: ['eu não acreditei', 'R$ 340', 'no resultado'] }
const AMOSTRA: Texto = { antes: 'OLHA', ativa: 'ISSO', depois: '', resto: 'AQUI', frase: ['olha', 'isso', 'aqui'] }
// Clássico, Pulo e Ênfase: exemplos diferentes, para dar para ver a diferença no cartão
const AMOSTRA_ENFASE: Texto = { ...AMOSTRA, antes: 'GANHEI', ativa: 'R$ 300' }
// 1.7.2: fora do tipo Motorista, a ênfase mostra um número neutro (sem ganho em dinheiro)
const AMOSTRA_ENFASE_NEUTRA: Texto = { ...AMOSTRA, antes: 'NOTA', ativa: '10' }

function Conteudo({ estilo, l, k, t, amostra, emoji }: { estilo: string; l: AparenciaLegenda; k: number; t: Texto; amostra?: boolean; emoji?: boolean }) {
  const fs = (TAM[estilo] ?? TAM_ANTIGOS) * 0.62 * k * (amostra ? 1 : l.tamanho_pct / 100)
  // as cores da Aparência valem onde o motor usa (legendas.py: base = "cor", destaque/valor = "cor_destaque")
  const W = l.cor || '#FFFFFF'
  const AMARELO = l.cor_destaque || '#FFC72C'
  // emoji do lado da palavra forte, como o motor desenha
  const E = emoji ? <span aria-hidden style={{ fontSize: fs * 0.85, marginRight: fs * 0.18, WebkitTextStroke: 0, textShadow: 'none', verticalAlign: '-0.05em' }}>💰</span> : null
  const contorno = (px: number, cor = '#000') => ({ WebkitTextStroke: `${Math.max(1, px * k)}px ${cor}`, paintOrder: 'stroke fill' as const })
  const sombra = `0 ${4 * k}px ${12 * k}px rgba(0,0,0,.55)`
  const esp = (s: string) => (s ? ` ${s}` : '')
  switch (estilo) {
    case 'conversa':
      return (
        <span className="relative inline-block" style={{ background: '#fff', color: '#141414', fontFamily: F.poppins, fontWeight: 600, fontSize: fs, lineHeight: 1.3,
          padding: `${14 * k}px ${26 * k}px`, borderRadius: 30 * k, maxWidth: amostra ? undefined : '80%', boxShadow: sombra, whiteSpace: amostra ? 'nowrap' : undefined }}>
          {amostra ? t.frase.join(' ') : 'eu não acreditei no que aconteceu'}
          <span aria-hidden style={{ position: 'absolute', right: 26 * k, bottom: -18 * k, borderLeft: `${22 * k}px solid transparent`, borderTop: `${20 * k}px solid #fff` }} />
        </span>
      )
    case 'empilhado': {
      const peq: React.CSSProperties = { fontFamily: F.anton, fontWeight: 400, fontSize: fs * 0.8, color: W, lineHeight: 1.05, textShadow: sombra, ...contorno(4) }
      return (
        <span className="flex flex-col items-start">
          {!amostra && <span style={peq}>EU NUNCA TINHA</span>}
          {amostra && <span style={{ ...peq, fontSize: fs * 1.1 }}>{t.antes}</span>}
          <span style={{ ...peq, fontSize: fs * (amostra ? 1.9 : 3), color: AMARELO, lineHeight: 0.95, whiteSpace: 'nowrap', ...contorno(7) }}>{E}{amostra ? t.ativa : 'VISTO'}</span>
          {!amostra && <span style={peq}>{t.resto}</span>}
        </span>
      )
    }
    case 'explosao':
      return (
        <span style={{ fontFamily: F.quadrinho, fontWeight: 400, fontSize: fs, lineHeight: 1, transform: 'rotate(-3deg) skewX(-4deg)', display: 'inline-block',
          whiteSpace: 'nowrap', textShadow: `${5 * k}px ${6 * k}px 0 #000`, ...contorno(9) }}>
          <span style={{ color: W }}>{amostra ? t.antes : t.ativa} </span>{E}<span style={{ color: AMARELO, fontSize: fs * 1.12 }}>{amostra ? t.ativa : t.depois}</span>
        </span>
      )
    case 'uma_palavra':
      return <span style={{ fontFamily: F.montserrat, fontWeight: 900, fontSize: fs, color: W, lineHeight: 1, letterSpacing: '0.01em', whiteSpace: 'nowrap', textShadow: sombra, ...contorno(8) }}>{E}{t.ativa}</span>
    case 'minimalista':
      return (
        <span style={{ fontFamily: F.tiktok, fontWeight: 800, fontSize: fs, color: W, lineHeight: 1.2, whiteSpace: 'nowrap', textShadow: `0 ${2 * k}px ${8 * k}px rgba(0,0,0,.8)` }}>
          {E}{amostra ? `${t.frase[0]} ${t.frase[1]}` : 'eu nunca vi'} <span style={{ opacity: 0.6 }}>{amostra ? t.frase[2] : 'isso'}</span>
        </span>
      )
    case 'branca':
      // só letra branca, grande e em caixa alta: contorno fino e sombra, sem tarja; a próxima palavra ainda invisível
      return (
        <span style={{ fontFamily: F.montserrat, fontWeight: 800, fontSize: fs, color: '#fff', lineHeight: 1.2, whiteSpace: 'nowrap', letterSpacing: '0.01em', textShadow: `0 ${3 * k}px ${5 * k}px rgba(0,0,0,.6)`, WebkitTextStroke: `${Math.max(0.8, 2.4 * k)}px rgba(0,0,0,.7)`, paintOrder: 'stroke fill' }}>
          {E}{amostra ? 'OLHA ISSO' : 'EU NÃO ACREDITEI'} <span style={{ opacity: 0 }}>{amostra ? 'AQUI' : 'NISSO'}</span>
        </span>
      )
    case 'revelar':
      // o que já foi dito fica branco, a palavra de agora amarela, o resto ainda apagado
      return (
        <span style={{ fontFamily: F.poppins, fontWeight: 800, fontSize: fs, lineHeight: 1.25, whiteSpace: amostra ? 'nowrap' : undefined, textShadow: sombra, ...contorno(5) }}>
          <span style={{ color: W }}>{t.antes} </span>{E}<span style={{ color: AMARELO }}>{t.ativa}</span>
          <span style={{ color: W, opacity: 0.42 }}>{amostra ? esp(t.resto) : <> ACREDITEI<br />NO QUE ACONTECEU</>}</span>
        </span>
      )
    case 'marca_texto':
      return (
        <span style={{ fontFamily: F.poppins, fontWeight: 900, fontSize: fs, lineHeight: 1.15, color: W, whiteSpace: 'nowrap', textShadow: sombra, ...contorno(5) }}>
          {t.antes} {E}<span style={{ background: AMARELO, color: '#111', WebkitTextStroke: 0, textShadow: 'none', padding: `0 ${12 * k}px`, borderRadius: 8 * k }}>{t.ativa}</span>{esp(t.depois)}
        </span>
      )
    case 'neon': {
      const brilho = (c: string) => `0 0 ${6 * k}px ${c}, 0 0 ${16 * k}px ${c}, 0 0 ${30 * k}px ${c}`
      return (
        <span style={{ fontFamily: F.tiktok, fontWeight: 800, fontSize: fs, lineHeight: 1.1, color: '#fff', whiteSpace: 'nowrap' }}>
          <span style={{ textShadow: brilho('#22E3FF') }}>{t.antes} </span>
          {E}<span style={{ textShadow: brilho('#FF3EA5') }}>{t.ativa}</span>
          {t.depois && <span style={{ textShadow: brilho('#22E3FF') }}> {t.depois}</span>}
        </span>
      )
    }
    case 'editorial':
      return (
        <span style={{ fontFamily: F.inter, fontWeight: 500, fontSize: fs, lineHeight: 1.2, color: W, whiteSpace: amostra ? 'nowrap' : undefined, textShadow: `0 ${2 * k}px ${8 * k}px rgba(0,0,0,.85)` }}>
          {t.frase[0]} {E}<span style={{ fontFamily: F.serifa, fontStyle: 'italic', fontWeight: 400, fontSize: fs * 1.45, color: '#FFE7A3' }}>{t.frase[1]}</span> {t.frase[2]}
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
        : estilo === 'pulo' ? { color: l.cor_destaque, display: 'inline-block', transform: 'scale(1.25) translateY(-8%)', transformOrigin: 'left center' }
          : estilo === 'enfase' && /\d/.test(t.ativa) ? { color: VERDE }
            : { color: l.cor_destaque }
  const antes: React.CSSProperties = estilo === 'karaoke' ? { color: l.cor_destaque } : estilo === 'caixa' ? { background: 'rgba(0,0,0,.62)', padding: `${4 * k}px ${14 * k}px`, borderRadius: 12 * k, WebkitTextStroke: 0 } : {}
  return (
    <span style={base}>
      <span style={antes}>{t.antes}</span> {E}<span style={ativa}>{t.ativa}</span>{esp(t.depois)}
    </span>
  )
}

/** Legenda de exemplo no estilo novo, na prévia do celular. `k` = px da tela por px do vídeo de 1080. */
export function LegendaNova({ estilo, l, k, emoji }: { estilo: string; l: AparenciaLegenda; k: number; emoji?: boolean }) {
  const pos: React.CSSProperties = { top: `${l.pos_y_pct}%`, transform: 'translateY(-50%)' }
  if (estilo === 'conversa') {
    // balão branco de quem grava (à direita) com o rabinho; a outra voz viria num balão rosa à esquerda
    return <div className="absolute inset-x-0 flex justify-end px-[9%]" style={pos}><Conteudo estilo={estilo} l={l} k={k} t={PREVIA} /></div>
  }
  if (estilo === 'empilhado') {
    // alinhado à esquerda (fora dos botões da direita)
    return (
      <div className="absolute flex flex-col items-start" style={{ ...pos, left: `${(100 / 1080) * 100}%` }}>
        <Conteudo estilo={estilo} l={l} k={k} t={PREVIA} emoji={emoji} />
      </div>
    )
  }
  return (
    <div className="absolute inset-x-0 flex flex-col items-center px-[6%] text-center" style={pos}>
      <Conteudo estilo={estilo} l={l} k={k} t={PREVIA} emoji={emoji} />
    </div>
  )
}

/** Amostra pequena do estilo (cartões da escolha da legenda): "OLHA ISSO" no estilo, num quadro escuro. Encolhe para
 *  caber na largura do cartão (nunca corta). */
export function AmostraLegenda({ estilo, l, altura = 52, motorista = false }: { estilo: string; l: AparenciaLegenda; altura?: number; motorista?: boolean }) {
  // letra com ~35% da altura do quadro (o empilhado e a explosão já crescem sozinhos)
  const alvo = altura * (estilo === 'empilhado' ? 0.22 : estilo === 'explosao' ? 0.36 : estilo === 'conversa' || estilo === 'minimalista' || estilo === 'editorial' ? 0.28 : 0.34)
  const k = alvo / ((TAM[estilo] ?? TAM_ANTIGOS) * 0.62)
  const caixa = useRef<HTMLDivElement>(null)
  const dentro = useRef<HTMLDivElement>(null)
  const [escala, setEscala] = useState(1)
  useLayoutEffect(() => {
    const c = caixa.current
    const d = dentro.current
    if (!c || !d) return
    const medir = () => {
      const w = d.scrollWidth
      const h = d.scrollHeight
      setEscala(Math.min(1, (c.clientWidth - 16) / Math.max(1, w), (altura - 6) / Math.max(1, h)))
    }
    medir()
    const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(medir) : null
    ro?.observe(c)
    document.fonts?.ready.then(medir).catch(() => {})
    return () => ro?.disconnect()
  }, [estilo, altura, motorista, l.cor, l.cor_destaque, l.contorno])
  return (
    <div ref={caixa} aria-hidden data-desenho="video" className="flex items-center justify-center overflow-hidden rounded-lg bg-[linear-gradient(160deg,#3a3f52,#14161f_75%)]"
      style={{ height: altura }}>
      <div ref={dentro} className="shrink-0" style={{ transform: `scale(${escala})` }}>
        <Conteudo estilo={estilo} l={l} k={k} t={estilo === 'enfase' ? (motorista ? AMOSTRA_ENFASE : AMOSTRA_ENFASE_NEUTRA) : AMOSTRA} amostra />
      </div>
    </div>
  )
}

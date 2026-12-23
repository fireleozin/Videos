import type React from 'react'
import { useLayoutEffect, useRef, useState } from 'react'
import type { Aparencia, AparenciaTitulo, Config, Enquadramento } from '../api/types'
import { cx } from '../lib/formato'
import { usePalco } from '../lib/tema'
import { SobreposicaoZonas } from './SobreposicaoZonas'
import { ESTILOS_LEGENDA_NOVOS, LegendaNova } from './LegendaPrevia'
import type { ElementoTela, Plataforma } from './SobreposicaoZonas'

/** Nome e @ ainda são os provisórios do app ("SEU CANAL", "@seucanal"), ou estão vazios. */
export const semNome = (nome?: string) => !nome?.trim() || /^seu canal$/i.test(nome.trim())
export const semArroba = (arroba?: string) => !arroba?.trim() || /^@?seucanal$/i.test(arroba.trim())
export const ehProvisorio = (nome?: string, arroba?: string) => semNome(nome) || semArroba(arroba)

/** A aparência como a prévia deve mostrar: nome e @ do canal (Configurações › Canal; 1.7.2: de cada canal) e,
 *  com o nome ainda provisório, sem a identidade (para não parecer definitiva). */
export function aparenciaDaPrevia(a: Aparencia, ident?: { nome?: string; arroba?: string } | null, config?: Config): Aparencia {
  const nome = ident?.nome ?? config?.nome_canal ?? a.identidade.nome
  const arroba = ident?.arroba ?? config?.arroba ?? a.identidade.arroba
  return { ...a, identidade: { ...a.identidade, nome, arroba, mostrar: a.identidade.mostrar && !ehProvisorio(nome, arroba) } }
}

// Prévia ao vivo: o estilo da Aparência desenhado em CSS sobre uma cena de exemplo. 1.7.2: cena neutra (pessoa falando
// para a câmera num cômodo); a do carro à noite só no tipo de canal Motorista de app.
// Medidas pensadas num quadro de 1080 px de largura e reduzidas para o tamanho do celular na tela.

function Pessoa({ x, escala = 1, cor = '#2d2f3d' }: { x: number; escala?: number; cor?: string }) {
  return (
    <g transform={`translate(${x} 0) scale(${escala})`}>
      <ellipse cx="0" cy="-64" rx="30" ry="36" fill={cor} />
      <rect x="-12" y="-34" width="24" height="18" fill={cor} />
      <path d="M-70 140 L-66 30 Q-60 -18 0 -20 Q60 -18 66 30 L70 140 Z" fill={cor} />
    </g>
  )
}

function Cena({ modo, carro }: { modo: Enquadramento; carro: boolean }) {
  // carro: para-brisa com estrada noturna em cima, painel e pessoa(s); senão: parede, janela e luminária
  const fundo = !carro ? (
    <>
      <defs>
        <linearGradient id="pc-parede" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#2a2633" />
          <stop offset="1" stopColor="#14131a" />
        </linearGradient>
        <linearGradient id="pc-ceu" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#7fa6c9" />
          <stop offset="1" stopColor="#e9c49a" />
        </linearGradient>
        <radialGradient id="pc-luz" cx=".28" cy=".3" r=".55">
          <stop offset="0" stopColor="#ffd9a0" stopOpacity=".32" />
          <stop offset="1" stopColor="#ffd9a0" stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect width="360" height="640" fill="url(#pc-parede)" />
      <rect x="214" y="70" width="112" height="150" rx="6" fill="url(#pc-ceu)" opacity=".75" />
      <path d="M270 70 L270 220 M214 145 L326 145" stroke="#2a2633" strokeWidth="6" />
      <path d="M36 96 L84 96 L74 132 L46 132 Z" fill="#e8b66a" opacity=".8" />
      <rect x="58" y="132" width="4" height="120" fill="#3a3544" />
      <rect x="0" y="470" width="360" height="170" fill="#1c1a22" />
      <rect width="360" height="640" fill="url(#pc-luz)" />
    </>
  ) : (
    <>
      <defs>
        <linearGradient id="pc-ceu" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#1a2246" />
          <stop offset="1" stopColor="#d9704a" stopOpacity=".7" />
        </linearGradient>
        <radialGradient id="pc-luz" cx=".7" cy=".35" r=".6">
          <stop offset="0" stopColor="#ffb86b" stopOpacity=".35" />
          <stop offset="1" stopColor="#ffb86b" stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect width="360" height="640" fill="#0d0e14" />
      <path d="M20 40 L340 40 L360 300 L0 300 Z" fill="url(#pc-ceu)" />
      <path d="M150 300 L210 300 L330 300 Z" fill="#000" />
      <circle cx="260" cy="150" r="22" fill="#ffcf8a" opacity=".55" />
      <rect width="360" height="640" fill="url(#pc-luz)" />
    </>
  )
  if (modo === 'duplo')
    return (
      <svg viewBox="0 0 360 640" preserveAspectRatio="xMidYMid slice" className="absolute inset-0 h-full w-full">
        {fundo}
        <g transform="translate(0 316)"><Pessoa x={180} escala={1.5} cor="#30323f" /></g>
        <rect y="319" width="360" height="2" fill="#000" />
        <rect y="320" width="360" height="320" fill="#11131b" />
        <path d="M0 320 L360 320 L360 400 L0 470 Z" fill="#3a2f45" opacity=".6" />
        <g transform="translate(0 640)"><Pessoa x={180} escala={1.55} cor="#3b3446" /></g>
      </svg>
    )
  if (modo === 'cinema')
    return (
      <svg viewBox="0 0 360 640" preserveAspectRatio="xMidYMid slice" className="absolute inset-0 h-full w-full">
        <defs>
          <filter id="pc-desf"><feGaussianBlur stdDeviation="14" /></filter>
        </defs>
        <g filter="url(#pc-desf)" opacity=".8">{fundo}<g transform="translate(0 640)"><Pessoa x={110} escala={2.4} /></g></g>
        <rect y="218" width="360" height="203" fill="#0d0e14" />
        <svg x="0" y="218" width="360" height="203" viewBox="0 0 360 203" preserveAspectRatio="xMidYMid slice">
          <rect width="360" height="203" fill="#141622" />
          {carro ? <path d="M10 6 L350 6 L360 110 L0 110 Z" fill="url(#pc-ceu)" /> : <rect x="230" y="14" width="90" height="80" rx="4" fill="url(#pc-ceu)" opacity=".7" />}
          <g transform="translate(0 203)"><Pessoa x={110} escala={1.1} /><Pessoa x={262} escala={0.95} cor="#3b3446" /></g>
        </svg>
      </svg>
    )
  return (
    <svg viewBox="0 0 360 640" preserveAspectRatio="xMidYMid slice" className="absolute inset-0 h-full w-full">
      {fundo}
      {/* rosto no terço de cima/meio, como no vídeo real: a legenda (≈68% da altura) fica no peito, não no rosto.
          O encosto do banco e o painel (a curva escura embaixo) são só da cena do carro (1.7.4) */}
      {carro && <rect x="96" y="150" width="168" height="240" rx="60" fill="#1a1b24" />}
      <g transform="translate(0 420)"><Pessoa x={180} escala={modo === 'rosto' ? 2.6 : 2.2} cor={carro ? undefined : '#3a3d50'} /></g>
      {carro && <path d="M0 560 Q180 520 360 560 L360 640 L0 640 Z" fill="#06070b" opacity=".85" />}
    </svg>
  )
}

function rgba(hex: string, opacidadePct: number) {
  const h = hex.replace('#', '')
  const n = parseInt(h.length === 3 ? h.split('').map((c) => c + c).join('') : h.slice(0, 6), 16)
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${opacidadePct / 100})`
}
const peso = (fonte: string) => (/black/i.test(fonte) ? 900 : /bold/i.test(fonte) ? 700 : /semi/i.test(fonte) ? 600 : 800)

const AMARELO_GANCHO = '#FFC72C'      // o mesmo amarelo dos estilos novos do gancho no motor (legendas.COR_GANCHO)
// fontes do motor para cada estilo do gancho (servidas em /api/fontes); sem elas, a Barlow Condensed
const ANTON = '"Anton", "Barlow Condensed", Impact, "Arial Narrow", sans-serif'
const BEBAS = '"Bebas Neue", "Barlow Condensed", Impact, "Arial Narrow", sans-serif'

/** Palavra forte do gancho (número/valor primeiro; senão a mais longa), como o motor escolhe. */
function palavraForte(palavras: string[]): number {
  const num = palavras.findIndex((p) => /\d/.test(p))
  if (num >= 0) return num
  let k = 0
  palavras.forEach((p, i) => { if (p.replace(/[^\wÀ-ú]/g, '').length > palavras[k].replace(/[^\wÀ-ú]/g, '').length) k = i })
  return k
}
const metade = (palavras: string[]) => {
  const n = Math.max(1, Math.ceil(palavras.length / 2))
  return [palavras.slice(0, n).join(' '), palavras.slice(n).join(' ')].filter(Boolean)
}

/** O gancho no estilo escolhido (imita o que o motor desenha). `k` = px da tela por px do vídeo de 1080. */
export function TituloGancho({ t, titulo, k, estilo }: { t: AparenciaTitulo; titulo: string; k: number; estilo: string }) {
  const tam = t.tamanho_pct / 100
  const contornoPreto = (px: number) => ({ WebkitTextStroke: `${Math.max(1, px * k)}px #000`, paintOrder: 'stroke fill' as const })
  const palavras = titulo.toUpperCase().split(/\s+/).filter(Boolean)
  switch (estilo) {
    case 'palavra_destaque': {
      const forte = palavraForte(palavras)
      return (
        <span className="text-center" style={{ fontFamily: ANTON, fontWeight: 400, fontSize: 96 * k * tam, lineHeight: 1.02, color: '#fff', ...contornoPreto(9),
          textShadow: `0 ${4 * k}px 0 #000` }}>
          {palavras.map((p, i) => <span key={i} style={{ color: i === forte ? AMARELO_GANCHO : '#fff' }}>{p}{i < palavras.length - 1 ? ' ' : ''}</span>)}
        </span>
      )
    }
    case 'contorno_gigante': {
      const [a, b] = metade(palavras)
      return (
        <span className="flex flex-col items-center text-center" style={{ fontFamily: ANTON, fontWeight: 400, lineHeight: 0.98, color: '#fff', ...contornoPreto(13) }}>
          <span style={{ fontSize: 128 * k * tam }}>{a}</span>
          {b && <span style={{ fontSize: 88 * k * tam }}>{b}</span>}
        </span>
      )
    }
    case 'fita': {
      const [a, b] = metade(palavras)
      const faixa = (txt: string, fundo: string, cor: string, giro: number) => (
        <span style={{ display: 'inline-block', background: fundo, color: cor, padding: `${4 * k}px ${26 * k}px`, transform: `rotate(${giro}deg)`,
          fontFamily: BEBAS, fontWeight: 400, fontSize: 78 * k * tam, lineHeight: 1.1, letterSpacing: '0.02em', whiteSpace: 'nowrap' }}>{txt}</span>
      )
      return <span className="flex flex-col items-center" style={{ gap: 8 * k }}>{faixa(a, '#111', '#fff', -3)}{b && faixa(b, AMARELO_GANCHO, '#111', -3)}</span>
    }
    case 'pergunta':
      return (
        <span className="text-center" style={{ background: '#fff', color: '#141414', fontWeight: 800, fontSize: 56 * k * tam, lineHeight: 1.2,
          padding: `${18 * k}px ${30 * k}px`, borderRadius: 30 * k, boxShadow: `0 ${8 * k}px ${24 * k}px rgba(0,0,0,.45)` }}>{titulo}</span>
      )
    case 'noticia': {
      const [a, b] = metade(palavras)
      return (
        <span className="flex w-full flex-col items-start" style={{ gap: 6 * k }}>
          <span style={{ background: '#E5243B', color: '#fff', fontWeight: 900, fontSize: 40 * k * tam, padding: `${2 * k}px ${16 * k}px`, letterSpacing: '0.06em' }}>
            {(t.rotulo_noticia || 'URGENTE').toUpperCase().slice(0, 18)}
          </span>
          <span className="w-full text-left" style={{ background: 'rgba(12,12,14,.92)', fontWeight: 900, fontSize: 70 * k * tam, lineHeight: 1.08,
            padding: `${10 * k}px ${20 * k}px`, borderLeft: `${8 * k}px solid #E5243B` }}>
            <span className="block" style={{ color: '#fff' }}>{a}</span>
            {b && <span className="block" style={{ color: AMARELO_GANCHO }}>{b}</span>}
          </span>
        </span>
      )
    }
    default:     // "atual": caixa colorida
      return (
        <span className="text-center" style={{
          color: t.cor, fontWeight: peso(t.fonte), fontSize: 62 * k * tam,
          lineHeight: 1.18 * (t.espacamento_pct / 100), padding: `${14 * k}px ${26 * k}px`, borderRadius: 18 * k,
          background: t.fundo.mostrar ? rgba(t.fundo.cor, t.fundo.opacidade_pct) : 'transparent',
          boxDecorationBreak: 'clone', WebkitBoxDecorationBreak: 'clone',
          textShadow: t.fundo.mostrar ? undefined : `0 ${3 * k}px ${10 * k}px rgba(0,0,0,.7)`,
        }}>{titulo}</span>
      )
  }
}

/** Onde cada coisa da prévia fica no vídeo de 1080×1920 (aproximado), para o aviso das áreas cobertas pelas redes.
 *  Só entra o que a pessoa consegue mudar (gancho, legenda, identidade), com o jeito de resolver. O pop-up e os
 *  selos o motor já põe fora das áreas das redes. */
export function elementosDaPrevia(a: Aparencia, estiloGancho: string): (ElementoTela & { como: string })[] {
  const W = 1080
  const H = 1920
  const out: (ElementoTela & { como: string })[] = []
  const t = a.titulo
  if (t.mostrar) {
    const tam = t.tamanho_pct / 100
    const alt = estiloGancho === 'contorno_gigante' ? 250 * tam : estiloGancho === 'noticia' ? 230 * tam : estiloGancho === 'fita' ? 200 * tam
      : estiloGancho === 'palavra_destaque' ? 210 * tam : 2 * 62 * 1.18 * tam + 28
    const larg = (W * t.largura_max_pct) / 100
    const cx = (W * t.pos_x_pct) / 100
    const y0 = Math.max((H * t.pos_y_pct) / 100, 230)          // o motor nunca põe o gancho nas abas do topo
    out.push({ nome: 'o gancho', x0: cx - larg / 2, x1: cx + larg / 2, y0, y1: y0 + alt, como: 'mude a posição na aba Título' })
  }
  const l = a.legenda
  const tamL = l.tamanho_pct / 100
  const altL = 100 * tamL
  const largL = Math.min(950, Math.max(1, l.max_palavras) * 240 * tamL)
  const yL = Math.min((H * l.pos_y_pct) / 100, 1440 - altL / 2)  // o motor segura a legenda acima da descrição do post
  out.push({ nome: 'a legenda', x0: (W - largL) / 2, x1: (W + largL) / 2, y0: yL - altL / 2, y1: yL + altL / 2, como: 'suba a posição na aba Legenda' })
  if (a.identidade.mostrar) out.push({ nome: 'a identidade do canal', x0: 40, x1: 520, y0: H - 150 - 92, y1: H - 150, como: 'desligue na aba Identidade' })
  return out
}

export function PreviaCelular({
  aparencia, largura = 260, titulo, legenda = ['EU', 'NÃO', 'ACREDITEI'],
  destaque = 1, modo = 'auto', horizontal, moldura = true, className, zonas, estiloGancho, estiloLegenda, logoUrl, motorista = false,
}: {
  aparencia: Aparencia
  largura?: number
  titulo?: string
  legenda?: string[]
  destaque?: number
  modo?: Enquadramento
  horizontal?: boolean
  moldura?: boolean
  className?: string
  /** áreas cobertas pelos botões de uma rede (só no 9:16) */
  zonas?: Plataforma | null
  /** estilo do gancho já resolvido ("" no salvo = o do canal) */
  estiloGancho?: string
  /** estilo da legenda já resolvido ("" no salvo = o do canal) */
  estiloLegenda?: string
  /** 1.5: imagem da logo própria (só aparece com aparencia.logo.mostrar) */
  logoUrl?: string | null
  /** 1.7.2: canal do tipo Motorista de app: cena do carro e rótulo de corrida no pop-up */
  motorista?: boolean
}) {
  titulo ??= motorista ? 'Ela jurou que eu era o ex dela 😳' : 'Ninguém esperava esse final 😳'
  const palco = usePalco()
  const w = horizontal ? largura : largura
  const h = horizontal ? (largura * 9) / 16 : (largura * 16) / 9
  const k = (horizontal ? h : w) / 1080 // escala de "px do vídeo" para px da tela
  const { titulo: t, legenda: l, identidade: id, marca_dagua: md } = aparencia
  const palavras = legenda.slice(0, Math.max(1, l.max_palavras))
  const estiloLeg = estiloLegenda || l.estilo || 'padrao'
  // 1.6.3: o pop-up de dinheiro fica a 30% da altura, mas, como no motor (legendas._popup), nunca em cima do gancho:
  // com o gancho em 2 linhas (ou maior), ele desce para logo abaixo dele (o "card" encostava no "EX DELA")
  const refGancho = useRef<HTMLDivElement>(null)
  const refPopup = useRef<HTMLDivElement>(null)
  const [topoPopup, setTopoPopup] = useState<number | null>(null)
  const temPopup = aparencia.memes.popup_dinheiro && !horizontal
  useLayoutEffect(() => {
    const g = refGancho.current
    const pp = refPopup.current?.firstElementChild as HTMLElement | null | undefined
    if (!temPopup || !g || !pp) { setTopoPopup(null); return }
    const medir = () => {
      const base = 0.3 * h
      const fimGancho = g.offsetTop + g.offsetHeight
      const meia = pp.offsetHeight / 2
      // centro do pop-up: 30% da altura ou logo abaixo do gancho (respiro de ~20 px do vídeo), no máximo na metade
      const alvo = Math.min(0.5 * h, Math.max(base, fimGancho + 20 * k + meia))
      setTopoPopup(alvo > base + 0.5 ? alvo : null)
    }
    medir()
    const ro = new ResizeObserver(medir)
    ro.observe(g)
    ro.observe(pp)
    return () => ro.disconnect()
  }, [temPopup, h, k, titulo, t.mostrar, t.pos_y_pct, t.tamanho_pct, t.largura_max_pct, aparencia.memes.estilo_popup, estiloGancho, t.estilo])
  const contorno = l.contorno
    ? { WebkitTextStroke: `${Math.max(1, 7 * k)}px #000`, paintOrder: 'stroke fill' as const, textShadow: `0 ${4 * k}px ${10 * k}px rgba(0,0,0,.45)` }
    : { textShadow: `0 ${4 * k}px ${14 * k}px rgba(0,0,0,.7)` }

  const tela = (
    // ilha escura: o vídeo é o mesmo com o app no claro ou no escuro
    <div {...palco} className="relative overflow-hidden bg-black" style={{ width: w, height: h, borderRadius: moldura ? (horizontal ? 14 : 26) : 8 }}>
      <Cena modo={horizontal ? 'cinema' : modo} carro={motorista} />
      {md.mostrar && md.texto && (
        <div className="absolute font-bold uppercase text-white/40" style={{ top: 34 * k * 2, right: 36 * k, fontSize: 30 * k, letterSpacing: '0.04em' }}>
          {md.texto}
        </div>
      )}
      {aparencia.logo?.mostrar && logoUrl && (() => {
        // mesma conta do render (extras_corte.geometria_logo): cantos de cima, 60 px das laterais e topo em 240 px
        // (16:9: 50 px das bordas); a logo cabe num quadrado de largura_pct% da largura (16:9: da altura)
        const lg = aparencia.logo
        const lado = (Math.min(18, Math.max(6, lg.largura_pct)) / 100) * 1080 * k
        const m = (horizontal ? 50 : 60) * k
        return (
          <img src={logoUrl} alt="Logo do canal" className="pointer-events-none absolute" style={{
            top: (horizontal ? 50 : 240) * k, [lg.posicao === 'sup_esq' ? 'left' : 'right']: m, width: lado, height: lado,
            objectFit: 'contain', objectPosition: lg.posicao === 'sup_esq' ? 'left top' : 'right top',
            opacity: Math.min(85, Math.max(70, lg.opacidade_pct)) / 100,
          }} />
        )
      })()}
      {t.mostrar && titulo && (
        <div ref={refGancho} className="absolute flex justify-center" style={{ top: `${t.pos_y_pct}%`, left: `${t.pos_x_pct}%`, transform: 'translateX(-50%)', width: `${t.largura_max_pct}%` }}>
          <TituloGancho t={t} titulo={titulo} k={k} estilo={horizontal ? 'atual' : (estiloGancho ?? t.estilo ?? 'atual') || 'atual'} />
        </div>
      )}
      {horizontal ? (
        // Vídeo longo 16:9: frase inteira no terço de baixo (70 px da borda), branco em caixa preta 40%, até 2 linhas.
        <div className="absolute inset-x-0 flex justify-center" style={{ bottom: 70 * k }}>
          <span className="text-center text-white" style={{
            maxWidth: '72%', fontSize: 46 * k * (l.tamanho_pct / 100), fontWeight: 600, lineHeight: 1.3,
            background: 'rgba(0,0,0,.4)', padding: `${6 * k}px ${18 * k}px`, borderRadius: 8 * k,
            boxDecorationBreak: 'clone', WebkitBoxDecorationBreak: 'clone',
          }}>{legenda.length > 3 ? legenda.join(' ') : motorista ? 'Eu nunca vi uma corrida dessas, mano. Ela entrou já falando do ex' : 'Eu não acreditei no que aconteceu. Ela chegou já contando a história'}</span>
        </div>
      ) : ESTILOS_LEGENDA_NOVOS.has(estiloLeg) ? (
        <LegendaNova estilo={estiloLeg} l={l} k={k} emoji={!!l.emoji} />
      ) : (
      <div className="absolute inset-x-0 flex flex-wrap justify-center px-[6%] text-center" style={{ top: `${l.pos_y_pct}%`, transform: 'translateY(-50%)', gap: `0 ${30 * k}px` }}>
        {palavras.map((p, i) => {
          const estilo = estiloLeg
          const ativa = i === destaque
          // karaokê: as palavras já faladas ficam na cor de destaque; a atual está "enchendo" (metade)
          const karaoke = estilo === 'karaoke'
          // ênfase: tudo na cor normal; só a palavra forte (número, "nunca", "nada"…) fica na cor de destaque
          const forte = /\d|^(nunca|nada|tudo|muito|absurdo|louco|caraca|meta|dinheiro|mil|reais)$/i.test(p)
          const cor = estilo === 'enfase' ? (forte ? l.cor_destaque : l.cor)
            : karaoke ? (i < destaque ? l.cor_destaque : l.cor) : ativa ? l.cor_destaque : l.cor
          return (
            <span key={i} className="inline-flex items-center">
            {/* emoji do lado da palavra forte, como o motor desenha */}
            {l.emoji && ativa && <span aria-hidden style={{ fontSize: 80 * k * (l.tamanho_pct / 100), marginRight: 14 * k, lineHeight: 1 }}>😳</span>}
            <span style={{
              color: cor, fontWeight: 900, fontSize: 96 * k * (l.tamanho_pct / 100),
              lineHeight: 1.05, textTransform: 'uppercase', display: 'inline-block',
              ...(estilo === 'caixa' ? { background: 'rgba(0,0,0,.62)', padding: `${6 * k}px ${16 * k}px`, borderRadius: 12 * k, textShadow: 'none' } : contorno),
              ...(karaoke && ativa ? {
                backgroundImage: `linear-gradient(90deg, ${l.cor_destaque} 55%, ${l.cor} 55%)`, WebkitBackgroundClip: 'text', backgroundClip: 'text', color: 'transparent',
              } : {}),
              transform: estilo === 'pulo' && ativa ? 'scale(1.1)' : undefined,
            }}>{p}</span>
            </span>
          )
        })}
      </div>
      )}
      {temPopup && (
        <div ref={refPopup} className="pointer-events-none absolute inset-0">
          <PopupPrevia estilo={aparencia.memes.estilo_popup ?? 'classico'} k={k} top={topoPopup != null ? `${topoPopup}px` : '30%'} motorista={motorista} />
        </div>
      )}
      {id.mostrar && !horizontal && (
        <div className="absolute flex items-center" style={{ left: 40 * k, bottom: 150 * k, gap: 18 * k }}>
          <div className="shrink-0 overflow-hidden rounded-full border-white bg-primario" style={{ width: 92 * k, height: 92 * k, borderWidth: 4 * k }}>
            {id.avatar_url ? <img src={id.avatar_url} alt="" className="h-full w-full object-cover" /> : (
              <div className="flex h-full w-full items-center justify-center font-bold text-primario-texto" style={{ fontSize: 40 * k }}>{(id.nome || 'S').slice(0, 1)}</div>
            )}
          </div>
          <div className="leading-tight text-white" style={{ textShadow: '0 1px 4px rgba(0,0,0,.8)' }}>
            <div className="font-bold" style={{ fontSize: 36 * k }}>{id.nome || 'Seu canal'}</div>
            <div className="text-white/80" style={{ fontSize: 30 * k }}>{id.arroba || '@seucanal'}</div>
          </div>
        </div>
      )}
      {/* 1.6.2 (R4): barra de progresso (a prévia mostra o vídeo em 40%); só nos vídeos em pé */}
      {aparencia.barra_progresso?.mostrar && !horizontal && (
        <div aria-hidden className="absolute inset-x-0" style={{ [aparencia.barra_progresso.posicao === 'topo' ? 'top' : 'bottom']: 0, height: Math.max(2, 16 * k), background: 'rgba(0,0,0,.45)' }}>
          <div className="h-full" style={{ width: '40%', background: aparencia.barra_progresso.cor || '#F5C518' }} />
        </div>
      )}
      {zonas && !horizontal && <SobreposicaoZonas plataforma={zonas} />}
    </div>
  )
  if (!moldura) return <div className={className}>{tela}</div>
  return (
    <div className={cx('relative inline-block rounded-[34px] border border-linha2 bg-[#05060a] p-[7px] shadow-celular', horizontal && 'rounded-[22px]', className)}>
      {tela}
      {!horizontal && <div className="absolute left-1/2 top-[13px] h-[5px] w-[54px] -translate-x-1/2 rounded-full bg-black/80" />}
    </div>
  )
}


/** Pop-up de dinheiro na prévia, no estilo escolhido (imita o que legendas._desenho_popup desenha no vídeo). */
function PopupPrevia({ estilo, k, top, motorista = false }: { estilo: string; k: number; top: string; motorista?: boolean }) {
  // como o motor (legendas._popup): no meio, a 30% da altura (acima da cabeça, longe da legenda e dos botões)
  const base: React.CSSProperties = { position: 'absolute', left: '50%', top, translate: '-50% -50%', fontWeight: 900, lineHeight: 1.05, whiteSpace: 'nowrap' }
  const f = 64 * k
  const sombra = `0 ${6 * k}px ${18 * k}px rgba(0,0,0,.45)`
  // fora do canal de motorista o valor pode ser gasto: sem “+” de ganho (o “!” do Clássico e do Adesivo é do motor)
  const ganho = motorista ? '+ R$ 300' : 'R$ 300'
  const viva = 'R$ 300!'
  switch (estilo) {
    case 'etiqueta':
      return <div style={{ ...base, transform: 'rotate(3deg)', fontSize: f * 0.95, color: '#05301A', background: '#2BE07A',
        padding: `${6 * k}px ${26 * k}px`, borderRadius: 999, boxShadow: sombra }}>{ganho}</div>
    case 'card':
      return (
        <div style={{ ...base, right: 50 * k, background: '#141615', border: `${2 * k}px solid rgba(62,229,138,.6)`, borderRadius: 22 * k,
          padding: `${14 * k}px ${30 * k}px`, boxShadow: `0 ${8 * k}px ${26 * k}px rgba(0,0,0,.6)`, textAlign: 'center' }}>
          {motorista && <div style={{ fontSize: f * 0.4, color: '#C4CAC7', fontWeight: 700, letterSpacing: f * 0.04 }}>GANHO DA CORRIDA</div>}
          <div style={{ fontSize: f * 1.15, color: '#3EE58A' }}>R$ 300,00</div>
        </div>
      )
    case 'neon':
      return <div style={{ ...base, fontSize: f * 1.5, color: '#EFFFF4', WebkitTextStroke: `${1.5 * k}px #13A851`, paintOrder: 'stroke fill',
        textShadow: `0 0 ${6 * k}px #3BFF8C, 0 0 ${16 * k}px #3BFF8C, 0 0 ${30 * k}px #3BFF8C, 0 0 ${52 * k}px rgba(59,255,140,.8)` }}>R$ 300</div>
    case 'adesivo':
      return <div style={{ ...base, transform: 'rotate(6deg)', fontSize: f, color: '#000', background: '#FFC72C',
        border: `${4 * k}px solid #000`, padding: `${4 * k}px ${20 * k}px`, borderRadius: 18 * k, boxShadow: `${6 * k}px ${8 * k}px 0 #000` }}>{viva}</div>
    case 'balao':
      return (
        <div style={{ ...base, fontSize: f * 0.95, color: '#141414', background: '#fff', padding: `${8 * k}px ${26 * k}px`, borderRadius: 26 * k, boxShadow: sombra }}>
          R$ 300
          <span style={{ position: 'absolute', left: '18%', bottom: -16 * k, width: 0, height: 0, borderLeft: `${22 * k}px solid transparent`,
            borderRight: `${2 * k}px solid transparent`, borderTop: `${18 * k}px solid #fff` }} />
        </div>
      )
    case 'contorno':
      return <div style={{ ...base, transform: 'rotate(3deg)', fontSize: f * 1.35, color: '#fff', WebkitTextStroke: `${6 * k}px #000`,
        paintOrder: 'stroke fill', textShadow: `${3 * k}px ${3 * k}px 0 #000` }}>R$ 300</div>
    case 'vidro':
      return <div style={{ ...base, fontSize: f * 0.85, color: '#fff', background: 'rgba(16,16,16,.72)', border: `${2 * k}px solid rgba(255,255,255,.25)`,
        padding: `${8 * k}px ${28 * k}px`, borderRadius: 999, backdropFilter: 'blur(6px)' }}>R$ 300</div>
    default:   // clássico
      return <div style={{ ...base, transform: 'rotate(4deg)', fontSize: f, color: '#0b2a12', background: '#5CF08B',
        padding: `${4 * k}px ${18 * k}px`, borderRadius: 14 * k, boxShadow: sombra }}>{viva}</div>
  }
}

// As peças que se clicam na linha do tempo. Sem função por propriedade: quem ouve o clique é a linha inteira (data-chave e
// data-alca), então uma peça só é redesenhada quando ela mesma muda.
import { memo, useLayoutEffect, useRef } from 'react'
import {
  Clapperboard, CloudOff, Droplets, EyeOff, FastForward, Flame, Gauge, Hourglass, Image, Laugh, Mic, Music, Repeat, Scissors, Shuffle, Snowflake, Type, Vibrate, Volume2, ZoomIn,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { Item } from '../../../api/tiposDestaq'
import { cx } from '../../../lib/formato'
import { duracao, ehNarracao, fraseNaoBaixou, plural } from '../nomes'
import { desenharOnda, pincel } from './desenho'
import type { CorDoTema } from './desenho'

export type FaixaPeca = 'narracao' | 'texto' | 'efeito' | 'midia' | 'musica'
export const ICONE_ITEM: Record<string, LucideIcon> = {
  texto: Type, zoom: ZoomIn, tremor: Vibrate, congelar: Snowflake, velocidade: Gauge, acelerado: FastForward, replay: Repeat, transicao: Shuffle, raiva: Flame,
  continua: Clapperboard, video: Laugh, imagem: Image, som: Volume2, musica: Music, narracao: Mic, desfoque: Droplets,
}
export const iconeDe = (i: Item) => (ehNarracao(i) ? 'narracao' : i.tipo === 'midia' ? i.midia ?? 'video' : i.tipo === 'velocidade' && (i.velocidade ?? 0.5) > 1 ? 'acelerado' : i.tipo)
const COR: Record<FaixaPeca, string> = {
  narracao: 'border-tl-fala bg-tl-fala/45 [&_svg]:text-texto2',
  texto: 'border-tl-texto/60 bg-tl-texto/25 [&_svg]:text-tl-texto', efeito: 'border-tl-efeito/60 bg-tl-efeito/25 [&_svg]:text-tl-efeito',
  midia: 'border-tl-meme/60 bg-tl-meme/25 [&_svg]:text-tl-meme', musica: 'border-tl-musica/60 bg-tl-musica/25 [&_svg]:text-tl-musica',
}

/** Alça de aparar. Numa peça estreita ela vai para fora, senão não sobraria onde pegar para arrastar. */
function Alca({ lado, fora, dedo, forte }: { lado: 'ini' | 'fim'; fora: boolean; dedo: boolean; forte: boolean }) {
  const larg = dedo ? 24 : 9, ini = lado === 'ini'
  return (
    <span data-alca={lado} aria-hidden className={cx('absolute inset-y-0 z-[1] flex cursor-ew-resize', ini === fora ? 'justify-end' : 'justify-start', !forte && 'opacity-0 group-hover:opacity-100')}
      style={{ width: larg, [ini ? 'left' : 'right']: fora ? -larg : 0 }}>
      <span className={cx('flex h-full items-center justify-center', dedo ? 'w-3' : 'w-[9px]', forte && 'bg-primario-borda', ini ? 'rounded-l-[5px]' : 'rounded-r-[5px]')}>
        <span className={cx('h-1/2 max-h-4 w-0.5 rounded-full', forte ? 'bg-fundo' : 'bg-texto2')} />
      </span>
    </span>
  )
}

/** A onda da narração, só no pedaço dela que está perto da vista. */
function OndaDaPeca({ picos, comeco, x, w, h, de, ate, pxs, cor }: { picos: Uint8Array; comeco: number; x: number; w: number; h: number; de: number; ate: number; pxs: number; cor: CorDoTema }) {
  const c = useRef<HTMLCanvasElement>(null), a = Math.max(0, de - x), larg = Math.min(w, ate - x) - a
  useLayoutEffect(() => {
    const g = larg > 0 ? pincel(c.current, larg, h) : null
    if (g) desenharOnda(g, { picos, de: comeco + a / pxs, larg, alt: h, pxs, cor })
  }, [picos, comeco, a, larg, h, pxs, cor])
  // aparando o começo, a peça anda e a onda fica no lugar
  return larg > 0 ? <span className="pointer-events-none absolute inset-0 overflow-hidden rounded-[5px]" aria-hidden><canvas ref={c} data-onda className="absolute top-0" style={{ left: a, transform: 'translateX(var(--anda, 0px))' }} /></span> : null
}

export const Peca = memo(function Peca({ chave, faixa, icone, nome, aria, x, w, y, h, escolhido, tab, desligado, esperando, falhou, dica, dedo, lado, rot, onda, tapa, curto }: {
  /** peça estreita: só a palavra que diz qual é ("placa"); o desenho já diz que é borrão */
  curto?: string
  /** px do fim da peça que a marca do borrão ocupa: o nome para antes dela */
  tapa: number
  /** no lugar da explicação de sempre (borrão que segue o alvo) */
  dica?: string
  /** narração: a onda e a janela da linha que está desenhada */
  onda?: { picos: Uint8Array; comeco: number; de: number; ate: number; pxs: number; cor: CorDoTema }
  /** largura da coluna de nomes: o nome da peça comprida para ao lado dela enquanto rola */
  rot: number
  /** px livres até a próxima peça da mesma fila */
  lado: number
  chave: string; faixa: FaixaPeca; icone: string; nome: string; aria: string; x: number; w: number; y: number; h: number
  escolhido: boolean; tab: boolean; desligado: boolean; esperando: boolean; /** o arquivo não baixou */ falhou: boolean; dedo: boolean
}) {
  const Icone = desligado ? EyeOff : ICONE_ITEM[icone] ?? Type
  const fora = w < (dedo ? 76 : 32), livre = w - tapa
  return (
    <div role="button" data-chave={chave} tabIndex={tab ? 0 : -1} aria-pressed={escolhido} aria-label={aria} title={dedo ? undefined : dica ? dica : esperando ? `${nome} (esperando o arquivo)` : falhou ? fraseNaoBaixou(nome) : nome}
      className={cx('group absolute flex cursor-grab select-none items-center rounded-md border text-[12px] font-medium leading-none text-texto', COR[faixa],
        escolhido ? 'z-[6] !border-primario-borda shadow-[0_0_0_1px_rgb(var(--primario-borda))]' : 'hover:brightness-110',
        desligado && 'border-dashed opacity-60', esperando && 'border-dashed !border-atencao', falhou && 'border-dashed !border-erro')}
      style={{ left: x, width: w, top: y, height: h, touchAction: escolhido ? 'none' : undefined }}>
      {onda && <OndaDaPeca {...onda} x={x} w={w} h={h - 2} />}
      <span className={cx('pointer-events-none relative flex min-w-0 items-center gap-1 overflow-hidden', onda && '!gap-0 [&>*]:bg-tl-fundo/80 [&>span]:px-1 [&>span]:py-px [&>svg]:rounded-l [&>svg]:py-px', w > 240 ? 'sticky max-w-[220px]' : 'flex-1')} style={{ left: w > 240 ? rot : undefined, marginRight: tapa || undefined, paddingLeft: escolhido && !fora ? (dedo ? 17 : 13) : w < 26 ? 2 : 6, paddingRight: escolhido && !fora ? (dedo ? 15 : 11) : 2 }}>
        {w >= 18 && (esperando ? <Hourglass className="h-3.5 w-3.5 shrink-0 !text-atencao" aria-hidden /> : falhou ? <CloudOff className="h-3.5 w-3.5 shrink-0 !text-erro" aria-hidden /> : <Icone className="h-3.5 w-3.5 shrink-0" aria-hidden />)}
        {(livre >= 64 || (livre >= 40 && lado <= 44)) && <span className="truncate leading-4 first-letter:uppercase">{curto && livre < 130 ? curto : nome}</span>}
      </span>
      {/* o nome ao lado é parte da peça: escolhe e arrasta. No dedo, a peça fina ganha lugar de toque até 44 px */}
      {w < 64 && (lado > 44 || (dedo && w < 44 && lado > 5)) && <span aria-hidden data-nome-ao-lado className="absolute left-full h-full truncate text-texto2" style={{ lineHeight: `${h - 2}px`, paddingLeft: escolhido && fora ? (dedo ? 18 : 14) : 5, minWidth: dedo ? Math.min(46 - w, lado - 5) : undefined, maxWidth: lado - 5 }}>{lado > 44 && nome}</span>}
      {(escolhido || (!dedo && !fora)) && <><Alca lado="ini" fora={fora} dedo={dedo} forte={escolhido} /><Alca lado="fim" fora={fora} dedo={dedo} forte={escolhido} /></>}
    </div>
  )
})

/** Moldura do pedaço de vídeo: as miniaturas ficam no canvas de baixo. */
export const PecaVideo = memo(function PecaVideo({ chave, nome, aria, x, w, h, escolhido, tab, sumiu, dedo, rot, tapaIni, tapaFim }: {
  rot: number
  /** px de cada ponta cobertos pela tesoura do corte, na faixa baixa: o nome fica entre elas */
  tapaIni: number; tapaFim: number
  chave: string; nome: string; aria: string; x: number; w: number; h: number; escolhido: boolean; tab: boolean; sumiu: boolean; dedo: boolean
}) {
  const fora = w < (dedo ? 76 : 32), alca = escolhido && !fora ? (dedo ? 15 : 12) : 3, ini = Math.max(alca, tapaIni), fim = Math.max(alca, tapaFim)
  return (
    <div role="button" data-chave={chave} tabIndex={tab ? 0 : -1} aria-pressed={escolhido} aria-label={aria} title={dedo ? undefined : nome}
      className={cx('group absolute top-0 flex cursor-pointer items-start select-none overflow-visible rounded-md border data-[arrastando]:z-[8] data-[arrastando]:bg-painel3 data-[arrastando]:opacity-90',
        escolhido ? 'z-[6] border-primario-borda shadow-[0_0_0_1px_rgb(var(--primario-borda))]' : 'border-linha2 hover:border-contorno')}
      style={{ left: x, width: Math.max(w, 3), height: h, touchAction: escolhido ? 'none' : undefined }}>
      {w - tapaIni - tapaFim > 34 && (
        <span className={cx('pointer-events-none sticky mt-[3px] flex items-center rounded bg-fundo/80 px-1 text-[12px] font-medium leading-4', sumiu ? 'text-atencao' : 'text-texto')}
          style={{ left: rot + 3, marginLeft: ini, maxWidth: w - ini - fim }}>
          <span className="truncate">{sumiu ? `${nome} (não achei o arquivo)` : nome}</span>
        </span>
      )}
      {(escolhido || (!dedo && !fora)) && <><Alca lado="ini" fora={fora} dedo={dedo} forte={escolhido} /><Alca lado="fim" fora={fora} dedo={dedo} forte={escolhido} /></>}
    </div>
  )
})

/** "Cortado 12 s", na emenda. */
export const PecaCorte = memo(function PecaCorte({ chave, x, w, y, h, curta, n, segundos, escolhido, tab }: {
  chave: string; x: number; w: number; y: number; h: number; curta: boolean; n: number; segundos: number; escolhido: boolean; tab: boolean
}) {
  const texto = n > 1 ? plural(n, 'corte', 'cortes') : `Cortado ${duracao(segundos)}`
  return (
    <div role="button" data-chave={chave} tabIndex={tab ? 0 : -1} aria-pressed={escolhido} aria-label={n > 1 ? `${texto} bem perto, ${duracao(segundos)} no total` : texto} title={`${texto}. Clique para devolver`}
      className={cx('absolute z-[5] flex cursor-pointer select-none items-center justify-center gap-1 whitespace-nowrap rounded-full border bg-painel text-[12px] font-medium leading-none text-texto before:absolute before:-inset-x-1 before:-inset-y-1 before:content-[""]',
        escolhido ? 'z-[7] border-primario-borda shadow-[0_0_0_1px_rgb(var(--primario-borda))]' : 'border-contorno hover:bg-painel3')}
      style={{ left: x, width: w, top: y, height: h }}>
      {n > 1 ? <span className="num">{n}</span> : <Scissors className="h-3 w-3 shrink-0 text-texto2" aria-hidden />}
      {!curta && <span className="num">{texto}</span>}
    </div>
  )
})

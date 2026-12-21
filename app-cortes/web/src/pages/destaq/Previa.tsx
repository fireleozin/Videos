// A prévia: o vídeo já cortado, com a legenda de verdade por cima, efeitos aproximados, memes, sons e música. Tudo que anda
// a cada quadro mexe direto na página; o React só entra quando o projeto muda.
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Loader2 } from 'lucide-react'
import { MOCK } from '../../api/client'
import { AssAoVivo } from '../../components/AssAoVivo'
import type { ControleAss } from '../../components/AssAoVivo'
import { SobreposicaoZonas } from '../../components/SobreposicaoZonas'
import { Botao } from '../../components/ui'
import { cx } from '../../lib/formato'
import { useGuardado } from '../../lib/guardado'
import { janelaDaMusica, janelaFinal, paraFinal } from '../../lib/destaq/edl.ts'
import { useEditor } from './editor'
import { useArquivosDasMusicas, useArquivosDosItens } from './previa/acervoPrevia'
import { ApontarPlaca } from './previa/ApontarPlaca'
import { BarraPrevia } from './previa/BarraPrevia'
import { CamadaMidia } from './previa/CamadaMidia'
import { CamadaToque } from './previa/CamadaToque'
import { CamadaVideo } from './previa/CamadaVideo'
import { fontesDoAss } from './previa/fontes.ts'
import { Mistura, ganhoDe, juntarFalas } from './previa/mistura'
import type { MusicaMarcada, SomMarcado } from './previa/mistura'
import { BarraMomento, QuadroMomento, useMomento } from './previa/Momento'
import { useLegenda } from './previa/useLegenda'
import { usePlayer } from './previa/usePlayer'
import type { PlayerEditor } from './previa/usePlayer'
import './previa/previa.css'

export function Previa() {
  const ed = useEditor()
  const { projeto, relogio, largura, momento } = ed
  const vertical = projeto.formato === 'vertical'
  const p = usePlayer()
  const arquivos = useArquivosDosItens(projeto.itens)
  const { ass, trocarAqui } = useLegenda(ed.id, projeto.rev, ed.fala, ed.pendentes)
  const fontes = useMemo(() => fontesDoAss(ass), [ass])
  const legenda = useRef<ControleAss>(null)
  const [volume, setVolume] = useGuardado('destaq-volume', 100)
  const [zonas, setZonas] = useGuardado('destaq-zonas', false)
  const [conflito, setConflito] = useState('')
  const [cheia, setCheia] = useTelaCheia()
  const m = useMomento()
  useSons(p, arquivos)
  useEffect(() => { p.player.current?.volume(volume / 100) }, [volume, p.player])
  // com o momento aberto, Espaço e K tocam o vídeo dele, e não o que está por baixo
  const alternarMomento = m?.alternar
  useEffect(() => (momento ? relogio.assinarEstado((v) => { if (v) { relogio.pausar(); alternarMomento?.() } }) : undefined), [momento, relogio, alternarMomento])

  const quadro = useRef<HTMLDivElement>(null)
  const [tam, setTam] = useState({ l: 0, a: 0 })
  useEffect(() => {
    const o = new ResizeObserver(([e]) => { const l = Math.round(e.contentRect.width), a = Math.round(e.contentRect.height); setTam((x) => (x.l === l && x.a === a ? x : { l, a })) })
    if (quadro.current) o.observe(quadro.current)
    return () => o.disconnect()
  }, [])

  return (
    <div className="dc-previa" data-cheia={cheia || undefined}>
      <div className="dc-tela relative flex min-h-0 flex-1 items-center justify-center p-2 max-[999px]:flex-none max-[999px]:p-0">
        <div ref={quadro} className={cx('dc-quadro dc-palco', largura !== 'celular' && 'rounded-lg')} onClick={() => relogio.alternar()}>
          <CamadaVideo p={p} continuaNoAss={/to be continued/i.test(ass)} />
          <CamadaMidia p={p} arquivos={arquivos} />
          {ass && tam.l > 0 && <AssAoVivo ref={legenda} ass={ass} tempo={p.player.current?.montado ?? 0} largura={tam.l} altura={tam.a} fontes={fontes} aoQuadro={p.aoQuadro} />}
          {zonas && vertical && <SobreposicaoZonas plataforma="tiktok" />}
          {tam.a > 0 && !momento && <CamadaToque p={p} ass={ass} legenda={legenda} trocarAqui={trocarAqui} altura={tam.a} aoAvisar={setConflito} />}
          <ApontarPlaca />
          {p.esperando && !momento && <span className="dc-camada z-20 flex items-center justify-center" role="status" aria-label="Abrindo o vídeo"><Loader2 className="h-8 w-8 animate-spin text-white drop-shadow" aria-hidden /></span>}
          {m && <QuadroMomento m={m} volume={volume} />}
        </div>
        {!momento && <Recados p={p} conflito={conflito} zonas={zonas} verZonas={() => setZonas(true)} />}
      </div>
      {m ? <BarraMomento m={m} /> : <BarraPrevia volume={volume} setVolume={setVolume} zonas={zonas} setZonas={setZonas} cheia={cheia} setCheia={setCheia} />}
    </div>
  )
}

/** O que muda no que a pessoa está vendo agora: placa aparecendo, imagem de amostra, texto embaixo dos botões do TikTok. */
function Recados({ p, conflito, zonas, verZonas }: { p: PlayerEditor; conflito: string; zonas: boolean; verZonas: () => void }) {
  const { preparo, projeto, protecoes, previaOriginal, largura } = useEditor()
  const { video, fonte, ruim } = p.agora
  const v = preparo[video], placa = protecoes.some((x) => x.id === 'placa' && x.ligada)
  const sumiu = !!projeto.videos.find((x) => x.id === video)?.sumiu
  let texto = ''
  if (fonte === 'original' && placa && previaOriginal) texto = 'Aqui a placa ainda aparece; no vídeo pronto sai borrada.'
  else if (fonte === 'sem' && v && !sumiu && v.base.estado !== 'erro') {
    if (v.base.estado !== 'ok') texto = ruim ? 'Este navegador não abre a filmagem. A imagem é uma amostra até a prévia ficar pronta.' : 'A imagem é uma amostra até a prévia ficar pronta.'
    else if (!MOCK) texto = 'Não consegui abrir a prévia deste vídeo. A imagem é uma amostra.'
  }
  const cartao = 'rounded-lg border border-linha2 bg-painel/95 px-2.5 py-1.5 text-[12px] leading-4 text-texto2'
  return (
    <div className="dc-recados" aria-live="polite">
      {texto && <p className={cartao} data-recado="fonte">{texto}</p>}
      {conflito && (
        <div className={cartao} data-recado="zona">
          <p>{conflito}</p>
          {!zonas && <Botao tam="sm" className={cx('mt-1.5', largura === 'celular' && 'h-11')} onMouseDown={(e) => e.preventDefault()} onClick={verZonas}>Ver onde</Botao>}
        </div>
      )}
    </div>
  )
}

/** Memes com som, efeitos e música, na hora certa e com o volume que o vídeo pronto terá. */
function useSons(p: PlayerEditor, arquivos: Map<string, { url: string; ganho_db: number }>) {
  const { edl, projeto, fala, relogio } = useEditor()
  const musicas = useArquivosDasMusicas(projeto.musicas, projeto.canal)
  const mistura = useRef<Mistura | null>(null)
  mistura.current ??= new Mistura()
  const sons = useMemo(() => projeto.itens.flatMap((i): SomMarcado[] => {
    if (i.tipo !== 'midia' || !i.ligado || i.mudo || i.midia === 'imagem') return []
    const a = arquivos.get(i.id), j = a && janelaFinal(edl, i)
    return j ? [{ id: i.id, url: a.url, de: j[0], ate: j[1], comeco: i.comeco ?? 0, ganho: ganhoDe(a.ganho_db + (i.volume_db ?? 0)) }] : []
  }).sort((a, b) => a.de - b.de), [projeto.itens, arquivos, edl])
  const marcadas = useMemo(() => projeto.musicas.flatMap((x): MusicaMarcada[] => {
    const url = musicas.get(x.faixa), j = x.ligado && url ? janelaDaMusica(edl, x) : null
    if (!j) return []
    // dB abaixo da voz enquanto ele fala, e 8 a mais nas pausas longas (musica_yt.VOLUMES e efeitos.preparar_musica)
    const db = -{ baixo: 22, medio: 18, alto: 14 }[x.volume] + (x.ajuste ? 20 * Math.log10(1 + Math.min(Math.max(x.ajuste, -50), 100) / 100) : 0)
    return [{ id: x.id, url: url!, de: j[0], ate: j[1], comeco: x.comeco, ganhoFala: ganhoDe(db), ganho: ganhoDe(db + 8) }]
  }), [projeto.musicas, musicas, edl])
  const temMusica = marcadas.length > 0
  const falas = useMemo(() => (!temMusica ? [] : juntarFalas(Object.entries(fala ?? {}).flatMap(([v, f]) => f.frases.flatMap((x): [number, number][] => {
    const a = paraFinal(edl, v, x.ini), b = paraFinal(edl, v, x.fim)
    return a !== null && b !== null && b > a ? [[a, b]] : []
  })))), [fala, edl, temMusica])
  useEffect(() => { mistura.current!.definir(sons, marcadas, falas) }, [sons, marcadas, falas])
  const { aoQuadro, player } = p
  useEffect(() => {
    const x = mistura.current!
    const soltar = [aoQuadro((t) => x.quadro(t, !!player.current?.tocando)), relogio.assinarEstado((v) => { if (!v) x.parar() })]
    return () => { soltar.forEach((f) => f()); x.fechar() }
  }, [aoQuadro, player, relogio])
}

/** Tela cheia é a página inteira com a prévia por cima: os quadrinhos e avisos do app continuam aparecendo. */
function useTelaCheia(): [boolean, (v: boolean) => void] {
  const [cheia, setCheia] = useState(false)
  useEffect(() => {
    if (!cheia) return
    const saiu = () => { if (!document.fullscreenElement) setCheia(false) }
    // no iPhone não há tela cheia de página: a prévia só ocupa a janela, e o Esc (ou o botão) volta
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape' && !document.fullscreenElement && !document.querySelector('[role="dialog"]')) { e.stopPropagation(); setCheia(false) } }
    document.addEventListener('fullscreenchange', saiu)
    window.addEventListener('keydown', esc, true)
    return () => { document.removeEventListener('fullscreenchange', saiu); window.removeEventListener('keydown', esc, true); if (document.fullscreenElement) void document.exitFullscreen().catch(() => undefined) }
  }, [cheia])
  const mudar = useCallback((v: boolean) => {
    if (v) void document.documentElement.requestFullscreen?.().catch(() => undefined)
    setCheia(v)
  }, [])
  return [cheia, mudar]
}

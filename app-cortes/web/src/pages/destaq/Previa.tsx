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
import { Balao } from './Balao'
import { useEditor } from './editor'
import { useArquivosDasMusicas, useArquivosDosItens } from './previa/acervoPrevia'
import { ApontarPlaca } from './previa/ApontarPlaca'
import { BarraPrevia } from './previa/BarraPrevia'
import { CamadaMidia } from './previa/CamadaMidia'
import { CamadaToque } from './previa/CamadaToque'
import { CamadaVideo } from './previa/CamadaVideo'
import { MarcarArea, useMarcar } from './previa/MarcarArea'
import { fontesDoAss } from './previa/fontes.ts'
import { LONGA, Mistura, baixasDaVoz, ganhoDe, ganhosDaMusica, juntarFalas } from './previa/mistura'
import type { Item } from '../../api/tiposDestaq'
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
  const arquivos = useArquivosDosItens(projeto.id, projeto.itens)
  const { ass, trocarAqui } = useLegenda(ed.id, projeto.rev, ed.fala, ed.pendentes)
  const fontes = useMemo(() => fontesDoAss(ass), [ass])
  const legenda = useRef<ControleAss>(null)
  const [volume, setVolume] = useGuardado('destaq-volume', 100)
  const [zonas, setZonas] = useGuardado('destaq-zonas', false)
  const [conflito, setConflito] = useState('')
  const [cheia, setCheia] = useTelaCheia()
  const m = useMomento()
  const marcar = useMarcar(), marcando = !!marcar.pedido
  const [barra, setBarra] = useState<HTMLElement | null>(null)
  // no celular o vídeo em pé tem uns 90 px de largura: a espera e os avisos usam a largura toda
  const noPalco = largura === 'celular' && m?.situacao !== 'pronta'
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
    <div className="dc-previa" data-cheia={cheia || undefined} data-marcando={marcando ? (largura === 'celular' || window.innerHeight < 640 ? 'grande' : 'normal') : undefined}>
      <div className="dc-tela relative flex min-h-0 flex-1 items-center justify-center p-2 max-[999px]:flex-none max-[999px]:p-0">
        <div ref={quadro} className={cx('dc-quadro dc-palco', largura !== 'celular' && 'rounded-lg')} data-marcando={marcando || undefined} onClick={() => { if (!marcando) relogio.alternar() }}>
          <CamadaVideo p={p} continuaNoAss={/to be continued/i.test(ass)} />
          <CamadaMidia p={p} arquivos={arquivos} />
          {ass && tam.l > 0 && <AssAoVivo ref={legenda} ass={ass} tempo={p.player.current?.montado ?? 0} largura={tam.l} altura={tam.a} fontes={fontes} aoQuadro={p.aoQuadro} />}
          {zonas && vertical && <SobreposicaoZonas plataforma="tiktok" />}
          {tam.a > 0 && !momento && !marcando && <CamadaToque p={p} ass={ass} legenda={legenda} trocarAqui={trocarAqui} altura={tam.a} aoAvisar={setConflito} />}
          <ApontarPlaca p={p} />
          {marcar.pedido && <MarcarArea rotulo={marcar.pedido.rotulo} pronto={marcar.pronto} cancelar={marcar.cancelar} barra={barra} />}
          {p.esperando && !momento && <span className="dc-camada z-20 flex items-center justify-center" role="status" aria-label="Abrindo o vídeo"><Loader2 className="h-8 w-8 animate-spin text-white drop-shadow" aria-hidden /></span>}
          {m && !noPalco && <QuadroMomento m={m} volume={volume} />}
        </div>
        {m && noPalco && <QuadroMomento m={m} volume={volume} />}
        {!momento && !marcando && <Recados p={p} conflito={conflito} zonas={zonas} verZonas={() => setZonas(true)} />}
      </div>
      {marcando ? <div ref={setBarra} className="shrink-0" /> : m ? <BarraMomento m={m} /> : <BarraPrevia volume={volume} setVolume={setVolume} zonas={zonas} setZonas={setZonas} cheia={cheia} setCheia={setCheia} />}
    </div>
  )
}

/** O que muda no que a pessoa está vendo agora: placa aparecendo, imagem de amostra, texto embaixo dos botões do TikTok. */
function Recados({ p, conflito, zonas, verZonas }: { p: PlayerEditor; conflito: string; zonas: boolean; verZonas: () => void }) {
  const { preparo, projeto, protecoes, previaOriginal, largura } = useEditor()
  const { video, fonte, ruim } = p.agora
  const v = preparo[video], placa = protecoes.some((x) => x.id === 'placa' && x.ligada), bipe = protecoes.some((x) => x.id === 'bipe' && x.ligada)
  const sumiu = !!projeto.videos.find((x) => x.id === video)?.sumiu
  let texto = '', curto = 'Imagem de amostra'
  if (fonte === 'original' && previaOriginal && (placa || bipe)) {
    curto = 'Prévia provisória'
    texto = placa && bipe ? 'Prévia provisória: a placa e o palavrão ainda aparecem aqui; no vídeo pronto saem protegidos.'
      : placa ? 'Prévia provisória: a placa ainda aparece aqui; no vídeo pronto sai borrada.' : 'Prévia provisória: o palavrão ainda aparece aqui; no vídeo pronto sai com bipe.'
  }
  else if (fonte === 'sem' && v && !sumiu && v.base.estado !== 'erro') {
    if (v.base.estado !== 'ok') texto = ruim ? 'Este navegador não abre a filmagem. A imagem é uma amostra até a prévia ficar pronta.' : 'A imagem é uma amostra até a prévia ficar pronta.'
    else if (!MOCK) texto = 'Não consegui abrir a prévia deste vídeo. A imagem é uma amostra.'
  }
  const cartao = 'rounded-lg border border-linha2 bg-painel/95 px-2.5 py-1.5 text-[12px] leading-4 text-texto2'
  return (
    <div className="dc-recados" aria-live="polite">
      {texto && (largura === 'celular' ? <RecadoCurto curto={curto} texto={texto} classe={cartao} /> : <p className={cartao} data-recado="fonte">{texto}</p>)}
      {conflito && largura === 'celular' && <RecadoCurto curto="O TikTok cobre aqui" texto={conflito} classe={cartao} recado="zona" acao={zonas ? undefined : { rotulo: 'Ver onde', fazer: verZonas }} />}
      {conflito && largura !== 'celular' && (
        <div className={cartao} data-recado="zona">
          <p>{conflito}</p>
          {!zonas && <Botao tam="sm" className="mt-1.5" onMouseDown={(e) => e.preventDefault()} onClick={verZonas}>Ver onde</Botao>}
        </div>
      )}
    </div>
  )
}

/** No celular sobra pouco espaço ao lado do vídeo: uma etiqueta curta, que abre a explicação ao tocar. */
function RecadoCurto({ curto, texto, classe, recado = 'fonte', acao }: { curto: string; texto: string; classe: string; recado?: string; acao?: { rotulo: string; fazer: () => void } }) {
  const [aberto, setAberto] = useState(false)
  const ancora = useRef<HTMLSpanElement>(null)
  return (
    <span ref={ancora} data-recado={recado} className="max-w-full">
      <button type="button" aria-expanded={aberto} aria-label={`${curto}. Saber mais`} onClick={() => setAberto(!aberto)} className={cx(classe, 'flex items-center text-left')}>{curto}</button>
      {aberto && <Balao ancora={ancora} fechar={() => setAberto(false)} rotulo={curto} largura={280}>
        <p className="text-[13px] leading-5 text-texto2">{texto}</p>
        {acao && <Botao className="mt-3 !h-11 w-full" onClick={() => { setAberto(false); acao.fazer() }}>{acao.rotulo}</Botao>}
      </Balao>}
    </span>
  )
}

/** Memes com som, efeitos e música, na hora certa e com o volume que o vídeo pronto terá. */
function useSons(p: PlayerEditor, arquivos: Map<string, { url: string; ganho_db: number }>) {
  const { edl, projeto, fala, relogio } = useEditor()
  const musicas = useArquivosDasMusicas(projeto.musicas, projeto.canal)
  const mistura = useRef<Mistura | null>(null)
  mistura.current ??= new Mistura()
  const tudo = useMemo(() => projeto.itens.flatMap((i): (SomMarcado & { i: Item })[] => {
    if (i.tipo !== 'midia' || !i.ligado || i.mudo || i.midia === 'imagem') return []
    const a = arquivos.get(i.id), j = a && janelaFinal(edl, i)
    return j ? [{ i, id: i.id, url: a.url, de: j[0], ate: j[1], comeco: i.comeco ?? 0, ganho: (i.volume_db ?? 0) <= -60 ? 0 : ganhoDe(a.ganho_db + (i.volume_db ?? 0)) }] : []
  }).sort((a, b) => a.de - b.de), [projeto.itens, arquivos, edl])
  // a narração comprida toca pelo arquivo, como a música: aberta inteira, 10 minutos ocupariam mais de 200 MB
  const [sons, vozes] = useMemo(() => {
    const longa = (x: (typeof tudo)[number]) => x.i.papel === 'narracao' && x.ate - x.de > LONGA
    return [tudo.filter((x) => !longa(x)).map(({ i: _i, ...x }): SomMarcado => x), tudo.filter(longa).map(({ i: _i, ...x }): MusicaMarcada => ({ ...x, ganhoFala: x.ganho, voz: true }))]
  }, [tudo])
  const marcadas = useMemo(() => projeto.musicas.flatMap((x): MusicaMarcada[] => {
    const url = musicas.get(x.faixa), j = x.ligado && url ? janelaDaMusica(edl, x) : null
    if (!j) return []
    return [{ id: x.id, url: url!, de: j[0], ate: j[1], comeco: x.comeco, ...ganhosDaMusica(x) }]
  }), [projeto.musicas, musicas, edl])
  const temMusica = marcadas.length > 0
  const falas = useMemo(() => (!temMusica ? [] : juntarFalas(Object.entries(fala ?? {}).flatMap(([v, f]) => f.frases.flatMap((x): [number, number][] => {
    const a = paraFinal(edl, v, x.ini), b = paraFinal(edl, v, x.fim)
    return a !== null && b !== null && b > a ? [[a, b]] : []
  })))), [fala, edl, temMusica])
  useEffect(() => { mistura.current!.definir(sons, [...marcadas, ...vozes], falas) }, [sons, marcadas, vozes, falas])
  const { aoQuadro, player } = p
  useEffect(() => { player.current?.abaixarVoz(baixasDaVoz(tudo)) }, [tudo, player])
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

import { useEffect, useMemo, useRef, useState } from 'react'
import { AlertTriangle, Captions, Check, ChevronDown, ChevronUp, Clapperboard, Clock, Loader2, Moon, Plus, RefreshCw, Trash2 } from 'lucide-react'
import { api, urlMiniatura } from '../../api/client'
import type { Edicao, Enquadramento, Lote, PlanoEdicao, Transcricao, Trecho } from '../../api/types'
import { Aviso, Botao, BotaoIcone, Cartao, Interruptor, Segmentado, Selecao } from '../../components/ui'
import { Miniatura, Video } from '../../components/Midia'
import { useToast } from '../../components/Toast'
import { useDados } from '../../lib/hooks'
import { cx, duracaoLonga, mmss } from '../../lib/formato'
import { CampoTempo } from './CampoTempo'
import { IndicadorSalvo } from './IndicadorSalvo'
import { LinhaDoTempo } from './LinhaDoTempo'
import { PainelNarracao } from './PainelNarracao'
import type { EstadoNarracao } from '../../api/narracao'
import { apiNarracao, TIPOS_NARRACAO } from '../../api/narracao'
import { PedidoDoLote } from './Revisao141'
import { useApp, useOpcoesCanal } from '../../lib/contexto'
import { LONGO_LIGAR_PLACAS, LONGO_SEM_DESFOQUE_A_MAO, padraoPlacas, placasDoCorte } from '../../lib/placas'
import { MODOS } from './CartaoCorte'
import type { usePlano } from './usePlano'
import { MusicaDoLote } from '../../components/Musica'
import { VersaoCurta } from './VersaoCurta'
import { LegendaEdicao } from './editor/LegendaEdicao'
import type { EstadoCurta } from '../../api/curta'
import { CapitulosYoutube } from './CapitulosYoutube'
import { SeloHdr, usaHdr } from '../../components/SeloHdr'
import { AvisoGerar, ultimaGeracaoTravou, useVideoPesado } from './modoSeguroUi'

type Edit = ReturnType<typeof usePlano>

// Cores alternadas para os capítulos na linha do tempo.
// cores dos capítulos vêm do tema (capitulo-1..6)
const CORES = [1, 2, 3, 4, 5, 6].map((n) => `rgb(var(--capitulo-${n}))`)

interface Capitulo { nome: string; itens: { t: Trecho; i: number }[] }

function agrupar(trechos: Trecho[]): Capitulo[] {
  const caps: Capitulo[] = []
  trechos.forEach((t, i) => {
    const nome = t.capitulo ?? ''
    const ult = caps[caps.length - 1]
    if (ult && ult.nome === nome) ult.itens.push({ t, i })
    else caps.push({ nome, itens: [{ t, i }] })
  })
  return caps
}

export function RevisaoEdicao({ lote, plano, edit, aoRenderizar, aoGerarSeguro, aoGerarANoite, rotuloRender, recarregar, gerando }: {
  lote: Lote
  plano: PlanoEdicao
  edit: Edit
  aoRenderizar: () => void
  /** 1.6.3: gera no modo seguro (oferecido no rodapé quando a prévia travou ou deu erro) */
  aoGerarSeguro?: () => void
  /** 1.6.1 (L4): "Gerar à noite" (só na revisão) */
  aoGerarANoite?: () => void
  rotuloRender?: string
  recarregar: () => void
  gerando?: boolean
}) {
  const toast = useToast()
  const pesado = useVideoPesado(lote)
  const e = plano.edicao
  const [videoId, setVideoId] = useState(e.trechos[0]?.video ?? lote.videos[0]?.id ?? 'V1')
  const [atual, setAtual] = useState(0)
  const [aba, setAba] = useState<'previa' | 'original'>('previa')
  const player = useRef<HTMLVideoElement>(null)
  const tl = useDados(() => api.linhaDoTempo(lote.id, videoId), [lote.id, videoId])
  const caps = useMemo(() => agrupar(e.trechos), [e.trechos])
  const mudar = (fn: (x: Edicao) => void) => edit.mudarEdicao(fn)
  const fator = e.duracao > 0 ? e.duracao_estimada / e.duracao : 1
  const { config } = useApp()
  const comIA = (lote.opcoes?.acesso_claude ?? config?.acesso_claude ?? 'offline') !== 'offline' && lote.opcoes?.avaliador !== 'heuristica'
  // com narração por cima, a duração do vídeo é a da narração; "já montado" usa o vídeo como está (sem lista de cenas)
  const [narr, setNarr] = useState<EstadoNarracao | null>(null)
  const [curta, setCurta] = useState<EstadoCurta | null>(null)
  /** 1.6.2 (E1): janela "Corrigir a legenda" */
  const [legenda, setLegenda] = useState(false)
  const vcBarra = curta && curta.destino !== 'youtube' ? curta.versao_curta : null
  const comNarracao = !!narr && TIPOS_NARRACAO.includes(narr.tipo)
  const durFinal = comNarracao ? (narr!.resumo?.duracao ?? narr!.duracao_narracao ?? e.duracao_estimada) : e.duracao_estimada
  // placas como o motor vai tratar: na narração vale o estado dela; no resto, o vídeo, o lote e o canal (nesta ordem)
  const placasCanal = useOpcoesCanal(lote.canal)?.desfocar_placas
  const placas = comNarracao && narr?.placas !== undefined ? narr.placas : placasDoCorte(e, padraoPlacas(lote.opcoes, placasCanal))
  /** 1.7.7: "Só juntar os vídeos" (a lista vira a ordem dos vídeos) e roteiro vazio (ninguém fala em nenhum vídeo) */
  const juntar = e.tipo_video === 'juntar'
  const vazio = !e.trechos.length && !comNarracao
  const [vezPainel, setVezPainel] = useState(0)
  const [juntando, setJuntando] = useState(false)
  async function soJuntar() {
    setJuntando(true)
    try {
      if (!(await edit.salvar())) return
      await apiNarracao.ajustar(lote.id, { tipo: 'juntar' })
      setVezPainel((n) => n + 1)
      recarregar()
    } catch (err) { toast.erro(err) } finally { setJuntando(false) }
  }
  const videoDe = (id: string) => lote.videos.find((v) => v.id === id)
  const comHora = lote.videos.filter((v) => v.gravado_em).length
  const semCenas = !!(e as Edicao & { narracao?: boolean }).narracao || narr?.tipo === 'montado'

  // Transcrição de cada vídeo usado (uma vez), para mostrar a primeira fala de cada cena.
  const [falas, setFalas] = useState<Record<string, Transcricao['segmentos']>>({})
  const videosUsados = [...new Set(e.trechos.map((t) => t.video))].join(',')
  useEffect(() => {
    let ativo = true
    for (const v of videosUsados.split(',').filter(Boolean)) {
      if (falas[v]) continue
      api.transcricao(lote.id, v).then((r) => { if (ativo) setFalas((f) => ({ ...f, [v]: r.segmentos })) }).catch(() => {})
    }
    return () => { ativo = false }
  }, [lote.id, videosUsados]) // eslint-disable-line react-hooks/exhaustive-deps
  const primeiraFala = (t: Trecho) => falas[t.video]?.find((sg) => sg.fim > t.inicio + 0.2 && sg.ini < t.fim)?.texto?.trim()
  const numVideo = (id: string) => lote.videos.findIndex((v) => v.id === id) + 1

  useEffect(() => {
    const v = player.current
    if (!v) return
    const f = () => setAtual(v.currentTime)
    v.addEventListener('timeupdate', f)
    return () => v.removeEventListener('timeupdate', f)
  }, [videoId, aba])

  // início de cada capítulo no vídeo final (estimado, já sem pausas) — é o que entra na descrição do YouTube
  const inicios = useMemo(() => {
    let acc = 0
    return caps.map((c) => {
      const ini = acc
      acc += c.itens.reduce((s, { t }) => s + (t.fim - t.inicio), 0) * fator
      return ini
    })
  }, [caps, fator])
  // início de cada cena no vídeo final (mesma estimativa), para não confundir com os tempos do original
  const iniciosCena = useMemo(() => {
    let acc = 0
    const m: Record<number, number> = {}
    caps.forEach((c) => c.itens.forEach(({ t, i }) => { m[i] = acc; acc += (t.fim - t.inicio) * fator }))
    return m
  }, [caps, fator])

  async function previa() {
    if (!(await edit.salvar())) return
    try {
      edit.marcarLocal((p) => { if (p.modo === 'edicao') p.edicao.previa_estado = 'gerando' })
      await api.gerarPrevia(lote.id, e.id)
      recarregar()
    } catch (err) {
      toast.erro(err)
    }
  }

  const faixas = e.trechos.filter((t) => t.video === videoId).map((t) => {
    const ci = caps.findIndex((c) => c.nome === (t.capitulo ?? ''))
    return { chave: `${ci}`, rotulo: `${ci + 1}`, inicio: t.inicio, fim: t.fim, cor: CORES[ci % CORES.length] }
  })
  const buscar = (t: number) => {
    setAtual(t)
    setAba('original')
    setTimeout(() => { if (player.current) player.current.currentTime = t }, 60)
  }
  const original = lote.videos.find((v) => v.id === videoId)
  const horizontal = e.formato === 'horizontal'

  return (
    <div>
      {vazio && (
        <Aviso tipo="alerta" className="mb-6" titulo="Não achei fala nestes vídeos"
          acao={<Botao tam="sm" variante="primario" carregando={juntando} onClick={soJuntar}>Só juntar os vídeos</Botao>}>
          Este roteiro é montado pela fala, então ficou vazio. O app pode juntar os {lote.videos.length} vídeos inteiros, um depois do outro.
        </Aviso>
      )}
      {/* 1.4.1: o pedido (com microfone) também na edição completa, com o texto certo para este modo */}
      {(plano.pedido || plano.aviso_pedido || comIA) && (
        <div className="mb-4"><PedidoDoLote modo="edicao" loteId={lote.id} pedido={plano.pedido ?? lote.opcoes?.pedido} aviso={plano.aviso_pedido} comIA={comIA} aoRefazer={recarregar} /></div>
      )}
      {/* 1.6.1: destino (YouTube / Reels, TikTok e Shorts / os dois) e o que sai da versão curta até 2:59 */}
      <VersaoCurta loteId={lote.id} bloqueado={gerando} aoEstado={setCurta} className="mb-6" />
      {legenda && <LegendaEdicao fechar={() => setLegenda(false)} e={e} loteId={lote.id} videos={lote.videos} mudar={mudar}
        aoGerar={previa} osDois={curta?.destino === 'os_dois'} semOriginais={!!lote.originais_apagados} />}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <div className="min-w-0 space-y-4">
          <Cartao className="overflow-hidden">
            <div className="flex items-center justify-between border-b border-linha px-4 py-2">
              <Segmentado tam="sm" valor={aba} mudar={setAba} opcoes={[{ valor: 'previa', rotulo: 'Prévia (1º minuto)' }, { valor: 'original', rotulo: 'Vídeo original' }]} />
              {aba === 'previa' && (
                <Botao tam="sm" variante="fantasma" icone={e.previa_estado === 'gerando' ? Loader2 : RefreshCw} disabled={e.previa_estado === 'gerando'} onClick={previa}
                  className={e.previa_estado === 'gerando' ? '[&_svg]:animate-spin' : ''}>
                  {e.previa_estado === 'gerando' ? 'Gerando…' : 'Atualizar prévia (60 s)'}
                </Botao>
              )}
            </div>
            {aba === 'previa' ? (
              <div className={cx('flex justify-center bg-black', !horizontal && 'py-3')}>
                <Video src={e.previa_estado === 'gerando' ? null : e.previa_url} poster={lote.videos[0]?.miniatura_url} controls
                  className={horizontal ? 'aspect-video w-full' : 'aspect-[9/16] h-[420px]'}
                  textoSem={e.previa_estado === 'gerando' ? 'Gerando a prévia…' : 'Clique em “Atualizar prévia” para ver o começo do vídeo'} />
              </div>
            ) : (
              <Video ref={player} key={videoId} src={original?.url || null} poster={original?.miniatura_url} controls className="aspect-video w-full" textoSem="O vídeo original aparece aqui" />
            )}
            {/* 1.6.3: a prévia travou (ou deu erro) neste PC. O aviso completo, com o botão do modo seguro, fica no
                rodapé (ao lado do Gerar): aqui só uma linha curta para não repetir na mesma tela */}
            {(e.previa_travou || e.previa_falha) && e.previa_estado !== 'gerando' && (
              <p className="flex items-center gap-2 border-t border-atencao/25 bg-atencao/[0.06] px-4 py-1.5 text-[13px] leading-5 text-texto2" title={e.previa_falha}>
                <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-atencao" aria-hidden />
                {e.previa_travou ? 'A prévia travou neste PC (veja o aviso ao lado do Gerar).' : 'A prévia completa deu erro; esta é uma prévia simples.'}
              </p>
            )}
          </Cartao>
          <Cartao className="p-4">
            <div className="mb-2 flex items-center justify-between">
              <span className="text-[13px] font-medium">Cenas no vídeo original</span>
              {lote.videos.length > 1 && (
                <Selecao value={videoId} onChange={(ev) => setVideoId(ev.target.value)} className="w-48">
                  {lote.videos.map((v, j) => <option key={v.id} value={v.id}>Vídeo {j + 1} · {mmss(v.duracao)}</option>)}
                </Selecao>
              )}
            </div>
            <LinhaDoTempo dados={tl.dados} carregando={tl.carregando} faixas={faixas} atual={atual} aoBuscar={buscar} legenda={false} dica="Clique para ver qualquer ponto do vídeo original · cada cor é um capítulo" />
          </Cartao>
        </div>

        <Cartao className="min-w-0 p-5">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-[15px] font-semibold">Título e descrição</h3>
            <IndicadorSalvo estado={edit.estado} tentar={edit.salvar} />
          </div>
          <div className="rotulo">Escolha um título (ou edite)</div>
          <div className="space-y-1.5">
            {[...new Set(e.titulos)].map((t) => (
              <button key={t} type="button" onClick={() => mudar((x) => { x.titulo = t })}
                className={cx('flex w-full items-start gap-2.5 rounded-lg border px-3 py-2 text-left text-[13px] transition-colors',
                  e.titulo === t ? 'border-primario-borda bg-primario-fundo text-texto' : 'border-linha bg-painel2/40 text-texto2 hover:border-linha2')}>
                <span className={cx('mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border', e.titulo === t ? 'border-primario-borda bg-primario' : 'border-contorno-fino')}>
                  {e.titulo === t && <Check className="h-2.5 w-2.5 text-primario-texto" strokeWidth={3.5} />}
                </span>
                {t}
              </button>
            ))}
          </div>
          <div className="mt-3">
            <div className="flex items-baseline justify-between"><label htmlFor="ed-titulo" className="rotulo">Título final</label>
              <span className={cx('num text-[12px]', e.titulo.length > 100 ? 'text-erro' : 'text-texto3')}>{e.titulo.length}/100</span></div>
            <input id="ed-titulo" className="campo font-medium" value={e.titulo} onChange={(ev) => { const v = ev.target.value; mudar((x) => { x.titulo = v }) }} />
          </div>
          <div className="mt-3">
            <label htmlFor="ed-desc" className="rotulo">Descrição</label>
            <textarea id="ed-desc" rows={6} className="campo resize-y text-[13px] leading-5" value={e.descricao}
              onChange={(ev) => { const v = ev.target.value; mudar((x) => { x.descricao = v }) }} />
            <p className="mt-1.5 text-[12px] text-texto3">{curta?.destino === 'curto' ? 'A versão curta não tem capítulos.' : 'Os capítulos com os tempos entram sozinhos no fim da descrição (veja “Capítulos do YouTube” abaixo).'}</p>
            {usaHdr(lote.videos, semCenas ? lote.videos.map((v) => v.id) : e.trechos.map((t) => t.video)) && <SeloHdr className="mt-2" />}
          </div>
          <div className="mt-4 divide-y divide-linha border-t border-linha">
            <Interruptor ligado={e.legendas} mudar={(v) => mudar((x) => { x.legendas = v })} rotulo="Legendas no vídeo" />
            {e.legendas && !semCenas && (
              <div className="flex items-center justify-between gap-3 py-2.5">
                <span className="text-[13px] text-texto2">{e.legenda_trocas?.length ? `${e.legenda_trocas.length} ${e.legenda_trocas.length === 1 ? 'frase trocada' : 'frases trocadas'} na legenda` : 'Alguma palavra saiu errada na legenda?'}</span>
                <Botao tam="sm" variante="secundario" icone={Captions} onClick={() => setLegenda(true)}>Corrigir a legenda</Botao>
              </div>
            )}
            {juntar && <Interruptor ligado={!!e.cartoes} mudar={(v) => mudar((x) => { x.cartoes = v })} rotulo="Cartão e plim no dinheiro"
              descricao="Quando alguém diz um valor, aparece “R$ 300” com um plim. Nada é cortado." />}
            {!juntar && <Interruptor ligado={e.tirar_pausas} mudar={(v) => mudar((x) => { x.tirar_pausas = v })} rotulo="Tirar pausas" descricao="Cortes secos nos silêncios; risadas e reações ficam." />}
            <Interruptor ligado={e.desfocar} mudar={(v) => mudar((x) => { x.desfocar = v })} rotulo="Desfocar outras pessoas" descricao="Desfoca o rosto de quem não é você no vídeo todo." />
            {/* 1.7.4: no vídeo longo não há editor de desfoque: diz o que vai acontecer com as placas e o que conferir */}
            <div className="py-3">
              <p className="flex flex-wrap items-baseline justify-between gap-x-3 text-[14px] text-texto">Placas de carro
                <span className={cx('text-[13px] font-medium', placas ? 'text-texto' : 'text-texto2')}>{placas === undefined ? 'como no canal' : placas ? 'desfocadas' : 'não desfocadas'}</span></p>
              {placas === false && <p className="mt-0.5 text-[13px] leading-[19px] text-texto2">{LONGO_LIGAR_PLACAS}</p>}
              <p className="mt-0.5 text-[12px] leading-[18px] text-texto3">{LONGO_SEM_DESFOQUE_A_MAO}</p>
            </div>
          </div>
          {!horizontal && (
            <div className="mt-3">
              <label className="rotulo" htmlFor="ed-modo">Enquadramento</label>
              <Selecao id="ed-modo" value={e.modo} onChange={(ev) => mudar((x) => { x.modo = ev.target.value as Enquadramento })}>
                {MODOS.map((m) => <option key={m.id} value={m.id}>{m.nome}</option>)}
              </Selecao>
            </div>
          )}
          <div className="mt-4">
            <MusicaDoLote edicao valor={plano.musica} canal={lote.canal}
              mudar={(m) => edit.mudar((p) => { if (p.modo === 'edicao') p.musica = m; return p })} />
          </div>
        </Cartao>
      </div>

      {/* 1.6.2 (R2): capítulos do YouTube (renomear, tirar, desligar, copiar); nunca na versão curta */}
      {curta?.destino !== 'curto' && !juntar && (
        <CapitulosYoutube loteId={lote.id} bloqueado={gerando} className="mt-6"
          chave={JSON.stringify([e.trechos.map((t) => [t.video, t.inicio, t.fim, t.capitulo ?? '']), curta?.destino, lote.etapa, lote.prontos?.length, narr?.resumo?.duracao])} />
      )}

      {/* 1.4.1: tipo do vídeo e narração por cima (com narração, as cenas saem do encaixe e não da lista) */}
      <PainelNarracao key={vezPainel} loteId={lote.id} antes={edit.salvar} aoMudarPlano={recarregar} aoEstado={setNarr} />

      {/* capítulos e cenas */}
      {semCenas && (
        <p className="mt-6 rounded-xl border border-dashed border-linha px-4 py-3 text-[13px] leading-5 text-texto2">
          {narr?.tipo === 'montado'
            ? 'Vídeo já montado: o app usa o vídeo como está e só põe a narração por cima. Para acertar onde cada fala cai, use “Encaixe das falas nas cenas” acima.'
            : 'Com narração por cima, as cenas seguem o encaixe das falas (acima), e não uma lista.'}
        </p>
      )}
      {!semCenas && !vazio && (
      <Cartao className="mt-6 p-5">
        <div className="mb-4 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
          <h3 className="text-[15px] font-semibold">{juntar ? 'Vídeos e ordem' : 'Capítulos e cenas'}</h3>
          {juntar && comHora > 1 && <Botao tam="sm" variante="fantasma" icone={Clock}
            onClick={() => mudar((x) => { x.trechos.sort((a, b) => (videoDe(a.video)?.gravado_em ?? '9').localeCompare(videoDe(b.video)?.gravado_em ?? '9')) })}>Ordenar pela hora da gravação</Botao>}
          <span className="text-[13px] text-texto2">{juntar ? `${e.trechos.length} vídeos, nesta ordem` : `${e.trechos.length} cenas · os campos são tempos do vídeo original; embaixo, onde a cena cai no vídeo final`}</span>
        </div>
        <div className="space-y-4">
          {caps.map((cap, ci) => (
            <div key={ci} className="rounded-xl border border-linha bg-painel2/30">
              {!juntar && <div className="flex items-center gap-3 border-b border-linha px-3.5 py-2.5">
                <span className="h-6 w-1.5 rounded-full" style={{ background: CORES[ci % CORES.length] }} />
                <input aria-label={`Nome do capítulo ${ci + 1}`} value={cap.nome} placeholder="Sem nome"
                  onChange={(ev) => { const v = ev.target.value; mudar((x) => cap.itens.forEach(({ i }) => { x.trechos[i].capitulo = v })) }}
                  className="h-8 min-w-0 flex-1 rounded-md border border-transparent bg-transparent px-2 text-[14px] font-medium outline-none hover:border-linha focus:border-primario-borda focus:bg-campo" />
                <span className="num whitespace-nowrap text-[12px] text-texto2" title="Começo do capítulo no vídeo final, já sem as pausas (aproximado). É o tempo que vai na descrição do YouTube.">
                  começa em <span className="font-medium text-texto">{mmss(inicios[ci])}</span> no vídeo final · {duracaoLonga(cap.itens.reduce((s, { t }) => s + t.fim - t.inicio, 0) * fator)}
                </span>
              </div>}
              <div className="divide-y divide-linha/70">
                {cap.itens.map(({ t, i }, k) => (
                  <div key={i} className="flex items-center gap-3 px-3.5 py-2">
                    <span className="num w-[52px] shrink-0 pl-2 text-[12px] text-texto3">{juntar ? `${k + 1}º` : `Cena ${k + 1}`}</span>
                    <button type="button" title="Ver esta cena no player" onClick={() => { setAba('original'); setVideoId(t.video); setTimeout(() => buscar(t.inicio), 80) }}
                      className="group/c relative h-[40px] w-[71px] shrink-0 overflow-hidden rounded-md border border-linha bg-black">
                      <Miniatura src={urlMiniatura(lote.id, t.video, t.inicio + 1) ?? lote.videos.find((v) => v.id === t.video)?.miniatura_url} className="h-full w-full" />
                      <span className="absolute inset-0 bg-black/0 transition-colors group-hover/c:bg-black/30" />
                    </button>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-[13px] text-texto" title={juntar ? videoDe(t.video)?.nome : primeiraFala(t)}>
                        {juntar ? videoDe(t.video)?.nome : (t as Trecho & { sem_fala?: boolean }).sem_fala ? <span className="text-texto2">Cena sem fala (imagem entre as falas)</span> : primeiraFala(t) ? `“${primeiraFala(t)}”` : falas[t.video] ? <span className="text-texto3">Sem fala no começo</span> : <span className="text-texto3">…</span>}
                      </span>
                      {lote.videos.length > 1 && <span className="block truncate text-[12px] text-texto3">{juntar
                        ? (videoDe(t.video)?.gravado_em ?? '').replace(/^\d+-(\d+)-(\d+)T(\d+:\d+).*$/, 'gravado $2/$1 às $3') || 'sem a hora da gravação'
                        : `Vídeo ${numVideo(t.video)}`}</span>}
                    </span>
                    {juntar && <span className="num shrink-0 text-[13px] text-texto2">{mmss(t.fim - t.inicio)}</span>}
                    {!juntar && <span className="flex shrink-0 flex-col items-end">
                      <span className="flex items-center gap-1.5" role="group" aria-label={`Tempos da cena ${k + 1} no vídeo original`}>
                        <span className="text-[12px] text-texto3">original</span>
                        <CampoTempo rotulo={`Início da cena ${k + 1} no vídeo original`} valor={t.inicio} max={t.fim - 0.5} mudar={(s) => mudar((x) => { x.trechos[i].inicio = s })} />
                        <span className="text-texto3">–</span>
                        <CampoTempo rotulo={`Fim da cena ${k + 1} no vídeo original`} valor={t.fim} min={t.inicio + 0.5} mudar={(s) => mudar((x) => { x.trechos[i].fim = s })} />
                      </span>
                      <span className="num mt-0.5 text-[12px] text-texto2" title="Onde a cena aparece no vídeo final, já sem as pausas (aproximado)">
                        começa em {mmss(iniciosCena[i] ?? 0)} no vídeo final · trecho de {mmss(t.fim - t.inicio)}
                      </span>
                    </span>}
                    {/* 1.7.7: "Só juntar os vídeos" muda a ordem aqui também */}
                    {juntar && <span className="flex shrink-0">
                      <BotaoIcone icone={ChevronUp} rotulo={`Cena ${k + 1}: mais cedo`} disabled={i === 0} onClick={() => mudar((x) => { x.trechos.splice(i - 1, 0, ...x.trechos.splice(i, 1)) })} />
                      <BotaoIcone icone={ChevronDown} rotulo={`Cena ${k + 1}: mais tarde`} disabled={i === e.trechos.length - 1} onClick={() => mudar((x) => { x.trechos.splice(i + 1, 0, ...x.trechos.splice(i, 1)) })} />
                    </span>}
                    <BotaoIcone icone={Trash2} rotulo="Apagar cena" disabled={e.trechos.length <= 1} onClick={() => mudar((x) => { x.trechos.splice(i, 1) })} />
                  </div>
                ))}
              </div>
              {!juntar && <button className="flex items-center gap-1.5 px-3.5 py-2 text-[13px] text-primario-claro hover:underline"
                onClick={() => mudar((x) => { const u = cap.itens[cap.itens.length - 1]; const ult = x.trechos[u.i]; x.trechos.splice(u.i + 1, 0, { video: ult.video, inicio: ult.fim + 1, fim: ult.fim + 21, capitulo: cap.nome }) })}>
                <Plus className="h-3.5 w-3.5" />Adicionar cena neste capítulo
              </button>}
            </div>
          ))}
        </div>
      </Cartao>
      )}

      <div className="sticky bottom-0 z-20 -mx-8 mt-6 border-t border-linha bg-barra px-8 py-3.5 backdrop-blur">
        <AvisoGerar itens={[e]} edicao travouAntes={ultimaGeracaoTravou(lote)} gerando={gerando} desligado={!!lote.originais_apagados}
          pesado={pesado} temNoite={!!aoGerarANoite}
          aoSeguro={aoGerarSeguro ? async () => { if (await edit.salvar()) aoGerarSeguro() } : undefined} />
        <div className="flex items-center justify-between gap-6">
          <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-0.5 whitespace-nowrap text-[14px]">
            {!semCenas && <><span className="font-medium">{juntar ? `${e.trechos.length} vídeos juntos` : `${e.trechos.length} cenas em ${caps.length} capítulos`}</span>
            <span className="text-texto3">·</span></>}
            {comNarracao && <><span className="font-medium">Narração por cima</span><span className="text-texto3">·</span></>}
            {curta?.destino === 'curto' && vcBarra ? (
              <span className="num text-texto2" title="Só a versão para Reels, TikTok e Shorts">Versão curta {mmss(vcBarra.total_curto)}</span>
            ) : <span className="num text-texto2" title={comNarracao ? 'A duração é a da narração' : undefined}>~{duracaoLonga(durFinal)}</span>}
            <span className="text-texto3">·</span>
            {/* 1.6.2: curto para não quebrar a linha em 1093 px ("Deitado"/"Em pé" ficam no title) */}
            <span className="text-texto2" title={horizontal && !(curta?.destino === 'curto' && !comNarracao) ? 'Deitado (16:9)' : 'Em pé (9:16)'}>{horizontal && !(curta?.destino === 'curto' && !comNarracao) ? '16:9' : '9:16'} {lote.opcoes?.qualidade ?? '1080p'}</span>
            {vcBarra && curta?.destino === 'os_dois' && <>
              <span className="text-texto3">+</span>
              <span className="num text-texto2" title="Versão curta para Reels, TikTok e Shorts">curta {mmss(vcBarra.total_curto)}{horizontal && !comNarracao ? ' 9:16' : ''}</span></>}
          </div>
          {aoGerarANoite && <Botao variante="fantasma" tam="lg" icone={Moon} disabled={!!lote.originais_apagados || vazio} carregando={gerando} title="Gera sozinho de madrugada, com o app aberto" onClick={aoGerarANoite}>Gerar à noite</Botao>}
          <Botao variante="primario" tam="lg" icone={Clapperboard} disabled={!!lote.originais_apagados || vazio} carregando={gerando} title={lote.originais_apagados ? 'Os vídeos originais deste lote já foram apagados para liberar espaço.' : undefined} onClick={async () => { if (await edit.salvar()) aoRenderizar() }}>{rotuloRender ?? 'Gerar o vídeo'}</Botao>
        </div>
      </div>
    </div>
  )
}

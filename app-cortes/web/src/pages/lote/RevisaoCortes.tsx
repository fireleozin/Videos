import { Fragment, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AlertTriangle, ArrowLeft, Camera, ChevronDown, Play, CircleCheck, Clapperboard, Clock, Info, ListOrdered, Moon, Scissors, SlidersHorizontal, Trophy } from 'lucide-react'
import { api, urlMiniatura } from '../../api/client'
import type { Config, Corte, Lote, PlanoCortes, Trecho } from '../../api/types'
import { Aviso, Botao, Cartao, NotaPalavra, Placar, Segmentado, useConfirmar } from '../../components/ui'
import { useCanais, useHorarios, useOpcoesCanal } from '../../lib/contexto'
import { Miniatura, Video } from '../../components/Midia'
import { CartaoCorteCompacto } from '../../components/CartaoCorteCompacto'
import { Dica } from '../../components/Dica'
import { GrupoExtras, ParteExtras } from '../../components/GrupoExtras'
import { useToastDesfazer } from '../../components/ToastDesfazer'
import { resumoAutomacao } from './automacao'
import type { PadroesAuto } from './automacao'
import { useToast } from '../../components/Toast'
import { useDados } from '../../lib/hooks'
import { padraoPlacas } from '../../lib/placas'
import { cx, duracaoLonga, plural } from '../../lib/formato'
import { CampoDinheiro, dinheiro } from '../../components/CampoDinheiro'
import { comUnidade, dataCurta } from '../../lib/desafio'
import { CartaoCorte, ehForte, motivoCurto, motivoSemConsentimento, rotuloCorte } from './CartaoCorte'
import { IndicadorSalvo } from './IndicadorSalvo'
import { MusicaDoLote, useMusicaSumiu } from '../../components/Musica'
import { LinhaDoTempo } from './LinhaDoTempo'
import { MeusTrechos } from './editor/MeusTrechos'
import { BuscaFala } from './BuscaFala'
import { VistasGoPro } from './editor/VistasGoPro'
import type { usePlano } from './usePlano'
import { PedidoDoLote, VideosPorCamera, cameraDe, horaGravacao } from './Revisao141'
import { MenuMais } from '../../components/MenuMais'
import { AvisoGerar, ultimaGeracaoTravou } from './modoSeguroUi'

type Edit = ReturnType<typeof usePlano>

/** As escolhas do aviso de poucos cortes fortes: mesmo tamanho, texto quebra dentro do botão. */
const ESCOLHA = '!h-auto min-h-9 w-full !whitespace-normal py-1.5 text-center leading-[18px]'


export function RevisaoCortes({ lote, plano, edit, config, aoRenderizar, aoGerarSeguro, aoGerarANoite, rotuloRender, recarregar, gerando }: {
  lote: Lote
  plano: PlanoCortes
  edit: Edit
  config?: Config
  aoRenderizar: (ids: string[]) => void
  /** 1.6.3: gera estes no modo seguro (oferecido no rodapé quando a prévia de algum travou ou deu erro) */
  aoGerarSeguro?: (ids: string[]) => void
  /** 1.6.1 (L4): "Gerar à noite" (só na revisão; a página confere no app e pede a mesma confirmação do Gerar) */
  aoGerarANoite?: (ids: string[], soFortes: boolean) => void
  rotuloRender?: (n: number) => string
  recarregar: () => void
  /** O pedido de gerar já saiu: o botão mostra o carregando na hora. */
  gerando?: boolean
}) {
  const toast = useToast()
  const confirmar = useConfirmar()
  const horarios = useHorarios()
  const nav = useNavigate()
  const [extrasAbertos, setExtrasAbertos] = useState(false)
  /** 1.6: "Meus trechos" (corte feito à mão) e as vistas da GoPro do lote */
  const [meusTrechos, setMeusTrechos] = useState(false)
  const [opcoesAbertas, setOpcoesAbertas] = useState(false)
  const refOpcoes = useRef<HTMLElement>(null)
  const abrirOpcoes = () => { setOpcoesAbertas(true); setTimeout(() => refOpcoes.current?.focus(), 0) }
  const musicaSumiu = useMusicaSumiu(plano.musica, lote.canal)
  /** 1.6.2 (R3): pedaço vindo do "Buscar na fala" ("Criar corte daqui") */
  const [trechoBusca, setTrechoBusca] = useState<Trecho | null>(null)
  const [vistas, setVistas] = useState(false)
  // só a GoPro tem vistas (estrada e interior); celular deitado não
  const temGoPro = lote.videos.some((v) => cameraDe(v) === 'gopro')
  // placas: a escolha feita no Estúdio para este lote vence a do canal (a mesma conta do motor)
  const placasCanal = useOpcoesCanal(lote.canal)?.desfocar_placas
  const placas = useMemo(() => padraoPlacas(lote.opcoes, placasCanal), [lote.opcoes, placasCanal])
  const desfazer = useToastDesfazer()
  // padrões do lote para meme/comentário automáticos (Estilo dos vídeos); sem resposta, desligados
  const ap = useDados(api.aparencia, [])
  // memes aprovados e baixados neste PC (sem nenhum, o meme automático não tem o que pôr)
  const bib = useDados(api.memes, [])
  const semMemesAprovados = !!bib.dados && !bib.dados.memes.some((m) => m.status === 'aprovado' && m.baixado)
  // abaixo de 1280 px o vídeo original fica recolhido (os cortes aparecem sem rolar); abre ao tocar algo
  const [estreita, setEstreita] = useState(() => window.innerWidth < 1280)
  useEffect(() => {
    const f = () => setEstreita(window.innerWidth < 1280)
    window.addEventListener('resize', f)
    return () => window.removeEventListener('resize', f)
  }, [])
  const [playerAberto, setPlayerAberto] = useState(false)
  const mostraPlayer = !estreita || playerAberto
  const refPlayer = useRef<HTMLDivElement>(null)
  /** O player fica à vista (a página rola em #conteudo, não na janela). */
  const verPlayer = () => {
    setPlayerAberto(true)
    setTimeout(() => refPlayer.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }), 60)
  }
  const refExtras = useRef<HTMLDivElement>(null)
  // faturamento do dia gravado (série do canal): a revisão pergunta antes de gerar
  const pend = lote.serie_faturamento_pendente
  const [fatValor, setFatValor] = useState<number | null>(null)
  const [fatSalvo, setFatSalvo] = useState(false)
  const [fatSalvando, setFatSalvando] = useState(false)
  async function salvarFaturamentoDoDia() {
    if (!pend || fatValor == null) return
    setFatSalvando(true)
    try {
      await api.salvarFaturamento(pend.canal, fatValor, pend.data)
      setFatSalvo(true)
      const v = (pend.unidade ?? 'R$') === 'R$' ? `R$ ${dinheiro(fatValor)}` : comUnidade({ unidade: pend.unidade ?? '', unidade_lado: pend.unidade_lado ?? 'depois', casas: pend.casas ?? 0 }, fatValor)
      toast.ok(`${v} anotados em ${pend.data.slice(8, 10)}/${pend.data.slice(5, 7)}. O selo do desafio usa esse valor.`)
      recarregar()
    } catch (e) {
      toast.erro(e)
    } finally {
      setFatSalvando(false)
    }
  }
  const seloLote = lote.selo_desafio
  /** Selo por episódio: o número é gasto ao gerar, então fica à vista mesmo com as opções fechadas. */
  const seloCurto = seloLote?.tipo === 'episodio' ? (lote.selo_serie?.texto || (seloLote.mostrar ? seloLote.texto : '')) : ''
  const [editandoEp, setEditandoEp] = useState(false)
  const [epNovo, setEpNovo] = useState<number | null>(null)
  async function salvarEp() {
    if (epNovo == null || epNovo < 1) return
    try {
      await api.editarSeloLote(lote.id, { n: Math.round(epNovo) })
      setEditandoEp(false)
      recarregar()
      toast.ok(`Este lote fica como EP ${Math.round(epNovo)}.`)
    } catch (e) {
      toast.erro(e)
    }
  }
  const [atualizandoSelo, setAtualizandoSelo] = useState(false)
  async function atualizarSelo() {
    setAtualizandoSelo(true)
    try {
      await api.apagarSeloLote(lote.id)
      recarregar()
      toast.ok('O selo do desafio vai ser calculado de novo ao gerar os vídeos.')
    } catch (e) {
      toast.erro(e)
    } finally {
      setAtualizandoSelo(false)
    }
  }
  const padroes: PadroesAuto = { memes: !!ap.dados?.memes.auto, comentarios: !!ap.dados?.memes.comentarios_auto }
  const versao2 = (plano.versao ?? 1) >= 2
  const sugestoes = plano.sugestoes ?? []
  /** "Ouvir": toca um momento do original e para sozinho no fim. */
  const pararEm = useRef<number | null>(null)
  const [completando, setCompletando] = useState(false)
  const [reagendando, setReagendando] = useState(false)
  const [ordem, setOrdem] = useState<'nota' | 'video'>('nota')
  const [selecionado, setSelecionado] = useState<string | null>(plano.cortes[0]?.id ?? null)
  const [videoId, setVideoId] = useState(lote.videos[0]?.id ?? 'V1')
  const [atual, setAtual] = useState(0)
  const [mudados, setMudados] = useState<Set<string>>(new Set())
  /** Prévia de um corte tocando grande no lugar do vídeo original. */
  const [assistindo, setAssistindo] = useState<string | null>(null)
  const player = useRef<HTMLVideoElement>(null)
  // 1.7.2: as regras do lote são do CANAL do lote (5 cortes e 2 longos no do Danilo; neutro nos novos)
  const canalLote = useCanais().canalDe(lote.canal)
  const longoMin = canalLote?.lote?.duracao_longa_min ?? config?.duracao_longa_min ?? 62
  // 1.8.2: a pessoa pediu cortes curtos neste lote: não cobra os de mais de 1 min (o motor também não: pipeline.cfg_do_lote)
  const alvoPedido = lote.opcoes?.duracao_alvo_s
  const metaPostar = lote.opcoes?.quantidade ?? canalLote?.lote?.cortes ?? config?.cortes_por_lote ?? 5
  const exigidos = Math.min(metaPostar, alvoPedido && alvoPedido < 66 ? 0 : canalLote?.lote?.longos ?? config?.cortes_longos ?? 2)

  const tl = useDados(() => api.linhaDoTempo(lote.id, videoId), [lote.id, videoId])
  const video = lote.videos.find((v) => v.id === videoId)
  const numero = useMemo(() => Object.fromEntries(plano.cortes.map((c, i) => [c.id, i + 1])), [plano.cortes])

  const lista = useMemo(() => {
    const l = [...plano.cortes]
    if (ordem === 'nota') l.sort((a, b) => b.forca - a.forca)
    else l.sort((a, b) => (a.trechos[0]?.video ?? '').localeCompare(b.trechos[0]?.video ?? '') || (a.trechos[0]?.inicio ?? 0) - (b.trechos[0]?.inicio ?? 0))
    return l
  }, [plano.cortes, ordem])

  const aprovados = plano.cortes.filter((c) => c.aprovado)
  const paraPostar = lista.filter((c) => !c.reserva || c.aprovado)
  const reservas = lista.filter((c) => c.reserva && !c.aprovado)
  const rotuloDe = (c: Corte) => `${rotuloCorte(c, numero[c.id])} · ${c.titulo_gancho.length > 34 ? c.titulo_gancho.slice(0, 33) + '…' : c.titulo_gancho}`
  const total = aprovados.reduce((s, c) => s + c.duracao_estimada, 0)
  const longos = aprovados.filter((c) => c.duracao_estimada >= longoMin).length
  const horarioRepetido = (c: Corte) => c.aprovado && aprovados.some((o) => o.id !== c.id && o.horario === c.horario)
  const repetidos = [...new Set(aprovados.filter(horarioRepetido).map((c) => c.horario))].filter(Boolean).sort()
  const falta = metaPostar - aprovados.length
  // poucos cortes fortes: a pessoa decide entre gerar só os fortes, completar com reservas ou juntar outro vídeo
  // a mesma conta no aviso, no botão e no rodapé: fortes da lista + fortes das reservas
  const fortesLista = paraPostar.filter(ehForte)
  const fortesReserva = reservas.filter(ehForte)
  const fortes = [...fortesLista, ...fortesReserva]
  const fracosMarcados = aprovados.filter((c) => !ehForte(c))
  const longosFortes = fortes.filter((c) => c.duracao_estimada >= longoMin).length
  const poucosFortes = fortes.length < metaPostar && fracosMarcados.length > 0
  const textoFortes = `${plural(fortesLista.length, 'forte', 'fortes')} na lista${fortesReserva.length ? ` + ${fortesReserva.length} nas reservas` : ''}`
  const rotuloSoFortes = `Gerar só os fortes (${fortes.length}${fortesReserva.length ? `, inclui ${plural(fortesReserva.length, 'reserva', 'reservas')}` : ''})`
  /** Escolheu gerar só os fortes: menos que a meta do dia, mas nenhum forte ficou de fora. */
  const soFortes = falta > 0 && aprovados.length > 0 && !fracosMarcados.length && fortes.length === aprovados.length
  // 1.6.3: "1 corte, com mais de 1 min" / "3 cortes, nenhum com mais de 1 min" (nada de "só os 1 corte", "0 com…")
  // 1.7.4: canal que não pede cortes longos não ouve falar de 1 minuto
  const comLongos = (n: number, l: number) => exigidos <= 0 ? '' : n === 1 ? (l ? ', com mais de 1 min' : ', com menos de 1 min')
    : l === 0 ? ', nenhum com mais de 1 min' : l === n ? ', todos com mais de 1 min' : `, ${l} com mais de 1 min`
  // vídeo curto (menos de 10 min no total): rende poucos cortes; o aviso diz isso em vez de prometer reservas
  const duracaoVideos = lote.videos.reduce((t, v) => t + (v.duracao || 0), 0)
  const videoCurto = duracaoVideos > 0 && duracaoVideos < 600
  const oQueSobra = reservas.length ? ' Os outros ficam nas reservas, caso queira usar algum.'
    : sugestoes.length ? ' Há outras ideias em “Mais sugestões”, no fim da lista.'
    : videoCurto ? ` ${lote.videos.length > 1 ? 'Os vídeos têm' : 'O vídeo tem'} só ${duracaoLonga(duracaoVideos)} e não ${fortes.length === 1 ? 'rendeu outro trecho bom' : 'renderam mais trechos bons'}. Para fechar os ${metaPostar} do lote, junte outro vídeo.`
    : ` Não sobrou outro trecho bom. Para fechar os ${metaPostar} do lote, junte outro vídeo.`
  const reservasOrdenadas = [...reservas].sort((a, b) => Number(ehForte(b)) - Number(ehForte(a)) || b.forca - a.forca)
  const algumaAutomacao = plano.cortes.some((c) => resumoAutomacao(c, padroes).length > 0)
  const pendencias = [
    falta > 0 && !soFortes && `Falta ${plural(falta, 'corte', 'cortes')} para fechar os ${metaPostar} do lote`,
    longos < exigidos && `Falta ${plural(exigidos - longos, 'corte', 'cortes')} com mais de 1 min (a regra pede ${exigidos} para monetizar)`,
    ...repetidos.map((h) => `Dois cortes estão às ${h}: troque o horário de um deles`),
  ].filter(Boolean) as string[]

  // Pede ao motor para redistribuir os horários e aplica POR ID (a ordem que volta pode ser outra).
  async function redistribuir(msgOk: string) {
    setReagendando(true)
    try {
      if (!(await edit.salvar())) return
      const r = await api.reagendar(lote.id)
      const novos = r.plano?.modo === 'cortes' ? r.plano.cortes : []
      edit.mudar((p) => { if (p.modo === 'cortes') p.cortes.forEach((c) => { c.horario = novos.find((x) => x.id === c.id)?.horario ?? '' }); return p })
      toast.ok(msgOk)
    } catch (e) {
      toast.erro(e)
    } finally {
      setReagendando(false)
    }
  }

  async function trocar(reservaId: string, alvoId: string) {
    edit.mudar((p) => {
      if (p.modo !== 'cortes') return p
      const res = p.cortes.find((c) => c.id === reservaId)
      const alvo = p.cortes.find((c) => c.id === alvoId)
      if (res) { res.aprovado = true; res.reserva = false }
      if (alvo) { alvo.aprovado = false; alvo.reserva = true }
      return p
    })
    await redistribuir('Trocado. Os horários foram redistribuídos.')
  }

  async function gerar(lista: Corte[] = aprovados, soOsFortes = soFortes, horariosNovos = false, seguro = false) {
    const problemas: string[] = []
    const nLongos = lista.filter((c) => c.duracao_estimada >= longoMin).length
    if (nLongos < exigidos) problemas.push(`Só ${nLongos} dos ${exigidos} cortes longos ${nLongos === 1 ? 'passa' : 'passam'} de 1 minuto (a regra do canal pede ${exigidos}).`)
    if (musicaSumiu) problemas.push('A música escolhida foi apagada da biblioteca: os vídeos saem sem música. Troque em “Opções do lote”.')
    // só os fortes foi escolha: os horários sem corte ficam vazios de propósito
    if (!soOsFortes) for (const h of horarios) if (!lista.some((c) => c.horario === h)) problemas.push(`O horário das ${h} ficou vazio. Use uma reserva.`)
    // horários acabaram de ser redistribuídos: não há repetidos
    if (!horariosNovos) for (const h of repetidos) if (lista.filter((c) => c.horario === h).length > 1) problemas.push(`Dois cortes estão às ${h}.`)
    if (problemas.length && !(await confirmar({
      titulo: seguro ? 'Gerar no modo seguro assim mesmo?' : 'Gerar os vídeos assim mesmo?',
      texto: <ul className="list-disc space-y-1 pl-5">{problemas.map((p) => <li key={p}>{p}</li>)}</ul>,
      confirmar: seguro ? 'Gerar no modo seguro assim mesmo' : 'Gerar assim mesmo',
    }))) return false
    if (await edit.salvar()) { (seguro && aoGerarSeguro ? aoGerarSeguro : aoRenderizar)(lista.map((c) => c.id)); return true }
    return false
  }

  /** Tira os fracos do lote (viram reservas, continuam visíveis) e gera só os fortes. */
  async function gerarSoOsFortes() {
    const fracos = new Set(fracosMarcados.map((c) => c.id))
    const ids = new Set(fortes.map((c) => c.id))
    if (!ids.size) return
    // fortes de fora (reservas ou desligados) entram e precisam de horário
    const entram = fortes.some((c) => !c.aprovado)
    edit.mudar((p) => {
      if (p.modo === 'cortes') p.cortes.forEach((c) => {
        if (fracos.has(c.id)) { c.aprovado = false; c.reserva = true }
        else if (ids.has(c.id)) { c.aprovado = true; c.reserva = false }
      })
      return p
    })
    setExtrasAbertos(true)
    await new Promise((r) => setTimeout(r, 0))
    if (entram) await redistribuir('Os fortes das reservas entraram. Os horários foram redistribuídos.')
    await gerar(fortes, true, entram)
  }

  /** Põe uma reserva no lote (sem tirar outro) e redistribui os horários. */
  async function usarReserva(id: string) {
    edit.mudar((p) => {
      if (p.modo !== 'cortes') return p
      const c = p.cortes.find((x) => x.id === id)
      if (c) { c.aprovado = true; c.reserva = false }
      return p
    })
    await new Promise((r) => setTimeout(r, 0))
    await redistribuir('Reserva incluída. Os horários foram redistribuídos.')
  }

  /** Traz uma das "Outras ideias" para o lote (id novo), no lugar de um corte ou a mais, e redistribui os horários. */
  async function usarSugestao(sid: string, alvoId?: string) {
    const ideia = sugestoes.find((x) => x.id === sid)
    if (ideia?.exige_consentimento && !(await confirmar({
      titulo: 'A pessoa autorizou?',
      texto: 'Este trecho fala da vida de outra pessoa (salário, aposentadoria, aluguel…). Só use se ela deixou; sem a autorização, deixe esta ideia de fora.',
      confirmar: 'A pessoa autorizou, usar', focoCancelar: true,
    }))) return
    edit.mudar((p) => {
      if (p.modo !== 'cortes') return p
      const s = p.sugestoes?.find((x) => x.id === sid)
      if (!s) return p
      const maior = Math.max(0, ...p.cortes.map((c) => Number(/^C(\d+)$/.exec(c.id)?.[1] ?? 0)))
      const alvo = alvoId ? p.cortes.find((c) => c.id === alvoId) : undefined
      p.cortes.push({ ...structuredClone(s), id: `C${maior + 1}`, aprovado: true, reserva: false, sugestao: true, veio_de: s.id, horario: alvo?.horario ?? '',
        ...(s.exige_consentimento ? { consentimento_confirmado: true } : {}) })
      p.sugestoes = (p.sugestoes ?? []).filter((x) => x.id !== sid)
      if (alvo) { alvo.aprovado = false; alvo.reserva = true }
      return p
    })
    setExtrasAbertos(true)
    await new Promise((r) => setTimeout(r, 0))
    await redistribuir(alvoId ? 'Trocado. O corte de antes virou reserva e os horários foram redistribuídos.' : 'Ideia incluída no lote. Os horários foram redistribuídos.')
  }

  function tocar(video: string, inicio: number, fim: number) {
    const ir = () => {
      const v = player.current
      if (!v) return
      v.currentTime = Math.max(0, inicio - 0.5)
      setAtual(v.currentTime)
      pararEm.current = fim + 0.4
      void v.play().catch(() => {})
    }
    const esperar = !!assistindo || video !== videoId || !mostraPlayer
    setAssistindo(null)
    if (estreita) verPlayer()
    if (video !== videoId) setVideoId(video)
    setTimeout(ir, esperar ? 400 : 0)
  }

  /** "Corrigir…" uma palavra que o app não entendeu: vira troca no "jeito de falar" do canal do lote. */
  async function corrigirPalavra(errada: string, certa: string) {
    const de = errada.trim().toLowerCase()
    if (!de || /\s/.test(de)) { toast.erro('Dá para corrigir uma palavra por vez.'); return false }
    try {
      const cfg = await api.config()
      const canal = lote.canal || ''
      const linhas = (cfg.jeito_de_falar?.[canal] ?? '').split('\n').filter((l) => l.trim() && l.split('=')[0].trim().toLowerCase() !== de)
      await api.salvarConfig({ jeito_de_falar: { ...(cfg.jeito_de_falar ?? {}), [canal]: [...linhas, `${de} = ${certa}`].join('\n') } })
      toast.ok(`“${certa}” vai sair certo nas legendas deste canal (Configurações › Lote e regras › Jeito de falar).`)
      return true
    } catch (e) {
      toast.erro(e)
      return false
    }
  }

  /** "Liberar sempre este nome neste canal" (o app para de bipar o nome nos próximos lotes do canal). */
  async function liberarNome(nome: string) {
    const canal = lote.canal || ''
    try {
      await api.liberarNome(canal, nome)          // o aviso com "Desfazer" vem do painel
      return true
    } catch (e) {
      toast.erro(e)
      return false
    }
  }

  async function desfazerNome(nome: string) {
    try { await api.tirarNomeLiberado(lote.canal || '', nome) } catch (e) { toast.erro(e) }
  }

  /** Parte 1/2: a outra parte fora dos cortes do dia, ou a Parte 2 marcada antes da 1 (conferido a cada mudança). */
  function avisosParte(c: Corte) {
    if (!c.parte || !c.aprovado) return []
    const mesmo = (x: Corte) => x.id !== c.id && x.parte && (c.parte!.grupo ? x.parte.grupo === c.parte!.grupo : x.parte.de === c.parte!.de && x.parte.n !== c.parte!.n)
    const outra = plano.cortes.find(mesmo)
    const sug = sugestoes.find(mesmo)
    const n = c.parte.n === 1 ? 2 : 1
    const out: { texto: string; acao?: { rotulo: string; fazer: () => void } }[] = []
    if (!outra || !outra.aprovado) {
      out.push({
        texto: `A Parte ${n} ficou fora dos cortes do dia: sem ela, a história fica pela metade.`,
        acao: outra ? { rotulo: `Usar a Parte ${n}`, fazer: () => (outra.reserva ? usarReserva(outra.id) : edit.mudarCorte(outra.id, (x) => { x.aprovado = true })) }
          : sug ? { rotulo: `Usar a Parte ${n}`, fazer: () => usarSugestao(sug.id) } : undefined,
      })
    } else if (c.horario && outra.horario) {
      const p1 = c.parte.n === 1 ? c : outra
      const p2 = c.parte.n === 1 ? outra : c
      if (p2.horario < p1.horario) {
        out.push({ texto: `A Parte 2 está às ${p2.horario}, antes da Parte 1 (${p1.horario}).`,
          acao: { rotulo: 'Trocar os horários', fazer: () => edit.mudar((p) => {
            if (p.modo !== 'cortes') return p
            const a = p.cortes.find((x) => x.id === p1.id)
            const b = p.cortes.find((x) => x.id === p2.id)
            if (a && b) [a.horario, b.horario] = [b.horario, a.horario]
            return p
          }) } })
      }
    }
    return out
  }

  function juntarOutroVideo() {
    const arquivos = lote.originais_apagados ? [] : lote.videos.map((v) => v.caminho ?? '').filter(Boolean)
    nav('/estudio', { state: { canal: lote.canal, modo: 'cortes', arquivos } })
  }

  function buscar(t: number) {
    setAtual(t)
    if (player.current) player.current.currentTime = t
  }
  function selecionar(c: Corte) {
    setSelecionado(c.id)
    setAssistindo(null)
    const t = c.trechos[0]
    if (!t) return
    if (t.video !== videoId) setVideoId(t.video)
    setTimeout(() => buscar(t.inicio), t.video !== videoId ? 300 : 0)
  }

  // Guarda quais cortes mudaram algo que aparece no vídeo (para sugerir "Atualizar prévia").
  function mudarCorte(c: Corte, fn: (c: Corte) => void) {
    const visual = (x: Corte) => JSON.stringify([x.trechos, x.modo, x.tirar_pausas, x.desfocar, x.extras ?? [], x.legenda_trocas ?? []])
    const depois = structuredClone(c)
    fn(depois)
    edit.mudarCorte(c.id, fn)
    if (visual(depois) !== visual(c)) setMudados((s) => new Set(s).add(c.id))
  }

  async function previa(c: Corte) {
    if (!(await edit.salvar())) return
    try {
      edit.marcarLocal((p) => { if (p.modo === 'cortes') { const x = p.cortes.find((y) => y.id === c.id); if (x) x.previa_estado = 'gerando' } })
      await api.gerarPrevia(lote.id, c.id)
      recarregar()
      setMudados((s) => { const n = new Set(s); n.delete(c.id); return n })
    } catch (e) {
      toast.erro(e)
      edit.marcarLocal((p) => { if (p.modo === 'cortes') { const x = p.cortes.find((y) => y.id === c.id); if (x) x.previa_estado = 'erro' } })
    }
  }

  useEffect(() => {
    const v = player.current
    if (!v) return
    const f = () => {
      setAtual(v.currentTime)
      if (pararEm.current != null && v.currentTime >= pararEm.current) { pararEm.current = null; v.pause() }
    }
    v.addEventListener('timeupdate', f)
    return () => v.removeEventListener('timeupdate', f)
  }, [videoId, video?.url])

  const faixas = plano.cortes.flatMap((c) => c.trechos.filter((t) => t.video === videoId).map((t) => ({
    chave: c.id, rotulo: rotuloCorte(c, numero[c.id]), inicio: t.inicio, fim: t.fim, selecionada: c.id === selecionado, apagada: !c.aprovado,
  })))

  const sel = plano.cortes.find((c) => c.id === selecionado)
  const emPrevia = plano.cortes.find((c) => c.id === assistindo && c.previa_url)

  const comIA = (lote.opcoes?.acesso_claude ?? config?.acesso_claude ?? 'offline') !== 'offline' && lote.opcoes?.avaliador !== 'heuristica'
  return (
    <div>
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.08fr)] 2xl:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
        {/* esquerda: vídeo original e linha do tempo */}
        <div className="min-w-0">
          <div ref={refPlayer} className="scroll-mt-4 space-y-4 xl:sticky xl:top-6">
            {!mostraPlayer && (
              <button type="button" onClick={() => setPlayerAberto(true)} aria-expanded={false}
                className="flex w-full items-center gap-2 rounded-xl border border-linha bg-painel px-4 py-2.5 text-left text-[13px] hover:border-linha2">
                <Play className="h-4 w-4 text-primario-claro" aria-hidden />
                <span className="font-medium text-texto">Vídeo original e linha do tempo</span>
                <span className="text-texto3">· abre sozinho quando você toca um trecho</span>
                <ChevronDown className="ml-auto h-4 w-4 text-texto2" aria-hidden />
              </button>
            )}
            {mostraPlayer && estreita && (
              <Botao tam="sm" variante="fantasma" icone={ChevronDown} className="-mb-2 [&>svg]:rotate-180" onClick={() => setPlayerAberto(false)}>Recolher o vídeo original</Botao>
            )}
            {mostraPlayer && <Cartao className="overflow-hidden">
              {emPrevia ? (
                <>
                  <div className="flex items-center justify-between gap-3 border-b border-linha px-4 py-2.5">
                    <span className="flex min-w-0 items-center gap-2 text-[13px] font-medium">
                      <Clock className="h-3.5 w-3.5 shrink-0 text-primario-claro" />
                      <span className="truncate">Prévia do corte das {rotuloCorte(emPrevia, numero[emPrevia.id])}</span>
                    </span>
                    <Botao tam="sm" variante="fantasma" icone={ArrowLeft} onClick={() => setAssistindo(null)}>Vídeo original</Botao>
                  </div>
                  <div className="flex justify-center bg-black">
                    <Video key={emPrevia.previa_url} src={emPrevia.previa_url} controls autoPlay
                      className="aspect-[9/16] h-[min(58vh,600px)]" textoSem="Prévia indisponível" />
                  </div>
                  <p className="border-t border-linha px-4 py-2 text-center text-[12px] text-texto3">Prévia em qualidade reduzida, só para revisar. O vídeo final sai em 1080p.</p>
                </>
              ) : (
                <>
                  <div className="flex items-center justify-between gap-3 border-b border-linha px-4 py-2">
                    <span className="shrink-0 text-[13px] font-medium">Vídeo original</span>
                    {lote.videos.length > 1 && lote.videos.length <= 4 && (
                      <div className="-my-1 flex min-w-0 gap-1 overflow-x-auto py-1" role="tablist" aria-label="Vídeos do lote">
                        {lote.videos.map((v, i) => (
                          <button key={v.id} type="button" role="tab" aria-selected={v.id === videoId} onClick={() => setVideoId(v.id)}
                            title={`Arquivo ${v.nome}`}
                            className={cx('flex shrink-0 items-center gap-2 rounded-lg border py-1 pl-2.5 pr-2.5 text-left text-[12px] 2xl:pl-1 transition-colors',
                              v.id === videoId ? 'border-primario-borda/60 bg-primario-fundo text-texto' : 'border-transparent text-texto2 hover:bg-painel2 hover:text-texto')}>
                            <Miniatura src={v.miniatura_url} className="hidden h-7 w-12 rounded-[5px] 2xl:block" />
                            <span className="leading-4">
                              <span className="block font-medium">Vídeo {i + 1}</span>
                              <span className="num block text-texto3">{v.duracao >= 60 ? `${Math.round(v.duracao / 60)} min` : `${Math.round(v.duracao)} s`}{horaGravacao(v) ? ` · ${horaGravacao(v)}` : ''}</span>
                            </span>
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                  {lote.videos.length > 4 && (
                    <div className="border-b border-linha px-4 py-2.5"><VideosPorCamera videos={lote.videos} atual={videoId} escolher={setVideoId} /></div>
                  )}
                  <Video ref={player} key={videoId} src={video?.url || null} poster={video?.miniatura_url}
                    controls className="aspect-video w-full" textoSem="O vídeo original aparece aqui" />
                </>
              )}
            </Cartao>}
            {mostraPlayer && <Cartao className="p-4">
              <LinhaDoTempo dados={tl.dados} carregando={tl.carregando} faixas={faixas} atual={atual} aoBuscar={buscar}
                aoEscolher={(id) => setSelecionado(id)} />
            </Cartao>}
            {sel && mostraPlayer && (
              <div className="rounded-xl border border-linha bg-painel2/40 px-4 py-3 text-[13px] text-texto2">
                <span className="font-semibold text-texto">{rotuloCorte(sel, numero[sel.id])}</span> · {sel.titulo_gancho}
                <span className="text-texto3"> · {duracaoLonga(sel.duracao_estimada)} depois de tirar as pausas</span>
              </div>
            )}
          </div>
        </div>

        {/* direita: lista de cortes */}
        <div className="min-w-0">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex min-w-0 items-center gap-2">
              <Segmentado tam="sm" className="flex-nowrap" valor={ordem} mudar={setOrdem} opcoes={[
                { valor: 'nota', rotulo: <>Por nota</>, icone: Trophy },
                { valor: 'video', rotulo: <>Por ordem</>, icone: ListOrdered },
              ]} />
              <IndicadorSalvo estado={edit.estado} tentar={edit.salvar} />
            </div>
            {/* as ações novas ficam com nome à vista; as de sempre vão para "Mais" (a barra quebra a linha se faltar espaço) */}
            <div className="ml-auto flex flex-wrap items-center justify-end gap-1">
              <Botao tam="sm" variante={opcoesAbertas ? 'suave' : 'secundario'} icone={SlidersHorizontal} aria-expanded={opcoesAbertas} aria-controls="opcoes-lote"
                title="Música, busca na fala, corte à mão, pedido e selo deste lote" onClick={() => setOpcoesAbertas((v) => !v)}>
                Opções do lote{seloCurto && <span className="num font-normal text-texto2" title="Selo deste lote"> · {seloCurto}</span>}<ChevronDown className={cx('h-3.5 w-3.5 transition-transform', opcoesAbertas && 'rotate-180')} />
              </Botao>
              <MenuMais itens={[
                { icone: CircleCheck, rotulo: 'Só os aprovados pelo revisor', dica: 'Deixa de fora os que o revisor sugeriu descartar. As reservas ficam como estão.',
                  fazer: () => edit.mudar((p) => { if (p.modo === 'cortes') p.cortes.forEach((c) => { if (!c.reserva) c.aprovado = c.critica?.veredito !== 'rejeitar' }); return p }) },
                { icone: Clock, rotulo: 'Redistribuir horários', dica: 'Põe os cortes marcados nos horários do canal (os longos e os mais fortes às 18h e 21h).',
                  carregando: reagendando, fazer: () => redistribuir('Horários redistribuídos.') },
              ]} />
            </div>
          </div>
          {/* tudo o que vale para o lote inteiro mora aqui, recolhido: a revisão começa pelos cortes */}
          <section id="opcoes-lote" ref={refOpcoes} tabIndex={-1} hidden={!opcoesAbertas} aria-label="Opções do lote" className="mb-4 rounded-card border border-linha bg-painel2/30 p-3.5">
      {(plano.pedido || plano.aviso_pedido || comIA) && (
        <div className="mb-3"><PedidoDoLote loteId={lote.id} pedido={plano.pedido ?? lote.opcoes?.pedido} aviso={plano.aviso_pedido} comIA={comIA} aoRefazer={recarregar}
          regraLote={`${plural(metaPostar, 'corte', 'cortes')}${exigidos > 0 ? ` com ${plural(exigidos, 'longo', 'longos')}` : ''}`} /></div>
      )}
          <MusicaDoLote valor={plano.musica} canal={lote.canal}
            mudar={(m) => edit.mudar((p) => { if (p.modo === 'cortes') p.musica = m; return p })} />
          {/* 1.6.2 (R3): achar uma palavra na fala de todos os vídeos e criar um corte dali */}
          <BuscaFala loteId={lote.id} videos={lote.videos} aoTocar={tocar} className="mb-3"
            aoCriar={lote.originais_apagados ? undefined : (t) => { setTrechoBusca(t); setMeusTrechos(true) }} />
          {(lote.selo_serie?.texto || (seloLote?.mostrar && seloLote.tipo === 'episodio')) && (
            <div className="mb-3 flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-texto2">
              <span>{lote.selo_serie?.texto ? 'Selo do desafio neste lote:' : 'Selo deste lote (fica fixo ao gerar):'}</span>
              <span className="num rounded-full bg-black/60 px-2.5 py-0.5 font-sans text-[13px] font-bold text-white ring-1 ring-inset ring-white/10">{lote.selo_serie?.texto || seloLote?.texto}</span>
              {seloLote?.tipo === 'episodio' && !editandoEp && <Botao tam="sm" variante="fantasma" onClick={() => { setEpNovo(seloLote.ep ?? lote.selo_serie?.ep ?? 1); setEditandoEp(true) }}>Trocar número</Botao>}
              {editandoEp && (
                <span className="flex items-center gap-1.5">
                  <label htmlFor="ep-lote" className="sr-only">Número do episódio</label>
                  <input id="ep-lote" type="number" min={1} className="campo num h-8 w-20" value={epNovo ?? ''} onChange={(e) => setEpNovo(e.target.value === '' ? null : Number(e.target.value))}
                    onKeyDown={(e) => { if (e.key === 'Enter') void salvarEp() }} />
                  <Botao tam="sm" disabled={epNovo == null || epNovo < 1} onClick={salvarEp}>Usar</Botao>
                  <Botao tam="sm" variante="fantasma" onClick={() => setEditandoEp(false)}>Cancelar</Botao>
                </span>
              )}
              {lote.selo_serie?.texto && seloLote?.tipo !== 'episodio' && <Botao tam="sm" variante="fantasma" carregando={atualizandoSelo} onClick={atualizarSelo}>Atualizar</Botao>}
              <span className="w-full text-[12px] leading-4 text-texto3">{seloLote?.tipo === 'episodio'
                ? (lote.selo_serie?.texto ? 'Gerar de novo mantém este número.' : 'O número só é gasto quando o lote é gerado pela 1ª vez.')
                : '“Atualizar” recalcula com os valores anotados para o dia da gravação, ao gerar os vídeos.'}</span>
            </div>
          )}
              <div className="flex flex-wrap gap-2">
              <Botao tam="sm" variante="secundario" icone={Scissors} onClick={() => setMeusTrechos(true)}
                title={`Marque à mão os pedaços de um ou mais vídeos e crie um corte (sem IA)${canalLote?.recursos?.motorista ? '. Bom para as novelinhas' : ''}`}>Meus trechos</Botao>
              {temGoPro && (
                <Botao tam="sm" variante="secundario" icone={Camera} onClick={() => setVistas(true)}
                  title={canalLote?.recursos?.motorista ? 'Escolha o recorte em pé da estrada e do interior, para as cenas sem ninguém na câmera' : 'Escolha o recorte em pé de cada vista da câmera, para as cenas sem ninguém na tela'}>Vistas da GoPro</Botao>
              )}
              </div>
          </section>
          {!opcoesAbertas && musicaSumiu && (
            <Aviso tipo="alerta" className="mb-3" titulo="Os vídeos vão sair sem música"
              acao={<Botao tam="sm" onClick={abrirOpcoes}>Escolher outra</Botao>}>A faixa escolhida para este lote foi apagada da biblioteca.</Aviso>
          )}
          {!opcoesAbertas && plano.aviso_pedido && (
            <Aviso tipo="alerta" className="mb-3" titulo="Sobre o seu pedido"
              acao={<Botao tam="sm" onClick={abrirOpcoes}>Ver o pedido</Botao>}>{plano.aviso_pedido}</Aviso>
          )}
          {(poucosFortes || (soFortes && fortes.length < metaPostar)) && (
            <Aviso tipo={poucosFortes ? 'alerta' : 'info'} icone={poucosFortes ? AlertTriangle : Info} className="mb-3"
              titulo={<span className="num">{textoFortes} <span className="font-normal text-texto2">— {lote.opcoes?.quantidade ? 'você pediu' : 'a regra pede'} {metaPostar}{exigidos > 0 && ` e ${plural(exigidos, 'longo', 'longos')}`}</span></span>}>
              {poucosFortes
                ? (fortes.length
                  ? <>Gerando só os fortes, {fortes.length === 1 ? 'sai 1 corte' : `saem ${fortes.length} cortes`}{comLongos(fortes.length, longosFortes)}. Os outros têm nota baixa ou o revisor sugere descartar.</>
                  : <>Nenhum corte forte: os marcados têm nota baixa ou o revisor sugere descartar.{oQueSobra}</>)
                : <>{fortes.length === 1 ? 'Vai ser gerado só o corte forte' : `Vão ser gerados só os ${fortes.length} cortes fortes`}{comLongos(fortes.length, longosFortes)}.{oQueSobra}</>}
              {/* as escolhas: mesmo estilo, mesma linha (o texto quebra dentro do botão quando falta largura) */}
              <div className={cx('mt-2.5 grid gap-2', [poucosFortes, reservas.length > 0, true].filter(Boolean).length === 3 ? 'grid-cols-3' : 'grid-cols-2')}>
                {poucosFortes && (
                  <Botao tam="sm" className={ESCOLHA} disabled={!fortes.length || !!lote.originais_apagados} carregando={gerando}
                    title={`${rotuloSoFortes}: os fracos saem do lote e viram reservas`} onClick={gerarSoOsFortes}>
                    Gerar só os fortes ({fortes.length})
                  </Botao>
                )}
                {reservas.length > 0 && (
                  <Botao tam="sm" className={ESCOLHA} aria-expanded={completando} title="Mostra as reservas, com a nota e o motivo de cada uma"
                    onClick={() => setCompletando((v) => !v)}>
                    Completar com reservas ({reservas.length})<ChevronDown className={cx('h-3.5 w-3.5 shrink-0 transition-transform', completando && 'rotate-180')} />
                  </Botao>
                )}
                <Botao tam="sm" className={ESCOLHA} onClick={juntarOutroVideo}
                  title="Abre o Estúdio no mesmo canal, com os vídeos deste lote, para juntar mais material e analisar de novo">
                  Juntar outro vídeo
                </Botao>
              </div>
              {completando && reservas.length > 0 && (
                <ul className="mt-3 divide-y divide-linha overflow-hidden rounded-lg border border-linha bg-painel">
                  {reservasOrdenadas.map((c) => {
                    const porque = c.critica?.veredito === 'rejeitar' && c.critica.problemas[0] ? `Revisor sugere descartar: ${motivoCurto(c.critica.problemas[0])}` : c.motivo ? motivoCurto(c.motivo) : ''
                    return (
                      <li key={c.id} className="flex items-center gap-3 px-3 py-2">
                        <NotaPalavra nota={c.forca} className="shrink-0" />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-[13px] font-medium text-texto" title={c.titulo_gancho}>{c.titulo_gancho}</span>
                          <span className="num block truncate text-[12px] text-texto3" title={porque}>{duracaoLonga(c.duracao_estimada)}{porque ? ` · ${porque}` : ''}</span>
                        </span>
                        <Botao tam="sm" carregando={reagendando} onClick={() => usarReserva(c.id)}>Usar</Botao>
                      </li>
                    )
                  })}
                </ul>
              )}
            </Aviso>
          )}
          {pend && !fatSalvo && (
            <div className="mb-3 flex flex-wrap items-center gap-x-3 gap-y-1.5 rounded-xl border border-info/25 bg-info/[0.06] px-3.5 py-2" role="group" aria-labelledby="fat-pend"
              title="O selo do desafio (“DIA N · META…”) usa o valor do dia da gravação. Sem ele, o selo fica para depois.">
              <label id="fat-pend" htmlFor="fat-pend-valor" className="text-[14px] font-medium text-texto">{pend.pergunta}</label>
              <span className="flex min-w-[220px] flex-1 gap-2">
                {(pend.unidade ?? 'R$') === 'R$'
                  ? <CampoDinheiro id="fat-pend-valor" className="min-w-0 flex-1" valor={fatValor} mudar={setFatValor} aoEnter={salvarFaturamentoDoDia} descrito="fat-pend-ajuda" />
                  : <span className="flex min-w-0 flex-1 items-center gap-2"><input id="fat-pend-valor" type="number" inputMode="decimal" className="campo num min-w-0 flex-1" value={fatValor ?? ''} aria-describedby="fat-pend-ajuda"
                      onChange={(e) => setFatValor(e.target.value === '' ? null : Number(e.target.value))} onKeyDown={(e) => { if (e.key === 'Enter') void salvarFaturamentoDoDia() }} /><span className="text-[13px] text-texto2">{pend.unidade}</span></span>}
                <Botao disabled={fatValor == null} carregando={fatSalvando} onClick={salvarFaturamentoDoDia}>Anotar</Botao>
              </span>
              <span id="fat-pend-ajuda" className="w-full text-[12px] leading-4 text-texto2">Para o selo do desafio no vídeo (“DIA N · META…”).</span>
            </div>
          )}
          {seloLote?.terminou && !lote.selo_serie?.texto && (
            <Aviso tipo="alerta" className="mb-3" titulo={`${seloLote.terminou.nome} terminou em ${dataCurta(seloLote.terminou.fim)}`}
              acao={<Link to={`/configuracoes?aba=canal${lote.canal ? `&canal=${encodeURIComponent(lote.canal)}` : ''}&novo_ciclo=1#serie`} className="text-[13px] font-semibold text-primario-claro hover:underline">Começar novo ciclo</Link>}>
              Este lote foi gravado depois do fim: o selo mostra o último dia{seloLote.texto ? ` (“${seloLote.texto}”)` : ''}. Comece um novo ciclo ou deixe o selo como está.
            </Aviso>
          )}
          <div className="space-y-3">
            {paraPostar.map((c, i) => (
              <Fragment key={c.id}>
              <CartaoCorte key={c.id} c={c} numero={numero[c.id]} loteId={lote.id} videos={lote.videos}
                selecionado={c.id === selecionado} longoMin={longoMin} aoSelecionar={() => selecionar(c)}
                mudar={(fn) => mudarCorte(c, fn)}
                aoPrevia={() => previa(c)}
                semOriginais={!!lote.originais_apagados}
                aoAssistir={() => { setSelecionado(c.id); if (c.previa_url) { setAssistindo(c.id); verPlayer() } }}
                conflitoHorario={horarioRepetido(c)} mudouDesdePrevia={mudados.has(c.id)}
                padroes={padroes} versao2={versao2} aoOuvir={tocar} avisarDesfazer={desfazer.mostrar} aoCorrigir={corrigirPalavra}
                aoLiberarNome={liberarNome} aoDesfazerNome={desfazerNome} semMemesAprovados={semMemesAprovados} avisosParte={avisosParte(c)} placas={placas} motorista={!!canalLote?.recursos?.motorista} />
              {/* a dica explica a linha da varinha do cartão logo acima */}
              {i === 0 && algumaAutomacao && (
                <Dica id="revisao-o-que-o-app-fez">
                  Cada corte mostra numa linha o que o app fez sozinho (repetições tiradas, bipes, enfeites). Clique nela para conferir e mudar.
                </Dica>
              )}
              </Fragment>
            ))}
          </div>
          {/* 1.6: corte feito à mão (Meus trechos), à vista no fim da lista */}
          <button type="button" onClick={() => setMeusTrechos(true)}
            className="mt-3 flex w-full items-center gap-3 rounded-card border border-dashed border-linha2 px-4 py-3 text-left transition-colors hover:border-primario-borda hover:bg-primario-fundo">
            <Scissors className="h-5 w-5 shrink-0 text-primario-claro" aria-hidden />
            <span className="min-w-0">
              <span className="block text-[14px] font-medium text-texto">Criar um corte à mão</span>
              <span className="block text-[12px] leading-[18px] text-texto3">Marque os pedaços que você quer, de até 5 vídeos, sem IA.{canalLote?.recursos?.motorista ? ' Ótimo para as novelinhas.' : ' Ótimo quando você já sabe o que quer.'}</span>
            </span>
          </button>
          {/* "Mais sugestões": reservas e outras ideias, recolhido no fim (o placar só conta os cortes de cima) */}
          <div ref={refExtras} className="scroll-mt-4" />
          <GrupoExtras titulo="Mais sugestões" n={reservas.length + sugestoes.length} aberto={extrasAbertos} mudar={setExtrasAbertos}
            resumo="Outras boas ideias com nota e motivo. Use se algum corte de cima não ficou bom.">
            <ParteExtras titulo="Reservas" descricao="já com prévia" itens={reservasOrdenadas} render={(c) => (
              <CartaoCorteCompacto key={c.id} c={c} selecionado={c.id === selecionado}
                miniatura={c.trechos[0] ? (urlMiniatura(lote.id, c.trechos[0].video, c.trechos[0].inicio + 1) ?? lote.videos.find((v) => v.id === c.trechos[0].video)?.miniatura_url) : null}
                motivo={c.critica?.veredito === 'rejeitar' && c.critica.problemas[0] ? `Revisor sugere descartar: ${motivoCurto(c.critica.problemas[0], 80)}` : motivoCurto(c.motivo || '', 90)}
                aoPrevia={() => { setSelecionado(c.id); if (c.previa_url) { setAssistindo(c.id); verPlayer() } else if (c.trechos[0]) tocar(c.trechos[0].video, c.trechos[0].inicio, c.trechos[0].fim) }}
                trocarPor={aprovados.map((a) => ({ id: a.id, rotulo: rotuloDe(a) }))} aoTrocar={(alvo) => trocar(c.id, alvo)}
                aoAdicionar={() => usarReserva(c.id)} ocupado={reagendando} />
            )} />
            <ParteExtras titulo="Outras ideias" descricao="ainda sem prévia; ganham uma ao entrar no lote" itens={sugestoes} render={(c) => (
              <CartaoCorteCompacto key={c.id} c={c} selecionado={c.id === selecionado}
                miniatura={c.trechos[0] ? (urlMiniatura(lote.id, c.trechos[0].video, c.trechos[0].inicio + 1) ?? lote.videos.find((v) => v.id === c.trechos[0].video)?.miniatura_url) : null}
                motivo={motivoCurto(c.exige_consentimento ? motivoSemConsentimento(c.motivo || '') : c.motivo || '', 90)}
                aoPrevia={() => { setSelecionado(c.id); if (c.trechos[0]) tocar(c.trechos[0].video, c.trechos[0].inicio, c.trechos[0].fim) }}
                trocarPor={aprovados.map((a) => ({ id: a.id, rotulo: rotuloDe(a) }))} aoTrocar={(alvo) => usarSugestao(c.id, alvo)}
                aoAdicionar={() => usarSugestao(c.id)} ocupado={reagendando} />
            )} />
          </GrupoExtras>
        </div>
      </div>

      {desfazer.elemento}
      {meusTrechos && <MeusTrechos aberto fechar={() => { setMeusTrechos(false); setTrechoBusca(null) }} lote={lote} motorista={!!canalLote?.recursos?.motorista} salvarAntes={edit.salvar} inicial={trechoBusca}
        aoCriar={(id) => { recarregar(); setSelecionado(id) }} />}
      {vistas && <VistasGoPro aberto fechar={() => setVistas(false)} lote={lote} motorista={!!canalLote?.recursos?.motorista} />}
      {/* rodapé fixo */}
      <div className="sticky bottom-0 z-20 -mx-8 mt-6 border-t border-linha bg-barra px-8 py-3.5 backdrop-blur">
        {/* 1.6.3: a prévia de algum marcado travou (ou deu erro) neste PC: avisa antes de gerar e oferece o modo seguro */}
        <AvisoGerar itens={aprovados} travouAntes={ultimaGeracaoTravou(lote)} gerando={gerando} desligado={!aprovados.length || !!lote.originais_apagados}
          aoSeguro={aoGerarSeguro ? () => gerar(aprovados, soFortes, false, true) : undefined} />
        <div className="flex items-center justify-between gap-6 max-[1279px]:gap-3">
          {/* placar do lote (estilo Rolo): quantos cortes marcados de quantos o dia pede */}
          <div className="flex shrink-0 items-center gap-2.5 border-r border-linha pr-4 max-[1279px]:pr-3" title={`${aprovados.length} de ${metaPostar} cortes marcados para postar`}>
            <Placar n={aprovados.length} de={metaPostar} className="text-[38px] max-[1279px]:text-[30px]" />
            {/* a duração total sai da frase e fica aqui, ao lado do placar (sobra espaço para a frase); abaixo de 1440 px some, como antes */}
            <span className="num text-[12px] leading-4 text-texto3 max-[1439px]:hidden">{duracaoLonga(total)}<br />no total</span>
          </div>
          {/* uma frase só: o que falta para fechar o dia (o resto fica na dica) */}
          {/* tela estreita (1366 com escala 125%): a frase fica inteira na 1ª linha e os links descem para a 2ª */}
          <p className="flex min-w-0 flex-1 items-center gap-2.5 text-[15px] font-medium max-[1279px]:flex-wrap max-[1279px]:gap-x-2 max-[1279px]:gap-y-0 max-[1279px]:text-[14px]" title={(poucosFortes ? pendencias : pendencias.slice(1)).join('\n') || undefined} aria-live="polite">
            {pendencias.length || poucosFortes
              ? <AlertTriangle className="h-[18px] w-[18px] shrink-0 text-atencao" />
              : <CircleCheck className="h-[18px] w-[18px] shrink-0 text-sucesso" />}
            <span className="truncate max-[1279px]:basis-[calc(100%-28px)]">{poucosFortes
              ? `Prefira só os fortes: ${plural(fortes.length, 'corte', 'cortes')}${comLongos(fortes.length, longosFortes)}${longosFortes < exigidos ? ` (a regra pede ${exigidos})` : ''}`
              : pendencias[0] ?? (soFortes
              ? `Só os fortes: ${plural(aprovados.length, 'corte', 'cortes')}${comLongos(aprovados.length, longos)} (${plural(falta, 'horário fica', 'horários ficam')} vazio${falta === 1 ? '' : 's'})`
              : `Tudo certo: ${plural(aprovados.length, 'corte', 'cortes')}${comLongos(aprovados.length, longos)}`)}</span>
            {!poucosFortes && falta > 0 && !soFortes && reservas.length + sugestoes.length > 0 && (
              <button type="button" className="shrink-0 rounded-md px-1 text-[13px] font-medium text-primario-claro hover:underline"
                onClick={() => { setExtrasAbertos(true); setTimeout(() => refExtras.current?.scrollIntoView({ block: 'start', behavior: 'smooth' }), 60) }}>
                Ver mais sugestões
              </button>
            )}
            {!poucosFortes && pendencias.length > 1 && <span className="shrink-0 text-[13px] font-normal text-texto3">e mais {plural(pendencias.length - 1, 'ajuste', 'ajustes')}</span>}
          </p>
          {poucosFortes ? (
            // o aviso aconselha gerar só os fortes: essa vira a ação principal; gerar todos fica como alternativa
            <span className="flex shrink-0 items-center gap-4">
              {aoGerarANoite && <Botao tam="lg" variante="fantasma" icone={Moon} disabled={!aprovados.length || !!lote.originais_apagados} carregando={gerando}
              title="Gera sozinho de madrugada, com o app aberto (as mesmas conferências do Gerar)" onClick={() => aoGerarANoite(aprovados.map((c) => c.id), soFortes)}>Gerar à noite</Botao>}
              <Botao tam="lg" variante="fantasma" disabled={!aprovados.length || !!lote.originais_apagados} carregando={gerando} onClick={() => gerar()}
                title="Gera todos os cortes marcados, inclusive os fracos">
                {rotuloRender ? rotuloRender(aprovados.length) : `Gerar os ${aprovados.length}`}
              </Botao>
              <Botao variante="primario" tam="lg" icone={Clapperboard} disabled={!fortes.length || !!lote.originais_apagados} carregando={gerando}
                title={lote.originais_apagados ? 'Os vídeos originais deste lote já foram apagados para liberar espaço.' : 'Os fracos saem do lote e viram reservas'}
                onClick={gerarSoOsFortes}>
                {rotuloSoFortes}
              </Botao>
            </span>
          ) : (
            <span className="flex shrink-0 items-center gap-4">
              {aoGerarANoite && <Botao tam="lg" variante="fantasma" icone={Moon} disabled={!aprovados.length || !!lote.originais_apagados} carregando={gerando}
              title="Gera sozinho de madrugada, com o app aberto (as mesmas conferências do Gerar)" onClick={() => aoGerarANoite(aprovados.map((c) => c.id), soFortes)}>Gerar à noite</Botao>}
              <Botao variante="primario" tam="lg" icone={Clapperboard} disabled={!aprovados.length || !!lote.originais_apagados} carregando={gerando}
                title={lote.originais_apagados ? 'Os vídeos originais deste lote já foram apagados para liberar espaço.' : undefined}
                onClick={() => gerar()}>
                {rotuloRender ? rotuloRender(aprovados.length) : `Gerar ${plural(aprovados.length, 'vídeo', 'vídeos')}`}
              </Botao>
            </span>
          )}
        </div>
      </div>
    </div>
  )
}

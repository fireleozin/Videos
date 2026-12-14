import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AlertTriangle, ArrowLeft, ChevronDown, CircleCheck, Clapperboard, Clock, Info, ListOrdered, Trophy } from 'lucide-react'
import { api, urlMiniatura } from '../../api/client'
import type { Config, Corte, Lote, PlanoCortes } from '../../api/types'
import { Aviso, Botao, Cartao, NotaPalavra, Segmentado, useConfirmar } from '../../components/ui'
import { useHorarios } from '../../lib/contexto'
import { Miniatura, Video } from '../../components/Midia'
import { CartaoCorteCompacto } from '../../components/CartaoCorteCompacto'
import { Dica } from '../../components/Dica'
import { GrupoExtras, ParteExtras } from '../../components/GrupoExtras'
import { useToastDesfazer } from '../../components/ToastDesfazer'
import { resumoAutomacao } from './automacao'
import type { PadroesAuto } from './automacao'
import { useToast } from '../../components/Toast'
import { useDados } from '../../lib/hooks'
import { cx, duracaoLonga, plural } from '../../lib/formato'
import { CartaoCorte, ehForte, motivoCurto, motivoSemConsentimento, rotuloCorte } from './CartaoCorte'
import { IndicadorSalvo } from './IndicadorSalvo'
import { LinhaDoTempo } from './LinhaDoTempo'
import type { usePlano } from './usePlano'

type Edit = ReturnType<typeof usePlano>

/** As escolhas do aviso de poucos cortes fortes: mesmo tamanho, texto quebra dentro do botão. */
const ESCOLHA = '!h-auto min-h-9 w-full !whitespace-normal py-1.5 text-center leading-[18px]'


export function RevisaoCortes({ lote, plano, edit, config, aoRenderizar, rotuloRender, recarregar, gerando }: {
  lote: Lote
  plano: PlanoCortes
  edit: Edit
  config?: Config
  aoRenderizar: (ids: string[]) => void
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
  const desfazer = useToastDesfazer()
  // padrões do lote para meme/comentário automáticos (Estilo dos vídeos); sem resposta, desligados
  const ap = useDados(api.aparencia, [])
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
  const longoMin = config?.duracao_longa_min ?? 62
  const exigidos = config?.cortes_longos ?? 2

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
  const metaPostar = config?.cortes_por_lote ?? 5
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
  const reservasOrdenadas = [...reservas].sort((a, b) => Number(ehForte(b)) - Number(ehForte(a)) || b.forca - a.forca)
  const algumaAutomacao = plano.cortes.some((c) => resumoAutomacao(c, padroes).length > 0)
  const pendencias = [
    falta > 0 && !soFortes && `Falta ${plural(falta, 'corte', 'cortes')} para fechar os ${metaPostar} do dia${reservas.length ? ' (tem reservas abaixo)' : ''}`,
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

  async function gerar(lista: Corte[] = aprovados, soOsFortes = soFortes, horariosNovos = false) {
    const problemas: string[] = []
    const nLongos = lista.filter((c) => c.duracao_estimada >= longoMin).length
    if (nLongos < exigidos) problemas.push(`Só ${nLongos} dos ${exigidos} cortes longos ${nLongos === 1 ? 'passa' : 'passam'} de 1 minuto (a regra do canal pede ${exigidos}).`)
    // só os fortes foi escolha: os horários sem corte ficam vazios de propósito
    if (!soOsFortes) for (const h of horarios) if (!lista.some((c) => c.horario === h)) problemas.push(`O horário das ${h} ficou vazio. Use uma reserva.`)
    // horários acabaram de ser redistribuídos: não há repetidos
    if (!horariosNovos) for (const h of repetidos) if (lista.filter((c) => c.horario === h).length > 1) problemas.push(`Dois cortes estão às ${h}.`)
    if (problemas.length && !(await confirmar({
      titulo: 'Gerar os vídeos assim mesmo?',
      texto: <ul className="list-disc space-y-1 pl-5">{problemas.map((p) => <li key={p}>{p}</li>)}</ul>,
      confirmar: 'Gerar assim mesmo',
    }))) return false
    if (await edit.salvar()) { aoRenderizar(lista.map((c) => c.id)); return true }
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
      confirmar: 'Ela autorizou, usar',
    }))) return
    edit.mudar((p) => {
      if (p.modo !== 'cortes') return p
      const s = p.sugestoes?.find((x) => x.id === sid)
      if (!s) return p
      const maior = Math.max(0, ...p.cortes.map((c) => Number(/^C(\d+)$/.exec(c.id)?.[1] ?? 0)))
      const alvo = alvoId ? p.cortes.find((c) => c.id === alvoId) : undefined
      p.cortes.push({ ...structuredClone(s), id: `C${maior + 1}`, aprovado: true, reserva: false, sugestao: true, veio_de: s.id, horario: alvo?.horario ?? '' })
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
    const esperar = !!assistindo || video !== videoId
    setAssistindo(null)
    if (video !== videoId) setVideoId(video)
    setTimeout(ir, esperar ? 400 : 0)
  }

  /** "Corrigir…" uma palavra que o app não entendeu: vira troca no "jeito de falar" do canal do lote. */
  async function corrigirPalavra(errada: string, certa: string) {
    const de = errada.trim().toLowerCase()
    if (!de || /\s/.test(de)) { toast.erro('Dá para corrigir uma palavra por vez.'); return false }
    try {
      const cfg = await api.config()
      const canal = lote.canal || 'danilo'
      const linhas = (cfg.jeito_de_falar?.[canal] ?? '').split('\n').filter((l) => l.trim() && l.split('=')[0].trim().toLowerCase() !== de)
      await api.salvarConfig({ jeito_de_falar: { ...(cfg.jeito_de_falar ?? {}), [canal]: [...linhas, `${de} = ${certa}`].join('\n') } })
      toast.ok(`“${certa}” vai sair certo nas legendas deste canal (Configurações › Lote e regras › Jeito de falar).`)
      return true
    } catch (e) {
      toast.erro(e)
      return false
    }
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
    const visual = (x: Corte) => JSON.stringify([x.trechos, x.modo, x.tirar_pausas, x.desfocar])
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

  return (
    <div>
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.08fr)] 2xl:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
        {/* esquerda: vídeo original e linha do tempo */}
        <div className="min-w-0">
          <div className="space-y-4 xl:sticky xl:top-6">
            <Cartao className="overflow-hidden">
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
                    {lote.videos.length > 1 && (
                      <div className="-my-1 flex min-w-0 gap-1 overflow-x-auto py-1" role="tablist" aria-label="Vídeos do lote">
                        {lote.videos.map((v, i) => (
                          <button key={v.id} type="button" role="tab" aria-selected={v.id === videoId} onClick={() => setVideoId(v.id)}
                            title={`Arquivo ${v.nome}`}
                            className={cx('flex shrink-0 items-center gap-2 rounded-lg border py-1 pl-2.5 pr-2.5 text-left text-[12px] 2xl:pl-1 transition-colors',
                              v.id === videoId ? 'border-primario-borda/60 bg-primario-fundo text-texto' : 'border-transparent text-texto2 hover:bg-painel2 hover:text-texto')}>
                            <Miniatura src={v.miniatura_url} className="hidden h-7 w-12 rounded-[5px] 2xl:block" />
                            <span className="leading-4">
                              <span className="block font-medium">Vídeo {i + 1}</span>
                              <span className="num block text-texto3">{v.duracao >= 60 ? `${Math.round(v.duracao / 60)} min` : `${Math.round(v.duracao)} s`}</span>
                            </span>
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                  <Video ref={player} key={videoId} src={video?.url || null} poster={video?.miniatura_url}
                    controls className="aspect-video w-full" textoSem="O vídeo original aparece aqui" />
                </>
              )}
            </Cartao>
            <Cartao className="p-4">
              <LinhaDoTempo dados={tl.dados} carregando={tl.carregando} faixas={faixas} atual={atual} aoBuscar={buscar}
                aoEscolher={(id) => setSelecionado(id)} />
            </Cartao>
            {sel && (
              <div className="rounded-xl border border-linha bg-painel2/40 px-4 py-3 text-[13px] text-texto2">
                <span className="font-semibold text-texto">{rotuloCorte(sel, numero[sel.id])}</span> · {sel.titulo_gancho}
                <span className="text-texto3"> · {duracaoLonga(sel.duracao_estimada)} depois de tirar as pausas</span>
              </div>
            )}
          </div>
        </div>

        {/* direita: lista de cortes */}
        <div className="min-w-0">
          <div className="mb-3 flex items-center justify-between gap-2">
            <div className="flex min-w-0 items-center gap-2">
              <Segmentado tam="sm" valor={ordem} mudar={setOrdem} opcoes={[
                { valor: 'nota', rotulo: 'Melhor nota', icone: Trophy },
                { valor: 'video', rotulo: 'Ordem no vídeo', icone: ListOrdered },
              ]} />
              <IndicadorSalvo estado={edit.estado} tentar={edit.salvar} />
            </div>
            <div className="flex shrink-0 items-center gap-1 border-l border-linha pl-2">
              {/* abaixo de 1440 px os botões viram só ícone (com dica e nome para leitor de tela), para a barra caber numa linha */}
              {([
                { icone: CircleCheck, rotulo: 'Só os aprovados pelo revisor', curto: 'Só do revisor', dica: 'Deixa de fora os que o revisor sugeriu descartar (as reservas ficam como estão)',
                  fazer: () => edit.mudar((p) => { if (p.modo === 'cortes') p.cortes.forEach((c) => { if (!c.reserva) c.aprovado = c.critica?.veredito !== 'rejeitar' }); return p }) },
                { icone: Clock, rotulo: 'Redistribuir horários', curto: 'Horários', dica: 'Coloca os cortes marcados nos horários do canal (os longos e os mais fortes às 18h e 21h)',
                  fazer: () => redistribuir('Horários redistribuídos.') },
              ]).map((b) => (
                <Botao key={b.rotulo} tam="sm" variante="fantasma" icone={b.icone} title={`${b.rotulo}: ${b.dica}`} aria-label={b.rotulo} carregando={b.icone === Clock && reagendando} onClick={b.fazer}
                  className="max-[1279px]:w-8 max-[1279px]:px-0">
                  <span className="max-[1279px]:hidden">{b.curto}</span>
                </Botao>
              ))}
            </div>
          </div>
          {(poucosFortes || (soFortes && fortes.length < metaPostar)) && (
            <Aviso tipo={poucosFortes ? 'alerta' : 'info'} icone={poucosFortes ? AlertTriangle : Info} className="mb-3"
              titulo={<span className="num">{textoFortes} <span className="font-normal text-texto2">— a regra pede {metaPostar} e {plural(exigidos, 'longo', 'longos')}</span></span>}>
              {poucosFortes
                ? <>Gerando só os fortes saem {plural(fortes.length, 'corte', 'cortes')}, {longosFortes} com mais de 1 min. Os outros têm nota baixa ou o revisor sugere descartar.</>
                : <>Vão ser gerados só os {plural(fortes.length, 'corte forte', 'cortes fortes')}, {longosFortes} com mais de 1 min. Os outros ficam nas reservas, caso queira usar algum.</>}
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
          {plano.horas_camera?.aviso && (
            <p className="mb-3 flex items-start gap-2 rounded-lg border border-linha bg-painel2/50 px-3 py-2 text-[13px] leading-5 text-texto2" role="note">
              <Clock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-atencao" aria-hidden />
              <span><span className="font-medium text-texto">Horário dos selos desligado.</span> {plano.horas_camera.aviso}</span>
            </p>
          )}
          {algumaAutomacao && (
            <Dica id="revisao-o-que-o-app-fez" className="mb-3">
              Cada corte mostra numa linha o que o app fez sozinho (repetições tiradas, bipes, enfeites). Clique em “Ver e desfazer” para conferir e mudar.
            </Dica>
          )}
          <div className="space-y-3">
            {paraPostar.map((c) => (
              <CartaoCorte key={c.id} c={c} numero={numero[c.id]} loteId={lote.id} videos={lote.videos}
                selecionado={c.id === selecionado} longoMin={longoMin} aoSelecionar={() => selecionar(c)}
                mudar={(fn) => mudarCorte(c, fn)}
                aoPrevia={() => previa(c)}
                semOriginais={!!lote.originais_apagados}
                aoAssistir={() => { setSelecionado(c.id); if (c.previa_url) { setAssistindo(c.id); window.scrollTo({ top: 0, behavior: 'smooth' }) } }}
                conflitoHorario={horarioRepetido(c)} mudouDesdePrevia={mudados.has(c.id)}
                padroes={padroes} versao2={versao2} aoOuvir={tocar} avisarDesfazer={desfazer.mostrar} aoCorrigir={corrigirPalavra} />
            ))}
          </div>
          {/* "Mais sugestões": reservas e outras ideias, recolhido no fim (o placar só conta os cortes de cima) */}
          <GrupoExtras titulo="Mais sugestões" n={reservas.length + sugestoes.length} aberto={extrasAbertos} mudar={setExtrasAbertos}
            resumo="Outras boas ideias com nota e motivo. Use se algum corte de cima não ficou bom.">
            <ParteExtras titulo="Reservas" descricao="já com prévia" itens={reservasOrdenadas} render={(c) => (
              <CartaoCorteCompacto key={c.id} c={c} selecionado={c.id === selecionado}
                miniatura={c.trechos[0] ? (urlMiniatura(lote.id, c.trechos[0].video, c.trechos[0].inicio + 1) ?? lote.videos.find((v) => v.id === c.trechos[0].video)?.miniatura_url) : null}
                motivo={c.critica?.veredito === 'rejeitar' && c.critica.problemas[0] ? `Revisor sugere descartar: ${motivoCurto(c.critica.problemas[0], 80)}` : motivoCurto(c.motivo || '', 90)}
                aoPrevia={() => { setSelecionado(c.id); if (c.previa_url) { setAssistindo(c.id); window.scrollTo({ top: 0, behavior: 'smooth' }) } else if (c.trechos[0]) tocar(c.trechos[0].video, c.trechos[0].inicio, c.trechos[0].fim) }}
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
      {/* rodapé fixo */}
      <div className="sticky bottom-0 z-20 -mx-8 mt-6 border-t border-linha bg-fundo/90 px-8 py-3.5 backdrop-blur">
        <div className="flex items-center justify-between gap-6">
          {/* uma frase só: o que falta para fechar o dia (o resto fica na dica) */}
          <p className="flex min-w-0 items-center gap-2.5 text-[15px] font-medium" title={(poucosFortes ? pendencias : pendencias.slice(1)).join('\n') || undefined} aria-live="polite">
            {pendencias.length || poucosFortes
              ? <AlertTriangle className="h-[18px] w-[18px] shrink-0 text-atencao" />
              : <CircleCheck className="h-[18px] w-[18px] shrink-0 text-sucesso" />}
            <span className="truncate">{poucosFortes
              ? `Prefira só os fortes: ${plural(fortes.length, 'corte', 'cortes')}, ${longosFortes} com mais de 1 min${longosFortes < exigidos ? ` (a regra pede ${exigidos})` : ''}`
              : pendencias[0] ?? (soFortes
              ? `Só os fortes: ${plural(aprovados.length, 'corte', 'cortes')}, ${longos} com mais de 1 min (${plural(falta, 'horário fica', 'horários ficam')} vazio${falta === 1 ? '' : 's'})`
              : `Tudo certo: ${plural(aprovados.length, 'corte', 'cortes')}, ${longos} com mais de 1 min`)}</span>
            {!poucosFortes && pendencias.length > 1 && <span className="shrink-0 text-[13px] font-normal text-texto3">e mais {plural(pendencias.length - 1, 'ajuste', 'ajustes')}</span>}
            <span className="num shrink-0 text-[13px] font-normal text-texto3 max-[1439px]:hidden">· {duracaoLonga(total)} no total</span>
          </p>
          {poucosFortes ? (
            // o aviso aconselha gerar só os fortes: essa vira a ação principal; gerar todos fica como alternativa
            <span className="flex shrink-0 items-center gap-4">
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
            <Botao variante="primario" tam="lg" icone={Clapperboard} disabled={!aprovados.length || !!lote.originais_apagados} carregando={gerando}
              title={lote.originais_apagados ? 'Os vídeos originais deste lote já foram apagados para liberar espaço.' : undefined}
              onClick={() => gerar()}>
              {rotuloRender ? rotuloRender(aprovados.length) : `Gerar ${plural(aprovados.length, 'vídeo', 'vídeos')}`}
            </Botao>
          )}
        </div>
      </div>
    </div>
  )
}

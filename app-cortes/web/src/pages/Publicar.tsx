import { useEffect, useMemo, useState } from 'react'
import { useContaMudanca } from '../lib/sairSemSalvar'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { AlertTriangle, Check, CheckCircle2, EyeOff, Undo2, Clock, ExternalLink, Hash, History, Loader2, Plus, Send, X, BadgeCheck } from 'lucide-react'
import { api } from '../api/client'
import { apiCurta } from '../api/curta'
import type { CorteBiblioteca } from '../api/types'
import { useTrilha } from '../components/Layout'
import { Miniatura, Video } from '../components/Midia'
import { BotaoAbrirPasta, caminhoNoLote } from '../components/AbrirPasta'
import { infoRede, redesDe } from '../components/Postagem'
import { useToast } from '../components/Toast'
import { Aviso, Botao, BotaoCopiar, Cartao, ErroCarregar, Esqueleto, HoraPlacar, Pagina, Selo, Vazio } from '../components/ui'
import { useApp } from '../lib/contexto'
import { agoraHHMM, cx, diaDeEpoch, diaISO, diaMaiusculo, mmss, rotuloDia, situacaoHorario, textoHorario } from '../lib/formato'
import { useDados } from '../lib/hooks'
import { ComentarioFixar } from '../components/PosPostagem'
import { BotaoCelular, BotaoCelularDia } from '../components/EnviarCelular'
import { PostarInstagram, useRedes } from '../components/PostarInstagram'
import { GuiaAgendar } from '../components/Agendamento'
import { SeloAprovadoPeloApp } from '../components/FilaNoite'

const separar = (h: string) => h.split(/[\s,]+/).map((x) => x.trim()).filter(Boolean).map((x) => (x.startsWith('#') ? x : `#${x}`))
const eCurta = (c: CorteBiblioteca, v: string | null) => (c.versao === 'curta') === (v === 'curta')
const chave = (c: CorteBiblioteca) => `${c.lote}/${c.item_id}${c.versao === 'curta' ? '/curta' : ''}`

export default function Publicar() {
  useTrilha([{ rotulo: 'Compartilhar' }, { rotulo: 'Publicar' }])
  const toast = useToast()
  const { config } = useApp()
  const [q, setQ] = useSearchParams()
  const nav = useNavigate()
  const { dados, carregando, erro, recarregar, setDados } = useDados(() => api.cortes({ ordem: 'recentes' }))
  const { dados: redesPost, erro: erroRedes, recarregar: atualizarRedes } = useRedes(!!config?.postar_instagram)
  const [titulo, setTitulo] = useState('')
  const [descricao, setDescricao] = useState('')
  const [tags, setTags] = useState<string[]>([])
  const [novaTag, setNovaTag] = useState('')
  const [salvando, setSalvando] = useState<string | null>(null)
  const [verDescartados, setVerDescartados] = useState(false)
  const [descartando, setDescartando] = useState(false)

  const redesDo = (c: CorteBiblioteca) => redesDe(c.postado_em, c.modo, config)
  const postadoEm = (c: CorteBiblioteca) => c.postado_em ?? Object.fromEntries(redesDo(c).map((r) => [r, c.postado]))
  const completo = (c: CorteBiblioteca) => c.postado || redesDo(c).every((r) => postadoEm(c)[r])
  const diaDe = (c: CorteBiblioteca) => c.dia ?? diaDeEpoch(c.criado)

  // Fila: o que falta postar, agrupado por dia (mais recente primeiro) e em ordem de horário dentro do dia.
  const pendentes = useMemo(() => {
    const sel = (c: CorteBiblioteca) => c.lote === q.get('lote') && c.item_id === q.get('item') && eCurta(c, q.get('v'))
    const l = (dados ?? []).filter((c) => (!completo(c) && (verDescartados || !c.descartado)) || sel(c))
    // Hoje → Amanhã → dias seguintes; os dias que já passaram vão por último (Atrasados), do mais recente ao mais antigo
    const hoje = diaISO()
    return l.sort((a, b) => {
      const da = diaDe(a), db = diaDe(b)
      const pa = da < hoje ? 1 : 0, pb = db < hoje ? 1 : 0
      if (pa !== pb) return pa - pb
      const porDia = pa ? db.localeCompare(da) : da.localeCompare(db)
      return porDia || (a.horario || '99').localeCompare(b.horario || '99') || b.criado - a.criado
    })
  }, [dados, q, config, verDescartados]) // eslint-disable-line react-hooks/exhaustive-deps
  const nDescartados = (dados ?? []).filter((c) => c.descartado && !completo(c)).length
  const grupos = useMemo(() => {
    const g: { dia: string; itens: CorteBiblioteca[] }[] = []
    const hoje = diaISO()
    for (const c of pendentes) {
      const d = diaDe(c) < hoje ? 'atrasados' : diaDe(c)
      if (g[g.length - 1]?.dia === d) g[g.length - 1].itens.push(c)
      else g.push({ dia: d, itens: [c] })
    }
    return g
  }, [pendentes]) // eslint-disable-line react-hooks/exhaustive-deps
  // sem escolha na URL: o próximo pelo relógio (hoje, horário que ainda não passou), senão o primeiro da fila
  const pelaHora = useMemo(() => {
    const hoje = diaISO()
    const agora = agoraHHMM()
    const doDia = pendentes.filter((c) => diaDe(c) === hoje && !c.descartado)
    return doDia.find((c) => (c.horario || '99') >= agora)
      ?? pendentes.find((c) => !c.descartado && situacaoHorario(diaDe(c), c.horario) === 'futuro')
      ?? pendentes.find((c) => !c.descartado) ?? pendentes[0]
  }, [pendentes]) // eslint-disable-line react-hooks/exhaustive-deps
  const atual = pendentes.find((c) => c.lote === q.get('lote') && c.item_id === q.get('item') && eCurta(c, q.get('v'))) ?? pelaHora

  useEffect(() => {
    if (!atual) return
    setTitulo(atual.titulo)
    setDescricao(atual.descricao)
    setTags(separar(atual.hashtags?.trim() || config?.hashtags || ''))
  }, [atual?.lote, atual?.item_id]) // eslint-disable-line react-hooks/exhaustive-deps

  const escolher = (c: CorteBiblioteca) => setQ({ lote: c.lote, item: c.item_id, ...(c.versao === 'curta' ? { v: 'curta' } : {}) }, { replace: true })
  const hashtags = tags.join(' ')
  const tudo = [titulo, descricao, hashtags].filter(Boolean).join('\n\n')
  const mudou = atual && (titulo !== atual.titulo || descricao !== atual.descricao || hashtags !== separar(atual.hashtags?.trim() || config?.hashtags || '').join(' '))
  useContaMudanca(!!mudou)

  async function salvarTextos() {
    if (!atual || !mudou) return
    try {
      await api.editarCorte(atual.lote, atual.item_id, { titulo, descricao, hashtags })
      setDados((d) => d?.map((c) => (chave(c) === chave(atual) ? { ...c, titulo, descricao, hashtags, legenda_completa: tudo } : c)))
    } catch (e) {
      toast.erro(e)
    }
  }

  async function marcar(mudanca: Record<string, boolean>) {
    if (!atual) return
    const antes = postadoEm(atual)
    const depois = { ...antes, ...mudanca }
    const redes = redesDo(atual)
    const tudoFeito = redes.every((r) => depois[r])
    const aplicar = (em: Record<string, boolean>) =>
      setDados((d) => d?.map((c) => (chave(c) === chave(atual) ? { ...c, postado_em: em, postado: redes.every((r) => em[r]) } : c)))
    setSalvando(Object.keys(mudanca).length > 1 ? '*' : Object.keys(mudanca)[0])
    aplicar(depois)
    try {
      await salvarTextos()
      const r = await api.editarCorte(atual.lote, atual.item_id, { postado_em: mudanca })
      if (r?.agendamento) {
        atualizarRedes()
        if (r.agendamento === 'cancelado') toast.info('O agendamento no Instagram foi cancelado, para o vídeo não sair duas vezes.')
        else toast.info('Este vídeo já estava saindo pelo Destaq. Confira no Instagram se não ficou repetido.')
      }
      if (tudoFeito && !redes.every((r) => antes[r])) {
        const prox = pendentes.find((c) => chave(c) !== chave(atual) && !completo(c))
        toast.ok(prox ? 'Postado em todas as redes. Indo para o próximo.' : 'Postado em todas as redes.')
        if (prox) escolher(prox)
      }
    } catch (e) {
      aplicar(antes)
      toast.erro(e)
    } finally {
      setSalvando(null)
    }
  }

  async function descartar(v: boolean) {
    if (!atual) return
    setDescartando(true)
    const alvo = chave(atual)
    try {
      const r = await api.editarCorte(atual.lote, atual.item_id, { descartado: v, ...(atual.versao === 'curta' ? { versao: 'curta' as const } : {}) })
      setDados((d) => d?.map((c) => (chave(c) === alvo ? { ...c, descartado: v } : c)))
      if (v) {
        if (r?.agendamento) atualizarRedes()
        if (r?.agendamento === 'tarde') toast.info('Este vídeo já estava saindo no Instagram pelo Destaq. Se não era para sair, apague lá.')
        else toast.info(r?.agendamento ? 'Tirado da fila. O agendamento no Instagram foi cancelado.' : 'Tirado da fila de postagem.')
        const prox = pendentes.find((c) => chave(c) !== alvo && !c.descartado && !completo(c))
        if (prox) escolher(prox)
        else setQ({}, { replace: true })
      }
    } catch (e) {
      toast.erro(e)
    } finally {
      setDescartando(false)
    }
  }

  const redesAtual = atual ? redesDo(atual) : []
  // 1.6.1: vídeo de mais de 3 min marcado para rede de vídeo curto
  const REDES_CURTAS = ['reels', 'tiktok', 'shorts']
  const longoDemais = !!atual && atual.duracao > 180 && atual.versao !== 'curta' && redesAtual.some((r) => REDES_CURTAS.includes(r))
  const curtaPronta = !!atual && (dados ?? []).some((c) => c.lote === atual.lote && c.item_id === atual.item_id && c.versao === 'curta')
  const [gerandoCurta, setGerandoCurta] = useState(false)
  // lotes em que a versão curta já foi pedida nesta tela (não deixa pedir duas vezes)
  const [curtaPedida, setCurtaPedida] = useState<Record<string, boolean>>({})
  async function gerarCurta() {
    if (!atual || curtaPedida[atual.lote]) return
    const lote = atual.lote
    setGerandoCurta(true)
    try {
      await apiCurta.gerar(lote)
      setCurtaPedida((m) => ({ ...m, [lote]: true }))
      toast.ok('Gerando a versão curta (até 2:59). Ela aparece aqui e em Prontos quando terminar; o vídeo longo continua.')
    } catch (e) {
      toast.erro(e)
    } finally {
      setGerandoCurta(false)
    }
  }
  const emAtual = atual ? postadoEm(atual) : {}
  const faltaQuantos = pendentes.filter((c) => !completo(c)).length

  return (
    <Pagina larga titulo="Publicar" descricao="Copie os textos, abra cada rede, suba o vídeo e marque onde já postou."
      acoes={(dados ?? []).some((c) => diaDe(c) === diaISO() && !c.descartado) ? <BotaoCelularDia data={diaISO()} /> : undefined}>
      {erro && !dados && !carregando && <ErroCarregar titulo="Não consegui carregar a fila de postagem" erro={erro} tentar={recarregar} />}
      {carregando && !dados && <div className="grid grid-cols-[280px_1fr] gap-6"><Esqueleto className="h-[520px]" /><Esqueleto className="h-[520px]" /></div>}
      {/* 1.7.4: quem ainda não gerou nada lia que "todos já foram postados" */}
      {dados && !dados.length && (
        <Vazio icone={Send} titulo="Nenhum vídeo pronto ainda" texto="Os vídeos que você gerar aparecem aqui para postar."
          acao={<Botao variante="primario" icone={Plus} onClick={() => nav('/estudio')}>Novo lote</Botao>} />
      )}
      {dados && !!dados.length && !atual && (
        <Vazio icone={Send} titulo="Nada esperando para postar" texto="Todos os vídeos prontos já foram postados em todas as redes. Gere os vídeos de um lote novo para ter mais." />
      )}
      {atual && (
        <div className="grid grid-cols-[250px_minmax(0,1fr)] gap-6 xl:grid-cols-[280px_minmax(0,1fr)]">
          {/* fila */}
          <Cartao className="h-fit overflow-hidden">
            <div className="flex items-center justify-between gap-2 border-b border-linha px-4 py-3 text-[13px] font-medium">
              <span>Para postar <span className="num text-texto3">{faltaQuantos}</span></span>
              {nDescartados > 0 && (
                <button type="button" onClick={() => setVerDescartados(!verDescartados)} className="-my-1.5 rounded-md px-1.5 py-1.5 text-[12px] font-normal text-texto2 hover:bg-painel2 hover:text-texto">
                  {verDescartados ? 'Esconder descartados' : `Mostrar descartados (${nDescartados})`}
                </button>
              )}
            </div>
            <div className="max-h-[680px] overflow-y-auto">
              {grupos.map((g) => (
                <div key={g.dia}>
                  <div className="sticky top-0 z-10 border-b border-linha bg-painel2/95 px-4 py-1.5 text-[12px] font-semibold text-texto2 backdrop-blur">{g.dia === 'atrasados' ? 'Atrasados' : diaMaiusculo(g.dia)}</div>
                  <ul className="divide-y divide-linha">
                    {g.itens.map((c) => {
                      const ativo = chave(c) === chave(atual)
                      const redes = redesDo(c)
                      const feitas = redes.filter((r) => postadoEm(c)[r]).length
                      return (
                        <li key={chave(c)}>
                          <button onClick={() => escolher(c)} className={cx('flex w-full items-center gap-3 px-3 py-2.5 text-left', ativo ? 'bg-primario-fundo' : 'hover:bg-painel2')}>
                            <Miniatura src={c.miniatura_url} className="h-14 w-8 shrink-0 rounded-md" vertical />
                            <span className="min-w-0 flex-1">
                              <span className={cx('line-clamp-2 text-[13px] leading-[18px]', ativo ? 'font-medium text-texto' : 'text-texto2')}>{c.titulo}</span>
                              <span className="mt-0.5 flex items-center gap-1.5 text-[12px] text-texto3">
                                {c.descartado ? <span>Não vai ser postado · </span>
                                  : c.horario && (situacaoHorario(diaDe(c), c.horario) === 'futuro'
                                    ? <><Clock className="h-3 w-3" /><span className="num font-titulo font-bold tracking-[-0.02em] text-texto2">{c.horario}</span> · </>
                                    : <><History className="h-3 w-3 shrink-0" /><span className="whitespace-nowrap">{situacaoHorario(diaDe(c), c.horario) === 'passou' ? `Passou das ${c.horario}` : `Era para ${rotuloDia(diaDe(c))}`}</span> · </>)}
                                <span className="num">{mmss(c.duracao)}</span>
                                {c.versao && <span>{c.versao === 'curta' ? '· curta (Reels/TikTok)' : '· longa (YouTube)'}</span>}
                                {c.aprovado_pelo_app && <span className="inline-flex items-center gap-1 text-info" title="Aprovado pelo app — confira antes de postar"><BadgeCheck className="h-3 w-3" aria-hidden /><span className="sr-only">Aprovado pelo app — confira antes de postar</span></span>}
                                {feitas > 0 && <span className={cx('num ml-auto', feitas === redes.length ? 'text-sucesso' : 'text-texto2')} title="Redes em que já postou">{feitas}/{redes.length}</span>}
                              </span>
                            </span>
                          </button>
                        </li>
                      )
                    })}
                  </ul>
                </div>
              ))}
            </div>
          </Cartao>

          {/* abaixo de 1440 px: o vídeo fica ao lado dos botões, e os textos embaixo, com a largura toda */}
          <div className="grid min-w-0 grid-cols-1 gap-6 2xl:grid-cols-[minmax(0,300px)_minmax(0,1fr)]">
            {/* vídeo */}
            <div className="flex min-w-0 flex-wrap items-start gap-4 2xl:block">
              <div className={cx('min-w-0 shrink-0 overflow-hidden rounded-2xl border border-linha bg-black 2xl:w-full', atual.formato === 'horizontal' ? 'w-full max-w-[340px] xl:max-w-[420px]' : 'w-[200px] xl:w-[230px]')}>
                <Video src={atual.url} poster={atual.miniatura_url} controls className={atual.formato === 'horizontal' ? 'aspect-video w-full' : 'aspect-[9/16] w-full'} textoSem="Vídeo pronto" />
              </div>
              <div className="min-w-[200px] flex-1">
              {/* horário grande, de placar (estilo Rolo) */}
              {atual.horario && situacaoHorario(diaDe(atual), atual.horario) === 'futuro' && (
                <div className="mb-3 2xl:mt-4">
                  <p className="text-olho uppercase text-texto2">Postar às</p>
                  <HoraPlacar hora={atual.horario} className="mt-1 text-[64px] text-texto" />
                </div>
              )}
              <div className="flex flex-wrap gap-1.5 2xl:mt-3">
                {atual.horario && situacaoHorario(diaDe(atual), atual.horario) !== 'futuro' && <Selo icone={History}>{textoHorario(diaDe(atual), atual.horario)}</Selo>}
                <Selo>{mmss(atual.duracao)}</Selo>
                <Selo>{atual.formato === 'horizontal' ? '16:9' : '9:16'}</Selo>
                {atual.aprovado_pelo_app && <SeloAprovadoPeloApp />}
              </div>
              <div className="mt-3 flex flex-wrap gap-2">
                {atual.url && <BotaoAbrirPasta alvo="arquivo" lote={atual.lote} caminho={caminhoNoLote(atual.url)} />}
                <BotaoCelular lote={atual.lote} item={atual.item_id} titulo={atual.titulo} />
                {!completo(atual) && (
                  <Botao tam="sm" variante="fantasma" icone={atual.descartado ? Undo2 : EyeOff} carregando={descartando} onClick={() => descartar(!atual.descartado)}
                    title={atual.descartado ? 'Volta para a fila de postagem' : 'Tira este vídeo da fila (o arquivo continua na pasta)'}>
                    {atual.descartado ? 'Voltar para a fila' : 'Não vou postar'}
                  </Botao>
                )}
              </div>
              </div>
            </div>

            {/* textos e redes (o aviso de "mais de 3 min" vem antes dos textos) */}
            <div className="min-w-0 space-y-4">
              {longoDemais && (
                <Aviso tipo="alerta" titulo={`Este vídeo tem ${mmss(atual.duracao)}`}
                  acao={atual.modo !== 'edicao' || curtaPronta ? undefined : curtaPedida[atual.lote]
                    ? <Link to={`/lotes/${encodeURIComponent(atual.lote)}`} className="inline-flex h-8 items-center gap-1.5 whitespace-nowrap rounded-[10px] border border-linha2 bg-painel px-2.5 text-[13px] font-medium text-texto hover:bg-painel2">
                        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden />Acompanhar no lote</Link>
                    : <Botao tam="sm" variante="primario" carregando={gerandoCurta} onClick={gerarCurta}>Gerar versão curta</Botao>}>
                  O Instagram só recomenda para quem não segue vídeos de até 3 min (TikTok e Shorts também preferem curtos).
                  {atual.modo === 'edicao' && (curtaPronta
                    ? ' A versão curta deste vídeo já está pronta: ela está na fila logo ao lado.'
                    : curtaPedida[atual.lote]
                      ? ' Gerando a versão curta: ela aparece aqui quando terminar (o vídeo longo continua).'
                      : ' O app pode fazer uma versão de até 2:59 tirando os trechos mais fracos, e o vídeo longo continua para o YouTube.')}
                </Aviso>
              )}
              <Cartao className="p-5">
                <h3 className="mb-4 text-[15px] font-semibold">Textos da publicação</h3>
                {atual.avaliador === 'heuristica' && <div className="-mt-2 mb-3"><Selo cor="amarelo" icone={AlertTriangle}>Gerado sem IA: revise antes de postar</Selo></div>}
                <div className="flex items-baseline justify-between"><label htmlFor="pub-titulo" className="rotulo">Título</label>
                  <span className={cx('num text-[12px]', titulo.length > 100 ? 'text-erro' : 'text-texto3')}>{titulo.length}/100</span></div>
                <input id="pub-titulo" className="campo" value={titulo} onChange={(e) => setTitulo(e.target.value)} onBlur={salvarTextos} />
                <div className="mt-4 flex items-baseline justify-between"><label htmlFor="pub-desc" className="rotulo">Descrição</label>
                  {!descricao.trim() && <span className="flex items-center gap-1 text-[13px] text-atencao"><AlertTriangle className="h-3.5 w-3.5" />Falta a descrição</span>}</div>
                <textarea id="pub-desc" rows={4} className="campo resize-y leading-5" placeholder="Escreva a descrição do post" value={descricao} onChange={(e) => setDescricao(e.target.value)} onBlur={salvarTextos} />
                <div className="rotulo mt-4">Hashtags</div>
                <div className="flex flex-wrap items-center gap-1.5 rounded-[10px] border border-contorno bg-campo p-2 focus-within:border-primario-borda">
                  {tags.map((t) => (
                    <span key={t} className="flex h-8 items-center gap-0.5 rounded-full bg-painel3 pl-2.5 text-[13px] text-texto2">
                      {t}<button type="button" aria-label={`Tirar ${t}`} title={`Tirar ${t}`} onClick={() => setTags(tags.filter((x) => x !== t))}
                        className="flex h-8 w-8 items-center justify-center rounded-full hover:bg-linha2 hover:text-texto"><X className="h-3.5 w-3.5" /></button>
                    </span>
                  ))}
                  <span className="flex flex-1 items-center gap-1">
                    <Hash className="h-3.5 w-3.5 text-texto3" />
                    <input value={novaTag} onChange={(e) => setNovaTag(e.target.value)} placeholder="Adicionar" aria-label="Nova hashtag"
                      onKeyDown={(e) => { if ((e.key === 'Enter' || e.key === ' ') && novaTag.trim()) { e.preventDefault(); setTags([...new Set([...tags, ...separar(novaTag)])]); setNovaTag('') } }}
                      onBlur={salvarTextos}
                      className="h-8 min-w-[80px] flex-1 bg-transparent text-[13px] outline-none placeholder:text-texto3" />
                    {novaTag && <button type="button" aria-label="Adicionar hashtag" className="flex h-8 w-8 items-center justify-center rounded-full hover:bg-painel3" onClick={() => { setTags([...new Set([...tags, ...separar(novaTag)])]); setNovaTag('') }}><Plus className="h-4 w-4 text-texto2" /></button>}
                  </span>
                </div>
                <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <BotaoCopiar tam="md" variante="primario" texto={tudo} rotulo="Copiar tudo" className="w-full sm:col-span-2" />
                  <BotaoCopiar tam="md" texto={titulo} rotulo="Copiar título" className="w-full" />
                  <BotaoCopiar tam="md" texto={[descricao, hashtags].filter(Boolean).join('\n\n')} rotulo="Copiar descrição" className="w-full" />
                </div>
                <div className="mt-4">
                  <ComentarioFixar lote={atual.lote} item={atual.item_id} texto={atual.comentario_fixar} editado={atual.comentario_editado}
                    aoMudar={(t, ed) => setDados((d) => d?.map((c) => (chave(c) === chave(atual) ? { ...c, comentario_fixar: t, comentario_editado: ed } : c)))} />
                </div>
              </Cartao>

              <Cartao className="overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 px-5 pb-3 pt-5">
                  <h3 className="text-[15px] font-semibold">Onde publicar</h3>
                  {redesAtual.length > 1 && !redesAtual.every((r) => emAtual[r]) && (
                    <Botao tam="sm" variante="fantasma" icone={CheckCircle2} carregando={salvando === '*'}
                      onClick={() => marcar(Object.fromEntries(redesAtual.map((r) => [r, true])))}>Postei em todas</Botao>
                  )}
                </div>
                <ul className="divide-y divide-linha border-t border-linha">
                  {redesAtual.map((r) => {
                    const info = infoRede(r)
                    const ok = !!emAtual[r]
                    const Icone = info.icone
                    return (
                      <li key={r} className={cx('flex flex-wrap items-start gap-x-3 gap-y-2 px-5 py-3.5', ok && 'bg-sucesso/[0.04]')}>
                        <span className={cx('mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg', ok ? 'bg-sucesso/15 text-sucesso' : 'bg-painel2 text-texto2')}>
                          <Icone className="h-4 w-4" />
                        </span>
                        <div className="min-w-[180px] flex-1">
                          <div className="text-[14px] font-medium">{info.nome}</div>
                          <p className="mt-0.5 text-[12px] leading-[18px] text-texto3">{info.dica}</p>
                        </div>
                        <div className="ml-auto flex shrink-0 items-center gap-1.5">
                          {info.url && (
                            <a href={info.url} target="_blank" rel="noreferrer" title={info.estudio}
                              className="inline-flex h-9 items-center gap-1.5 rounded-lg px-3 text-[13px] text-texto2 hover:bg-painel2 hover:text-texto">
                              <ExternalLink className="h-3.5 w-3.5" />Abrir
                            </a>
                          )}
                          <button type="button" aria-pressed={ok} disabled={salvando === r || salvando === '*'} onClick={() => marcar({ [r]: !ok })}
                            className={cx('inline-flex h-9 items-center gap-1.5 whitespace-nowrap rounded-lg border px-3 text-[13px] font-medium transition-colors disabled:opacity-60',
                              ok ? 'border-sucesso/40 bg-sucesso/[0.12] text-sucesso' : 'border-linha2 bg-painel2 text-texto hover:border-texto3')}>
                            <span className={cx('flex h-4 w-4 items-center justify-center rounded-[5px] border', ok ? 'border-sucesso bg-sucesso text-fundo' : 'border-contorno')}>
                              {ok && <Check className="h-3 w-3" strokeWidth={3} />}
                            </span>
                            {ok ? 'Postado' : 'Já postei'}
                          </button>
                        </div>
                        {r === 'reels' && !atual.descartado && config?.postar_instagram && (
                          <PostarInstagram key={chave(atual)} c={atual} texto={tudo} dia={diaDe(atual)} canal={atual.canal || config?.canais?.[0]?.id || ''}
                            redes={redesPost} erro={erroRedes} jaPostado={ok}
                            atualizar={() => { atualizarRedes(); recarregar() }} antes={salvarTextos} />
                        )}
                      </li>
                    )
                  })}
                </ul>
              </Cartao>

              <GuiaAgendar />
            </div>
          </div>
        </div>
      )}
    </Pagina>
  )
}

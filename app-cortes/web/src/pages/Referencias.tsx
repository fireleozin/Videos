import { useEffect, useState } from 'react'
import { useContaMudanca } from '../lib/sairSemSalvar'
import { Link, useSearchParams } from 'react-router-dom'
import { AlertTriangle, CheckCircle2, ChevronDown, CircleDashed, Clock, Eye, Loader2, Lock, RotateCcw, Save, Search, Settings, ShieldAlert, Target, Trash2 } from 'lucide-react'
import { api } from '../api/client'
import type { Referencia, TemaReferencia } from '../api/types'
import { useTrilha } from '../components/Layout'
import { useToast } from '../components/Toast'
import { ErroCarregar, Aviso, Barra, Botao, Cartao, Esqueleto, Interruptor, Pagina, Selecao, Selo, TituloSecao, Vazio, useConfirmar } from '../components/ui'
import { ROTULO_TEMA, recursosDo, useApp, useCanais } from '../lib/contexto'
import { cx, mmss } from '../lib/formato'
import { useDados } from '../lib/hooks'
import { ehLink } from '../lib/plataforma'

const RODANDO = ['na_fila', 'buscando', 'analisando', 'escrevendo']
const analisando = (r: Referencia) => RODANDO.includes(r.status.etapa) && !r.status.erro
const parcial = (r: Referencia) => !r.completo

function data(seg?: number) {
  return seg ? new Date(seg * 1000).toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' }) : ''
}

function Progresso({ r }: { r: Referencia }) {
  const st = r.status
  const fila = st.etapa === 'na_fila'
  const total = st.total ?? 0
  const texto = fila
    ? (st.posicao_fila ? `Na fila · ${st.posicao_fila === 1 ? 'é a próxima' : `${st.posicao_fila}ª da fila`}` : 'Na fila')
    : st.mensagem || 'Analisando…'
  return (
    <div className="mt-3 rounded-lg border border-linha bg-painel2/50 px-3 py-2.5">
      <div className="flex items-center gap-2 text-[13px]">
        {fila ? <Clock className="h-3.5 w-3.5 shrink-0 text-texto3" /> : <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-primario-claro" />}
        <span className="truncate">{texto}</span>
      </div>
      {!fila && <Barra className="mt-2" valor={st.etapa === 'analisando' && total ? (st.atual ?? 0) / total : 0}
        indeterminada={st.etapa !== 'analisando' || !total} />}
    </div>
  )
}

function CartaoRef({ r, aoMudar, aoApagar, recarregar, semIA }:
  { r: Referencia; aoMudar: (r: Referencia) => void; aoApagar: () => void; recarregar: () => void; semIA: boolean }) {
  const toast = useToast()
  const confirmar = useConfirmar()
  const [aberto, setAberto] = useState(false)
  const [guia, setGuia] = useState(r.guia)
  const [salvando, setSalvando] = useState(false)
  const [pedindo, setPedindo] = useState(false)
  useEffect(() => { setGuia(r.guia) }, [r.guia])
  const rodando = analisando(r)
  const mudou = guia !== r.guia
  useContaMudanca(!!mudou)
  const erro = r.status.etapa === 'erro' ? r.status.erro : null
  const bloqueados = r.bloqueados ?? []

  async function salvar(d: { guia?: string; ativa?: boolean }) {
    if (salvando) return
    setSalvando(true)
    try {
      await api.editarReferencia(r.id, d)
      aoMudar({ ...r, ...d, ...(d.guia !== undefined ? { guia_editado: true } : {}) })
      if (d.guia !== undefined) toast.ok('Guia salvo.')
    } catch (e) {
      toast.erro(e)
    } finally {
      setSalvando(false)
    }
  }

  async function analisar() {
    if (mudou) {
      if (!(await confirmar({ titulo: 'Salvar o que você escreveu e analisar?', texto: 'Você mudou o guia e não salvou. O texto é salvo agora e fica guardado: depois da análise dá para voltar a ele em "Voltar ao guia anterior".', confirmar: 'Salvar e analisar' }))) return
      await salvar({ guia })
    }
    if ((r.guia_editado || mudou) && !mudou && !(await confirmar({
      titulo: 'Você editou este guia à mão',
      texto: 'Analisar de novo escreve um guia novo a partir dos vídeos. O seu texto fica guardado e dá para voltar a ele depois em "Voltar ao guia anterior".',
      confirmar: 'Analisar de novo',
    }))) return
    setPedindo(true)
    try { await api.analisarReferencia(r.id); recarregar() } catch (e) { toast.erro(e) } finally { setPedindo(false) }
  }

  const acao = rodando ? null : erro || parcial(r)
    ? <Botao tam="sm" icone={erro ? RotateCcw : Eye} carregando={pedindo}
        disabled={semIA} title={semIA ? 'Precisa do Claude ligado (Configurações › Inteligência)' : undefined} onClick={analisar}>
        {erro ? 'Tentar de novo' : 'Assistir aos vídeos e completar'}
      </Botao>
    : <Botao tam="sm" variante="fantasma" icone={RotateCcw} carregando={pedindo} disabled={semIA}
        title={semIA ? 'Precisa do Claude ligado (Configurações › Inteligência)' : 'Baixa e assiste aos vídeos de novo e reescreve o guia'} onClick={analisar}>
        Analisar de novo
      </Botao>

  const rodape = rodando ? null : r.completo
    ? `${r.assistidos} vídeo${r.assistidos === 1 ? '' : 's'} assistido${r.assistidos === 1 ? '' : 's'}${r.analisado ? ` · atualizado em ${data(r.analisado)}` : ''}`
    : (r.assistidos ?? 0) > 0
      ? `Só ${r.assistidos} de ${r.tentados} vídeos deu para assistir${r.analisado ? ` · ${data(r.analisado)}` : ''}`
      : `Feito só com os títulos${r.titulos_lidos ? ` (${r.titulos_lidos} títulos lidos)` : ''}${r.analisado ? ` · ${data(r.analisado)}` : ''}`

  return (
    <Cartao className={cx(erro && 'border-erro/30')}>
      <div className="p-4">
        <div className="flex items-start gap-4">
          <button onClick={() => setAberto(!aberto)} aria-expanded={aberto}
            className="group flex min-w-0 flex-1 flex-col items-start text-left">
            {/* fora dos lotes: o nome fica em cinza (sem apagar o texto todo, que precisa continuar legível) */}
            <span className={cx('text-[15px] font-semibold group-hover:text-primario-claro', !r.ativa && 'text-texto2')}>{r.nome}</span>
            <span className="mt-1.5 flex flex-wrap items-center gap-2">
              {rodando ? (r.status.etapa === 'na_fila'
                ? <Selo icone={Clock}>Na fila</Selo>
                : <Selo cor="violeta"><Loader2 className="h-3 w-3 animate-spin" />Analisando</Selo>)
                : erro ? <Selo cor="vermelho" icone={AlertTriangle}>Parou</Selo>
                  : r.completo ? <Selo cor="verde" icone={CheckCircle2}>Guia completo</Selo>
                    : <Selo cor="amarelo" icone={CircleDashed} titulo="O app ainda não assistiu aos vídeos desta referência">Guia parcial</Selo>}
            </span>
            {r.resumo && <span className="mt-1.5 block max-w-[80ch] text-[13px] leading-5 text-texto2">{r.resumo}</span>}
          </button>
          <div className="flex shrink-0 items-center gap-3">
            {acao}
            <Interruptor ligado={r.ativa} mudar={(v) => salvar({ ativa: v })} desativado={!r.guia}
              estados={{ ligado: 'Usar nos lotes', desligado: 'Usar nos lotes' }} ariaLabel={`Usar ${r.nome} nos lotes`} />
          </div>
        </div>

        {rodando && <Progresso r={r} />}
        {erro && <p className="mt-3 text-[13px] leading-5 text-erro">{erro}</p>}
        {!rodando && bloqueados.length > 0 && (
          <Aviso tipo="alerta" icone={ShieldAlert} className="mt-3" titulo={`${bloqueados.map((b) => b.site).join(' e ')} não deixou baixar os vídeos`}>
            {r.assistidos ? 'O guia usou os vídeos dos outros sites. ' : ''}
            Para incluir {bloqueados.length > 1 ? 'esses sites' : 'esse site'}: entre na sua conta pelo navegador deste PC (o Firefox costuma funcionar melhor que o Chrome e o Edge), depois ligue <span className="whitespace-nowrap font-medium text-texto">Configurações › Downloads › Usar o login do navegador</span> e tente de novo.
            <div className="mt-2.5 flex flex-wrap gap-2">
              <Link to="/configuracoes?aba=sistema#downloads" className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-linha2 bg-painel2 px-3 text-[13px] font-medium hover:bg-painel3">
                <Settings className="h-3.5 w-3.5" />Abrir Configurações › Downloads
              </Link>
              <Botao tam="sm" icone={RotateCcw} carregando={pedindo} disabled={semIA} onClick={analisar}>Tentar de novo</Botao>
            </div>
          </Aviso>
        )}

        <div className="mt-3 flex items-center justify-between gap-3 border-t border-linha pt-2.5">
          <span className="truncate text-[12px] text-texto3">{rodape ?? (r.links.length ? `${r.links.length} ${r.links.length === 1 ? 'link' : 'links'}` : '')}</span>
          <button onClick={() => setAberto(!aberto)} aria-expanded={aberto}
            className="-my-1 inline-flex h-8 shrink-0 items-center gap-1 rounded-lg px-2.5 text-[13px] font-medium text-texto hover:bg-painel2">
            {aberto ? 'Fechar guia' : 'Ver guia'}<ChevronDown className={cx('h-4 w-4 transition-transform', aberto && 'rotate-180')} />
          </button>
        </div>
      </div>
      {aberto && (
        <div className="border-t border-linha p-4">
          <div className="mb-4 grid grid-cols-2 gap-4">
            <div>
              <div className="rotulo">Links</div>
              <ul className="space-y-1">
                {r.links.map((l) => <li key={l} className="truncate text-[13px]"><a href={l} target="_blank" rel="noreferrer" className="text-primario-claro hover:underline">{l}</a></li>)}
              </ul>
            </div>
            {r.videos.length > 0 && (
              <div>
                <div className="rotulo">{r.completo || r.assistidos ? 'Vídeos assistidos' : 'Títulos lidos'}</div>
                <ul className="max-h-[180px] space-y-1 overflow-y-auto">
                  {r.videos.map((v, i) => (
                    <li key={`${v.titulo}-${i}`} className="flex justify-between gap-3 text-[13px]">
                      <span className="truncate text-texto2">{v.titulo}</span>
                      <span className="num shrink-0 text-texto3">{mmss(v.duracao_total_s)}{v.cortes_por_minuto != null ? ` · ${v.cortes_por_minuto} cortes/min` : ''}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
          {r.guia || !rodando ? (
            <>
              <div className="flex items-end justify-between gap-3">
                <label className="rotulo" htmlFor={`guia-${r.id}`}>Guia de estilo (o Claude segue isto; pode editar)</label>
                {r.guia_editado && <span className="mb-1.5 text-[12px] text-texto3">Editado por você</span>}
              </div>
              <textarea id={`guia-${r.id}`} rows={12} value={guia} onChange={(e) => setGuia(e.target.value)} disabled={rodando}
                className="campo resize-y font-mono text-[13px] leading-[21px]" placeholder="O guia aparece aqui quando a análise terminar." />
              {r.guia_anterior && (
                <p className="mt-2 text-[12px] text-texto3">
                  O texto que você tinha escrito antes da última análise está guardado ({data(r.guia_anterior.quando)}).{' '}
                  <button className="font-medium text-primario-claro hover:underline" onClick={() => setGuia(r.guia_anterior!.texto)}>Voltar ao guia anterior</button>
                  {' '}(depois clique em Salvar guia).
                </p>
              )}
            </>
          ) : <Esqueleto className="h-40" />}
          <div className="mt-3 flex items-center justify-between">
            <Botao variante="fantasma" icone={Trash2} className="hover:text-erro" disabled={rodando} onClick={async () => {
              if (await confirmar({ titulo: `Apagar “${r.nome}”?`, texto: 'O guia de estilo sai do app. Os lotes já feitos não mudam.', confirmar: 'Apagar', perigo: true })) aoApagar()
            }}>Apagar</Botao>
            <Botao variante="primario" icone={Save} disabled={!mudou} carregando={salvando} onClick={() => salvar({ guia })}>Salvar guia</Botao>
          </div>
        </div>
      )}
    </Cartao>
  )
}

function AvisoParciais({ refs, canal, recarregar, semIA }: { refs: Referencia[]; canal: string; recarregar: () => void; semIA: boolean }) {
  const toast = useToast()
  const [indo, setIndo] = useState(false)
  const rodando = refs.filter(analisando)
  const parciais = refs.filter((r) => parcial(r) && !analisando(r))
  if (rodando.length) {
    const agora = rodando.find((r) => r.status.etapa !== 'na_fila')
    const esperando = rodando.length - (agora ? 1 : 0)
    return (
      <Aviso icone={Loader2} className="mb-5"
        titulo={agora ? `Assistindo: ${agora.nome}${agora.status.total ? ` (vídeo ${agora.status.atual} de ${agora.status.total})` : ''}${esperando ? ` · ${esperando} na fila` : ''}` : `${esperando} na fila`}>
        Uma por vez, em segundo plano. Pode continuar usando o app; deixe o PC ligado até terminar.
      </Aviso>
    )
  }
  if (!parciais.length) return null
  return (
    <Aviso tipo="alerta" icone={Eye} className="mb-5"
      titulo={`${parciais.length === 1 ? '1 referência está' : `${parciais.length} referências estão`} com o guia parcial (só leram os títulos)`}>
      O app assiste aos vídeos mais vistos de cada canal, uma referência por vez, e reescreve o guia. Leva uns 15 a 40 minutos por referência: deixe o PC ligado. Usa o Claude uma vez por referência.
      {semIA && <span className="mt-1 block font-medium text-texto">Precisa do Claude ligado (Configurações › Inteligência). No modo Sem IA, os guias atuais continuam valendo.</span>}
      <div className="mt-2.5">
        <Botao tam="sm" variante="primario" icone={Eye} carregando={indo} disabled={semIA} onClick={async () => {
          setIndo(true)
          try {
            const r = await api.completarReferencias(canal)
            toast.ok(`${r.n === 1 ? '1 referência entrou' : `${r.n} referências entraram`} na fila.`)
            recarregar()
          } catch (e) { toast.erro(e) } finally { setIndo(false) }
        }}>{parciais.length === 1 ? 'Completar' : `Completar todas (${parciais.length})`}</Botao>
      </div>
    </Aviso>
  )
}

export default function Referencias() {
  useTrilha([{ rotulo: 'Extras' }, { rotulo: 'Referências' }])
  const toast = useToast()
  const [q, setQ] = useSearchParams()
  const canais = useCanais()
  const { config } = useApp()
  const semIA = config?.acesso_claude === 'offline'
  const canal = q.get('canal') || canais.dados?.padrao || ''
  const nomeCanal = canais.nomeDe(canal)
  // 1.7.2: os temas "Meta financeira / Vlog pessoal / Carros" eram os pilares de um canal de motorista: só nesse tipo
  const temasMotorista = recursosDo(canais.canalDe(canal)).motorista
  const { dados, carregando, erro: erroRefs, setDados, recarregar } = useDados(
    () => (canal ? api.referencias(canal) : Promise.resolve(undefined)), [canal], (d) => (d?.some(analisando) ? 4000 : 0))
  const [nome, setNome] = useState('')
  const [links, setLinks] = useState('')
  const [tema, setTema] = useState<TemaReferencia>('')
  const [criando, setCriando] = useState(false)
  const lista = links.split(/\s+/).filter(Boolean)
  const ruins = lista.filter((l) => !ehLink(l))
  // por garantia, só as deste canal
  const doCanal = (dados ?? []).filter((r) => !r.canal || r.canal === canal)
  // com guias parciais, o botão principal da tela é "Completar todas"; o do formulário fica secundário
  const temParciais = !doCanal.some(analisando) && doCanal.some((r) => parcial(r) && !analisando(r))
  const grupos = Object.entries(doCanal.reduce<Record<string, Referencia[]>>((g, r) => {
    const k = r.tema ?? ''
    ;(g[k] ??= []).push(r)
    return g
  }, {})).sort(([a], [b]) => (a === '' ? 1 : b === '' ? -1 : (ROTULO_TEMA[a] ?? a).localeCompare(ROTULO_TEMA[b] ?? b)))

  async function criar() {
    if (!nome.trim() || !lista.length || ruins.length || !canal) return
    setCriando(true)
    try {
      await api.criarReferencia(nome.trim(), lista, canal, tema)
      setNome('')
      setLinks('')
      toast.ok('Análise iniciada. Leva alguns minutos.')
      recarregar()
    } catch (e) {
      toast.erro(e)
    } finally {
      setCriando(false)
    }
  }

  return (
    <Pagina titulo="Referências"
      descricao="Canais ou vídeos que servem de modelo. O app mede o ritmo, olha os quadros e escreve um guia de estilo que orienta os cortes, a edição e o revisor."
      acoes={canais.dados && (
        <label className="flex items-center gap-2 text-[13px] text-texto2">Canal
          <Selecao value={canal} onChange={(e) => setQ({ canal: e.target.value }, { replace: true })} className="w-[280px]" aria-label="Canal">
            {canais.dados.canais.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
          </Selecao>
        </label>
      )}>
      <Aviso icone={Lock} className="mb-5" titulo={`Estas referências valem só para o canal ${nomeCanal || '…'}`}>
        Os cortes de outros canais nunca usam estas referências. Para outro criador, escolha ou crie o canal dele (Configurações › Canal).
      </Aviso>
      <div className="grid grid-cols-[minmax(0,1fr)_360px] gap-6">
        <div className="min-w-0 space-y-6">
          {dados && <AvisoParciais refs={doCanal} canal={canal} recarregar={recarregar} semIA={semIA} />}
          {canais.erro && !canais.dados && <ErroCarregar erro={canais.erro} tentar={canais.recarregar} titulo="Não consegui carregar os canais" />}
          {!canais.erro && !canais.dados && <Esqueleto className="h-24" />}
          {erroRefs && !dados && <ErroCarregar erro={erroRefs} tentar={recarregar} titulo="Não consegui carregar as referências" />}
          {carregando && !dados && !erroRefs && [0, 1].map((i) => <Esqueleto key={i} className="h-24" />)}
          {dados && doCanal.length === 0 && <Vazio icone={Target} titulo="Nenhuma referência neste canal" texto="Cadastre ao lado um canal que sirva de modelo para este criador. O app aprende o ritmo, os ganchos e o estilo das legendas." />}
          {grupos.map(([t, refs]) => (
            <section key={t}>
              <h2 className="mb-2 text-[13px] font-semibold text-texto2">{ROTULO_TEMA[t] ?? t} <span className="num font-normal text-texto3">{refs.length}</span></h2>
              <div className="space-y-3">
                {refs.map((r) => (
                  <CartaoRef key={r.id} r={r} recarregar={recarregar} semIA={semIA}
                    aoMudar={(n) => setDados((l) => l?.map((x) => (x.id === n.id ? n : x)))}
                    aoApagar={async () => {
                      try { await api.apagarReferencia(r.id); setDados((l) => l?.filter((x) => x.id !== r.id)) } catch (e) { toast.erro(e) }
                    }} />
                ))}
              </div>
            </section>
          ))}
        </div>
        <Cartao className="h-fit p-5">
          <TituloSecao titulo="Nova referência" descricao={nomeCanal ? `Para o canal ${nomeCanal}.` : undefined} />
          <label className="rotulo" htmlFor="ref-nome">Nome</label>
          <input id="ref-nome" className="campo" value={nome} onChange={(e) => setNome(e.target.value)} placeholder={temasMotorista ? 'Ex.: canal de motorista com humor' : 'Ex.: canal que eu gosto de assistir'} />
          {temasMotorista && <>
          <label className="rotulo mt-4" htmlFor="ref-tema">Tema</label>
          <Selecao id="ref-tema" value={tema} onChange={(e) => setTema(e.target.value as TemaReferencia)}>
            <option value="">Outro</option>
            <option value="meta_financeira">Meta financeira</option>
            <option value="vlog_pessoal">Vlog pessoal</option>
            <option value="carros">Carros</option>
          </Selecao>
          </>}
          <label className="rotulo mt-4" htmlFor="ref-links">Links (um por linha)</label>
          <textarea id="ref-links" rows={5} className="campo resize-y text-[13px]" value={links} onChange={(e) => setLinks(e.target.value)} spellCheck={false}
            placeholder={'https://www.youtube.com/@canal\nhttps://www.tiktok.com/@perfil'} />
          <p className={cx('mt-1.5 text-[12px] leading-[18px]', ruins.length ? 'text-erro' : 'text-texto3')}>
            {ruins.length ? `${ruins.length === 1 ? 'Um link precisa' : 'Alguns links precisam'} começar com https://` : 'Canal, perfil, playlist ou vídeos soltos. O app pega uma amostra dos mais vistos.'}
          </p>
          <Botao variante={temParciais ? 'secundario' : 'primario'} icone={Search} className="mt-4 w-full" disabled={!nome.trim() || !lista.length || ruins.length > 0 || !canal} carregando={criando} onClick={criar}>
            Analisar referência
          </Botao>
        </Cartao>
      </div>
    </Pagina>
  )
}

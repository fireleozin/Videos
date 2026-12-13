import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { AlertTriangle, ChevronDown, Loader2, Lock, RotateCcw, Save, Search, Target, Trash2 } from 'lucide-react'
import { api } from '../api/client'
import type { Referencia, TemaReferencia } from '../api/types'
import { useTrilha } from '../components/Layout'
import { useToast } from '../components/Toast'
import { Aviso, Botao, Cartao, Esqueleto, Interruptor, Pagina, Selecao, Selo, TituloSecao, Vazio, useConfirmar } from '../components/ui'
import { ROTULO_TEMA, useCanais } from '../lib/contexto'
import { cx, mmss } from '../lib/formato'
import { useDados } from '../lib/hooks'
import { ehLink } from '../lib/plataforma'

const analisando = (r: Referencia) => !['pronto', 'erro'].includes(r.status.etapa) && !r.status.erro

function CartaoRef({ r, aoMudar, aoApagar, recarregar }: { r: Referencia; aoMudar: (r: Referencia) => void; aoApagar: () => void; recarregar: () => void }) {
  const toast = useToast()
  const confirmar = useConfirmar()
  const [aberto, setAberto] = useState(false)
  const [guia, setGuia] = useState(r.guia)
  const [salvando, setSalvando] = useState(false)
  const rodando = analisando(r)
  const leve = r.analise_leve ?? /análise leve/i.test(r.status.mensagem)
  const mudou = guia !== r.guia

  async function salvar(d: { guia?: string; ativa?: boolean }) {
    setSalvando(true)
    try {
      await api.editarReferencia(r.id, d)
      aoMudar({ ...r, ...d })
      if (d.guia !== undefined) toast.ok('Guia salvo.')
    } catch (e) {
      toast.erro(e)
    } finally {
      setSalvando(false)
    }
  }

  return (
    <Cartao className={cx(r.status.erro && 'border-erro/30')}>
      <div className="flex items-start gap-4 p-4">
        <button onClick={() => setAberto(!aberto)} aria-expanded={aberto} className="flex min-w-0 flex-1 items-start gap-3 text-left">
          <ChevronDown className={cx('mt-1 h-4 w-4 shrink-0 text-texto3 transition-transform', aberto && 'rotate-180')} />
          <span className="min-w-0">
            <span className="flex flex-wrap items-center gap-2">
              <span className="text-[15px] font-semibold">{r.nome}</span>
              {rodando ? <Selo cor="amarelo"><Loader2 className="h-3 w-3 animate-spin" />Analisando</Selo>
                : r.status.erro ? <Selo cor="vermelho" icone={AlertTriangle}>Erro</Selo>
                  : <Selo cor="verde">Guia pronto</Selo>}
              {leve && !rodando && <Selo titulo={r.observacao || r.status.mensagem}>Análise leve (só títulos e durações) · Analisar de novo no PC para completar</Selo>}
            </span>
            <span className="mt-1 block text-[13px] text-texto3">{r.status.mensagem}{r.links.length ? ` · ${r.links.length} ${r.links.length === 1 ? 'link' : 'links'}` : ''}</span>
            {r.resumo && <span className="mt-1.5 block max-w-[80ch] text-[13px] leading-5 text-texto2">{r.resumo}</span>}
          </span>
        </button>
        <div className="flex shrink-0 items-center gap-2">
          <span className="text-[13px] text-texto2">Usar nos lotes</span>
          <Interruptor ligado={r.ativa} mudar={(v) => salvar({ ativa: v })} desativado={salvando || !r.guia} />
        </div>
      </div>
      {aberto && (
        <div className="border-t border-linha p-4">
          {r.status.erro && <p className="mb-3 text-[13px] text-erro">{r.status.erro}</p>}
          <div className="mb-4 grid grid-cols-2 gap-4">
            <div>
              <div className="rotulo">Links</div>
              <ul className="space-y-1">
                {r.links.map((l) => <li key={l} className="truncate text-[13px]"><a href={l} target="_blank" rel="noreferrer" className="text-primario-claro hover:underline">{l}</a></li>)}
              </ul>
            </div>
            {r.videos.length > 0 && (
              <div>
                <div className="rotulo">Vídeos analisados</div>
                <ul className="space-y-1">
                  {r.videos.map((v) => (
                    <li key={v.titulo} className="flex justify-between gap-3 text-[13px]">
                      <span className="truncate text-texto2">{v.titulo}</span>
                      <span className="num shrink-0 text-texto3">{mmss(v.duracao_total_s)} · {v.cortes_por_minuto ?? '–'} cortes/min · {v.palavras_por_minuto ?? '–'} pal/min</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
          {r.guia || !rodando ? (
            <>
              <label className="rotulo" htmlFor={`guia-${r.id}`}>Guia de estilo (o Claude segue isto; pode editar)</label>
              <textarea id={`guia-${r.id}`} rows={12} value={guia} onChange={(e) => setGuia(e.target.value)} disabled={rodando}
                className="campo resize-y font-mono text-[13px] leading-[21px]" placeholder="O guia aparece aqui quando a análise terminar." />
            </>
          ) : <Esqueleto className="h-40" />}
          <div className="mt-3 flex items-center justify-between">
            <Botao variante="fantasma" icone={Trash2} className="hover:text-erro" onClick={async () => {
              if (await confirmar({ titulo: `Apagar “${r.nome}”?`, texto: 'O guia de estilo sai do app. Os lotes já feitos não mudam.', confirmar: 'Apagar', perigo: true })) aoApagar()
            }}>Apagar</Botao>
            <div className="flex gap-2">
              <Botao icone={RotateCcw} disabled={rodando} onClick={async () => {
                try { await api.analisarReferencia(r.id); recarregar() } catch (e) { toast.erro(e) }
              }}>Analisar de novo</Botao>
              <Botao variante="primario" icone={Save} disabled={!mudou} carregando={salvando} onClick={() => salvar({ guia })}>Salvar guia</Botao>
            </div>
          </div>
        </div>
      )}
    </Cartao>
  )
}

export default function Referencias() {
  useTrilha([{ rotulo: 'Referências' }])
  const toast = useToast()
  const [q, setQ] = useSearchParams()
  const canais = useCanais()
  const canal = q.get('canal') || canais.dados?.padrao || ''
  const nomeCanal = canais.nomeDe(canal)
  const { dados, carregando, setDados, recarregar } = useDados(
    () => (canal ? api.referencias(canal) : Promise.resolve(undefined)), [canal], (d) => (d?.some(analisando) ? 4000 : 0))
  const [nome, setNome] = useState('')
  const [links, setLinks] = useState('')
  const [tema, setTema] = useState<TemaReferencia>('')
  const [criando, setCriando] = useState(false)
  const lista = links.split(/\s+/).filter(Boolean)
  const ruins = lista.filter((l) => !ehLink(l))
  // por garantia, só as deste canal
  const doCanal = (dados ?? []).filter((r) => !r.canal || r.canal === canal)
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
    <Pagina titulo="Referências de estilo"
      descricao="Canais ou vídeos que servem de modelo. O app mede o ritmo, olha os quadros e escreve um guia de estilo que orienta os cortes, a edição e o crítico."
      acoes={canais.dados && (
        <label className="flex items-center gap-2 text-[13px] text-texto2">Canal
          <Selecao value={canal} onChange={(e) => setQ({ canal: e.target.value }, { replace: true })} className="w-[280px]" aria-label="Canal">
            {canais.dados.canais.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
          </Selecao>
        </label>
      )}>
      <Aviso icone={Lock} className="mb-5" titulo={`Estas referências valem só para o canal ${nomeCanal || '…'}`}>
        Os cortes de outros canais nunca usam estas referências. Para outro criador, escolha ou crie o canal dele (Configurações › Canais).
      </Aviso>
      <div className="grid grid-cols-[minmax(0,1fr)_360px] gap-6">
        <div className="min-w-0 space-y-6">
          {carregando && !dados && [0, 1].map((i) => <Esqueleto key={i} className="h-24" />)}
          {dados && doCanal.length === 0 && <Vazio icone={Target} titulo="Nenhuma referência neste canal" texto="Cadastre ao lado um canal que sirva de modelo para este criador. O app aprende o ritmo, os ganchos e o estilo das legendas." />}
          {grupos.map(([t, refs]) => (
            <section key={t}>
              <h2 className="mb-2 text-[13px] font-semibold text-texto2">{ROTULO_TEMA[t] ?? t} <span className="num font-normal text-texto3">{refs.length}</span></h2>
              <div className="space-y-3">
                {refs.map((r) => (
                  <CartaoRef key={r.id} r={r} recarregar={recarregar}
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
          <input id="ref-nome" className="campo" value={nome} onChange={(e) => setNome(e.target.value)} placeholder="Ex.: canal de motorista com humor" />
          <label className="rotulo mt-4" htmlFor="ref-tema">Tema</label>
          <Selecao id="ref-tema" value={tema} onChange={(e) => setTema(e.target.value as TemaReferencia)}>
            <option value="">Outro</option>
            <option value="meta_financeira">Meta financeira</option>
            <option value="vlog_pessoal">Vlog pessoal</option>
            <option value="carros">Carros</option>
          </Selecao>
          <label className="rotulo mt-4" htmlFor="ref-links">Links (um por linha)</label>
          <textarea id="ref-links" rows={5} className="campo resize-y text-[13px]" value={links} onChange={(e) => setLinks(e.target.value)} spellCheck={false}
            placeholder={'https://www.youtube.com/@canal\nhttps://www.tiktok.com/@perfil'} />
          <p className={cx('mt-1.5 text-[12px] leading-[18px]', ruins.length ? 'text-erro' : 'text-texto3')}>
            {ruins.length ? `${ruins.length === 1 ? 'Um link precisa' : 'Alguns links precisam'} começar com https://` : 'Canal, perfil, playlist ou vídeos soltos. O app pega uma amostra dos mais vistos.'}
          </p>
          <Botao variante="primario" icone={Search} className="mt-4 w-full" disabled={!nome.trim() || !lista.length || ruins.length > 0 || !canal} carregando={criando} onClick={criar}>
            Analisar referência
          </Botao>
        </Cartao>
      </div>
    </Pagina>
  )
}

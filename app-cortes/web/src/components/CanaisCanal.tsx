import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react'
import { BookMarked, Download, Pencil, Plus, Star, Trash2, X } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { api, MOCK } from '../api/client'
import { apiDia } from '../api/diaADia'
import type { Canal, IdentidadeCanal, LoteCanal } from '../api/types'
import { avisarCanaisMudaram, useCanais } from '../lib/contexto'
import { useToast } from './Toast'
import { AVISO_NOMES } from './BoasVindas'
import type { ControleSalvar } from './HashtagsCanal'
import { Aviso, Botao, Contador, Esqueleto, Interruptor, Modal, Selecao } from './ui'

/** Configurações › Canal › Seus canais: criar, renomear, escolher o padrão e apagar. `aoCriar`: a página passa para o
 *  canal recém-criado (1.7.4). */
export function ListaDeCanais({ aoMudar, aoCriar }: { aoMudar?: () => void; aoCriar?: (c: Canal) => void }) {
  const toast = useToast()
  const canais = useCanais()
  const [criando, setCriando] = useState(false)
  const [editando, setEditando] = useState<string | null>(null)
  const [nomeEdit, setNomeEdit] = useState('')
  const [apagando, setApagando] = useState<Canal | null>(null)
  const [ocupado, setOcupado] = useState<string | null>(null)
  const navegar = useNavigate()
  const lista = canais.dados?.canais ?? []

  function recarregar() { canais.recarregar(); avisarCanaisMudaram(); aoMudar?.() }
  async function renomear(c: Canal) {
    const nome = nomeEdit.trim()
    if (!nome || nome === c.nome) { setEditando(null); return }
    setOcupado(c.id)
    try {
      const novo = await api.editarCanal(c.id, { nome })
      // 1.7.4: o nome no vídeo e a marca d'água iguais ao nome antigo mudam junto
      const junto = novo.identidade?.nome !== c.identidade?.nome
      canalSalvo(canais, novo); toast.ok(`Canal renomeado para “${nome}”.${junto ? ' O nome no vídeo mudou junto.' : ''}`); setEditando(null); aoMudar?.()
    } catch (e) { toast.erro(e) } finally { setOcupado(null) }
  }
  async function tornarPadrao(c: Canal) {
    setOcupado(c.id)
    try { await api.canalPadrao(c.id); toast.ok(`“${c.nome}” agora é o canal padrão: é ele que abre no Estúdio e nas telas por canal.`); recarregar() } catch (e) { toast.erro(e) } finally { setOcupado(null) }
  }

  if (!canais.dados) return <Esqueleto className="h-24" />
  return (
    <div>
      <ul className="divide-y divide-linha overflow-hidden rounded-xl border border-linha">
        {lista.map((c) => (
          <li key={c.id} className="flex min-h-[52px] flex-wrap items-center gap-x-3 gap-y-1 bg-painel2/40 px-4 py-2">
            {editando === c.id ? (
              <form className="flex flex-1 items-center gap-2" onSubmit={(e) => { e.preventDefault(); void renomear(c) }}>
                <input className="campo h-9 max-w-xs" value={nomeEdit} autoFocus maxLength={60} aria-label={`Novo nome de ${c.nome}`}
                  onChange={(e) => setNomeEdit(e.target.value)} onKeyDown={(e) => { if (e.key === 'Escape') setEditando(null) }} />
                <Botao tam="sm" variante="primario" type="submit" carregando={ocupado === c.id} disabled={!nomeEdit.trim()}>Salvar nome</Botao>
                <Botao tam="sm" variante="fantasma" icone={X} onClick={() => setEditando(null)}>Cancelar</Botao>
              </form>
            ) : (
              <>
                <span className="min-w-0 flex-1">
                  <span className="text-[14px] font-medium text-texto">{c.nome}</span>
                  {c.padrao && <span className="ml-2 inline-flex h-5 items-center rounded-full bg-primario/15 px-2 text-[11px] font-semibold text-primario-claro">padrão</span>}
                </span>
                <span className="flex flex-wrap items-center gap-1">
                  {!c.padrao && <Botao tam="sm" variante="fantasma" icone={Star} carregando={ocupado === c.id} onClick={() => tornarPadrao(c)}>Tornar padrão</Botao>}
                  <Botao tam="sm" variante="fantasma" icone={Pencil} onClick={() => { setEditando(c.id); setNomeEdit(c.nome) }}>Renomear</Botao>
                  <Botao tam="sm" variante="fantasma" icone={BookMarked} onClick={() => navegar(`/referencias?canal=${encodeURIComponent(c.id)}`)}>Referências</Botao>
                  <Botao tam="sm" variante="fantasma" icone={Trash2} disabled={lista.length <= 1}
                    title={lista.length <= 1 ? 'É o único canal: crie outro antes de apagar este.' : `Apagar ${c.nome}`}
                    onClick={() => setApagando(c)}>Apagar</Botao>
                </span>
              </>
            )}
          </li>
        ))}
      </ul>
      <div className="mt-3"><Botao icone={Plus} variante="secundario" onClick={() => setCriando(true)}>Novo canal</Botao></div>
      <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">Cada canal tem as próprias regras, referências, hashtags, estilo e nome no vídeo. O de um canal nunca entra nos cortes de outro.</p>
      <NovoCanal aberto={criando} fechar={() => setCriando(false)} aoCriar={(c) => { recarregar(); aoCriar?.(c) }} />
      <ApagarCanal canal={apagando} lista={lista} fechar={() => setApagando(null)} aoApagar={recarregar} />
    </div>
  )
}

function NovoCanal({ aberto, fechar, aoCriar }: { aberto: boolean; fechar: () => void; aoCriar: (c: Canal) => void }) {
  const toast = useToast()
  const [nome, setNome] = useState('')
  const [padrao, setPadrao] = useState(false)
  const [salvando, setSalvando] = useState(false)
  useEffect(() => { if (aberto) { setNome(''); setPadrao(false) } }, [aberto])
  async function criar() {
    if (!nome.trim()) return
    setSalvando(true)
    try {
      const c = await api.criarCanal(nome.trim(), padrao)
      toast.ok(`Canal “${c.nome}” criado. Ajuste a Privacidade.`)
      fechar()
      aoCriar(c)
    } catch (e) { toast.erro(e) } finally { setSalvando(false) }
  }
  return (
    <Modal aberto={aberto} fechar={fechar} titulo="Novo canal" largura="max-w-lg"
      rodape={<><Botao variante="fantasma" onClick={fechar}>Cancelar</Botao><Botao variante="primario" icone={Plus} carregando={salvando} disabled={!nome.trim()} onClick={criar}>Criar canal</Botao></>}>
      <label className="rotulo" htmlFor="novo-canal-nome">Nome do canal</label>
      <input id="novo-canal-nome" className="campo" value={nome} maxLength={60} autoFocus placeholder="Ex.: Meu canal de viagens"
        onChange={(e) => setNome(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') void criar() }} />
      <p className="mt-2 text-[13px] leading-[19px] text-texto2">{AVISO_NOMES} Bipe no palavrão, placas e rostos começam desligados: ligue o que quiser em Privacidade.</p>
      <div className="mt-3 border-t border-linha pt-1">
        <Interruptor ligado={padrao} mudar={setPadrao} rotulo="Usar como canal padrão" descricao="É o que abre no Estúdio e nas telas por canal." />
      </div>
    </Modal>
  )
}

function ApagarCanal({ canal, lista, fechar, aoApagar }: { canal: Canal | null; lista: Canal[]; fechar: () => void; aoApagar: () => void }) {
  const toast = useToast()
  const outros = lista.filter((c) => c.id !== canal?.id)
  const [destino, setDestino] = useState('')
  const [nLotes, setNLotes] = useState<number | null>(null)
  const [serie, setSerie] = useState(false)
  const [erro, setErro] = useState('')
  const [confirmacao, setConfirmacao] = useState('')
  const [apagando, setApagando] = useState(false)
  useEffect(() => {
    if (!canal) return
    setDestino((outros.find((c) => c.padrao) ?? outros[0])?.id ?? '')
    setNLotes(null); setSerie(!!canal.selo_serie?.ligado); setErro(''); setConfirmacao('')
    api.detalhesCanal(canal.id).then((d) => { setNLotes(d.n_lotes); setSerie(!!d.serie_ligada); setErro(d.ocupado ?? '') }).catch(() => setNLotes(null))
  }, [canal?.id]) // eslint-disable-line react-hooks/exhaustive-deps
  // canal padrão ou com a série ligada: digitar o nome para confirmar (é fácil perder a meta do ano num clique)
  const pedeNome = !!canal && (canal.padrao || serie)
  const nomeOk = !pedeNome || confirmacao.trim().toLocaleLowerCase('pt-BR') === (canal?.nome ?? '').trim().toLocaleLowerCase('pt-BR')
  async function apagar() {
    if (!canal || !destino || !nomeOk) return
    setApagando(true)
    setErro('')
    try {
      const r = await api.apagarCanal(canal.id, destino)
      const nomeDest = outros.find((c) => c.id === r.destino)?.nome ?? r.destino
      toast.ok((r.lotes_movidos ? `Canal “${canal.nome}” apagado. ${r.lotes_movidos} ${r.lotes_movidos === 1 ? 'lote foi' : 'lotes foram'} para “${nomeDest}”.` : `Canal “${canal.nome}” apagado.`)
        + (canal.padrao ? ` “${nomeDest}” agora é o canal padrão.` : ''))
      aoApagar()
      fechar()
    } catch (e) { setErro(e instanceof Error ? e.message : String(e)) } finally { setApagando(false) }
  }
  return (
    <Modal aberto={!!canal} fechar={fechar} titulo={canal ? `Apagar o canal “${canal.nome}”?` : ''} largura="max-w-lg"
      rodape={<><Botao variante="fantasma" onClick={fechar} autoFocus>Cancelar</Botao><Botao variante="perigo" icone={Trash2} carregando={apagando} disabled={!destino || !nomeOk} onClick={apagar}>Apagar canal</Botao></>}>
      <div className="space-y-3 text-[14px] leading-[21px] text-texto2">
        {erro && <Aviso tipo="erro" titulo="Ainda não dá para apagar">{erro}</Aviso>}
        <p>Somem da lista: as hashtags, o nome no vídeo e as opções deste canal{serie ? ', e o desafio com a meta' : ''}. Nenhum vídeo é apagado.</p>
        {canal && (
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-xl border border-linha bg-painel2/40 px-3.5 py-2.5">
            <span className="min-w-0 flex-1 text-[13px] leading-[19px]">Quer guardar uma cópia? O pacote leva regras, referências{serie ? ', estilo e o desafio' : ' e estilo'}.</span>
            <a href={MOCK ? undefined : apiDia.urlPacote(canal.id)} download onClick={MOCK ? () => toast.info('Exemplo: o pacote seria baixado agora.') : undefined}
              className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-[10px] border border-linha/70 px-2.5 text-[13px] font-medium text-texto2 hover:border-linha2 hover:bg-painel2 hover:text-texto">
              <Download className="h-4 w-4" aria-hidden />Exportar antes de apagar
            </a>
          </div>
        )}
        <div>
          <label className="rotulo" htmlFor="apagar-destino">
            {nLotes === null ? 'Os lotes deste canal vão para' : nLotes === 0 ? 'Este canal não tem lotes. Se aparecer algum, vai para' : `${nLotes} ${nLotes === 1 ? 'lote vai' : 'lotes vão'} para`}
          </label>
          <Selecao id="apagar-destino" value={destino} onChange={(e) => setDestino(e.target.value)}>
            {outros.map((c) => <option key={c.id} value={c.id}>{c.nome}{c.padrao ? ' (padrão)' : ''}</option>)}
          </Selecao>
          {canal?.padrao && destino && (
            <p className="mt-1.5 flex items-start gap-1.5 text-[13px] leading-[19px] text-texto2">
              <Star className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primario-claro" aria-hidden />
              <span>“{outros.find((c) => c.id === destino)?.nome ?? destino}” vira o canal padrão (é o que abre no Estúdio e nas telas por canal).</span>
            </p>
          )}
        </div>
        <p className="text-[12px] leading-[18px] text-texto3">As regras e as referências dele ficam guardadas no PC, mas não valem para outro canal. Um canal novo com o mesmo nome começa do zero.</p>
        {pedeNome && canal && (
          <div>
            <label className="rotulo" htmlFor="apagar-confirma">
              {canal.padrao ? 'É o canal padrão' : 'Ele tem o desafio ligado'}. Para confirmar, digite o nome: <span className="font-semibold text-texto">{canal.nome}</span>
            </label>
            <input id="apagar-confirma" className="campo" value={confirmacao} autoComplete="off" onChange={(e) => setConfirmacao(e.target.value)} />
          </div>
        )}
      </div>
    </Modal>
  )
}

/** 1.7.4: o canal que acabou de ser salvo entra na lista na hora. Antes o campo voltava para o valor velho até a lista
 *  recarregar, a página dizia "não salvo" e salvar de novo desfazia o que a pessoa escreveu. */
function canalSalvo(canais: ReturnType<typeof useCanais>, novo: Canal) {
  canais.setDados((d) => d && { ...d, canais: d.canais.map((x) => (x.id === novo.id ? novo : x)) })
  avisarCanaisMudaram()
}

/** Configurações › Canal: nome e @ no vídeo, tela final e marca d'água DO CANAL. Salva com a página. */
export const IdentidadeDoCanal = forwardRef<ControleSalvar, { canal: string; nomeCanal: string; aoMudar: (m: boolean) => void; aoSalvar?: () => void }>(
  function IdentidadeDoCanal({ canal, nomeCanal, aoMudar, aoSalvar }, ref) {
    const toast = useToast()
    const canais = useCanais()
    const c = canais.canalDe(canal)
    // 1.7.4: sem escolha de tipo na tela (decisão da dona); o tipo interno do canal não muda daqui
    const original: IdentidadeCanal = { ...(c?.identidade ?? { nome: '', arroba: '', marca_dagua: '', tela_final: false }) }
    const [v, setV] = useState<IdentidadeCanal | null>(null)
    useEffect(() => { setV(null) }, [canal])
    useEffect(() => { if (c && v === null) setV(original) }, [c, v]) // eslint-disable-line react-hooks/exhaustive-deps
    // 1.7.4: renomear o canal ali em cima muda o nome no vídeo e a marca d'água: o campo que a pessoa não mexeu acompanha
    // (senão mostrava o nome velho e "Salvar" gravava o velho de volta)
    const antes = useRef({ canal, original })
    const salvo = JSON.stringify(original)
    useEffect(() => {
      const de = antes.current
      antes.current = { canal, original }
      if (de.canal !== canal) return
      setV((x) => x && Object.fromEntries(Object.entries(original).map(([k, novo]) => {
        const campo = k as keyof IdentidadeCanal
        return [k, x[campo] === de.original[campo] ? novo : x[campo]]
      })) as unknown as IdentidadeCanal)
    }, [salvo, canal]) // eslint-disable-line react-hooks/exhaustive-deps
    const mudou = !!v && JSON.stringify(v) !== JSON.stringify(original)
    useEffect(() => { aoMudar(mudou) }, [mudou]) // eslint-disable-line react-hooks/exhaustive-deps
    useImperativeHandle(ref, () => ({
      salvar: async () => {
        if (!v || !mudou) return true
        try {
          canalSalvo(canais, await api.editarCanal(canal, { identidade: v }))
          toast.ok(`“${nomeCanal}” salvo.`)
          aoSalvar?.()
          setV(null)
          return true
        } catch (e) { toast.erro(e); return false }
      },
      desfazer: () => setV(original),
    }))
    if (!v) return <Esqueleto className="h-40" />
    const set = (k: keyof IdentidadeCanal, x: unknown) => setV({ ...v, [k]: x })
    return (
      <div>
        <div className="grid grid-cols-2 gap-x-6 gap-y-4">
          <div><label className="rotulo" htmlFor={`ident-nome-${canal}`}>Nome que aparece no vídeo</label>
            <input id={`ident-nome-${canal}`} className="campo" value={v.nome} maxLength={40} placeholder="Ex.: Meu Canal" onChange={(e) => set('nome', e.target.value)} /></div>
          <div><label className="rotulo" htmlFor={`ident-arroba-${canal}`}>@ nas redes</label>
            <input id={`ident-arroba-${canal}`} className="campo" value={v.arroba} maxLength={40} placeholder="@meucanal" onChange={(e) => set('arroba', e.target.value)} /></div>
          <p className="col-span-2 text-[12px] leading-[18px] text-texto3">Aparecem no vídeo quando a identidade está ligada em <Link to="/aparencia?aba=identidade" className="text-primario-claro hover:underline">Estilo dos vídeos › Identidade</Link>. Vazio, fica sem identidade.</p>
        </div>
        <details className="mt-3 rounded-xl border border-linha px-4 py-1.5">
          <summary className="flex min-h-8 cursor-pointer items-center gap-1 text-[13px] text-texto2 hover:text-texto">Extras opcionais <span className="text-texto3">· tela final e marca d’água{v.tela_final ? ' · tela final ligada' : ''}</span></summary>
          <div className="mt-1 divide-y divide-linha">
            <Interruptor ligado={v.tela_final} mudar={(x) => set('tela_final', x)} rotulo="Tela final (curte + segue)"
              descricao="Opcional. Desligada por padrão. Uns 2 segundos no fim de cada corte deste canal; não conta para o mínimo de 65 s." />
            <div className="py-3">
              <label className="rotulo" htmlFor={`marca-${canal}`}>Texto da marca d’água</label>
              <input id={`marca-${canal}`} className="campo max-w-xs" value={v.marca_dagua} maxLength={40} placeholder="Vazio = sem marca d’água" onChange={(e) => set('marca_dagua', e.target.value)} />
              <p className="mt-1.5 text-[12px] text-texto3">Opcional. Para aparecer no vídeo, ligue também em Estilo dos vídeos › Memes e extras.</p>
            </div>
          </div>
        </details>
      </div>
    )
  })

/** Horários de publicação (fichas). */
export function Horarios({ valor, mudar }: { valor: string[]; mudar: (v: string[]) => void }) {
  const [novo, setNovo] = useState('')
  return (
    <div>
      <div className="rotulo" id="rotulo-horarios">Horários de publicação</div>
      <div className="flex flex-wrap items-center gap-2" role="group" aria-labelledby="rotulo-horarios">
        {[...valor].sort().map((h) => (
          <span key={h} className="num flex h-8 items-center gap-0.5 rounded-full border border-linha bg-painel2 pl-3 text-[13px]">
            {h}<button type="button" aria-label={`Tirar ${h}`} title={`Tirar ${h}`} onClick={() => mudar(valor.filter((x) => x !== h))}
              className="flex h-8 w-8 items-center justify-center rounded-full text-texto3 hover:bg-painel3 hover:text-texto"><X className="h-3.5 w-3.5" /></button>
          </span>
        ))}
        <span className="flex items-center gap-1">
          <input type="time" value={novo} onChange={(e) => setNovo(e.target.value)} aria-label="Novo horário"
            className="h-8 rounded-full border border-dashed border-linha2 bg-transparent px-3 text-[13px] [color-scheme:dark]" />
          <Botao tam="sm" variante="fantasma" icone={Plus} disabled={!novo || valor.includes(novo)} onClick={() => { mudar([...valor, novo]); setNovo('') }}>Adicionar</Botao>
        </span>
      </div>
      <p className="mt-1.5 text-[12px] text-texto3">Os cortes mais fortes e os longos vão para os últimos horários do dia.</p>
    </div>
  )
}

/** Configurações › Lote e regras: quantos cortes, quantos longos e os horários DO CANAL. Salva com a página. */
export const LoteDoCanal = forwardRef<ControleSalvar, { canal: string; nomeCanal: string; aoMudar: (m: boolean) => void }>(
  function LoteDoCanal({ canal, nomeCanal, aoMudar }, ref) {
    const toast = useToast()
    const canais = useCanais()
    const c = canais.canalDe(canal)
    const original: LoteCanal | undefined = c?.lote
    const [v, setV] = useState<LoteCanal | null>(null)
    useEffect(() => { setV(null) }, [canal])
    useEffect(() => { if (original && v === null) setV(structuredClone(original)) }, [original, v])
    const mudou = !!v && !!original && JSON.stringify(v) !== JSON.stringify(original)
    useEffect(() => { aoMudar(mudou) }, [mudou]) // eslint-disable-line react-hooks/exhaustive-deps
    useImperativeHandle(ref, () => ({
      salvar: async () => {
        if (!v || !mudou) return true
        try { canalSalvo(canais, await api.editarCanal(canal, { lote: v })); toast.ok(`Regras do lote de ${nomeCanal} salvas. Valem a partir do próximo lote.`); setV(null); return true } catch (e) { toast.erro(e); return false }
      },
      desfazer: () => setV(original ? structuredClone(original) : null),
    }))
    if (!v) return <Esqueleto className="h-32" />
    const monetizar = v.longos > 0
    return (
      <div>
        <div className="flex flex-wrap items-start gap-x-10 gap-y-4">
          <div><div className="rotulo">Cortes por lote</div><Contador valor={v.cortes} mudar={(n) => setV({ ...v, cortes: n, longos: Math.min(v.longos, n) })} min={1} max={20} /></div>
          <div className="min-w-[280px] flex-1">
            <Interruptor ligado={monetizar} mudar={(x) => setV({ ...v, longos: x ? Math.min(2, v.cortes) : 0 })} rotulo="Cortes longos para monetizar no TikTok"
              descricao="Pede cortes com mais de 1 minuto (o vídeo final passa de 65 s), sem encher linguiça." />
            {monetizar && (
              <div className="mt-1 flex flex-wrap items-center gap-3 text-[13px] text-texto2">
                <span>Quantos com mais de 1 min</span><Contador valor={v.longos} mudar={(n) => setV({ ...v, longos: n })} min={1} max={v.cortes} />
                <label htmlFor={`longo-min-${canal}`} className="ml-2">Conteúdo mínimo</label>
                <input id={`longo-min-${canal}`} type="number" min={60} max={180} className="campo num h-9 w-[80px] text-center" value={v.duracao_longa_min}
                  onChange={(e) => setV({ ...v, duracao_longa_min: Number(e.target.value) || 66 })}
                  onBlur={() => setV({ ...v, duracao_longa_min: Math.min(180, Math.max(60, Math.round(v.duracao_longa_min))) })} />
                <span>s</span>
              </div>
            )}
          </div>
        </div>
        <div className="mt-5"><Horarios valor={v.horarios} mudar={(h) => setV({ ...v, horarios: h })} /></div>
        <MaisSugestoes canal={canal} v={v} mudar={setV} />
      </div>
    )
  })

/** 1.7.2 (G8): "Mais sugestões por lote" — até 20 no total, recolhidas no fim da revisão. Desligado = como sempre. */
function MaisSugestoes({ canal, v, mudar }: { canal: string; v: LoteCanal; mudar: (v: LoteCanal) => void }) {
  const base = v.cortes + v.reserva
  const minimo = Math.min(20, Math.max(8, base + 1))
  const total = Math.min(20, Math.max(minimo, v.sugestoes_total ?? 20))
  const ligado = !!v.mais_sugestoes
  const [custo, setCusto] = useState<{ sem: number; com: number; extras: number; modelo: string } | null>(null)
  useEffect(() => {
    if (!ligado) { setCusto(null); return }
    let vivo = true
    Promise.all([
      api.custoIA(36, { canal, cortes: v.cortes, maisSugestoes: false }),
      api.custoIA(36, { canal, cortes: v.cortes, maisSugestoes: true, total }),
    ]).then(([sem, com]) => {
      if (!vivo) return
      const m = (c: typeof sem) => c.modelos.find((x) => x.modelo === c.modelo_atual) ?? c.modelos[0]
      const a = m(sem), b = m(com)
      if (a && b) setCusto({ sem: a.usd, com: b.usd, extras: com.extras_ia ?? 0, modelo: b.nome.split(' (')[0] })
    }).catch(() => vivo && setCusto(null))
    return () => { vivo = false }
  }, [canal, ligado, total, v.cortes]) // eslint-disable-line react-hooks/exhaustive-deps
  const us = (x: number) => `US$ ${x.toFixed(2).replace('.', ',')}`
  return (
    <div className="mt-5 border-t border-linha pt-5">
      <Interruptor ligado={ligado} mudar={(x) => mudar({ ...v, mais_sugestoes: x, sugestoes_total: total })} rotulo="Mais sugestões por lote"
        descricao={`Além dos ${v.cortes} cortes e ${v.reserva === 1 ? '1 reserva' : `${v.reserva} reservas`}, a revisão guarda outras ideias com nota e motivo, recolhidas no fim (“Mais sugestões”). Bom para podcast e live, que rendem mais cortes.`} />
      {ligado && (
        <div className="mt-1 space-y-1.5 text-[13px] text-texto2">
          <div className="flex flex-wrap items-center gap-3">
            <span>Até quantas sugestões no total</span>
            <Contador valor={total} mudar={(n) => mudar({ ...v, sugestoes_total: n })} min={minimo} max={20} />
          </div>
          <p className="text-[12px] leading-[18px] text-texto3">
            {custo && custo.extras > 0
              ? `Com o Claude pela chave da API, ele escreve mais ${custo.extras} cortes por lote: um dia de ~36 min sai de ${us(custo.sem)} para ${us(custo.com)} no ${custo.modelo}. Na assinatura, conta no limite do plano. Sem IA, não muda nada no custo.`
              : 'Sem IA, as ideias extras vêm de graça do próprio app. Com o Claude, ele escreve as extras e o custo estimado do lote sobe um pouco.'}
          </p>
        </div>
      )}
    </div>
  )
}

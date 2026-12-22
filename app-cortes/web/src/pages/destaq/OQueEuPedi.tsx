// "O que eu pedi": cada pedido numa linha, com a hora, quem pediu, liga/desliga, meio segundo para lá ou para cá e Desfazer.
import { Fragment, useMemo, useState } from 'react'
import { apiDestaq } from '../../api/destaq'
import { Download, ListChecks, Redo2, Trash2, Undo2 } from 'lucide-react'
import type { Op, Pedido, QuemFez, Regra } from '../../api/tiposDestaq'
import { DEIXAR } from '../../lib/destaq/controle'
import { useToast } from '../../components/Toast'
import { Botao, BotaoIcone, Ficha, Interruptor, Selo, Vazio } from '../../components/ui'
import { cx } from '../../lib/formato'
import { dentroDe, useEditor } from './editor'
import { mmssCurto, plural } from './nomes'
import { mostrarCartao } from './Chat'
import { Cartao, soUmClique, useFalaAcabou } from './chat/Cartao'
import { GRUPO_LIGAR, alvosDo, itensDo, linhasDePedidos, pontoDo, tituloDo } from './chat/pedidos'
import type { Linha } from './chat/pedidos'

const QUEM: Record<QuemFez, string> = { chat: 'você, no chat', mao: 'à mão', sugestao: 'sugestão', ia: 'IA' }
const FILTRO: Record<QuemFez, string> = { chat: 'No chat', mao: 'À mão', sugestao: 'Sugestões', ia: 'IA' }
const PAGINA = 60
const semFoco = (e: React.MouseEvent) => e.preventDefault()

export function OQueEuPedi() {
  const { projeto } = useEditor()
  const linhas = useMemo(() => linhasDePedidos(projeto), [projeto])
  const [filtro, setFiltro] = useState<QuemFez | ''>('')
  const [ate, setAte] = useState(PAGINA)
  const tipos = (['chat', 'mao', 'sugestao', 'ia'] as QuemFez[]).filter((q) => linhas.some((l) => l.p.por === q))
  const comFiltro = linhas.length > 12 && tipos.length > 1
  const lista = comFiltro && filtro ? linhas.filter((l) => l.p.por === filtro) : linhas
  const primeiraIdeia = lista.findIndex((l) => l.p.por === 'sugestao')
  const comRegras = projeto.regras.length > 0 || projeto.pausas.jeito !== 'manter'
  if (!linhas.length && !projeto.pendencias.length && !comRegras) {
    return (
      <div className="min-h-0 flex-1 overflow-y-auto p-3" data-rolagem>
        <Vazio icone={ListChecks} titulo="Nada pedido ainda" className="px-4 py-10" texto="Peça no chat ou mexa na linha do tempo. Cada coisa aparece aqui, numa linha, com Desfazer." />
      </div>
    )
  }
  return (
    <div className="dc-toque min-h-0 flex-1 overflow-y-auto overscroll-contain" data-rolagem>
      <Pendentes />
      {comRegras && <Regras />}
      {comFiltro && (
        <div role="group" aria-label="Mostrar" className="flex flex-wrap gap-1.5 px-3 pb-2 pt-3">
          <Ficha ativo={!filtro} onClick={() => setFiltro('')}>Tudo</Ficha>
          {tipos.map((q) => <Ficha key={q} ativo={filtro === q} onClick={() => setFiltro(filtro === q ? '' : q)}>{FILTRO[q]}</Ficha>)}
        </div>
      )}
      <ul className="divide-y divide-linha" aria-label="O que eu pedi, do mais novo para o mais antigo">
        {lista.slice(0, ate).map((l, k) => <Fragment key={l.p.n}>{k === primeiraIdeia && <TirarIdeias />}<LinhaPedido l={l} /></Fragment>)}
      </ul>
      {lista.length > ate && <div className="p-3"><Botao className="w-full" onClick={() => setAte(ate + PAGINA)}>Mostrar mais {Math.min(PAGINA, lista.length - ate)}</Botao></div>}
    </div>
  )
}

/** Acima da primeira ideia: tira de uma vez o que "Sugerir pra mim" pôs, e devolve se a pessoa se arrepender. */
function TirarIdeias() {
  const { projeto, controle, largura } = useEditor()
  const toast = useToast()
  const [tiradas, setTiradas] = useState<number[]>([])
  const ideias = projeto.pedidos.filter((p) => p.por === 'sugestao')
  const valem = ideias.filter((p) => p.estado === 'aplicado'), voltam = ideias.filter((p) => p.estado === 'desfeito' && tiradas.includes(p.n))
  const esperam = projeto.pendencias.filter((x) => ideias.some((p) => p.n === x.n))
  if (!valem.length && !voltam.length) return null
  const tirar = () => {
    setTiradas(valem.map((p) => p.n))
    // da mais nova para a mais velha, na mesma fila das outras mudanças; as de cortar, que esperavam resposta, saem junto
    for (const p of [...valem].reverse()) controle.desfazer(p.n)
    if (esperam.length) void Promise.all(esperam.map((x) => apiDestaq.responder(projeto.id, x.id, 'nao'))).then(() => controle.consultar()).catch((e) => toast.erro(e))
  }
  return (
    <li onClickCapture={soUmClique} className="flex flex-wrap items-center gap-2 bg-painel2/50 px-3 py-2 text-[13px] text-texto2">
      <span className="min-w-0 flex-1">{valem.length ? plural(valem.length, 'ideia do app', 'ideias do app') : `Tirei ${plural(voltam.length, 'ideia', 'ideias')}.`}</span>
      {valem.length ? <Botao tam="sm" icone={Undo2} data-volta="desfazer" className={largura === 'celular' ? '!h-11' : undefined} onMouseDown={semFoco} onClick={tirar}>Tirar todas as ideias</Botao>
        : <Botao tam="sm" icone={Redo2} data-volta="refazer" className={largura === 'celular' ? '!h-11' : undefined} onMouseDown={semFoco} onClick={() => voltam.forEach((p) => controle.refazer(p.n))}>Pôr de volta</Botao>}
    </li>
  )
}

function LinhaPedido({ l: { p, vezes } }: { l: Linha }) {
  const { projeto, edl, controle, mandar, irPara, largura } = useEditor()
  const celular = largura === 'celular'
  const desfeito = p.estado === 'desfeito'
  const itens = itensDo(p, projeto), alvos = desfeito ? [] : alvosDo(p, projeto)
  const ponto = desfeito ? null : pontoDo(p, projeto, edl)
  const posto = projeto.itens.find((i) => p.alvos.includes(i.id))
  const entrou = posto ? dentroDe([posto.inicio, posto.fim]) : 0
  const ligado = !alvos.length || alvos.some((a) => a.ligado)
  const titulo = tituloDo(p, projeto)
  const moveis = itens.filter((i) => !i.inteiro && !i.papel)
  const motivo = p.motivo || (p.por === 'sugestao' ? itens[0]?.motivo : '')
  const andar = (d: number) => {
    const ops: Op[] = moveis.map((i) => ({ op: 'item.mover', id: i.id, video: i.video, inicio: Math.max(0, i.inicio + d), fim: Math.max(0, i.inicio + d) + i.fim - i.inicio }))
    // um item por vez: cliques seguidos viram um desfazer só
    ops.forEach((o) => mandar([o], { grupo: `ajuste-${String(o.id)}` }))
    irPara(moveis[0].video, Math.max(0, moveis[0].inicio + d))
  }
  const bt = cx('border border-linha/70', celular ? '!h-11 !w-11' : 'h-7 w-7')
  return (
    <li onClickCapture={soUmClique} className={cx('px-3 py-2', !desfeito && 'hover:bg-painel2/50')}>
      <div className={cx('flex gap-2', celular ? 'items-center' : 'items-start')}>
        <p title={p.frase ? `Você pediu: ${p.frase}` : undefined} className={cx('line-clamp-3 min-w-0 flex-1 break-words text-[14px] leading-5', desfeito ? 'text-texto2 line-through' : ligado ? 'text-texto' : 'text-texto2')}>{titulo}{motivo && !desfeito && <span className="block text-[12px] leading-4 text-texto2">{motivo.charAt(0).toUpperCase() + motivo.slice(1)}</span>}</p>
        {alvos.length > 0 && <span className="shrink-0"><Interruptor ligado={ligado} mudar={(v) => mandar(alvos.map((a) => ({ op: 'item.ligar', id: a.id, ligado: v })), { grupo: `${GRUPO_LIGAR}${p.n}` })} ariaLabel={`${titulo}: aparecer no vídeo`} /></span>}
      </div>
      <div className={cx('flex items-center gap-1.5 text-[12px] text-texto2', celular ? 'mt-0' : 'mt-0.5 min-h-[28px]')}>
        {ponto && (ponto.fora ? <span className="text-atencao">{'pedaço cortado'}</span>
          : <button type="button" onMouseDown={semFoco} onClick={() => irPara(ponto.video, ponto.s, { antes: -entrou })} title="Ir para este ponto do vídeo" aria-label={`Ir para ${mmssCurto(ponto.final)}`}
            className={cx('num -ml-1 rounded px-1 text-[13px] font-medium text-texto underline decoration-linha2 underline-offset-[3px] hover:decoration-texto', celular ? 'min-w-[44px]' : 'h-6')}>{mmssCurto(ponto.final)}</button>)}
        {!desfeito && alvos.length > 0 && alvos.every((a) => (a as { inteiro?: boolean }).inteiro) && <span className="shrink-0 text-[13px] font-medium text-texto">vídeo todo</span>}
        <span className="min-w-0 truncate">{desfeito ? 'Desfeito' : QUEM[p.por]}{!desfeito && vezes > 1 && ` · ${vezes} vezes`}</span>
        {itens.some((i) => i.estado === 'esperando') && !desfeito && <Selo icone={Download}>Baixando</Selo>}
        {itens.some((i) => i.estado === 'erro') && !desfeito && <span className="shrink-0 font-medium text-erro">Não baixou</span>}
        <span className="ml-auto flex shrink-0 gap-1">
          {moveis.length > 0 && !desfeito && <>
            {[-0.5, 0.5].map((d) => <Botao key={d} tam="sm" variante="fantasma" aria-label={d < 0 ? 'Meio segundo antes' : 'Meio segundo depois'} title={d < 0 ? 'Meio segundo antes' : 'Meio segundo depois'}
              className={cx('num !px-1.5 !text-[12px]', !celular && '!h-7')} onMouseDown={semFoco} onClick={() => andar(d)}>{d < 0 ? '−' : '+'}0,5 s</Botao>)}
          </>}
          {desfeito ? <BotaoIcone icone={Redo2} data-volta="refazer" rotulo={`Refazer: ${titulo}`} className={bt} onMouseDown={semFoco} onClick={() => controle.refazer(p.n)} />
            : <BotaoIcone icone={Undo2} data-volta="desfazer" rotulo={`Desfazer: ${titulo}`} className={bt} onMouseDown={semFoco} onClick={() => controle.desfazer(p.n)} />}
        </span>
      </div>
    </li>
  )
}

/** Perguntas sem resposta e pedidos que esperam a fala: no alto, para nada ficar esquecido. */
function Pendentes() {
  const { projeto, controle, conversa, largura } = useEditor()
  const acabou = useFalaAcabou()
  const [mandadas, setMandadas] = useState<Record<string, string>>({})
  const todas = projeto.pendencias.map((x) => ({ ...x, pedido: projeto.pedidos.find((p) => p.n === x.n) as Pedido | undefined })).reverse()
  if (!todas.length) return null
  const espera = todas.filter((x) => x.resposta.tipo === 'esperando' && !acabou).length, falta = todas.length - espera
  const parte = (m: (typeof conversa)[number], id: string) => (m.resposta?.partes ?? []).findIndex((r) => r.pendencia === id)
  const naConversa = (id: string) => conversa.find((x) => x.pendencia === id || parte(x, id) >= 0)
  const responder = (id: string, opcao: string, texto = '') => {
    if (mandadas[id]) return Promise.resolve(null)
    setMandadas((m) => ({ ...m, [id]: opcao === DEIXAR ? 'nao' : opcao }))
    // o mesmo cartão na conversa fica marcado junto
    const m = naConversa(id)
    const k = m && m.pendencia !== id ? parte(m, id) : undefined
    return controle.responder(m?.id ?? '', id, opcao, texto, k).then((r) => {
      // não foi, ou o app fez outra pergunta sobre o mesmo pedido: o cartão volta a aceitar resposta
      if (!r || r.projeto.pendencias.some((y) => y.id === id)) setMandadas(({ [id]: _tirar, ...resto }) => resto)
      return r
    })
  }
  return (
    <section aria-label="Esperando" className="border-b border-linha bg-painel2/60 px-3 pb-3 pt-2.5">
      <h3 className="mb-2 text-[13px] font-semibold text-texto">{[falta && `${plural(falta, 'pedido espera', 'pedidos esperam')} você`, espera && `${plural(espera, 'espera', 'esperam')} a fala`].filter(Boolean).join(' · ')}</h3>
      <ul className="flex flex-col gap-2">
        {todas.map((x) => {
          // com o chat ao lado, o cartão inteiro está lá: aqui fica só o resumo, sem outro botão de destaque
          const m = largura === 'pc' && x.resposta.tipo !== 'esperando' ? naConversa(x.id) : undefined
          const coisas = x.resposta.linhas?.filter(Boolean).length ?? 0
          return <li key={x.id} className="rounded-card border border-linha2 bg-painel px-3 py-2.5">
            {x.pedido?.frase && <p className="mb-1 line-clamp-2 break-words text-[13px] leading-[18px] text-texto2">"{x.pedido.frase}"</p>}
            {m ? <>
              <p className="line-clamp-3 break-words text-[14px] leading-5 text-texto">{coisas > 1 ? `Entendi ${coisas} coisas.` : x.resposta.resumo || x.resposta.pergunta}</p>
              <div className="mt-2 flex flex-wrap gap-1.5"><Botao tam="sm" onClick={() => mostrarCartao(m.id)}>{(x.resposta.opcoes?.length ?? 0) > 1 ? 'Escolher no chat' : 'Ver no chat'}</Botao><Botao tam="sm" variante="fantasma" disabled={!!mandadas[x.id]} onClick={() => void responder(x.id, DEIXAR)}>Deixa pra lá</Botao></div>
            </> : <Cartao solto resposta={x.resposta} pendencia={x.id} respondida={mandadas[x.id]} frase={x.pedido?.frase || x.resposta.guardado?.frase || ''} responder={(o, txt) => responder(x.id, o, txt)} marcar={() => {}} />}
          </li>
        })}
      </ul>
    </section>
  )
}

const simNao = (v: unknown, sim: string, nao: string) => (v === false ? nao : sim)
const ehVerde = (c?: string) => { const [r, g, b] = [1, 3, 5].map((k) => parseInt(c?.slice(k, k + 2) ?? '', 16)); return g > 120 && g > r * 1.3 && g > b * 1.2 }
function lerRegra(r: Regra): { texto: string; cor?: string } {
  const v = r.valor
  const cor = typeof v === 'string' && /^#[0-9a-f]{3,8}$/i.test(v) ? v : undefined
  switch (r.chave) {
    case 'legenda.ligada': return { texto: simNao(v, 'Com legenda', 'Sem legenda') }
    case 'legenda.tamanho': return { texto: `Legenda em ${String(v)}% do tamanho` }
    case 'legenda.altura': return { texto: Number(v) < 65 ? 'Legenda mais para cima' : 'Legenda mais para baixo' }
    case 'legenda.cor': return { texto: 'Cor da legenda', cor }
    case 'legenda.cor_destaque': return { texto: 'Cor da palavra falada', cor }
    case 'legenda.estilo': return { texto: 'Outro estilo de legenda' }
    case 'legenda.caixa_alta': return { texto: simNao(v, 'Legenda em letra maiúscula', 'Legenda em letra normal') }
    case 'legenda.fundo': return { texto: simNao(v, 'Legenda com fundo', 'Legenda sem fundo') }
    case 'legenda.palavras_por_vez': return { texto: plural(Number(v), 'palavra por vez', 'palavras por vez') }
    case 'legenda.dinheiro': { const d = (v ?? {}) as { cor?: string; prefixo?: boolean }; const c = ehVerde(d.cor) ? 'verde' : 'nesta cor'; return { texto: d.prefixo ? `Dinheiro ${c}, com R$` : `Dinheiro ${c}`, cor: d.cor } }
    case 'legenda.hora': return { texto: v === 'extenso' ? 'Hora por extenso' : 'Hora em número' }
    case 'legenda.numeros': return { texto: v === 'extenso' ? 'Números por extenso' : 'Números em algarismo' }
    default: return { texto: r.frase || 'Regra da legenda' }
  }
}

/** o que abriu embaixo da dobra sobe até aparecer */
const aVista = (el: HTMLElement | null) => el?.scrollIntoView({ block: 'nearest' })
const notaDa = (r: Regra, sempre: boolean) => ({
  sempre: sempre ? r.chave : undefined, cortes: r.nos_cortes ? r.chave : undefined,
  nota: sempre ? `Em todo vídeo novo${r.nos_cortes ? ' e nos cortes automáticos' : ''}` : r.nos_cortes ? 'Vale também nos cortes automáticos' : undefined,
})
function Regras() {
  const { projeto, mandar, largura, controle } = useEditor()
  const toast = useToast()
  const { pausas } = projeto
  // regra que nasceu com "sempre": tirar de onde?
  const [perguntando, setPerguntando] = useState<string | null>(null)
  const [mandando, setMandando] = useState<string | null>(null)
  /** O app muda a regra do canal, não este projeto: a verdade de cada linha vem de abrir de novo. */
  const tirarDoCanal = async (chave: string, soCortes: boolean) => {
    const eraDosCortes = projeto.regras.find((r) => r.chave === chave)?.nos_cortes
    setMandando(chave)
    try {
      await apiDestaq.tirarSempre(chave, projeto.canal, soCortes)
      setPerguntando(null)
      toast.ok(soCortes ? 'Os cortes automáticos não usam mais isso. Aqui, continua.' : `Não vale mais nos vídeos novos${eraDosCortes ? ' nem nos cortes automáticos' : ''}. Neste vídeo, continua.`)
      await controle.reler()
    } catch (e) { toast.erro(e) } finally { setMandando(null) }
  }
  const vel = String(pausas.velocidade).replace('.', ',')
  const linhas: { id: string; texto: string; cor?: string; nota?: string; sempre?: string; cortes?: string; tirar: Op }[] = [
    ...projeto.regras.map((r) => ({ id: r.id, ...lerRegra(r), ...notaDa(r, !!r.sempre), tirar: { op: 'regra.apagar', chave: r.chave } as Op })),
    ...(pausas.jeito === 'manter' ? [] : [{ id: 'pausas', texto: pausas.jeito === 'cortar' ? 'Pausas cortadas' : `Pausas aceleradas, ${vel}x`, tirar: { op: 'pausas.definir', jeito: 'manter' } as Op }]),
  ]
  return (
    <section aria-label="Vale para o vídeo todo" className="border-b border-linha px-3 pb-1.5 pt-2.5">
      <h3 className="text-[13px] font-semibold text-texto2">Vale para o vídeo todo</h3>
      <ul>
        {linhas.map((x) => (
          <li key={x.id} className="text-[14px] leading-5 text-texto"><div className={cx('flex min-h-[34px] gap-2', x.cortes ? 'items-start py-1.5' : 'items-center')}>
            {x.cor && <span className="h-4 w-4 shrink-0 rounded border border-contorno" style={{ backgroundColor: x.cor }} aria-hidden />}
            <span className="min-w-0 flex-1 break-words">{x.texto}{x.nota && <span className="block text-[12px] leading-4 text-texto2">{x.nota}</span>}
              {x.cortes && perguntando !== x.id && <Botao tam="sm" className={largura === 'celular' ? '!h-11 mt-1' : 'mt-1'} disabled={!!mandando} aria-label={`Tirar dos cortes automáticos: ${x.texto}`} onMouseDown={semFoco} onClick={() => void tirarDoCanal(x.cortes!, true)}>Tirar dos cortes</Botao>}</span>
            <BotaoIcone icone={Trash2} rotulo={`Tirar: ${x.texto}`} className={cx('border border-linha/70', largura === 'celular' ? '!h-11 !w-11' : 'h-7 w-7')} aria-expanded={x.sempre ? perguntando === x.id : undefined} onMouseDown={semFoco} onClick={() => (x.sempre ? setPerguntando(perguntando === x.id ? null : x.id) : mandar([x.tirar]))} />
          </div>
            {x.sempre && perguntando === x.id && (
              <div ref={aVista} role="group" aria-label="Tirar de onde?" className="mb-2 mt-1 rounded-lg border border-linha2 bg-painel2 p-2.5">
                <p className="text-[13px] text-texto2">Tirar de onde?</p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  <Botao tam="sm" disabled={!!mandando} onMouseDown={semFoco} onClick={() => { setPerguntando(null); mandar([x.tirar]) }}>Só deste vídeo</Botao>
                  <Botao tam="sm" carregando={mandando === x.sempre} onMouseDown={semFoco} onClick={() => void tirarDoCanal(x.sempre!, false)}>De todos os novos</Botao>
                  <Botao tam="sm" variante="fantasma" onMouseDown={semFoco} onClick={() => setPerguntando(null)}>Cancelar</Botao>
                </div>
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}

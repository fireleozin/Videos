// O que todas as partes do editor compartilham: projeto, tempo, item escolhido, aba aberta. Cada painel pega daqui com
// useEditor(); ninguém recebe o projeto por propriedade.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import type { ReactNode } from 'react'
import { apiDestaq } from '../../api/destaq'
import type { Item, MusicaProj, Op, Projeto, RespostaChat, Trecho } from '../../api/tiposDestaq'
import { useToast } from '../../components/Toast'
import { ControleProjeto } from '../../lib/destaq/controle'
import type { Retrato } from '../../lib/destaq/controle'
import { finalMaisPerto, janelaFinal, montarEdl, paraFinal, paraOrigem } from '../../lib/destaq/edl.ts'
import type { Edl } from '../../lib/destaq/edl.ts'
import { criarRelogio } from '../../lib/destaq/relogio.ts'
import type { Relogio } from '../../lib/destaq/relogio.ts'

export type AbaEditor = 'chat' | 'pedidos' | 'fala' | 'ajustar'
/** pausa e cortado não têm id no projeto: vão com o vídeo e os tempos */
export type Selecao =
  | { tipo: 'item' | 'trecho' | 'musica' | 'risco' | 'desfoque'; id: string }
  | { tipo: 'pausa' | 'cortado'; id: string; video: string; inicio: number; fim: number }
export type Largura = 'pc' | 'medio' | 'celular'

export interface Editor extends Retrato {
  id: string
  controle: ControleProjeto
  projeto: Projeto
  edl: Edl
  relogio: Relogio
  /** muda o projeto (na tela já, no app em seguida). `grupo` igual em seguida = um desfazer só */
  mandar: ControleProjeto['mandar']
  selecao: Selecao | null
  escolher: (s: Selecao | null) => void
  /** `de` vai sair do projeto e `para` entra no lugar dele: se era o escolhido, a escolha passa para o novo */
  seguirId: (de: string, para: string) => void
  itemEscolhido: Item | null
  trechoEscolhido: Trecho | null
  musicaEscolhida: MusicaProj | null
  aba: AbaEditor
  setAba: (a: AbaEditor) => void
  largura: Largura
  foco: boolean
  setFoco: (v: boolean) => void
  /** celular: a linha do tempo está no lugar da conversa e dos painéis */
  linhaAberta: boolean
  abrirLinha: (v: boolean) => void
  /** onde a agulha está, no vídeo de origem */
  agulha: () => { video: string; s: number; trecho: string } | null
  /** leva a agulha a um ponto do vídeo de origem (se foi cortado, ao ponto mais perto) */
  irPara: (video: string, s: number, opcoes?: { tocar?: boolean; antes?: number }) => void
  /** mostra o que acabou de entrar: com o vídeo parado, a agulha vai para um pouco depois do começo dele. Tocando, ou se a
   *  pessoa mexeu no vídeo depois de pedir (`gestos`), não anda. Devolve se foi */
  mostrarOQueEntrou: (ponto: { video: string; s: number }, gestos?: number) => boolean
  /** o ponto de que o chat fala: se a agulha está onde o app a deixou, é o começo do que entrou, e não o pouquinho depois */
  pontoDoChat: () => { video: string; s: number } | null
  /** pede ao chat o que está escrito (botão de exemplo, "mostre um exemplo") */
  escreverNoChat: (texto: string) => void
  textoDoChat: { texto: string; vez: number }
  /** "Ver este momento": 10 s de verdade */
  momento: boolean
  verMomento: () => void
  fecharMomento: () => void
}
/** iguais até o décimo de milésimo (o servidor arredonda em outra casa) */
function mesmaConta(a: Edl, b: Edl): boolean {
  if (a === b) return true
  const igual = (x: unknown, y: unknown): boolean => {
    if (typeof x === 'number' && typeof y === 'number') return Math.abs(x - y) < 1e-4
    if (typeof x !== 'object' || typeof y !== 'object' || !x || !y) return x === y || (x ?? null) === (y ?? null)
    const o = x as Record<string, unknown>, q = y as Record<string, unknown>
    return [...new Set([...Object.keys(o), ...Object.keys(q)])].every((k) => igual(o[k], q[k]))
  }
  // a marca muda até quando a conta dá no mesmo
  return igual({ ...a, marca: undefined }, { ...b, marca: undefined })
}
/** onde mora o que está escolhido (pausa e cortado não têm lista) */
function listaDe(s: Selecao, p: Projeto): { id: string }[] | null {
  return s.tipo === 'item' ? p.itens : s.tipo === 'trecho' ? p.trechos : s.tipo === 'musica' ? p.musicas : s.tipo === 'desfoque' ? p.desfoques : s.tipo === 'risco' ? p.riscos : null
}
/** texto e meme entram com animação: um pouquinho depois do começo, já dentro dele, para a pessoa ver o que pediu */
export const dentroDe = ([a, b]: readonly [number, number] | number[]) => Math.min(0.3, (b - a) / 2)
/** Aonde uma resposta leva o vídeo: o que entrou, a proposta que espera o "Aplicar" e a pergunta com uma opção só. */
function lugarDe(r: RespostaChat): { video: string; s: number } | null {
  if (r.tipo === 'aplicado' || r.tipo === 'confirmar') return r.ir_para ?? null
  const [o, outra] = r.opcoes ?? []
  if (r.tipo !== 'escolher' || !o || outra) return null
  return r.ir_para ?? (o.video !== undefined && o.inicio !== undefined ? { video: o.video, s: o.inicio } : null)
}
/** Com vários pedidos numa frase, o que já entrou vem antes do que ainda pergunta. */
const lugaresDe = (r: RespostaChat) => (r.tipo === 'varios' ? r.partes ?? [] : [r]).flatMap((x) => { const p = lugarDe(x); return p ? [{ p, fez: x.tipo === 'aplicado' }] : [] }).sort((a, b) => Number(b.fez) - Number(a.fez)).map((x) => x.p)
const Ctx = createContext<Editor | null>(null)
export function useEditor(): Editor {
  const e = useContext(Ctx)
  if (!e) throw new Error('useEditor fora do editor')
  return e
}

const larguraDe = (): Largura => (window.innerWidth >= 1280 ? 'pc' : window.innerWidth >= 1000 ? 'medio' : 'celular')
export function useLargura(): Largura {
  const [l, setL] = useState(larguraDe)
  useEffect(() => {
    const f = () => setL(larguraDe())
    window.addEventListener('resize', f)
    return () => window.removeEventListener('resize', f)
  }, [])
  return l
}

export function useControle(id: string): [ControleProjeto, Retrato] {
  const controle = useMemo(() => new ControleProjeto(id, apiDestaq), [id])
  useEffect(() => controle.iniciar(), [controle])
  return [controle, useSyncExternalStore(controle.assinar, controle.ler)]
}

export function ProvedorEditor({ controle, retrato, children }: { controle: ControleProjeto; retrato: Retrato & { projeto: Projeto }; children: ReactNode }) {
  const toast = useToast()
  const { projeto, fala, tempo } = retrato
  const largura = useLargura()
  const [selecaoCrua, setSelecao] = useState<Selecao | null>(null)
  // o item que nasceu na tela troca de id quando o app responde: a escolha acompanha no mesmo desenho
  const trocados = useRef<Record<string, string>>({})
  const selecao = useMemo(() => {
    let id = selecaoCrua?.id ?? ''
    const lista = selecaoCrua && listaDe(selecaoCrua, projeto)
    for (let k = 0; lista && k < 500 && trocados.current[id] && !lista.some((x) => x.id === id); k++) id = trocados.current[id]
    return selecaoCrua && id !== selecaoCrua.id ? { ...selecaoCrua, id } : selecaoCrua
  }, [selecaoCrua, projeto]) // eslint-disable-line react-hooks/exhaustive-deps
  const [aba, setAbaCrua] = useState<AbaEditor>(largura === 'pc' ? 'fala' : 'chat')
  const abaAntes = useRef<AbaEditor>(aba)
  const [foco, setFoco] = useState(false)
  const [linhaAberta, abrirLinha] = useState(false)
  useEffect(() => { if (largura !== 'celular') abrirLinha(false) }, [largura])
  const [momento, setMomento] = useState(false)
  const [textoDoChat, setTexto] = useState({ texto: '', vez: 0 })
  const relogio = useMemo(() => criarRelogio(), [])

  // só o que muda o tempo refaz as contas (mudar a cor de um texto não)
  const { trechos, itens, riscos, pausas, videos } = projeto
  const deTempo = useMemo(() => itens.filter((i) => i.tipo === 'velocidade' || i.tipo === 'replay' || (i.tipo === 'congelar' && i.acrescenta) || i.tipo === 'continua'), [itens])
  const chaveTempo = JSON.stringify([trechos, deTempo, riscos, pausas, videos.length, projeto.fps])
  // com tudo guardado no app, vale a conta dele; enquanto uma mudança está a caminho, a daqui
  const edlDita = useRef<Edl | null>(null)
  const edl = useMemo(() => {
    const novo = montarEdl(projeto, { fala, fps: projeto.fps, tempo }), antes = edlDita.current
    // a mesma conta feita pelos dois: continua a de antes, e o vídeo que toca nem percebe a troca
    if (antes && mesmaConta(antes, novo)) return antes
    edlDita.current = novo
    return novo
  }, [chaveTempo, fala, tempo]) // eslint-disable-line react-hooks/exhaustive-deps
  // cortou antes da agulha: ela continua na mesma imagem
  const edlAntes = useRef(edl)
  useEffect(() => {
    const o = edlAntes.current !== edl && !relogio.tocando ? paraOrigem(edlAntes.current, relogio.t) : null
    edlAntes.current = edl
    relogio.duracao = edl.total_final
    if (o) { const t = finalMaisPerto(edl, o.video, o.s); if (Math.abs(t - relogio.t) > 0.02) relogio.ir(t, true) }
  }, [edl, relogio])
  useEffect(() => () => relogio.pausar(), [relogio])

  useEffect(() => controle.aoTrocarIds((m) => {
    // se o provisório já tinha dado lugar a outro (duas mudanças seguidas), o de verdade aponta para esse outro
    for (const [tmp, id] of Object.entries(m)) { if (trocados.current[tmp]) trocados.current[id] = trocados.current[tmp]; else trocados.current[tmp] = id }
  }), [controle])
  // no celular, o do Desfazer mora na barra de cima, ao lado do botão (BarraTopo): embaixo ele taparia o campo e o Falar
  useEffect(() => controle.aoAvisar((t, tipo, chave) => { if (tipo === 'erro') toast.erro(t); else if (!chave || largura !== 'celular') toast[tipo](t, chave) }), [controle, toast, largura])

  const setAba = useCallback((a: AbaEditor) => { if (a !== 'ajustar') abaAntes.current = a; setAbaCrua(a) }, [])
  // escolher abre Ajustar; soltar volta para onde a pessoa estava
  const escolher = useCallback((s: Selecao | null) => {
    // frase marcada na conversa antes de escolher: o Ctrl+C passa a ser do que foi escolhido (num campo, a marca é de quem escreve)
    if (s && !document.activeElement?.matches('input, textarea')) getSelection()?.removeAllRanges()
    setSelecao((x) => (x?.id === s?.id && x?.tipo === s?.tipo ? x : s))
    setAbaCrua((a) => (s ? 'ajustar' : a === 'ajustar' ? abaAntes.current : a))
  }, [])
  // o que estava escolhido saiu do projeto (apagou, desfez)
  useEffect(() => {
    if (!selecao || selecao.tipo === 'pausa' || selecao.tipo === 'cortado') return
    if (!listaDe(selecao, projeto)?.some((x) => x.id === selecao.id)) escolher(null)
  }, [projeto, selecao, escolher])
  // estreitou ou alargou a janela: a aba Chat só existe quando os painéis dividem a mesma coluna
  useEffect(() => { if (largura === 'pc' && aba === 'chat') setAba('fala') }, [largura, aba, setAba])

  const agora = useRef({ edl, id: projeto.id, itens })
  agora.current = { edl, id: projeto.id, itens }
  // o player conta em quadros e pode passar um fio do fim: ali vale o último instante, e não "fora do vídeo"
  const agulha = useCallback(() => paraOrigem(agora.current.edl, Math.min(Math.max(relogio.t, 0), agora.current.edl.total_final)), [relogio])
  useEffect(() => { controle.onde = agulha; return () => { controle.onde = null } }, [controle, agulha])
  const irPara = useCallback((video: string, s: number, o: { tocar?: boolean; antes?: number } = {}) => {
    relogio.ir(Math.max(0, finalMaisPerto(agora.current.edl, video, s) - (o.antes ?? 0)))
    if (o.tocar) relogio.tocar()
  }, [relogio])
  // ---- depois de um "Pronto", a pessoa vê o que entrou
  const [ir, setIr] = useState<{ video: string; s: number } | null>(null)
  const pousou = useRef<{ gestos: number; video: string; s: number } | null>(null)
  const mostrarOQueEntrou = useCallback((p: { video: string; s: number }, gestos = relogio.gestos) => {
    if (relogio.tocando || relogio.gestos !== gestos) return false
    setIr({ video: p.video, s: p.s })
    return true
  }, [relogio])
  // só depois de a tela ter a conta nova do tempo (e de a agulha ter ficado na mesma imagem, logo acima)
  useEffect(() => {
    if (!ir || relogio.tocando) return
    const { edl: e, itens: l } = agora.current
    // o mais novo que começa ali
    const posto = l.filter((i) => !i.inteiro && i.video === ir.video && Math.abs(i.inicio - ir.s) < 0.05).pop(), j = posto && janelaFinal(e, posto)
    relogio.ir(j ? j[0] + dentroDe(j) : finalMaisPerto(e, ir.video, ir.s), true)
    pousou.current = j ? { gestos: relogio.gestos, ...ir } : null
  }, [ir, relogio])
  const pontoDoChat = useCallback(() => {
    const p = pousou.current
    if (p && !relogio.tocando && p.gestos === relogio.gestos && paraFinal(agora.current.edl, p.video, p.s) !== null) return { video: p.video, s: p.s }
    const a = agulha()
    return a && { video: a.video, s: a.s }
  }, [relogio, agulha])
  useEffect(() => { controle.gestos = () => relogio.gestos; return () => { controle.gestos = null } }, [controle, relogio])
  useEffect(() => controle.aoChegarResposta((r, mensagem, gestos) => {
    const lugares = lugaresDe(r), foi = lugares.length > 0 && mostrarOQueEntrou(lugares[0], gestos)
    // dois pedidos numa frase: o vídeo só vai a um deles
    if (mensagem && lugares.length && (!foi || lugares.length > 1)) controle.marcar(mensagem, { naoFoi: true })
  }), [controle, mostrarOQueEntrou])
  const escreverNoChat = useCallback((texto: string) => { setTexto((x) => ({ texto, vez: x.vez + 1 })); if (largura !== 'pc') setAba('chat'); abrirLinha(false) }, [largura, setAba])
  // `false` = a pessoa cancelou antes de o app responder: assim que ele responder, manda parar
  const momentoAberto = useRef(false)
  const verMomento = useCallback(() => {
    relogio.pausar()
    momentoAberto.current = true
    setMomento(true)
    apiDestaq.janela(agora.current.id, relogio.t).then(() => (momentoAberto.current ? undefined : apiDestaq.cancelarJanela(agora.current.id).catch(() => {}))).then(() => controle.consultar())
      .catch((e) => { if (!momentoAberto.current) return; momentoAberto.current = false; setMomento(false); toast.erro(e) })
  }, [relogio, controle, toast])
  const fecharMomento = useCallback(() => {
    momentoAberto.current = false
    setMomento(false)
    if (controle.ler().janela?.estado === 'fazendo') void apiDestaq.cancelarJanela(agora.current.id).catch(() => {}).then(() => controle.consultar())
  }, [controle])
  const seguirId = useCallback((de: string, para: string) => { trocados.current[de] = para }, [])
  const mandar = useCallback<ControleProjeto['mandar']>((ops, o) => controle.mandar(ops, o), [controle])

  const valor: Editor = {
    ...retrato, id: projeto.id, controle, projeto, edl, relogio, mandar, selecao, escolher, seguirId,
    itemEscolhido: selecao?.tipo === 'item' ? projeto.itens.find((i) => i.id === selecao.id) ?? null : null,
    trechoEscolhido: selecao?.tipo === 'trecho' ? projeto.trechos.find((i) => i.id === selecao.id) ?? null : null,
    musicaEscolhida: selecao?.tipo === 'musica' ? projeto.musicas.find((i) => i.id === selecao.id) ?? null : null,
    aba, setAba, largura, foco, setFoco, linhaAberta, abrirLinha, agulha, irPara, mostrarOQueEntrou, pontoDoChat, escreverNoChat, textoDoChat, momento, verMomento, fecharMomento,
  }
  return <Ctx.Provider value={valor}>{children}</Ctx.Provider>
}

/** Apaga o que está escolhido, seja o que for (tecla Delete e botão Apagar). */
export function opsDeApagar(s: Selecao | null, p: Projeto): Op[] {
  if (!s) return []
  if (s.tipo === 'item') return [{ op: 'item.apagar', id: s.id }]
  if (s.tipo === 'musica') return [{ op: 'musica.apagar', id: s.id }]
  if (s.tipo === 'risco') return [{ op: 'fala.devolver', id: s.id }]
  if (s.tipo === 'desfoque') return [{ op: 'desfoque.apagar', id: s.id }]
  if (s.tipo === 'cortado') return [{ op: 'trecho.devolver', video: s.video, inicio: s.inicio, fim: s.fim }]
  const t = s.tipo === 'trecho' ? p.trechos.find((x) => x.id === s.id) : null
  return t ? [{ op: 'trecho.cortar', video: t.video, inicio: t.inicio, fim: t.fim }] : []
}

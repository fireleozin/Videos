// O que todas as partes do editor compartilham: projeto, tempo, item escolhido, aba aberta. Cada painel pega daqui com
// useEditor(); ninguém recebe o projeto por propriedade.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import type { ReactNode } from 'react'
import { apiDestaq } from '../../api/destaq'
import type { Item, MusicaProj, Op, Projeto, Trecho } from '../../api/tiposDestaq'
import { useToast } from '../../components/Toast'
import { ControleProjeto } from '../../lib/destaq/controle'
import type { Retrato } from '../../lib/destaq/controle'
import { finalMaisPerto, montarEdl, paraOrigem } from '../../lib/destaq/edl.ts'
import type { Edl } from '../../lib/destaq/edl.ts'
import { criarRelogio } from '../../lib/destaq/relogio.ts'
import type { Relogio } from '../../lib/destaq/relogio.ts'

export type AbaEditor = 'chat' | 'pedidos' | 'fala' | 'ajustar'
/** pausa e cortado não têm id no projeto: vão com o vídeo e os tempos */
export type Selecao =
  | { tipo: 'item' | 'trecho' | 'musica' | 'risco'; id: string }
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
  /** pede ao chat o que está escrito (botão de exemplo, "mostre um exemplo") */
  escreverNoChat: (texto: string) => void
  textoDoChat: { texto: string; vez: number }
  /** "Ver este momento": 10 s de verdade */
  momento: boolean
  verMomento: () => void
  fecharMomento: () => void
}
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
  const { projeto, fala } = retrato
  const largura = useLargura()
  const [selecaoCrua, setSelecao] = useState<Selecao | null>(null)
  // o item que nasceu na tela troca de id quando o app responde: a escolha acompanha no mesmo desenho
  const trocados = useRef<Record<string, string>>({})
  const selecao = useMemo(() => (selecaoCrua && trocados.current[selecaoCrua.id] ? { ...selecaoCrua, id: trocados.current[selecaoCrua.id] } : selecaoCrua), [selecaoCrua, projeto]) // eslint-disable-line react-hooks/exhaustive-deps
  const [aba, setAbaCrua] = useState<AbaEditor>(largura === 'pc' ? 'pedidos' : 'chat')
  const abaAntes = useRef<AbaEditor>(aba)
  const [foco, setFoco] = useState(false)
  const [linhaAberta, abrirLinha] = useState(false)
  useEffect(() => { if (largura !== 'celular') abrirLinha(false) }, [largura])
  const [momento, setMomento] = useState(false)
  const [textoDoChat, setTexto] = useState({ texto: '', vez: 0 })
  const relogio = useMemo(() => criarRelogio(), [])

  // só o que muda o tempo refaz as contas (mudar a cor de um texto não)
  const { trechos, itens, riscos, pausas, videos } = projeto
  const deTempo = useMemo(() => itens.filter((i) => i.tipo === 'velocidade' || i.tipo === 'replay' || (i.tipo === 'congelar' && i.acrescenta)), [itens])
  const chaveTempo = JSON.stringify([trechos, deTempo, riscos, pausas, videos.length])
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const edl = useMemo(() => montarEdl(projeto, { fala }), [chaveTempo, fala])
  // cortou antes da agulha: ela continua na mesma imagem
  const edlAntes = useRef(edl)
  useEffect(() => {
    const o = edlAntes.current !== edl && !relogio.tocando ? paraOrigem(edlAntes.current, relogio.t) : null
    edlAntes.current = edl
    relogio.duracao = edl.total_final
    if (o) { const t = finalMaisPerto(edl, o.video, o.s); if (Math.abs(t - relogio.t) > 0.02) relogio.ir(t) }
  }, [edl, relogio])
  useEffect(() => () => relogio.pausar(), [relogio])

  useEffect(() => controle.aoTrocarIds((m) => { Object.assign(trocados.current, m) }), [controle])
  useEffect(() => controle.aoAvisar((t, tipo) => (tipo === 'erro' ? toast.erro(t) : toast.info(t))), [controle, toast])

  const setAba = useCallback((a: AbaEditor) => { if (a !== 'ajustar') abaAntes.current = a; setAbaCrua(a) }, [])
  // escolher abre Ajustar; soltar volta para onde a pessoa estava
  const escolher = useCallback((s: Selecao | null) => {
    setSelecao((x) => (x?.id === s?.id && x?.tipo === s?.tipo ? x : s))
    setAbaCrua((a) => (s ? 'ajustar' : a === 'ajustar' ? abaAntes.current : a))
  }, [])
  // o que estava escolhido saiu do projeto (apagou, desfez)
  useEffect(() => {
    if (!selecao || selecao.tipo === 'pausa' || selecao.tipo === 'cortado') return
    const lista = selecao.tipo === 'item' ? projeto.itens : selecao.tipo === 'trecho' ? projeto.trechos : selecao.tipo === 'musica' ? projeto.musicas : projeto.riscos
    if (!(lista as { id: string }[]).some((x) => x.id === selecao.id)) escolher(null)
  }, [projeto, selecao, escolher])
  // estreitou ou alargou a janela: a aba Chat só existe quando os painéis dividem a mesma coluna
  useEffect(() => { if (largura === 'pc' && aba === 'chat') setAba('pedidos') }, [largura, aba, setAba])

  const agora = useRef({ edl, id: projeto.id })
  agora.current = { edl, id: projeto.id }
  const agulha = useCallback(() => paraOrigem(agora.current.edl, relogio.t), [relogio])
  const irPara = useCallback((video: string, s: number, o: { tocar?: boolean; antes?: number } = {}) => {
    relogio.ir(Math.max(0, finalMaisPerto(agora.current.edl, video, s) - (o.antes ?? 0)))
    if (o.tocar) relogio.tocar()
  }, [relogio])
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
  const mandar = useCallback<ControleProjeto['mandar']>((ops, o) => controle.mandar(ops, o), [controle])

  const valor: Editor = {
    ...retrato, id: projeto.id, controle, projeto, edl, relogio, mandar, selecao, escolher,
    itemEscolhido: selecao?.tipo === 'item' ? projeto.itens.find((i) => i.id === selecao.id) ?? null : null,
    trechoEscolhido: selecao?.tipo === 'trecho' ? projeto.trechos.find((i) => i.id === selecao.id) ?? null : null,
    musicaEscolhida: selecao?.tipo === 'musica' ? projeto.musicas.find((i) => i.id === selecao.id) ?? null : null,
    aba, setAba, largura, foco, setFoco, linhaAberta, abrirLinha, agulha, irPara, escreverNoChat, textoDoChat, momento, verMomento, fecharMomento,
  }
  return <Ctx.Provider value={valor}>{children}</Ctx.Provider>
}

/** Apaga o que está escolhido, seja o que for (tecla Delete e botão Apagar). */
export function opsDeApagar(s: Selecao | null, p: Projeto): Op[] {
  if (!s) return []
  if (s.tipo === 'item') return [{ op: 'item.apagar', id: s.id }]
  if (s.tipo === 'musica') return [{ op: 'musica.apagar', id: s.id }]
  if (s.tipo === 'risco') return [{ op: 'fala.devolver', id: s.id }]
  if (s.tipo === 'cortado') return [{ op: 'trecho.devolver', video: s.video, inicio: s.inicio, fim: s.fim }]
  const t = s.tipo === 'trecho' ? p.trechos.find((x) => x.id === s.id) : null
  return t ? [{ op: 'trecho.cortar', video: t.video, inicio: t.inicio, fim: t.fim }] : []
}

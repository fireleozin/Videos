// A linha do tempo: vídeo, fala, textos, efeitos, memes e música no tempo do vídeo pronto. As mudanças saem em tempo de
// origem. Só o que está perto da janela existe na página; agulha e arrasto mexem direto no estilo, sem redesenhar.
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Captions, ChevronDown, ChevronUp, CloudOff, Laugh, Mic, Music, Plus, Sparkles, TriangleAlert, Type, Undo2, Video } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { Desfoque, Item, MusicaProj, Op } from '../../api/tiposDestaq'
import { Botao, BotaoIcone } from '../../components/ui'
import { finalParaMontado, pedacosFinais, temLugar } from '../../lib/destaq/edl.ts'
import { cx } from '../../lib/formato'
import { pedirMaisVideos } from './AcrescentarVideos'
import { useEditor } from './editor'
import type { Selecao } from './editor'
import { aCoisa, fraseDa, useParadas } from './previa/alvo'
import type { Parada } from './previa/alvo'
import { NOME_TIPO, duracao, ehNarracao, fraseNaoBaixou, mmssd, nomeDesfoque, nomeItem, plural } from './nomes'
import { mudarDesfoque } from './paineis/AjusteDesfoque'
import { BotoesNaoBaixou } from './paineis/NaoBaixou'
import { arrastar, cancelarArrasto } from './linha/arrasto'
import { BarraLinha } from './linha/BarraLinha'
import { desenharFala, desenharRegua, desenharTira, pincel, useCores, useTiras } from './linha/desenho'
import type { AvisoFala } from './linha/desenho'
import { Peca, PecaCorte, PecaVideo, iconeDe } from './linha/Pecas'
import type { FaixaPeca } from './linha/Pecas'
import { useOndas } from './linha/onda'
import { useArquivosDosItens } from './previa/acervoPrevia'
import {
  GRUDA_PX, MAX_FILAS, MENOR_ITEM, MENOR_NARRACAO, NOME_JEITO, PXS_MAX, PXS_MIN, SOBRA, apararNarracao, apararPara, baseArrasto, baseMusica, blocos as blocosDe, busca, emendas as emendasDe, empilhar, frasesNaLinha, grudar, idCortado, idPausa, janela, limitesAparar, limitesNarracao,
  marcasDeCorte, mesmaPausa, moverPara, palavrasNaLinha, pausasNaLinha, pontaDoPedaco, prender, pxsDeTudo, pxsInicial,
} from './linha/tempo'
import type { Alvo, NaLinha } from './linha/tempo'

const BLOCO = 512
const LINHA_BRANCA = <span className="absolute inset-y-0 -left-px w-[2px] bg-texto shadow-[0_0_0_1px_rgb(var(--tl-fundo)/.6)]" />
const FAIXAS: { id: FaixaPeca; nome: string; um: string; varios: string; icone: LucideIcon }[] = [
  { id: 'narracao', nome: 'Narração', um: 'narração', varios: 'narrações', icone: Mic },
  { id: 'texto', nome: 'Textos', um: 'texto', varios: 'textos', icone: Type }, { id: 'efeito', nome: 'Efeitos', um: 'efeito', varios: 'efeitos', icone: Sparkles },
  { id: 'midia', nome: 'Memes e sons', um: 'meme ou som', varios: 'memes e sons', icone: Laugh }, { id: 'musica', nome: 'Música', um: 'música', varios: 'músicas', icone: Music },
]
const DICA_BARRA = 'O que você colocar aparece aqui.'
const DICA_VAZIA = 'Textos, efeitos, memes e música aparecem aqui. Use Colocar ou peça no chat.'
const chaveDe = (s: Selecao | null) => (s ? `${s.tipo}:${s.id}` : null)
interface Vista { pxs: number; bloco: number; /** no meio do zoom: só o que está à vista; a sobra dos lados vem quando ele para */ justa?: boolean }

export function LinhaFaixas({ aoContar }: { /** quantas faixas e filas há além de Vídeo e Fala: quem monta a tela dá altura para elas */ aoContar?: (faixas: number, filas: number) => void }) {
  const ed = useEditor()
  const { projeto, edl, relogio, fala, preparo, selecao, escolher, setAba, mandar, largura } = ed
  const dedo = largura === 'celular'
  // com Ajustar fora da tela (celular, modo foco), quem conta que não baixou é a própria linha
  const naoVeio = (dedo || ed.foco) && ed.itemEscolhido?.estado === 'erro' ? ed.itemEscolhido : null
  // o aviso abre embaixo do dedo que escolheu a peça: esse mesmo toque não pode apertar o botão dele
  const avisoEm = useRef(0)
  useLayoutEffect(() => { avisoEm.current = performance.now() }, [naoVeio?.id])
  const cor = useCores()
  const tiras = useTiras(preparo)

  // ---------------------------------------------------------------- contas (só refaz o que mudou)
  const pedacos = useMemo(() => pedacosFinais(edl), [edl])
  const blocos = useMemo(() => blocosDe(pedacos), [pedacos])
  const legenda = JSON.stringify(projeto.legenda)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const palavras = useMemo(() => palavrasNaLinha(pedacos, fala, projeto.legenda), [pedacos, fala, legenda])
  const frases = useMemo(() => frasesNaLinha(palavras), [palavras])
  const pausas = useMemo(() => pausasNaLinha(edl, pedacos), [edl, pedacos])
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const emendas = useMemo(() => emendasDe(projeto, edl), [edl])
  const porId = useMemo(() => new Map<string, Item | MusicaProj | Desfoque>([...projeto.itens.map((i) => [`item:${i.id}`, i] as const), ...projeto.musicas.map((m) => [`musica:${m.id}`, m] as const), ...projeto.desfoques.map((d) => [`desfoque:${d.id}`, d] as const)]), [projeto.itens, projeto.musicas, projeto.desfoques])
  const paradas = useParadas(projeto, edl)
  const faixas = useMemo(() => FAIXAS.flatMap((f) => {
    const lista: { chave: string; i: Item | MusicaProj | Desfoque }[] = f.id === 'musica' ? projeto.musicas.map((m) => ({ chave: `musica:${m.id}`, i: m })) : projeto.itens.filter((i) => (ehNarracao(i) ? 'narracao' : i.faixa) === f.id).map((i) => ({ chave: `item:${i.id}`, i }))
    // o borrão posto à mão mora com os efeitos
    if (f.id === 'efeito') for (const d of projeto.desfoques) lista.push({ chave: `desfoque:${d.id}`, i: d })
    const pos = lista.flatMap(({ chave, i }) => { const j = janela(edl, pedacos, i); return j ? [{ chave, a: j[0], b: j[1] }] : [] })
    return pos.length ? [{ ...f, ...empilhar(pos) }] : []
  }), [projeto.itens, projeto.musicas, projeto.desfoques, edl, pedacos])
  const nFilas = faixas.reduce((s, f) => s + f.filas, 0)
  useLayoutEffect(() => aoContar?.(faixas.length, nFilas), [aoContar, faixas.length, nFilas])
  const onde = useMemo(() => {
    const m = new Map<string, { a: number; b: number }>()
    for (const f of faixas) for (const i of f.itens) m.set(i.chave, i)
    for (const b of blocos) m.set(`trecho:${b.trecho}`, b)
    return m
  }, [faixas, blocos])
  const avisosFala = useMemo(() => {
    const out: AvisoFala[] = [], de = new Map<string, number>()
    for (const b of blocos) {
      const f = preparo[b.video]?.fala
      if (!f || f.estado === 'ok') continue
      let ate = f.estado === 'fazendo' ? Math.max(b.a, ...pedacos.filter((p) => p.trecho === b.trecho && p.ini < (f.ate_s ?? 0)).map((p) => p.em + Math.min(p.dur, ((f.ate_s ?? 0) - p.ini) / p.vel))) : b.a
      // a última palavra ou pausa pode passar do ponto ouvido: o aviso vem sempre depois dela
      const k = busca(palavras.ini, b.b) - 1
      if (k >= 0 && palavras.ini[k] >= b.a) ate = Math.max(ate, palavras.fim[k])
      for (const p of pausas) if (p.a >= b.a && p.b < b.b - 0.5) ate = Math.max(ate, p.b)
      if (b.b - ate <= 0.5) continue
      // um aviso por vídeo: dividido em pedaços, fica no maior trecho que falta
      const antes = de.get(b.video)
      if (antes !== undefined && b.b - ate <= out[antes].b - out[antes].a) continue
      const novo: AvisoFala = { a: ate, b: b.b, texto: f.estado === 'sem_fala' ? 'Sem fala' : f.estado === 'erro' ? 'Não consegui ouvir este vídeo' : f.estado === 'fila' ? 'Na fila para ouvir' : 'Ouvindo…' }
      if (antes === undefined) de.set(b.video, out.push(novo) - 1)
      else out[antes] = novo
    }
    return out
  }, [blocos, pedacos, preparo, palavras, pausas])
  const total = edl.total_final
  // a onda da narração, quando o navegador consegue abrir a gravação
  const narracoes = useMemo(() => projeto.itens.filter((i) => ehNarracao(i)), [projeto.itens])
  const arquivos = useArquivosDosItens(projeto.id, narracoes)
  const ondas = useOndas([...arquivos.values()].map((x) => x.url), narracoes.map((i) => fala?.[i.id]?.estado ?? '').join())
  const ondaDe = (id: string) => ondas.get(arquivos.get(id)?.url ?? '')

  // ---------------------------------------------------------------- janela, rolagem e zoom
  const rol = useRef<HTMLDivElement>(null)
  const [tela, setTela] = useState({ larg: 0, alt: 0 })
  const [vista, setVista] = useState<Vista | null>(null)
  // janela baixa (notebook, celular pequeno): faixas mais finas, para textos, efeitos e memes aparecerem sem rolar
  const baixa = tela.alt > 0 && (dedo ? tela.alt < 345 : tela.alt < 150 || (tela.alt < 200 && window.innerHeight < 760))
  // nem assim cabem todas (o vídeo não cede mais lugar): um pouco mais finas ainda, para rolar o menos possível
  const fina = baixa && !dedo && nFilas > 0 && 78 + nFilas * 22 + faixas.length * 3 > tela.alt
  const ROT = dedo ? 44 : 124, H_REGUA = dedo ? 28 : fina ? 18 : baixa ? 20 : 22, H_ITEM = dedo ? 44 : fina ? 18 : baixa ? 20 : 24, H_FALA = dedo ? (baixa ? 28 : 44) : fina ? 18 : baixa ? 20 : 24, VAO = dedo ? 3 : fina ? 1 : 2
  const pos = useRef({ x: 0, alvo: null as number | null, mexeuZoom: false, rolando: 0, segue: true })
  const { larg } = tela
  const pxs = vista?.pxs ?? 10, bloco = vista?.bloco ?? 0, deLonge = pxs < 45
  useLayoutEffect(() => {
    const el = rol.current!
    const medir = () => setTela((t) => { const n = { larg: Math.max(0, el.clientWidth - ROT), alt: el.clientHeight }; return n.larg === t.larg && n.alt === t.alt ? t : n })
    const ob = new ResizeObserver(medir)
    ob.observe(el); medir()
    return () => ob.disconnect()
  }, [ROT])
  // abre mostrando tudo que cabe com sentido; depois disso, cortar não muda a escala
  useLayoutEffect(() => {
    if (larg <= 0 || total <= 0 || pos.current.mexeuZoom) return
    setVista((v) => { const n = pxsInicial(larg, total); return v?.pxs === n ? v : { pxs: n, bloco: 0 } })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [larg, total > 0])
  const zoomPara = useCallback((novo: number, noX?: number) => {
    const { pxs: z, larg: L, total: d } = agora.current
    const alvo = prender(novo, Math.min(PXS_MIN, pxsDeTudo(L, d)), PXS_MAX)
    // no ponto do mouse; sem mouse, na agulha se ela está à vista; senão no meio
    const ag = relogio.t * z - pos.current.x
    const x = noX ?? (ag >= 0 && ag <= L ? ag : L / 2)
    const t = (pos.current.x + x) / z
    pos.current.mexeuZoom = true
    pos.current.alvo = prender(t * alvo - x, 0, d * alvo)
    setVista({ pxs: alvo, bloco: Math.floor(pos.current.alvo / BLOCO), justa: true })
  }, [relogio])
  const verTudo = useCallback(() => {
    pos.current.mexeuZoom = true; pos.current.alvo = 0
    setVista({ pxs: pxsDeTudo(agora.current.larg, agora.current.total), bloco: 0 })
  }, [])
  const largTotal = Math.max(larg, total * pxs + SOBRA)
  useLayoutEffect(() => {
    if (pos.current.alvo === null || !rol.current) return
    rol.current.scrollLeft = pos.current.alvo
    pos.current.x = rol.current.scrollLeft
    pos.current.alvo = null
  }, [vista])
  const aoRolar = () => {
    verMais()
    const x = rol.current!.scrollLeft
    if (x === pos.current.x && Math.floor(x / BLOCO) === bloco) return
    pos.current.x = x
    const b = Math.floor(x / BLOCO)
    if (b !== bloco) setVista((v) => (v ? { ...v, bloco: b } : v))
  }
  const rolarPara = useCallback((x: number) => { const el = rol.current; if (el) { el.scrollLeft = x; pos.current.x = el.scrollLeft } }, [])

  // ---------------------------------------------------------------- medidas das faixas
  const alturaFaixas = faixas.reduce((s, f) => s + f.filas * (H_ITEM + VAO) + VAO + 1, 0)
  // só Vídeo e Fala: a dica do que falta mora embaixo se couber; senão, na barra. Ela nunca tira altura do vídeo
  const sobraVideo = tela.alt - H_REGUA - H_FALA - 6 - alturaFaixas - (faixas.length && !baixa ? 14 : 4)
  const dicaEmbaixo = !faixas.length && (dedo || sobraVideo >= 40 + 40)
  const H_VIDEO = dedo ? (baixa ? 44 : 60) : Math.round(prender(sobraVideo - (dicaEmbaixo ? 40 : 0), fina ? 28 : baixa ? 32 : 40, 74))
  const alturaTudo = H_REGUA + H_VIDEO + 6 + H_FALA + alturaFaixas
  // faixa escondida embaixo: a borda esmaece, e o canto da régua diz quantas são. -1: só há faixa escondida em cima
  const [mais, setMais] = useState(false)
  const [fora, setFora] = useState(0)
  // pela conta, sem perguntar à página: perguntar a cada passo do zoom faz ela refazer as contas dela
  const verMais = () => { const el = rol.current; if (!el) return
    setMais(alturaTudo + (dicaEmbaixo ? 40 : 0) - tela.alt - el.scrollTop > 6)
    let y = alturaTudo - alturaFaixas - tela.alt - el.scrollTop, n = 0
    for (const f of faixas) { y += f.filas * (H_ITEM + VAO) + VAO + 1; if (y > 6) n++ }
    setFora(n || (el.scrollTop > 6 && faixas.length ? -1 : 0))
  }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(verMais, [tela, alturaTudo, faixas.length])
  const justa = !!vista?.justa, sobra = justa ? 0 : 1
  const x0 = Math.max(0, (bloco - sobra) * BLOCO), largJanela = larg + (1 + 2 * sobra) * BLOCO
  const largCanvas = Math.min(largJanela, largTotal - x0)
  const t0 = x0 / pxs, t1 = (x0 + largJanela) / pxs
  useEffect(() => {
    if (!justa) return
    const t = setTimeout(() => setVista((v) => (v?.justa ? { ...v, justa: false } : v)), 160)
    return () => clearTimeout(t)
  }, [justa, vista])
  const H_CORTE = dedo ? 26 : 20
  // faixa baixa: o selo não cabe embaixo do nome, então vira só a tesoura (o tempo fica na dica e em Devolver)
  const soTesoura = H_VIDEO < H_CORTE + 23
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const cortes = useMemo(() => marcasDeCorte(projeto, edl, pxs, soTesoura ? Infinity : dedo ? 122 : 108, dedo ? 34 : 24), [edl, pxs, dedo, soTesoura])

  // ---------------------------------------------------------------- desenho
  const cRegua = useRef<HTMLCanvasElement>(null), cVideo = useRef<HTMLCanvasElement>(null), cFala = useRef<HTMLCanvasElement>(null)
  const pausaEscolhida = selecao?.tipo === 'pausa' ? selecao : null
  const riscoEscolhido = selecao?.tipo === 'risco' ? selecao.id : null
  useLayoutEffect(() => {
    if (!vista || larg <= 0) return
    const g = pincel(cRegua.current, largCanvas, H_REGUA - 1)
    if (g) desenharRegua(g, { x0, larg: largCanvas, alt: H_REGUA - 1, pxs, dur: total, cor })
  }, [vista, larg, largCanvas, H_REGUA, x0, pxs, total, cor])
  useLayoutEffect(() => {
    if (!vista || larg <= 0) return
    const g = pincel(cVideo.current, largCanvas, H_VIDEO)
    if (g) desenharTira(g, { blocos, pedacos, tiras, x0, larg: largCanvas, alt: H_VIDEO, pxs, cor })
  }, [vista, larg, largCanvas, H_VIDEO, x0, pxs, blocos, pedacos, tiras, cor])
  useLayoutEffect(() => {
    if (!vista || larg <= 0) return
    const g = pincel(cFala.current, largCanvas, H_FALA)
    if (g) desenharFala(g, { palavras: deLonge ? frases : palavras, frases: deLonge, pausas, emendas, avisos: avisosFala, escolhida: (p) => !!pausaEscolhida && mesmaPausa(pausaEscolhida, p), riscoEscolhido, velPausa: projeto.pausas.velocidade, repete: Math.max(480, larg), x0, larg: largCanvas, alt: H_FALA, pxs, cor })
  }, [vista, larg, largCanvas, H_FALA, x0, pxs, palavras, frases, deLonge, pausas, emendas, avisosFala, pausaEscolhida, riscoEscolhido, projeto.pausas.velocidade, cor])

  // ---------------------------------------------------------------- agulha
  const cabeca = useRef<HTMLDivElement>(null), agulha = useRef<HTMLDivElement>(null), agulha2 = useRef<HTMLDivElement>(null), guia = useRef<HTMLDivElement>(null), guia2 = useRef<HTMLDivElement>(null), etiqueta = useRef<HTMLDivElement>(null), veu = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    let primeira = true
    return relogio.assinar((t) => {
      const x = t * pxs, tr = `translate3d(${x}px,0,0)`
      if (cabeca.current) cabeca.current.style.transform = tr
      if (agulha.current) agulha.current.style.transform = tr
      if (agulha2.current) agulha2.current.style.transform = tr
      if (primeira) { primeira = false; return }
      if (pos.current.rolando || larg <= 0) return
      const v = x - pos.current.x
      const aVista = v >= 0 && v <= larg - 8
      if (relogio.tocando) {
        // a pessoa rolou para ver outra parte: não puxa de volta até a agulha voltar a aparecer
        if (aVista) pos.current.segue = true
        if (pos.current.segue && v > larg - 48) rolarPara(x - 48)
        else if (pos.current.segue && v < 0) rolarPara(x - 48)
      } else if (!aVista) rolarPara(Math.max(0, x - larg * 0.4))
    })
  }, [relogio, pxs, larg, rolarPara])
  useEffect(() => relogio.assinarEstado((v) => { if (v) pos.current.segue = true }), [relogio])

  // ---------------------------------------------------------------- foco do teclado: um só ponto de entrada (Tab), setas dentro
  const nav = useMemo(() => [
    [...blocos.map((b) => ({ chave: `trecho:${b.trecho}`, a: b.a, b: b.b })), ...cortes.map((c) => ({ chave: c.chave, a: c.cortes[0].final - 1e-3, b: c.cortes[0].final }))].sort((a, b) => a.a - b.a),
    ...faixas.map((f) => f.itens),
  ].filter((l) => l.length), [blocos, cortes, faixas])
  const [entrada, setEntrada] = useState<string | null>(null)
  const chaveSel = chaveDe(selecao)
  const existe = (c: string | null) => !!c && nav.some((l) => l.some((x) => x.chave === c))
  const tab = existe(entrada) ? entrada : existe(chaveSel) ? chaveSel : nav[0]?.[0]?.chave ?? null
  const focar = useRef<string | null>(null)
  useEffect(() => {
    if (!focar.current) return
    const el = rol.current?.querySelector<HTMLElement>(`[data-chave="${CSS.escape(focar.current)}"]`)
    if (el) { el.focus({ preventScroll: true }); el.scrollIntoView({ block: 'nearest', inline: 'nearest' }); focar.current = null }
  })
  // escolhido por fora (chat, lista de pedidos) ou meio escondido embaixo: traz para a vista
  const trazida = useRef<{ chave: string; a: number; b: number } | null>(null)
  useEffect(() => {
    // é a mesma peça, que só ganhou o nome definitivo quando o app respondeu: se a pessoa já rolou, fica onde ela está
    const j = chaveSel ? onde.get(chaveSel) : null, u = trazida.current
    trazida.current = chaveSel && j ? { chave: chaveSel, a: j.a, b: j.b } : null
    if (j && u && u.chave !== chaveSel && !onde.has(u.chave) && Math.abs(u.a - j.a) < 0.05 && Math.abs(u.b - j.b) < 0.05) return
    const el = chaveSel && !pos.current.rolando ? rol.current?.querySelector<HTMLElement>(`[data-chave="${CSS.escape(chaveSel)}"]`) : null
    const area = rol.current
    if (!el || !area) return
    const a = area.getBoundingClientRect(), r = el.getBoundingClientRect(), base = a.top + area.clientHeight
    if (r.bottom > base - 4) area.scrollTop += r.bottom - base + 8
    else if (!/^(trecho|cortado)/.test(chaveSel!) && r.top < a.top + H_REGUA + H_VIDEO + 6) area.scrollTop -= a.top + H_REGUA + H_VIDEO + 10 - r.top
    if (!chaveSel!.startsWith('trecho:') && (r.right < a.left + ROT || r.left > a.left + area.clientWidth)) rolarPara(pos.current.x + r.left - a.left - ROT - larg * 0.4)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chaveSel, naoVeio?.id])
  // entrou algo que não foi escolhido (o chat pôs, um Desfazer devolveu) numa faixa escondida: a linha desce até ela
  const tinha = useRef<Set<string> | null>(null)
  useEffect(() => {
    const u = tinha.current, l = faixas.flatMap((f) => f.itens.map((i) => i.chave))
    tinha.current = new Set(l)
    const nova = u && l.length > u.size ? l.filter((c) => !u.has(c)) : []
    const area = rol.current, k = nova.length && !nova.includes(chaveSel ?? '') ? faixas.findIndex((f) => f.itens.some((i) => nova.includes(i.chave))) : -1
    if (!area || k < 0) return
    let y = alturaTudo - alturaFaixas
    for (const f of faixas.slice(0, k)) y += f.filas * (H_ITEM + VAO) + VAO + 1
    const base = y + faixas[k].filas * (H_ITEM + VAO) + VAO + 1
    if (base > area.scrollTop + tela.alt) area.scrollTop = base - tela.alt
    else if (y < area.scrollTop + H_REGUA + H_VIDEO + 6) area.scrollTop = y - H_REGUA - H_VIDEO - 6
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [faixas])
  const [aoVivo, setAoVivo] = useState('')
  // mexeu no escolhido (arrastando, pelas teclas ou no painel): diz onde ele parou
  const antesSel = useRef<{ chave: string; a: number; b: number } | null>(null)
  useEffect(() => {
    const j = chaveSel ? onde.get(chaveSel) : null, u = antesSel.current
    antesSel.current = chaveSel && j ? { chave: chaveSel, a: j.a, b: j.b } : null
    if (!u || !j || u.chave !== chaveSel || selecao?.tipo === 'trecho') return
    if (Math.abs(u.a - j.a) > 0.02) setAoVivo(`Movido para ${mmssd(j.a)}`)
    else if (Math.abs(u.b - j.b) > 0.02) setAoVivo(`Agora vai até ${mmssd(j.b)}`)
  }, [chaveSel, onde, selecao])

  const agora = useRef({ pxs, larg, total, edl, pedacos, blocos, palavras, pausas, emendas, projeto, fala, faixas, onde, porId, cortes, nav, selecao, dedo, ROT, ondaDe })
  agora.current = { pxs, larg, total, edl, pedacos, blocos, palavras, pausas, emendas, projeto, fala, faixas, onde, porId, cortes, nav, selecao, dedo, ROT, ondaDe }
  const janelaDe = useCallback((c: string): [number, number] | null => { const j = agora.current.onde.get(c); return j ? [j.a, j.b] : null }, [])

  const selecaoDe = (chave: string): Selecao | null => {
    const k = chave.indexOf(':'), tipo = chave.slice(0, k), id = chave.slice(k + 1)
    if (tipo !== 'cortado') return { tipo: tipo as 'item' | 'trecho' | 'musica' | 'desfoque', id }
    const m = agora.current.cortes.find((c) => c.chave === chave)
    if (!m) return null
    // várias no mesmo ponto: cada clique passa para a próxima
    const s = agora.current.selecao, i = m.cortes.findIndex((c) => s?.tipo === 'cortado' && s.id === idCortado(c))
    const c = m.cortes[(i + 1) % m.cortes.length]
    return { tipo: 'cortado', id: idCortado(c), video: c.video, inicio: c.inicio, fim: c.fim }
  }
  /** escolhe e mostra na prévia, se a agulha estava longe */
  const escolherPeca = (chave: string, mostrar = true) => {
    const m = agora.current.cortes.find((c) => c.chave === chave)
    if (m && m.cortes.length > 1) {
      const vao = m.cortes[m.cortes.length - 1].final - m.cortes[0].final
      if (vao * PXS_MAX > 90) {
        const z = Math.min(PXS_MAX, (agora.current.larg * 0.6) / vao)
        pos.current.mexeuZoom = true; pos.current.alvo = Math.max(0, m.cortes[0].final * z - agora.current.larg * 0.2)
        setVista({ pxs: z, bloco: Math.floor(pos.current.alvo / BLOCO) })
        return
      }
    }
    const s = selecaoDe(chave)
    if (!s) return
    escolher(s); setEntrada(chave)
    const j = agora.current.onde.get(chave)
    if (mostrar && j && s.tipo !== 'trecho' && !relogio.tocando && (relogio.t < j.a - 0.02 || relogio.t > j.b)) relogio.ir(Math.min(j.a + 0.05, j.b))
    if (mostrar && m && !relogio.tocando) relogio.ir(m.cortes[0].final)
  }

  // ---------------------------------------------------------------- mostrar o arrasto
  const mostrarGuia = (t: number | null, texto: string, x?: number, forte = false) => {
    const z = agora.current.pxs
    const e = etiqueta.current
    for (const g of [guia.current, guia2.current]) {
      if (!g) continue
      g.style.opacity = t === null ? '0' : '1'
      g.style.width = forte ? '3px' : '1px'
      // escondida volta para o começo: esquecida longe, ela alargaria a área que rola
      g.style.transform = t === null ? '' : `translate3d(${t * z}px,0,0)`
    }
    if (!e) return
    e.style.opacity = texto ? '1' : '0'
    if (!texto) e.style.transform = ''
    else { e.textContent = texto; e.style.transform = `translate3d(${(x ?? t ?? 0) * z}px,0,0) translateX(${(x ?? t ?? 0) * z - pos.current.x > agora.current.larg - 110 ? '-100%' : '0'})` }
  }
  const mostrarVeu = (a: number, b: number, tipo: 'tira' | 'poe' | '') => {
    const v = veu.current, z = agora.current.pxs
    if (!v) return
    v.dataset.tipo = tipo
    v.style.transform = `translate3d(${a * z}px,0,0)`; v.style.width = `${Math.max(0, (b - a) * z)}px`
  }
  /** onde as coisas grudam: palavras, bordas, agulha */
  const pontosDeGrudar = (menos: string) => {
    const { palavras: w, onde: o, total: d } = agora.current
    const v = [0, d, relogio.t]
    for (const [c, j] of o) if (c !== menos) v.push(j.a, j.b)
    const out = new Float64Array(v.length + w.ini.length * 2)
    out.set(v); out.set(w.ini, v.length); out.set(w.fim, v.length + w.ini.length)
    return out.sort()
  }
  const gesto = () => ({ area: rol.current!, rolado: () => pos.current.x, rolarPara, esquerda: ROT })
  const comecouArrasto = (cursor: string) => { pos.current.rolando++; relogio.pausar(); document.documentElement.style.cursor = cursor }
  const acabouArrasto = (comecou: boolean) => { if (comecou) pos.current.rolando--; mostrarGuia(null, ''); mostrarVeu(0, 0, '') }

  const mandarAlvo = (chave: string, z: Alvo, comecoMais = 0) => {
    const i = agora.current.porId.get(chave) as Item | MusicaProj | undefined
    if (!i) return
    if (chave.startsWith('desfoque:')) { mudarDesfoque(ed, i as unknown as Desfoque, z); return }
    const tempos = { video: z.video, inicio: z.inicio, fim: z.fim, ...(z.video_fim ? { video_fim: z.video_fim } : {}) }
    const som = chave.startsWith('musica:') || ('midia' in i && !!i.midia && i.midia !== 'imagem')
    // aparou o começo de um som ou clipe: o resto continua no mesmo lugar
    const comeco = som && comecoMais ? { comeco: Math.max(0, Math.round(((i.comeco ?? 0) + comecoMais) * 1000) / 1000) } : null
    const op: Op = chave.startsWith('musica:') ? { op: 'musica.mudar', id: i.id, ...tempos, ...comeco }
      : comeco ? { op: 'midia.mudar', id: i.id, ...tempos, ...comeco } : { op: 'item.mover', id: i.id, ...tempos, ...(z.trecho ? { trecho: z.trecho } : {}) }
    mandar([op])
  }

  const opDaNarracao = (id: string, t: number): Op => ({ op: 'item.mover', id, linha: Math.round(finalParaMontado(agora.current.edl, t) * 1000) / 1000 })
  const arrastarItem = (e: PointerEvent, el: HTMLElement, chave: string, alca: string | undefined) => {
    const { projeto: p, fala: f, edl: ed0, pedacos: ps, pxs: z, onde: o } = agora.current
    const i = agora.current.porId.get(chave) as Item | MusicaProj | undefined, j = o.get(chave)
    if (!i || !j) return
    // vale o vídeo todo: não há para onde arrastar. A narração anda no tempo, sem se prender a uma cena, como a música
    const musica = chave.startsWith('musica:'), narra = !musica && ehNarracao(i as Item), solta = musica || narra
    if (!solta && !temLugar(i as Item)) { arrastar(e, { ...gesto(), clicou: () => escolherPeca(chave), comecou: () => {}, mover: () => {}, soltar: () => {}, acabou: () => {} }); return }
    let base: ReturnType<typeof baseArrasto> | null = null, pontos: Float64Array, lim: [number, number], alvo: Alvo | null = null, comecou = false
    const { a, b } = j, larguraAntes = el.style.width, menor = musica ? 0.5 : narra ? MENOR_NARRACAO : MENOR_ITEM
    const durArquivo = narra ? agora.current.ondaDe(i.id)?.dur : undefined
    const limpar = () => { el.style.transform = ''; el.style.width = larguraAntes; el.style.zIndex = ''; el.style.removeProperty('--anda') }
    arrastar(e, {
      ...gesto(),
      clicou: () => escolherPeca(chave),
      comecou: () => {
        comecou = true
        comecouArrasto(alca ? 'ew-resize' : 'grabbing')
        escolherPeca(chave, false)
        base = solta ? baseMusica(ed0, a, b) : baseArrasto(p, f, ed0, ps, i as Item, a, b); pontos = pontosDeGrudar(chave); lim = (narra && limitesNarracao(ed0, i as Item, durArquivo)) || limitesAparar(base)
        el.style.zIndex = '9'
      },
      mover: (dx, pt) => {
        if (!base) return
        const tol = pt.alt ? 0 : GRUDA_PX / z, d = dx / z
        // `base` pode estar noutra escala (câmera lenta): q leva do mostrado para ela
        const q = (x: number) => base!.a + (x - a) * base!.k
        if (!alca) {
          const s = grudar(pontos, a + d, tol), t = grudar(pontos, b + d, tol)
          const peloFim = t.grudou && (!s.grudou || Math.abs(t.x - b - d) < Math.abs(s.x - a - d))
          const x = peloFim ? t.x - (b - a) : s.x
          alvo = moverPara(base, base.a + x - a)
          if (!alvo) return
          const na = a + alvo.a - base.a
          el.style.transform = `translate3d(${(na - a) * z}px,0,0)`
          const vale = Math.abs(na - x) < 0.01
          mostrarGuia(vale && peloFim ? t.x : vale && s.grudou ? s.x : null, mmssd(na), na)
        } else if (alca === 'fim') {
          const s = grudar(pontos, b + d, tol), nb = prender(q(s.x), base.a + menor, lim[1])
          alvo = apararPara(base, base.a, nb)
          const vis = a + (nb - base.a) / base.k
          el.style.width = `${Math.max((vis - a) * z, 8)}px`
          mostrarGuia(s.grudou && Math.abs(vis - s.x) < 0.01 ? vis : null, `${mmssd(vis)} · ${duracao(vis - a)}`, vis)
        } else {
          const s = grudar(pontos, a + d, tol), na = prender(q(s.x), lim[0], base.b - menor)
          alvo = apararPara(base, na, base.b)
          const vis = a + (na - base.a) / base.k
          el.style.transform = `translate3d(${(vis - a) * z}px,0,0)`; el.style.setProperty('--anda', `${(a - vis) * z}px`); el.style.width = `${Math.max((b - vis) * z, 8)}px`
          mostrarGuia(s.grudou && Math.abs(vis - s.x) < 0.01 ? vis : null, `${mmssd(vis)} · ${duracao(b - vis)}`, vis)
        }
      },
      soltar: () => {
        limpar()
        if (!alvo || !base) return
        if (narra) {
          if (Math.abs(alvo.a - a) < 0.01 && Math.abs(alvo.b - b) < 0.01) return
          const c = alca ? apararNarracao(ed0, i as Item, alca === 'ini' ? 'ini' : 'fim', alca === 'ini' ? alvo.a : alvo.b, durArquivo) : null
          if (!alca || c) mandar([c ? { op: 'midia.mudar', id: i.id, ...c } : opDaNarracao(i.id, alvo.a)])
          return
        }
        // a ponta que não foi mexida fica exatamente como estava
        const { video, inicio, fim } = i, video_fim = (i as MusicaProj).video_fim ?? video
        let z2: Alvo = alvo
        if (video !== undefined && inicio !== undefined && fim !== undefined) {        // (a música do vídeo todo não tem lugar guardado)
          if (alca === 'fim') z2 = { ...alvo, video, inicio }
          else if (alca === 'ini' && !base.parado) z2 = { ...alvo, fim, ...(musica ? { video_fim } : {}) }
          if (alca === 'fim' && !musica && z2.fim <= z2.inicio) return
          if (z2.video === video && (z2.video_fim ?? z2.video) === video_fim && Math.abs(z2.inicio - inicio) < 0.01 && Math.abs(z2.fim - fim) < 0.01) return
        } else if (Math.abs(alvo.a - a) < 0.01 && Math.abs(alvo.b - b) < 0.01) return
        mandarAlvo(chave, z2, alca === 'ini' ? alvo.a - base.a : 0)
      },
      acabou: () => { limpar(); acabouArrasto(comecou) },
    })
  }

  const arrastarPedaco = (e: PointerEvent, el: HTMLElement, chave: string, alca: string | undefined) => {
    const { projeto: p, edl: ed0, blocos: bs, pxs: z } = agora.current
    const k = bs.findIndex((b) => `trecho:${b.trecho}` === chave), bl = bs[k]
    if (!bl) return
    let comecou = false, pontos: Float64Array, ponta: ReturnType<typeof pontaDoPedaco> = null, lugar: number | null = null
    arrastar(e, {
      ...gesto(),
      clicou: () => { escolherPeca(chave); irNaLinha(e.clientX) },
      comecou: () => {
        if (!alca && bs.length < 2) return
        comecou = true
        comecouArrasto(alca ? 'ew-resize' : 'grabbing')
        escolherPeca(chave, false)
        pontos = pontosDeGrudar(chave)
        if (!alca) el.dataset.arrastando = ''
      },
      mover: (dx, pt) => {
        if (!comecou) return
        if (alca === 'ini' || alca === 'fim') {
          const borda = alca === 'ini' ? bl.a : bl.b
          const s = grudar(pontos, borda + dx / z, pt.alt ? 0 : GRUDA_PX / z)
          const x = alca === 'ini' ? Math.min(s.x, bl.b - 0.2) : Math.max(s.x, bl.a + 0.2)
          ponta = pontaDoPedaco(p, ed0, bl, alca, x)
          if (!ponta) return
          // `delta` > 0 = o pedaço cresce (o que tinha sido cortado volta)
          const t = ponta.delta > 0 ? borda + (alca === 'ini' ? -ponta.delta : ponta.delta) : x
          const n = Math.abs(t - borda)
          mostrarVeu(Math.min(t, borda), Math.max(t, borda), n < 0.02 ? '' : ponta.delta > 0 ? 'poe' : 'tira')
          mostrarGuia(t, n < 0.05 ? mmssd(t) : ponta.delta > 0 ? `volta ${duracao(ponta.delta)}` : `corta ${duracao(-ponta.delta)}`, t)
          return
        }
        el.style.transform = `translate3d(${dx}px,0,0)`
        const area = rol.current!.getBoundingClientRect(), t = (pt.x - area.left - ROT + pos.current.x) / z
        const n = bs.filter((b) => (b.a + b.b) / 2 < t).length
        lugar = n === k || n === k + 1 ? null : n
        const em = n < bs.length ? bs[n].a : bs[bs.length - 1].b
        if (lugar === null) mostrarGuia(null, 'Solte em outra emenda para mudar de lugar', Math.max(t, 0))
        else mostrarGuia(em, n === 0 ? 'Vai para o começo' : n === bs.length ? 'Vai para o fim' : `Vai para ${mmssd(em)}`, em, true)
      },
      soltar: () => {
        if (alca && ponta) {
          const t = p.trechos.find((x) => x.id === bl.trecho)
          if (!t || Math.abs(ponta.valor - (alca === 'ini' ? t.inicio : t.fim)) < 0.02) return
          mandar([{ op: 'trecho.aparar', trecho: bl.trecho, [alca === 'ini' ? 'inicio' : 'fim']: ponta.valor }])
          setAoVivo(ponta.delta > 0 ? `Voltou ${duracao(ponta.delta)} de vídeo` : `Cortei ${duracao(-ponta.delta)} da ponta`)
        } else if (lugar !== null) {
          mandar([{ op: 'trecho.mover', trecho: bl.trecho, antes_de: bs[lugar]?.trecho ?? null }])
          setAoVivo('Pedaço do vídeo mudou de lugar')
        }
      },
      acabou: () => { el.style.transform = ''; delete el.dataset.arrastando; acabouArrasto(comecou) },
    })
  }

  // ---------------------------------------------------------------- clicar e arrastar no vazio, na régua e na fala
  const tempoEm = (clientX: number) => prender((clientX - rol.current!.getBoundingClientRect().left - ROT + pos.current.x) / agora.current.pxs, 0, agora.current.total)
  const irNaLinha = (clientX: number) => relogio.ir(tempoEm(clientX))
  const correrAgulha = (e: PointerEvent, ja: boolean) => {
    if (ja) irNaLinha(e.clientX)
    let comecou = false
    arrastar(e, {
      ...gesto(),
      limiar: 3,
      comecou: () => { comecou = true; pos.current.rolando++; relogio.pausar() },
      mover: (_dx, p) => { const t = tempoEm(p.x); relogio.ir(t); mostrarGuia(null, mmssd(t), t) },
      soltar: () => {},
      acabou: () => { if (comecou) pos.current.rolando--; mostrarGuia(null, '') },
    })
  }
  /** clique na faixa da fala: pausa, emenda de palavra riscada, ou a palavra (leva a agulha) */
  const tocarFala = (clientX: number, raio: number): boolean => {
    const { pausas: ps, emendas: es, palavras: w, pxs: z } = agora.current
    const t = tempoEm(clientX), r = raio / z
    const em = es.filter((x) => Math.abs(x.t - t) <= r).sort((x, y) => Math.abs(x.t - t) - Math.abs(y.t - t))[0]
    if (em) {
      if (em.risco) escolher({ tipo: 'risco', id: em.risco })
      else if (em.pausa) escolher({ tipo: 'pausa', id: idPausa(em.pausa), video: em.pausa.video, inicio: em.pausa.inicio, fim: em.pausa.fim })
      relogio.ir(em.t)
      return true
    }
    const k = busca(w.ini, t + 1e-6) - 1
    if (k >= 0 && t <= w.fim[k]) { relogio.ir(w.ini[k]); escolher(null); return true }
    const p = ps.find((x) => t >= x.a && t <= x.b) ?? ps.find((x) => t >= x.a - r && t <= x.b + r)
    if (!p) return false
    escolher({ tipo: 'pausa', id: idPausa(p), video: p.video, inicio: p.inicio, fim: p.fim })
    setAoVivo(`Pausa de ${duracao(p.fim - p.inicio)}, ${NOME_JEITO[p.jeito]}`)
    if (relogio.t < p.a || relogio.t > p.b) relogio.ir(p.a)
    return true
  }
  const apertou = (r: React.PointerEvent) => {
    const e = r.nativeEvent, alvo = e.target as HTMLElement
    if (e.button !== 0 || alvo.closest('button') || alvo.closest('[data-rotulo]')) return
    const a = document.activeElement
    if (a instanceof HTMLElement && a !== document.body) a.blur()      // sai do campo do chat: as teclas passam a valer aqui
    // clique na barra de rolagem não é clique na linha
    const area = rol.current!, cx0 = area.getBoundingClientRect()
    if (e.clientY - cx0.top > area.clientHeight || e.clientX - cx0.left > area.clientWidth) return
    if (alvo.closest('[data-regua]')) return correrAgulha(e, true)
    const peca = alvo.closest<HTMLElement>('[data-chave]'), chave = peca?.dataset.chave
    const naFala = !!alvo.closest('[data-fala]')
    if (e.pointerType === 'touch' && (!peca || peca.getAttribute('aria-pressed') !== 'true')) {
      // dedo: arrastar rola a linha; só o que já está escolhido se mexe
      const { clientX: x, clientY: y } = e, id = e.pointerId
      const sai = () => { area.removeEventListener('pointerup', sobe); area.removeEventListener('pointercancel', sai) }
      const sobe = (ev: PointerEvent) => {
        if (ev.pointerId !== id) return
        sai()
        if (Math.abs(ev.clientX - x) > 9 || Math.abs(ev.clientY - y) > 9 || pinca.current) return
        if (chave) escolherPeca(chave)
        if (chave?.startsWith('trecho:')) irNaLinha(ev.clientX)
        if (!chave && !(naFala && tocarFala(ev.clientX, 14))) { escolher(null); irNaLinha(ev.clientX) }
      }
      area.addEventListener('pointerup', sobe); area.addEventListener('pointercancel', sai)
      return
    }
    if (peca && chave) {
      const alca = alvo.closest<HTMLElement>('[data-alca]')?.dataset.alca
      if (chave.startsWith('cortado:')) return escolherPeca(chave)
      return chave.startsWith('trecho:') ? arrastarPedaco(e, peca, chave, alca) : arrastarItem(e, peca, chave, alca)
    }
    if (naFala && tocarFala(e.clientX, 5)) return correrAgulha(e, false)
    escolher(null)
    correrAgulha(e, true)
  }

  // ---------------------------------------------------------------- roda, pinça e + −
  const pinca = useRef<{ d: number; pxs: number } | null>(null)
  useEffect(() => {
    const el = rol.current!
    let pedido = 0, fator = 1, x = 0
    const passar = () => { pedido = 0; const f = fator; fator = 1; zoomPara(agora.current.pxs * f, x) }
    const roda = (e: WheelEvent) => {
      const px = (e.deltaMode === 1 ? 32 : e.deltaMode === 2 ? 300 : 1), dy = e.deltaY * px
      if (e.ctrlKey || e.metaKey) {
        e.preventDefault()
        x = prender(e.clientX - el.getBoundingClientRect().left - agora.current.ROT, 0, agora.current.larg)
        fator *= Math.exp(-prender(dy, -120, 120) * (e.deltaMode === 0 && Math.abs(dy) < 40 ? 0.01 : 0.0035))
        if (!pedido) pedido = requestAnimationFrame(passar)
        return
      }
      pos.current.segue = false
      // em cima dos nomes, a roda desce as faixas; no resto, anda no tempo
      if (e.shiftKey || Math.abs(e.deltaX) > Math.abs(e.deltaY) || (e.target as HTMLElement).closest('[data-rotulo]')) return
      e.preventDefault()
      el.scrollLeft += dy
    }
    const dist = (t: TouchList) => Math.hypot(t[0].clientX - t[1].clientX, t[0].clientY - t[1].clientY)
    const dedos = (e: TouchEvent) => {
      if (e.touches.length !== 2) return
      e.preventDefault()
      cancelarArrasto()
      if (!pinca.current) pinca.current = { d: Math.max(dist(e.touches), 1), pxs: agora.current.pxs }
      x = prender((e.touches[0].clientX + e.touches[1].clientX) / 2 - el.getBoundingClientRect().left - agora.current.ROT, 0, agora.current.larg)
      fator = (pinca.current.pxs * dist(e.touches)) / pinca.current.d / agora.current.pxs
      if (!pedido) pedido = requestAnimationFrame(passar)
    }
    const tirou = (e: TouchEvent) => { if (e.touches.length === 0) setTimeout(() => { pinca.current = null }, 0); else if (e.touches.length === 1) pos.current.segue = false }
    const tecla = (e: KeyboardEvent) => {
      const a = e.target as HTMLElement
      if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey || !['+', '=', '-', '−', '_'].includes(e.key)) return
      if (a.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) || document.querySelector('[role="dialog"][aria-modal="true"]')) return
      e.preventDefault()
      zoomPara(agora.current.pxs * (e.key === '+' || e.key === '=' ? 1.6 : 1 / 1.6))
    }
    el.addEventListener('wheel', roda, { passive: false })
    el.addEventListener('touchstart', dedos, { passive: false }); el.addEventListener('touchmove', dedos, { passive: false })
    el.addEventListener('touchend', tirou); el.addEventListener('touchcancel', tirou)
    window.addEventListener('keydown', tecla)
    return () => {
      cancelAnimationFrame(pedido); cancelarArrasto()
      el.removeEventListener('wheel', roda); el.removeEventListener('touchstart', dedos); el.removeEventListener('touchmove', dedos)
      el.removeEventListener('touchend', tirou); el.removeEventListener('touchcancel', tirou); window.removeEventListener('keydown', tecla)
    }
  }, [zoomPara])

  // ---------------------------------------------------------------- teclado com uma peça em foco
  const tecla = (e: React.KeyboardEvent) => {
    const chave = (e.target as HTMLElement).dataset?.chave
    if (!chave || e.ctrlKey || e.metaKey || e.altKey) return
    const { nav: ls, onde: o, porId: ids } = agora.current
    const l = ls.findIndex((f) => f.some((x) => x.chave === chave)), n = l < 0 ? -1 : ls[l].findIndex((x) => x.chave === chave)
    if (n < 0) return
    const ir = (x?: { chave: string; a: number }) => {
      e.preventDefault()
      if (!x) return
      focar.current = x.chave
      const v = x.a * agora.current.pxs - pos.current.x
      if (v < 0 || v > agora.current.larg - 60) { rolarPara(Math.max(0, x.a * agora.current.pxs - agora.current.larg * 0.3)) }
      setEntrada(x.chave)
    }
    const perto = (f: { chave: string; a: number; b: number }[] | undefined) => f && [...f].sort((p, q) => Math.abs(p.a - ls[l][n].a) - Math.abs(q.a - ls[l][n].a))[0]
    const empurrar = (d: number) => {
      const i = ids.get(chave) as Item | MusicaProj | undefined, j = o.get(chave)
      const musica = chave.startsWith('musica:')
      const narra = !!i && !musica && ehNarracao(i as Item)
      if (!i || !j || (!musica && !narra && !temLugar(i as Item))) return
      e.preventDefault()
      const z = musica || narra ? baseMusica(agora.current.edl, j.a, j.b) : baseArrasto(agora.current.projeto, agora.current.fala, agora.current.edl, agora.current.pedacos, i as Item, j.a, j.b), alvo = moverPara(z, z.a + d)
      if (!alvo) return
      if (chave.startsWith('desfoque:')) { mudarDesfoque(ed, i as unknown as Desfoque, alvo, `setas-${i.id}`); return }
      mandar([narra ? opDaNarracao(i.id, alvo.a) : musica ? { op: 'musica.mudar', id: i.id, video: alvo.video, inicio: alvo.inicio, video_fim: alvo.video_fim, fim: alvo.fim } : { op: 'item.mover', id: i.id, video: alvo.video, inicio: alvo.inicio, fim: alvo.fim, ...(alvo.trecho ? { trecho: alvo.trecho } : {}) }], { grupo: `setas-${i.id}` })
      if (chaveDe(agora.current.selecao) !== chave) setAoVivo(`Movido para ${mmssd(alvo.a)}`)
    }
    switch (e.key) {
      case 'ArrowRight': return ir(ls[l][n + 1])
      case 'ArrowLeft': return ir(ls[l][n - 1])
      case 'Home': return ir(ls[l][0])
      case 'End': return ir(ls[l][ls[l].length - 1])
      case 'ArrowDown': return ir(perto(ls[l + 1]))
      case 'ArrowUp': return ir(perto(ls[l - 1]))
      case 'Enter': case ' ': e.preventDefault(); escolherPeca(chave); setAba('ajustar'); return
      case ',': return empurrar(-0.1)
      case '.': return empurrar(0.1)
      case '<': return empurrar(-1)
      case '>': return empurrar(1)
      case 'Delete': case 'Backspace': {
        if (chaveDe(agora.current.selecao) === chave) return      // o atalho geral apaga o escolhido
        e.preventDefault()
        const id = chave.slice(chave.indexOf(':') + 1), viz = ls[l][n + 1] ?? ls[l][n - 1]
        if (chave.startsWith('item:')) mandar([{ op: 'item.apagar', id }])
        else if (chave.startsWith('musica:')) mandar([{ op: 'musica.apagar', id }])
        else if (chave.startsWith('desfoque:')) mandar([{ op: 'desfoque.apagar', id }])
        else return escolherPeca(chave)
        setAoVivo('Apagado'); if (viz) { focar.current = viz.chave; setEntrada(viz.chave) }
      }
    }
  }

  // ---------------------------------------------------------------- página
  const aVista = (i: { chave: string; a: number; b: number }) => (i.b >= t0 && i.a <= t1) || i.chave === chaveSel || i.chave === tab
  const nomeVideo = (id: string) => projeto.videos.find((v) => v.id === id)
  const rotulo = (Icone: LucideIcon, nome: string, extra?: ReactNode) => (
    <div data-rotulo title={nome} className={cx('sticky left-0 z-20 flex shrink-0 flex-col items-start justify-center gap-1 border-r border-linha bg-painel text-[12px] font-medium text-texto2', dedo ? 'items-center' : 'px-2')} style={{ width: ROT }}>
      <span className="flex max-w-full items-center gap-1.5"><Icone className="h-3.5 w-3.5 shrink-0" aria-hidden /><span className={dedo ? 'sr-only' : 'truncate'}>{nome}</span></span>
      {extra}
    </div>
  )
  // o que não coube nas 3 filas: na coluna dos nomes, para não tapar o nome de ninguém
  const escondidas = (f: (typeof faixas)[number]) => {
    const l = f.sobras.flatMap((s) => s.chaves), k = chaveSel ? l.indexOf(chaveSel) : -1
    return l.length > 0 && (
      <Botao tam="sm" tabIndex={-1} title={`Mais ${plural(l.length, f.um, f.varios)} sem lugar aqui. Cada clique mostra um`} aria-label={`Mais ${plural(l.length, f.um, f.varios)}: mostrar um`}
        className="!h-6 !rounded-full !border-contorno !px-2 !text-[12px] max-[999px]:!h-11 max-[999px]:!min-w-9 max-[999px]:!px-0" onMouseDown={(e) => e.preventDefault()} onClick={() => escolherPeca(l[(k + 1) % l.length])}>+{l.length}{!dedo && (l.length > 1 ? ' escondidos' : ' escondido')}</Botao>
    )
  }
  // o aviso de cada parada do borrão, sem tapar o nome dele nem a peça ao lado: na ponta, depois dela se houver lugar, senão no
  // fim dela por dentro; no meio, só um risco se cair em cima do nome. `tapa`: px do fim da peça em que o nome não entra
  const L_MARCA = dedo ? 26 : H_ITEM
  const marcasDe = (i: NaLinha) => {
    const l: { x: Parada; x0: number; risca: boolean; fila: number }[] = [], dele = paradas.filter((x) => `desfoque:${x.d.id}` === i.chave).sort((x, y) => x.t - y.t)
    const a = i.a * pxs, b = i.b * pxs, sel = i.chave === chaveSel, estreita = b - a < (dedo ? 76 : 32), alca = dedo ? 24 : 9
    const depois = b + 2 + (sel && estreita ? alca : 0), dentro = Math.max(a, b - L_MARCA - 2 - (estreita || (dedo && !sel) ? 0 : alca)), fim = i.prox * pxs - depois > L_MARCA + 2 ? depois : dentro
    let tapa = 0
    for (const x of dele) {
      const p = x.t * pxs + 2, naPonta = b - x.t * pxs < 4 || dele.length === 1 && x.t * pxs - a < 170, risca = !naPonta && (p - a < 170 || p + L_MARCA > dentro - 2)
      const x0 = naPonta ? fim : risca ? Math.min(p - 2, fim - 4) - L_MARCA / 2 : p
      if (!risca && x0 < b && !tapa) tapa = Math.round(b - x0)
      l.push({ x, x0, risca, fila: i.fila })
    }
    return { l, tapa }
  }
  const cortadoEscolhido = selecao?.tipo === 'cortado' ? cortes.find((c) => c.cortes.some((x) => idCortado(x) === selecao.id)) : null
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <BarraLinha dica={!dedo && !faixas.length && !dicaEmbaixo ? DICA_BARRA : ''} janelaDe={janelaDe} zoom={(f) => zoomPara(pxs * f)} verTudo={verTudo} pertoDoFim={{ menos: pxs <= pxsDeTudo(larg, total) + 1e-6, mais: pxs >= PXS_MAX - 0.01 }} />
      {naoVeio && (
        <div role="alert" data-nao-baixou onClickCapture={(e) => { if (performance.now() - avisoEm.current < 400) { e.stopPropagation(); e.preventDefault() } }} className="flex shrink-0 flex-wrap items-center gap-x-2 gap-y-1.5 border-b border-erro/30 bg-erro/[0.08] px-3 py-1.5">
          <CloudOff className="h-4 w-4 shrink-0 text-erro" aria-hidden />
          <p className="min-w-[180px] flex-1 text-[13px] leading-[18px] text-texto [overflow-wrap:anywhere]">{fraseNaoBaixou(nomeItem(naoVeio))}</p>
          <span className="flex gap-1.5"><BotoesNaoBaixou item={naoVeio} /></span>
        </div>
      )}
      <div className="relative flex min-h-0 flex-1 flex-col">
      <div ref={rol} data-rolagem data-linha onScroll={aoRolar} onPointerDown={apertou} onKeyDown={tecla}
        onMouseDown={(e) => { if (!(e.target as HTMLElement).closest('button')) e.preventDefault() }}
        className="relative min-h-0 flex-1 select-none overflow-auto overscroll-contain bg-tl-fundo" style={{ touchAction: 'pan-x pan-y', scrollPaddingTop: H_REGUA + H_VIDEO + 6 }}>
        <div className="relative flex min-h-full flex-col" style={{ width: ROT + largTotal }}>
          <div className="sticky top-0 z-30 flex shrink-0 border-b border-linha bg-painel" style={{ height: H_REGUA }}>
            <div data-rotulo className="sticky left-0 z-10 shrink-0 border-r border-linha bg-painel" style={{ width: ROT }}>
              {!dedo && fora !== 0 && (
                <button type="button" data-fora tabIndex={-1} title={fora > 0 ? 'Mostra as faixas que não couberam embaixo' : 'Volta para as faixas de cima'} className="flex h-full w-full items-center justify-between bg-primario-fundo px-2 text-[12px] font-medium leading-none text-texto hover:bg-painel3"
                  onMouseDown={(e) => e.preventDefault()} onClick={() => { const el = rol.current!; el.scrollTop = fora > 0 ? el.scrollHeight : 0 }}>
                  {fora > 0 ? `Mais ${plural(fora, 'faixa', 'faixas')}` : 'Faixas de cima'}{fora > 0 ? <ChevronDown className="h-3.5 w-3.5" aria-hidden /> : <ChevronUp className="h-3.5 w-3.5" aria-hidden />}
                </button>
              )}
            </div>
            <div data-regua className="relative cursor-ew-resize touch-none" style={{ width: largTotal }}>
              <canvas ref={cRegua} aria-hidden className="absolute top-0" style={{ left: x0 }} />
              <div ref={cabeca} aria-hidden className="absolute bottom-0 left-0 w-0">
                <span className="absolute bottom-0 -left-[6px] h-3.5 w-[13px] rounded-[3px] bg-texto [clip-path:polygon(0_0,100%_0,100%_55%,50%_100%,0_55%)]" />
              </div>
              <div ref={etiqueta} aria-hidden data-etiqueta className="num pointer-events-none absolute left-1 top-px whitespace-nowrap rounded bg-primario-borda px-1.5 text-[12px] font-semibold leading-[19px] text-fundo opacity-0" />
            </div>
          </div>

          <div role="group" aria-label={`Vídeo, ${plural(blocos.length, 'pedaço', 'pedaços')}`} className="sticky z-[22] flex shrink-0 border-b border-linha/60 bg-tl-fundo" style={{ height: H_VIDEO + 6, top: H_REGUA }}>
            {rotulo(Video, 'Vídeo')}
            <div className="relative my-[3px]" style={{ width: largTotal }}>
              <canvas ref={cVideo} aria-hidden className="pointer-events-none absolute top-0" style={{ left: x0 }} />
              {blocos.filter((b) => aVista({ ...b, chave: `trecho:${b.trecho}` })).map((b) => {
                const v = nomeVideo(b.video), chave = `trecho:${b.trecho}`, a = b.a * pxs, z = b.b * pxs
                const tapa = (x: number) => (soTesoura ? cortes.find((c) => c.x <= x + 1 && c.x + c.w >= x - 1) : undefined), ci = tapa(a), cf = tapa(z)
                return <PecaVideo key={chave} chave={chave} nome={v?.nome ?? 'Vídeo'} aria={`Vídeo ${v?.nome ?? ''}, de ${mmssd(b.a)} a ${mmssd(b.b)}`} x={b.a * pxs} w={(b.b - b.a) * pxs} h={H_VIDEO}
                  escolhido={chave === chaveSel} tab={chave === tab} sumiu={!!v?.sumiu} dedo={dedo} rot={ROT} tapaIni={ci ? Math.round(ci.x + ci.w - a + 2) : 0} tapaFim={cf ? Math.round(z - cf.x + 2) : 0} />
              })}
              <BotaoIcone icone={Plus} rotulo="Mais vídeos no fim" className="!absolute top-0 border border-dashed border-contorno !rounded-md bg-painel text-texto" style={{ left: total * pxs + 6, width: dedo ? 44 : 36, height: H_VIDEO }}
                onMouseDown={(e) => e.preventDefault()} onClick={() => pedirMaisVideos('fim')} />
              {/* esta faixa fica presa no alto e cobre a linha branca de baixo: tem a dela */}
              <div aria-hidden className="pointer-events-none absolute -inset-y-[3px] left-0 z-10">
                <div ref={guia2} className="absolute inset-y-0 left-0 w-px bg-primario-borda opacity-0" />
                <div ref={agulha2} className="absolute inset-y-0 left-0">{LINHA_BRANCA}</div>
              </div>
              <div ref={veu} aria-hidden className="pointer-events-none absolute inset-y-0 left-0 z-[7] w-0 data-[tipo=poe]:border data-[tipo=poe]:border-dashed data-[tipo=poe]:border-primario-borda data-[tipo=poe]:bg-primario-borda/25 data-[tipo=tira]:bg-fundo/80" />
              {cortes.filter((c) => c.x / pxs <= t1 && (c.x + c.w) / pxs >= t0).map((c) => (
                <PecaCorte key={c.chave} chave={c.chave} x={c.x} w={c.w} y={H_VIDEO - H_CORTE - 3} h={H_CORTE} curta={c.curta} n={c.cortes.length} segundos={c.cortes.reduce((s, x) => s + x.fim - x.inicio, 0)}
                  escolhido={c === cortadoEscolhido} tab={c.chave === tab} />
              ))}
              {cortadoEscolhido && selecao?.tipo === 'cortado' && (
                <Botao tam="sm" icone={Undo2} className="!absolute z-[8] !h-7 shadow-flutua max-[999px]:!h-11" style={{ top: Math.max(0, H_VIDEO - (dedo ? 50 : 31)), left: cortadoEscolhido.x * 1 + cortadoEscolhido.w + 130 > largTotal ? cortadoEscolhido.x - 134 : cortadoEscolhido.x + cortadoEscolhido.w + 4 }}
                  onClick={() => { mandar([{ op: 'trecho.devolver', video: selecao.video, inicio: selecao.inicio, fim: selecao.fim }]); setAoVivo(`Voltou ${duracao(selecao.fim - selecao.inicio)} de vídeo`); escolher(null) }}>
                  Devolver{cortadoEscolhido.curta ? ` ${duracao(selecao.fim - selecao.inicio)}` : ''}
                </Botao>
              )}
            </div>
          </div>

          <div role="group" aria-label={`Fala, ${plural(palavras.txt.length, 'palavra', 'palavras')}. O texto está na aba Fala`} className="flex shrink-0 border-b border-linha/60" style={{ height: H_FALA }}>
            {rotulo(Captions, 'Fala')}
            <div data-fala className="relative" style={{ width: largTotal }}>
              <canvas ref={cFala} aria-hidden className="absolute top-0" style={{ left: x0 }} />
            </div>
          </div>

          {faixas.map((f) => (
            <div key={f.id} role="group" aria-label={`${f.nome}, ${plural(f.itens.length, f.um, f.varios)}`} className="flex shrink-0 border-b border-linha/60" style={{ height: f.filas * (H_ITEM + VAO) + VAO + 1 }}>
              {rotulo(f.icone, f.nome, escondidas(f))}
              <div className="relative" style={{ width: largTotal }}>
                {f.itens.map((i) => {
                  if (!aVista(i) || (i.fila < 0 && i.chave !== chaveSel && i.chave !== tab)) return null
                  const d = porId.get(i.chave) as Item | MusicaProj, mus = f.id === 'musica', it = d as Item, borrao = i.chave.startsWith('desfoque:'), picos = f.id === 'narracao' ? ondaDe(it.id)?.picos : null
                  const dele = borrao ? paradas.filter((x) => x.d.id === it.id) : []
                  const nome = mus ? (d as MusicaProj).nome : borrao ? nomeDesfoque(d as unknown as Desfoque) : nomeItem(it), alvo = !borrao ? undefined : (d as unknown as Desfoque).estado === 'seguindo' ? 'seguindo' : dele.some((x) => x.motivo !== 'saiu') ? 'perdeu' : dele.length ? 'saiu' : undefined, esp = alvo === 'seguindo' || (!mus && it.estado === 'esperando'), falhou = !mus && !borrao && it.estado === 'erro'
                  // de longe a peça é fina: o nome vai ao lado, se houver lugar
                  const lado = dele.length ? 0 : (i.prox - i.b) * pxs      // ao lado do borrão que parou mora a marca
                  const tipo = mus ? 'Música' : borrao ? 'Borrão' : ehNarracao(it) ? 'Narração' : it.tipo === 'midia' ? (it.midia === 'som' ? 'Som' : 'Meme') : NOME_TIPO[it.tipo], coisa = alvo && aCoisa((d as unknown as Desfoque).motivo)
                  return <Peca key={i.chave} chave={i.chave} faixa={f.id} icone={mus ? 'musica' : borrao ? 'desfoque' : iconeDe(it)} nome={nome} curto={borrao ? nome.split(' ').pop() : undefined} x={i.a * pxs} w={Math.max((i.b - i.a) * pxs, dedo ? 14 : 8)} y={VAO + (i.fila < 0 ? MAX_FILAS - 1 : i.fila) * (H_ITEM + VAO)} h={H_ITEM}
                    tapa={borrao ? marcasDe(i).tapa : 0}
                    lado={Math.round(prender(lado, 0, 160) / 10) * 10}
                    aria={`${nome.startsWith(tipo) ? nome : `${tipo} ${nome}`}, de ${mmssd(i.a)} a ${mmssd(i.b)}${borrao || d.ligado ? '' : ', desligado'}${alvo === 'seguindo' ? `, seguindo ${coisa}` : alvo === 'perdeu' ? `, perdeu ${coisa}` : alvo === 'saiu' ? ', saiu da imagem' : esp ? ', esperando o arquivo' : falhou ? ', não baixou' : ''}`}
                    dica={alvo === 'seguindo' ? `${nome}: seguindo ${coisa}` : alvo === 'perdeu' ? `${nome}: perdi ${coisa}. Marque de novo` : alvo === 'saiu' ? `${nome}: saiu da imagem. Se voltar, marque de novo` : undefined}
                    escolhido={i.chave === chaveSel} tab={i.chave === tab} desligado={!borrao && !d.ligado} esperando={esp} falhou={falhou} dedo={dedo} rot={ROT}
                    onda={picos ? { picos, comeco: it.comeco ?? 0, de: x0, ate: x0 + largCanvas, pxs, cor } : undefined} />
                })}
                {f.id === 'efeito' && f.itens.flatMap((i) => (i.fila < 0 ? [] : marcasDe(i).l)).map(({ x, x0: onde, risca, fila }) => (x.t < t0 || x.t > t1 ? null
                  : <button key={x.chave} type="button" data-parada={x.motivo} title={fraseDa(x)} aria-label={`${nomeDesfoque(x.d)}, em ${mmssd(x.t)}. ${fraseDa(x)}`}
                    onMouseDown={(e) => e.preventDefault()} onClick={() => { relogio.pausar(); escolher({ tipo: 'desfoque', id: x.d.id }); ed.irPara(x.d.video, x.s); if (dedo) ed.abrirLinha(false) }}
                    className={cx('absolute z-[7] flex justify-center', risca ? 'group/risca items-end' : "items-center rounded-md border border-atencao bg-painel text-atencao before:absolute before:-inset-x-1 before:-inset-y-px before:content-[''] hover:bg-painel3")}
                    style={{ left: onde, width: L_MARCA, top: VAO + fila * (H_ITEM + VAO), height: H_ITEM }}>
                    {risca ? <span aria-hidden className={cx('w-[5px] rounded-t-sm bg-atencao group-hover/risca:h-full', dedo ? 'h-2.5' : 'h-[5px]')} /> : <TriangleAlert className="h-3.5 w-3.5" aria-hidden />}</button>
                ))}
              </div>
            </div>
          ))}
          <div className="flex min-h-0 flex-1">
            <div data-rotulo className="sticky left-0 z-20 shrink-0 border-r border-linha bg-painel" style={{ width: ROT }} />
            {dicaEmbaixo && <p className="sticky self-start px-3 py-2.5 text-[13px] text-texto3" style={{ left: ROT, maxWidth: larg }}>{DICA_VAZIA}</p>}
          </div>
          <div aria-hidden className="pointer-events-none absolute inset-y-0 z-10" style={{ left: ROT }}>
            <div ref={guia} className="absolute inset-y-0 left-0 w-px bg-primario-borda opacity-0" />
            <div ref={agulha} data-agulha className="absolute inset-y-0 left-0">{LINHA_BRANCA}</div>
          </div>
        </div>
      </div>
      {mais && <div data-mais aria-hidden className="pointer-events-none absolute inset-x-0 z-[31] bg-gradient-to-t from-tl-fundo to-transparent" style={{ height: baixa ? 16 : 28, bottom: (rol.current?.offsetHeight ?? 0) - (rol.current?.clientHeight ?? 0) }} />}
      </div>
      <span className="sr-only" role="status" aria-live="polite">{aoVivo}</span>
    </div>
  )
}

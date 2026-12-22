// A barrinha das palavras escolhidas: riscar, corrigir, cortar e o resto em "Mais". No celular fica presa embaixo.
import { useCallback, useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore } from 'react'
import type { RefObject } from 'react'
import { createPortal } from 'react-dom'
import { CaptionsOff, Captions, Eraser, MoreHorizontal, Pencil, Scissors, TextSelect, Type, Undo2, Volume2, VolumeX, ZoomIn } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Botao, BotaoIcone, Segmentado, useConfirmar } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { DUR_PADRAO } from '../../../lib/destaq/ops.ts'
import { useEditor } from '../editor'
import { BotaoNome } from '../linha/BotaoNome'
import { duracao } from '../nomes'
import { porEEscolher, semFoco } from './comum'
import { limpar } from './fala'
import type { Escolha, ModeloFala } from './fala'
import { Flutuante } from './Flutuante'

const GRANDE = 20

export function useAcoesFala(escolha: Escolha, modelo: ModeloFala) {
  const ed = useEditor()
  const confirmar = useConfirmar()
  const ref = useRef({ ed, modelo })
  ref.current = { ed, modelo }
  const pegar = useCallback(() => {
    const s = escolha.ler(), ps = ref.current.modelo.palavras
    if (s.a < 0) return null
    const [a, b] = [Math.min(s.a, s.b), Math.max(s.a, s.b)]
    const ws = ps.slice(a, b + 1).filter((w) => !w.cortada)
    // narração gravada: o texto é só para ler
    if (!ws.length || ref.current.modelo.narracoes.some((i) => i.id === ws[0].video)) return null
    const fr = ref.current.modelo.linhas.flatMap((l) => (l.tipo === 'frase' && l.de <= b && l.ate >= a ? [l] : []))
    return { a, b, ws, video: ws[0].video, inicio: ws[0].ini, fim: ws[ws.length - 1].fim, texto: ws.map((w) => w.dito).join(' '), frases: fr, frase: { inicio: fr[0]?.inicio ?? ws[0].ini, fim: fr[fr.length - 1]?.fim ?? ws[ws.length - 1].fim } }
  }, [escolha])
  const soltar = useCallback(() => escolha.por({ a: -1, b: -1, arrastando: false }), [escolha])
  const perguntar = (oque: string, s: number) => (s > GRANDE ? confirmar({ titulo: `Tirar ${duracao(s)} do vídeo?`, texto: 'O som, a imagem e a legenda daqui saem do vídeo. Dá para desfazer.', confirmar: oque }) : Promise.resolve(true))
  return {
    pegar, soltar,
    riscar: async () => {
      const x = pegar()
      if (!x) return
      if (x.ws.every((w) => w.risco)) { ref.current.ed.mandar([...new Set(x.ws.map((w) => w.risco!))].map((id) => ({ op: 'fala.devolver' as const, id }))); soltar(); return }
      if (!(await perguntar('Tirar palavras', x.fim - x.inicio))) return
      ref.current.ed.mandar([{ op: 'fala.riscar', video: x.video, inicio: x.inicio, fim: x.fim, texto: x.texto }])
      soltar()
    },
    cortar: async () => {
      const x = pegar()
      if (!x || !(await perguntar('Tirar frase', x.frase.fim - x.frase.inicio))) return
      ref.current.ed.mandar([{ op: 'trecho.cortar', video: x.video, ...x.frase }])
      soltar()
    },
    esconder: () => { const x = pegar(); if (x) ref.current.ed.mandar([{ op: 'legenda.esconder', video: x.video, inicio: x.inicio, fim: x.fim, ligado: !x.ws.every((w) => w.escondida) }]); soltar() },
    som: () => { const x = pegar(); if (x) ref.current.ed.mandar([{ op: 'volume.definir', video: x.video, inicio: x.inicio, fim: x.fim, ganho_db: x.ws.every((w) => w.muda) ? 0 : -60 }]); soltar() },
    texto: () => { const x = pegar(); if (!x) return; soltar(); porEEscolher(ref.current.ed, { op: 'texto.inserir', video: x.video, inicio: x.inicio, fim: Math.max(x.fim, x.inicio + DUR_PADRAO.texto), texto: x.ws.map((w) => w.texto).filter(Boolean).join(' ') }) },
    zoom: () => { const x = pegar(); if (!x) return; soltar(); porEEscolher(ref.current.ed, { op: 'efeito.inserir', tipo: 'zoom', video: x.video, inicio: x.inicio, fim: Math.max(x.fim, x.inicio + DUR_PADRAO.zoom), intensidade: 'media' }) },
    frase: () => { const x = pegar(); if (x?.frases.length) escolha.por({ a: x.frases[0].de, b: x.frases[x.frases.length - 1].ate, foco: x.frases[0].de }) },
    /** quantas vezes isto é dito no projeto todo */
    vezes: () => {
      const x = pegar()
      if (!x) return 0
      const q = x.ws.map((w) => limpar(w.dito)), m = ref.current.modelo, ps = m.palavras.filter((w) => !m.narracoes.some((i) => i.id === w.video))
      return ps.reduce((n, _w, i) => n + (q.every((t, j) => ps[i + j] && limpar(ps[i + j].dito) === t) ? 1 : 0), 0)
    },
  }
}
type Acoes = ReturnType<typeof useAcoesFala>

export function BarraFala({ escolha, modelo, caixa, acoes, celular }: { escolha: Escolha; modelo: ModeloFala; caixa: RefObject<HTMLDivElement>; acoes: Acoes; celular: boolean }) {
  const e = useSyncExternalStore(escolha.assinar, escolha.ler)
  const viva = e.a >= 0 && !e.arrastando && !!modelo.palavras[Math.max(e.a, e.b)]
  const x = viva ? acoes.pegar() : null
  return x ? <Barra key={`${x.video}:${x.a}:${x.b}`} x={x} caixa={caixa} acoes={acoes} celular={celular} modelo={modelo} /> : null
}

function Barra({ x, caixa, acoes, celular, modelo }: { x: NonNullable<ReturnType<Acoes['pegar']>>; caixa: RefObject<HTMLDivElement>; acoes: Acoes; celular: boolean; modelo: ModeloFala }) {
  const [corrigindo, setCorrigindo] = useState(false)
  const [mais, setMais] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  const botaoMais = useRef<HTMLSpanElement>(null)
  const [lugar, setLugar] = useState<React.CSSProperties>({ visibility: 'hidden' })
  // acompanha as palavras quando a lista rola; some quando elas saem da vista
  useLayoutEffect(() => {
    if (celular) { setLugar({}); return }
    const c = caixa.current
    const medir = () => {
      const p = (k: number) => c?.querySelector(`[data-k="${k}"]`)?.getClientRects()
      const a = p(x.a), b = p(x.b), q = c?.getBoundingClientRect(), eu = ref.current
      if (!q || !eu) return
      const r0 = a?.[0], r1 = b?.[b.length - 1] ?? r0
      if (!r0 || !r1 || r1.bottom < q.top || r0.top > q.bottom) { setLugar({ visibility: 'hidden' }); return }
      const h = eu.offsetHeight, w = eu.offsetWidth
      const emCima = r0.top - h - 6 > q.top - 40
      const top = emCima ? r0.top - h - 6 : Math.min(r1.bottom + 6, window.innerHeight - h - 8)
      setLugar({ top, left: Math.min(Math.max(8, r0.left - 12), window.innerWidth - w - 8) })
    }
    medir()
    c?.addEventListener('scroll', medir, { passive: true })
    window.addEventListener('resize', medir)
    return () => { c?.removeEventListener('scroll', medir); window.removeEventListener('resize', medir) }
  }, [caixa, celular, x.a, x.b, corrigindo, modelo])

  const riscadas = x.ws.every((w) => w.risco)
  const itens: { icone: LucideIcon; nome: string; fazer: () => void }[] = [
    { icone: Type, nome: 'Pôr texto aqui', fazer: acoes.texto },
    { icone: ZoomIn, nome: 'Zoom aqui', fazer: acoes.zoom },
    x.ws.every((w) => w.escondida) ? { icone: Captions, nome: 'Mostrar a legenda daqui', fazer: acoes.esconder } : { icone: CaptionsOff, nome: 'Esconder a legenda daqui', fazer: acoes.esconder },
    x.ws.every((w) => w.muda) ? { icone: Volume2, nome: 'Devolver o som', fazer: acoes.som } : { icone: VolumeX, nome: 'Tirar o som', fazer: acoes.som },
    { icone: TextSelect, nome: 'Escolher a frase toda', fazer: acoes.frase },
  ]
  const acao = (icone: LucideIcon, nome: string, dica: string, f: () => void) => (celular
    ? <BotaoNome icone={icone} nome={nome} title={dica} className="flex-1 whitespace-nowrap" {...semFoco} onClick={f} />
    : <Botao tam="sm" icone={icone} title={dica} {...semFoco} onClick={f}>{nome}</Botao>)
  const quadro = (
    <div ref={ref} role="toolbar" aria-label={`${x.ws.length === 1 ? 'Palavra escolhida' : `${x.ws.length} palavras escolhidas`}: ${x.texto.slice(0, 60)}`} style={lugar}
      onKeyDown={(e) => { if (e.key === 'Escape' && !corrigindo) { e.stopPropagation(); acoes.soltar() } }}
      className={cx('dc-toque border-linha2 bg-painel2', celular ? 'shrink-0 border-t px-2 py-1.5' : 'fixed z-30 rounded-xl border p-1 shadow-flutua', corrigindo && !celular && 'w-[300px] p-2.5')}>
      {corrigindo && !celular ? <Corrigir x={x} acoes={acoes} fechar={() => setCorrigindo(false)} /> : (
        <div className="flex items-center gap-1">
          {acao(riscadas ? Undo2 : Eraser, riscadas ? 'Voltar' : x.ws.length > 1 ? 'Tirar palavras' : 'Tirar palavra', riscadas ? 'Volta para o vídeo' : 'Risca: sai do som, da imagem e da legenda (Delete)', () => void acoes.riscar())}
          {acao(Pencil, 'Corrigir', 'Muda só a legenda', () => setCorrigindo(true))}
          {acao(Scissors, x.frases.length > 1 ? 'Tirar frases' : 'Tirar frase', 'A frase inteira sai do vídeo', () => void acoes.cortar())}
          <span ref={botaoMais} className="flex">{celular ? <BotaoNome icone={MoreHorizontal} nome="Mais" aria-haspopup="menu" aria-expanded={mais} {...semFoco} onClick={() => setMais(!mais)} />
            : <BotaoIcone icone={MoreHorizontal} rotulo="Mais" className="dc-quadrado border border-linha" aria-haspopup="menu" aria-expanded={mais} {...semFoco} onClick={() => setMais(!mais)} />}</span>
        </div>
      )}
      {corrigindo && celular && <Flutuante ancora={ref} fechar={() => setCorrigindo(false)} rotulo="Corrigir a legenda" folha><div className="p-3"><Corrigir x={x} acoes={acoes} fechar={() => setCorrigindo(false)} /></div></Flutuante>}
      {mais && (
        <Flutuante ancora={botaoMais} fechar={() => setMais(false)} rotulo="Mais para estas palavras" folha={celular} largura={250}>
          <div role="menu" aria-label="Mais para estas palavras" className="flex flex-col gap-1 p-1.5">
            {itens.map((i) => <Botao key={i.nome} role="menuitem" data-seta variante="fantasma" icone={i.icone} className="w-full !justify-start !border-transparent" onClick={() => { setMais(false); i.fazer() }}>{i.nome}</Botao>)}
          </div>
        </Flutuante>
      )}
    </div>
  )
  return celular ? quadro : createPortal(quadro, document.body)
}

/** Troca o que a legenda escreve. Sair sem apertar nada também guarda; Esc desiste. */
function Corrigir({ x, acoes, fechar }: { x: NonNullable<ReturnType<Acoes['pegar']>>; acoes: Acoes; fechar: () => void }) {
  const antes = x.ws.map((w) => w.texto).filter(Boolean).join(' ')
  const [texto, setTexto] = useState(antes)
  const [onde, setOnde] = useState<'aqui' | 'todas'>('aqui')
  const [vezes] = useState(acoes.vezes)
  const feito = useRef(false)
  const guardar = useRef(() => {})
  const { controle } = useEditor()
  guardar.current = () => {
    if (feito.current) return
    feito.current = true
    const para = texto.trim()
    if (!para || para === antes) return
    const de = x.texto.replace(/[.,!?;:]+$/, '')
    controle.mandar([onde === 'todas' ? { op: 'legenda.trocar', de, para, todas: true } : { op: 'legenda.trocar', video: x.video, inicio: x.inicio, fim: x.fim, de, para }])
  }
  const montado = useRef(0)
  useEffect(() => {
    const vez = ++montado.current
    // o StrictMode desmonta e monta de novo: só guarda se não voltou
    return () => { queueMicrotask(() => { if (montado.current === vez) guardar.current() }) }
  }, [])
  const campo = useRef<HTMLInputElement>(null)
  useEffect(() => { campo.current?.focus({ preventScroll: true }); campo.current?.select() }, [])
  return (
    <form onSubmit={(e) => { e.preventDefault(); guardar.current(); acoes.soltar() }} className="space-y-2">
      <label className="block text-[13px] text-texto2">A legenda escreve
        <input ref={campo} value={texto} maxLength={120} onChange={(e) => setTexto(e.target.value)} className="campo mt-1 h-9 py-0 text-texto"
          onKeyDown={(e) => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); feito.current = true; fechar() } }} />
      </label>
      {vezes > 1 && <Segmentado tam="sm" className="w-full" valor={onde} mudar={setOnde} opcoes={[{ valor: 'aqui', rotulo: 'Só aqui' }, { valor: 'todas', rotulo: `Em todo o vídeo (${vezes})` }]} />}
      <div className="flex justify-end gap-2">
        <Botao tam="sm" variante="fantasma" onClick={() => { feito.current = true; fechar() }}>Cancelar</Botao>
        <Botao tam="sm" variante="primario" type="submit">Guardar</Botao>
      </div>
    </form>
  )
}

// O alto da Fala: busca e a regra das pausas do vídeo todo.
import { useEffect, useMemo, useRef, useState } from 'react'
import { ChevronDown, ChevronUp, Pause, Search, X } from 'lucide-react'
import type { JeitoPausa } from '../../../api/tiposDestaq'
import { Botao, BotaoIcone, Segmentado, useConfirmar } from '../../../components/ui'
import { useEditor } from '../editor'
import { duracao, plural } from '../nomes'
import { semFoco } from './comum'
import { buscarNaFala, contaPausas } from './fala'
import type { Escolha, ModeloFala } from './fala'
import { JEITOS, Ouvindo } from './FalaLista'
import { Flutuante } from './Flutuante'

const ACHAR = 'destaq:achar-na-fala'
/** Quem abre a aba Fala já com uma palavra na busca (o chat). O atraso é o tempo de a aba aparecer. */
export const acharNaFala = (texto: string) => { setTimeout(() => window.dispatchEvent(new CustomEvent(ACHAR, { detail: texto })), 60) }

export function FalaTopo({ modelo, escolha, ouvindo, mostrar, espiar }: { modelo: ModeloFala; escolha: Escolha; ouvindo: { n: number; de: number; feito: number } | null; mostrar: (k: number) => void; /** só rola a lista: o vídeo fica onde está */ espiar: (k: number) => void }) {
  const celular = useEditor().largura === 'celular'
  const [busca, setBusca] = useState('')
  const achados = useMemo(() => buscarNaFala(modelo, busca), [modelo, busca])
  const [n, setN] = useState(0)
  useEffect(() => { escolha.porAchados(achados); setN(0) }, [achados, escolha])
  useEffect(() => () => escolha.porAchados([]), [escolha])
  // parou de escrever: a primeira achada aparece. Só quando a busca muda (riscar com a busca aberta não puxa a lista)
  const primeira = useRef(-1), espera = useRef(0)
  primeira.current = achados[0]?.[0] ?? -1
  const vai = useRef(espiar)
  vai.current = espiar
  useEffect(() => {
    if (!busca.trim()) return
    espera.current = window.setTimeout(() => vai.current(primeira.current), 300)
    return () => clearTimeout(espera.current)
  }, [busca])
  useEffect(() => {
    const achar = (e: Event) => setBusca(String((e as CustomEvent).detail ?? ''))
    window.addEventListener(ACHAR, achar)
    return () => window.removeEventListener(ACHAR, achar)
  }, [])
  const ir = (d: number) => {
    if (!achados.length) return
    clearTimeout(espera.current)
    // o primeiro Enter fica no primeiro; os outros andam
    const atual = escolha.ler(), noAtual = achados[n] && Math.min(atual.a, atual.b) === achados[n][0]
    const k = noAtual ? (n + d + achados.length) % achados.length : n
    setN(k)
    escolha.por({ a: achados[k][0], b: achados[k][1], foco: achados[k][0] })
    mostrar(achados[k][0])
  }
  return (
    <div className="shrink-0 border-b border-linha">
      <div className="flex items-center gap-1 px-3 pb-2 pt-2.5">
        <div className="relative min-w-0 flex-1">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-texto3" aria-hidden />
          <input type="text" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Achar na fala" aria-label="Achar na fala"
            onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); ir(e.shiftKey ? -1 : 1) } if (e.key === 'Escape') { e.stopPropagation(); if (busca) setBusca(''); else e.currentTarget.blur() } }}
            className="campo h-8 py-0 pl-8 pr-2 text-[13px]" />
        </div>
        {celular && !busca.trim() && <PausasEmBotao />}
        {busca.trim() && (
          <>
            <span className="num min-w-[42px] text-center text-[12px] text-texto2" role="status">{achados.length ? `${n + 1} de ${achados.length}` : 'nada'}</span>
            <BotaoIcone icone={ChevronUp} rotulo="Anterior" className="border border-linha/70" disabled={!achados.length} {...semFoco} onClick={() => ir(-1)} />
            <BotaoIcone icone={ChevronDown} rotulo="Próxima" className="border border-linha/70" disabled={!achados.length} {...semFoco} onClick={() => ir(1)} />
            <BotaoIcone icone={X} rotulo="Limpar a busca" className="border border-linha/70" {...semFoco} onClick={() => setBusca('')} />
          </>
        )}
      </div>
      {!celular && <Pausas />}
      {ouvindo && <Ouvindo {...ouvindo} />}
    </div>
  )
}

/** No celular a regra das pausas fica atrás de um botão: a lista precisa da altura. */
function PausasEmBotao() {
  const { projeto, edl } = useEditor()
  const [aberto, setAberto] = useState(false)
  const ref = useRef<HTMLSpanElement>(null)
  if (!contaPausas(projeto, edl).n) return null
  return (
    <span ref={ref} className="shrink-0">
      <Botao tam="sm" icone={Pause} aria-haspopup="dialog" aria-expanded={aberto} onClick={() => setAberto(true)}>Pausas: {{ manter: 'deixar', acelerar: 'acelerar', cortar: 'cortar' }[projeto.pausas.jeito]}</Botao>
      {aberto && <Flutuante ancora={ref} fechar={() => setAberto(false)} rotulo="Pausas do vídeo todo" folha><div className="py-3"><Pausas /></div></Flutuante>}
    </span>
  )
}

function Pausas() {
  const { projeto, edl, mandar } = useEditor()
  const confirmar = useConfirmar()
  const c = useMemo(() => contaPausas(projeto, edl), [projeto, edl])
  if (!c.n) return null
  const j = projeto.pausas.jeito
  const mudar = async (v: JeitoPausa) => {
    if (v === 'cortar' && c.soma > 20 && !(await confirmar({ titulo: `Cortar ${plural(c.n, 'pausa', 'pausas')}?`, texto: `O vídeo fica ${duracao(c.soma)} mais curto. Dá para desfazer.`, confirmar: 'Cortar as pausas' }))) return
    mandar([{ op: 'pausas.definir', jeito: v, ...(v === 'acelerar' ? { velocidade: projeto.pausas.velocidade || 3 } : {}) }])
  }
  const conta = j === 'manter' ? `${plural(c.n, 'pausa', 'pausas')}, ${duracao(c.soma)} sem fala` : `${plural(c.n, 'pausa', 'pausas')}, economiza ${duracao(c.ganho)}`
  return (
    <div className="px-3 pb-2.5" role="group" aria-label="Pausas do vídeo todo">
      <div className="mb-1 flex flex-wrap items-baseline justify-between gap-x-2 text-[12px] leading-[18px]">
        <span className="text-[13px] font-medium text-texto">Pausas</span>
        <span className="num text-texto2" role="status">{conta}{c.proprias > 0 && ` (${c.proprias} com ajuste próprio)`}</span>
      </div>
      <Segmentado tam="sm" className="w-full" opcoes={JEITOS.map((x) => (x.valor === 'acelerar' && j === 'acelerar' ? { ...x, rotulo: `Acelerar ${String(projeto.pausas.velocidade).replace('.', ',')}x` } : x))} valor={j} mudar={(v) => { if (v !== j || c.proprias) void mudar(v) }} />
    </div>
  )
}

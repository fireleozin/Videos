// Nada escolhido: o jeito da legenda do vídeo todo, com uma amostra que muda na hora, e o formato do vídeo.
import { useEffect, useRef, useState } from 'react'
import { ChevronDown, RectangleHorizontal, RectangleVertical, RotateCcw } from 'lucide-react'
import { api } from '../../../api/client'
import type { AparenciaLegenda } from '../../../api/types'
import type { ChaveRegra, Formato, Projeto } from '../../../api/tiposDestaq'
import { AmostraLegenda } from '../../../components/LegendaPrevia'
import { Botao, Interruptor, Segmentado, useConfirmar } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { LEGENDAS_PADRAO, nomeLegenda } from '../../../lib/estilos'
import { setasRadio } from '../../../lib/teclado'
import { useEditor } from '../editor'
import { Cores, DeslizanteOp, Linha, Secao, semFoco, useGrupo, useLegendaDoCanal } from './comum'

interface Dinheiro { cor: string; prefixo: boolean }
const VERDE = '#3EE58A'
function lerRegras(p: Projeto, l: AparenciaLegenda) {
  const r = <T,>(c: ChaveRegra, padrao: T): T => (p.regras.find((x) => x.chave === c)?.valor as T) ?? padrao
  return {
    ligada: r('legenda.ligada', true), tamanho: r('legenda.tamanho', l.tamanho_pct), altura: r('legenda.altura', l.pos_y_pct), cor: r('legenda.cor', l.cor), destaque: r('legenda.cor_destaque', l.cor_destaque),
    estilo: r('legenda.estilo', l.estilo || 'padrao'), caixa: r('legenda.caixa_alta', true), fundo: r('legenda.fundo', false), vez: r('legenda.palavras_por_vez', l.max_palavras || 3),
    dinheiro: { cor: VERDE, prefixo: false, ...r<Partial<Dinheiro> | null>('legenda.dinheiro', null) }, hora: r<'algarismo' | 'extenso'>('legenda.hora', 'algarismo'), numeros: r<'algarismo' | 'extenso'>('legenda.numeros', 'algarismo'),
  }
}
type Regras = ReturnType<typeof lerRegras>

const FONTE: Record<string, string> = { explosao: 'Bangers', uma_palavra: 'Anton', empilhado: 'Anton', editorial: 'Instrument Serif', conversa: 'Poppins', minimalista: 'TikTok Sans' }
/** A legenda de mentira passa de bloco em bloco, como no vídeo. */
function Amostra({ r }: { r: Regras }) {
  const palavras: { t: string; grana?: boolean }[] = [
    { t: 'hoje' }, { t: 'fiz' }, { t: r.dinheiro.prefixo ? 'R$ 300' : '300 reais', grana: true }, { t: 'até' }, { t: 'às' }, { t: r.hora === 'extenso' ? 'onze e meia' : '11:30' }, { t: 'em' }, { t: r.numeros === 'extenso' ? 'sete' : '7' }, { t: 'viagens' },
  ]
  const porVez = r.estilo === 'uma_palavra' ? 1 : r.vez
  const blocos: (typeof palavras)[] = []
  palavras.forEach((w, k) => { if (k % porVez === 0) blocos.push([w]); else blocos[blocos.length - 1].push(w) })
  const [n, setN] = useState(0)
  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const t = setInterval(() => setN((x) => x + 1), 1100)
    return () => clearInterval(t)
  }, [])
  // sem movimento, mostra o bloco do dinheiro, que é onde mais se mexe
  const passo = n ? n % blocos.length : blocos.findIndex((b) => b.some((w) => w.grana))
  return (
    <div className="flex h-[76px] items-center justify-center overflow-hidden rounded-[10px] border border-linha bg-[linear-gradient(160deg,#3a3f46,#14161a_75%)] px-3 text-center" role="img" aria-label="Amostra da legenda">
      {r.ligada ? (
        <span className={cx('max-w-full rounded-md px-2 py-0.5 leading-[1.1] [text-wrap:balance]', r.caixa && 'uppercase')}
          style={{ color: r.cor, fontFamily: `"${FONTE[r.estilo] ?? 'Montserrat'}", "Inter Variable", sans-serif`, fontWeight: 800, fontFeatureSettings: 'normal', fontSize: Math.min(34, 21 * (r.tamanho / 100)), background: r.fundo ? 'rgba(0,0,0,.62)' : undefined, WebkitTextStroke: r.fundo ? undefined : '3px #000', paintOrder: 'stroke fill' }}>
          {blocos[passo].map((w, k) => <span key={k} style={{ color: w.grana ? r.dinheiro.cor : k === 0 && r.estilo !== 'branca' ? r.destaque : undefined }}>{k ? ' ' : ''}{w.t}</span>)}
        </span>
      ) : <span className="text-[13px] text-white/75">Vídeo sem legenda</span>}
    </div>
  )
}

export function RegrasLegenda() {
  const { projeto, mandar } = useEditor()
  const canal = useLegendaDoCanal(projeto.canal)
  const r = lerRegras(projeto, canal)
  const grupo = useGrupo('legenda')
  const por = (chave: ChaveRegra, valor: unknown) => mandar([{ op: 'regra.definir', chave, valor }], { grupo: `${grupo()}-${chave}` })
  const mudadas = projeto.regras.filter((x) => String(x.chave).startsWith('legenda.'))
  return (
    <div className="dc-toque min-h-0 flex-1 overflow-y-auto">
      <div className="sticky top-0 z-10 border-b border-linha bg-painel px-3 pb-3 pt-1.5">
        <Interruptor compacto ligado={r.ligada} mudar={(v) => por('legenda.ligada', v)} rotulo={<span className="font-semibold">Legenda do vídeo todo</span>} />
        <div className="mt-1.5"><Amostra r={r} /></div>
      </div>
      {!r.ligada ? <Secao><p className="text-[13px] leading-5 text-texto2">O vídeo sai sem legenda. Os textos que você pôs continuam.</p></Secao> : (
        <>
          <Secao>
            <DeslizanteOp rotulo="Tamanho" valor={r.tamanho} min={40} max={200} passo={5} mudar={(v) => por('legenda.tamanho', v)} />
            <DeslizanteOp rotulo="Altura na tela" valor={100 - r.altura} min={8} max={92} mostrar={(v) => (v < 25 ? 'embaixo' : v < 42 ? 'baixa' : v < 60 ? 'no meio' : 'no alto')} mudar={(v) => por('legenda.altura', 100 - v)} />
            <Linha rotulo="Palavras por vez">
              <Segmentado tam="sm" className="w-full" valor={String(r.vez)} mudar={(v) => por('legenda.palavras_por_vez', Number(v))} opcoes={[1, 2, 3, 4, 5, 6].map((n) => ({ valor: String(n), rotulo: n }))} />
            </Linha>
            <EscolhaEstilo r={r} base={canal} mudar={(v) => por('legenda.estilo', v)} />
          </Secao>
          <Secao>
            <Cores rotulo="Cor da letra" valor={r.cor} doCanal={canal.cor_destaque} mudar={(c) => c && por('legenda.cor', c)} />
            <Cores rotulo="Cor da palavra falada" valor={r.destaque} doCanal={canal.cor_destaque} mudar={(c) => c && por('legenda.cor_destaque', c)} />
            <Interruptor compacto ligado={r.caixa} mudar={(v) => por('legenda.caixa_alta', v)} rotulo="Tudo em maiúsculas" />
            <Interruptor compacto ligado={r.fundo} mudar={(v) => por('legenda.fundo', v)} rotulo="Fundo escuro atrás" />
          </Secao>
          <Secao titulo="Dinheiro, hora e números">
            <Interruptor compacto ligado={r.dinheiro.prefixo} mudar={(v) => por('legenda.dinheiro', { ...r.dinheiro, prefixo: v })} rotulo="Escrever com R$" descricao="“trezentos reais” sai R$ 300" />
            <Cores rotulo="Cor do dinheiro" valor={r.dinheiro.cor} doCanal={canal.cor_destaque} mudar={(c) => c && por('legenda.dinheiro', { ...r.dinheiro, cor: c })} />
            <Linha rotulo="Hora"><Segmentado tam="sm" className="w-full" valor={r.hora} mudar={(v) => por('legenda.hora', v)} opcoes={[{ valor: 'algarismo', rotulo: '11:30' }, { valor: 'extenso', rotulo: 'onze e meia' }]} /></Linha>
            <Linha rotulo="Outros números"><Segmentado tam="sm" className="w-full" valor={r.numeros} mudar={(v) => por('legenda.numeros', v)} opcoes={[{ valor: 'algarismo', rotulo: '7' }, { valor: 'extenso', rotulo: 'sete' }]} /></Linha>
          </Secao>
        </>
      )}
      {mudadas.length > 0 && <Secao><Botao tam="sm" variante="fantasma" icone={RotateCcw} className="w-full" {...semFoco} onClick={() => mandar(mudadas.map((x) => ({ op: 'regra.apagar', chave: x.chave })))}>Voltar a legenda ao padrão</Botao></Secao>}
      <FormatoVideo />
    </div>
  )
}

function EscolhaEstilo({ r, base, mudar }: { r: Regras; base: AparenciaLegenda; mudar: (v: string) => void }) {
  const { projeto } = useEditor()
  const [aberto, setAberto] = useState(false)
  const caixa = useRef<HTMLDivElement>(null)
  const [lista, setLista] = useState(LEGENDAS_PADRAO)
  useEffect(() => {
    if (!aberto) return
    caixa.current?.scrollIntoView({ block: 'start' })
    let vivo = true
    api.opcoesAparencia().then((o) => { if (vivo && o.estilos_legenda?.length) setLista(o.estilos_legenda) }).catch(() => { /* fica a lista curta */ })
    return () => { vivo = false }
  }, [aberto])
  const l = { ...base, cor: r.cor, cor_destaque: r.destaque }
  if (projeto.formato === 'horizontal') return null
  return (
    <div ref={caixa} className="scroll-mt-[140px]"><Linha rotulo="Estilo">
      <Botao className="w-full !justify-between" aria-expanded={aberto} onClick={() => setAberto(!aberto)}><span>{nomeLegenda(r.estilo).nome}</span><ChevronDown className={cx('h-4 w-4 text-texto2 transition-transform', aberto && 'rotate-180')} aria-hidden /></Botao>
      {aberto && (
        <div role="radiogroup" aria-label="Estilo da legenda" className="mt-2 grid grid-cols-2 gap-1.5">
          {lista.map((id) => (
            <button key={id} type="button" role="radio" aria-checked={id === r.estilo} tabIndex={id === r.estilo ? 0 : -1} title={nomeLegenda(id).texto} onClick={() => mudar(id)} onKeyDown={(e) => setasRadio(e, lista, id, mudar)}
              className={cx('rounded-[10px] border p-1 text-left transition-colors', id === r.estilo ? 'border-primario-borda bg-primario-fundo shadow-[0_0_0_1px_rgb(var(--primario-borda))]' : 'border-linha bg-painel2 hover:border-linha2')}>
              <AmostraLegenda estilo={id} l={l} altura={44} />
              <span className="block truncate px-1 pt-1 text-[12px] leading-4 text-texto">{nomeLegenda(id).nome}</span>
            </button>
          ))}
        </div>
      )}
    </Linha></div>
  )
}

function FormatoVideo() {
  const { projeto, mandar } = useEditor()
  const confirmar = useConfirmar()
  const mudar = async (f: Formato) => {
    if (f === projeto.formato) return
    const nome = f === 'vertical' ? 'em pé' : 'deitado'
    if (await confirmar({ titulo: `Mudar o vídeo para ${nome}?`, texto: 'O app prepara a prévia de novo, e isso leva alguns minutos. Os cortes, os textos e os efeitos continuam. Confira a posição dos textos depois.', confirmar: `Mudar para ${nome}` })) mandar([{ op: 'formato.definir', formato: f }])
  }
  return (
    <Secao titulo="Formato do vídeo">
      <Segmentado className="w-full" valor={projeto.formato} mudar={(f) => void mudar(f)} opcoes={[{ valor: 'vertical', rotulo: 'Em pé', icone: RectangleVertical }, { valor: 'horizontal', rotulo: 'Deitado', icone: RectangleHorizontal }]} />
      <p className="text-[12px] leading-[18px] text-texto3">{projeto.formato === 'vertical' ? 'Para TikTok, Reels e Shorts.' : 'Para o YouTube.'}</p>
    </Secao>
  )
}

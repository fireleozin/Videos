// A barra em cima da linha do tempo: colocar, dividir, apagar, copiar e o zoom.
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { CopyPlus, Maximize2, Music2, SquareSplitHorizontal, Trash2, Undo2, ZoomIn, ZoomOut } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { Op } from '../../../api/tiposDestaq'
import { useToast } from '../../../components/Toast'
import { Botao, BotaoIcone } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { finalMaisPerto, paraOrigem } from '../../../lib/destaq/edl.ts'
import type { Edl } from '../../../lib/destaq/edl.ts'
import { opsDeApagar, useEditor } from '../editor'
import type { Editor } from '../editor'
import { Colocar } from '../Colocar'
import { duracao, ehNarracao, mmssd } from '../nomes'
import { useBaixando } from '../paineis/chegando'
import { BASTA, comEspaco } from '../paineis/comum'
import { BotaoNome } from './BotaoNome'
import { musicaDe } from './tempo'

/** Copia o que está escolhido: no ponto da agulha se ela já saiu de cima dele, senão logo depois. */
export function opsDeCopiar(ed: Pick<Editor, 'projeto' | 'selecao' | 'relogio'>, edl: Edl, janelaDe: (chave: string) => [number, number] | null): Op[] {
  const { selecao: s, projeto: p, relogio } = ed
  if (!s) return []
  if (s.tipo === 'trecho') {
    const k = p.trechos.findIndex((t) => t.id === s.id)
    return k < 0 ? [] : [{ op: 'trecho.copiar', trecho: s.id, antes_de: p.trechos[k + 1]?.id ?? null }]
  }
  if (s.tipo !== 'item' && s.tipo !== 'musica') return []
  const j = janelaDe(`${s.tipo}:${s.id}`), total = edl.total_final
  const t = !j ? relogio.t : relogio.t >= j[0] - 0.05 && relogio.t <= j[1] + 0.05 ? j[1] + 0.05 : relogio.t
  if (s.tipo === 'item') {
    const o = paraOrigem(edl, Math.min(t, total))
    return o ? [comEspaco({ edl, projeto: p }, { op: 'item.copiar', id: s.id, video: o.video, inicio: Math.round(o.s * 1000) / 1000 }).op] : []
  }
  // a cópia não toca junto com a original: vai no espaço antes ou depois dela. Sem espaço, não copia
  const m = p.musicas.find((x) => x.id === s.id)
  if (!m || !j || m.inteiro) return []
  const dur = j[1] - j[0], antes = t < j[0]
  const a = antes || total - t >= Math.min(dur, BASTA) ? t : Math.max(j[1], total - dur), b = Math.min(a + dur, antes ? j[0] : total), onde = b - a >= 1 ? musicaDe(edl, a, b) : null
  return onde ? [{ op: 'musica.inserir', faixa: m.faixa, nome: m.nome, ...onde, comeco: m.comeco, volume: m.volume, ajuste: m.ajuste }] : []
}

export function BarraLinha({ janelaDe, zoom, verTudo, pertoDoFim, dica }: {
  /** linha vazia e baixa: o que aparece aqui, no espaço livre da barra */
  dica: string
  janelaDe: (chave: string) => [number, number] | null; zoom: (fator: number) => void; verTudo: () => void; pertoDoFim: { menos: boolean; mais: boolean }
}) {
  const ed = useEditor()
  const toast = useToast()
  const { selecao: s, largura, mandar, escolher, projeto, edl, relogio } = ed
  const celular = largura === 'celular', vindo = useBaixando(ed.id)
  const semFoco = (e: React.MouseEvent) => e.preventDefault()
  const devolver = s?.tipo === 'cortado' || s?.tipo === 'risco'
  const dividir = () => { const o = paraOrigem(edl, relogio.t); if (o) mandar([{ op: 'trecho.dividir', trecho: o.trecho, em: o.s }]) }
  const apagar = () => { const ops = opsDeApagar(s, projeto); if (ops.length) { mandar(ops); escolher(null) } }
  const copiar = () => {
    const [op] = opsDeCopiar(ed, edl, janelaDe)
    if (!op) { if (s?.tipo === 'musica') toast.info('Não há espaço para a cópia sem tocar junto com a outra. Pare o vídeo onde a música não toca e copie de novo.'); return }
    mandar([op])
    // a cópia pode ter caído longe da vista: diz onde
    if (s?.tipo !== 'trecho') toast.ok(`A cópia entrou em ${mmssd(finalMaisPerto(edl, op.video as string, op.inicio as number))}.`)
  }
  const item = s?.tipo === 'item' ? projeto.itens.find((i) => i.id === s.id) : null, musica = s?.tipo === 'musica' ? projeto.musicas.find((m) => m.id === s.id) : null
  const inteiro = !!(item ?? musica)?.inteiro
  const podeCopiar = !inteiro && ((!!item && !ehNarracao(item)) || !!musica || s?.tipo === 'trecho')
  const podeApagar = !!s && s.tipo !== 'pausa'
  const nomeCopiar = s?.tipo === 'trecho' ? 'Copiar pedaço' : 'Copiar item'
  const acao = (icone: LucideIcon, nome: string, dica: string, f: () => void, desligado = false) => (celular
    ? <BotaoNome icone={icone} nome={nome} title={dica} disabled={desligado} onMouseDown={semFoco} onClick={f} />
    : <Botao tam="sm" variante="fantasma" icone={icone} title={dica} disabled={desligado} onMouseDown={semFoco} onClick={f}>{nome}</Botao>)
  const lupa = celular ? '!h-11 !w-11 border border-linha' : 'border border-linha'
  return (
    <div role="toolbar" aria-label="Linha do tempo" data-rolagem className={`flex shrink-0 items-center border-b border-linha bg-painel ${celular ? 'dc-toque gap-[3px] overflow-x-auto px-1 py-1' : 'h-10 gap-1.5 px-2'}`}>
      <Colocar barra />
      {acao(SquareSplitHorizontal, 'Dividir', 'Divide o vídeo onde ele está parado (S)', dividir)}
      {/* no celular não cabe tudo em 360 px: com algo escolhido, apagar e copiar; sem nada, o zoom */}
      {celular && !s ? null : devolver
        ? <Botao tam="sm" className={celular ? '!h-11' : undefined} icone={Undo2} onMouseDown={semFoco} onClick={apagar}>{s.tipo === 'cortado' ? `Devolver ${duracao(s.fim - s.inicio)}` : 'Devolver a palavra'}</Botao>
        : acao(Trash2, s?.tipo !== 'trecho' ? 'Apagar' : celular ? 'Tirar' : 'Tirar pedaço', s?.tipo === 'trecho' ? 'Este pedaço sai do vídeo (Delete)' : podeApagar ? 'Apaga o que está escolhido (Delete)' : 'Escolha algo na linha do tempo para apagar', apagar, !podeApagar)}
      {!devolver && !(celular && !s) && acao(CopyPlus, 'Copiar', podeCopiar ? `${nomeCopiar} escolhido` : inteiro ? `Já ${musica || item?.midia === 'som' ? 'toca' : 'aparece'} no vídeo todo` : 'Escolha algo na linha do tempo para copiar', copiar, !podeCopiar)}
      <div className={cx('flex-1', !(celular && vindo) && 'min-w-0')}>{vindo ? (
        <button type="button" data-baixando title={vindo.frase} aria-label={`${vindo.frase}. Ver em Música`} onMouseDown={semFoco} onClick={() => window.dispatchEvent(new CustomEvent('destaq:colocar', { detail: 'musica' }))}
          className={cx('flex max-w-full items-center gap-1 rounded-lg px-2 text-[12px] leading-4 text-texto2 hover:bg-painel2 hover:text-texto', celular ? 'h-11' : 'h-7')}>
          <Music2 className="h-3.5 w-3.5 shrink-0 text-tl-musica" aria-hidden />{!celular && <span className="truncate">Baixando {vindo.nome}</span>}<span className="num shrink-0">{vindo.porcento}%</span>
        </button>
      ) : dica && <Dica texto={dica} />}</div>
      {(!celular || !s) && <div className={`flex items-center ${celular ? 'gap-[3px]' : 'ml-1.5 gap-1'}`}>
        <BotaoIcone icone={ZoomOut} rotulo="Afastar (tecla −)" className={lupa} disabled={pertoDoFim.menos} onMouseDown={semFoco} onClick={() => zoom(1 / 1.6)} />
        <BotaoIcone icone={ZoomIn} rotulo="Aproximar (tecla +)" className={lupa} disabled={pertoDoFim.mais} onMouseDown={semFoco} onClick={() => zoom(1.6)} />
        {celular ? <BotaoIcone icone={Maximize2} rotulo="Ver tudo" className={lupa} onMouseDown={semFoco} onClick={verTudo} />
          : <Botao tam="sm" variante="fantasma" title="Mostra o vídeo inteiro na linha do tempo" onMouseDown={semFoco} onClick={verTudo}>Ver tudo</Botao>}
      </div>}
    </div>
  )
}
/** O texto de ajuda no espaço que sobra: inteiro, em até duas linhas, ou nenhum. Nunca com reticências. */
function Dica({ texto }: { texto: string }) {
  const p = useRef<HTMLParagraphElement>(null)
  const [cabe, setCabe] = useState(true)
  const olhar = () => { const e = p.current; if (e) setCabe(e.scrollHeight <= 28 + 1 && e.scrollWidth <= e.clientWidth + 1) }
  useLayoutEffect(olhar)
  useEffect(() => { const o = new ResizeObserver(olhar); o.observe(p.current!.parentElement!); return () => o.disconnect() }, [])
  return <div className="h-7 overflow-hidden"><p ref={p} data-dica className={cx('flex min-h-7 items-center pl-2 text-[12px] leading-[14px] text-texto3', !cabe && 'invisible')}><span className="min-w-0 [text-wrap:balance]">{texto}</span></p></div>
}

// A barra em cima da linha do tempo: colocar, dividir, apagar, copiar e o zoom.
import { CopyPlus, Maximize2, SquareSplitHorizontal, Trash2, Undo2, ZoomIn, ZoomOut } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { Op } from '../../../api/tiposDestaq'
import { Botao, BotaoIcone } from '../../../components/ui'
import { paraOrigem } from '../../../lib/destaq/edl.ts'
import type { Edl } from '../../../lib/destaq/edl.ts'
import { opsDeApagar, useEditor } from '../editor'
import type { Editor } from '../editor'
import { Colocar } from '../Colocar'
import { duracao, ehNarracao } from '../nomes'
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
  const j = janelaDe(`${s.tipo}:${s.id}`)
  const t = !j ? relogio.t : relogio.t >= j[0] - 0.05 && relogio.t <= j[1] + 0.05 ? j[1] + 0.05 : relogio.t
  const o = paraOrigem(edl, Math.min(t, Math.max(0, edl.total_final - 0.5)))
  if (!o) return []
  if (s.tipo === 'item') return [{ op: 'item.copiar', id: s.id, video: o.video, inicio: Math.round(o.s * 1000) / 1000 }]
  const m = p.musicas.find((x) => x.id === s.id), a = Math.min(t, Math.max(0, edl.total_final - 1)), onde = musicaDe(edl, a, j ? Math.min(edl.total_final, a + j[1] - j[0]) : edl.total_final)
  return m && onde ? [{ op: 'musica.inserir', faixa: m.faixa, nome: m.nome, ...onde, comeco: m.comeco, volume: m.volume, ajuste: m.ajuste }] : []
}

export function BarraLinha({ janelaDe, zoom, verTudo, pertoDoFim }: {
  janelaDe: (chave: string) => [number, number] | null; zoom: (fator: number) => void; verTudo: () => void; pertoDoFim: { menos: boolean; mais: boolean }
}) {
  const ed = useEditor()
  const { selecao: s, largura, mandar, escolher, projeto, edl, relogio } = ed
  const celular = largura === 'celular'
  const semFoco = (e: React.MouseEvent) => e.preventDefault()
  const devolver = s?.tipo === 'cortado' || s?.tipo === 'risco'
  const dividir = () => { const o = paraOrigem(edl, relogio.t); if (o) mandar([{ op: 'trecho.dividir', trecho: o.trecho, em: o.s }]) }
  const apagar = () => { const ops = opsDeApagar(s, projeto); if (ops.length) { mandar(ops); escolher(null) } }
  const copiar = () => mandar(opsDeCopiar(ed, edl, janelaDe))
  const narracao = s?.tipo === 'item' && projeto.itens.some((i) => i.id === s.id && ehNarracao(i))
  const podeCopiar = (s?.tipo === 'item' && !narracao) || s?.tipo === 'musica' || s?.tipo === 'trecho'
  const podeApagar = !!s && s.tipo !== 'pausa'
  const nomeCopiar = s?.tipo === 'trecho' ? 'Copiar pedaço' : 'Copiar item'
  const acao = (icone: LucideIcon, nome: string, dica: string, f: () => void, desligado = false) => (celular
    ? <BotaoIcone icone={icone} rotulo={nome} className="!h-11 !w-11 border border-linha" disabled={desligado} onMouseDown={semFoco} onClick={f} />
    : <Botao tam="sm" variante="fantasma" icone={icone} title={dica} disabled={desligado} onMouseDown={semFoco} onClick={f}>{nome}</Botao>)
  const lupa = celular ? '!h-11 !w-11 border border-linha' : 'border border-linha'
  return (
    <div role="toolbar" aria-label="Linha do tempo" data-rolagem className={`flex shrink-0 items-center border-b border-linha bg-painel ${celular ? 'dc-toque gap-[3px] overflow-x-auto px-1 py-1' : 'h-10 gap-1.5 px-2'}`}>
      <Colocar />
      {acao(SquareSplitHorizontal, 'Dividir', 'Divide o vídeo onde ele está parado (S)', dividir)}
      {/* no celular não cabe tudo em 360 px: com algo escolhido, apagar e copiar; sem nada, o zoom */}
      {celular && !s ? null : devolver
        ? <Botao tam="sm" className={celular ? '!h-11' : undefined} icone={Undo2} onMouseDown={semFoco} onClick={apagar}>{s.tipo === 'cortado' ? `Devolver ${duracao(s.fim - s.inicio)}` : 'Devolver a palavra'}</Botao>
        : acao(Trash2, 'Apagar', podeApagar ? 'Apaga o que está escolhido (Delete)' : 'Escolha algo na linha do tempo para apagar', apagar, !podeApagar)}
      {!devolver && !(celular && !s) && acao(CopyPlus, celular ? nomeCopiar : 'Copiar', podeCopiar ? `${nomeCopiar} escolhido` : 'Escolha algo na linha do tempo para copiar', copiar, !podeCopiar)}
      <div className="min-w-0 flex-1" />
      {(!celular || !s) && <div className={`flex items-center ${celular ? 'gap-[3px]' : 'ml-1.5 gap-1'}`}>
        <BotaoIcone icone={ZoomOut} rotulo="Afastar (tecla −)" className={lupa} disabled={pertoDoFim.menos} onMouseDown={semFoco} onClick={() => zoom(1 / 1.6)} />
        <BotaoIcone icone={ZoomIn} rotulo="Aproximar (tecla +)" className={lupa} disabled={pertoDoFim.mais} onMouseDown={semFoco} onClick={() => zoom(1.6)} />
        {celular ? <BotaoIcone icone={Maximize2} rotulo="Ver tudo" className={lupa} onMouseDown={semFoco} onClick={verTudo} />
          : <Botao tam="sm" variante="fantasma" title="Mostra o vídeo inteiro na linha do tempo" onMouseDown={semFoco} onClick={verTudo}>Ver tudo</Botao>}
      </div>}
    </div>
  )
}

// Marcar de novo o alvo de um borrão que anda: leva até o ponto e abre a caixa. É o mesmo borrão que muda, e não outro.
import type { Desfoque } from '../../../api/tiposDestaq'
import type { Editor } from '../editor'
import { areaNaTela } from './CamadaDesfoque'
import type { PedidoDeArea } from './MarcarArea'

/** Perdeu o alvo: vai até onde ele sumiu. Se não perdeu: fica onde o vídeo está ou, fora do borrão, vai para onde ele foi marcado. */
export function marcarDeNovo(ed: Pick<Editor, 'relogio' | 'abrirLinha' | 'irPara' | 'agulha' | 'foco' | 'setFoco' | 'projeto'>, d: Desfoque) {
  const o = ed.agulha(), aqui = d.estado !== 'perdeu' && o?.video === d.video && o.s >= d.inicio && o.s < d.fim
  const s = d.estado === 'perdeu' ? d.fim : aqui ? o.s : d.s ?? d.inicio
  if (ed.foco) ed.setFoco(false)
  ed.relogio.pausar()
  ed.abrirLinha(false)
  if (!aqui) ed.irPara(d.video, s)
  const area = areaNaTela(d, ed.projeto, s), detail: PedidoDeArea = { id: d.id, ...(area ? { area } : {}) }
  setTimeout(() => window.dispatchEvent(new CustomEvent('destaq:marcar-area', { detail })), 60)
}

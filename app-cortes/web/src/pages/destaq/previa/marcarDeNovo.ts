// Marcar de novo o alvo de um borrão que anda: leva até o ponto e abre a caixa.
import type { Desfoque } from '../../../api/tiposDestaq'
import type { Editor } from '../editor'
import type { Parada } from './alvo'
import { areaNaTela } from './CamadaDesfoque'
import type { PedidoDeArea } from './MarcarArea'

/** Com a parada `x`: vai até ela (se o alvo saiu da imagem e a pessoa já achou onde ele volta, fica ali). Sem parada: fica onde o
 *  vídeo está ou, fora do borrão, vai para onde ele foi marcado.
 *  Muda o mesmo borrão. Só entra outro, emendado, quando procurar de novo a partir daqui não alcançaria o que ele já cobre: outra
 *  cena, mais de 30 s, alvo que saiu e voltou, ou mais de uma parada. */
export function marcarDeNovo(ed: Pick<Editor, 'relogio' | 'abrirLinha' | 'irPara' | 'agulha' | 'foco' | 'setFoco' | 'projeto'>, d: Desfoque, x?: Parada) {
  const o = ed.agulha(), aqui = o?.video === d.video && (x ? x.motivo === 'saiu' && o.s > x.s : o.s >= d.inicio && o.s < d.fim)
  const s = aqui ? o.s : x ? x.s : d.s ?? d.inicio
  if (ed.foco) ed.setFoco(false)
  ed.relogio.pausar()
  ed.abrirLinha(false)
  if (!aqui) ed.irPara(d.video, s)
  const area = areaNaTela(d, ed.projeto, s), outro = !!x && (x.motivo !== 'perdeu' || (d.paradas?.length ?? 0) > 1)
  const detail: PedidoDeArea = { id: d.id, ...(outro ? { outro } : {}), ...(area ? { area } : {}) }
  setTimeout(() => window.dispatchEvent(new CustomEvent('destaq:marcar-area', { detail })), 60)
}

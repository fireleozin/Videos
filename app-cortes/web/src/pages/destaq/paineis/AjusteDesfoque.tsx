// O borrão posto à mão: quando começa, quanto dura e apagar. E os borrões que a pessoa liberou ("não é placa").
import { useEffect, useState } from 'react'
import { Droplets, Loader2, ShieldOff, SquareDashedMousePointer } from 'lucide-react'
import type { Desfoque, Op } from '../../../api/tiposDestaq'
import { Aviso, Botao } from '../../../components/ui'
import { novoUid } from '../../../lib/destaq/controle'
import { useEditor } from '../editor'
import type { Editor } from '../editor'
import { nomeDesfoque, plural } from '../nomes'
import { Secao, semFoco, useGrupo, useLento } from './comum'
import { pedirArea } from './Efeitos'
import { Moldura, Tempos } from './Moldura'

type Tempo = { video: string; inicio: number; fim: number }
/** Muda o tempo do borrão: o app guarda o caminho do alvo que já achou. Levado para outro vídeo, sai daqui e entra outro igual
 *  lá, num pedido só; se estava escolhido, continua. */
export function mudarDesfoque(ed: Pick<Editor, 'mandar' | 'seguirId'>, d: Desfoque, { video, inicio, fim }: Tempo, grupo: string | null = null) {
  if (video === d.video && Math.abs(inicio - d.inicio) < 5e-4 && Math.abs(fim - d.fim) < 5e-4) return
  // `s`: o instante em que ela marcou; `segue`: anda com o alvo
  const { x, y, w, h, motivo, s, segue } = d
  if (video === d.video) {
    // aparar guarda o alvo; levado para fora de onde ele foi marcado, procura de novo a partir do lugar novo
    const aparou = inicio >= d.inicio - 5e-4 && fim <= d.fim + 5e-4, fora = segue && s !== undefined && !aparou && (s < inicio || s > fim)
    ed.mandar([{ op: 'desfoque.mudar', id: d.id, inicio, fim, ...(fora ? { s: Math.min(Math.max(s, inicio), fim) } : {}) }], { grupo })
    return
  }
  const tmp = `tmp-d1-${novoUid()}`
  const op: Op = { op: 'desfoque.inserir', tmp, video, inicio, fim, x, y, w, h, motivo, ...(s === undefined ? {} : { s: Math.min(Math.max(s, inicio), fim) }), ...(segue === undefined ? {} : { segue }) }
  ed.seguirId(d.id, tmp)
  ed.mandar([{ op: 'desfoque.apagar', id: d.id }, op], { grupo })
}

/** Perdeu o alvo: vai até onde ele sumiu e abre a marcação ali. A marca nova continua a proteção dali em diante. */
function marcarDeNovo(ed: Editor, d: Desfoque) {
  if (ed.foco) ed.setFoco(false)
  ed.abrirLinha(false)
  ed.relogio.pausar()
  ed.irPara(d.video, d.fim)
  // a caixa já abre onde o alvo foi visto pela última vez
  const q = d.quadros?.[d.quadros.length - 1]
  setTimeout(() => pedirArea({ motivo: d.motivo, ...(q ? { area: { x: q[1], y: q[2], w: q[3], h: q[4] } } : {}) }), 60)
}

export function AjusteDesfoque({ d }: { d: Desfoque }) {
  const ed = useEditor()
  const { mandar, escolher } = ed
  const grupo = useGrupo('desfoque')
  // segurando o "+", o número anda na hora e o pedido sai de tempos em tempos
  const [local, setLocal] = useState<Tempo | null>(null)
  useEffect(() => setLocal(null), [d.video, d.inicio, d.fim])
  const enviar = useLento((t: Tempo) => mudarDesfoque(ed, d, t, grupo()), 400)
  const agora = { ...d, ...local }, dedo = ed.largura === 'celular'
  return (
    <Moldura icone={Droplets} cor="text-tl-efeito" nome={nomeDesfoque(d)} onde={agora} fora apagar={() => { mandar([{ op: 'desfoque.apagar', id: d.id }]); escolher(null) }}>
      {d.estado === 'seguindo' && <p role="status" data-borrao="seguindo" className="flex items-center gap-2 px-3 pt-3 text-[13px] leading-5 text-texto2"><Loader2 className="h-4 w-4 shrink-0 motion-safe:animate-spin" aria-hidden />Seguindo o alvo…</p>}
      {d.estado === 'perdeu' && <div data-borrao="perdeu" role="alert" className="px-3 pt-3"><Aviso tipo="alerta">
        Perdi o alvo aqui. Marque de novo.
        <span className="mt-2 block"><Botao tam="sm" icone={SquareDashedMousePointer} className={dedo ? '!h-11' : undefined} {...semFoco} onClick={() => marcarDeNovo(ed, d)}>Marcar</Botao></span>
      </Aviso></div>}
      <Secao>
        <Tempos x={agora} mover={(t) => { setLocal(t); enviar(t) }} />
        <p className="text-[12px] leading-[18px] text-texto3">{d.segue ? 'O borrão anda junto com o que você marcou.' : 'Fica borrada a parte que você marcou, neste tempo.'} Para mudar o lugar, apague e marque de novo.</p>
      </Secao>
    </Moldura>
  )
}

export function Liberados() {
  const { projeto, mandar, largura } = useEditor()
  const linhas = [
    { ids: projeto.placas_ignoradas.map((x) => x.id), um: 'borrão', varios: 'borrões', volta: 'Voltar a borrar', op: 'placa.voltar' as const },
    { ids: (projeto.dados_ignorados ?? []).map((x) => x.id), um: 'bipe', varios: 'bipes', volta: 'Voltar o bipe', op: 'dado.voltar' as const },
  ].filter((l) => l.ids.length)
  if (!linhas.length) return null
  return (
    <div className="shrink-0 space-y-1.5 border-b border-linha px-3 py-2" data-liberados>
      {linhas.map((l) => (
        <div key={l.um} className="flex min-h-9 items-center gap-2 text-[13px] leading-[18px] text-texto2">
          <ShieldOff className="h-4 w-4 shrink-0 text-atencao" aria-hidden />
          <p className="min-w-0 flex-1">Você liberou {plural(l.ids.length, l.um, l.varios)}</p>
          <Botao tam="sm" className={largura === 'celular' ? '!h-11' : undefined} {...semFoco} onClick={() => mandar(l.ids.map((id): Op => ({ op: l.op, id })))}>{l.volta}</Botao>
        </div>
      ))}
    </div>
  )
}

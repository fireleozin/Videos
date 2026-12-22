// O borrão posto à mão: quando começa, quanto dura e apagar. E os borrões que a pessoa liberou ("não é placa").
import { useEffect, useState } from 'react'
import { Droplets, ShieldOff } from 'lucide-react'
import type { Desfoque, Op, Projeto } from '../../../api/tiposDestaq'
import { Botao } from '../../../components/ui'
import { novoUid } from '../../../lib/destaq/controle'
import { useEditor } from '../editor'
import type { Editor } from '../editor'
import { nomeDesfoque, plural } from '../nomes'
import { Secao, semFoco, useGrupo, useLento } from './comum'
import { Moldura, Tempos } from './Moldura'

type Tempo = { video: string; inicio: number; fim: number }
/** Não há operação de mudar um borrão: sai o antigo e entra outro igual no lugar novo, num pedido só. Se estava escolhido, continua. */
export function mudarDesfoque(ed: Pick<Editor, 'mandar' | 'seguirId'>, d: Desfoque, { video, inicio, fim }: Tempo, grupo: string | null = null) {
  if (video === d.video && Math.abs(inicio - d.inicio) < 5e-4 && Math.abs(fim - d.fim) < 5e-4) return
  // (1.1) `s`: o instante em que ela marcou, sempre dentro do tempo do borrão; `segue`: anda com o alvo
  const { x, y, w, h, motivo, s, segue } = d as Desfoque & { s?: number; segue?: boolean }, tmp = `tmp-d1-${novoUid()}`
  const op: Op = { op: 'desfoque.inserir', tmp, video, inicio, fim, x, y, w, h, motivo, ...(s === undefined ? {} : { s: Math.min(Math.max(s, inicio), fim) }), ...(segue === undefined ? {} : { segue }) }
  ed.seguirId(d.id, tmp)
  ed.mandar([{ op: 'desfoque.apagar', id: d.id }, op], { grupo })
}

export function AjusteDesfoque({ d }: { d: Desfoque }) {
  const ed = useEditor()
  const { mandar, escolher } = ed
  const grupo = useGrupo('desfoque')
  // segurando o "+", o número anda na hora e o pedido sai de tempos em tempos
  const [local, setLocal] = useState<Tempo | null>(null)
  useEffect(() => setLocal(null), [d.video, d.inicio, d.fim])
  const enviar = useLento((t: Tempo) => mudarDesfoque(ed, d, t, grupo()), 400)
  const agora = { ...d, ...local }
  return (
    <Moldura icone={Droplets} cor="text-tl-efeito" nome={nomeDesfoque(d)} onde={agora} fora apagar={() => { mandar([{ op: 'desfoque.apagar', id: d.id }]); escolher(null) }}>
      <Secao>
        <Tempos x={agora} mover={(t) => { setLocal(t); enviar(t) }} />
        <p className="text-[12px] leading-[18px] text-texto3">Fica borrada a parte que você marcou, neste tempo. Para mudar o lugar, apague e marque de novo.</p>
      </Secao>
    </Moldura>
  )
}

/** O pedido que liberou cada borrão. Desfazer esse pedido é o que põe o borrão de volta. */
export function pedidosQueLiberaram(p: Projeto, ids: string[]): number[] {
  return p.pedidos.filter((q) => q.estado === 'aplicado' && q.alvos.some((a) => ids.includes(a))).map((q) => q.n)
}
export function Liberados() {
  const { projeto, controle, largura } = useEditor()
  const linhas = [
    { ids: projeto.placas_ignoradas.map((x) => x.id), um: 'borrão', varios: 'borrões', volta: 'Voltar a borrar' },
    { ids: (projeto.dados_ignorados ?? []).map((x) => x.id), um: 'bipe', varios: 'bipes', volta: 'Voltar o bipe' },
  ].filter((l) => l.ids.length)
  if (!linhas.length) return null
  return (
    <div className="shrink-0 space-y-1.5 border-b border-linha px-3 py-2" data-liberados>
      {linhas.map((l) => {
        const ns = pedidosQueLiberaram(projeto, l.ids)
        return (
          <div key={l.um} className="flex min-h-9 items-center gap-2 text-[13px] leading-[18px] text-texto2">
            <ShieldOff className="h-4 w-4 shrink-0 text-atencao" aria-hidden />
            <p className="min-w-0 flex-1">Você liberou {plural(l.ids.length, l.um, l.varios)}</p>
            {ns.length > 0 && <Botao tam="sm" className={largura === 'celular' ? '!h-11' : undefined} {...semFoco} onClick={() => { for (const n of [...ns].reverse()) controle.desfazer(n) }}>{l.volta}</Botao>}
          </div>
        )
      })}
    </div>
  )
}

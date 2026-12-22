// Lista de "Qual delas?": hora, o que vem antes e depois e botão de ouvir em cada uma. No PC, muitas opções rolam aqui dentro;
// fora dele quem rola é a conversa, e o pé do cartão diz quantas faltam.
import { useMemo } from 'react'
import { ImageOff, Play, Square, Volume2 } from 'lucide-react'
import type { OpcaoChat } from '../../../api/tiposDestaq'
import { BotaoIcone } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { finalMaisPerto } from '../../../lib/destaq/edl.ts'
import { useEditor } from '../editor'
import { mmssCurto, mmssd } from '../nomes'
import { useTocador } from './tocar'

export function Opcoes({ opcoes, escolher, acao }: { opcoes: OpcaoChat[]; escolher: (id: string) => void; acao: string }) {
  const { edl, largura } = useEditor()
  const { tocando, erro, alternar, parar } = useTocador()
  const celular = largura === 'celular'
  const horas = useMemo(() => {
    const t = opcoes.map((o) => (o.video !== undefined && o.inicio !== undefined ? finalMaisPerto(edl, o.video, o.inicio) : null))
    // duas no mesmo segundo: mostra os décimos
    return t.map((x) => (x === null ? null : t.filter((y) => y !== null && mmssCurto(y) === mmssCurto(x)).length > 1 ? mmssd(x) : mmssCurto(x)))
  }, [opcoes, edl])
  return (
    <ul data-rolagem={largura === 'pc' || undefined} className={cx('-mx-1 mt-2 flex flex-col gap-1 px-1 py-0.5', largura === 'pc' && 'max-h-[232px] overflow-y-auto overscroll-contain')} aria-label={opcoes.length > 4 ? `${opcoes.length} opções; role para ver todas` : undefined}>
      {opcoes.map((o, k) => {
        const daFala = !!o.achado
        const daParaOuvir = daFala || (!!o.url && o.midia !== 'imagem')
        const nome = o.rotulo || (daFala ? `${o.antes ?? ''} ${o.achado} ${o.depois ?? ''}`.trim() : `Opção ${k + 1}`)
        const eu = tocando === o.id
        return (
          <li key={o.id} data-coisa className="flex items-stretch gap-1.5">
            {daParaOuvir && <BotaoIcone icone={eu ? Square : daFala ? Play : Volume2} rotulo={eu ? 'Parar' : daFala ? `Ver no vídeo, em ${horas[k]}` : `Ouvir ${nome}`}
              className={cx('h-auto min-h-[40px] w-10 border', celular && '!w-11', eu ? 'border-primario-borda text-texto' : 'border-linha')} onMouseDown={(e) => e.preventDefault()} onClick={() => alternar(o)} />}
            <button type="button" onClick={() => { parar(); escolher(o.id) }} title={`${acao}: ${nome}`} aria-label={`${acao}: ${horas[k] ? `${horas[k]}, ` : ''}${nome}`}
              className="flex min-h-[40px] min-w-0 flex-1 items-center gap-2 rounded-[10px] border border-linha bg-painel px-2.5 py-1.5 text-left text-[14px] leading-5 text-texto2 transition-colors hover:border-primario-borda hover:bg-painel3">
              {o.cor && <span className="h-5 w-5 shrink-0 rounded-full border border-contorno" style={{ backgroundColor: o.cor }} aria-hidden data-cor={o.cor} />}
              {o.url && o.midia === 'imagem' && <img src={o.url} alt="" className="h-8 w-8 shrink-0 rounded object-contain" />}
              {o.midia === 'video' && o.url && <video key={eu ? 'toca' : 'parado'} src={o.url} autoPlay={eu} muted={!eu} playsInline preload="metadata" onEnded={parar} className={cx('shrink-0 rounded bg-fundo object-cover', eu ? 'h-20 w-28' : 'h-9 w-12')} />}
              {horas[k] && <span className="num shrink-0 text-[13px] font-medium text-texto">{horas[k]}</span>}
              {daFala
                ? <span className="line-clamp-2 min-w-0">{o.antes && `${o.antes} `}<strong className="font-semibold text-texto underline decoration-primario-borda decoration-2 underline-offset-[3px]">{o.achado}</strong>{o.depois && ` ${o.depois}`}</span>
                : <span className="line-clamp-2 min-w-0 break-words text-texto">{nome}</span>}
              {erro === o.id && <span role="status" className="ml-auto flex shrink-0 items-center gap-1 text-[12px] text-atencao"><ImageOff className="h-3.5 w-3.5" aria-hidden />não tocou</span>}
            </button>
          </li>
        )
      })}
    </ul>
  )
}

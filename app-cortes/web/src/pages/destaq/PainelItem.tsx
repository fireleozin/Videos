// Ajustar: os controles do que está escolhido. Nada escolhido: o jeito da legenda e o formato do vídeo.
import { useEffect, useRef } from 'react'
import { useEditor } from './editor'
import { AjusteDesfoque, Liberados } from './paineis/AjusteDesfoque'
import { AjusteItem } from './paineis/AjusteItem'
import { AjusteCortado, AjusteMusica, AjustePausa, AjusteRisco, AjusteTrecho } from './paineis/AjusteVideo'
import { RegrasLegenda } from './paineis/RegrasLegenda'

export function PainelItem() {
  const { selecao, itemEscolhido, trechoEscolhido, musicaEscolhida, projeto, controle } = useEditor()
  // o item que nasceu na tela troca de id quando o app responde: o campo aberto não pode recomeçar
  const nascidos = useRef<Record<string, string>>({})
  useEffect(() => controle.aoTrocarIds((m) => { for (const [de, para] of Object.entries(m)) nascidos.current[para] = nascidos.current[de] ?? de }), [controle])
  const chave = (id: string) => nascidos.current[id] ?? id
  if (itemEscolhido) return <AjusteItem key={chave(itemEscolhido.id)} item={itemEscolhido} />
  if (trechoEscolhido) return <AjusteTrecho key={chave(trechoEscolhido.id)} t={trechoEscolhido} />
  if (musicaEscolhida) return <AjusteMusica key={chave(musicaEscolhida.id)} m={musicaEscolhida} />
  if (selecao?.tipo === 'risco') { const r = projeto.riscos.find((x) => x.id === selecao.id); if (r) return <AjusteRisco r={r} /> }
  // o id troca a cada mudança: a mesma chave, para o campo aberto não recomeçar
  if (selecao?.tipo === 'desfoque') { const d = projeto.desfoques.find((x) => x.id === selecao.id); if (d) return <AjusteDesfoque key="desfoque" d={d} /> }
  if (selecao?.tipo === 'pausa') return <AjustePausa s={selecao} />
  if (selecao?.tipo === 'cortado') return <AjusteCortado s={selecao} />
  return <><Liberados /><RegrasLegenda /></>
}

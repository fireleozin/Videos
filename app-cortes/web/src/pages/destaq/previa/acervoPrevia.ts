// Endereço, ganho e tamanho do arquivo de um meme, som ou música, para a prévia.
import { useEffect, useMemo, useState } from 'react'
import { MOCK } from '../../../api/client'
import { apiDestaq } from '../../../api/destaq'
import { bibliotecaCompartilhada } from '../../../api/musica'
import type { Item, MusicaProj, OpcaoAcervo } from '../../../api/tiposDestaq'

export interface ArquivoItem { url: string; ganho_db: number }
const achados = new Map<string, Partial<OpcaoAcervo>>()
const pedidos = new Set<string>()
const chave = (i: Item) => `${i.origem}/${i.ref}`

async function buscar(q: string) {
  if (pedidos.has(q)) return
  pedidos.add(q)
  try { for (const o of (await apiDestaq.acervo(q)).opcoes) achados.set(`${o.origem}/${o.ref}`, o) } catch { pedidos.delete(q) }
}

/** Mapa id do item -> arquivo. Some quando ainda não dá para tocar (baixando, ou o exemplo sem arquivo). */
export function useArquivosDosItens(itens: Item[]): Map<string, ArquivoItem> {
  const midias = useMemo(() => itens.filter((i) => i.tipo === 'midia' && i.origem && i.ref), [itens])
  const lista = [...new Set(midias.filter((i) => i.estado !== 'esperando').map(chave))].sort().join('|')
  const [vez, setVez] = useState(0)
  useEffect(() => {
    let vivo = true
    const faltam = midias.filter((i) => i.estado !== 'esperando' && !achados.has(chave(i)))
    if (!faltam.length) return
    void (async () => {
      await buscar('')
      // a busca vazia traz só os primeiros: o resto se acha pelo nome (serve para saber o volume de fábrica)
      for (const i of faltam) if (vivo && !achados.has(chave(i)) && i.nome) await buscar(i.nome)
      if (vivo) setVez((v) => v + 1)
    })()
    return () => { vivo = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lista])
  return useMemo(() => {
    const m = new Map<string, ArquivoItem>()
    for (const i of midias) {
      if (i.estado === 'esperando') continue
      const a = achados.get(chave(i))
      const url = MOCK ? a?.url : apiDestaq.urlAcervo(i.origem!, i.ref!)
      const doItem = (i as { ganho_db?: number }).ganho_db
      if (url) m.set(i.id, { url, ganho_db: doItem ?? a?.ganho_db ?? 0 })
    }
    return m
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [midias, vez])
}

export function useArquivosDasMusicas(musicas: MusicaProj[], canal: string): Map<string, string> {
  const [m, setM] = useState<Map<string, string>>(() => new Map())
  const lista = [...new Set(musicas.map((x) => x.faixa))].sort().join('|')
  useEffect(() => {
    if (!lista) return
    let vivo = true
    bibliotecaCompartilhada(canal || undefined).then((b) => {
      if (vivo) setM(new Map(b.faixas.filter((f) => f.arquivo_url).map((f) => [f.id, f.arquivo_url!])))
    }).catch(() => { /* sem a lista, a música só não toca na prévia */ })
    return () => { vivo = false }
  }, [lista, canal])
  return m
}

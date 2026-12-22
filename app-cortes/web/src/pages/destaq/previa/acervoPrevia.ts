// Endereço, ganho e tamanho do arquivo de um meme, som ou música, para a prévia.
import { useEffect, useMemo, useState } from 'react'
import { MOCK } from '../../../api/client'
import { apiDestaq } from '../../../api/destaq'
import { bibliotecaCompartilhada } from '../../../api/musica'
import type { Item, MusicaProj, OpcaoAcervo } from '../../../api/tiposDestaq'
import { DE_NOVO } from './mistura'

export interface ArquivoItem { url: string; ganho_db: number }
/** dB de um arquivo que o app ainda não mediu */
const SEM_MEDIR = -6
const achados = new Map<string, Partial<OpcaoAcervo>>()
const pedidos = new Set<string>()
/** ainda baixando, ou não deu para baixar */
const semArquivo = (i: Item) => i.estado === 'esperando' || i.estado === 'erro'
const chave = (i: Item) => `${i.origem}/${i.ref}`

/** false = não deu agora (vale tentar de novo) */
async function buscar(q: string): Promise<boolean> {
  if (pedidos.has(q)) return true
  pedidos.add(q)
  try { for (const o of (await apiDestaq.acervo(q)).opcoes) achados.set(`${o.origem}/${o.ref}`, o); return true } catch { pedidos.delete(q); return false }
}

/** Mapa id do item -> arquivo. Some quando ainda não dá para tocar (baixando, ou o exemplo sem arquivo). */
export function useArquivosDosItens(projeto: string, itens: Item[]): Map<string, ArquivoItem> {
  const midias = useMemo(() => itens.filter((i) => i.tipo === 'midia' && i.origem && i.ref), [itens])
  const lista = [...new Set(midias.filter((i) => !semArquivo(i)).map(chave))].sort().join('|')
  const [vez, setVez] = useState(0)
  useEffect(() => {
    let vivo = true, t: ReturnType<typeof setTimeout>
    const faltam = midias.filter((i) => !semArquivo(i) && !achados.has(chave(i)))
    if (!faltam.length) return
    const olhar = async () => {
      let certo = await buscar('')
      // a busca vazia traz só os primeiros: o resto se acha pelo nome (serve para saber o volume de fábrica)
      for (const i of faltam) if (vivo && !achados.has(chave(i)) && i.nome) certo = await buscar(i.nome) && certo
      if (!vivo) return
      setVez((v) => v + 1)
      if (!certo) t = setTimeout(() => void olhar(), DE_NOVO)
    }
    void olhar()
    return () => { vivo = false; clearTimeout(t) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lista])
  return useMemo(() => {
    const m = new Map<string, ArquivoItem>()
    for (const i of midias) {
      if (semArquivo(i)) continue
      const a = achados.get(chave(i))
      // arquivo da pessoa mora no projeto; a gravação da voz já vem de lá com o bipe
      const url = MOCK ? a?.url : i.origem === 'arquivo' ? `/api/destaq/${encodeURIComponent(projeto)}/arquivo/${encodeURIComponent(i.ref!)}` : apiDestaq.urlAcervo(i.origem!, i.ref!)
      if (url) m.set(i.id, { url, ganho_db: (i.ganho_db !== undefined ? i.ganho_db : a?.ganho_db) ?? SEM_MEDIR })
    }
    return m
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projeto, midias, vez])
}

export function useArquivosDasMusicas(musicas: MusicaProj[], canal: string): Map<string, string> {
  const [m, setM] = useState<Map<string, string>>(() => new Map())
  const lista = [...new Set(musicas.map((x) => x.faixa))].sort().join('|')
  useEffect(() => {
    if (!lista) return
    let vivo = true, t: ReturnType<typeof setTimeout>
    const buscar = () => void bibliotecaCompartilhada(canal || undefined).then((b) => {
      if (vivo) setM(new Map(b.faixas.filter((f) => f.arquivo_url).map((f) => [f.id, f.arquivo_url!])))
    }).catch(() => { if (vivo) t = setTimeout(buscar, DE_NOVO) })
    buscar()
    return () => { vivo = false; clearTimeout(t) }
  }, [lista, canal])
  return m
}

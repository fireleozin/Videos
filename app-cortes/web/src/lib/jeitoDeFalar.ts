// "Jeito de falar" do canal (Configurações › Lote e regras): trocas "errada = certa" que valem nas legendas dos
// próximos vídeos do MESMO canal (nunca nos outros). Mesmo mecanismo do "Corrigir…" da revisão.
import { api } from '../api/client'

const limpar = (w: string) => w.trim().toLowerCase().replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, '')

/** As palavras que mudaram entre a frase de antes e a nova (só quando as duas têm o mesmo número de palavras).
 *  Palavrão mascarado ("c*ralho") e palavra igual ficam de fora. */
export function paresTrocados(antes: string, depois: string): { errada: string; certa: string }[] | null {
  const a = antes.split(/\s+/).filter(Boolean)
  const d = depois.split(/\s+/).filter(Boolean)
  if (a.length !== d.length) return null
  const out: { errada: string; certa: string }[] = []
  a.forEach((w, i) => {
    const errada = limpar(w)
    const certa = d[i].trim().replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, '')
    if (!errada || !certa || errada.includes('*') || errada === certa.toLowerCase()) return
    if (!out.some((p) => p.errada === errada)) out.push({ errada, certa })
  })
  return out
}

/** Grava as trocas no "jeito de falar" do canal (substitui a troca antiga da mesma palavra). */
export async function salvarNoJeitoDeFalar(canal: string, pares: { errada: string; certa: string }[]): Promise<void> {
  if (!pares.length) return
  const cfg = await api.config()
  const erradas = new Set(pares.map((p) => p.errada))
  const linhas = (cfg.jeito_de_falar?.[canal] ?? '').split('\n')
    .filter((l) => l.trim() && !erradas.has(l.split('=')[0].trim().toLowerCase()))
  await api.salvarConfig({ jeito_de_falar: { ...(cfg.jeito_de_falar ?? {}), [canal]: [...linhas, ...pares.map((p) => `${p.errada} = ${p.certa}`)].join('\n') } })
}

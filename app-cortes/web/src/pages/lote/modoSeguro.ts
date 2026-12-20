/** 1.6.3: modo seguro do render e avisos da prévia que travou. Textos simples, num lugar só. */

/** O que o modo seguro faz (title dos botões). */
export const DICA_MODO_SEGURO =
  'Mais devagar, só no processador e sem meme, emoji, música e efeitos. Serve quando a montagem trava.'

/** Vale oferecer o modo seguro para esta falha? Não quando o problema é o trecho (o modo seguro não resolve) nem
 *  quando ela já aconteceu no modo seguro (aí o motor pede para reiniciar o PC). */
export function seguroAjuda(motivo: string): boolean {
  return !/trecho|n[ãa]o foi encontrado|j[áa] estava no modo seguro/i.test(motivo)
}

interface ComPrevia { id: string; previa_travou?: boolean; previa_falha?: string }

/** Aviso do cartão do item sobre a prévia (null = nada a dizer). */
export function avisoPrevia(c: ComPrevia, edicao = false): { texto: string; titulo?: string } | null {
  const oQue = edicao ? 'deste vídeo' : 'deste corte'
  if (c.previa_travou) {
    return {
      texto: `A prévia ${oQue} travou neste PC. Se a montagem travar também, use “Gerar no modo seguro”.`,
      titulo: c.previa_falha,
    }
  }
  if (c.previa_falha) {
    return { texto: `A prévia completa ${oQue} deu erro; aparece uma prévia simples.`, titulo: c.previa_falha }
  }
  return null
}

/** Aviso do "Gerar" (rodapé) sobre as prévias que travaram ou falharam entre os itens que vão ser gerados. */
export function avisoGerar(itens: ComPrevia[], edicao = false): string | null {
  const travou = itens.filter((c) => c.previa_travou).map((c) => c.id)
  const falhou = itens.filter((c) => !c.previa_travou && c.previa_falha).map((c) => c.id)
  const nomes = (ids: string[]) => ids.length === 1 ? ids[0] : `${ids.slice(0, -1).join(', ')} e ${ids[ids.length - 1]}`
  if (travou.length) {
    const quem = edicao ? 'deste vídeo' : travou.length === 1 ? `do ${nomes(travou)}` : `dos ${nomes(travou)}`
    return `A prévia ${quem} travou neste PC. Se a montagem travar também, ela para em poucos minutos; aí use “Gerar no modo seguro”.`
  }
  if (falhou.length) {
    const quem = edicao ? 'deste vídeo' : falhou.length === 1 ? `do ${nomes(falhou)}` : `dos ${nomes(falhou)}`
    return `A prévia completa ${quem} deu erro. A montagem pode falhar também; se falhar, use “Gerar no modo seguro”.`
  }
  return null
}

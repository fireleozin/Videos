/** 1.6.3: modo seguro do render e avisos da prévia que travou. Textos simples, num lugar só. */

/** O que fica de fora no modo seguro (linha curta, visível sem passar o mouse). */
export const FORA_NO_SEGURO = 'sem memes e efeitos, algumas transições viram corte seco; música e legenda mantidas'

/** O que o modo seguro faz (title dos botões). */
export const DICA_MODO_SEGURO =
  `Mais devagar e só no processador: ${FORA_NO_SEGURO}. Serve quando a montagem trava.`

/** Linha curta embaixo do botão "Gerar no modo seguro" (sem depender de hover). */
export const LINHA_MODO_SEGURO = 'Mais devagar, sem memes e efeitos'

/** Vale oferecer o modo seguro para esta falha? Não quando o problema é o trecho (o modo seguro não resolve) nem
 *  quando ela já aconteceu no modo seguro (aí o motor pede para reiniciar o PC). */
export function seguroAjuda(motivo: string): boolean {
  return !/trecho|n[ãa]o foi encontrado|j[áa] estava no modo seguro/i.test(motivo)
}

/** A falha foi trava/lentidão? Aí o modo seguro vira a ação principal (tentar igual tende a travar de novo). */
export function falhaDeTrava(motivo: string): boolean {
  return /trav|tempo esgotado|lent|devagar demais/i.test(motivo) && seguroAjuda(motivo)
}

interface ComPrevia { id: string; horario?: string; previa_travou?: boolean; previa_falha?: string }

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

/** "do corte das 18:00" / "de 2 cortes (12:00 e 18:00)" / "deste vídeo". Nunca o id interno (C2, E1). */
function quais(itens: ComPrevia[], edicao: boolean): string {
  if (edicao) return 'deste vídeo'
  const hs = itens.map((c) => c.horario).filter((h): h is string => !!h).sort()
  if (itens.length === 1) return hs[0] ? `do corte das ${hs[0]}` : 'de um dos cortes'
  const lista = hs.length === itens.length ? ` (${hs.slice(0, -1).join(', ')} e ${hs[hs.length - 1]})` : ''
  return `de ${itens.length} cortes${lista}`
}

/** Aviso do "Gerar" (rodapé) sobre as prévias que travaram ou falharam entre os itens que vão ser gerados.
 *  `travouAntes`: a última geração deste lote travou (lote em erro ou com falhas): o aviso fala disso, uma vez só.
 *  `curto`: a mesma ideia em poucas palavras, para telas baixas (o rodapé fixo não pode crescer). */
export function avisoGerar(itens: ComPrevia[], edicao = false, travouAntes = false): { texto: string; curto: string } | null {
  if (travouAntes) {
    return {
      texto: 'A montagem travou da última vez neste PC. Para não travar de novo, gere no modo seguro.',
      curto: 'Travou da última vez; se travar de novo, use o modo seguro.',
    }
  }
  const travou = itens.filter((c) => c.previa_travou)
  const falhou = itens.filter((c) => !c.previa_travou && c.previa_falha)
  if (travou.length) {
    const q = quais(travou, edicao)
    return {
      texto: `A prévia ${q} travou neste PC. Se a montagem travar também, ela para em poucos minutos; aí use “Gerar no modo seguro”.`,
      curto: `A prévia ${q} travou. Se a montagem travar, use o modo seguro.`,
    }
  }
  if (falhou.length) {
    const q = quais(falhou, edicao)
    return {
      texto: `A prévia completa ${q} deu erro. A montagem pode falhar também; se falhar, use “Gerar no modo seguro”.`,
      curto: `A prévia ${q} deu erro. Se a montagem falhar, use o modo seguro.`,
    }
  }
  return null
}

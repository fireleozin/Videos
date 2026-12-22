// Nomes que a pessoa lê, num lugar só.
import type { Desfoque, Item, TipoItem } from '../../api/tiposDestaq'

export const NOME_TIPO: Record<TipoItem, string> = {
  texto: 'Texto', midia: 'Meme', zoom: 'Zoom', tremor: 'Tremor', congelar: 'Congelar', velocidade: 'Velocidade', replay: 'Replay', transicao: 'Transição', raiva: 'Raiva', continua: 'To be continued',
}
/** gravada à parte e presa ao tempo do vídeo, não a uma cena */
export const ehNarracao = (i: Pick<Item, 'papel' | 'linha'>) => i.papel === 'narracao' || (i.linha ?? null) !== null
const vel = (v?: number) => `${String(v ?? 0.5).replace('.', ',')}x`
export function nomeItem(i: Item): string {
  if (i.tipo === 'texto') return i.texto || 'Texto'
  if (i.tipo === 'midia') return i.nome || (ehNarracao(i) ? 'Narração' : i.midia === 'som' ? 'Som' : 'Meme')
  if (i.tipo === 'velocidade') return (i.velocidade ?? 0.5) < 1 ? `Câmera lenta ${vel(i.velocidade)}` : `Acelerado ${vel(i.velocidade)}`
  return NOME_TIPO[i.tipo] ?? 'Item'
}
const CONTADOS: Partial<Record<TipoItem, [string, string]>> = {
  zoom: ['zoom', 'zooms'], tremor: ['tremor', 'tremores'], congelar: ['imagem congelada', 'imagens congeladas'], replay: ['replay', 'replays'], transicao: ['transição', 'transições'], raiva: ['efeito de raiva', 'efeitos de raiva'], continua: ['to be continued', 'to be continued'],
}
/** o efeito em conta de gente: ["câmera lenta", "câmeras lentas"] */
export const efeitoContado = (i: Item): [string, string] => (i.tipo === 'velocidade' ? ((i.velocidade ?? 0.5) < 1 ? ['câmera lenta', 'câmeras lentas'] : ['trecho acelerado', 'trechos acelerados']) : CONTADOS[i.tipo] ?? ['efeito', 'efeitos'])
/** borrão posto à mão */
export const nomeDesfoque = (d: Pick<Desfoque, 'motivo'>) => ({ rosto: 'Borrão no rosto', placa: 'Borrão na placa', tela: 'Borrão na tela', documento: 'Borrão no documento' } as Record<string, string>)[d.motivo] ?? 'Borrão'
/** 83.42 → "1:23,4" (com `h` quando passa de uma hora) */
export function mmssd(s: number): string {
  const d = Math.max(0, Math.round(s * 10)), t = Math.floor(d / 10), h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60)
  return `${h ? `${h}:${String(m).padStart(2, '0')}` : m}:${String(t % 60).padStart(2, '0')},${d % 10}`
}
export function mmssCurto(s: number): string {
  const t = Math.max(0, Math.floor(s + 0.05)), h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60)
  return `${h ? `${h}:${String(m).padStart(2, '0')}` : m}:${String(t % 60).padStart(2, '0')}`
}
/** 12.4 → "12 s"; 1.83 → "1,8 s"; 95 → "1 min 35 s" */
export function duracao(s: number): string {
  if (s < 10) return `${(Math.round(s * 10) / 10).toString().replace('.', ',')} s`
  const t = Math.round(s)
  return t < 60 ? `${t} s` : t % 60 ? `${Math.floor(t / 60)} min ${t % 60} s` : `${t / 60} min`
}
export const plural = (n: number, um: string, varios: string) => `${n} ${n === 1 ? um : varios}`
export const fraseNaoBaixou = (nome: string) => `Não consegui baixar "${nome}". O vídeo sai sem ele.`

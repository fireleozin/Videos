// O que cada botão de um cartão do chat faz com o que a tela já tem. Botão que o app mandou e a tela não conhece, ou que
// agora não teria o que fazer, simplesmente não aparece.
import { useNavigate } from 'react-router-dom'
import {
  CalendarClock, Check, CopyPlus, Crosshair, Ear, Eraser, Eye, FileVideo, Film, FolderOpen, Grid2x2X, MapPin, MessageCircle, Mic, Move, Music2, Pause, Redo2, Strikethrough, TextSelect, Trash2, Type, Undo2, Volume2, WandSparkles, X, ZoomIn,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { apiDestaq } from '../../../api/destaq'
import type { BotaoChat, Op, Preparo, Projeto } from '../../../api/tiposDestaq'
import { useToast } from '../../../components/Toast'
import { useConfirmar } from '../../../components/ui'
import { DUR_PADRAO } from '../../../lib/destaq/ops.ts'
import { useEditor } from '../editor'
import { plural } from '../nomes'
import { naAgulha, porEEscolher } from '../paineis/comum'
import { acharNaFala } from '../paineis/FalaTopo'
import { EFEITOS, opDoEfeito, pedirArea } from '../paineis/Efeitos'
import { pedirArquivo } from '../TrazerArquivo'

export interface Acao {
  rotulo: string; icone: LucideIcon
  /** o que devolve vai junto da marca do cartão (os `n` que "Desfazer os 3" mandou) */
  fazer: () => void | string
  /** continua valendo depois do clique, mesmo sendo de um tipo que se responde uma vez só */
  repete?: boolean
  /** false = aparece apagado (Desfazer sem nada para desfazer) */
  pode?: boolean
}
/** Botões que têm lugar próprio no cartão: as frases de exemplo, o pedido à IA e "não é placa / não é dado". */
export const PROPRIOS = ['exemplo', 'exemplos', 'ia', 'nao_e_placa', 'nao_e_dado']
export const idDoBotao = (b: BotaoChat) => (b.id.startsWith('exemplo:') ? 'exemplo' : b.id)
/** O rótulo É a frase a mandar (o jeito antigo trazia a frase no id). */
export const fraseDoExemplo = (b: BotaoChat) => (b.id.startsWith('exemplo:') ? b.id.slice(8) : b.rotulo ?? '').trim().replace(/^["“](.+)["”]$/, '$1')

const DB_MAIS_ALTO = 6
/** Sobe o som do vídeo todo, menos onde a pessoa já escolheu um volume (o que ela calou continua calado). */
export function opsVozAlta(p: Projeto): Op[] {
  return p.videos.filter((v) => v.tem_audio && p.trechos.some((t) => t.video === v.id)).flatMap((v) => {
    const ops: Op[] = []
    let de = 0
    const ate = (fim: number) => { if (fim - de > 0.1) ops.push({ op: 'volume.definir', video: v.id, inicio: de, fim, ganho_db: DB_MAIS_ALTO }) }
    for (const x of p.volumes.filter((y) => y.video === v.id).sort((a, b) => a.inicio - b.inicio)) { ate(x.inicio); de = Math.max(de, x.fim) }
    ate(v.dur)
    return ops
  })
}

/** O que aparece no lugar dos botões depois do clique (mesmo que a ação já não tenha mais o que fazer). */
export const FEITO: Record<string, string> = {
  desfazer: 'Desfeito.', refazer: 'Refeito.', gerar: 'Abri o Gerar vídeo.', ver: 'Preparando os 10 segundos.', sugerir: 'As ideias estão logo abaixo.', publicar: 'Abri o Publicar.', voz_alta: 'Aumentei o som da fala.', responder: 'Abrindo a pergunta…',
}
/** Pede ao app para ouvir de novo os vídeos em que a fala deu erro. */
export const semOuvir = (p: Projeto, preparo: Preparo) => p.videos.filter((v) => !v.sumiu && preparo[v.id]?.fala.estado === 'erro')
export const naoOuvi = (nomes: string[]) => `Não consegui ouvir ${nomes.length > 1 ? `${nomes.length} vídeos` : `o ${nomes[0] ?? 'vídeo'}`}. Dá para editar parando no ponto.`
export function useOuvirDeNovo(): () => void {
  const { projeto, preparo, controle } = useEditor()
  const toast = useToast()
  return () => {
    void Promise.all(semOuvir(projeto, preparo).map((v) => apiDestaq.prepararDeNovo(projeto.id, v.id))).then(() => controle.consultar()).catch((e) => toast.erro(e))
  }
}
/** `quais`: os `n` que o clique mandou desfazer (ou refazer). Só diz que fez depois que o app fez. */
export function feitoDo(b: BotaoChat, quais: string, p: Projeto, salvar: string): string {
  const vai = b.id === 'desfazer', ns = quais.split(',').filter(Boolean).map(Number)
  if (!ns.length || (!vai && b.id !== 'refazer')) return FEITO[b.id]
  const falta = salvar !== 'salvo' && p.pedidos.some((x) => ns.includes(x.n) && x.estado === (vai ? 'aplicado' : 'desfeito'))
  if (falta) return salvar === 'esperando_app' ? `Guardado. Vou ${b.id} os ${ns.length} assim que o app responder.` : `${vai ? 'Desfazendo' : 'Refazendo'} os ${ns.length}…`
  return `${vai ? 'Desfiz' : 'Refiz'} os ${ns.length}.`
}
/** de um a cinquenta: um número estranho não pode esvaziar o projeto num clique */
const quantosDe = (b: BotaoChat) => Math.min(50, Math.max(1, Math.floor(Number(b.quantos) || 1)))

/** `pedido`: o que este cartão pôs no vídeo (o zoom que "Escolher o ponto" mira) */
/** `reabrir`: a pergunta que a pessoa deixou de lado volta a esperar resposta */
/** `frase`: o que a pessoa pediu (a palavra que ela disse já vai procurada na Fala) */
export function useAcoes({ responderAqui, pedido, reabrir, frase }: { frase?: string; responderAqui?: (opcao: string) => void; pedido?: number | null; reabrir?: () => void }): (b: BotaoChat) => Acao | null {
  const ed = useEditor()
  const { projeto, controle, podeDesfazer, podeRefazer, verMomento, relogio, edl, largura, itemEscolhido, fala, render, preparo } = ed
  const nav = useNavigate()
  const toast = useToast()
  const confirmar = useConfirmar()
  const temVideo = edl.total_final > 0
  const ouvirDeNovo = useOuvirDeNovo()

  const abrirFala = () => { relogio.pausar(); ed.abrirLinha(false); ed.setAba('fala') }
  const abrirNaPalavra = () => {
    abrirFala()
    const q = palavraDita(frase ?? '', fala)
    if (q) acharNaFala(q)
  }
  // no celular abre a linha do tempo junto: é nela que se vê onde a música entrou
  const colocar = (tela: 'musica' | 'narracao') => {
    if (ed.foco) ed.setFoco(false)
    if (largura === 'celular') ed.abrirLinha(true)
    setTimeout(() => window.dispatchEvent(new CustomEvent('destaq:colocar', { detail: tela })), 60)
  }
  const naHora = (f: (a: { video: string; inicio: number }) => Op) => { const a = naAgulha(ed); if (a) porEEscolher(ed, f(a)); else toast.erro('Não há vídeo neste ponto.') }
  const aplicados = projeto.pedidos.filter((p) => p.estado === 'aplicado')

  async function limpar() {
    if (!(await confirmar({ titulo: `Desfazer ${plural(aplicados.length, 'pedido', 'pedidos')}?`, texto: 'O vídeo volta a ser como era no começo. Cada pedido continua na lista, com Refazer.', confirmar: 'Desfazer tudo', perigo: true }))) return
    // do mais novo para o mais antigo, na mesma fila das outras mudanças
    for (const p of [...aplicados].reverse()) controle.desfazer(p.n)
  }
  async function apagar() {
    if (!(await confirmar({ titulo: `Apagar "${projeto.nome}"?`, texto: 'Os vídeos originais não são apagados. O projeto fica 30 dias na lixeira antes de sumir de vez.', confirmar: 'Apagar projeto', perigo: true }))) return
    try {
      await apiDestaq.apagar(projeto.id)
      nav('/destaq-cut', { state: { apagado: { id: projeto.id, nome: projeto.nome } } })
    } catch (e) { toast.erro(e) }
  }

  /** o zoom deste cartão; sem ele, o último que entrou */
  const zoom = () => {
    const zs = projeto.itens.filter((i) => i.tipo === 'zoom'), alvos = pedido != null ? projeto.pedidos.find((p) => p.n === pedido)?.alvos : undefined
    return (alvos ? zs.find((i) => alvos.includes(i.id)) : zs[zs.length - 1]) ?? null
  }
  /** mexer na imagem é em cima da prévia: tira da frente o que a cobre, escolhe a coisa e avisa quem faz (previa/) */
  const naPrevia = (evento: string, s: { tipo: 'item' | 'trecho'; id: string }) => {
    relogio.pausar()
    ed.abrirLinha(false)
    ed.escolher(s)
    setTimeout(() => window.dispatchEvent(new CustomEvent(evento, { detail: { id: s.id } })), 60)
  }

  return (b) => {
    // o app já fez na hora: não sobra nada para clicar
    if (b.agora) return null
    switch (b.id) {
      case 'desfazer': case 'refazer': {
        const vai = b.id === 'desfazer', nome = vai ? 'Desfazer' : 'Refazer', icone = vai ? Undo2 : Redo2
        // `n`: aquele pedido
        if (b.n != null) return { rotulo: nome, icone, pode: projeto.pedidos.some((p) => p.n === b.n && p.estado === (vai ? 'aplicado' : 'desfeito')), fazer: () => controle[vai ? 'desfazer' : 'refazer'](b.n) }
        // vários: cada um com o seu número. "O último" pedido tantas vezes, com o app fechado, valeria uma vez só
        const pilha = vai ? [...aplicados].sort((x, y) => (x.vez ?? x.n) - (y.vez ?? y.n)).map((p) => p.n) : projeto.refazer ?? []
        const q = Math.min(quantosDe(b), Math.max(1, pilha.length)), estes = pilha.slice(-q).reverse()
        return { rotulo: q > 1 ? `${nome} os ${q}` : nome, icone, pode: vai ? podeDesfazer : podeRefazer, fazer: () => { if (q < 2) controle[b.id as 'desfazer' | 'refazer'](); else { estes.forEach((k) => controle[b.id as 'desfazer' | 'refazer'](k)); return estes.join() } } }
      }
      case 'gerar': return { rotulo: 'Gerar vídeo', icone: Film, fazer: () => window.dispatchEvent(new Event('destaq:gerar')) }
      case 'ver':
        if (render?.estado === 'pronto' && /v[ií]deo/i.test(b.rotulo ?? '')) return { rotulo: 'Ver o vídeo', icone: Film, repete: true, fazer: () => window.dispatchEvent(new Event('destaq:gerar')) }
        return temVideo ? { rotulo: 'Ver este momento', icone: Eye, fazer: verMomento } : null
      case 'sugerir': return { rotulo: 'Sugerir pra mim', icone: WandSparkles, fazer: () => void controle.sugerir().catch((e) => toast.erro(e)) }
      case 'publicar': return { rotulo: 'Ir para Publicar', icone: CalendarClock, fazer: () => nav(render?.estado === 'pronto' || projeto.rev_gerada !== null ? `/publicar?lote=${encodeURIComponent(projeto.id)}&item=E1` : '/publicar') }
      // só vale num pedido que está esperando resposta
      case 'aplicar': return responderAqui ? { rotulo: 'Aplicar', icone: Check, fazer: () => responderAqui('aplicar') } : null
      case 'nao': return responderAqui ? { rotulo: 'Deixa pra lá', icone: X, fazer: () => responderAqui('nao') } : null
      case 'responder': return reabrir ? { rotulo: 'Responder de novo', icone: MessageCircle, fazer: reabrir } : null
      case 'aqui': return responderAqui && temVideo ? { rotulo: 'Usar onde o vídeo está parado', icone: MapPin, fazer: () => { const a = ed.agulha(); if (a) responderAqui(`aqui:${a.video}:${a.s.toFixed(3)}`) } } : null
      case 'musica': return temVideo ? { rotulo: 'Escolher uma música', icone: Music2, fazer: () => colocar('musica') } : null
      case 'enviar': return temVideo ? { rotulo: 'Escolher do computador', icone: FolderOpen, fazer: pedirArquivo } : null
      case 'texto': return temVideo ? { rotulo: 'Escrever aqui', icone: Type, fazer: () => naHora((a) => ({ op: 'texto.inserir', ...a, fim: a.inicio + DUR_PADRAO.texto, texto: 'Seu texto' })) } : null
      case 'zoom': return temVideo ? { rotulo: 'Zoom aqui', icone: ZoomIn, fazer: () => naHora((a) => opDoEfeito(EFEITOS.find((x) => x.id === 'zoom')!, a)) } : null
      case 'pausas': return temFala(fala, projeto) ? { rotulo: 'Ver as pausas', icone: Pause, fazer: abrirFala } : null
      case 'palavra': return temFala(fala, projeto) ? { rotulo: 'Tocar na palavra', icone: TextSelect, fazer: abrirNaPalavra } : null
      case 'riscar': return temFala(fala, projeto) ? { rotulo: 'Riscar na fala', icone: Strikethrough, fazer: abrirNaPalavra } : null
      case 'voz_alta': { const ops = opsVozAlta(projeto); return ops.length ? { rotulo: 'Aumentar a voz', icone: Volume2, fazer: () => ed.mandar(ops) } : null }
      case 'adicionar_video': return { rotulo: 'Adicionar vídeo', icone: FileVideo, fazer: () => window.dispatchEvent(new Event('destaq:adicionar-video')) }
      // duplicar o projeto inteiro ainda não existe: só o que está escolhido na linha do tempo
      case 'duplicar': {
        const i = itemEscolhido
        if (!i || i.inteiro || i.papel || /projeto|v[ií]deo/i.test(b.rotulo ?? '')) return null
        return { rotulo: 'Duplicar o escolhido', icone: CopyPlus, fazer: () => porEEscolher(ed, { op: 'item.copiar', id: i.id, video: i.video, inicio: i.fim }) }
      }
      case 'limpar_pedidos': return aplicados.length ? { rotulo: 'Desfazer todos os pedidos', icone: Eraser, fazer: () => void limpar() } : null
      case 'apagar_projeto': return { rotulo: 'Apagar o projeto', icone: Trash2, fazer: () => void apagar() }
      // a pessoa arrasta uma caixa na prévia; quem recebe põe o borrão ali (previa/)
      case 'borrar': return temVideo ? { rotulo: 'Marcar no vídeo', icone: Grid2x2X, repete: true, fazer: () => { relogio.pausar(); ed.abrirLinha(false); setTimeout(pedirArea, 60) } } : null
      case 'mirar': {
        const z = zoom()
        return z ? { rotulo: 'Escolher o ponto', icone: Crosshair, repete: true, fazer: () => { ed.irPara(z.video, z.inicio, { antes: -Math.min(0.3, (z.fim - z.inicio) / 2) }); naPrevia('destaq:mirar-zoom', { tipo: 'item', id: z.id }) } } : null
      }
      case 'mover_imagem': return temVideo ? { rotulo: 'Mover a imagem', icone: Move, repete: true, fazer: () => { const a = ed.agulha(); if (a) naPrevia('destaq:mover-imagem', { tipo: 'trecho', id: a.trecho }); else toast.erro('Não há vídeo neste ponto.') } } : null
      case 'narracao': return temVideo ? { rotulo: 'Pôr a narração', icone: Mic, repete: true, fazer: () => colocar('narracao') } : null
      case 'ouvir_de_novo': return semOuvir(projeto, preparo).length ? { rotulo: 'Ouvir de novo', icone: Ear, fazer: ouvirDeNovo } : null
      default: return null
    }
  }
}
/** "tira a palavra café do vídeo" → "café": o começo do que vem depois de "palavra" (ou de "risca") que existe na fala. */
function palavraDita(frase: string, fala: ReturnType<typeof useEditor>['fala']): string {
  const limpa = (t: string) => t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^\p{L}\p{N}\s]/gu, '').trim()
  const ditas = Object.values(fala ?? {}).map((v) => ` ${v.frases.flatMap((f) => f.palavras).map((p) => limpa(p[2])).join(' ')} `)
  const ws = (/(?:\bpalavras?|\brisca[r]?(?: a| o)?)\s+(.+)$/i.exec(frase)?.[1] ?? '').split(/\s+/).filter((w) => limpa(w))
  for (let k = ws.length; k > 0; k--) if (ditas.some((d) => d.includes(` ${ws.slice(0, k).map(limpa).join(' ')} `))) return ws.slice(0, k).join(' ').replace(/^["'“]+|["'”.,!?]+$/g, '')
  return ''
}
/** fala da câmera: a da narração gravada é só para ler, sem riscar nem pausas */
const temFala = (f: ReturnType<typeof useEditor>['fala'], p: Projeto) => p.videos.some((v) => (f?.[v.id]?.frases.length ?? 0) > 0)

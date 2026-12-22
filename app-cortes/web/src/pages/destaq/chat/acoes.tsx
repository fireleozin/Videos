// O que cada botão de um cartão do chat faz com o que a tela já tem. Botão que o app mandou e a tela não conhece, ou que
// agora não teria o que fazer, simplesmente não aparece.
import { useNavigate } from 'react-router-dom'
import {
  CalendarClock, CopyPlus, Eraser, Eye, FileVideo, Film, FolderOpen, MapPin, Music2, Pause, Redo2, Strikethrough, TextSelect, Trash2, Type, Undo2, Volume2, WandSparkles, ZoomIn,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { apiDestaq } from '../../../api/destaq'
import type { BotaoChat, Op, Projeto } from '../../../api/tiposDestaq'
import { useToast } from '../../../components/Toast'
import { useConfirmar } from '../../../components/ui'
import { DUR_PADRAO } from '../../../lib/destaq/ops.ts'
import { useEditor } from '../editor'
import { plural } from '../nomes'
import { naAgulha, porEEscolher } from '../paineis/comum'
import { EFEITOS, opDoEfeito } from '../paineis/Efeitos'
import { pedirArquivo } from '../TrazerArquivo'

export interface Acao {
  rotulo: string; icone: LucideIcon
  fazer: () => void
  /** continua valendo depois do clique, mesmo sendo de um tipo que se responde uma vez só */
  repete?: boolean
  /** false = aparece apagado (Desfazer sem nada para desfazer) */
  pode?: boolean
}
/** Botões que têm lugar próprio no cartão: a frase de exemplo, o pedido à IA e "não é placa / não é dado". */
export const PROPRIOS = ['exemplo', 'ia', 'nao_e_placa', 'nao_e_dado']
export const idDoBotao = (b: BotaoChat) => (b.id.startsWith('exemplo:') ? 'exemplo' : b.id)
/** O rótulo É a frase a mandar (o jeito antigo trazia a frase no id). */
export const fraseDoExemplo = (b: BotaoChat) => (b.id.startsWith('exemplo:') ? b.id.slice(8) : b.rotulo ?? '').trim()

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
  desfazer: 'Desfeito.', refazer: 'Refeito.', gerar: 'Abri o Gerar vídeo.', ver: 'Preparando os 10 segundos.', sugerir: 'As ideias estão logo abaixo.', publicar: 'Abri o Publicar.', voz_alta: 'Aumentei o som da fala.',
}

export function useAcoes({ responderAqui }: { responderAqui?: (opcao: string) => void }): (b: BotaoChat) => Acao | null {
  const ed = useEditor()
  const { projeto, controle, podeDesfazer, podeRefazer, verMomento, relogio, edl, largura, itemEscolhido, fala, render } = ed
  const nav = useNavigate()
  const toast = useToast()
  const confirmar = useConfirmar()
  const temVideo = edl.total_final > 0

  const abrirFala = () => { relogio.pausar(); ed.abrirLinha(false); ed.setAba('fala') }
  // no celular abre a linha do tempo junto: é nela que se vê onde a música entrou
  const colocar = (tela: 'musica') => {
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

  return (b) => {
    switch (b.id) {
      case 'desfazer': return { rotulo: 'Desfazer', icone: Undo2, pode: podeDesfazer, fazer: () => controle.desfazer() }
      case 'refazer': return { rotulo: 'Refazer', icone: Redo2, pode: podeRefazer, fazer: () => controle.refazer() }
      case 'gerar': return { rotulo: 'Gerar vídeo', icone: Film, fazer: () => window.dispatchEvent(new Event('destaq:gerar')) }
      case 'ver':
        if (render?.estado === 'pronto' && /v[ií]deo/i.test(b.rotulo ?? '')) return { rotulo: 'Ver o vídeo', icone: Film, repete: true, fazer: () => window.dispatchEvent(new Event('destaq:gerar')) }
        return temVideo ? { rotulo: 'Ver este momento', icone: Eye, fazer: verMomento } : null
      case 'sugerir': return { rotulo: 'Sugerir pra mim', icone: WandSparkles, fazer: () => void controle.sugerir().catch((e) => toast.erro(e)) }
      case 'publicar': return { rotulo: 'Ir para Publicar', icone: CalendarClock, fazer: () => nav(render?.estado === 'pronto' || projeto.rev_gerada !== null ? `/publicar?lote=${encodeURIComponent(projeto.id)}&item=E1` : '/publicar') }
      // só vale num pedido que está esperando resposta
      case 'aqui': return responderAqui && temVideo ? { rotulo: 'Pôr no ponto atual', icone: MapPin, fazer: () => { const a = ed.agulha(); if (a) responderAqui(`aqui:${a.video}:${a.s.toFixed(3)}`) } } : null
      case 'musica': return temVideo ? { rotulo: 'Escolher uma música', icone: Music2, fazer: () => colocar('musica') } : null
      case 'enviar': return temVideo ? { rotulo: 'Escolher do computador', icone: FolderOpen, fazer: pedirArquivo } : null
      case 'texto': return temVideo ? { rotulo: 'Escrever aqui', icone: Type, fazer: () => naHora((a) => ({ op: 'texto.inserir', ...a, fim: a.inicio + DUR_PADRAO.texto, texto: 'Seu texto' })) } : null
      case 'zoom': return temVideo ? { rotulo: 'Zoom aqui', icone: ZoomIn, fazer: () => naHora((a) => opDoEfeito(EFEITOS.find((x) => x.id === 'zoom')!, a)) } : null
      case 'pausas': return temFala(fala, projeto) ? { rotulo: 'Ver as pausas', icone: Pause, fazer: abrirFala } : null
      case 'palavra': return temFala(fala, projeto) ? { rotulo: 'Tocar na palavra', icone: TextSelect, fazer: abrirFala } : null
      case 'riscar': return temFala(fala, projeto) ? { rotulo: 'Riscar na fala', icone: Strikethrough, fazer: abrirFala } : null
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
      // "borrar" espera a tela saber marcar um rosto no vídeo
      default: return null
    }
  }
}
/** fala da câmera: a da narração gravada é só para ler, sem riscar nem pausas */
const temFala = (f: ReturnType<typeof useEditor>['fala'], p: Projeto) => p.videos.some((v) => (f?.[v.id]?.frases.length ?? 0) > 0)

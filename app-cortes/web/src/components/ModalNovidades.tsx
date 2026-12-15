import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, AudioWaveform, Captions, FileAudio, Music2, EyeOff, Images, Layers, PartyPopper, ShieldCheck, Split, SpellCheck2, Target, Type, Wand2, Smartphone } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { api } from '../api/client'
import { useApp } from '../lib/contexto'
import { gravarGuardado, lerGuardado } from '../lib/guardado'
import { Botao, Modal } from './ui'

/** Versão cujas novidades esta janela mostra. */
export const VERSAO_NOVIDADES = '1.4.0'
const CHAVE = 'novidades-vistas'
const EVENTO = 'estudio:abrir-novidades'

/** Abre a janela de novidades (usado pelo sino). */
export const abrirNovidades = () => window.dispatchEvent(new Event(EVENTO))
export const novidadesJaVistas = () => lerGuardado<string>(CHAVE, '') === VERSAO_NOVIDADES

interface Novidade {
  icone: LucideIcon
  titulo: string
  texto: string
  /** para onde "Mostrar onde fica" leva ("revisao" = o lote esperando revisão) */
  onde?: string
}

export const NOVIDADES: Novidade[] = [
  { icone: Wand2, titulo: 'O que o app fez em cada corte', onde: 'revisao',
    texto: 'Na revisão, cada corte conta o que o app tirou (repetições), escondeu (endereço com bipe) e enfeitou. Tudo dá para desfazer.' },
  { icone: Layers, titulo: 'Mais sugestões', onde: 'revisao',
    texto: 'Além dos 5 cortes, até 15 ideias com nota e motivo no fim da revisão. O que fala da vida de outra pessoa (salário, aluguel…) só fica aqui e pede autorização.' },
  { icone: Split, titulo: 'Histórias em 2 partes e arco do dia', onde: 'revisao',
    texto: 'Quando uma história não cabe num corte, vira Parte 1/2 (o vídeo mostra “PARTE 1”), e o app avisa se uma parte ficar de fora. Um corte pode contar o dia todo (meta → corridas → resultado) com o horário.' },
  { icone: EyeOff, titulo: 'Nomes com bipe e cena encenada', onde: '/estudio',
    texto: 'O app ouve nomes de outras pessoas na fala e põe bipe. Nas novelinhas com amigos, ligue “Cena encenada” no Estúdio; endereço, telefone, CPF e placa continuam escondidos.' },
  { icone: Target, titulo: 'Série do canal e meta do ano', onde: '/configuracoes?aba=canal#serie',
    texto: 'Selo “DIA 12 · META 30K” no vídeo (desligado até você ligar) e “Quanto você fez hoje?” na tela Hoje.' },
  { icone: Captions, titulo: 'Legenda nova no canal do Danilo: Revelar', onde: '/aparencia?aba=legenda',
    texto: 'O canal do Danilo passa a usar a legenda “Revelar”. Se você já tinha escolhido outro estilo, ele continua; para mudar, escolha em Estilo dos vídeos › Legenda.' },
  { icone: Type, titulo: '6 jeitos de mostrar o gancho', onde: '/aparencia?aba=titulo',
    texto: 'Palavra em destaque, fita, pergunta, notícia e outros, com a prévia ao vivo.' },
  { icone: Smartphone, titulo: 'Onde os botões das redes cobrem', onde: '/aparencia?zonas=tiktok',
    texto: 'Na prévia, veja as áreas que o TikTok, o Reels e o Shorts cobrem. O app avisa se a legenda cair embaixo delas.' },
  { icone: Images, titulo: 'Meme e comentário automáticos', onde: '/configuracoes?aba=lote#edicao',
    texto: 'Funcionam sem IA: um meme da sua biblioteca e uma frase pronta de narrador por corte (quando o Claude não escreveu comentários). Desligados até você ligar.' },
  { icone: SpellCheck2, titulo: 'Nomes escritos certo', onde: '/configuracoes?aba=canal#nomes',
    texto: 'Uma lista curta de nomes do canal (Comfort, Black, 99…) para a legenda acertar.' },
  { icone: ShieldCheck, titulo: 'Volume igual e cor do celular corrigida',
    texto: 'Todos os vídeos saem com o mesmo volume, e o vídeo do celular novo sai com as cores certas. Não precisa fazer nada.' },
  // 1.5.0 — música e ritmo
  { icone: Music2, titulo: 'Música: livre ou do YouTube', onde: '/musica',
    texto: 'Nova tela Música: busque pelo nome no YouTube, ouça 20 s e baixe só o áudio (com aviso de risco de strike), ou use as músicas livres da Biblioteca de Áudio do YouTube e do Pixabay. Na revisão, escolha a música do lote e de cada corte; a voz fica sempre por cima.' },
  { icone: AudioWaveform, titulo: 'Cortar no ritmo', onde: 'revisao',
    texto: 'O app mede a batida (BPM) de cada música. Ligando “Cortar no ritmo” na Música do lote, as trocas de cena, os pop-ups e o zoom caem na batida. Vem desligado.' },
  { icone: FileAudio, titulo: 'Só o áudio em MP3',
    texto: 'Nos vídeos prontos, o botão “Áudio MP3” salva o som do corte na pasta de áudios do app, no D:.' },
]

/** "Novidades da versão 1.4.0": abre sozinha uma vez, na primeira abertura depois de atualizar (quem já usava o app),
 *  e fica guardada no sino. */
export function ModalNovidades() {
  const { sistema } = useApp()
  const nav = useNavigate()
  const [aberto, setAberto] = useState(false)

  useEffect(() => {
    const f = () => setAberto(true)
    window.addEventListener(EVENTO, f)
    return () => window.removeEventListener(EVENTO, f)
  }, [])

  // primeira abertura nesta versão: só para quem já tinha lotes (quem acabou de instalar vê os Primeiros passos)
  useEffect(() => {
    if (!sistema?.versao || novidadesJaVistas()) return
    if (!sistema.versao.startsWith(VERSAO_NOVIDADES.split('.').slice(0, 2).join('.'))) return
    let vivo = true
    api.lotes().then((l) => { if (vivo && l.length) setAberto(true) }).catch(() => {})
    return () => { vivo = false }
  }, [sistema?.versao])

  function fechar() {
    gravarGuardado(CHAVE, VERSAO_NOVIDADES)
    setAberto(false)
  }

  async function mostrar(onde: string) {
    fechar()
    if (onde !== 'revisao') { nav(onde); return }
    try {
      const l = (await api.lotes()).find((x) => x.etapa === 'revisao' && x.modo === 'cortes')
      nav(l ? `/lotes/${encodeURIComponent(l.id)}` : '/lotes')
    } catch {
      nav('/lotes')
    }
  }

  return (
    <Modal aberto={aberto} fechar={fechar} largura="max-w-[760px]" titulo={<span className="flex items-center gap-2"><PartyPopper className="h-4 w-4 text-primario-claro" />Novidades da versão {VERSAO_NOVIDADES}</span>}>
      <p className="-mt-1 mb-4 text-[14px] leading-6 text-texto2">O app agora faz mais coisas sozinho, e mostra tudo o que fez para você conferir. As novidades ficam guardadas no sino, lá em cima.</p>
      <ul className="grid grid-cols-2 gap-3">
        {NOVIDADES.map((n) => (
          <li key={n.titulo} className="flex flex-col rounded-xl border border-linha bg-painel2/50 p-3.5">
            <span className="flex items-center gap-2 text-[14px] font-semibold text-texto"><n.icone className="h-4 w-4 shrink-0 text-primario-claro" aria-hidden />{n.titulo}</span>
            <span className="mt-1 flex-1 text-[13px] leading-5 text-texto2">{n.texto}</span>
            {n.onde && (
              <button type="button" onClick={() => mostrar(n.onde!)}
                className="-mb-1 -ml-2 mt-1.5 inline-flex h-8 w-fit items-center gap-1 rounded-lg px-2 text-[13px] font-medium text-primario-claro hover:bg-painel3">
                Mostrar onde fica<ArrowRight className="h-3.5 w-3.5" />
              </button>
            )}
          </li>
        ))}
      </ul>
      <div className="mt-5 flex justify-end">
        <Botao variante="primario" onClick={fechar}>Entendi</Botao>
      </div>
    </Modal>
  )
}

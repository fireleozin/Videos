import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, AudioWaveform, Captions, Clapperboard, FileAudio, Link2, Mic, Music2, EyeOff, Images, Layers, PartyPopper, ShieldCheck, Split, SpellCheck2, Target, Type, Wand2, Smartphone } from 'lucide-react'
import { Camera, Film, ImagePlus, Scissors, Sparkles } from 'lucide-react'
import { CalendarClock, CircleDollarSign, HardDriveDownload, LifeBuoy, MessageSquarePlus, MessageSquareText, Package, Palette, QrCode } from 'lucide-react'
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
    texto: 'O app mede o ritmo (batidas por minuto) de cada música. Ligando “Cortar no ritmo” na Música do lote, as trocas de cena, os pop-ups e o zoom caem na batida. Vem desligado.' },
  { icone: FileAudio, titulo: 'Só o áudio em MP3',
    texto: 'Nos vídeos prontos, o botão “Áudio MP3” salva o som do corte na pasta de áudios do app, no D:.' },
  // 1.5.0 — efeitos prontos, animações e logo
  { icone: Sparkles, titulo: 'Efeitos prontos', onde: '/efeitos',
    texto: 'Sons, overlays, transições e elementos grátis com licença para canal monetizado (Mixkit e Freesound CC0), com licença e crédito de cada um. Você baixa só o que for usar; cada arquivo é conferido (é mídia de verdade, site oficial, antivírus) antes de entrar. Dá para importar o seu pack (.zip ou pasta).' },
  { icone: Wand2, titulo: 'Animações do próprio app', onde: 'revisao',
    texto: '“R$ subindo”, seta, círculo, “curte e segue”, sininho e moldura REC, sem licença de terceiros. Na revisão, em Mais ajustes › Efeitos prontos e animações, escolha o efeito e quando entra (no tempo ou automático).' },
  { icone: ImagePlus, titulo: 'Logo própria', onde: '/aparencia?aba=identidade',
    texto: 'Envie o PNG da logo e escolha o canto, o tamanho (até 18% da largura) e a opacidade. Ela entra depois do gancho. Vem desligada.' },
  // 1.4.1 — narração gravada à parte e tipo do vídeo
  { icone: Mic, titulo: 'Narração por cima do vídeo', onde: '/estudio',
    texto: 'Na Edição completa, escolha “Narração por cima” e o áudio que você gravou à parte (ex.: .m4a do celular). O app ouve os dois, encaixa cada fala na cena certa e mistura: a narração na frente e o som do vídeo baixinho por baixo (nunca some).' },
  { icone: Clapperboard, titulo: 'Tipo do vídeo: conversa, vlog ou já montado', onde: '/estudio',
    texto: 'O app sugere o tipo (com o motivo) e você confirma: Conversa (só as falas, como sempre), Vlog (falas + cenas curtas sem fala) ou, com narração, Já montado, Gravação bruta e Misto. Dá para trocar na revisão sem esperar ouvir de novo.' },
  { icone: Captions, titulo: 'Legenda “Só letra branca”', onde: '/aparencia?aba=legenda',
    texto: 'Letra branca grande, em caixa alta e sem tarja, do jeito que foi falado; cada palavra aparece quando é dita. Na narração, palavrão ganha bipe e as placas de carro são desfocadas.' },
  { icone: Link2, titulo: 'Link do Google Drive', onde: '/baixar',
    texto: 'Em Baixar mídia, cole o link de um arquivo do Drive (vídeo ou áudio) compartilhado como “Qualquer pessoa com o link”. O app baixa com o nome original e confere se é mídia de verdade.' },
  // 1.6.0 — editor do corte
  { icone: Film, titulo: 'Editor do corte', onde: 'revisao',
    texto: 'No cartão do corte, “Editar”: arraste o começo e o fim vendo a onda do som (até 15 s para cada lado, com “Voltar ao original”) e ponha efeitos numa linha do tempo: câmera lenta ou acelerado, replay, congelar, zoom de impacto, tremor, transição entre trechos e efeitos prontos. Nada mexe no vídeo original; a prévia mostra como fica.' },
  { icone: Scissors, titulo: 'Meus trechos: corte feito à mão', onde: 'revisao',
    texto: 'No fim da revisão, “Criar um corte à mão”: marque o início e o fim dos pedaços (de até 5 vídeos) e o app monta o corte com legenda, bipes e horário, sem IA. Ótimo para as novelinhas.' },
  { icone: EyeOff, titulo: 'Desfocar uma área e as placas', onde: 'revisao',
    texto: 'Em Editar › Desfoque, arraste no quadro para desfocar a tela do app de corrida, uma placa ou um rosto sem autorização. “Desfocar placas sozinho” procura placas e mostra as caixas para você conferir (vem desligado). E o lembrete: o passageiro autorizou?' },
  { icone: Camera, titulo: 'Vistas da GoPro', onde: 'revisao',
    texto: 'Na revisão, “Vistas”: escolha uma vez o recorte em pé da estrada e do interior. Nas cenas sem ninguém na câmera, o app usa o seu recorte no lugar do vídeo inteiro com fundo desfocado.' },
  { icone: Mic, titulo: 'Clonar voz', onde: '/voz',
    texto: 'Grave 10 a 30 s da sua voz (com a sua autorização marcada) e o app fala qualquer texto com ela: para consertar uma palavra errada, repetir uma frase ou narrar um vlog. Grátis no seu PC (modelo aberto, uns 5 GB) ou pela ElevenLabs com a sua conta/chave (pago). O aviso de IA entra sozinho na descrição.' },
  // 1.4.1 — uso do dia a dia
  { icone: CalendarClock, titulo: 'Sobras e horários repetidos', onde: '/',
    texto: 'A tela Hoje avisa os vídeos que sobraram de dias anteriores e os lotes que caíram no mesmo horário, e agenda tudo no próximo dia livre com um clique. Na hora de cada post aparece a faixa “Hora de postar” com o texto pronto (e, se quiser, um aviso do Windows).' },
  { icone: HardDriveDownload, titulo: 'Exportar vários vídeos', onde: '/cortes',
    texto: 'Em Meus cortes, “Selecionar” marca vários vídeos e “Exportar” copia para uma pasta ou pen drive, com o progresso e um .txt com a legenda de cada um.' },
  { icone: QrCode, titulo: 'Vídeo direto no celular', onde: '/cortes',
    texto: '“Mandar para o celular” mostra um QR: aponte a câmera e baixe pelo Wi-Fi de casa. O link só funciona enquanto a janela está aberta.' },
  { icone: MessageSquarePlus, titulo: 'Comentário para fixar e resultado do post', onde: '/publicar',
    texto: 'Junto do título e das hashtags vem um comentário para fixar (“chuta aí quanto eu fiz”). Uns 2 dias depois, a tela Hoje pede as views e curtidas de cada post.' },
  { icone: MessageSquareText, titulo: 'Pedido para este vídeo (com o Claude)', onde: '/estudio',
    texto: 'No Estúdio, escreva ou fale (microfone) o que quer: “foque nas corridas da noite”, “mais engraçado”. Na revisão, “Refazer com outro pedido” refaz só a escolha.' },
  { icone: CircleDollarSign, titulo: 'Conferir os valores em R$', onde: 'revisao',
    texto: 'Na revisão, cada corte mostra os valores que vão virar pop-up. Dá para corrigir o que o app ouviu errado ou tirar. Na tela Hoje: “O app ouviu R$ 412 no fechamento. Usar?”.' },
  { icone: Sparkles, titulo: 'HiLight da GoPro e “marca essa”', onde: 'revisao',
    texto: 'Apertou o botão HiLight da GoPro ou falou “marca essa” na hora? O app dá preferência a esse momento na escolha, mesmo sem IA.' },
  { icone: Package, titulo: 'Levar o canal para outro PC', onde: '/configuracoes?aba=canal#pacote',
    texto: 'Exporte o canal (regras, referências, nomes, estilo, foto e a meta) e importe no PC do Danilo. Os dias da meta se juntam; senhas e chaves nunca vão.' },
  { icone: Palette, titulo: 'Estilo dos vídeos por canal', onde: '/aparencia',
    texto: 'Cada canal pode ter o próprio estilo. Quem não mudar continua com o estilo de antes.' },
  { icone: LifeBuoy, titulo: 'Ajuda: diagnóstico e problemas',
    texto: 'No rodapé do menu: “Copiar diagnóstico” e “Relatar problema” juntam a versão, a placa de vídeo, o disco e os últimos erros, sem chaves nem nomes. A previsão de tempo agora aprende com este PC.' },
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

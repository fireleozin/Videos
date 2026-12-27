import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, AudioWaveform, Captions, Clapperboard, FileAudio, Link2, Mic, Music2, EyeOff, Images, Layers, PartyPopper, ShieldCheck, Split, SpellCheck2, Target, Type, Wand2, Smartphone } from 'lucide-react'
import { AlertCircle, Camera, Film, ImagePlus, Scissors, Sparkles } from 'lucide-react'
import { CalendarClock, CircleDollarSign, HardDriveDownload, LifeBuoy, MessageSquarePlus, MessageSquareText, Package, Palette, QrCode } from 'lucide-react'
import { AudioLines, Clock, Sun, FolderOpen, Gauge, KeyRound, ListOrdered, Moon, Phone, Pin, Power, RefreshCw, Search, SlidersHorizontal, Tv } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { api } from '../api/client'
import { useApp, useCanais } from '../lib/contexto'
import { gravarGuardado, lerGuardado } from '../lib/guardado'
import { Botao, Modal } from './ui'
import { cx } from '../lib/formato'
import { IconeAntigo, IconeDestaq, LogoDestaq, SLOGAN } from './LogoDestaq'

/** Versões com novidades, em ordem. A janela abre sozinha quando o app passa para uma versão mais nova que a última vista. */
export const VERSOES_NOVIDADES = ['1.4.0', '1.4.1', '1.5.0', '1.6.0', '1.6.1', '1.6.2', '1.6.3', '1.7.0', '1.7.1', '1.7.2', '1.7.3', '1.7.4', '1.7.5', '1.7.6', '1.7.7', '1.7.8', '1.7.9', '1.8.0', '1.8.1', '1.8.2', '1.8.3'] as const
type VersaoNovidade = (typeof VERSOES_NOVIDADES)[number]
/** A versão mais nova com novidades. */
export const VERSAO_NOVIDADES: VersaoNovidade = VERSOES_NOVIDADES[VERSOES_NOVIDADES.length - 1]
/** guarda a ÚLTIMA versão cujas novidades a pessoa viu (ex.: "1.4.0") */
const CHAVE = 'novidades-vistas'
const EVENTO = 'estudio:abrir-novidades'

/** "1.10.0" > "1.9.2" (compara número a número). */
export function compararVersao(a: string, b: string): number {
  const pa = a.split('.').map((x) => parseInt(x, 10) || 0), pb = b.split('.').map((x) => parseInt(x, 10) || 0)
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) if ((pa[i] ?? 0) !== (pb[i] ?? 0)) return (pa[i] ?? 0) - (pb[i] ?? 0)
  return 0
}
const ultimaVista = () => lerGuardado<string>(CHAVE, '')
/** A versão de novidades que vale para este app (a mais nova que não passa da versão instalada). */
export function versaoDasNovidades(versaoApp?: string | null): VersaoNovidade {
  if (!versaoApp) return VERSAO_NOVIDADES
  const ok = VERSOES_NOVIDADES.filter((v) => compararVersao(v, versaoApp) <= 0)
  return ok[ok.length - 1] ?? VERSOES_NOVIDADES[0]
}

/** Abre a janela de novidades (usado pelo sino). */
export const abrirNovidades = () => window.dispatchEvent(new Event(EVENTO))
export const novidadesJaVistas = (versaoApp?: string | null) => {
  const u = ultimaVista()
  return !!u && compararVersao(u, versaoDasNovidades(versaoApp)) >= 0
}

interface Novidade {
  versao: VersaoNovidade
  icone: LucideIcon
  titulo: string
  texto: string
  /** para onde "Mostrar onde fica" leva ("revisao" = o lote esperando revisão) */
  onde?: string
  /** 1.7.0: mostra o ícone antigo → o novo (para achar o que desafixar e o que fixar) */
  icones?: boolean
  /** 1.7.2: frase a mais só quando o PC tem o canal antigo "danilo" */
  textoDanilo?: string
  /** 1.7.2: só para quem já usava o app antes desta versão (em instalação nova não há canais antigos) */
  soPcAntigo?: boolean
  /** 1.7.3: frase a mais só para quem atualizou de uma versão anterior (não aparece em instalação nova desta versão) */
  textoPcAntigo?: string
}

/** Os 5 cartões grandes do topo: o que muda no dia de vocês. */
const DESTAQUES: Novidade[] = [
  { versao: '1.6.1', icone: Smartphone, titulo: 'Versão curta para Reels, TikTok e Shorts', onde: '/estudio',
    texto: 'Na Edição completa, escolha para onde vai: YouTube, Reels/TikTok/Shorts (até 2:59) ou os dois. O app tira as frases mais fracas (bordões, silêncios, desvios), nunca a abertura, os valores nem o fechamento, e você devolve o que quiser na revisão.' },
  { versao: '1.4.1', icone: Mic, titulo: 'Narração por cima', onde: '/estudio',
    texto: 'Grave a narração à parte (no celular) e escolha “Narração por cima” na Edição completa: o app encaixa cada fala na cena certa e põe o som do vídeo baixinho por baixo.' },
  { versao: '1.4.1', icone: ShieldCheck, titulo: 'Bipe no palavrão e placas desfocadas', onde: '/configuracoes?aba=canal#privacidade',
    texto: 'No canal do Danilo, palavrão ganha bipe (a legenda mostra C*RALHO) e as placas de carro saem desfocadas desde o primeiro quadro, em cortes e na edição. Cada canal escolhe o seu.' },
  { versao: '1.6.0', icone: Scissors, titulo: 'Corte à mão: Meus trechos', onde: 'revisao',
    texto: 'Na revisão, “Meus trechos”: marque o começo e o fim dos pedaços que você quer (de até 5 vídeos) e o app monta o corte com legenda e bipes, sem IA.' },
  { versao: '1.4.1', icone: QrCode, titulo: 'Mandar o dia para o celular', onde: '/publicar',
    texto: 'Um QR só com os vídeos prontos do dia. No celular, cada vídeo tem “Baixar” e o título, a descrição, as hashtags e o comentário para fixar com “Copiar”.' },
  { versao: '1.5.0', icone: Music2, titulo: 'Música e efeitos', onde: '/musica',
    texto: 'Busque música no YouTube ou use as livres, corte no ritmo, e ponha efeitos prontos e animações (“R$ subindo”, sininho…) no editor de cada corte.' },
]

/** 1.7.0: a troca de nome aparece como um destaque à parte, com a logo grande. */
const VERSAO_NOME_NOVO: VersaoNovidade = '1.7.0'

export const NOVIDADES: Novidade[] = [
  // 1.8.3 — entrar nas contas
  { versao: '1.8.3', icone: HardDriveDownload, titulo: 'O site pediu login? Entre pelo app', onde: '/baixar',
    texto: 'Quando o YouTube ou o Instagram pedir login, o próprio erro tem o botão “Entrar e tentar de novo”. O app não vê a sua senha e não posta nada.' },
  // 1.8.2 — duração e quantidade de verdade
  { versao: '1.8.2', icone: Scissors, titulo: 'A duração que você escolhe vale', onde: '/estudio',
    texto: 'Pediu cortes de 90 segundos? Eles saem perto disso, com o contexto e o desfecho. Mais curto, só se o assunto não render.' },
  { versao: '1.8.2', icone: Film, titulo: 'Mais cortes em vídeo curto',
    texto: 'Um vídeo de poucos minutos não para mais no primeiro corte: o app procura no vídeo inteiro e traz mais opções para você escolher.' },
  { versao: '1.8.2', icone: Camera, titulo: 'Tela de celular não é placa',
    texto: 'O desfoque de placas erra muito menos com a tela do celular e com o painel, e o borrão ficou do tamanho da placa.' },
  // 1.8.1 — claro ou escuro
  { versao: '1.8.1', icone: Sun, titulo: 'Modo claro e modo escuro', onde: '/configuracoes?aba=sistema#app',
    texto: 'O sol (ou a lua) ao lado do sino troca o app inteiro num clique. Em Configurações dá para deixar igual ao Windows.' },
  { versao: '1.8.1', icone: Film, titulo: 'Escolher só alguns vídeos', onde: '/estudio',
    texto: 'No Estúdio, “Escolher vídeos” abre uma janela que mostra os arquivos: pegue um só para testar, ou vários de uma vez.' },
  { versao: '1.8.1', icone: AlertCircle, titulo: 'O erro não some mais',
    texto: 'Quando algo dá errado, a mensagem fica guardada no “!” ao lado do sino até você tirar. Dá para copiar e mandar para quem ajuda.' },
  { versao: '1.8.1', icone: Sparkles, titulo: 'Cartão e plim na narração',
    texto: 'Quando a narração diz um valor, aparece o cartão com o plim. Dá para desligar em cada vídeo. No “Só juntar os vídeos” é uma opção, desligada de fábrica.' },
  // 1.8.0 — Biblioteca
  { versao: '1.8.0', icone: HardDriveDownload, titulo: 'Biblioteca: tudo num lugar só', onde: '/biblioteca',
    texto: 'Vídeos e áudios baixados, músicas, memes, efeitos e vozes, do maior para o menor. Ouça, veja, mostre na pasta ou apague.' },
  { versao: '1.8.0', icone: Pin, titulo: 'Guardar', onde: '/biblioteca',
    texto: 'Cada item avisa se um lote usa e em quantos dias some. Clique no alfinete e a limpeza automática nunca apaga.' },
  { versao: '1.8.0', icone: Power, titulo: 'Fechar fecha de verdade',
    texto: 'O botão “Fechar” e o “Sair” perto do relógio agora fecham a janela junto com o app.' },
  // 1.7.9 — qualidades de verdade
  { versao: '1.7.9', icone: SlidersHorizontal, titulo: 'As qualidades que o vídeo tem', onde: '/baixar',
    texto: 'Cole o link e veja as qualidades daquele vídeo, com o tamanho aproximado. O 4K agora vem em 4K, e o vídeo em pé vem na qualidade pedida.' },
  { versao: '1.7.9', icone: AudioLines, titulo: 'Áudio em MP3, M4A ou WAV', onde: '/baixar',
    texto: 'MP3 toca em tudo, M4A é leve e WAV é para editar som.' },
  // 1.7.8 — baixar em MP3
  { versao: '1.7.8', icone: AudioLines, titulo: 'Baixar vídeo ou só o áudio', onde: '/baixar',
    texto: 'Em Baixar mídia, cole o link e escolha “Vídeo (MP4)” ou “Só o áudio (MP3)”.' },
  { versao: '1.7.8', icone: FolderOpen, titulo: 'Mostrar na pasta', onde: '/baixar',
    texto: 'Cada download e cada música tem um botão que abre a pasta com o arquivo já selecionado.' },
  { versao: '1.7.8', icone: AudioWaveform, titulo: 'Ouvir no app', onde: '/musica',
    texto: 'Um player em Música e em Baixar mídia: arraste para qualquer ponto, volte ou avance 10 segundos.' },
  { versao: '1.7.8', icone: Music2, titulo: 'Ver na biblioteca', onde: '/musica',
    texto: 'Na busca de músicas, o que você já baixou tem um botão que leva direto a ele em “Minhas músicas”.' },
  // 1.7.7 — só juntar os vídeos e uma janela só depois de atualizar
  { versao: '1.7.7', icone: Layers, titulo: 'Só juntar os vídeos', onde: '/estudio',
    texto: 'Na Edição completa, em “Áudio do próprio vídeo”: todos os vídeos inteiros, um depois do outro, com o som deles. Nada é cortado.' },
  { versao: '1.7.7', icone: Clock, titulo: 'Ordenar pela hora da gravação', onde: '/estudio',
    texto: 'Celular e GoPro misturados entram na ordem em que o dia aconteceu, com um clique na lista de vídeos.' },
  { versao: '1.7.7', icone: RefreshCw, titulo: 'Uma janela só depois de atualizar',
    texto: 'A janela antiga fecha sozinha quando a nova aparece.' },
  { versao: '1.7.7', icone: Mic, titulo: 'Gravar a voz no app', onde: '/voz',
    texto: 'O “Gravar agora” do Clonar voz recusava toda gravação como se tivesse 0 segundos. Agora aceita.' },
  // 1.7.6 — Ajuda ao lado do sino e tela de atualização
  { versao: '1.7.6', icone: LifeBuoy, titulo: '“Ajuda” ao lado do sino',
    texto: 'Em qualquer tela: conte o que aconteceu, cole um print e o app monta o arquivo para você mandar por WhatsApp ou e-mail.' },
  { versao: '1.7.6', icone: Pin, titulo: 'Destaq perto do relógio',
    texto: 'O ícone fica na setinha do Windows enquanto o app está aberto, com Abrir e Sair no botão direito. E o “Fechar” do menu ficou vermelho.' },
  { versao: '1.7.6', icone: RefreshCw, titulo: 'Atualização com andamento',
    texto: 'Da próxima atualização em diante, uma tela mostra a etapa e há quanto tempo, e o app volta sozinho.' },
  // 1.7.5 — a revisão começa pelos cortes e o menu ficou curto
  { versao: '1.7.5', icone: Scissors, titulo: 'A revisão abre direto nos cortes', onde: 'revisao',
    texto: 'Música, busca na fala, pedido, selo e corte à mão ficam no botão “Opções do lote”, em cima dos cortes.' },
  { versao: '1.7.5', icone: Layers, titulo: 'Menu mais curto', onde: '/',
    texto: 'Memes, Música, Efeitos prontos, Clonar voz e Referências ficam em “Extras”, no fim do menu. Nada foi removido.' },
  // 1.7.4 — canal novo começa simples (decisão da dona, 21/12); vídeo longo sem IA com título da própria fala
  { versao: '1.7.4', icone: ShieldCheck, titulo: 'Canal novo começa simples', onde: '/configuracoes?aba=canal#privacidade',
    texto: 'Só o nome de outras pessoas já sai com bipe. Placas, bipe no palavrão e rostos: ligue o que quiser em Privacidade.',
    textoDanilo: 'O canal do Danilo continua com as opções dele.' },
  { versao: '1.7.4', icone: Clapperboard, titulo: 'Vídeo longo sem IA com título da sua fala', onde: '/estudio',
    texto: 'Os 3 títulos e a descrição saem do que foi dito no vídeo (ex.: “Como fazer um bolo de cenoura”).',
    textoDanilo: 'No canal do Danilo continuam os de sempre.' },
  { versao: '1.7.4', icone: ShieldCheck, titulo: 'Placa bem perto da câmera', onde: '/configuracoes?aba=canal#privacidade',
    texto: 'Para quem baixou o detector de placas melhor: a placa grande também sai borrada. Sem ele, confira na prévia antes de postar.',
    textoDanilo: 'Vale também no canal do Danilo.',
    textoPcAntigo: 'A primeira geração de cada lote pode demorar um pouco mais.' },
  { versao: '1.7.4', icone: EyeOff, titulo: 'Borrão do rosto mais suave',
    texto: 'A área marcada como rosto continua irreconhecível.',
    textoDanilo: 'Vale também no canal do Danilo.' },
  { versao: '1.7.4', icone: Phone, titulo: 'Telefone dito aos poucos',
    texto: 'O celular falado com o 9 separado (“11 9 8765…”) também ganha bipe.',
    textoDanilo: 'Vale também no canal do Danilo.' },
  // 1.7.3 — placa borrada desde o primeiro quadro, Desafio do canal (antes "Meta do ano") e o Podcast sem roxo
  { versao: '1.7.3', icone: ShieldCheck, titulo: 'Placa borrada desde o primeiro quadro', onde: '/configuracoes?aba=canal#privacidade',
    texto: 'O app volta no vídeo para achar o primeiro quadro em que a placa aparece e borra dali em diante, nos cortes, na edição completa e na narração.',
    textoPcAntigo: 'A primeira geração de cada lote depois de atualizar pode demorar um pouco mais (o app refaz a busca de placas).' },
  { versao: '1.7.3', icone: Target, titulo: 'Desafio do canal (antes “Meta do ano”)', onde: '/configuracoes?aba=canal#serie',
    texto: 'Cada canal pode ter o seu: dias seguidos (DIA 12/100), episódio (EP 5), meta com número (R$, seguidores, kg…) ou texto fixo. Com prazo, no fim o app guarda o resultado e pergunta se começa um novo ciclo.',
    textoDanilo: 'O do Danilo continua igual e continua contando.' },
  { versao: '1.7.3', icone: Palette, titulo: 'Estilo Podcast novo', onde: '/aparencia',
    texto: 'O estilo pronto “Podcast” agora é coral, e a prévia mostra duas pessoas no podcast.',
    textoPcAntigo: 'Quem usava o roxo continua com ele, agora com o nome “Podcast roxo”.' },
  // 1.7.2 — app para qualquer canal; o canal do Danilo continua igual (1.7.4: textos sem "tipo de canal")
  { versao: '1.7.2', icone: Tv, titulo: 'Seus canais, cada um com o seu jeito', onde: '/configuracoes?aba=canal',
    texto: 'O app agora serve para qualquer canal. Em Configurações › Canal › Seus canais dá para criar, renomear, escolher o padrão e apagar.',
    textoDanilo: 'No canal do Danilo nada muda.' },
  { versao: '1.7.2', icone: Type, titulo: 'Nome, @ e regras do lote por canal', onde: '/configuracoes?aba=canal',
    texto: 'Nome e @ no vídeo, tela final e marca d’água agora são de cada canal, assim como os cortes por lote, os longos e os horários (Configurações › Lote e regras).' },
  { versao: '1.7.2', icone: KeyRound, titulo: 'Chaves protegidas e atualização conferida', onde: '/configuracoes?aba=ia#claude',
    texto: 'As chaves da API (Claude e ElevenLabs) ficam protegidas pelo Windows, no D:. E o app só instala uma atualização que tenha a assinatura do Destaq.' },
  { versao: '1.7.2', icone: Layers, titulo: 'Mais sugestões por lote (opcional)', onde: '/configuracoes?aba=lote',
    texto: 'Em Lote e regras, “Mais sugestões por lote” guarda até 20 ideias com nota e motivo, recolhidas no fim da revisão. Vem desligado.' },
  // 1.7.1 — visual novo (letra Sora nos títulos, horários grandes), com as mesmas funções nos mesmos lugares
  { versao: '1.7.1', icone: Palette, titulo: 'Visual novo, tudo no mesmo lugar', onde: '/configuracoes?aba=sistema#app',
    texto: 'Títulos com letra nova e horários grandes (09h, 21h). O menu, os botões e as funções continuam nos mesmos lugares. Quer coral nos botões? Escolha o tema “Brasa” em Configurações › Sistema e atualizações › Cores do app. Em tela pequena o menu fica mais compacto e a versão do app aparece em Ajuda.' },
  { versao: '1.7.1', icone: Layers, titulo: 'Revisar direto do Hoje', onde: '/',
    texto: 'Com lote esperando, o botão “Revisar agora” aparece ao lado do título do Hoje (o “Novo lote” continua no menu e no cartão ao lado). Na revisão, o rodapé mostra quantos cortes você já marcou (ex.: 04/05).' },
  // 1.7.0 — o Estúdio de Cortes agora se chama Destaq (logo e ícone novos)
  { versao: '1.7.0', icone: Sparkles, titulo: 'Atalho com o nome novo',
    texto: 'O atalho da Área de Trabalho e do Menu Iniciar agora se chama “Destaq”, com o ícone novo. O antigo “Estúdio de Cortes” sai sozinho. Na pasta do app, o “Abrir Estudio de Cortes.bat” virou “Abrir Destaq.bat”.' },
  { versao: '1.7.0', icone: Pin, titulo: 'Ícone fixado na barra de tarefas', icones: true,
    texto: 'Se o ícone antigo ficou fixado na barra de tarefas, desafixe e fixe de novo: clique com o botão direito no ícone antigo › Desafixar da barra de tarefas; abra o Destaq, clique com o botão direito no ícone novo › Fixar na barra de tarefas.' },
  // 1.6.3 — vídeo que não trava, modo seguro, legenda com hora em algarismo, relato com print
  { versao: '1.6.3', icone: ShieldCheck, titulo: 'Vídeo com placa não trava mais', onde: 'revisao',
    texto: 'O desfoque das placas usa bem menos memória e agora cobre a placa inteira, desde o primeiro momento em que ela aparece. A cor dos vídeos HDR ficou mais parecida com a do celular.' },
  { versao: '1.6.3', icone: Type, titulo: 'Hora e números em algarismo', onde: '/configuracoes?aba=canal#legenda-canal',
    texto: 'A legenda escreve “às 11:30” e “3 corridas” em vez de por extenso. Já vem ligado no canal do Danilo e vale também para vídeos gerados de novo; desligue em Configurações › Canal › Legenda do canal.' },
  { versao: '1.6.3', icone: LifeBuoy, titulo: 'Gerar no modo seguro', onde: 'revisao',
    texto: 'Se a montagem travar ou ficar lenta demais, o app avisa e oferece “Gerar no modo seguro”: mais devagar, só no processador, mantém música, legenda e bipe, mas sai sem memes e efeitos.' },
  { versao: '1.6.3', icone: RefreshCw, titulo: 'Nada se perde no meio do caminho', onde: 'revisao',
    texto: 'Se o PC desligar no meio, o app gera só o que faltou. Se uma nova tentativa não der certo, o vídeo anterior continua valendo.' },
  { versao: '1.6.3', icone: MessageSquarePlus, titulo: 'Relatar problema com print',
    texto: 'Tire o print com Win+Shift+S e cole com Ctrl+V na janela “Relatar problema”; dá para anexar arquivos também. O app junta tudo num .zip para mandar. A narração aceita os áudios do gravador do Android (.3ga, .amr).' },
  { versao: '1.6.3', icone: Gauge, titulo: 'Teste a placa de vídeo de novo', onde: '/configuracoes?aba=sistema#placa',
    texto: 'O app trocou o FFmpeg por uma versão estável. Com nada rodando, faça de novo o teste da placa em Configurações › Sistema (leva alguns minutos).' },
  // 1.6.2 — legenda, busca na fala, capítulos, fila da noite, placa de vídeo
  { versao: '1.6.2', icone: Captions, titulo: 'Aba “Legenda” no editor', onde: 'revisao',
    texto: 'No editor do corte, a aba Legenda mostra as frases acompanhando o vídeo. Troque o texto de uma frase ou palavra só daquele vídeo e gere de novo; dá para salvar também no jeito de falar do canal.' },
  { versao: '1.6.2', icone: Search, titulo: 'Buscar na fala', onde: 'revisao',
    texto: 'Na revisão, em “Opções do lote”, escreva uma palavra ou frase (“Mercedes”, “faturei”) e veja onde ela foi dita. Dá para ouvir o trecho e criar um corte com ele em “Meus trechos”.' },
  { versao: '1.6.2', icone: ListOrdered, titulo: 'Capítulos do YouTube', onde: 'revisao',
    texto: 'O vídeo longo ganha capítulos sozinho (vem ligado), no fim da descrição. Na revisão, renomeie, tire ou desligue.' },
  { versao: '1.6.2', icone: Moon, titulo: 'Analisar e gerar à noite', onde: '/estudio',
    texto: 'No Estúdio, com “Processar à noite”, ligue “E já gerar os vídeos”: de manhã os vídeos estão prontos, com o selo “Aprovado pelo app — confira antes de postar”. Ele nunca aprova sozinho o que pede autorização. A tela Hoje mostra “O que a noite fez”.' },
  { versao: '1.6.2', icone: Power, titulo: 'Fila da noite depois de reiniciar o PC', onde: '/configuracoes?aba=sistema#desempenho',
    texto: 'Se o app ficou fechado (ou o PC reiniciou) na hora da fila, ele pergunta se continua. “Abrir o Destaq quando o Windows ligar” vem desligado: ligue em Configurações › Sistema se quiser.' },
  { versao: '1.6.2', icone: Gauge, titulo: 'Testar minha placa de vídeo', onde: '/configuracoes?aba=sistema#placa',
    texto: 'Em alguns minutos, o app compara o processador com a placa de vídeo (AMD, NVIDIA ou Intel) no desfoque das placas de carro e na exportação, e diz numa frase se vale ligar. Vem desligado.' },
  { versao: '1.6.2', icone: RefreshCw, titulo: 'Atualizar quando terminar e app preso', onde: '/configuracoes?aba=sistema#atualizacoes',
    texto: 'Com vídeo ou fila da noite rodando, “Atualizar” pergunta se pode esperar terminar e atualiza sozinho depois. Se o app antigo ficar preso, o atalho oferece “Fechar o Destaq preso e abrir de novo”.' },
  { versao: '1.6.2', icone: Sparkles, titulo: 'Muda sozinho, não precisa fazer nada',
    texto: 'Miniatura nova sem legenda por cima; legenda que quebra no fim das frases; a música repete no ritmo da batida; e o selo “Cor do celular corrigida” nos vídeos do celular em HDR.' },
  { versao: '1.6.2', icone: SlidersHorizontal, titulo: 'Barra de progresso e 2 opções de música (vêm desligadas)', onde: '/aparencia',
    texto: 'Em Estilo dos vídeos, uma barra de progresso opcional nos cortes de 65 s ou mais. Na narração com música, “Tempo do Os dois” e “Som original mais baixo”. Tudo vem desligado.' },
  // 1.6.1 — destino e versão curta, música na narração
  { versao: '1.6.1', icone: Scissors, titulo: 'O que saiu da versão curta', onde: 'revisao',
    texto: 'Na revisão, “Para onde vai este vídeo” mostra “Versão curta: 2:52 (tirou 1:06)” e a lista do que saiu, com “Devolver”. Se passar de 2:59, o app sugere outro pedaço para tirar. Vídeo deitado vira em pé (9:16) seguindo o rosto.' },
  { versao: '1.6.1', icone: Layers, titulo: 'Os dois: YouTube e Reels de uma vez', onde: '/publicar',
    texto: '“Os dois” gera o vídeo longo (…_youtube.mp4) e o curto (…_reels.mp4), os dois em Prontos, cada um com as suas redes. No Publicar, um vídeo de mais de 3 min marcado para Instagram, TikTok ou Shorts ganha o aviso e o botão “Gerar versão curta”.' },
  { versao: '1.6.1', icone: Music2, titulo: 'Música também na narração por cima', onde: 'revisao',
    texto: 'A música do vídeo agora entra na “Narração por cima”: repete até o fim, abaixa sozinha quando você fala e some devagar no final. Além de Baixo, Médio e Alto, tem o ajuste fino em % (ex.: +30%). O volume final continua o mesmo de sempre.' },
  { versao: '1.6.1', icone: CalendarClock, titulo: 'PC leve e fila da noite', onde: '/configuracoes?aba=sistema',
    texto: 'Em Configurações › Sistema: “PC leve” deixa o computador livre enquanto o app trabalha (uma tarefa por vez, prioridade baixa). “Processar à noite” põe o lote na fila e ele começa sozinho à 01:00 (dá para trocar a hora). Deixe o PC ligado, na tomada e com o app aberto.' },
  { versao: '1.6.1', icone: ShieldCheck, titulo: 'Cor certa do celular e placas mais seguras', onde: '/',
    texto: 'Vídeo do celular em HDR sai com a cor do original em tudo (cortes, edição, narração e miniaturas). A placa é desfocada um pouco antes de aparecer. Se faltar um componente do Windows, a tela Hoje avisa e instala com a sua confirmação.' },
  { versao: '1.4.0', icone: Wand2, titulo: 'O que o app fez em cada corte', onde: 'revisao',
    texto: 'Na revisão, cada corte conta o que o app tirou (repetições), escondeu (endereço com bipe) e enfeitou. Tudo dá para desfazer.' },
  { versao: '1.4.0', icone: Layers, titulo: 'Mais sugestões', onde: 'revisao',
    texto: 'Além dos 5 cortes, até 15 ideias com nota e motivo no fim da revisão. O que fala da vida de outra pessoa (salário, aluguel…) só fica aqui e pede autorização.' },
  { versao: '1.4.0', icone: Split, titulo: 'Histórias em 2 partes e arco do dia', onde: 'revisao',
    texto: 'Quando uma história não cabe num corte, vira Parte 1/2 (o vídeo mostra “PARTE 1”), e o app avisa se uma parte ficar de fora. Um corte pode contar o dia todo (meta → corridas → resultado) com o horário.' },
  { versao: '1.4.0', icone: EyeOff, titulo: 'Nomes com bipe e cena encenada', onde: '/estudio',
    texto: 'O app ouve nomes de outras pessoas na fala e põe bipe. Nas novelinhas com amigos, ligue “Cena encenada” no Estúdio; endereço, telefone, CPF e placa continuam escondidos.' },
  { versao: '1.4.0', icone: Target, titulo: 'Série do canal e meta do ano', onde: '/configuracoes?aba=canal#serie',
    texto: 'Selo “DIA 12 · META 30K” no vídeo (desligado até você ligar) e “Quanto você fez hoje?” na tela Hoje.' },
  { versao: '1.4.0', icone: Captions, titulo: 'Legenda nova no canal do Danilo: Revelar', onde: '/aparencia?aba=legenda',
    texto: 'O canal do Danilo passa a usar a legenda “Revelar”. Se você já tinha escolhido outro estilo, ele continua; para mudar, escolha em Estilo dos vídeos › Legenda.' },
  { versao: '1.4.0', icone: Type, titulo: '6 jeitos de mostrar o gancho', onde: '/aparencia?aba=titulo',
    texto: 'Palavra em destaque, fita, pergunta, notícia e outros, com a prévia ao vivo.' },
  { versao: '1.4.0', icone: Smartphone, titulo: 'Onde os botões das redes cobrem', onde: '/aparencia?zonas=tiktok',
    texto: 'Na prévia, veja as áreas que o TikTok, o Reels e o Shorts cobrem. O app avisa se a legenda cair embaixo delas.' },
  { versao: '1.4.0', icone: Images, titulo: 'Meme e comentário automáticos', onde: '/configuracoes?aba=lote#edicao',
    texto: 'Funcionam sem IA: um meme da sua biblioteca e uma frase pronta de narrador por corte (quando o Claude não escreveu comentários). Desligados até você ligar.' },
  { versao: '1.4.0', icone: SpellCheck2, titulo: 'Nomes escritos certo', onde: '/configuracoes?aba=canal#nomes',
    texto: 'Uma lista curta de nomes do canal (Comfort, Black, 99…) para a legenda acertar.' },
  { versao: '1.4.0', icone: ShieldCheck, titulo: 'Volume igual e cor do celular corrigida',
    texto: 'Todos os vídeos saem com o mesmo volume, e o vídeo do celular novo sai com as cores certas. Não precisa fazer nada.' },
  // 1.5.0 — música e ritmo
  { versao: '1.5.0', icone: Music2, titulo: 'Música: livre ou do YouTube', onde: '/musica',
    texto: 'Nova tela Música: busque pelo nome no YouTube, ouça 20 s e baixe só o áudio (com aviso de risco de strike), ou use as músicas livres da Biblioteca de Áudio do YouTube e do Pixabay. Na revisão, escolha a música do lote e de cada corte; a voz fica sempre por cima.' },
  { versao: '1.5.0', icone: AudioWaveform, titulo: 'Cortar no ritmo', onde: 'revisao',
    texto: 'O app mede o ritmo (batidas por minuto) de cada música. Ligando “Cortar no ritmo” na Música do lote, as trocas de cena, os pop-ups e o zoom caem na batida. Vem desligado.' },
  { versao: '1.5.0', icone: FileAudio, titulo: 'Só o áudio em MP3',
    texto: 'Nos vídeos prontos, o botão “Áudio MP3” salva o som do corte na pasta de áudios do app, no D:.' },
  // 1.5.0 — efeitos prontos, animações e logo
  { versao: '1.5.0', icone: Sparkles, titulo: 'Efeitos prontos', onde: '/efeitos',
    texto: 'Sons, overlays, transições e elementos grátis com licença para canal monetizado (Mixkit e Freesound CC0), com licença e crédito de cada um. Você baixa só o que for usar; cada arquivo é conferido (é mídia de verdade, site oficial, antivírus) antes de entrar. Dá para importar o seu pack (.zip ou pasta).' },
  { versao: '1.5.0', icone: Wand2, titulo: 'Animações do próprio app', onde: 'revisao',
    texto: '“R$ subindo”, seta, círculo, “curte e segue”, sininho e moldura REC, sem licença de terceiros. Na revisão, em Editar › Efeitos, escolha o efeito e quando entra (no tempo ou automático).' },
  { versao: '1.5.0', icone: ImagePlus, titulo: 'Logo própria', onde: '/aparencia?aba=identidade',
    texto: 'Envie o PNG da logo e escolha o canto, o tamanho (até 18% da largura) e a opacidade. Ela entra depois do gancho. Vem desligada.' },
  // 1.4.1 — narração gravada à parte e tipo do vídeo
  { versao: '1.4.1', icone: Mic, titulo: 'Narração por cima do vídeo', onde: '/estudio',
    texto: 'Na Edição completa, escolha “Narração por cima” e o áudio que você gravou à parte (ex.: .m4a do celular). O app ouve os dois, encaixa cada fala na cena certa e mistura: a narração na frente e o som do vídeo baixinho por baixo (nunca some).' },
  { versao: '1.4.1', icone: Clapperboard, titulo: 'Tipo do vídeo: conversa, vlog ou já montado', onde: '/estudio',
    texto: 'O app sugere o tipo (com o motivo) e você confirma: Conversa (só as falas, como sempre), Vlog (falas + cenas curtas sem fala) ou, com narração, Já montado, Gravação bruta e Misto. Dá para trocar na revisão sem esperar ouvir de novo.' },
  { versao: '1.4.1', icone: Captions, titulo: 'Legenda “Só letra branca”', onde: '/aparencia?aba=legenda',
    texto: 'Letra branca grande, em caixa alta e sem tarja, do jeito que foi falado; cada palavra aparece quando é dita. Na narração, palavrão ganha bipe e as placas de carro são desfocadas.' },
  { versao: '1.4.1', icone: Link2, titulo: 'Link do Google Drive', onde: '/baixar',
    texto: 'Em Baixar mídia, cole o link de um arquivo do Drive (vídeo ou áudio) compartilhado como “Qualquer pessoa com o link”. O app baixa com o nome original e confere se é mídia de verdade.' },
  // 1.6.0 — editor do corte
  { versao: '1.6.0', icone: Film, titulo: 'Editor do corte', onde: 'revisao',
    texto: 'No cartão do corte, “Editar”: arraste o começo e o fim vendo a onda do som (até 15 s para cada lado, com “Voltar ao original”) e ponha efeitos numa linha do tempo: câmera lenta ou acelerado, replay, congelar, zoom de impacto, tremor, transição entre trechos e efeitos prontos. Nada mexe no vídeo original; a prévia mostra como fica.' },
  { versao: '1.6.0', icone: Scissors, titulo: 'Meus trechos: corte feito à mão', onde: 'revisao',
    texto: 'No fim da revisão, “Criar um corte à mão”: marque o início e o fim dos pedaços (de até 5 vídeos) e o app monta o corte com legenda, bipes e horário, sem IA. Ótimo para as novelinhas.' },
  { versao: '1.6.0', icone: EyeOff, titulo: 'Desfocar uma área e as placas', onde: 'revisao',
    texto: 'Em Editar › Desfoque, arraste no quadro para desfocar a tela do app de corrida, uma placa ou um rosto sem autorização. “Desfocar placas sozinho” procura placas e mostra as caixas para você conferir (no canal do Danilo, vem ligado). E o lembrete: o passageiro autorizou?' },
  { versao: '1.6.0', icone: Camera, titulo: 'Vistas da GoPro', onde: 'revisao',
    texto: 'Na revisão, “Vistas”: escolha uma vez o recorte em pé da estrada e do interior. Nas cenas sem ninguém na câmera, o app usa o seu recorte no lugar do vídeo inteiro com fundo desfocado.' },
  { versao: '1.6.0', icone: Mic, titulo: 'Clonar voz', onde: '/voz',
    texto: 'Grave 10 a 30 s da sua voz (com a sua autorização marcada) e o app fala qualquer texto com ela: para consertar uma palavra errada, repetir uma frase ou narrar um vlog. Grátis no seu PC (modelo aberto, uns 5 GB) ou pela ElevenLabs com a sua conta/chave (pago). O aviso de IA entra sozinho na descrição.' },
  // 1.4.1 — uso do dia a dia
  { versao: '1.4.1', icone: CalendarClock, titulo: 'Sobras e horários repetidos', onde: '/',
    texto: 'A tela Hoje avisa os vídeos que sobraram de dias anteriores e os lotes que caíram no mesmo horário, e agenda tudo no próximo dia livre com um clique. Na hora de cada post aparece a faixa “Hora de postar” com o texto pronto (e, se quiser, um aviso do Windows).' },
  { versao: '1.4.1', icone: HardDriveDownload, titulo: 'Exportar vários vídeos', onde: '/cortes',
    texto: 'Em Meus cortes, “Selecionar para exportar” marca vários vídeos e “Exportar” copia para uma pasta ou pen drive, com o progresso e um .txt com a legenda de cada um.' },
  { versao: '1.4.1', icone: QrCode, titulo: 'Vídeo direto no celular', onde: '/cortes',
    texto: '“Mandar para o celular” mostra um QR: aponte a câmera e baixe pelo Wi-Fi de casa. O link só funciona enquanto a janela está aberta.' },
  { versao: '1.4.1', icone: MessageSquarePlus, titulo: 'Comentário para fixar e resultado do post', onde: '/publicar',
    texto: 'Junto do título e das hashtags vem um comentário para fixar (“chuta aí quanto eu fiz”). Uns 2 dias depois, a tela Hoje pede as views e curtidas de cada post.' },
  { versao: '1.4.1', icone: MessageSquareText, titulo: 'Pedido para este vídeo (com o Claude)', onde: '/estudio',
    texto: 'No Estúdio, escreva ou fale (microfone) o que quer: “foque nas corridas da noite”, “mais engraçado”. Na revisão, “Refazer com outro pedido” refaz só a escolha.' },
  { versao: '1.4.1', icone: CircleDollarSign, titulo: 'Conferir os valores em R$', onde: 'revisao',
    texto: 'Na revisão, cada corte mostra os valores que vão virar pop-up. Dá para corrigir o que o app ouviu errado ou tirar. Na tela Hoje: “O app ouviu R$ 412 no fechamento. Usar?”.' },
  { versao: '1.4.1', icone: Sparkles, titulo: 'HiLight da GoPro e “marca essa”', onde: 'revisao',
    texto: 'Apertou o botão HiLight da GoPro ou falou “marca essa” na hora? O app dá preferência a esse momento na escolha, mesmo sem IA. Em “Mais sugestões” e em “Meus trechos” aparece “Você marcou aqui”.' },
  { versao: '1.6.0', icone: Camera, titulo: 'Vistas da última vez', onde: 'revisao',
    texto: 'Em “Vistas da GoPro”, “Usar as da última vez” traz o recorte da estrada e do interior que você escolheu no lote anterior do mesmo canal.' },
  { versao: '1.4.1', icone: Package, titulo: 'Levar o canal para outro PC', onde: '/configuracoes?aba=canal#pacote',
    texto: 'Exporte o canal (regras, referências, nomes, estilo, foto e a meta) e importe no PC do Danilo. Os dias da meta se juntam; senhas e chaves nunca vão.' },
  { versao: '1.4.1', icone: Palette, titulo: 'Estilo dos vídeos por canal', onde: '/aparencia',
    texto: 'Cada canal pode ter o próprio estilo. Quem não mudar continua com o estilo de antes.' },
  { versao: '1.4.1', icone: LifeBuoy, titulo: 'Ajuda: diagnóstico e problemas',
    texto: 'No botão “Ajuda”, ao lado do sino: “Copiar diagnóstico” e “Relatar problema” juntam a versão, a placa de vídeo, o disco e os últimos erros, sem chaves nem nomes. A previsão de tempo agora aprende com este PC.' },
]

/** Novidades: abre sozinha uma vez quando o app passa para uma versão nova (para quem já usava o app) e mostra só o
 *  que mudou desde a última versão vista; no topo, 5 cartões grandes do dia a dia; o resto em "Ver tudo". Fica no sino. */
export function ModalNovidades() {
  const { sistema } = useApp()
  const nav = useNavigate()
  const [aberto, setAberto] = useState(false)
  const [tudo, setTudo] = useState(false)
  // a última vista é lida ao abrir (não muda enquanto a janela está aberta)
  const [desde, setDesde] = useState(ultimaVista)
  const versao = versaoDasNovidades(sistema?.versao)
  // 1.7.2: instalação nova não vê o histórico de antes (era do app do Danilo): só da versão instalada em diante
  const instalada = sistema?.versao_instalada || ''
  const canais = useCanais()
  const temDanilo = !!canais.dados?.canais.some((c) => c.id === 'danilo')
  // atualizou de antes desta novidade (instalação nova desta versão não tem o que refazer nem estilo antigo)
  const pcAntigo = (n: Novidade) => !instalada || compararVersao(instalada, n.versao) < 0
  // 1.7.4: um assunto por linha (antes tudo emendava num parágrafo só)
  const texto = (n: Novidade) => [n.texto, n.textoDanilo && temDanilo ? n.textoDanilo : '', n.textoPcAntigo && pcAntigo(n) ? n.textoPcAntigo : '']
    .filter(Boolean).map((t) => <span key={t} className="block">{t}</span>)

  useEffect(() => {
    const f = () => { setDesde(ultimaVista()); setTudo(false); setAberto(true) }
    window.addEventListener(EVENTO, f)
    return () => window.removeEventListener(EVENTO, f)
  }, [])

  // primeira abertura numa versão nova: só para quem já tinha lotes (quem acabou de instalar vê os Primeiros passos)
  // 1.6.3: quem acabou de instalar (sem lotes) já fica com a versão atual como vista; senão, as novidades de todas
  // as versões antigas abriam sozinhas logo depois do primeiro lote, cobrindo a revisão
  // 1.7.0: se a lista de lotes falhar (app ainda subindo), tenta de novo em vez de deixar para a próxima abertura;
  // sem isso, quem acabou de instalar e já fez o 1º lote via as novidades de todas as versões na abertura seguinte
  // 1.7.0: quem já usava o app (tem uma versão vista, ex.: 1.6.3) e está sem lotes também vê a troca do nome; quem
  // acabou de instalar (nenhuma versão vista) continua sem a janela
  useEffect(() => {
    if (!sistema?.versao || novidadesJaVistas(sistema.versao)) return
    const atual = versaoDasNovidades(sistema.versao)
    let vivo = true
    let espera: ReturnType<typeof setTimeout> | undefined
    const conferir = (tentativa: number) => api.lotes().then((l) => {
      if (!vivo) return
      const vista = ultimaVista()
      const perdeNomeNovo = !!vista && compararVersao(vista, VERSAO_NOME_NOVO) < 0 && compararVersao(atual, VERSAO_NOME_NOVO) >= 0
      if (l.length || perdeNomeNovo) { setDesde(vista); setAberto(true) }
      else gravarGuardado(CHAVE, atual)
    }).catch(() => { if (vivo && tentativa < 5) espera = setTimeout(() => conferir(tentativa + 1), 3000) })
    conferir(1)
    return () => { vivo = false; if (espera) clearTimeout(espera) }
  }, [sistema?.versao])

  function fechar() {
    gravarGuardado(CHAVE, versao)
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

  // o que é novo desde a última versão vista (nunca viu nenhuma: tudo até a versão atual)
  const dentro = (n: Novidade) => compararVersao(n.versao, versao) <= 0 && (!instalada || compararVersao(n.versao, instalada) >= 0) &&
    !(n.soPcAntigo && instalada)   // instalação nova (versão instalada conhecida): não há canais antigos para conferir
  const nova = (n: Novidade) => dentro(n) && (!desde || compararVersao(n.versao, desde) > 0)
  const jaViuTudo = !!desde && compararVersao(desde, versao) >= 0
  // já viu tudo (aberta pelo sino): os destaques e o que veio na versão atual
  const destaques = DESTAQUES.filter((n) => dentro(n) && (jaViuTudo || nova(n)))
  const doMomento = NOVIDADES.filter((n) => dentro(n) && (jaViuTudo ? n.versao === versao : nova(n)))
  // o resto fica atrás de "Ver tudo" (sem destaques, aparece direto)
  const todasNovas = doMomento.length ? doMomento : NOVIDADES.filter(dentro)
  const resto = tudo || !destaques.length ? todasNovas : []
  const versoes = [...new Set([...DESTAQUES, ...NOVIDADES].filter(nova).map((n) => n.versao))].sort(compararVersao)
  const titulo = !jaViuTudo && versoes.length > 1 ? `Novidades das versões ${versoes[0]} a ${versoes[versoes.length - 1]}` : `Novidades da versão ${versao}`
  const nTodas = todasNovas.length
  // 1.7.0: nome novo com a logo grande (quando a 1.7.0 é novidade, ou aberta pelo sino na própria 1.7.0)
  const nomeNovo = dentro({ versao: VERSAO_NOME_NOVO } as Novidade) &&
    (jaViuTudo ? versao === VERSAO_NOME_NOVO : !desde || compararVersao(VERSAO_NOME_NOVO, desde) > 0)

  const botaoOnde = (n: Novidade) => n.onde && (
    <button type="button" onClick={() => mostrar(n.onde!)}
      className="-mb-1 -ml-2 mt-1.5 inline-flex h-8 w-fit items-center gap-1 rounded-lg px-2 text-[13px] font-medium text-primario-claro hover:bg-painel3">
      Mostrar onde fica<ArrowRight className="h-3.5 w-3.5" />
    </button>
  )

  return (
    <Modal aberto={aberto} fechar={fechar} largura="max-w-[760px]" titulo={<span className="flex items-center gap-2"><PartyPopper className="h-4 w-4 text-primario-claro" />{titulo}</span>}>
      {nomeNovo && (
        <section aria-label="Nome novo: Destaq" className="-mt-1 mb-5 flex flex-col items-center rounded-2xl border border-linha2 bg-painel2/60 px-6 py-7 text-center">
          <LogoDestaq className="h-14 w-auto max-w-full" />
          <p className="mt-2 text-[13px] font-medium text-texto3">{SLOGAN}</p>
          <p className="mt-4 max-w-[520px] text-[15px] leading-6 text-texto">O Estúdio de Cortes agora se chama <strong className="font-semibold">Destaq</strong>. É o mesmo app, com os seus lotes e canais.</p>
          {!resto.some((n) => n.icones) && (   // o cartão com "antigo → novo" ficou atrás de "Ver tudo": mostra o ícone aqui
            <p className="mt-3 flex items-center gap-2.5 text-[13px] text-texto2">
              <IconeDestaq className="h-10 w-10 shrink-0 rounded-[8px] ring-1 ring-linha2" />Este é o ícone novo. Se o antigo estava fixado na barra de tarefas, desafixe e fixe este
            </p>
          )}
        </section>
      )}
      {destaques.length > 0 && (
        <>
          <h3 className="-mt-1 mb-2.5 text-[14px] font-semibold text-texto">O que muda no seu dia</h3>
          <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {destaques.map((n, i) => (
              <li key={n.titulo} className={cx('flex gap-3 rounded-xl border border-primario-borda/40 bg-primario-fundo p-4', destaques.length % 2 === 1 && i === destaques.length - 1 && 'sm:col-span-2')}>
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-painel text-primario-claro"><n.icone className="h-5 w-5" aria-hidden /></span>
                <span className="flex min-w-0 flex-col">
                  <span className="text-[15px] font-semibold text-texto">{n.titulo}</span>
                  <span className="mt-1 flex-1 text-[13px] leading-5 text-texto2">{texto(n)}</span>
                  {botaoOnde(n)}
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
      {resto.length > 0 && (
        <>
          <h3 className={cx('mb-2.5 text-[14px] font-semibold text-texto', destaques.length || nomeNovo ? 'mt-5' : '-mt-1')}>{destaques.length ? 'Tudo o que mudou' : 'Novidades'}</h3>
          <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {resto.map((n, i) => (
              <li key={n.titulo} className={cx('flex flex-col rounded-xl border border-linha bg-painel2/50 p-3.5', resto.length % 2 === 1 && i === resto.length - 1 && 'sm:col-span-2')}>
                <span className="flex items-center gap-2 text-[14px] font-semibold text-texto"><n.icone className="h-4 w-4 shrink-0 text-primario-claro" aria-hidden />{n.titulo}
                  {tudo && <span className="num ml-auto shrink-0 text-[11px] font-normal text-texto3">{n.versao}</span>}</span>
                <span className="mt-1 flex-1 text-[13px] leading-5 text-texto2">{texto(n)}</span>
                {n.icones && (
                  <span className="mt-3 flex items-center gap-2.5 rounded-lg bg-painel px-3 py-2.5">
                    <span className="flex flex-col items-center gap-1">
                      <IconeAntigo className="h-8 w-8 rounded-[7px] ring-1 ring-linha2" />
                      <span className="text-[11px] leading-4 text-texto3">Antigo</span>
                    </span>
                    <ArrowRight className="mb-5 h-4 w-4 shrink-0 text-texto3" aria-hidden />
                    <span className="flex flex-col items-center gap-1">
                      <IconeDestaq className="h-10 w-10 rounded-[8px] ring-1 ring-linha2" />
                      <span className="text-[11px] leading-4 text-texto2">Novo</span>
                    </span>
                    <span className="ml-1 text-[13px] font-medium leading-5 text-texto">Este é o ícone novo: fixe este na barra de tarefas</span>
                  </span>
                )}
                {botaoOnde(n)}
              </li>
            ))}
          </ul>
        </>
      )}
      <div className="mt-5 flex flex-wrap items-center justify-between gap-2">
        {!tudo && resto.length < nTodas ? <Botao variante="fantasma" onClick={() => setTudo(true)}>Ver tudo ({nTodas})</Botao> : <span />}
        <Botao variante="primario" onClick={fechar}>Entendi</Botao>
      </div>
    </Modal>
  )
}

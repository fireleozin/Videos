# Destaq — guia rápido

*Corta, legenda, destaca.* Até a versão 1.6.3 o app se chamava **Estúdio de Cortes**; desde a 1.7.0 se chama
**Destaq**. É o mesmo app: a pasta (`D:\CortesApp`), os lotes, os canais e as configurações continuam onde estavam.
Se o ícone antigo ficou fixado na barra de tarefas, desafixe e fixe de novo.

App que roda no seu PC e transforma os seus vídeos (celular, câmera ou GoPro) em:
- **Cortes**: 5 vídeos curtos verticais por lote (TikTok, Reels, Shorts, Facebook); cada canal escolhe quantos e quantos
  passam de 1 minuto;
- **Edição completa**: um vídeo longo para o YouTube (deitado ou em pé), com capítulos e legenda.

Tudo é processado no seu computador. A tela abre como um site, numa janela própria.

## Regra 0: nada no disco C:
O app inteiro fica numa pasta do **D:** (sugestão: `D:\CortesApp`). Isso inclui o programa, o Python, o FFmpeg,
o Claude Code, os modelos de transcrição, os caches, os arquivos temporários e até o perfil do navegador que abre
o app. O instalador se recusa a rodar se a pasta estiver no C:.

## Instalar (uma vez, uns 15 minutos)
1. Crie a pasta **`D:\CortesApp`** (sem D:, pode ser outro disco).
2. Coloque nela o arquivo **`instalar.bat`** que você recebeu e a **chave do GitHub** (o código do app fica num
   repositório privado; cada pessoa tem a sua chave, só de leitura). Dê dois cliques no `instalar.bat`.
3. Quando ele pedir, cole a chave (começa com `github_pat_`) e aperte Enter. Não tire print dessa tela.
4. Espere terminar. O instalador baixa o programa, o Python, as bibliotecas, o FFmpeg, o Claude Code, os emojis
   animados e o modelo de transcrição (uns 2,5 GB no total), tudo dentro da pasta.
5. No fim ele cria o atalho **Destaq** (Área de Trabalho e Menu Iniciar), pergunta se quer entrar no
   Claude e abre o app. Quem responde **N** começa no modo **Sem IA** (grátis, tudo no PC); dá para ligar o Claude
   depois em Configurações › Inteligência.

**Para abrir o app:** atalho **Destaq** (ou o **Abrir Destaq.bat** da pasta do app). Não tem janela preta. Para fechar: botão **Fechar** no rodapé do
menu lateral (ou o ícone perto do relógio › Sair).

**Para atualizar:** quando sai versão nova aparece o aviso "Versão x.y" no topo, ao lado do sino: clique nele e em
**Atualizar agora** (ou em Configurações › Sistema e atualizações).
Seus lotes, configurações, regras e foto do canal ficam. A chave do GitHub fica em Configurações › Sistema e atualizações
(o app avisa quando ela estiver para vencer).

## A rotina do dia
O app abre na tela **Hoje**: o que postar em cada horário do dia, os lotes que estão rodando (com o andamento),
os atalhos **Novo lote** e **Baixar vídeos** e o espaço livre no disco D:.
Antes de gravar, veja **"Como gravar para o app"** (na tela Hoje, ao lado de "Abrir Publicar", no cartão
"O que postar hoje"; também na ajuda do Estúdio e mais abaixo neste guia): umas frases ditas na hora certa fazem o app montar o dia sozinho, mesmo sem IA.

1. **Estúdio → Origem**: indique a **pasta** com os vídeos do dia, por exemplo `D:\Videos\Meu canal\2026-12-14`.
   Dá também para arrastar arquivos ou colar links (YouTube, TikTok, Instagram, Google Drive).
   - Celular no cabo USB não aparece como pasta: copie os vídeos do celular para uma pasta do D: antes.
   - A GoPro divide gravações longas em vários arquivos (GH01…, GH02…). O app junta sozinho.
2. **Formato**: escolha **Cortes** ou **Edição completa** e o enquadramento. O **Automático** segue o rosto de quem fala.
3. **Análise**: escolha como os momentos são avaliados:
   - **Sem IA** (grátis, no seu PC): o app escolhe pela risada, pelo tom de voz e pelas palavras fortes, monta o arco
     do dia, junta histórias em Parte 1/2, tira repetições e escreve os ganchos e as descrições;
   - **Assinatura do Claude** (extra): entende melhor as histórias e capricha nos ganchos; gasta o limite da assinatura;
   - **Chave da API** (extra, cobrado à parte).
   Ligue **"Desfocar rostos de outras pessoas"** quando aparece alguém que não autorizou. Com amigos ou convidados, deixe
   desligado e ligue **"Gente conhecida: não bipar nomes"** (os nomes ditos ficam sem bipe).
4. **Revisão**: o app mostra os cortes com nota, motivo, prévia e horário de postagem.
   - Desmarque o que não gostar e ajuste o texto do gancho.
   - **O que o app fez** (a linha com a varinha): repetições tiradas, bipes, enfeites. Dá para ouvir e desfazer.
   - **Mais sugestões** (no fim): reservas e outras ideias. O que fala da vida de outra pessoa (salário,
     aposentadoria, aluguel) só aparece ali e pede a confirmação de que a pessoa autorizou.
   - **Parte 1/2**: história que não cabe num corte vira duas partes. O vídeo mostra "PARTE 1" e o app avisa se uma
     parte ficar de fora ou se a Parte 2 estiver marcada antes da 1.
   - **Arco do dia**: um corte pode contar o dia todo (a meta, o caminho e o resultado), com selos de horário quando o
     app tem certeza da hora (diga a hora em voz alta pelo menos 2 vezes no dia).
   - Para mexer nos tempos, nos efeitos ou no desfoque, use **Editar** (o editor do corte: Início e fim, Efeitos e Desfoque). "Mais ajustes" fica com o enquadramento, as pausas e a música. Depois clique em **Gerar**.
5. Os vídeos prontos aparecem com a legenda do post para copiar, o horário e o botão **"Já postei"**.
   Eles ficam em `D:\CortesApp\app\dados\lotes\<lote>\prontos`, junto com a `agenda.csv` para a sua automação.
   - O vídeo longo do YouTube sai também com um `.srt` (legenda para enviar ao YouTube) e a miniatura.

**Horários:** 09h, 12h, 15h, 18h e 21h. Os cortes mais fortes e os longos vão para 18h e 21h.
Os cortes longos (+1 min) saem com no mínimo 65 s de história (a tela final é opcional e fica desligada).

**Série do canal** (Configurações › Canal): selo fixo "DIA 12 · META 30K: R$ 8.400" ou "EP 5", desligado até você
ligar. O valor do dia entra em **Hoje › Quanto você fez hoje?** (ou a revisão pergunta, se faltar).

## Edição completa: áudio do vídeo ou narração por cima (1.4.1)
No passo **Formato** da Edição completa, escolha de onde vem o som e o **tipo do vídeo**. O app sugere um tipo com
o motivo numa linha ("parece um vídeo já montado: tem narração separada e pouca fala no vídeo"), mas quem confirma
é você; dá para trocar depois, na revisão, sem o app ouvir tudo de novo.
- **Áudio do próprio vídeo**
  - **Conversa** (padrão, o de sempre): só as falas, sem as pausas. Entrevista, podcast, desabafo.
  - **Vlog**: as falas e, entre elas, cenas curtas sem fala (2 a 4 s) com imagem boa. Imagem parada, escura ou
    repetida fica de fora; no máximo 35% do vídeo sem fala e nunca mais que ~6 s seguidos sem fala.
- **Narração por cima** (o áudio que você gravou à parte, ex.: `.m4a` do celular assistindo o vídeo). Escolha o
  arquivo em "Procurar o áudio…", cole o caminho ou clique num áudio baixado pelo app. A narração está no Google
  Drive? Cole o link em **Baixar mídia** primeiro.
  - **Vídeo já montado**: nada é cortado. O app ouve o vídeo e a narração, acha as falas que aparecem nos dois e
    acelera/desacelera um pouco o vídeo (0,85× a 1,25×) entre elas, para cada fala cair na cena certa.
  - **Gravação bruta**: para cada frase da narração, o app escolhe o pedaço da gravação na ordem certa, pulando
    imagem ruim, sem buraco de imagem parada.
  - **Misto**: você fala na câmera e narra por cima nos vãos. A sua fala na câmera fica inteira e no volume cheio;
    a narração entra só onde não tem fala. Se não couber, o app avisa e oferece "Esticar o B-roll" ou "Aumentar os vãos".
- Na **revisão**, o cartão "Áudio e tipo do vídeo" mostra cada **"Fala … encaixada na cena …"** com setas para
  empurrar a cena 0,5 s mais cedo ou mais tarde, o **volume do som original** (padrão −8 dB; nunca some, o mínimo é
  −24 dB), "abaixar mais quando a narração fala", "adiantar/atrasar a narração inteira" e âncoras à mão.
  Mudou algo? Clique em "Atualizar prévia".
- A legenda da narração sai no estilo **"Só letra branca"**: grande, em CAIXA ALTA, sem tarja, do jeito que foi falado
  (gíria fica gíria: "NÓIS", "VAMO QUE VAMO"), e cada palavra só aparece quando é dita. A sua fala na câmera (no
  Misto) mantém a legenda do canal.
- Palavrão da narração ganha **bipe** (a legenda mostra C*RALHO); silêncio de mais de 3 s vira ~1 s; se o vídeo já
  tinha alguém falando (uma narração antiga), essa fala fica quase muda. Tudo ligado por padrão, com chave na revisão.
- **Falas que citam algo na tela** ("olha a calculadora", "o preço aqui"): a revisão mostra uma tira de
  quadros; clique no quadro certo e a fala passa a cair ali.
- **Placas de carro**: o padrão é o do canal (Configurações › Canal › Privacidade) e dá para ligar ou desligar em cada lote,
  no Estúdio. Confira na prévia: o detector é simples (sem IA) e pode deixar passar alguma.
- **Para onde vai** (1.6.1): **YouTube** (sem limite, o padrão), **Reels, TikTok e Shorts** (até 2:59) ou **Os dois**.
  O Instagram só recomenda para quem não segue vídeos de até 3 min. Na versão curta o app tira frases inteiras, das
  mais fracas para as mais fortes (bordões repetidos, silêncios, desvios); nunca tira a abertura, valores (R$, km,
  meta) nem o fechamento, e nunca acelera a fala. Na revisão, o cartão "Para onde vai este vídeo" mostra
  "Versão curta: 2:52 (tirou 1:06)" e a lista do que saiu, com **Devolver**. "Os dois" gera `…_youtube.mp4` e
  `…_reels.mp4`, os dois em Prontos. Vídeo já montado de até 6 min já vem sugerido para Reels/TikTok/Shorts.
- **Capítulos do YouTube** (1.6.2): o app monta os capítulos do vídeo longo sozinho (com os nomes do arco do dia, como
  "A meta do dia" e "Fechamento: R$ 412") e põe no fim da descrição. Na revisão, o cartão "Capítulos do YouTube" deixa
  renomear, tirar, desligar ou copiar. Regras do YouTube: o primeiro em 0:00, pelo menos 3, cada um com 10 s ou mais;
  se não der, o vídeo vai sem capítulos e o app avisa. A versão curta nunca tem capítulos.
- **Capa sem legenda** (1.6.2): a imagem do vídeo (longo e `…_reels.jpg`) agora é um quadro forte do original (com
  rosto, nítido, num momento animado), sem a legenda por cima e com a cor certa.
- **Som original mais baixo** (1.6.2, narração com música; desligado): o barulho do vídeo desce um pouco mais para a
  música e a narração aparecerem. Para ouvir antes, use "Atualizar prévia".
- **Tempo do "Os dois"** (1.6.2): o Estúdio mostra quanto a versão curta soma; a fila da noite mostra "Termina por
  volta das 4h" (ou avisa se não cabe antes das 7h).

## Editor do corte (1.6)
No cartão de cada corte, **Editar** abre o editor. O vídeo original nunca é mexido: tudo fica guardado no corte e
aparece na prévia (**Atualizar prévia**) e no vídeo final.
- **Início e fim:** arraste as alças das pontas sobre a onda do som (até 15 s para cada lado do trecho), com "Grudar
  nas palavras" para não cortar a fala no meio. Embaixo aparece a fala do começo e do fim (a legenda acompanha).
  **Voltar ao original** desfaz.
- **Efeitos:** pare o vídeo no ponto e escolha: câmera lenta/acelerado (0,5× a 2×), replay, congelar, zoom de
  impacto, tremor, transição entre trechos (clarão, preto, zoom, desfoque, glitch) ou um **efeito pronto** baixado
  (som, brilho, glitch) e as animações do app. A linha do tempo mostra os trechos, a fala (legenda), os pop-ups,
  memes, selos e bipes, e os seus efeitos (arraste para mudar de lugar; clique para mudar ou apagar).
- **Legenda (1.6.2):** as frases da legenda, acompanhando o vídeo (clique numa para ouvir). O lápis troca o texto só
  deste vídeo (uma palavra, a gíria ou a frase inteira; vazio tira a frase); **Gerar de novo** mostra na prévia.
  Palavrão escrito sai disfarçado (C*RALHO); se o áudio não tiver bipe ali, o app oferece **Pôr o bipe**. Trocar o
  texto nunca tira um bipe. **Salvar também no jeito de falar do canal** ensina a palavra para os próximos vídeos
  daquele canal. Na edição completa: **Corrigir a legenda**, perto de "Legendas no vídeo" (com "Os dois", escolha se
  a troca vale nas duas versões ou numa só).
- **Desfoque:** arraste no quadro para borrar uma tela, um documento, uma placa ou um rosto sem autorização (o
  corte todo ou só um trecho). **Borrar placas sozinho** (desligado) procura placas; nunca é perfeito, então confira
  as caixas em "Procurar placas agora" ("Borrar" ou "Não é placa") e na prévia. E o lembrete: quem aparece autorizou?

**Criar um corte à mão (Meus trechos):** no fim da lista da revisão. Toque o vídeo, **Marcar o início** e **Marcar o
fim**, quantas vezes quiser (até 5 vídeos). O app monta o corte com legenda, bipes, horário e prévia, sem IA. Ótimo para
cenas encenadas (desligue "Tirar pausas" se as pausas fazem parte da cena). Precisa de pelo menos 14 s.

**Buscar na fala (1.6.2):** no topo da lista da revisão. Escreva uma palavra ou frase ("bolo", "não acredito", "30 mil")
e o app mostra cada vez que ela foi dita nos vídeos do lote (sem acento, número de qualquer jeito, sem IA). Clique
para ouvir; **Criar corte daqui** abre o "Meus trechos" já marcado (uns 20 s em volta, dá para ajustar).

**Vistas da GoPro:** na revisão, botão da câmera (**Vistas**). Escolha uma vez o recorte em pé da **estrada** e do
**interior**; nas cenas sem ninguém na câmera, o app usa o seu recorte no lugar do vídeo inteiro com fundo desfocado.

## Canais (cada um com suas regras e referências)
- 1.7.2: o app é **neutro**. Instalação nova começa com um canal "Meu canal" (na primeira abertura o app pergunta o
  nome do canal e como você se chama; dá para pular) e no modo **Sem IA**.
- 1.7.4 (decisão da dona): **não há mais escolha de "tipo de canal" na tela**. Todo canal novo começa simples (só o
  nome de outras pessoas sai com bipe; sem bipe no palavrão, sem placas nem rostos desfocados); cada um liga o que
  quiser em Configurações › Canal › **Privacidade** (placas, bipe, nomes, rostos), em **Lote e regras** ("Mais
  sugestões", cortes longos) e no Estúdio ("Duas pessoas"). Por dentro
  o canal do Danilo continua "motorista" (`cortes_app/canais.py`, TIPOS): o que é só de motorista (layout motorista e
  passageiro, rótulos de corrida, pico de corrida no clima, roteiro de gravação de motorista) só aparece nele. A API
  ainda aceita `tipo` (telas e pacotes antigos) e o pacote do canal continua levando o tipo.
- Em PC que já usava o app (o da dona e o do Danilo), o canal do Danilo foi migrado com tudo o que tinha (regras,
  bipe, placas, legenda branca, 5 cortes com 2 longos, horários). Os outros canais começaram como Vlog (neutro).
- O canal do Danilo vai para outro PC pelo **pacote do canal** (Configurações › Canal). Num PC novo, com só o
  "Meu canal" vazio, o canal importado vira o padrão e o "Meu canal" sai.
- Em Configurações → Canal → **Seus canais**: criar, renomear, escolher o padrão e apagar (o apagar oferece exportar
  antes e, no canal padrão ou com a série ligada, pede o nome; com lote rodando ou na fila da noite, espera terminar).
  Regras, referências, nome e @ no vídeo e regras do lote são **por canal** e nunca valem para outro.
- No Estúdio, escolha o canal antes de analisar.
- **Voltar da 1.7.2 para a 1.7.1** (volta automática depois de atualização com erro, ou instalar a 1.7.1 à mão): a
  1.7.1 volta a ler o `regras.md` do app e o nome/@ gerais. O que foi editado na 1.7.2 (regras de cada canal em
  `dados\canais\<canal>\regras.md`, nome e @ por canal, tipo) não aparece lá; ao voltar para a 1.7.2 tudo reaparece.
- Se o `dados\config.json` não puder ser lido (antivírus segurando, arquivo estragado), o app **não grava nada** por
  cima (senão os canais sumiriam): as telas avisam que não salvou. Feche e abra o app; se continuar, restaure o
  arquivo de um backup.

## Baixar vídeo pelo link
- Cole o link em **Baixar mídia** (ou no Estúdio). Funciona com YouTube, TikTok, Instagram, Twitch, Kick e Google Drive.
- **Google Drive**: link de pasta ou de um arquivo (`drive.google.com/file/d/…/view`), compartilhado como "Qualquer
  pessoa com o link". Vale vídeo e áudio (narração). O arquivo sai com o nome original, e o app confere se é vídeo ou
  áudio de verdade antes de liberar (senão apaga).
- O baixador se atualiza sozinho uma vez por dia (o YouTube muda sempre).
- Se o site pedir login ("confirme que não é um robô", Instagram): em Configurações → Downloads, escolha o navegador
  em que você está logada (Edge, Chrome ou Firefox) e tente de novo.
- Sempre que der, prefira o **arquivo original** (cartão da GoPro, celular): o vídeo do YouTube é recomprimido e tem
  menos qualidade.
- Vídeo de celular gravado em **HDR** (HLG/HDR10, 10 bits) é convertido sozinho para a cor normal (SDR) em tudo:
  cortes, edição completa, narração por cima, editor, miniaturas e prévias. Não precisa desligar o HDR no celular.

## Música (livre ou do YouTube)
- Na tela **Música**:
  - **Músicas livres** (sem risco de strike): baixe pela Biblioteca de Áudio do YouTube ou pelo Pixabay Music
    (links e passo a passo na aba) e ponha o arquivo na pasta **Músicas livres** do app (botão Abrir pasta).
  - **Buscar no YouTube**: escreva o nome, aperte o play para ouvir 20 s e clique em **Baixar áudio**. Antes, o app
    mostra uma vez por canal o aviso de **risco de strike** (música de artista pode tirar o som, a monetização ou
    derrubar o vídeo). Cada música do YouTube fica marcada com o selo **Risco**.
  - Tudo fica em `D:\CortesApp\app\dados\musicas` (nunca no GitHub). O app mede a batida (BPM) de cada música.
- Na **revisão** do lote, escolha a **Música do lote** (ou "Como nas Configurações" / "Sem música") e o volume. Cada
  corte pode trocar em **Mais ajustes › Música deste corte**. A voz fica sempre por cima: a música abaixa sozinha
  enquanto ele fala.
- **Cortar no ritmo** (desligado por padrão): as trocas de cena, os pop-ups de R$ e o zoom caem na batida da música
  (até 0,12 s de diferença). O app só mexe no silêncio: a fala nunca é cortada.
- **Áudio MP3**: nos vídeos prontos, salva o som do corte em `dados\musicas\audios` e abre a pasta.
- Separar a voz do rádio do carro (Demucs) fica para uma versão futura: é pesado (uns 2 GB) e lento sem placa NVIDIA.

## Efeitos prontos e animações
- Em **Efeitos prontos** (menu Acervo) ficam sons, overlays (fumaça, fogo, brilho), transições e elementos grátis com
  licença para canal monetizado (Mixkit Free e Freesound CC0). Cada item mostra a licença, o crédito (botão para copiar)
  e o link da página. Itens novos vêm "A conferir": olhe a licença na página e clique em **Aprovar**.
- O app baixa **só o que você pedir** (um item, uma categoria ou todos), direto do site oficial, para
  `D:\CortesApp\app\dados\efeitos_prontos`. Antes de liberar, ele confere que o arquivo é mídia de verdade (e não um
  programa disfarçado), que nada está grudado no fim, o tamanho, o sha256 e, no Windows, passa no **Windows Defender**.
  O que não passa é apagado na hora.
- **Importar pack**: um .zip ou uma pasta com os efeitos que você já tem (comprados, grátis com licença comercial ou
  feitos por você). Só áudio, vídeo e imagem entram; executável e script são recusados. O app nunca baixa nem indica
  material pirata.
- **Animações do app** (sem licença de terceiros): "R$ subindo", seta, círculo, "curte e segue", sininho e moldura REC.
- Para usar: na revisão, **Editar › Efeitos › Animações que o app encaixa sozinho › Adicionar**. Escolha o efeito, veja a prévia e
  diga quando entra: **Automático** (o app acha o momento: o valor falado, a troca de cena, uma risada) ou **No tempo**
  (do vídeo pronto). Depois clique em **Atualizar prévia**. O guia pede no máximo 1 efeito na tela a cada 30 s.

## Clonar voz (1.6)
Na tela **Clonar voz** (menu Acervo) o app fala um texto com a **sua** voz: para consertar uma palavra errada na
narração, dizer de novo uma frase ou narrar um vlog sem gravar.
1. **Sua voz:** clique em **Nova voz**, grave 10 a 30 s falando normal (botão **Gravar agora**, com um texto para ler)
   ou envie um áudio, e marque **"Esta voz é minha ou tenho autorização por escrito da pessoa"**. Sem essa marca o app
   não cria a voz. A gravação fica só neste PC (`dados\voz`), nunca no GitHub.
2. **Onde gerar:**
   - **No meu PC (grátis):** dois modelos lado a lado, cada um com **Ouvir exemplo**, tamanho e velocidade:
     **Chatterbox** (~4,7 GB; a voz mais parecida no teste) e **VoxCPM2** (~7 GB; som mais limpo, mais pesado: leva
     uns 4 min para carregar). Instale um ou os dois (tudo no D:); com os dois, escolha o modelo em cada fala. Rodam no
     processador, sem internet depois de instalados, e os dois podem ser usados em vídeo monetizado (MIT e Apache).
     Depois de gerar, o app **ouve a fala com o Whisper** e avisa se a voz pulou ou acrescentou palavras ("ouça antes
     de usar", com o botão **Gerar de novo**).
   - **VoiceStudio (grátis, dentro do app):** clique em **Instalar VoiceStudio** (uns 5 GB + cada modelo de voz, de 3
     a 5 GB; tudo no D:). O app baixa o VoiceStudio do GitHub oficial, liga sozinho (escondido) quando você gera e
     desliga depois de 10 min parado: não precisa abrir outro programa. Em **Modelos de voz** você instala os modelos
     dele e em **Escolher o modelo para gerar** escolhe qual usar. **Atenção:** o modelo padrão dele (OmniVoice) é só
     para uso NÃO comercial: para vídeo monetizado escolha um modelo marcado "Pode em canal monetizado" (ex.: VoxCPM2).
     Com modelo não comercial ou de licença desconhecida o app pede confirmação e anota o aviso no histórico.
     A opção "Usar a placa de vídeo (experimental)" tenta a AMD (ROCm); se não der, instala para o processador.
   - **Componente da Microsoft (1.6.1):** os modelos no PC e o VoiceStudio precisam do **Visual C++ Redistributable**
     (~25 MB, oficial da Microsoft). Se o Windows não tiver, o app explica e pede confirmação antes de instalar o
     modelo; ele fica no **C:** do Windows (o Windows só instala lá; é o único item fora da pasta do app). O app baixa direto
     da Microsoft, confere a assinatura digital e instala (aceite a janela do Windows, se aparecer). Se você disser não,
     o modelo de voz não é instalado. Às vezes o Windows pede para reiniciar o PC depois: dá para continuar usando.
   - **ElevenLabs (pago):** entre com a sua conta (**Entrar com ElevenLabs**) e/ou cole a sua **chave de API** (no site:
     Perfil › API Keys). Para clonar a voz **dentro do app** a ElevenLabs exige a chave e um plano pago (a partir do
     Starter); com só o login dá para gerar fala com as vozes que já estão na conta. O app mostra os créditos antes de
     gerar e pede confirmação acima de 1.000 letras. A chave fica só neste PC e aparece mascarada (sk_…abcd).
3. **Gerar:** escolha a voz, escreva o texto (números por extenso soam melhor), a velocidade e o formato (M4A ou WAV) e
   onde salvar (pasta de downloads › "Voz clonada" ou dentro de um lote). Para narrar um vlog, use o arquivo como
   **Narração por cima** no Estúdio (botão **Usar como narração** copia o caminho).
- **Aviso de IA:** TikTok, YouTube e Instagram pedem para marcar conteúdo feito ou alterado por IA. Quando um lote usa
  voz clonada, o app põe o aviso na descrição sugerida; na hora de postar, ligue também a opção de IA da rede.
- **Histórico:** tudo o que foi gerado (texto e data) fica anotado em `dados\voz\registro.jsonl`.
- Só clone a sua voz ou a de quem autorizou por escrito. Nunca use para enganar ou se passar por outra pessoa.

## Sobre o Claude no app
- **Assinatura (padrão):** usa o Claude Code instalado em `D:\CortesApp\ferramentas\claude`, logado na sua conta.
  - Gasta do mesmo limite de uso que você tem no chat.
  - Se o limite acabar no meio de um lote, o app faz as sugestões no modo sem IA e avisa.
- **Chave da API:** só se quiser. Fica em Configurações → Acesso ao Claude, e é cobrada à parte no console.anthropic.com.
  - Você escolhe o modelo, e o app mostra o custo estimado por lote. Para um dia de ~36 min de gravação, fica em
    uns US$ 0,35 no Opus (melhor), US$ 0,18 no Sonnet e US$ 0,01 no Haiku (econômico: com US$ 10, dá centenas de lotes).
  - O app mostra quanto já gastou no mês e aceita um teto: ao chegar nele, passa sozinho para o modo Sem IA.
- **Sem IA:** funciona sem internet e não gasta nada. Corta, legenda, monta o arco do dia, as partes 1/2, os
  ganchos e as descrições. O Claude é um extra: entende melhor as histórias, mas o app não depende dele.

## Dicas de gravação
- **4K a 30 fps** está ótimo. O app reduz para 1080p no final.
- Na GoPro, use a lente **Linear**: a imagem distorce menos e o recorte vertical do rosto fica melhor.
- Evite música alta tocando ao fundo: dá problema de direitos autorais (strike).

**Como gravar para o app (funciona até sem IA):** comece direto no assunto e diga do que é o vídeo numa frase inteira
("hoje eu vou ensinar a fazer um bolo de cenoura": sem IA, ela vira o título do vídeo longo); diga a hora de vez em quando
("agora são 8h40"); nos momentos bons, fale "marca essa" (ou aperte o botão **HiLight**, se usar GoPro); feche cada
história com a reação ou o resultado. No canal de motorista a ajuda do app mostra o roteiro próprio (meta, hora, "chuta aí
quanto eu fiz?" e o valor do dia).

## Privacidade
- Endereço, telefone, CPF, placa e nomes de outras pessoas ditos na fala (o app detecta pela fala, inclusive a voz
  de um GPS) viram ••• na legenda e levam bipe. Na revisão, em "O que o app fez", dá para ouvir e tirar o
  bipe de um item, ou liberar para sempre o nome de alguém do canal.
- Em vídeos com amigos ou convidados, ligue **"Gente conhecida: não bipar nomes"** no Estúdio: os nomes ficam sem bipe;
  endereço, telefone, CPF e placa continuam escondidos.
- Dá para desligar tudo em Configurações → Edição.
- O desfoque de rostos de outras pessoas liga e desliga em cada corte.

### Chaves protegidas (1.7.2)
- A chave da API da Anthropic, a chave/login da ElevenLabs, a chave do VoiceStudio e a chave do GitHub ficam num
  arquivo protegido em `dados\segredos.protegido` (no D:), cifrado pelo Windows (DPAPI) só para o seu usuário, neste
  PC. Copiar a pasta `dados` (backup, pen drive) não leva as chaves legíveis.
- Na primeira abertura da 1.7.2 o app leva sozinho as chaves que estavam em texto puro (`dados\config.json`,
  `dados\voz\segredos.json`, `github_token.txt`) para o arquivo protegido, confere e só então apaga as antigas.
  (Logo depois de uma atualização ele espera 3 minutos, para a volta automática à versão anterior não perder nada.)
- Se trocar o usuário do Windows ou formatar o PC, o arquivo não abre mais: o app pede para **colar a chave de novo**
  (Configurações › IA); lotes, canais e o resto continuam iguais.
- A chave nunca aparece inteira na tela (só os 4 últimos caracteres) e nunca vai para o diagnóstico, o relato ou o
  pacote do canal.

## Limpeza automática do disco
- O app apaga sozinho os vídeos originais que ele mesmo baixou ou juntou, alguns dias depois do lote ficar pronto
  (padrão: 3 dias; dá para mudar ou desligar).
- Nunca apaga os vídeos prontos, as pastas do seu PC nem as cópias do cartão SD.

## PC leve e fila da noite (1.6.1)
Em **Configurações → Sistema → PC leve e fila da noite**.
- **Modo PC leve** (vem desligado): para usar o computador enquanto o app trabalha. O app fica mais devagar, mas o PC
  não trava: trabalha com prioridade baixa, usa só metade do processador e faz **uma tarefa pesada por vez** (a outra
  espera e aparece como "Na fila (modo PC leve)"). O detector de placas recomendado passa a ser o "Rápido"; dá para
  escolher outro. Vale para o que começar depois de salvar.
- **Analisar numa cópia leve (720p)** (vem ligado): para achar rostos e placas, o app faz uma cópia pequena do trecho
  e lê ela em vez do vídeo 4K. **O vídeo final sempre sai do original**, com a qualidade toda. Vídeo de até 720p não
  precisa de cópia. As cópias ficam na pasta do app (`dados\tmp\copia_leve`, no D:) e são apagadas quando o lote fica
  pronto (ou depois de 2 dias sem uso).
- **Processar à noite**: no Estúdio, ligue "Processar à noite" antes de analisar; na revisão, use **Gerar à noite**
  (ao lado de "Gerar"). Ele confere o mesmo que o "Gerar" e pede a mesma confirmação. Se você mexer nos cortes depois
  e algo impedir (ex.: nenhum corte marcado), à noite ele não gera e avisa no sino e na tela Hoje. À noite, mesmo no
  modo PC leve, usa o processador todo (ninguém está usando o PC). "Tirar da fila" um lote que ainda não foi analisado
  deixa ele como "Não começou", com o botão "Analisar agora".
- **Componente da Microsoft:** se o Windows não tiver o "Visual C++" (a transcrição, o detector de placas e as vozes
  precisam), a tela **Hoje** mostra um aviso com o botão **Instalar**.
  O lote entra na **fila da noite**, que começa sozinha na hora escolhida (padrão **01:00**), um lote por vez.
  - O app precisa estar aberto: pode fechar a janela, ele fica perto do relógio. Com lote na fila, o app não deixa o
    Windows dormir (a tela pode apagar). Se o PC estiver desligado nessa hora, o lote fica para a noite seguinte (não
    começa de surpresa de manhã).
  - A fila aparece na tela **Hoje** e o lote mostra "À noite" em **Meus lotes**. Dá para **Começar agora** ou
    **Tirar da fila** na tela Hoje ou na página do lote. Gerar ou analisar na hora também tira o lote da fila.

## Novidades da 1.6.2 no PC e na fila da noite
- **Analisar e gerar à noite:** no Estúdio, com "Processar à noite" ligado, ligue também **E já gerar os vídeos**.
  Depois de analisar, o app aprova sozinho os cortes que a revisão traria marcados (5 cortes, 2 com mais de 1 minuto)
  e gera os vídeos. Nunca aprova sozinho o que pede autorização (vida de outra pessoa) nem
  transmissão com direitos: esses ficam de reserva. Se a regra do canal não fechar, ele só analisa e avisa. De manhã,
  a tela **Hoje** mostra **O que a noite fez** e os vídeos têm o selo **Aprovado pelo app — confira antes de postar**.
- **PC reiniciou de madrugada:** ao abrir o app, ele pergunta **A fila da noite não terminou. Continuar agora?**
  (Agora / Hoje à noite). Em **Configurações → Sistema → PC leve e fila da noite** dá para ligar **Abrir o Destaq
  quando o Windows ligar** (vem desligado; cria só um atalho pequeno na pasta Inicializar do Windows, no C:, como o da
  Área de Trabalho). Ele só abre depois que alguém entra no Windows; se ainda for a hora da fila, mostra "Continuando a
  fila em 60 s…" e continua sozinho (dá para escolher Agora ou Hoje à noite). Deixe o PC na tomada e, se for notebook, com a tampa aberta.
- **Testar minha placa de vídeo** (Configurações → Sistema → Placa de vídeo): leva cerca de 1 minuto num vídeo de teste
  que o app cria na hora e diz, numa frase, se a placa (AMD, NVIDIA ou Intel) deixa o detector de placas e a
  exportação mais rápidos com o mesmo resultado. Para usar a placa no detector de placas, instale o componente da
  placa (DirectML, grátis, fica na pasta do app) e ligue **Usar a placa de vídeo** (vem desligado). Se a placa falhar,
  o app volta sozinho para o processador. **Copiar relatório** leva versões, placa, driver e tempos (sem dados pessoais).
- **Primeiros passos** (tela Hoje) para quem acabou de instalar: canal, pacote do canal, IA, componente do Windows,
  "Como gravar", teste do PC e um lote de teste curto. Os opcionais têm **Pular**; dá para ver de novo em
  Configurações → Sistema → Ajuda. Em PC mais simples, o app sugere **uma vez** ligar o modo PC leve.
- **Atualizar com coisa rodando:** o app não troca o programa no meio de um vídeo, análise ou da fila da noite; ele
  pergunta **Atualizar quando terminar?** e atualiza sozinho depois.
- **"O Destaq não responde":** se um Destaq antigo ficou preso (por exemplo, depois de uma atualização), o atalho
  oferece **Fechar o Destaq preso e abrir de novo**. Ele só fecha o Destaq preso do seu usuário: vídeos e análises
  em segundo plano continuam. Se o preso foi aberto como administrador, o aviso explica como fechar pelo Gerenciador
  de Tarefas.

## Aparência e identidade do canal
- **Cores do app**, em Configurações › Sistema e atualizações (muda na hora, sem precisar salvar):
  - **Fundo:** Escuro (padrão), Claro ou Igual ao Windows (acompanha quando o Windows troca de claro para escuro);
  - **Cor dos botões:** Brasa (coral, padrão), Mel (amarelo), Menta (verde-água) ou Grafite (sem cor).
  Só mudam as telas do app: os vídeos saem iguais em qualquer cor.
- Em **Estilo dos vídeos** você escolhe:
  - o estilo pronto (Padrão, Neon, Minimal, Podcast, Gamer), as cores e a posição do gancho e da legenda;
  - o selo do canal (foto e a chave de mostrar; o **nome e o @ ficam em Configurações › Canal**), a marca-d'água e
    os efeitos (emojis de reação e zoom nos cortes);
  - os comentários na tela (frases curtas de "narrador", escritas pelo Claude; vêm ligados, mas só aparecem
    quando o lote é analisado com o Claude) e a cor por quem fala (em teste e desligada: a fala de outra pessoa
    fica rosa; com barulho de fundo pode errar, então confira na prévia).
- **Barra de progresso** (1.6.2, Estilo dos vídeos › Memes e extras; desligada): faixa fina que enche enquanto o vídeo
  passa, embaixo ou no topo, na cor que quiser (padrão: o amarelo do app). Por padrão só nos cortes de mais de 1 min.
- **Selo "Cor do celular corrigida (HDR)"** (1.6.2): aparece na revisão quando o vídeo do celular estava em HDR; o app
  já converte a cor sozinho.
- **Logo própria** (Estilo dos vídeos › Identidade): envie o PNG da logo (de preferência sem fundo) e escolha o canto
  de cima, o tamanho (até 18% da largura) e a opacidade. Ela entra depois do gancho. Vem desligada.
- A **tela final** (curte + segue) usa o nome, o @ e a foto do canal. Para usar uma arte própria, salve-a como
  `D:\CortesApp\app\marca\tela_final.png` (1080×1920).
- **Regras do canal** (o que o Claude prioriza e evita) ficam em Configurações e podem ser editadas a qualquer hora.

## Referências
Em **Referências**, cole o link de um canal ou de vídeos que vocês querem usar como modelo.
- O app estuda o ritmo, o tipo de gancho, as legendas e o uso de memes desses vídeos, e escreve um guia de estilo.
- Marque **"Usar nos lotes"** para o guia orientar as próximas escolhas.

## Dia a dia (1.4.1)
- **Pedido para este vídeo** (com o Claude ligado): no Estúdio › Análise, escreva ou **fale** (botão do microfone) o que
  quer, por exemplo “foque nas partes engraçadas” ou “quero um corte só da história do violão”. O áudio é transcrito no
  seu PC (sem internet) e vira texto para você conferir. O Claude segue o pedido antes das regras do canal; privacidade,
  os 5 cortes com 2 longos e “nada de encher linguiça” continuam valendo, e se não der ele avisa na revisão
  (“Não deu para…”). Na revisão, **Refazer com outro pedido** refaz só a escolha (aproveita a transcrição).
  Sem IA, o campo fica apagado. Se o navegador perguntar, permita o **Microfone** (cadeado ao lado do endereço).
- **Hoje:** na hora de cada post aparece a faixa **Hora de postar** com o texto pronto (ligue **Avisar na hora** para o
  Windows avisar também). Vídeos que sobraram de dias anteriores e lotes no mesmo horário aparecem num cartão com
  **Agendar no próximo dia livre**. Uns 2 dias depois de postar, **Como foram os posts?** pede views, curtidas e
  comentários (some as redes). O cartão do disco diz para quantos dias de gravação ainda dá e sugere apagar as cópias
  de lotes já postados (com confirmação; os vídeos prontos ficam). Com a série ligada, o cartão da meta oferece
  “O app ouviu R$ 412 no fechamento. Usar?”.
- **Publicar:** além do título e das hashtags, um **comentário para fixar** (copie, comente no vídeo e fixe) e o guia
  **Agendar o dia inteiro de uma vez** (TikTok Studio, Meta Business Suite e YouTube Studio, todos grátis).
- **Meus cortes:** **Selecionar** marca vários vídeos e **Exportar** copia para uma pasta ou pen drive (com um .txt da
  legenda de cada um). O disco C: não é usado.
- **Mandar para o celular:** mostra um QR; com o celular no mesmo Wi-Fi, aponte a câmera e toque em **Baixar o vídeo**.
  O link só funciona enquanto a janela está aberta e só na rede de casa.
  - Na 1ª vez, o **Firewall do Windows** pergunta se o Python pode usar a rede: marque só **Redes privadas** e clique em
    **Permitir acesso**. Se clicou em Cancelar: Iniciar › “Permitir um aplicativo pelo Firewall do Windows” › Python ›
    marque **Privada**. A rede do PC precisa estar como “Rede privada” (Configurações › Rede e Internet › Wi-Fi).
- **Revisão:** o selo **R$ … · conferir** de cada corte mostra os valores que vão virar pop-up, para **Corrigir** ou
  **Tirar**. Em **Mais ajustes**, marque **É a pergunta do resultado** (“chuta aí quanto eu fiz”). Com mais de 4
  vídeos, eles aparecem separados em GoPro e Celular, com a hora da gravação e as marcas HiLight.
- **HiLight e “marca essa”:** apertou o botão HiLight da GoPro ou falou “marca essa” na hora? A escolha (mesmo sem IA)
  dá preferência a esse momento.
- **Dois PCs:** Configurações › Canal › **Levar o canal para outro PC** exporta um .zip (regras, referências, nomes,
  hashtags, estilo, foto e a série com a meta) e importa no outro PC, mostrando antes o que muda. Os dias da meta se
  juntam (no mesmo dia com valores diferentes, vale o do pacote). Senhas e chaves nunca vão.
- **Estilo dos vídeos por canal:** em Estilo dos vídeos, escolha o canal no alto. Canal sem estilo próprio usa o geral.
- **Chave da API:** ao escolher a chave, o app já põe o modelo mais barato e um teto de US$ 10 por mês (dá para mudar).
- A **previsão de tempo** de cada etapa aprende com os últimos lotes deste PC.

## Atualização assinada (1.7.2)
Cada versão publicada leva um `versao.sig` (ao lado do `versao.json`) com uma assinatura **Ed25519**. O app confere
antes de oferecer a atualização e o atualizador confere de novo o pacote baixado, arquivo por arquivo, antes de trocar
qualquer coisa. Versão sem assinatura válida **não instala** (a tela explica). Detalhes técnicos em
`cortes_app/assinatura.py`.

**Para quem publica (a dona):**
1. Uma vez só: `python scripts\gerar_chaves.py --privada E:\cofre\destaq-principal.chave` e
   `python scripts\gerar_chaves.py --privada E:\cofre\destaq-reserva.chave --nome reserva` (FORA da pasta do
   repositório; o script recusa dentro). Cole as duas chaves PÚBLICAS impressas em `cortes_app/assinatura.py`
   (`CHAVES_PUBLICAS`, principal e depois reserva). Guarde a reserva fora do PC e faça cópia das duas privadas.
2. Em cada versão: commit do código → `versao.json` com a versão e esse commit →
   `python scripts\assinar_versao.py --chave-privada E:\cofre\destaq-principal.chave --conferir-github fireleozin/Videos`
   (com o commit já no GitHub) → commit do `versao.json` + `versao.sig` juntos e push.
3. Chave principal perdida ou vazada: a próxima versão sai assinada pela **reserva** e já traz um par novo em
   `CHAVES_PUBLICAS` (o script confere que a versão anterior conhece a chave usada).

**Transição:** quem está na 1.7.1 ou antes atualiza para a 1.7.2 normalmente (essas versões não conferem). A partir da
1.7.2, só versões assinadas. Enquanto `CHAVES_PUBLICAS` estiver vazio, a conferência fica desligada (ninguém fica preso
por esquecimento), por isso preencha ANTES de publicar a 1.7.2.

**Modo de recuperação** (alguém preso, por exemplo numa versão que não aceita mais a assinatura): feche o app, baixe o
`instalar.bat` do repositório oficial e rode na pasta do app (ex.: `D:\CortesApp`). Ele instala a versão do
`versao.json` sem conferir a assinatura, mantendo `dados\` (lotes, canais, chaves protegidas). Use só sabendo de onde
o arquivo veio.

## Se algo der errado
- **Pedir ajuda:** no rodapé do menu, **Ajuda: diagnóstico e problemas** › **Copiar diagnóstico** (cole na conversa; também
  em Configurações → Sistema → Ajuda; leva a ficha do PC, o teste da placa e o fim do registro do app e da atualização) ou
  **Relatar problema** (escreva o que houve; o app guarda o relato em `dados\relatos` e copia o texto). Chaves, senhas,
  e-mails e nomes são tirados antes.
- **"Claude Code não está conectado":** abra `Entrar no Claude.bat` e faça o login de novo.
- **Ficou travado depois de desligar o PC:** abra o lote e clique em **Tentar de novo**. O que já tinha sido
  baixado ou transcrito é reaproveitado.
- **Vídeo saiu com problema:** o crítico de qualidade mostra avisos em cada vídeo pronto. Ajuste e use
  **Renderizar de novo**.
- **Erro estranho:** em `D:\CortesApp\app\dados\lotes\<lote>\log.txt` está o registro do que aconteceu.

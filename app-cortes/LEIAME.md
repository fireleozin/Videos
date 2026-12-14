# Estúdio de Cortes — guia rápido

App que roda no seu PC e transforma os vídeos do Danilo (GoPro HERO8 e celular) em:
- **Cortes**: 5 vídeos curtos verticais por lote (TikTok, Reels, Shorts, Facebook), pelo menos 2 com mais de 1 minuto;
- **Edição completa**: um vídeo longo para o YouTube (deitado ou em pé), com capítulos e legenda.

Tudo é processado no seu computador. A tela abre como um site, numa janela própria.

## Regra 0: nada no disco C:
O app inteiro fica numa pasta do **D:** (sugestão: `D:\CortesApp`). Isso inclui o programa, o Python, o FFmpeg,
o Claude Code, os modelos de transcrição, os caches, os arquivos temporários e até o perfil do navegador que abre
o app. O instalador se recusa a rodar se a pasta estiver no C:.

## Instalar (uma vez, uns 15 minutos)
1. Crie a pasta **`D:\CortesApp`** (no PC do Danilo pode ser outro disco).
2. Coloque nela o arquivo **`instalar.bat`** que você recebeu e a **chave do GitHub** (o código do app fica num
   repositório privado; cada pessoa tem a sua chave, só de leitura). Dê dois cliques no `instalar.bat`.
3. Quando ele pedir, cole a chave (começa com `github_pat_`) e aperte Enter. Não tire print dessa tela.
4. Espere terminar. O instalador baixa o programa, o Python, as bibliotecas, o FFmpeg, o Claude Code, os emojis
   animados e o modelo de transcrição (uns 2,5 GB no total), tudo dentro da pasta.
5. No fim ele cria o atalho **Estúdio de Cortes** (Área de Trabalho e Menu Iniciar), pergunta se quer entrar no
   Claude (quem usa chave da API ou o modo Sem IA responde N) e abre o app.

**Para abrir o app:** atalho **Estúdio de Cortes**. Não tem janela preta. Para fechar: botão **Fechar** no rodapé do
menu lateral (ou o ícone perto do relógio › Sair).

**Para atualizar:** quando sai versão nova aparece o aviso "Versão x.y" no topo, ao lado do sino: clique nele e em
**Atualizar agora** (ou em Configurações › Sistema e atualizações).
Seus lotes, configurações, regras e foto do canal ficam. A chave do GitHub fica em Configurações › Sistema e atualizações
(o app avisa quando ela estiver para vencer).

## A rotina do dia
O app abre na tela **Hoje**: o que postar em cada horário do dia, os lotes que estão rodando (com o andamento),
os atalhos **Novo lote** e **Baixar vídeos** e o espaço livre no disco D:.

1. **Estúdio → Origem**: indique a **pasta** com os vídeos do dia, por exemplo `D:\Videos\Danilo\2026-12-14`.
   Dá também para arrastar arquivos ou colar links (YouTube, TikTok, Instagram, Google Drive).
   - A GoPro divide gravações longas em vários arquivos (GH01…, GH02…). O app junta sozinho.
2. **Formato**: escolha **Cortes** ou **Edição completa** e o enquadramento. O **Automático** segue o rosto de quem fala.
3. **Análise**: escolha como os momentos são avaliados:
   - **Assinatura do Claude** (recomendado);
   - **Chave da API** (opcional, cobrado à parte);
   - **Sem IA** (offline, pelos picos de áudio, risadas e ritmo da fala).
   Ligue o **desfoque de passageiros** quando for corrida real. Nas cenas encenadas, deixe desligado.
4. **Momentos**: o app mostra as sugestões com nota, motivo, prévia e horário de postagem.
   - Desmarque o que não gostar e ajuste o texto do gancho.
   - Para mexer nos tempos, use "Mais ajustes".
   - Clique em **Renderizar**.
5. Os vídeos prontos aparecem com a legenda do post para copiar, o horário e o botão **"Já postei"**.
   Eles ficam em `D:\CortesApp\app\dados\lotes\<lote>\prontos`, junto com a `agenda.csv` para a sua automação.
   - O vídeo longo do YouTube sai também com um `.srt` (legenda para enviar ao YouTube) e a miniatura.

**Horários:** 09h, 12h, 15h, 18h e 21h. Os cortes mais fortes e os longos vão para 18h e 21h.
Os cortes longos (+1 min) saem com no mínimo 65 s contando a tela final.

## Canais (cada um com suas regras e referências)
- O app vem com o canal **"Danilo (motorista de app)"**, já com as regras e 3 guias de referência dele:
  meta financeira, vlog pessoal e carros.
- Para cortar vídeos de outro criador, crie um canal novo em Configurações → Canais. As regras e as referências do
  Danilo **nunca** valem para outro canal.
- No Estúdio, escolha o canal antes de analisar.

## Baixar vídeo pelo link
- Cole o link em **Baixar mídia** (ou no Estúdio). Funciona com YouTube, TikTok, Instagram, Twitch, Kick e Google Drive.
- O baixador se atualiza sozinho uma vez por dia (o YouTube muda sempre).
- Se o site pedir login ("confirme que não é um robô", Instagram): em Configurações → Downloads, escolha o navegador
  em que você está logada (Edge, Chrome ou Firefox) e tente de novo.
- Sempre que der, prefira o **arquivo original** (cartão da GoPro, celular): o vídeo do YouTube é recomprimido e tem
  menos qualidade.

## Sobre o Claude no app
- **Assinatura (padrão):** usa o Claude Code instalado em `D:\CortesApp\ferramentas\claude`, logado na sua conta.
  - Gasta do mesmo limite de uso que você tem no chat.
  - Se o limite acabar no meio de um lote, o app faz as sugestões no modo sem IA e avisa.
- **Chave da API:** só se quiser. Fica em Configurações → Acesso ao Claude, e é cobrada à parte no console.anthropic.com.
  - Você escolhe o modelo, e o app mostra o custo estimado por lote. Para um dia de ~36 min de gravação, fica em
    uns US$ 0,35 no Opus (melhor), US$ 0,18 no Sonnet e US$ 0,01 no Haiku (econômico: com US$ 10, dá centenas de lotes).
  - O app mostra quanto já gastou no mês e aceita um teto: ao chegar nele, passa sozinho para o modo Sem IA.
- **Sem IA:** funciona sem internet. As sugestões são mais simples, mas o resto do app é igual.

## Dicas de gravação (GoPro HERO8 Black)
- Use a lente **Linear**: o carro distorce menos e o recorte vertical do rosto fica melhor.
- **4K a 30 fps** está ótimo. O app reduz para 1080p no final.
- Evite música alta tocando no carro: dá problema de direitos autorais (strike).

## Privacidade
- Endereços e nomes de passageiros ditos pela voz do app de corrida ("desembarque de Fulano") viram ••• na legenda
  e ficam sem som. Dá para desligar em Configurações → Edição.
- O desfoque de rostos de passageiros liga e desliga em cada corte.

## Limpeza automática do disco
- O app apaga sozinho os vídeos originais que ele mesmo baixou ou juntou, alguns dias depois do lote ficar pronto
  (padrão: 3 dias; dá para mudar ou desligar).
- Nunca apaga os vídeos prontos, as pastas do seu PC nem as cópias do cartão SD.

## Aparência e identidade do canal
- **Tema da interface** (cores do app): Faixa (padrão, amarelo sobre asfalto), Painel noturno ou Grafite, em
  Configurações › Sistema e atualizações › Cores do app.
- Em **Estilo dos vídeos** você escolhe:
  - o estilo pronto (Padrão, Neon, Minimal, Podcast, Gamer), as cores e a posição do gancho e da legenda;
  - o selo do canal (foto e a chave de mostrar; o **nome e o @ ficam em Configurações › Canal**), a marca-d'água e
    os efeitos (emojis de reação e zoom nos cortes);
  - os comentários na tela (frases curtas de "narrador", escritas pelo Claude; vêm ligados, mas só aparecem
    quando o lote é analisado com o Claude) e a cor por quem fala (em teste e desligada: a fala de outra pessoa,
    como uma passageira, fica rosa; com barulho do carro pode errar, então confira na prévia).
- A **tela final** (curte + segue) usa o nome, o @ e a foto do canal. Para usar uma arte própria, salve-a como
  `D:\CortesApp\app\marca\tela_final.png` (1080×1920).
- **Regras do canal** (o que o Claude prioriza e evita) ficam em Configurações e podem ser editadas a qualquer hora.

## Referências
Em **Referências**, cole o link de um canal ou de vídeos que vocês querem usar como modelo.
- O app estuda o ritmo, o tipo de gancho, as legendas e o uso de memes desses vídeos, e escreve um guia de estilo.
- Marque **"Usar nos lotes"** para o guia orientar as próximas escolhas.

## Se algo der errado
- **"Claude Code não está conectado":** abra `Entrar no Claude.bat` e faça o login de novo.
- **Ficou travado depois de desligar o PC:** abra o lote e clique em **Tentar de novo**. O que já tinha sido
  baixado ou transcrito é reaproveitado.
- **Vídeo saiu com problema:** o crítico de qualidade mostra avisos em cada vídeo pronto. Ajuste e use
  **Renderizar de novo**.
- **Erro estranho:** em `D:\CortesApp\app\dados\lotes\<lote>\log.txt` está o registro do que aconteceu.

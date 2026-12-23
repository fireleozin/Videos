# Projeto atual: canal do Danilo (motorista de aplicativo)

Instruções fixas da dona do projeto. O projeto anterior (cortes das lives do Alanzoka, pasta `cortes/`)
foi encerrado; fica só como histórico.

## REGRA 0 — nada no disco C: do PC da usuária
(Vale para o PC da usuária. No PC do Danilo o app pode ficar no disco que houver, inclusive o C:: o instalador
pergunta e só instala no C: com confirmação.)
- Tudo do app fica no **D:** (sugestão: `D:\CortesApp`): programa, Python, FFmpeg, modelos do Whisper, caches
  (pip, Hugging Face, yt-dlp, deno), arquivos temporários (TEMP/TMP), downloads, lotes e vídeos prontos.
- Instalador e `iniciar.bat` devem forçar essas pastas para o D: (variáveis de ambiente) e nunca usar winget,
  instaladores ou caches que gravem no C:. O C: está quase cheio.
- O mesmo vale para o Claude Code usado pelo app (binário e configuração no D:, via CLAUDE_CONFIG_DIR).
- **Exceção aprovada em 15/12:** o "Visual C++ Redistributable" do Windows (~25 MB, exigido pelos modelos de voz e pelo
  VoiceStudio) pode ir para o C: quando faltar, porque não tem como ficar no D:; o app sempre pede confirmação antes.
- **Exceção aprovada em 17/12:** o atalho "Abrir o Estúdio quando o Windows ligar" (~2 KB, pasta Inicializar do
  Windows, no C:). A opção vem desligada; o atalho só é criado se a pessoa ligar, e desligar apaga.

## O app (`app-cortes/`)
- App local em Python/Streamlit que roda no PC Windows da usuária (AMD Radeon RX 6600). Guia: `app-cortes/LEIAME.md`.
- Dois modos: **Cortes** (vídeos curtos 9:16 para TikTok, Reels, Facebook e Shorts) e **Edição completa**
  (vídeo longo do YouTube, 16:9 ou 9:16).
- GoPro do Danilo: **HERO8 Black** (arquivos GH = H.264; divide em capítulos de ~4 GB).
- Fontes: celular deitado (YouTube), celular em pé (redes de vídeo curto) e GoPro presa no carro
  (estrada e interior com passageiros). Algumas cenas são "novelinhas" encenadas com conhecidos.
- Regras de conteúdo que o Claude segue dentro do app: `app-cortes/regras.md` (editáveis pela usuária no app).
- **IA paga é um "plus", não uma dependência** (decisão de 13/12): o app tem que cortar, editar, legendar, fazer
  transições, música e memes bem SEM Claude. A dona estoura o limite da assinatura na semana e o Danilo (quem mais vai
  usar) terá no máximo ~US$ 10/mês. Acesso ao Claude: assinatura via Claude Code, chave da API (com escolha de modelo
  Opus/Sonnet/Haiku e custo estimado por lote) ou Sem IA. Avaliar IA local grátis (llama.cpp Vulkan na RX 6600).
- Num produto vendido, nunca usar a assinatura pessoal: cada cliente usa a própria chave de API ou o modo Sem IA.
- Paleta da interface deve ser própria (não roxo como a referência Cortes Studio PRO).
- Fase futura: monitor de lives de streamers (cortes de lives).
- Só ferramentas gratuitas. A usuária autorizou instalar o que for útil para o app, desde que seja grátis.
- Toda nova função deve passar pelos agentes críticos (funções/robustez no Windows, interface/design, qualidade
  visual dos vídeos) antes de ser entregue.
- **Agente de premissas (pedido da usuária em 13/12):** em toda construção nova, rodar também um agente que NÃO revisa
  o código entregue, e sim questiona as premissas: se coloca no lugar da usuária e do Danilo usando o app de verdade,
  aponta o que eles esperariam encontrar e não encontram (ex.: escolher a pasta de download, que faltou), traz ideias
  novas e pontos relevantes para o projeto. Ele roda antes de construir (para o plano) e de novo antes de entregar.
  As sugestões dele são levadas à usuária com opinião crítica (o que vale fazer já, depois ou não fazer).
- **Nota mínima dos críticos (pedido da usuária em 13/12):** cada crítico dá nota de 0 a 100 em cada área que avalia
  (funções/robustez no Windows, interface/design, qualidade visual dos vídeos). Uma entrega só é aprovada com **90 ou
  mais em todas as áreas**; abaixo disso, corrige e passa de novo pelo crítico.

## Regras do canal que valem sempre
- **5 cortes por lote**, e **pelo menos 2 com mais de 1 minuto**: o vídeo final deve ter no mínimo 65 s
  (monetização do TikTok). Nunca encher linguiça (nem silêncio) para chegar a 1 min.
- **Tela final ("gostou do corte? curte/segue") e marca d'água: opcionais e DESLIGADAS por padrão** (decisão da
  usuária: o canal é para divulgar o próprio Danilo; ninguém vai recortar). Não usar nos vídeos de exemplo.
- **Horários de publicação: 09h, 12h, 15h, 18h e 21h.** Os cortes mais fortes e os longos vão para 18h e 21h.
- Música no carro: sem detector e sem bloqueio automático (a usuária aceita o risco de strike). Transmissões com
  direitos (futebol etc.) seguem como cuidado nas regras editáveis do canal.
- Desfoque de passageiros: opcional por vídeo (desligado nas cenas encenadas).
- **Placas e palavrões (decisão de 15/12, canal do Danilo):** placa de carro sempre desfocada desde o primeiro quadro em
  que aparece, em todos os modos (cortes, edição, narração); "pi" (bipe) nos palavrões falados, com a legenda disfarçada
  (C*RALHO). Legenda (narração e cortes): estilo "branca" — caixa alta, maior, palavra por palavra e com as gírias do jeito que ele fala.
- **Memes de reação de terceiros (decisão de 13/12):** a usuária aceita o risco de strike e quer uma biblioteca de memes
  (clipes, imagens e sons) pronta para usar. Os arquivos são baixados no PC dela (D:), nunca guardados no GitHub, que é
  público; o app só traz a lista de links e as etiquetas (risada, choque, vergonha…).
- Identidade do canal (nome, @, foto) ainda vai ser definida pelo Danilo; até lá o app usa a marca provisória.
- **Música do YouTube e efeitos prontos (decisão de 14/12):** a usuária aceita o risco de strike e quer buscar/baixar
  música do YouTube dentro do app, música no ritmo da batida, importar packs de motion/transições, editor de efeitos
  com linha do tempo e memes/comentários automáticos. São funções do APP, para todos os canais (não só o do Danilo);
  só o conteúdo (regras, referências, dicionário, série/meta) é por canal. Avisar o risco na tela (a usuária é a
  empresária do Danilo e ele já concordou com o risco). Packs:
  o app importa arquivos que ela tiver; nunca baixar nem indicar material pirata; arquivos nunca vão para o GitHub.

## Estratégia de conteúdo do Danilo (passada por ele em 13/12) — vale SÓ para o canal "danilo"
- Canais dele: YouTube https://youtube.com/@danillo_pereira e Instagram @danill00 (antes era canal de carro; está
  mudando para algo mais pessoal).
- Pilares:
  1. **Meta financeira (principal):** motorista de app + estagiário na Mercedes, meta de **R$ 30 mil no ano**; mostrar
     disciplina e disposição, quanto faturou, onde aloca o dinheiro (investimentos). Referências: Clandestino (IG
     @oclandesttino), Guto Machado (YT @gutomachadooficial, IG @gutomachadooficial), Creuzin (IG @creuzin_driver),
     Uber 99 Life (YT @uber99life, IG @uber99life).
  2. **Vlogs pessoais** (viagens, conquistas, bons momentos, carro): maior referência Renato Garcia (YT @renatogarciayoutuber).
  3. **Carros** (esporádico): ACF Performance, Lucas Fontana.
  4. **Finanças/investimentos** (juntar grana do Uber e investir).
- Equipamento: Galaxy S26 Ultra, GoPro HERO8, Galaxy S22 (para lives), softbox, microfone fraco (a limpeza de voz
  do app ajuda; um microfone de lapela barato melhoraria muito).
- **Referências são POR CANAL:** as do Danilo nunca podem influenciar cortes de outros criadores (ex.: Alanzoka).
  O app tem "canais", cada um com regras e referências próprias.

## Fila combinada com a usuária (23/12)
- **1.7.9:** qualidades reais do link em Baixar mídia, áudio em MP3/M4A/WAV, Facebook.
- **Depois, uma por versão:** aba **Biblioteca** (tudo que foi baixado ou criado: vídeos, áudios, músicas, memes, efeitos e
  vozes clonadas; ouvir, ver o tamanho, mostrar na pasta e excluir); **modo claro/escuro** com botão ao lado do sino;
  **"Conecte suas contas"** nos Primeiros passos (YouTube/Instagram e Claude, opcional, com pular).
- **Atualização maior: aba Tutoriais.** Item no menu da esquerda logo acima da linha do disco e do "Liberar espaço",
  ensinando os usuários a usar a maioria das funções do app.

# Roteiro do produto — Estúdio de Cortes

Referência de produto enviada pela usuária: **"Cortes Studio PRO"** (app de terceiros compartilhado no Facebook,
9 telas). Objetivo: replicar o que faz sentido e ficar **melhor** no nosso. Este arquivo é a memória dessa
referência entre sessões — leia antes de mexer na interface.

## Telas da referência (descrição fiel)

**Visual geral**: tema escuro, destaque roxo/violeta (#7C5CFF aprox.), cantos arredondados, cartões com borda sutil,
fonte sem serifa (Inter), ícones de traço fino (estilo lucide). Barra lateral fixa com logo "Cortes Studio PRO —
Estúdio local de cortes", botão grande **"+ Novo corte"** (atalho N), seções **CRIAR** (Estúdio, Personalizar,
Baixar mídia), **ACERVO** (Meus cortes com contador, Monitor de lives com badge vermelho), **COMPARTILHAR**
(Publicar), embaixo **Aparência**, cartão **Armazenamento** (discos C:/F: com GB livres e barra), versão
"v0.49.6 · Tudo processado localmente". Cabeçalho: trilha (breadcrumb), **busca global** (Ctrl K), indicador
**"Renderizando 2 de 5 ▬▬ 64%"**, sino de notificações, tema claro/escuro, ajuda, idioma (PT).

1. **Estúdio (assistente em 4 passos)**: Origem (vídeo escolhido) → Formato (layout e duração) → Análise
   (legendas e IA) → Momentos (revise e exporte). Botões "Usar vídeo de exemplo" e "Histórico de análises".
   - Origem: cartão do vídeo (miniatura com duração, título, "YouTube · 06:44 · 1080p · 212 MB · baixado em 04 dez")
     + botões Enviar arquivo / Biblioteca / Link.
   - Formato do corte (cartões com mini-ícone): **Vertical** (fundo desfocado 9:16), **Enquadrado** (corte
     central 9:16), **Original** (sem reenquadrar), **Tela dividida** (webcam + vídeo), **Modo React** (reação +
     corte), **Card Social** (perfil + vídeo). Duração por corte em chips (10/15/30/45/60/90 s), Quantidade
     (– 5 cortes +), Qualidade (720p/1080p).
   - Legendas e análise: modelo Whisper (Tiny/Base/Small/Sem), idioma (PT-BR); "Como avaliar os momentos":
     **Heurísticas (OFFLINE)**, IA local Ollama, OpenAI (ONLINE), Gemini (ONLINE). Selo "100% local".
     "Mais opções: reutilizar transcrição revisada · identidade do canal".
   - Coluna direita **Prévia ao vivo** num celular 9:16: título-gancho em caixa vermelha no topo, legenda grande
     embaixo (palavra destacada em amarelo), identidade do canal (avatar redondo + "Seu Canal @seucanal").
     Resumo: Saída "5 cortes × 30s · 1080p", Legendas "Whisper Base · PT-BR", Tempo estimado "~3 min nesta
     máquina". Botão grande **"Analisar e encontrar momentos"**.
2. **Momentos encontrados**: player grande do vídeo original; **Linha do tempo** com barras de intensidade da fala
   e picos de áudio, faixas roxas marcando #1…#5, zoom, **"+ Marcar trecho manual"**. Lista à direita ordenável
   (**Melhor nota / Ordem no vídeo**, "5 de 5 selecionados"); cada cartão: miniatura vertical com duração,
   "#1 01:12–01:42", título, **anel de nota** (92, verde/amarelo), etiqueta do motivo ("Risadas · pico de áudio",
   "Palavras-chave · ênfase", "Densidade de fala", "Pico de áudio"), botões ▶ / Título / Legenda / **Renderizar**.
   Topo: "Ajustar análise", "Revisar transcrição". Rodapé fixo: "✓ 5 momentos selecionados · 2 min 30 s no
   total · Vertical 1080p" + "Exportar transcrição" + **"Renderizar 5 cortes"**.
3. **Personalizar corte**: cria uma NOVA versão de um corte pronto (o original nunca é alterado). Origem (trocar),
   layout da nova versão (os 6 formatos), ajustes com toggles: Novas legendas (Whisper), **Microajuste de cor e
   zoom** (contraste e zoom 102%), **Espelhar horizontalmente**, **Identidade do canal** (nome, @ e logo no vídeo);
   Título no vídeo (com emoji), Hashtags para copiar (chips). Prévia **Antes / depois** (abas: Antes/depois, Só
   nova versão, Sobrepor). Botão "Gerar nova versão".
4. **Baixar mídia**: "Comece por um link" — campo de URL com **detecção da plataforma** ("YouTube detectado"),
   botão Colar, formato (MP4 · H.264), qualidade (Até 1080p), aviso "Baixe apenas conteúdo que você pode usar",
   botões **Apenas baixar** / **Baixar e criar cortes**. "Funciona com YouTube, Twitch, Kick, Instagram, TikTok".
   **Fila de downloads** (miniatura, barra %, MB/s, tempo restante, pausar) e **Downloads recentes** (cartões com
   miniatura e "Usar no estúdio").
5. **Meus cortes** (biblioteca): "24 cortes · 1,2 GB", busca por título/hashtag, filtros (Todos/Estúdio/
   Monitor/Personalizados), Formato, ordenação, grade/lista. Cartões verticais com selo **Publicado/Agendado**
   (ícone da rede), duração, título, data · 1080p; ao passar o mouse: ▶, **Publicar**, baixar, copiar,
   personalizar, mais.
6. **Monitor de lives**: monitor ativo (verifica canais a cada 60 s), métricas (canais 5/6, ao vivo agora,
   blocos hoje, sugestões novas, disco livre); tabela de canais (avatar, plataforma, status AO VIVO/Aguardando/
   Pausado, "Gravando bloco 3 · 08:12", configuração "Vertical · 3 × 30s · Enviar para revisão", hoje "3 blocos ·
   9 sugestões", pausar/editar); **grava blocos de ~15 min das lives e sugere cortes**; "Blocos recentes"
   (REC/Revisar/Pronto); registro de atividade.
7. **Publicar nas redes**: modos **Publicação assistida** / Envio direto. Vídeo (compatível com Shorts, TikTok,
   Reels; baixar no dispositivo); **Textos da publicação** sugeridos pela análise (título 48/100, descrição,
   hashtags em chips); **copiar Título / Descrição / Tudo**; dica "YouTube: título e descrição separados; TikTok
   e Instagram: tudo como legenda"; **Onde publicar** com botões que abrem YouTube Studio / TikTok Studio /
   Instagram; prévia "Como vai aparecer" por rede (Shorts/TikTok/Reels); "confirme que você tem direitos".
8. **Conecte suas contas (envio direto)**: guia passo a passo por rede (YouTube 2 de 5 concluídas, TikTok,
   Instagram): criar projeto e habilitar a YouTube Data API v3, tela de consentimento, cliente OAuth "Desktop
   app", importar o JSON e autorizar, revisar antes de enviar. Credenciais no cofre do sistema.
9. **Aparência dos cortes**: estilos prontos (**Padrão, Neon, Minimal, Podcast, Gamer**, "Salvar como estilo");
   abas Título / Legenda / Identidade / Posições; Título no vídeo (fonte, cor, tamanho %, largura máxima %),
   **fundo do título** (paleta de cores, opacidade, espaçamento entre linhas), **posição no quadro** (grade 3×3 +
   sliders horizontal/vertical %, arrastar na prévia); prévia ao vivo com abas Vertical/Enquadrado/Dividida/React
   e troca do vídeo de fundo; Desfazer / Restaurar padrão / Salvar ajustes ("vale para Estúdio, Personalizar e
   Monitor").

## Fases

### Fase 1 — base (agora)
Motor (pronto): transcrição local, escolha de momentos com Claude + crítico editorial, edição completa, cortes,
enquadramentos (rosto, duplo, cinema, vertical), cortes secos sem perder risadas, legendas animadas, gancho,
marca d'água, tela final, GoPro, desfoque, referências de estilo, crítico visual.
Interface nova (web local, React) no padrão visual da referência:
- Estúdio em passos (Origem → Formato → Análise → Momentos), com modos **Cortes** e **Edição completa**.
- Momentos com linha do tempo de picos de áudio, cartões com anel de nota e motivo, rodapé de seleção.
- Prévia ao vivo num celular; Baixar mídia (link com detecção de plataforma + fila); Meus cortes (biblioteca);
  Publicação assistida (copiar textos + abrir os estúdios das redes); Aparência (estilos e posições);
  Referências; Configurações; indicador de renderização no topo; armazenamento na barra lateral.
- **Memes**: emojis de reação e zoom ("punch-in") nos momentos de impacto, só quando fizer sentido e quando as
  referências usarem esse recurso.
- Avaliação sem chave: **heurísticas offline** (picos de áudio, risadas, densidade de fala) como alternativa grátis.

### Fase 2 — personalização
Personalizar corte (nova versão, antes/depois, espelhar, microajuste de cor/zoom), layouts Modo React e Card
Social, estilos salvos, efeitos sonoros, B-roll de estrada automático.

### Fase 3 — automação
Monitor de lives (gravar blocos e sugerir cortes), envio direto (YouTube Data API com OAuth; TikTok e Instagram
exigem app aprovado), integração com a automação de postagem que a usuária já tem, métricas do canal para
recalibrar as notas.

## Pendências antes de vender o app
- **Previsão do tempo (tela Hoje, 1.3.1):** Open-Meteo grátis é só para uso não comercial; antes de vender o app,
  trocar por plano pago ou MET Norway (grátis com atribuição). O código fica todo em `cortes_app/clima.py`.
  (1.7.2: confirmado de novo. O cartão já é neutro fora do tipo Motorista — sem "pico de corrida" —, mas o
  serviço continua o mesmo: **não pode ir num produto vendido** sem a troca.)
- **App neutro (1.7.2, auditoria `docs/AUDITORIA_GENERICO.md`):** feito — canais com tipo (Vlog, Motorista de app,
  Podcast/entrevista), renomear/apagar/canal padrão, regras do lote e identidade por canal, migração do canal do
  Danilo com teste de ouro, regras.md e referências iniciais neutras, prompts e textos neutros fora do tipo
  Motorista, chave do GitHub só no modo da dona. Falta: **Desafio do canal** (seção 4 da auditoria: a "Série" ainda
  fala em "Meta do ano", "R$" e "Quanto o {nome} fez"), tipos Games/Receitas/Fitness (desenho pronto em
  `cortes_app/canais.py`, `disponivel: False`), P9 (testar o modo sem IA em 1 vídeo de cada tipo; "Mercedes/estágio"
  ainda no léxico do tema motorista em `heuristica.py`), crédito da fonte, layout câmera + jogo, `VISIVEIS` da
  narração por tipo, histórico de novidades (`ModalNovidades.tsx`) e os mocks da interface ainda citam o Danilo.

## Ideias avaliadas (decisões da usuária)
- **Remotion (legendas/textos animados):** avaliado em 13/12. Funciona local, sem nuvem. É bem mais lento que o
  FFmpeg, precisa de Node.js + Chromium e a licença é grátis só para até 3 pessoas. Se entrar, que seja híbrido: o
  Remotion desenha só a camada transparente de cima (legenda animada, gancho, emojis) e o FFmpeg junta. Fica como
  "estilo animado" opcional na Aparência, depois que o app estiver no uso diário. Antes, fazer um teste lado a
  lado com um corte do Danilo.
- **Download "só dos trechos" de links do YouTube:** descartado. O ganho é pequeno, perde o critério de rosto e
  piora a revisão. No lugar: baixar inteiro e a limpeza automática apaga o original depois.
- **Detector de música / risco de strike:** descartado. A usuária aceita o risco.
- **Modo novelinha:** descartado. Basta o desfoque liga/desliga em todas as telas.
- **Tela final e marca d'água:** opcionais e desligadas por padrão.
- **IA local (Qwen3.5-4B via llama.cpp):** testada em 13/12. Inventou valores, errou português e não soube escolher
  momentos (0/22). Não entra no instalador. No lugar: modo sem IA v2 (21/22 no teste com um dia do Danilo) com
  gerador de ganchos por modelos de texto.
- **Detector de risada (YAMNet):** funciona e é barato, mas nos vídeos do Danilo quase não há risada (ele grava
  sozinho). Fica para quando houver cenas com passageiros/encenadas.

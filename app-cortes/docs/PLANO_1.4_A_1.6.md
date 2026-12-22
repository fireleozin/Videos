# Plano completo pós-brainstorm (versões 1.4.0 → 1.6.0)

Regras: funções valem para TODOS os canais (só conteúdo é por canal); só ferramentas grátis; arquivos de terceiros
baixados no PC (D:), nunca no GitHub; checagem de segurança em todo download; IA paga é opcional; cada entrega passa
por críticos (funções/robustez Windows, interface, qualidade de vídeo) com 90+ e pelo agente de premissas.

## 1.4.0 — Inteligência dos cortes e da edição (em construção)
Seleção (sem IA e com Claude):
- A1 Início forte: nota de gancho 0–3 s; puxar o início para a frase-gancho até 5 s antes; não abrir em quadro sem rosto.
- A2 Tirar repetições (retakes) e "é…" longos de dentro do corte; manter o "mano"/voz; cold open sugerido (desligado).
- A3 Filtro de lixo e privacidade: voz de GPS/app, despedidas, oração fora; palavras duvidosas do Whisper escondidas
     da legenda; endereço/nome de passageiro com bipe.
- A4 Variedade entre os 5 (no máximo 1 "fechamento do dia" por lote; mistura de pilares).
- A5 Usar sinais já calculados (risada, tom de voz, reação, energia); corrigir fim pendurado em "…".
- A6 Longos com 65–90 s (não "o máximo possível").
- A7 Arco do dia entre arquivos (meta → meio → fechamento) com selos de horário.
- A8 Claude: citação literal obrigatória e conferida (antialucinação); nota do revisor entra na força; repor longo
     rejeitado com reserva.
- A9 Nomes escritos certo (hotwords por canal: Comfort, Black, 99, Mercedes…).
- A10 Registrar as decisões dela (aprovou/descartou/editou/postou) para calibrar depois.
Edição/render:
- B1 Enquadramento decidido por cena (legenda para de pular; 2 rostos = tela dividida com legenda na emenda).
- B2 Zoom no pico da voz; zoom dos cortes de pausa só em começo de frase.
- B3 Vídeo HDR/10 bits do celular convertido (cores certas; AMF aceita).
- B4 Bipe/ocultação na legenda e no áudio (consome A3).
- B5 Selos de horário (A7) e selo da série por canal ("DIA N · META 30K" ou "EP N"), desligado por padrão.
- B6 Memes automáticos da biblioteca (no máximo 1 por corte, só em pausa), liga/desliga por corte.
- B7 Comentários automáticos sem IA (moldes por gatilho), liga/desliga por corte.
- B8 Cold open (se ligado no corte).
- B9 Volume padronizado −14 LUFS; PC não dorme durante o lote.
Interface (a fazer na 1.4.0):
- C1 Revisão: ver e ligar/desligar por corte memes automáticos, comentário automático, cold open; ver o que foi
     podado (retakes) e desfazer; ver o que foi escondido/bipado.
- C2 Configurar a série do canal (texto, valores, ligado) e o faturamento do dia (para o selo da meta).
- C3 Explicações didáticas (o que cada coisa faz, com exemplo visual) e "o que mudou" depois de atualizar.

## 1.5.0 — Música, ritmo e efeitos prontos
- D1 Música do YouTube dentro do app: buscar pelo nome, ouvir trecho, baixar só o áudio para o D:, usar no corte com
     a voz por cima (ducking); aviso de risco de strike na tela (todos os canais).
- D2 Pasta de músicas livres (Biblioteca de Áudio do YouTube, Pixabay) como alternativa sem risco.
- D3 Música no ritmo da batida: detectar batidas e encaixar cortes de cena, pop-ups e zoom.
- D4 "Efeitos prontos": lista curada (Mixkit, Pixabay, Pexels, Freesound CC0/CC-BY com crédito, Coverr) baixada no PC
     com checagem de segurança (só mídia, domínio oficial, tipo real, ffprobe, hash); importar pack próprio da usuária
     (mesma checagem); escolher onde entra e prévia.
- D5 Animações próprias do app (sem licença de terceiros): contador de R$ subindo, seta, círculo, "curte e segue",
     sininho, moldura REC.
- D6 Extração de áudio (MP3 do vídeo) e/ou separar a voz do rádio do carro (Demucs, opcional, pesado) — depende da
     resposta dela.
     Feito na 1.5.0: só o MP3 (botão "Áudio MP3" nos vídeos prontos). Demucs fica para depois (PyTorch ~2 GB, lento
     na CPU da RX 6600; instalar sob demanda no D: quando for feito).
- D7 Legendas modernas: 1–2 estilos novos a partir de vídeos de referência dela.

## 1.6.0 — Editor e revisão fina
- E1 Arrastar início e fim do corte com margem de ±15 s, legenda acompanha, "voltar ao original".
- E2 Editor de efeitos com linha do tempo (velocidade, replay, congelar, zoom de impacto, tremor, transições, efeitos
     prontos), não destrutivo.
- E3 Zonas cobertas por plataforma (TikTok/Reels/Shorts) na prévia, com aviso se a legenda/selo cai sob os botões.
- E4 Vista da GoPro por quadros de referência (estrada/interior) para enquadrar sem rosto.

## Depois (com dados)
- F1 Aprender com o resultado dos posts (views/retenção) — quando houver ~50 posts.
- F2 IA local grátis na RX 6600 (llama.cpp Vulkan, 8–9B) como juiz dos melhores candidatos — só se ganhar no gabarito A10.
- F3 Embeddings locais (fronteiras/diversidade).
- F4 Amostragem para vídeos muito longos (horas de GoPro).
- F5 B-roll automático da própria GoPro cobrindo monólogos.
- F6 Edição completa com estrutura de história (meta → corridas → perrengue → fechamento → reflexão).
- F7 Capa/thumbnail automática (quadro de expressão forte).
- F8 Balanço de cor/exposição entre GoPro e celular, dia e noite.
- F9 Pendentes anteriores: barra da meta na Hoje, marcar momento na hora (HiLight/voz), modo noite, proteção da conta
     do motorista, afiliados/indicação, pacote do canal entre PCs, botão "pedir ajuda", calendário, etc.

## G — Faltas achadas na 2ª mensagem do concorrente (conferidas no nosso código)
- G1 "Meus trechos": marcar trechos à mão (sem IA) num vídeo e criar um corte, inclusive juntando até 5 vídeos
     (hoje só dá para ajustar cortes sugeridos; não há criar corte manual). Ótimo para novelinhas.
- G2 Logo própria em PNG com tamanho e posição (hoje a marca d'água é só texto; continua desligada por padrão).
- G3 Galeria (Meus cortes): seleção múltipla e "exportar" os prontos para uma pasta/pen drive (hoje é um por um).
- G4 Testes automatizados DENTRO do repositório (hoje os testes ficam só no rascunho) + rodar no GitHub Actions a
     cada versão (bateria fixa).
- G5 Atualização com assinatura criptográfica (Ed25519) do pacote da versão, verificada pelo atualizador.
- G6 "Copiar diagnóstico" e "Relatar problema" na barra lateral (era F9 "pedir ajuda"; subir para 1.4.x).
- G7 Previsão de tempo aprendida com as últimas execuções no PC.
- G8 "Mostrar mais sugestões": até ~15 candidatos com nota e justificativa (hoje 5 + 2 reservas).
- G9 Análise sob demanda para links longos (ler só o áudio, baixar só os cortes escolhidos) — útil para vídeos
     longos do YouTube e a fase de lives.
- G10 Escolha do modelo de IA local conforme a placa, com aviso se não cabe (junto do F2).
- G11 Modos Webcam + Conteúdo e React (fase futura de lives de streamers).
- G12 Interface em inglês (só se o app for vendido).

## Desenho aprovado pelo crítico de funções para G4 (testes) e G5 (assinatura)
- G4: app-cortes/tests/{unit,api,midia,lento,windows}, pytest com marcadores (rapido, midia, lento, windows, rede);
  fixtures app_isolado, video_sintetico (lavfi, inclusive HEVC 10 bits e rotação), transcricao_falsa,
  lote_sintetico, yt_falso/rede_falsa, servidor_real. Workflows: ci.yml (Ubuntu, rápido+api+mídia+build web),
  versao.yml (tag: Ubuntu completo + windows-latest), opcional semanal. Lote real NUNCA no repositório (fica na
  bateria local). AMF real só no PC dela; no CI testa-se a queda para libx264.
- G5: assinar um MANIFESTO (versão, commit, sha256 de cada arquivo) com minisign/Ed25519, publicado como asset do
  Release; verificado pelo atualizador ANTIGO antes de instalar dependências; chaves públicas embutidas (lista com 2
  para troca); chave privada num Environment "release" do GitHub com aprovação da dona, ou no PC dela com senha —
  nunca no repositório. Fixar uv e minisign com hash no instalar.bat; dependências com --require-hashes.

## Aprovado pela usuária em 14/12 (ideias do agente de premissas) — entram na 1.4.1
- H1 Comentário para fixar: sugerido junto com título/hashtags, para postar e fixar.
- H2 Resultado de cada post: campo para views/curtidas ~2 dias depois (base de reprise, horário aprendido, F1).
- H3 Vídeo para o celular pelo Wi-Fi (QR): link temporário, só na rede de casa, só enquanto o QR está aberto.
- H4 Marcar o momento na gravação: ler as marcas HiLight da GoPro (e "marca essa" falado) e priorizar o trecho.
- H5 Proteção da conta de motorista (parte simples): aviso + desfocar área à mão (tela do app de corrida, placa,
     rosto não autorizado) + lembrete "passageiro autorizou?".
- H6 Pacote do canal entre PCs: exportar/importar regras, referências, nomes, estilo, logo (nunca senhas/chaves).
- H7 Agendamento assistido: lembrete na hora de cada post com o texto pronto + guia para agendar o dia nas
     ferramentas grátis das redes.
Gancho padrão do canal do Danilo: "palavra em destaque" (os 6 estilos viram opções).
Legenda padrão do canal do Danilo: "Revelar" (estilo 4 da pesquisa). Os 9 estilos novos + "+ Emoji" entram como opções
(protótipo em scratchpad/legendas_pesquisa/scripts/estilos_novos.py; fontes OFL/Apache; corrigir a medição de texto
para usar OS/2 usWinAscent+usWinDescent como o libass). Fazer logo depois que o render da 1.4.0 terminar (mesmo arquivo
legendas.py), dentro da 1.4.0 se couber.
D4 (efeitos prontos): lista curada com 87 itens (52 sons CC0 do Freesound, 19 overlays, 12 transições, 4 elementos da
Mixkit) em app-cortes/efeitos_prontos/lista.json. No PC dela, além das checagens da lista, passar cada arquivo baixado
no Windows Defender (MpCmdRun.exe -Scan -ScanType 3 -File <arquivo>) antes de liberar. Pixabay/Pexels precisam de
chave grátis da API (pedir à usuária na 1.5.0).

## Agente de premissas da 1.4.0 (14/12): o que fica para a 1.4.1 ou depois
Os itens "fazer já" (finanças do próprio Danilo não contam como vida privada de outra pessoa, selo da série congelado
pela data da gravação, ponte da Parte 1 preservada, "PARTE 1/2" no vídeo e na descrição, nomes liberados por canal e
cenas encenadas sem bipe de nome, modo Sem IA como padrão de verdade, avisos de meme e de prévia sem desfoque, textos
de ajuda) entram na própria 1.4.0. Ficam para depois:
- **P1 Estoque de cortes entre dias** (junto com o H7): agendar as sobras para o próximo dia livre e avisar quando dois
  lotes caem nos mesmos horários. Maior ganho de tempo do dia a dia.
- **P2 Conferir os valores antes de gerar:** lista dos pop-ups de R$ com o tempo, com "Corrigir" e "Tirar".
- **P3 Faturamento puxado da fala:** "O app ouviu R$ 1.008 no fechamento. Usar?" no cartão da meta.
- **P4 Vocabulário de finanças e do estágio** na escolha sem IA (investi, CDB, Tesouro, caixinha, Mercedes, estágio),
  testado no gabarito.
- **P5 Cartão da meta com bruto, gasto, líquido, km e horas** (depende da resposta do Danilo: a meta é bruta ou líquida?).
- **P6 Marcar na revisão a "pergunta do resultado"** e ligar com o H1 (comentário fixado "chuta aí").
- **P7 Revisão com muitos vídeos:** agrupar por GoPro/celular e mostrar a hora da gravação.
- **P8 Fluxo guiado para trazer os vídeos do celular** sem passar pelo C: (Quick Share para uma pasta do D:).
- **P9 Prévia do meme escolhido** antes de gerar.
- **P10 Chave da API com teto:** ao escolher a API, já preencher teto de US$ 10 e modelo mais barato.
- **P11 Disco:** "dá para mais ~N dias" na Hoje e sugestão de apagar cópias de lotes já postados.
- **P12 Estilo dos vídeos por canal** (hoje é um só para o app todo).
- **P13 Dois PCs:** série e meta entram no H6 (pacote do canal) ou um PC fica dono do número.
Não fazer: ligar memes/comentários/abertura forte por padrão; tela final "continua na Parte 2"; crescer o bloco de clima.
- **P14 Desfoque opcional da placa do carro** (crítico visual da 1.4.0: a placa do Danilo fica legível por vários segundos).

## Pedido da usuária em 15/12: narração gravada à parte (entra na 1.4.1)
- **N1 Juntar narração com o vídeo:** importar um áudio de narração (ex.: .m4a do celular) junto com o vídeo já
  montado; o app transcreve os dois, encaixa cada fala da narração na cena certa (ou só alinha do começo, se for
  voz contínua) e mistura: narração em primeiro plano e o som original do vídeo baixo por baixo (nunca zerado;
  ajustável), com abafamento automático do som original enquanto a narração fala.
- Legenda da narração com estilo "só letra branca" (sem tarja/caixa), usando os estilos existentes.
- Baixar vídeo e áudio de link do Google Drive (link público) direto no app, como já faz com outras origens.
- **N2 Edição completa aproveita cenas sem fala** (B-roll: dirigir, carregar o carro, telas) quando houver narração
  ou música por cima; hoje o roteiro sem IA guarda quase só os trechos falados.

## 1.6.1 — PUBLICADA em 15/12 (críticos: interface 92, funções 93, vídeos 92)
Entrou: D1 destino e versão curta até 2:59 (9:16 a partir de 16:9), M1 música na narração (loop com crossfade,
renormalizada), L2 cópia leve 720p, L3 PC leve, L4 fila da noite (com as mesmas conferências do Gerar), V1 VoiceStudio,
V2 componente da Microsoft (aviso na tela Hoje), H1d HDR em todos os caminhos, placa desfocada 2,5 s antes da 1ª detecção.
Ficou para a 1.6.2: L1 placa de vídeo (com botão "Testar minha placa de vídeo" e relatório para copiar).

## 1.6.2 — PUBLICADA em 16/12 (críticos: vídeos 92, interface 93, funções 93; 935 rápidos + 203 de mídia)
Pedido da dona (16/12) para a 1.6.3: aviso de versão nova em DESTAQUE, no meio da tela (cartão/janela central ao abrir o app, com "Atualizar agora" e "Depois", e o lembrete volta no dia seguinte); hoje fica só o selo pequeno no canto do topo, que ela quase não viu. 1.6.2.1 publicada em 16/12 (hotfix: uv pip "install --python", teste da placa com overlay em vez de drawbox com t, borda na variante "fantasma" do Botao). Para a 1.6.3: (a) revisar botões feitos à mão fora do Botao (ex.: "Como funciona", "Mais", "Liberar espaço", "Abrir pasta", links de ação) para todos terem borda; (b) FIXAR a versão do FFmpeg do instalador (hoje BtbN "latest" master, que mudou o drawbox) e rodar os testes de mídia com essa mesma versão; (c) corrigir o "instalador --atalhos" na atualização (saída decodificada errado). 1.6.2.2 publicada: aviso central de versão nova + conferência a cada 2 min. Pedido da dona para a 1.6.3: durante a atualização, escurecer a tela e mostrar porcentagem REAL e linha de carregamento (o atualizador publica o andamento numa porta local; a tela recarrega sozinha na versão nova). Teste real no PC da dona (16/12, RX 6600, Ryzen 5600X, 32 GB): detector de placas na placa de vídeo 3,0x mais rápido (21 ms x 64 ms por quadro), resultado idêntico -> recomendado ligar. Exportação: h264_amf 31,6 fps x libx264 137,8 fps no clipe de 8 s (AMF 4x mais lenta!). 1.6.3: medir a exportação num clipe de 60 s com o mesmo filtro do render real; se o processador ganhar de verdade, trocar o "auto" do encoder para libx264 nesse PC (ou escolher pelo teste); corrigir o texto "0,2x mais rápido" (dizer "mais lenta"). Copiar diagnóstico: quando o Windows recusar a cópia, mostrar o texto numa janela com botão Copiar (feito no código, sai na próxima versão). "Pedir ajuda" (decisão da dona, 16/12): por E-MAIL. A pessoa escreve ou fala o problema, o app junta o diagnóstico e abre o e-mail (Gmail na web ou o programa de e-mail) para o contato de suporte, com assunto fixo "[Estúdio de Cortes] Relato". O contato é digitado pela dona no app e vai no pacote do canal; nunca no GitHub. Como o diagnóstico é longo para um link de e-mail, copiar para a área de transferência e pedir Ctrl+V no corpo (ou anexar como .txt pelo programa de e-mail). O conector Gmail está ligado nesta conta (16/12): leitura diária só dos e-mails com esse assunto, com resumo de bugs para a dona. "Pedir ajuda" em TODAS as telas (aprovado 16/12): botão "Ajuda" (ícone ?) no topo, colado ao lado do sino; botão "Pedir ajuda" dentro das mensagens de erro; painel lateral direito com "O que aconteceu?" (texto ou microfone), o que vai junto (tela, lote, último erro, diagnóstico com "Ver o texto") e "Talvez resolva" para erros conhecidos (disco, componente do Windows, Drive bloqueado) antes de "Enviar por e-mail". COR HDR (achado de 17/12, vlog 2 do S26 Ultra em HLG): o filtro_sdr atual (tonemap mobius, npl=203) sai ~27% mais claro que o próprio celular (luma média 85,6/133/79,5/70,5/70,0 x celular 66,3/105,2/60,6/55,3/53,8). Com tonemap=hable (desat=0, npl=203) bate quase igual ao celular (69,0/101,8/61,8/56,7/55,6). 1.6.3: trocar o filtro_sdr para hable e ajustar os testes de HDR para usar como referência a exportação SDR do celular (não a nossa própria conversão). Pendências menores para a 1.6.3: barra de progresso x barra do TikTok/Reels (aviso/prévia); capa de GoPro na estrada
quase sempre cai no quadro do vídeo pronto (com legenda); artigo solto no fim do bloco da legenda; título do lote e
barra de baixo cortados em 1093 px; frase aberta perdida se sair da página do lote; parar_vigia sem esperar o disparo;
exceção da Regra 0 para o atalho "abrir com o Windows" APROVADA em 17/12 (registrada no CLAUDE.md).

## 1.6.2 — fila (itens com * aguardam o OK da dona)
- G1 Placa de vídeo AMD (L1 da 1.6.1): botão "Testar minha placa de vídeo" (processador × placa num trecho de exemplo,
  resultado simples e "Copiar relatório"), ligado só depois de medido no PC dela e no do Danilo; volta sozinho ao processador.
- E1* Aba "Legenda" no editor do corte: trocar o texto de uma frase/palavra só daquele vídeo e gerar de novo
  (com "Salvar também no jeito de falar do canal").
- R1* Exportar o corte para DaVinci Resolve/Kdenlive/Premiere (FCPXML/EDL + .srt), referência: auto-editor (Unlicense).
- R2* Capítulos automáticos no vídeo longo do YouTube (arco do dia e selos de horário).
- R3* Buscar uma palavra na fala e abrir o "Meus trechos" já marcado.
- R4* Barra de progresso opcional nos cortes de 65 s ou mais.
- Premissas da 1.6.1: "Analisar e gerar à noite"; sugerir PC leve quando o PC for modesto; "Primeiros passos" para quem
  acabou de instalar; aviso de música de risco em Short > 60 s; música livre como padrão no destino YouTube; estimativa
  de tempo do "Os dois"; abaixar mais o som original quando houver música na narração; conferir o componente da
  Microsoft já no instalador; aviso de espaço livre no instalador; reabrir a fila da noite depois de reinício do Windows.
- Críticos da 1.6.1 (menores): legenda sem juntar palavras de frases diferentes (quebra em pontuação/pausa > 0,3 s);
  capa da versão curta com quadro forte e sem legenda; crossfade do loop mais curto ou na batida; cartão "O que saiu"
  fechado por padrão; barra de baixo da revisão mais curta em 1093 px.
- B1 Depois de atualizar para a 1.6.1 no PC da dona, o atalho mostrou "não responde e não consegui achar o processo
  dele" (vaga ocupada sem dono conhecido); reiniciar o PC resolveu. Investigar com dados/app.log e tmp/atualizacao.log:
  processo antigo preso segurando o mutex depois da troca, ou dono sem app.pid legível. Melhorar: o próprio aviso
  oferecer "Fechar o Estúdio preso" (procurar pythonw com cortes_app.inicio do mesmo usuário) em vez de só "reinicie o PC".
- APROVADOS pela dona em 16/12 (seleção clicável): aba "Legenda" (E1), capítulos automáticos (R2), buscar palavra na
  fala (R3), barra de progresso (R4, ainda conferindo se ela quer depois da explicação), "Analisar e gerar à noite",
  "Primeiros passos", sugerir PC leve, fila após reinício do Windows, selo "HDR convertido" (1.6.2); aprovar pelo
  celular (1.8); editor de capa e miniatura (depois da 1.7). Pendentes de explicação: abrir no DaVinci (R1) e os 4 de
  música (aviso em Short > 60 s, música livre no YouTube, tempo do "Os dois", som original mais baixo).
- 16/12: aprovados também "Tempo do Os dois" e "Som original mais baixo" na narração com música, como OPÇÕES (1.6.2).
  Barra de progresso: exemplo enviado; a dona decide depois de ver (opção desligada por padrão).
- F1 (pedido de 16/12, aguarda OK): "Editar no FilmCraft" (storytold/filmcraft, público, MIT ou Apache-2.0, Rust,
  alpha). O app baixa a versão portátil do Windows (zip) para a pasta do app, abre o corte/edição já montado
  (FCPXML/OTIO com vídeos, cortes e legenda .srt) e traz o vídeo exportado de volta para Prontos. Não dá para embutir
  dentro da tela do app (é programa à parte; a versão web em WebAssembly é opção a avaliar). Riscos: alpha (~56% pronto
  para trabalho real, segundo o próprio README), Windows menos testado, só exporta H.264 por software.
- EDITOR COMPLETO (decisão de 16/12; pesquisa em scratchpad/pesquisa_editor/relatorio.md): caminho híbrido.
  Editor estilo CapCut NOSSO para o dia a dia (react-konva, linha do tempo própria, wavesurfer.js; render final no nosso
  FFmpeg com placa, bipe, legenda branca, HDR e volume); ideias/partes do OpenReel Video (MIT). FilmCraft/PhotoCraft
  como opção avançada desligada por padrão, mas com a ESTRUTURA já no app (instalar a versão portátil oficial no D:,
  versão fixada e testada no versao.json, SHA-256 + assinatura, pasta por versão com volta à anterior, checar comandos
  com `filmcraft-cli commands`, comandar pelo canal de controle/MCP sem fork, aviso de atualização deles desligado).
  Ordem aprovada: 1 exportar (OTIO/FCPXML/EDL/SRT) → 6 capa e miniatura + FilmCraft/PhotoCraft opcionais → 2 base do
  editor → 3 texto e legenda (inclui E1) → 4 camadas e quadros-chave → 5 áudio, transições, cor, fundo verde.
  REGRA 0: FilmCraft/PhotoCraft gravam em %APPDATA% e Documentos\ArtCraft\Agents; a pasta de agentes muda em Settings ›
  AI Integrations; para %APPDATA%, abrir com o ambiente redirecionado para a pasta do app (como o app já faz) e CONFERIR
  no PC da dona antes de liberar. Se ainda gravar no C:, fica desligado no PC dela (a dona não quer exceção).
- 16/12 (dona): manter o plano E ter um EDITOR PROFISSIONAL para quem quiser. Dois níveis no app:
  "Editor" (nosso, estilo CapCut, padrão) e "Editor profissional" (FilmCraft integrado: o app instala a versão portátil
  oficial testada, abre o projeto já montado com vídeos, cortes, legenda e música, e o vídeo exportado volta para
  Prontos passando de novo por volume e conferência de placa). Entra na entrega 2 do editor completo, junto com o
  PhotoCraft para capa/miniatura. Antes de liberar: medir no PC da dona (AMD) e conferir se algo vai para o C:.
- Repositório privado (quando a dona decidir): chaves de leitura por pessoa e arquivo público só para o login da
  ElevenLabs num repositório separado.

## 1.6.1 — plano original (App mais leve no PC, pedido de 15/12)
- L1 Placa de vídeo nas partes pesadas: onnxruntime-directml para o detector de placas (AMD no Windows); whisper.cpp
  com Vulkan para a transcrição; testar DirectML na clonagem de voz. Sempre com queda segura para o processador.
- L2 Cópia leve (720p) só para analisar (rostos, placas, cenas); o original só no vídeo final.
- L3 Modo "PC leve" em Configurações: prioridade baixa, modelos leves (placa "Rápido", Chatterbox), uma tarefa por vez.
- L4 Fila para a noite: lotes processados com o PC parado.
- Referência para o L1 (vista no VoiceStudio, 15/12): a receita dele de ROCm no Windows cobre RDNA 2 `gfx1032`
  (RX 6600) com Python 3.12, PyTorch 2.9.1+rocm7.2.1 e um CTranslate2 HIP com alvos extras (docs/install/windows-rocm.md
  e scripts/windows-rocm-recipe.json no repositório dele); os motores GGUF (OmniVoice, CosyVoice) usam Vulkan na AMD. Na
  1.6.1 o "Usar a placa de vídeo (experimental)" da instalação do VoiceStudio dentro do app usa essa receita, com queda
  para o processador; vale medir no PC dela antes de reaproveitar a ideia no resto do app.
- V1 VoiceStudio dentro do app (pedido de 15/12, entra na 1.6.1): terceira opção da tela "Clonar voz", instalado e
  ligado/desligado pelo próprio app (sem abrir outro programa). Aviso e confirmação nos modelos não comerciais.
- V2 Visual C++ Redistributable (exceção aprovada em 15/12, ver CLAUDE.md): antes de instalar Chatterbox, VoxCPM2 ou
  VoiceStudio, conferir se existe (vcruntime140.dll/msvcp140.dll no System32); se faltar, explicar e pedir confirmação
  para baixar o instalador oficial da Microsoft (aka.ms/vs/17/release/vc_redist.x64.exe) e rodar; único item no C:.
- M1 Música de fundo também na "Narração por cima" (hoje o render da narração não mistura música): mesma escolha de
  música do lote, em loop até o fim, abaixando sob a voz, com fade no fim; volume em 3 níveis + ajuste fino em %
  (pedido de 15/12 depois do vlog do dia 14: "ambiente, sem atrapalhar a voz, em loop", depois "+30%").
- H1d Teste de HDR (HLG/PQ 10 bits do celular) em TODOS os caminhos de render: cortes, edição completa, narração por cima
  (já montado, bruto, misto), editor (congelar/replay/velocidade), quadro de fora do trecho e desfoque de placas;
  conferir que o vídeo final sai BT.709 com a cor do original (o vlog do dia 14, montado à mão, saiu lavado por não ter
  convertido o HDR).

## 1.7.0 — IA local grátis (pedido de 15/12; depois da 1.6.1)
- I1 Motor: llama.cpp (Vulkan para AMD/NVIDIA/Intel; CPU como queda segura) instalado no D:, ligado e desligado pelo
  app escondido (como o VoiceStudio); nada de Ollama (instalador vai para o C:).
- I2 Modelos (licença Apache 2.0, uso comercial livre): **Gemma 4 E4B** = "Rápido" (padrão; cabe em placas de 8 GB e
  roda na maioria dos PCs) e **Gemma 4 12B** = "Caprichado" (melhor; na RX 6600 de 8 GB roda com parte na RAM, mais
  lento). Instalados sob demanda, um ligado por vez; Qwen3 8B como reserva se o teste mostrar algo diferente.
- I3 O app examina o PC (placa, memória de vídeo, RAM, disco) e recomenda o tamanho; PC fraco → Sem IA ou chave de API.
- I4 A IA local faz o que hoje só o Claude faz: escolha dos cortes, ganchos/títulos/descrições, revisor, e o campo
  "O que você quer neste vídeo?" (com microfone). Formato de resposta validado como o do Claude.
- I5 Memória do canal: exemplos de cortes aprovados/tirados e resultado dos posts entram como contexto.
- I6 Antes de liberar: teste cego no lote real do Danilo (Sem IA × Gemma E4B × Gemma 12B × Qwen3 × Claude) com nota
  dos críticos; a IA local só entra se ganhar do Sem IA com folga. Agente de premissas antes e depois.
- I7 Chat com a IA (local ou Claude), com microfone, dentro do lote: conversar sobre os cortes e pedir mudanças
  ("troca o gancho do corte 3", "deixa o corte das 18h mais curto", "por que escolheu esse trecho?", "refaz com mais
  humor"); a IA responde e propõe as mudanças, que a pessoa aplica com um clique (sempre com Desfazer). Microfone
  transcrito no PC (Whisper), sem mandar áudio para fora.
- D1 Destino e limite de duração (pedido de 15/12, começa já): no Estúdio, "YouTube (longo)" ou "Reels/TikTok/Shorts
  (até 2min59)"; encaixe automático tirando primeiro o mais fraco (repetições, enrolação, cenas paradas, falas que não
  ajudam) e mantendo abertura, valores e fechamento; mostrar o que saiu com Desfazer; gerar as duas versões de uma vez
  ou Parte 1/2; aviso em Publicar quando passar de 3 min. Referência: o encurtamento manual do vlog do dia 14 (4:02→2:52).

## 1.8.0 — Postar automático (aprovado em 15/12)
- A1 YouTube/Shorts primeiro: entrar com a conta Google (OAuth) uma vez; o app envia e agenda nos horários do lote
  (09/12/15/18/21h), com título, descrição, hashtags. Conferido em 21/12: o YouTube publica sozinho na hora marcada, com o PC
  desligado, e projeto pequeno sem análise já não tem o vídeo travado em privado.
- A2 Facebook (Reels) também publica sozinho na hora marcada; Instagram precisa do PC ligado na hora do post. Conta
  profissional ligada a uma página; API oficial da Meta.
- A3 TikTok: publicar pela API exige auditoria; até lá, o app prepara o vídeo e o texto e a pessoa agenda no TikTok Studio.
  O app só lê os números (views) da conta.
- A4 Tutorial passo a passo dentro do app (com imagens) explicando como ligar cada rede, o que o app pode/não pode
  fazer, e como desligar; nunca guardar senha, só o acesso autorizado (revogável).

## Site do app e login (decisão de 17/12: começar agora)
- Site: referência é o vídeo da dona (scratchpad/referencia_site/referencia.mp4): site "Sonora" de discos de vinil feito
  com o scroll-craft (github.com/nateherkai/scroll-craft, MIT): animação guiada pela rolagem (o objeto principal gira e
  se move conforme a pessoa rola), tipografia serifada elegante sobre fundo escuro, cards de produto, rodapé com a marca
  gigante em contorno. Para o Estúdio: o objeto central pode ser o próprio vídeo em pé saindo da linha do tempo, cada
  seção explicando uma ferramenta com animação. Paleta própria do app (Faixa), nunca roxo.
- Login: "Entrar com Google" (OAuth). A dona cria um projeto no Google Cloud com o passo a passo (tela de consentimento
  + ID do cliente para app de computador); o código usa o fluxo para apps instalados (PKCE + loopback 127.0.0.1).

## Nome do app: DESTAQ (decisão da dona, 17/12)
- Escolhido entre Picote e Destaq (rodada 2 de nomes, sem tema de motorista: o app é para todos os criadores).
- Pesquisa na web não achou ferramenta de vídeo com esse nome; ANTES de registrar: conferir INPI (classes 9 e 42),
  registro.br (destaq.com.br) e destaq.app, e os @ (destaq.app / destaqapp).
- Site: prévia publicada como artifact (marca Destaq, coral #ff5a36 sobre fundo escuro, fonte Sora).
- A trocar no app quando a dona aprovar: nome na janela, ícone, instalador, atalhos, pasta sugerida e textos
  ("Estúdio de Cortes" vira "Destaq"); a pasta D:\CortesApp continua para quem já instalou.

## Aprovado pela dona em 17/12 (análise do Cortaí + agente de premissas)
- App, 1.6.3: "Juntar cortes da semana" (vídeo 16:9 ou 9:16 com duração alvo 5/10/15 min, ordem do arco do dia,
  transição) e "Escolher o trecho antes de analisar" (G9: marcar só o pedaço de um vídeo longo).
- App, editor completo (etapa texto e legenda): galeria de estilos de legenda com prévia animada e "favorito do canal".
- App, 1.8: painel de views automático (lê os números pela API depois do login com as redes).
- Site: galeria de legendas ao vivo (estilos rodando num clipe de exemplo); antes/depois arrastável (cru × pronto com
  placa borrada, bipe e legenda); página "Requisitos e download"; blog com artigos (depois do domínio, para o Google
  indexar). Clipe de exemplo: só material livre (Pexels) ou do Danilo com autorização escrita e já borrado.
- Não fazer: gerar vídeo/imagem com IA na nuvem e cobrança por crédito/minuto (vão contra "grátis e no PC").
- 17/12 (dona): barra de progresso nos cortes ENTRA como opção DESLIGADA por padrão (R4). Exportar para
  DaVinci/Premiere (R1) aprovado (é a etapa 1 do editor completo). E-mail de suporte do "Pedir ajuda": a dona cria um
  endereço específico depois. Foco agora: trocar o nome para Destaq, escolher as cores e 2 propostas de interface nova
  (protótipos para a dona avaliar, passando pelos críticos ANTES de entrar no projeto oficial).

## Ideias trazidas pela dona em 17/12 (prints) — avaliação
- "Estúdio de produto" (e-commerce/afiliado: Mercado Livre, Shopee): a pessoa sobe a foto do produto e sai foto
  chamativa e vídeo curto do produto. Proposta: módulo próprio depois do editor completo. Parte GRÁTIS e local: tirar o
  fundo (modelo local MIT), modelos de cena/mockup com texto e preço, vídeo de produto com movimento (zoom, giro,
  parallax, legenda, música) feito no nosso FFmpeg/HyperFrames. Parte com IA (opcional, chave do próprio usuário, ex.
  Gemini/Nano Banana para "pessoa segurando o produto" e vídeo por IA): custo por uso mostrado antes, como o CustoIA.
  Atenção: foto principal de anúncio no Mercado Livre exige fundo branco e sem texto; o afiliado usa mais vídeo para
  redes. Não usar marca/rosto de terceiros como se fosse real.
- Skills de vídeo para o Claude (licenças conferidas 17/12): HyperFrames (Apache-2.0) e Herk Edit Kit (MIT, sobre
  HyperFrames + GSAP) = melhores candidatos para títulos animados, pop-ups e motion dentro do app; OpenCut (MIT) =
  referência para o editor estilo CapCut; FFmpeg Skill, Bang Motion, Animated Shorts (MIT) = pouco ganho ou fora do
  nicho; Video Shotcraft (Apache-2.0) = avaliar. NÃO usar: OpenMontage (AGPL), Remotion (licença paga para empresas),
  Video Talkcraft e Anything2Explainer (PolyForm Noncommercial: proibido em produto vendido).
  Princípio: a função vai para o código do app (funciona Sem IA); a skill só ajuda quando a pessoa usa o Claude.
- 18/12: protótipos de interface nova. "Grade do dia" (aprovado pelo crítico 92/91): a dona NÃO gostou; o atual é
  melhor. Fica GUARDADO para um possível projeto futuro (artifact mantido), não entra no app. "Rolo" (crítico 91/90)
  enviado para ela avaliar. Paletas: Pôr do sol descartada (âmbar confunde com aviso); ficam Brasa e Asfalto e sinal.
- 1.6.2.3 PUBLICADA em 20/12 (hotfix do relato do Danilo, lote 2026-12-18_111713): o FFmpeg "master" do instalador
  (N-130073) e o estável 8.1 deixam o desfoque de placa encadeado (split=2 por área) exponencialmente lento: 17+
  áreas nunca terminam e o vigia encerrava a montagem ("travou duas vezes"). Agora split=N+1 uma vez e fila de
  overlays. -vsync removido no master: rostos.py usa -fps_mode. Instalador passa para o ramo estável 8.1.
  169 testes de mídia passaram no FFmpeg master e no 6.1; 936 rápidos. Danilo: atualizar e mandar o lote de novo.
- 20/12 agente de bugs LEVE (1.6.2.3, caminho do Danilo, FFmpeg master): NADA bloqueia. Edição completa com placa
  gerou em 3 min; atualização 1.6.2.2→1.6.2.3 simulada funcionou. Para a 1.6.3: (1) Novidades 1.4–1.6.2 abre em cima
  de quem acabou de instalar (ModalNovidades.tsx:200; gravar a versão atual se não há lotes na 1ª abertura);
  (2) Primeiros passos encolhem de 9 para 5 depois do 1º vídeo (Hoje.tsx:149 "experiente"); (3) quem está no FFmpeg
  master continua nele ao atualizar (instalador pula se ffmpeg.exe existe): trocar para o 8.1 quando a versão começa
  com "N-" (decidir com a dona); (4) frase "Dá para quase sem espaço" (Agendamento.tsx:255 + diaADia.ts:148);
  (5) "só os 1 corte… reservas" sem reservas; (6) selo de ganho sobre o gancho na prévia do Estúdio; (7) teste do PC
  mostra a versão do versao.json do código (uma atrás): usar versao_instalada.json; (8) sem versao_instalada.json o
  app se acha 0.0.0: cair no versao.json; (9) textos: vídeo de 2 min rende 1 corte (avisar), "transformar deitado em
  pé" com vídeo já em pé, etapa "Baixando" sem links, estimativa no começo, Edição completa com 1440p num PC fraco,
  rodapé do menu cortado em 1366×768.
- 20/12 (dona aprovou): quem está no FFmpeg "master" passa sozinho para o estável 8.1 na próxima atualização
  (instalador.ffmpeg: baixa ao lado, confere que abre e é versão de lançamento, troca; se falhar, mantém o antigo).
  FEITO no código, sai na 1.6.3 (testes em tests/unit/test_instalador_ffmpeg.py).
- 1.6.3 onda 1, A3 (20/12): FFmpeg fixado por tag datada + SHA-256 (n8.1.4-43 de 20/12 e reserva permanente
  n8.1.3-1018 do fim de novembro). O BtbN apaga builds diários após ~2 semanas: DEPOIS DE 31/12, fixar o build do fim
  de dezembro (permanente) como primeiro da lista. Só o master é trocado automaticamente. PYTHONUTF8 no instalador
  chamado pelo atualizador; sem versao_instalada.json usa o versao.json local. PROCESSO de publicação: o número novo
  vai no versao.json no MESMO commit do código; o campo "commit" num commit seguinte.

## DESTAQUE CUT (decisão de 20/12, prioridade logo depois da 1.6.3)
- Nome provisório da aba: **Destaque Cut**. Aba própria, à parte da edição automática (Cortes / Edição completa):
  é o lugar de editar "mais à mão", bem parecido com o CapCut.
- Pedido do Danilo (relato de 20/12): ele juntou os vídeos no editor do celular, subiu no CapCut e, seguindo a
  narração, foi PEDINDO no chat da IA o que queria em cada momento. Exemplos dele: quando falar de grana, o valor em
  VERDE com "R$"; hora e números escritos em algarismos, não por extenso; "em tal momento coloca isso".
- Ideia central: soltar os vídeos (já juntos ou vários) + CHAT com IA que vai montando a edição conforme o gosto dele,
  com a linha do tempo para conferir e ajustar à mão. Substitui a ordem antiga do editor completo (base + texto e
  legenda vêm primeiro; exportar DaVinci/Premiere e FilmCraft depois). IA local (1.7) e postar automático (1.8) descem.
- Regras do projeto valem: IA paga é "plus" (o chat precisa funcionar sem Claude para os pedidos comuns), render final
  no nosso motor (placa desfocada, bipe, legenda branca, HDR), nada no C:.

## 1.6.3 publicada (21/12) e decisões de marca (20/12)
- 1.6.3 publicada: críticos finais funções 90, interface 91, visual 92; premissas ok. Depois da publicação, ajustes
  pedidos pelos críticos que ficaram para a 1.6.4: trava por arquivo na medição do HDR (midia.pico_hdr), medir 8
  posições, "R$" separado do número na narração, alfa do desfoque calculado uma vez (alphamerge), selo/aviso do teste
  da placa com FFmpeg antigo, M1 da interface (Meus lotes/Hoje com lote em erro e vídeo mantido), textos B1–B7.
- Marca (dona): logo = opção 2 "D com play vazado"; slogan = "Corta, legenda, destaca."; mescla com o protótipo de
  rolo APROVADA (aplicar numa versão própria, com críticos); site = o ATUAL; trocar o nome do app para Destaq JÁ, na
  próxima versão, junto com a logo. Lembrete da página da marca: conferir no INPI nome e símbolo antes de registrar.

## 1.7.2 — decisões de 21/12 (comparação com o Serial ClipPRO 3.6.0: docs/COMPARACAO_SERIAL_CLIPPRO.md)
- Chaves de API (Claude, ElevenLabs, token): sair do texto puro para ARQUIVO PROTEGIDO NO D: (DPAPI do Windows, por
  usuário), com migração automática. Cofre do Windows (C:) NÃO (regra 0).
- Entram também na 1.7.2: atualização com ASSINATURA digital (Ed25519 sobre versão + arquivo + SHA-256, chave principal
  e reserva; a chave privada NUNCA vai para o repositório público — definir com a dona onde fica guardada) e mais
  sugestões por lote (até ~20, opção do canal).
- Depois: IA local/outros provedores junto do Destaq Cut (sem Ollama no C:), efeitos que faltam (rampa, Raiva, título
  temporário, To Be Continued) no Destaq Cut, tema claro, prévia ao passar o mouse, modos de streamer e lives sob
  demanda na fase "monitor de lives". Não agora: interface em inglês, 50 cortes por execução.

## 1.7.2 publicada e ASSINADA (21/12) — notas finais: funções 92, visual 91, interface 91
- Publicação assinada: chave principal no Drive da dona (pasta "Destaq - chaves de assinatura (não apagar)"); fluxo:
  commit do código com a versão → commit no versao.json → scripts/assinar_versao.py --conferir-github → commit
  versao.json + versao.sig juntos.
- Para a 1.7.3 (prioridade, achados da passada final):
  1. ALTA (desde a 1.6.1): placa que já está na tela no 1º quadro só é confirmada pelo detector simples segundos depois
     (sintético: "ABC1D23" nítida ~3–4 s no começo). Procurar placas desde o começo do trecho e estender o borrão
     para trás até o início do trecho.
  2. MÉDIA: limite de 160 pedaços por TRECHO — em trechos longos da Edição completa (5–10 min de estrada) os pedaços
     ficam enormes (até 42% da tela). Limitar por janela de tempo (ex.: 160 por 60 s) e nunca usar o modo "tudo" antes.
  3. Desafio do canal (auditoria §4), tipos Games/Receitas/Fitness, teste do modo sem IA em outros tipos de vídeo,
     estilos prontos "Podcast"/"Gamer" do motor são roxos (rever cores), prévia do Estilo em "Duas pessoas" no Podcast.

## 1.7.3 — plano (21/12, premissas em scratchpad v173/PREMISSAS.md) e decisões da dona
- 1.7.3: placas (1º quadro e limite por janela de tempo), Desafio do canal completo (prazo/novo ciclo opcionais,
  valor inicial, {de}, EP avança no 1º render, "vale para", tela que se explica, função única do selo), estilo
  "Podcast" sem roxo (quem já usa vira "Podcast roxo", sem mudar de cor), mock do Gamer, prévia em Duas pessoas no
  Podcast, teste sem IA do Podcast.
- Dona: o desafio do Danilo CONTINUA CONTANDO na virada do ano (sem prazo, sem novo ciclo automático).
- Dona: há interessados em games E em receitas/fitness. 1.7.4: Fitness, Receitas, crédito da fonte, teste sem IA nos
  4 tipos; Games com o layout câmera + jogo LOGO DEPOIS do Destaq Cut (decisão da dona 21/12).

## 1.7.3 publicada e assinada (21/12) — funções 92, visual 92, interface 92
- Para a 1.7.4 (além de Fitness, Receitas, crédito da fonte e teste sem IA nos 4 tipos): rostos de terceiros com
  redução própria (~10–12 px, hoje usam a de placa e rosto grande vira bloco chapado); máscara calculando a faixa com a
  altura já crescida (fica ~25% mais fraca que a fila); comentário de memória dos quadros guardados (150–330 MB);
  caches v8 órfãos; _varrer descarta lados pendentes quando a leitura volta vazia; selo longo pode estourar a largura
  do vídeo no motor (encolher como a prévia); classe num na prévia do selo; prazo herdado no novo ciclo.
- (21/12, dona) "Tipos de canal" saem da tela: canal novo começa neutro e cada um liga o que quiser em Privacidade.
  O canal do Danilo continua "motorista" por dentro, sem mudança. Fitness/Receitas/Games como tipos: CANCELADOS
  (o enquadramento câmera + jogo vira opção comum de enquadramento, depois do Destaq Cut). 1.7.4 = essa simplificação
  + rosto com borrão próprio mais suave + pendências pequenas da 1.7.3. Depois: Destaq Cut.

## 1.7.4 — decisões de 21/12 (feito no código; falta críticos, premissas e publicar)
- Dona: os "tipos de canal" são "meio nada a ver"; o app de fábrica não pode ter cara de app para motorista. A escolha
  de tipo SAIU da tela (boas-vindas, Novo canal, "Tipo e nome no vídeo" virou "Nome no vídeo", Novidades antigas sem
  "tipo"). Canal novo = neutro (vlog por dentro). Placa borrada aparece em Privacidade de qualquer canal (desligada no
  novo; o detector melhor aparece quando liga), "Duas pessoas" no Estúdio para todos, "Mais sugestões" em Lote e
  regras. Desafio: modelos neutros (dias, episódio, meta com número, texto fixo); só o canal motorista (Danilo)
  continua com a meta em R$ sugerida. Por dentro nada muda: TIPOS, API aceita `tipo`, pacote leva o tipo, canal que
  virou "podcast" na 1.7.2 continua (Duas pessoas recomendado, 8 cortes). Testes: tests/unit/test_174_canal_simples.py.
- Críticos da 1.7.3 resolvidos: rosto (desfoque com motivo "rosto") com redução própria ~11 px
  (editor_render.REDUZ_ALVO_ROSTO_PX; placa/tela/outro continuam com ~5 px; rosto junto de placa = forte; teste
  tests/midia/test_rosto_borrao_174.py com rosto desenhado); faixa da máscara com a altura já crescida; comentário de
  memória dos quadros guardados (150-330 MB); _varrer não descarta pendentes numa leitura vazia; cache de placas com
  versão no nome (<chave>.v9.json; o da 1.7.3 passa para o nome novo quando é usado) e limpeza segura na abertura
  (placas.limpar_caches_antigos: versão antiga apaga; sem versão só depois de 7 dias sem uso); selo longo encolhe no
  motor como na prévia (legendas._tam_que_cabe); sem classe `num` na pílula da prévia.
- Ficou para depois: "prazo herdado no novo ciclo" (nota dos críticos da 1.7.3), Fitness/Receitas/crédito da fonte e o
  teste sem IA nos tipos (a dona tirou os tipos da tela: repensar como "receitas/fitness" entram sem escolha de tipo).


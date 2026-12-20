# Auditoria "app genérico" — Destaq (agente de premissas)

Data: 20/12. Escopo: app inteiro (backend `app-cortes/cortes_app`, frontend `app-cortes/web/src`, `regras.md`,
`referencias_iniciais/`, efeitos e memes). Nada foi editado no repositório.

Classificação usada em cada achado:
- **(1)** já é por canal ou já é genérico: está ok
- **(2)** é do Danilo e deve virar **opção do canal**: padrão neutro nos canais novos e o valor atual mantido no canal `danilo`
- **(3)** texto ou exemplo que deve ficar **neutro**
- **(4)** deve **sair do produto** e ir só no **pacote do canal do Danilo**

Clientes simulados: **(a)** quem faz cortes de podcast e entrevistas de outras pessoas · **(b)** streamer de games
(Twitch/Kick) · **(c)** canal de receitas · **(d)** personal trainer/fitness · **(e)** um segundo motorista de app.

---

## 0. Resumo em uma frase

Hoje o produto **é o canal do Danilo com a opção de criar outros canais**. Deveria ser o contrário: um app neutro em
que o Danilo é **um canal importado por pacote**. Quase tudo o que um cliente estranharia no primeiro dia vem de uma
mesma causa: os padrões do Danilo estão **no código** (`config.PADRAO`, `cid == "danilo"`, `regras.md` que vem no
instalador) em vez de estarem **nos dados do canal dele**.

---

## 1. O que o cliente pagante estranha no PRIMEIRO DIA (por prioridade)

### P1 — O canal que já vem instalado é o "Danilo (motorista de app)", e não dá para trocar  · (4) + (2)
- **Onde:** `cortes_app/config.py:79-80` (`canais: [{"id":"danilo","nome":"Danilo (motorista de app)"}]`,
  `canal_padrao: "danilo"`). Não existe rota para **renomear, apagar ou trocar o canal padrão**: o
  `servidor.py` só tem `POST /api/canais` (1782) e nenhum PUT ou DELETE do canal.
- **O que acompanha esse canal num PC novo:**
  - `regras.md` (no instalador, é o arquivo de regras do canal `danilo`, `config.py:351-355`): "Canal do Danilo,
    motorista de aplicativo… estagiário na Mercedes… meta de R$ 30 mil". Isso é **dado pessoal dele dentro de um
    produto vendido**, e o Claude segue essas regras nos cortes do cliente. → **(4)**
  - `referencias_iniciais/danilo_*.json` (meta financeira, vlog pessoal, carros), copiadas para todo PC na primeira
    abertura (`referencias.py:199`). → **(4)**
  - hashtags `#motoristadeaplicativo #uber #metafinanceira #rotinademotorista` (`config.py:53`). Esse padrão global
    **migra para o canal padrão** (`heuristica.py:208-231`), então mesmo um canal neutro novo, se virar o padrão,
    herdaria essas hashtags. → **(2)**: o padrão global vira `""`.
  - hotwords "Comfort, Black, X, dinâmico, 99, Uber, Mercedes", tema "motorista" e jeito de falar "mesmo = memo"
    (`config.py:103-109`). → **(4)**
  - bipe de palavrão, desfoque de placas, "hora em algarismo" e gíria na transcrição **ligados**
    (`canal_opcoes.py:22-29`, `valor()` 57-59 com `if cid == "danilo"`). → **(2)**
  - legenda "branca" e gancho "palavra em destaque" (`config.py:160-164`, `ESTILO_*_CANAL = {"danilo": …}`). → **(2)**
- **O que o cliente vê:** um canal com o nome de outra pessoa, regras de motorista e a próxima legenda com bipe e
  "3 corridas". Quem faz podcast (a) recebe cortes escolhidos pelo critério "números da meta" e "situações com
  passageiro".
- **Bug escondido:** um cliente que cria um canal chamado "Danilo" recebe o id `danilo` (slug em `servidor.py:1789`)
  e ganha **tudo** o que é especial do Danilo: `regras.md` principal, bipe e placas ligados. O id não pode ser mágico.
- **Também:** há uns 40 `or "danilo"` como reserva no código (`pipeline.py:322/341/347/853/929`,
  `servidor.py:287/295/327/514/546/652/1166/1500/1528/1546/1814`, `referencias.py:71/222`, `editor_api.py:176/422`,
  `dia_a_dia_api.py:196/229`, `musica_api.py:27`, `previsao.py:102`, `pacote_canal.py:83/85/312/327`, e no
  front: `Configuracoes.tsx:57/478`, `Aparencia.tsx:79`, `RevisaoCortes.tsx:68/317/330/341`). Todos devem virar
  `config.canal_padrao(cfg)`.

### P2 — "Como gravar para o app" é o roteiro de motorista do Danilo  · (2)
- **Onde:** `web/src/components/AjudaTelas.tsx:6-20`. É um passo dos **Primeiros passos** (`Hoje.tsx:178`) e um link
  fixo no cartão "O que postar hoje" (`Hoje.tsx:233`).
- **O que o cliente vê:** "Ao sair, fale a meta do dia (“hoje quero fazer 300”)", "fechei com 412 reais",
  "aperte o HiLight da GoPro", "arco do dia (meta → corridas → resultado)". O streamer (b) e quem corta podcast (a)
  nem gravam: recebem um vídeo pronto.
- **Proposta:** dicas por **tipo de canal** (ver seção 3). Versão neutra: "Diga a hora de vez em quando", "Marque os
  momentos bons (botão HiLight da GoPro ou falando “marca essa”)", "Comece forte, sem 'fala galera'". A versão
  "meta → corridas → resultado" fica só no tipo Motorista. Para quem só corta vídeo de outra pessoa (a), o passo some.

### P3 — Previsão do tempo com "pico de corrida" na tela Hoje e nos Primeiros passos  · (2)
- **Onde:** `Hoje.tsx:478-480` (`PICOS` 6–9 h e 17–20 h), `Hoje.tsx:532` ("Escolha a cidade onde você roda…
  horários de pico de corrida"), `Hoje.tsx:660-696`; passo "Escolher a cidade da previsão do tempo" (`Hoje.tsx:182`);
  `Configuracoes.tsx:922`.
- **O que o cliente vê:** um cartão de clima com faixas "pico de corrida" para quem cozinha ou faz live.
- **Proposta:** cartão e passo só com o tipo Motorista (ou ligado à mão em Configurações › Sistema). Lembrete
  que **já está no ROADMAP:** a Open-Meteo grátis não pode ser usada em produto vendido (`ROADMAP.md:98-100`).

### P4 — A prévia do "Estilo dos vídeos" mostra o Danilo dirigindo à noite  · (3)
- **Onde:** `components/PreviaCelular.tsx:21-35` (cena "motorista no carro, à noite", para-brisa e painel), `:299`
  ("Eu nunca vi uma corrida dessas, mano. Ela entrou já falando do ex"), `:383` ("GANHO DA CORRIDA");
  `components/LegendaPrevia.tsx:36-37, 56, 90, 98, 167` ("BOA CORRIDA MANO", "EU NUNCA VI UMA CORRIDA DESSAS").
- **O que o cliente vê:** todo cliente escolhe a fonte e a cor da legenda em cima do carro de outra pessoa.
- **Proposta:** cena neutra (pessoa falando para a câmera num cômodo) e frase neutra ("EU NÃO ACREDITEI NO QUE
  ACONTECEU"; pop-up "R$ 300" sem rótulo). Melhor ainda: usar um quadro do último lote do próprio canal, quando houver.

### P5 — O Estúdio inteiro fala de carro e passageiro  · (2) + (3)
- **Onde:** `pages/Estudio.tsx`
  - bloco **Privacidade** (1128-1140): "Desfocar passageiros… menos o de quem está dirigindo", "Desfocar placas de
    carro", "Cena encenada… novelinhas com amigos", "Passageiro de verdade… autorizou". → **(2)**: o bloco vem do tipo
    de canal. Placas e encenada só aparecem no tipo Motorista ou quando o canal ligar. "Desfocar passageiros" vira
    **"Desfocar rostos de outras pessoas"** (serve para a academia em (d) e para vlog de rua). "Quem está dirigindo"
    vira "quem fala mais".
  - layout "Dois rostos: **Motorista em cima, passageiro embaixo**" (159). → **(3)**: "Duas pessoas: quem fala em
    cima, a outra embaixo". É exatamente o layout que o cliente de podcast (a) procura.
  - "Como transformar o vídeo deitado **da GoPro**" (1015) → **(3)** "o vídeo deitado".
  - placeholders `D:\Videos\Danilo\gopro_hoje` (596, 919), "Ex.: corridas de sexta" (1160). → **(3)**
  - "aprova sozinho… (5 cortes, 2 com mais de 1 minuto)" fixo no texto (1152). → **(3)**: usar os números do canal.
- `components/CampoPedido.tsx:7` ("foque nas corridas da noite · história do brinco"). → **(3)**
- `pages/Configuracoes.tsx:851` "Limpar o áudio **do carro**… ronco do motor". → **(3)** "Limpar o áudio (ronco,
  chiado, vento)".

### P6 — Nome e @ do canal são UM só para o app inteiro  · (2)
- **Onde:** `config.py:50-52` (`nome_canal`, `arroba`, `marca_dagua` globais), `config.aparencia()` →
  `_identidade_do_canal`; `pacote_canal.py:312` só aplica a identidade se o canal for o padrão.
  `Configuracoes.tsx:754` ("Enquanto o Danilo não definir, fica o provisório").
- **O que o cliente vê:** quem corta 3 podcasts (a) põe o @ do primeiro e **todos os vídeos saem com esse @**. O
  estilo já é por canal (1.4.1), mas a identidade, a marca d'água e a tela final não.
- **Proposta:** `canais[i].nome_exibido`, `canais[i].arroba`, `canais[i].marca_dagua`, `canais[i].tela_final`, com
  migração (o global vira o do canal `danilo`).

### P7 — Pop-ups de dinheiro e números com rótulos de motorista em qualquer canal  · (2)
- **Onde:** `efeitos.py:158-168` (`rotulo_dinheiro`: "GANHO DA CORRIDA" se aparecer "veio", "tocou"; "RESULTADO DO
  DIA" se aparecer "hoje", "dia" ou "total"; "GASTO" se aparecer combustível), `efeitos.py:104-115`
  (`_rotulo_horas`: "TEMPO NA RUA", "CARRO LIGADO", "TEMPO RODANDO"), `efeitos.py:92-96` (unidade "CORRIDAS"),
  `efeitos.py:753-756` (moldes "Rende quanto por km?"). Chamado sem olhar o tema em `renderizar.py:2722-2726`.
  O padrão é ligado (`config.py:143-145`, `popup_dinheiro: True`).
- **O que o cliente vê:** no podcast (a), "ele ganhava 300 reais por **dia**" ganha o cartão "RESULTADO DO DIA". Na
  receita (c), "veio 30 reais o quilo" vira "GANHO DA CORRIDA".
- **Proposta:** rótulos e a unidade "corridas" só com o tipo Motorista. Nos outros canais, pop-up sem rótulo
  ("R$ 300"). Unidades por tipo (ver seção 3): kg, séries e repetições (d); gramas, xícaras e minutos de forno (c).

### P8 — O bipe de nomes atinge o convidado do podcast  · (2)
- **Onde:** `heuristica.py:2045-2056` (`NOME_CTX`: "valeu, Pedro", "obrigada, Ana", "o João… pediu/mandou/saiu",
  "pegar a Ana"), `NOMES_COMUNS` (2058-2075), chave global `ocultar_dados_pessoais: True` (`config.py:69`), texto
  "Endereço e nome **de passageiro**" (`Configuracoes.tsx:858`).
- **O que o cliente vê:** no corte de entrevista (a), "Obrigado, Ana" sai com bipe e "•••" no nome da convidada. O
  próprio criador pode ser bipado se outra pessoa disser "valeu, Caio".
- **Proposta:** "Esconder nomes de outras pessoas" por canal (ligado no Motorista, desligado em podcast e games).
  Endereço, telefone e CPF continuam **sempre** escondidos (como hoje). Na criação do canal, perguntar "Como você se
  chama?" e pôr a resposta em "Nomes liberados".

### P9 — O modo sem IA (o "produto grátis") foi calibrado só com o Danilo  · (2) + validação
- **Onde:** `heuristica.py:59-86`. O léxico **genérico** dá peso alto a dinheiro (2,0), finanças/investimento (1,6;
  comentário: "vale para qualquer canal") e "chuta aí quanto eu fiz" (público, 2,0). `heuristica.py:98`: "Mercedes" e
  "estágio" dentro do tema motorista, ou seja, **um segundo motorista (e) ganha peso por falar "Mercedes"**.
  `ROADMAP.md`: "21/22 no teste com um dia do Danilo".
- **O que o cliente vê:** em games (b) e em receitas (c), o app sem IA prefere qualquer frase com "reais" e "grana".
- **Proposta:** "dinheiro" e "finanças" com peso normal no genérico e peso alto só em Motorista e em Finanças.
  "Mercedes/estágio" sai do código e vai para as palavras extras do canal do Danilo (pacote) → **(4)**.
  **Antes de vender:** rodar o modo sem IA em 1 vídeo de cada tipo (podcast, gameplay, receita, treino). A promessa
  "IA é um plus" depende disso.

### P10 — Os textos que o Claude recebe têm exemplos de motorista em TODOS os canais  · (3)
- **Onde:** `selecionar.py:80-86` (BASE: "só estrada, painel ou celular"; "[GPS/APP]"), `:110` (etiqueta de exemplo
  "Passageiro inusitado"), `:116` (comentário de exemplo "Abriu a porta do motorista?"), `:139` (crítico: "dados
  pessoais de passageiros"); `TAREFA_EDICAO`: "cenas sem fala (estrada)".
- **Efeito:** exemplo em prompt puxa o estilo. O cliente de receitas recebe comentários com cara de vlog de carro.
- **Proposta:** exemplos neutros ("Ele não esperava essa", "Olha o resultado!"). O trecho de motorista entra só
  quando o tipo do canal é Motorista, como já acontece no `textos.py` com `tema == "motorista"`, que é o modelo certo.

### P11 — Regras do lote (5 cortes, 2 longos, horários) valem para o app todo  · (2) + (3)
- **Onde:** `config.py:42-46` (globais). Textos fixos: `AjudaTelas.tsx:42` ("a regra do canal pede 5 cortes e 2 com
  mais de 1 minuto"), `Estudio.tsx:1152`, `RevisaoCortes.tsx:183-188` ("para fechar os 5 **do dia**").
- **O que o cliente vê:** o cortador de podcast (a) quer de 8 a 10 cortes por episódio e nenhum longo obrigatório; o
  canal de receitas (c) quer 3 por receita. Com vários canais, uma regra só não serve. "Do dia" supõe gravação diária.
- **Proposta:** `canais[i].lote = {cortes, longos, duracao_longa_min, horarios}`. Padrão de canal novo: 5 cortes,
  **0 longos obrigatórios**, com a chave "Monetizar no TikTok (2 com mais de 1 min)" explicada. O canal `danilo`
  fica com 5 e 2, mais os horários 09h, 12h, 15h, 18h e 21h. Textos com os números do canal e "do lote" em vez de
  "do dia".

### P12 — "Meta do ano" / série (o pedido da dona)  · (2)
Proposta completa na **seção 4**. Pontos de código: `CartaoMeta.tsx` inteiro (título "Meta do ano", "Quanto você fez
hoje?", "R$" fixo, "O app ouviu R$ … no fechamento"); `SerieCanal.tsx:12-16` (texto padrão "DIA {n} · META
{total_curto}: R$ {acumulado}"), `:136-141` ("Meta do ano", "Já faturou", placeholder "30.000"), `:162` ("RUMO AOS 30
MIL"); `RevisaoCortes.tsx:93-104, 586-596` ("Anotar" o faturamento do dia); `pipeline.py:918-955`. A pergunta é
**"Quanto o {nome} fez em 13/12?"** e aparece mesmo quando a série é só "DIA N" sem valor (`controla_dias` é
verdadeiro para todo `tipo == "dia"`), o que **segura o selo**. O "EP N" **nunca avança sozinho**: os 5 cortes e todos os
lotes saem com "EP 5" até alguém mudar à mão. `types.ts:159-173` fala em "R$" e "faturamento".

### P13 — Coisas que só servem para a dona e não podem ir para o cliente  · (4)
- **Atualização pelo GitHub da dona:** `Configuracoes.tsx:180-186` pede um token do GitHub "logado na conta do
  projeto", repositório "Videos", com o exemplo **"PC da dona", "PC do Danilo"**. O texto expunha o nome da dona (corrigido em 21/12), e o
  cliente não tem como cumprir esses passos. O produto vendido precisa de outro jeito de atualizar.
- Textos com "D:" e "GitHub" de REGRA 0 (vale só no PC da dona): `Musica.tsx:87,274`, `pages/Musica.tsx:89`,
  `ModalNovidades.tsx:157`. → **(3)** "pasta do app".

---

## 2. Achados por tela (o que falta, além da seção 1)

| Onde | O que o cliente vê | Classe |
|---|---|---|
| `Configuracoes.tsx:772` "Para editar cortes de outro criador sem misturar o estilo do Danilo"; `:415` "As do Danilo nunca entram…"; `:411` placeholder "Ex.: Cortes Alanzoka" (nome real) | o produto fala de uma pessoa que o cliente não conhece | (3) |
| `Configuracoes.tsx:781` "Desfocar passageiros por padrão (todos os canais)" | global e de motorista | (2) por canal, com o rótulo "rostos de outras pessoas" |
| `Configuracoes.tsx:822` "Para usar no PC do Danilo… A meta e a série vão juntas" | idem | (3) "em outro PC" |
| `PalavrasCanal.tsx:43-47` "Assunto do canal": Motorista de app / Outro assunto / Descobrir sozinho | só existe um assunto, e é o do Danilo | (2) → "Tipo de canal" (seção 3) |
| `HashtagsCanal.tsx:9,85` exemplo "motorista de app vira #motoristadeapp" | exemplo de motorista | (3) |
| `LegendaCanal.tsx:45` "três corridas → 3 corridas" | exemplo | (3) "três vezes → 3 vezes" |
| `Aparencia.tsx:342` "uma passageira… barulho do carro ou o Danilo empolgado" | idem | (3) |
| `Aparencia.tsx:352` "Defina o nome e o @ do Danilo" | o cliente acha que é para preencher o nome do Danilo | (3) |
| `Aparencia.tsx:404` pop-up "Distância, horas e corridas: 143 km, 14 h, 12 corridas" | idem | (2) por tipo |
| `Aparencia.tsx` + `config.py:145` `estilo_popup: "card"` "combina com o pilar da meta" | comentário de código; o padrão é ok | (1) |
| `EditorCorte.tsx:80-81`, `DesfoqueCorte.tsx:150-161` "Desfoca os rostos de quem não é o Danilo", "passageiro autorizou? / encenada" | nome do Danilo na revisão | (3) "de quem não é você"; o lembrete do passageiro vira (2) por tipo |
| `CartaoCorte.tsx:69,172,294` "passageiros", "só o painel ou a estrada" | | (3) |
| `RevisaoCortes.tsx:527-529` "Vistas da GoPro" (estrada e interior) | só aparece com arquivo da GoPro | (1) |
| GoPro: juntar capítulos GH01/GH02, HiLight, `gopro.py` | recurso de câmera, serve a qualquer dono de GoPro | (1) |
| `Voz.tsx:441-442` roteiro para clonar a voz ("rodando de aplicativo… corridas… a meta era duzentos reais"), `:467` placeholder "Ex.: Danilo" | o cliente lê em voz alta o dia de um motorista | (3) roteiro neutro (foneticamente rico, sem tema) |
| `Referencias.tsx:316-322` temas "Meta financeira / Vlog pessoal / Carros", placeholder "canal de motorista com humor"; `types.ts:178` | são os pilares do Danilo | (2) tema livre (texto) com sugestões do tipo de canal; os 3 ficam no pacote dele |
| `Baixar.tsx:177` "gravações do Danilo" | | (3) "suas gravações" |
| `Memes.tsx:514`, `ExportarCortes.tsx:58,62` "PC do Danilo", "E:\Cortes do Danilo" | | (3) |
| `ModalNovidades.tsx:63,90,134,137-140,180-203` (11 itens citam o Danilo) | quem abre o sino lê a história do Danilo | (3) reescrever para "seu canal" ou cortar o histórico anterior à primeira versão vendida |
| `api/mock.ts`, `mockDiaADia.ts`, `mockEditor.ts`, `vozMock.ts`, `musicaMock.ts` | se o modo `?mock=1` for usado em demonstração de venda, mostra tudo do Danilo | (3) baixa prioridade |
| Pronome "ele" fixo: "quando **ele** fala um valor" (`Aparencia.tsx:401-403`, `Revisao141.tsx:49`, `config.py:85` etc.) | (c) e (d) têm muitas criadoras | (3) "quando você fala", "quando alguém fala" |
| `comentario.py:17-68` (sugestão de comentário fixado) | já depende de `tema == "motorista"` | (1) |
| `textos.py:207-378` (ganchos, descrições e tags sem IA) | já dependem do tema | (1) |
| `narracao.py:58-64` gírias na transcrição e `VISIVEIS` (uber, 99, mercedes, posto…) | a gíria já é por canal; a lista de "coisas visíveis" não | (2) `VISIVEIS` por tipo; "mercedes" (4) |
| `efeitos_prontos/lista.json`, `memes/lista.json` | biblioteca por categoria, serve a todos | (1) |
| Efeito "R$ subindo" (`animacoes.py:3,30`) | só entra se alguém puser; o nome está ok | (1). A unidade poderia ser livre ("+1.000 seguidores", "-5 kg") e servir também ao Desafio |
| Temas da interface "Faixa: amarelo sobre asfalto", "Painel noturno: do carro" (`lib/tema.ts:5-6`) | estética própria; não atrapalha | (1) |
| `heuristica.py` arco do dia, selos de horário, cortesia/oração/GPS | genérico, só pesa com vários vídeos | (1) |
| Música do YouTube com risco de strike (`Musica.tsx`) | o aviso já é por canal ("Você já leu o aviso neste canal") | (1), mas no produto vendido o **"aceito o risco"** precisa vir **desligado** e ser decisão de cada cliente, nunca vir aceito de fábrica |
| Tela final e marca d'água | desligadas por padrão | (1) |

---

## 3. A peça que destrava quase tudo: "Tipo de canal"

Hoje o único lugar que muda o comportamento por assunto é `temas` (`motorista | generico | auto`). Proposta: trocar
por um **Tipo de canal**, escolhido ao criar o canal (primeira tela dos Primeiros passos). O tipo só define
**padrões**: cada opção continua editável no canal.

| Tipo | O que liga / mostra |
|---|---|
| **Vlog / dia a dia** (padrão) | genérico; "rostos de outras pessoas" desligado; pop-up R$ sem rótulo |
| **Cortes de podcast / entrevista** (a) | layout "Duas pessoas" recomendado, cor por quem fala, **não** bipa nomes, sem "Como gravar", 8 cortes por lote, 0 longos obrigatórios, sugestão de **crédito da fonte** |
| **Games / live** (b) | bipe de palavrão sugerido, memes, **layout câmera + jogo** (não existe: falta), lotes a partir de VOD longo |
| **Receitas** (c) | não exige rosto (mãos e bancada valem), unidades gramas/xícaras/minutos nos pop-ups, gancho "olha o resultado" |
| **Fitness** (d) | "rostos de outras pessoas" sugerido (academia), unidades kg/séries/repetições/km, Desafio "dias seguidos" sugerido |
| **Motorista de app** (e) | **tudo o que hoje é do Danilo e é de motorista**: léxico, rótulos "GANHO DA CORRIDA", placas ligadas, passageiros, encenada, pico de corrida no clima, "Como gravar" de motorista, Desafio "meta em R$" sugerido (desligado) |

Opinião crítica: **fazer já** Vlog, Motorista e Podcast/entrevista (os três cobrem os testes e o segundo motorista).
Games, Receitas e Fitness entram primeiro só como **rótulo + unidades + desafio sugerido** (pouco código). Layout
câmera + jogo e "não exigir rosto" são trabalho de verdade: **depois**, quando houver cliente desses tipos.

O que **não** vai no tipo Motorista (é pessoal do Danilo, só no pacote dele) → **(4)**: Mercedes/estágio, meta
R$ 30 mil, `regras.md` atual, as 3 referências, hashtags dele, "mesmo = memo", hotwords, legenda "branca" (é uma
escolha de estilo, não do tipo).

**Faltas que o agente de premissas aponta** (o cliente procuraria e não acha):
- (a)(b) **Crédito da fonte** no vídeo ("Podcast X · ep. 123", "twitch.tv/fulano"): quem posta corte de outra pessoa
  precisa disso. Hoje só existem identidade e marca d'água.
- (b) layout **câmera em cima + jogo embaixo**.
- (a) **renomear, apagar e escolher o canal padrão**, e identidade por canal (P1, P6).
- (c)(d) unidades nos pop-ups além de R$/km/h/corridas.

---

## 4. Proposta concreta: "Desafio do canal"

### 4.1 Modelo (`canais[i].desafio`)
```
desafio = {
  ligado: false,                       # padrão de canal novo: desligado → nada aparece em lugar nenhum
  tipo: "dias" | "episodio" | "meta" | "texto",
  nome: "Meta do ano",                 # título do cartão da tela Hoje (livre)
  comeco: "AAAA-MM-DD",                # vale para "dias" e "meta" (conta o DIA N)
  contar_dias: "corridos" | "com_video",  # corridos = desde o começo (Danilo); com_video = só dias com lote gravado
  # episodio
  n: 5, avancar: "por_lote" | "manual",   # por_lote: cada lote gerado usa o N e o próximo vira N+1
  # meta
  alvo: 30000, unidade: "R$", unidade_lado: "antes" | "depois",   # R$ antes; "kg", "seguidores", "km", "livros" depois
  casas: 0,
  registro: "somar" | "valor_atual",   # somar = faturamento, km, livros; valor_atual = peso, seguidores
  sentido: "subir" | "descer",         # descer = emagrecer (92 → 80 kg)
  prazo: "AAAA-MM-DD" | null,          # "no ano" = 31/12; sem prazo = null
  pergunta: "Quanto você fez hoje?",   # editável: "Quanto você pesou hoje?", "Quantos seguidores hoje?"
  pedir_na_revisao: false,             # a revisão pede o valor do dia gravado antes de fixar o selo
  ouvir_no_video: false,               # "O app ouviu R$ 412 no fechamento" (só faz sentido com unidade R$)
  feito: 0, dias: {}, dias_em: {},     # = acumulado, valores por dia (como hoje)
  selo: { mostrar: true, texto: "DIA {n}" }
}
```
Marcadores do selo, com nomes neutros na tela: **[Dia] [Episódio] [Feito] [Meta] [Falta] [%] [Unidade]**. No
motor: `{n} {feito} {alvo} {alvo_curto} {falta} {pct} {unidade}`. Continuam aceitos os antigos `{acumulado}`
`{total}` `{total_curto}` `{valor_total}` `{dia_n}`, para que o selo salvo do Danilo continue funcionando sem
reescrever nada.

### 4.2 Tipos e textos neutros (tela Configurações › Canal › **Desafio do canal**)
Descrição: "Um selo no começo dos vídeos para quem faz série ou desafio, como “DIA 12”, “EP 5” ou “META 10K: 4.200
SEGUIDORES”. Desligado, nada aparece."

| Cartão | Texto padrão do selo | Campos |
|---|---|---|
| **Dias seguidos** | `DIA {n}` | começou em; contar dias corridos / só dias com vídeo |
| **Episódio** | `EP {n}` | próximo episódio; avançar sozinho a cada lote (ligado) |
| **Meta com número** | `DIA {n} · {feito}/{alvo_curto} {unidade}` (ou `{unidade} {feito}` com R$) | meta, unidade (R$, kg, seguidores, km, livros, horas, outra), soma ou valor atual, sobe ou desce, prazo |
| **Texto fixo** | livre, placeholder "Ex.: 100 DIAS DE TREINO" | — |

Textos que saem: "Meta do ano" (vira o **nome** que a pessoa dá), "Já faturou" → "Já feito", "Faturado" → "Feito",
"30.000" e "RUMO AOS 30 MIL" → exemplos neutros. `CampoDinheiro` só aparece com a unidade R$; nas outras, um campo
numérico com a unidade ao lado.

### 4.3 Onde aparece
- **Tela Hoje:** um cartão por canal com desafio ligado e tipo `dias` ou `meta` (hoje só aparece o do canal padrão,
  em `Hoje.tsx:136-137`).
  - `dias`: "DIA 12", sequência e um "✓ Gravou hoje" automático quando existe lote com data de hoje.
  - `meta`: número, barra, "faltam …" (ou "faltam 4 kg" no sentido de descer) e a **pergunta** do canal.
  - `episodio` e `texto`: sem cartão (não há o que anotar). No máximo uma linha "Próximo: EP 6" no Estúdio.
  - **Desligado = nada** na tela Hoje, nos Primeiros passos, na revisão ou no vídeo.
- **Revisão:** "Anotar o valor de 13/12" só com `tipo == meta` e `pedir_na_revisao`. O texto usa a pergunta e a
  unidade do canal, sem "Quanto o {nome} fez". Com `dias`, `episodio` ou `texto`, **nunca pergunta e nunca segura o
  selo** (hoje `controla_dias` segura também o "DIA N" sem meta).
- **Vídeo:** a mesma pílula de hoje (3 s depois do gancho), congelada por lote como hoje (`pipeline.serie_do_lote`).

### 4.4 Migração do canal `danilo` (nada muda para ele)
Ao carregar uma config que tem `selo_serie` (ou o formato antigo `meta`) e ainda não tem `desafio`:
- `tipo = "meta"` se `valor_total > 0`; senão `"dias"` (se tipo era `dia`), `"episodio"` ou `"texto"`;
- `nome = "Meta do ano"`, `unidade = "R$"` antes, `registro = "somar"`, `sentido = "subir"`, `contar_dias =
  "corridos"`, `prazo = 31/12 do ano do começo`, `pergunta = "Quanto você fez hoje?"`, `pedir_na_revisao = true`,
  `ouvir_no_video = true`;
- `selo.texto` copiado **exatamente** como está ("DIA {n} · META {total_curto}: R$ {acumulado}"), `feito =
  acumulado`, `alvo = valor_total`, `dias`, `dias_em`, `comeco` e `ligado` iguais;
- **teste de ouro:** para a config real do Danilo, `texto_serie()` antes e depois da migração devolve a mesma string
  ("DIA 12 · META 30K: R$ 8.400"), inclusive com lotes já congelados (`lote.json.selo_serie` não é tocado).
- Manter a leitura de `selo_serie` por uma versão e **gravar os dois** no pacote (ver 4.5), porque o PC do Danilo
  pode estar numa versão anterior.

### 4.5 O que muda no pacote do canal (`pacote_canal.py`)
- `CAMPOS_CANAL` (`:33`) ganha `desafio` (e continua exportando `selo_serie` equivalente para PCs antigos). A junção
  de dias (`juntar_dias`) vale igual para `desafio.dias`. Com `registro = valor_atual`, o "acumulado" é o valor do
  dia mais recente, não a soma.
- Para o pacote **carregar o Danilo inteiro** (e o app poder vir neutro), entram também: as opções do canal
  (`bipe_palavrao`, `desfocar_placas`, `hora_algarismo`, `giria_transcricao`, `atraso_narracao_s`), o **tipo de
  canal**, as regras do lote por canal, a identidade por canal (nome, @, marca d'água, tela final) e o padrão de
  legenda e gancho (hoje em `ESTILO_*_CANAL`). Hoje `CAMPOS_CANAL = ("id","nome","hashtags","nomes_liberados",
  "selo_serie")` não leva nada disso.
- Na importação: criar o canal se não existir e perguntar "Usar como canal padrão?".

---

## 5. Ordem sugerida (com opinião)

1. **Já (bloqueia a venda):** P1 materializado, conforme abaixo. P13 (atualizador e nome da dona). P2, P3, P4 e P5 em
   textos neutros e por tipo. Desafio do canal (seção 4).
   - **Atualização da dona/Danilo:** se já existe `config.json` com o canal `danilo`, **gravar no próprio canal**
     tudo o que hoje é implícito (opções, estilo, tema, hashtags, hotwords, desafio, e copiar `regras.md` para
     `dados/canais/danilo/regras.md`). Só depois trocar os padrões do código para neutros.
   - **Instalação nova:** pedir nome e tipo do canal. Nada do Danilo vem junto; `regras.md` do instalador vira um
     **modelo neutro** e `referencias_iniciais/` sai do instalador.
   - Sem essa ordem, a atualização mudaria o canal do Danilo sem ninguém pedir.
2. **Logo depois:** P6 (identidade por canal), P7, P8, P11 e a seção 2 inteira (é quase tudo troca de texto).
3. **Antes do primeiro cliente de outro tipo:** P9 (testar o modo sem IA em 4 tipos) e P10.
4. **Depois, com demanda:** crédito da fonte, layout câmera + jogo, receitas sem rosto, unidades de fitness e receita.
5. **Não fazer:** criar 6 conjuntos de regras ou referências prontas por tipo. É muita manutenção e o cliente
   escreve as dele. Bastam um modelo de `regras.md` com 4 perguntas ("Sobre o canal / O que vale corte / O que
   evitar / Estilo do gancho") e o Tipo de canal.

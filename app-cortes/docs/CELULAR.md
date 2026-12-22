# Destaq (antes Estúdio de Cortes) no celular — premissas, opções e plano (20/12/2026)

Agente de premissas + pesquisador. O repositório não foi mexido. Li: `CLAUDE.md`, `app-cortes/LEIAME.md`,
`docs/DESTAQUE_CUT.md`, `servidor.py` (segurança), `celular.py`, `drive.py`, `ditado.py`, `midia.py`, `placas.py`,
`transcrever.py` (trechos), `janela.py`, `web/index.html`, `components/Layout.tsx`, `components/CampoPedido.tsx`.

**Respostas da dona que decidem o caminho (20/12):**
1. O Danilo vai editar **no PC e no celular**.
2. Ele **vai** querer editar **fora de casa, com o PC desligado**.

A resposta 2 descarta a opção A ("celular como controle remoto do PC") como solução principal. Ela fica só como
complemento barato para quando ele estiver em casa.

---

## 0. Resumo em 6 linhas

- **Recomendação:** um **app Android** que roda **o mesmo motor do PC dentro do celular**. A ideia é "um núcleo, dois
  cascos": o Python do app roda no celular com o Chaquopy (MIT), o FFmpeg e o whisper.cpp vão como programas nativos, e
  a tela é a mesma tela React do PC dentro de um WebView (Capacitor). O que é editado no celular gera o vídeo **no
  próprio celular**, com placa desfocada, bipe e legenda branca. PC e celular trocam o **projeto** (arquivo pequeno),
  não o vídeo.
- **Por que não reescrever em Kotlin com o Media3:** seriam dois motores de render diferentes (`renderizar.py` +
  `editor_render.py` têm cerca de 4.250 linhas). A legenda, a placa e o bipe sairiam diferentes no PC e no celular, e
  cada correção teria de ser feita duas vezes.
- **Passo 0, obrigatório:** um teste técnico curto, antes de prometer qualquer coisa. Ele mede no S26 Ultra o tempo, o
  calor e a bateria de: transcrever 5 min, achar placas em 5 min e gerar 1 min em 1080p com legenda branca, placa e
  bipe.
- **1ª entrega útil (se o teste passar):** "**Legenda branca no celular**". Ele escolhe 1 ou mais vídeos da galeria e
  o celular junta, transcreve, põe a legenda branca (dinheiro verde com R$, números e hora em algarismo), bipa os
  palavrões, desfoca as placas e salva na galeria. Tudo **sem internet e sem PC**. É o que ele mais usa no CapCut, mas
  já com as regras do canal.
- **Depois:** o chat do Destaque Cut no celular, com o mesmo intérprete em Python. Em seguida a troca de projeto entre
  PC e celular, e por fim a linha do tempo à mão.
- **iPhone fica fora** por enquanto. Ver a seção 6.

---

## 1. Premissas: o dia a dia real do Danilo

| Situação | O que ele espera | Consequência para o projeto |
|---|---|---|
| Grava com o celular (S26 Ultra) **em pé** para as redes de vídeo curto e **deitado** para o YouTube | Abrir o app, escolher os vídeos da galeria e editar ali mesmo | Precisa ler os vídeos da galeria **sem copiar**: 4K/HDR passa de 1 GB por alguns minutos. O HDR tem de ser convertido no celular, como no PC (`SeloHdr`). |
| Grava com a **GoPro HERO8** presa no carro | Usar a gravação do dia no celular | **Premissa escondida:** os arquivos da GoPro (até 4 GB por capítulo) estão no cartão, não no celular. Caminhos grátis: o **GoPro Quik** passa os arquivos por Wi-Fi para o celular, ou um leitor de cartão USB-C (barato, mas é hardware). O app tem de juntar os capítulos (o `gopro.py` já faz) e aceitar arquivos grandes. Na maioria dos dias, o mais realista é editar **a GoPro no PC** e **o celular no celular**. |
| Edita **no carro parado, entre corridas**, ou à noite no sofá | Pedir pelo chat, por voz, rápido. Ver o resultado logo. | Microfone obrigatório (Whisper no celular). Prévia curta e rápida. **Calor:** o celular no painel, no sol, gerando um vídeo de 10 min vai esquentar e ficar mais lento. O app tem de **pausar e retomar** a geração e sugerir "gerar com o carregador". |
| O PC fica em casa, desligado boa parte do tempo | Que nada dependa do PC | O celular faz **tudo** sozinho: transcrição, placas, render e IA opcional pela chave da API. |
| Em casa, quer **continuar no PC** o projeto que começou no celular, e vice-versa | Abrir o mesmo projeto | O projeto (`destaque.json`, transcrição, trilhas de placa) é pequeno e viaja. **Os vídeos originais precisam existir nos dois lados.** A ponte é o Wi-Fi de casa (mandar os originais uma vez) ou um arquivo de projeto pelo Drive ou WhatsApp. |
| Usa **dados móveis** | Não gastar o plano de dados | Nada de mandar vídeo pela rede móvel por padrão. A IA paga manda só texto (um trecho curto da transcrição). |
| Já tem o CapCut instalado | Que seja "igual ou melhor" | O que o diferencia: **regras do canal automáticas** (placa, bipe, legenda branca, R$ verde), sem marca d'água, sem assinatura e sem a IA paga dele. |

**Expectativas que não estão no pedido e ele vai sentir falta** (em ordem de importância):
1. **Achar o vídeo pronto na galeria** do celular e **compartilhar direto** para o TikTok, Instagram e YouTube pelo
   "Compartilhar" do Android. Isso já resolve o "Publicar" no celular.
2. **Retomar** se a geração parar (ligação, tela apagada, calor). O Android fecha apps em segundo plano, então a
   geração precisa de um **serviço em primeiro plano** (com a notificação "Gerando vídeo… 42%").
3. **Espaço:** avisar antes de começar quando não couber. O mesmo cuidado do `disco.py`.
4. **Atualizar o app** sem complicação. Ver a seção 6.
5. **A IA paga no celular só funciona com a chave da API.** A "assinatura via Claude Code" não existe no celular. No
   celular, o padrão é **Sem IA**, com o intérprete local. A chave fica guardada no cofre do Android (Keystore).

---

## 2. As opções

### A. O celular como "controle" do PC (mesmo app web, responsivo, pela rede de casa)
**Como funciona:** o servidor do PC passa a aceitar a rede de casa, com pareamento por QR. O celular manda os vídeos, e
o PC transcreve e gera.

- **Prós:**
  - É o menor esforço (**P–M**) e usa 100% do motor atual.
  - Não gasta bateria do celular.
  - Já existe uma base: o `celular.py` sobe um servidor separado, só na rede privada, com código aleatório e prazo, e o
    LEIAME já ensina a configurar o Firewall.
- **Contras:**
  - **Não atende à resposta 2** (PC desligado, fora de casa).
  - O **microfone do navegador** (`getUserMedia`, usado no `CampoPedido.tsx`) só funciona com HTTPS ou localhost. Em
    `http://192.168.x.x` o Chrome bloqueia. As saídas são certificado autoassinado (aparece um alerta assustador), o
    HTTPS do Tailscale, ou o ditado do teclado (Gboard).
  - Expor o servidor inteiro na rede é arriscado. Hoje ele só aceita `127.0.0.1`/`localhost` (`TrustedHostMiddleware`
    e a checagem de origem), e há rotas que abrem caminhos do PC.
- **Variante fora de casa:**
  - **Tailscale:** grátis, até 6 usuários, aparelhos sem limite, criptografado, nada fica público, e o leigo só instala
    e entra com a conta Google. Mesmo assim **exige o PC ligado**.
  - **Cloudflare Tunnel:** deixa o app **na internet pública**. Exige domínio próprio e autenticação (Access), e o
    plano grátis tem limite de **100 MB por envio**, o que obriga a mandar em pedaços. Para leigo, não.
- **Veredito:** fica como **complemento** para casa (seção 5, item "depois"), nunca como base.

### B. App Android rodando tudo no celular
Há três jeitos de fazer.

**B1. Reescrever em Kotlin/Flutter com o Media3 Transformer**
- **Prós:** codificação por hardware, rápido e econômico. O Media3 já tem `TextOverlay`, efeitos e várias faixas
  (`Composition`).
- **Contras:**
  - É um **segundo motor**: legenda palavra por palavra, desfoque de placa, bipe, zoom e congelar seriam todos refeitos.
  - O resultado diverge do PC, e cada correção é feita duas vezes.
  - O `TextOverlay` e o `OverlayEffect` ainda são `@UnstableApi`.
- **Tamanho:** **G+**.

**B2. App web no navegador do celular (ffmpeg.wasm, Whisper WebGPU)**
- **Contras:**
  - O ffmpeg.wasm é muitas vezes mais lento que o nativo e tem limite de memória (vídeo de vários GB não cabe).
  - Gerar 10 min em 1080p fica inviável.
- **Veredito:** descartado.

**B3. "Um núcleo, dois cascos": o mesmo Python, o mesmo FFmpeg e a mesma tela dentro de um APK (recomendado)**
- **Python no Android:** o **Chaquopy** (licença MIT, com pacotes prontos de NumPy, OpenCV e Pillow) roda os módulos
  que já são Python puro ou NumPy/OpenCV: `numeros.py`, `legendas.py` (que gera o `.ass`), `busca_fala.py`,
  `placas.py` (OpenCV, sem modelo), `pedido.py`, o planejador do render e o futuro `destaque/` (projeto, operações e
  intérprete).
- **FFmpeg como programa:** é compilado do código-fonte com libass e com o codificador **h264_mediacodec**, que usa o
  hardware do celular e economiza bateria e calor. Ele vai no APK como `libffmpeg.so`, porque o Android 10+ só deixa
  executar arquivos da pasta de bibliotecas nativas.
  - Com isso, o `midia.FFMPEG` aponta para ele e o **`renderizar.py` continua chamando o FFmpeg do mesmo jeito**.
  - O `midia.py` já escolhe o codificador conforme o que existe (lista `-encoders`). É só incluir o `h264_mediacodec`
    na lista.
  - **Situação do ffmpeg-kit:** está oficialmente **aposentado**. O sucessor (FFmpegKitNext) é distribuído **só em
    código-fonte**, e há forks da comunidade sem garantia. Compilar o próprio binário evita depender deles.
- **Transcrição:** o **whisper.cpp** (MIT) vai como programa nativo, com um adaptador que devolve as palavras com tempo
  no mesmo formato que o `transcrever.py` grava hoje.
  - O faster-whisper (CTranslate2) não roda no Chaquopy.
  - Qual modelo usar (small, ou large-v3-turbo quantizado) **sai da medição no passo 0**.
  - Em celulares comuns, o "small" no whisper.cpp é "no limite"; o S26 Ultra é topo de linha.
- **Tela:** o build do `web/` (React) dentro do **Capacitor** (MIT). Ele conversa com um servidor Python **dentro do
  próprio celular**, em `127.0.0.1`, como no PC. Ou seja, a **mesma arquitetura**.
  - **Risco a conferir:** o FastAPI depende do `pydantic-core`, que é compilado em Rust e pode não ter pacote para
    Android.
  - **Plano B:** um servidor mínimo (Starlette puro ou `http.server`) só com as rotas que o celular usa.
- **Prós:**
  - Reaproveita quase todo o motor, e a placa, o bipe e a legenda saem **iguais** ao PC.
  - Uma correção vale para os dois.
  - Tudo grátis e sem internet.
- **Contras e riscos concretos:**
  - **Tamanho do APK:** algo como 150 a 250 MB. O modelo do Whisper (≈ 200 a 600 MB) é baixado na 1ª vez.
  - **Velocidade e calor:** a busca de placas em Python/OpenCV a 2 quadros por segundo e os filtros do FFmpeg (ass,
    boxblur, scale) rodam no processador. Daí a geração por pedaços, que dá para retomar, e o serviço em primeiro plano.
  - **Acesso aos vídeos:** precisa da permissão `READ_MEDIA_VIDEO` para ler os vídeos da galeria **sem copiar**.
  - **Código do PC com coisas do Windows:** o `renderizar.py` e o `midia.py` têm `CREATE_NO_WINDOW`, caminhos e
    `config.DADOS`. Isso pede uma camada pequena de "plataforma".
  - **Licença:** se o FFmpeg for compilado com o x264, ele vira GPL. Usando só o `h264_mediacodec` e o libass, fica
    **LGPL**, o que é melhor para um produto vendido no futuro.
- **Tamanho:** passo 0 **P**; 1ª entrega **M+**; paridade com o Destaque Cut **G**.

### C. Híbrido: projeto leve no celular, render no PC quando conectar
- **Prós:** o celular faz pouco.
- **Contras:** **não atende à resposta 2**, porque ele quer **o vídeo pronto** fora de casa, não só um rascunho.
  - Se o celular não gera, a prévia teria de ser em HTML, "parecida" com o final, o que o plano do Destaque Cut já
    recusou.
- **O que fica do C:** a **sincronização do projeto** entre os dois. Ela entra no B3 como etapa posterior.

### D. Nuvem
- **Custo:** um servidor com processador ou placa de vídeo para gerar vídeo, mais o armazenamento de GB por dia.
  - Os planos "sempre grátis" (por exemplo, o ARM da Oracle) pedem cartão, manutenção, e são lentos para vídeo.
  - Num produto vendido, o custo cresce com cada cliente.
- **Dados móveis:** mandar 1 a 5 GB por vídeo pela rede móvel do carro é inviável.
- **Privacidade:** rosto de passageiro e placa sairiam do aparelho.
- **Veredito:** **não**. A única "nuvem" aceitável é a do próprio Danilo (Drive ou WhatsApp) para levar o **arquivo do
  projeto**, que é pequeno.

### Quadro comparativo

| | A (controle do PC) | B1 (Kotlin/Media3) | **B3 (mesmo núcleo)** | C (rascunho no celular) | D (nuvem) |
|---|---|---|---|---|---|
| PC desligado, fora de casa | ✗ | ✓ | **✓** | ✗ (não sai vídeo) | ✓ (com dados móveis) |
| Igual ao PC (placa, bipe, legenda) | ✓ | ✗ (2º motor) | **✓** | ✓ | ✓ |
| Custo | 0 | 0 | **0** | 0 | $$ |
| Esforço | P–M | G+ | **M+ → G** | M | G |
| Bateria e calor | nenhum | baixo | **médio** (por hardware) | baixo | baixo |
| iPhone | ✓ (web) | ✗ | ✗ | ✗ | ✓ |
| Maior risco | microfone sem HTTPS; expor o servidor | divergência eterna | desempenho e calor; empacotar Python, FFmpeg e Whisper | não resolve o pedido | custo e privacidade |

---

## 3. Segurança

### No celular (B3)
- O servidor Python dentro do celular escuta **só em `127.0.0.1`**, com um **token aleatório por sessão** que o
  Capacitor injeta na tela.
  - Motivo: no Android, outro app instalado também pode acessar o `127.0.0.1`. O token impede isso.
  - As regras de hoje continuam (origem, tipos de pedido, limites de tamanho).
- **Chave da API** guardada no Keystore do Android, nunca em arquivo nem no projeto exportado.
- **Assinatura do APK:** a chave de assinatura fica **fora do GitHub** (o repositório é público), com cópia de segurança.
  Se ela se perder, não dá mais para atualizar o app já instalado.

### Na rede de casa (A, quando entrar)
- **Não** abrir o servidor principal na rede. Subir um **segundo servidor** (como o `celular.py`) só com as rotas do
  celular: mandar vídeo, projeto, prévia e baixar o pronto.
  - **Nenhuma rota** que receba caminho do PC (`CHAVES_CAMINHO`).
  - Só IP privado (e `100.64.0.0/10`, se usar Tailscale).
  - Pareamento por QR com um token longo, aparelhos que dá para revogar, e cookie `HttpOnly`/`SameSite=Strict`.
  - Desligado por padrão, com uma chave "Permitir o celular", e desliga sozinho depois de um tempo parado.
  - Só funciona com a rede marcada como "Privada" no Windows.
- **HTTP puro na rede de casa:** o tráfego vai sem criptografia. É aceitável em Wi-Fi WPA2 de casa, nunca em Wi-Fi de
  hotel. O Tailscale resolve isso (WireGuard) e ainda dá HTTPS válido para o microfone.

---

## 4. O que muda no plano do Destaque Cut (Entrega 1, na 1.7)

1. **O núcleo do Destaque Cut nasce "portátil".**
   - `cortes_app/destaque/` (`projeto.py`, `ops.py`, `interprete.py`) em **Python puro**, sem `os.name == "nt"`, sem
     `subprocess` direto, sem caminhos do Windows.
   - Testes rodando no Linux da CI, que já é o caso.
   - Assim o mesmo código roda no PC e no celular.
2. **A tela `DestaqueCut.tsx` nasce "celular primeiro".**
   - Uma coluna só: prévia em cima e chat embaixo, com "O que eu pedi" numa gaveta que sobe.
   - Botões de 44 px ou mais, que funcionam com o dedo.
   - No PC, vira duas colunas a partir de `lg:`.
   - O `index.html` já tem viewport. O `Layout.tsx` é pensado para o PC e vai precisar de um modo celular com menu
     embaixo.
3. **O microfone do chat tem dois caminhos.** No PC, `ditado.py` (faster-whisper). No celular, o whisper.cpp. A
   interface é a mesma (`POST /api/ditado`).
4. **O projeto guarda o "documento" de cada vídeo** (nome, tamanho, duração e data da gravação) em vez do caminho. Assim
   o mesmo `destaque.json` abre no PC ou no celular e reencontra os vídeos.
   - Os tempos já são "tempo do vídeo de origem" (seção 3.2 do DESTAQUE_CUT), o que torna a sincronização simples.
   - O histórico de operações facilita juntar edições dos dois lados mais tarde.
5. **Prévia "Ver este momento":** no celular, usa o mesmo render da janela de ~10 s, em 540p e com o `h264_mediacodec`.
   Meta: menos de 10 s no S26 Ultra (a medir no passo 0).
6. **A "Hora em algarismo"** (Entrega 0, na 1.6.3) entra no `numeros.py` e vale automaticamente para o celular.

**O que NÃO muda:** a Entrega 1 do Destaque Cut continua sendo feita e testada **primeiro no PC** (1.7.0). O app do
celular usa esse mesmo núcleo na versão seguinte. Fazer o PC primeiro é o jeito mais rápido de ter o chat funcionando
e testado com os pedidos reais dele.

---

## 5. Recomendação e ordem

**Caminho:** B3, "um núcleo, dois cascos". O A fica como complemento barato para casa. O C vira a sincronização. O D,
não.

### Passo 0 — teste técnico no S26 Ultra (P; nada para o Danilo ainda)
APK de teste com Capacitor + Chaquopy + FFmpeg (libass, `h264_mediacodec`) + whisper.cpp. Ele mede:
- transcrever 5 min de fala dele (modelos small e turbo quantizado): tempo, qualidade nas gírias e tempo por palavra;
- `placas.py` em 5 min de vídeo do celular em 4K/HDR: tempo e temperatura;
- gerar 1 min em 1080p 9:16 com a legenda branca do `legendas.py`, placa desfocada e bipe: tempo, bateria e tamanho;
- se o FastAPI sobe no Chaquopy (senão, o plano B).

**Critério para seguir:**
- um vídeo de 5 min pronto em menos de ~10 min, do vídeo bruto ao pronto, com o celular na tomada;
- legenda com qualidade parecida com a do PC;
- o celular sem desligar por calor.

Se falhar, a alternativa é usar o Media3 só para codificar (o FFmpeg faz o resto), ou um Whisper menor no celular com
"refazer a legenda no PC".

### Entrega 1 do celular — "Legenda branca no celular" (M+), depois da 1.7.0 do PC
- Abrir o app e escolher vídeos da galeria (1 ou mais, na ordem da gravação, arrastar para reordenar).
- Escolher 9:16 ou 16:9 e "Manter tudo".
- O celular converte o HDR, transcreve, acha as placas, põe a legenda branca (R$ verde, números e hora em algarismo,
  gírias, palavra por palavra) e bipa os palavrões (C*RALHO).
- Revisão rápida: placas achadas, com "Não é placa", e corrigir palavras da legenda.
- **Gerar** com o serviço em primeiro plano, retomando se parar. O vídeo vai para a galeria, com o botão
  **Compartilhar**.
- **Regras do canal "danilo"** embutidas (importa o pacote do canal que o PC já exporta, o `pacote_canal.py`).
- Já resolve o uso dele fora de casa com o PC desligado e ensaia o empacotamento para o resto.

### Entrega 2 do celular — "Destaque Cut no celular" (M)
O chat com microfone, o intérprete local, "O que eu pedi" com Desfazer, texto na tela, memes e sons do acervo (que ele
importa no celular), música e "Ver este momento". É o mesmo núcleo da 1.7.0 do PC. "Pedir para o Claude" só com a chave
da API.

### Entrega 3 — "Mesmo projeto no PC e no celular" (M)
- **Em casa:** pareamento por QR pelo Wi-Fi (a parte segura da opção A). O celular manda os originais e o projeto para o
  PC, e o PC manda para o celular o projeto e uma cópia leve (720p) dos vídeos da GoPro.
- **Fora de casa:** "Exportar projeto" (um `.destaque`, só o JSON, a transcrição e as placas, sem vídeo) pelo
  Compartilhar (Drive, WhatsApp), e "Importar" do outro lado.
- Sem login do Google no app. A API do Drive exigiria um projeto no Google Cloud, autorização e tela de consentimento
  para cada cliente.

### Depois
- Linha do tempo à mão (Entrega 2 do DESTAQUE_CUT).
- Música do YouTube no celular (`yt-dlp` roda no Chaquopy, mas precisa de um motor de JavaScript).
- IA local no celular.
- iPhone.
- Loja (Play Store).

---

## 6. Instalação, loja e iPhone

- **APK direto (sideload) pelo GitHub Releases:** o APK é grátis e não tem segredo. Conferido em 21/12 nas páginas oficiais:
  - **Hoje** ainda dá para instalar um app de teste direto, sem conta e sem registro. Ele usa outro nome, terminado em `.teste`
    (`app.destaq.celular.teste`), de propósito: a conta grátis só registra um nome que nunca apareceu em celular nenhum.
  - No Samsung, o **"Bloqueador automático"** precisa estar desligado (Configurações › Segurança e privacidade).
  - **A partir de janeiro de 2027** a exigência de registro (verificação de desenvolvedor do Android) começa a se espalhar, sem data
    certa para app instalado direto. Prazo de segurança nosso para a versão definitiva: **1º de março de 2027**.
  - Para a dona e o Danilo, a saída grátis é a **conta de "distribuição limitada"**: sem fim comercial, até **50 aparelhos**
    autorizados um a um; pede nome legal, endereço, e-mail e verificação em 2 etapas.
  - A chave de assinatura do app fica guardada em dois lugares (D: e Drive da dona): sem ela não dá para atualizar nem registrar.
  - O app não pede permissão de SMS, de ler notificações nem de acessibilidade: o Play Protect bloqueia no Brasil.
- **Produto vendido:** exige a verificação completa (com documento) e, para a Play Store, a taxa única de US$ 25. Isso
  **não é grátis** e é uma decisão para quando for vender.
- **Atualização:** o app confere a versão (como o `atualizacao.py` faz no PC) e abre o download do novo APK. Não há
  atualização silenciosa fora da loja.
- **iPhone:** fora. O iOS não deixa executar programas como o FFmpeg, e o Chaquopy é só para Android. O Danilo usa
  Samsung. Se um dia a venda for para quem tem iPhone, a opção A com Tailscale (PC ligado) é o caminho barato, ou o B1
  em Swift (caro).

---

## 7. Perguntas que mudam a decisão (no máximo 4)

1. **Os vídeos da GoPro também vão ser editados no celular fora de casa,** ou a GoPro fica para o PC e o celular cuida
   só do que é gravado nele? Se a GoPro entrar, é preciso passar os arquivos pelo Quik ou por um leitor de cartão, e os
   arquivos de 4 GB pesam no celular. Isso muda o tamanho da Entrega 1.
2. **No celular, o mais importante para começar é a "legenda branca automática"** (gravar, legendar e postar) **ou o
   chat do Destaque Cut?** A ordem proposta é legenda primeiro, que é a base de tudo; o chat vem na entrega seguinte.
3. **Pode instalar o app fora da Play Store** (APK, com o alerta de "desenvolvedor não verificado" ou pela conta grátis
   de distribuição limitada)? Para a loja, só quando for vender (US$ 25 e verificação).
4. **Quando ele começa no celular e continua no PC:** basta levar o **projeto** (e os vídeos irem pelo Wi-Fi de casa),
   ou ele espera que **apareça sozinho** no PC, como uma nuvem? "Sozinho" exige login do Google no app, o que é mais
   trabalho e mais risco.

---

## Fontes
- FFmpegKit aposentado; sucessor FFmpegKitNext só em código-fonte; licença LGPL/GPL:
  [README do ffmpeg-kit](https://raw.githubusercontent.com/arthenica/ffmpeg-kit/main/README.md) ·
  [DEV: FFmpegKit is retired](https://dev.to/lucquebec/ffmpegkit-is-retired-heres-how-to-fix-your-android-build-ndk-r26c-patch-35j0)
- Media3 Transformer (Composition, OverlayEffect, TextOverlay `@UnstableApi`):
  [Editing app](https://developer.android.com/media/implement/editing-app) ·
  [Multi-asset](https://developer.android.com/media/media3/transformer/multi-asset) ·
  [TextOverlay](https://developer.android.com/reference/androidx/media3/effect/TextOverlay)
- Chaquopy (MIT; NumPy, OpenCV, Pillow): [github.com/chaquo/chaquopy](https://github.com/chaquo/chaquopy)
- Whisper no celular (tiny/base rápidos, small no limite em celular comum; NPU muito mais rápido):
  [gist com relato](https://gist.github.com/danielrosehill/8de84be9e906b5a2d3b94e554e8961af) ·
  [Qualcomm Whisper-Small](https://huggingface.co/qualcomm/Whisper-Small)
- Tailscale (Personal grátis, 6 usuários, aparelhos sem limite): [preços](https://tailscale.com/pricing) ·
  [FAQ](https://tailscale.com/docs/reference/faq/pricing)
- Cloudflare (limite de 100 MB por envio no plano grátis):
  [Workers limits](https://developers.cloudflare.com/workers/platform/limits) ·
  [localtonet (Tunnel)](https://localtonet.com/blog/cloudflare-tunnel-alternative)
- Verificação de desenvolvedor Android (Brasil a partir de 30/09/2026; conta grátis de distribuição limitada até 20
  aparelhos; sideload com alerta):
  [Guia](https://developer.android.com/developer-verification/guides) ·
  [Suporte](https://support.google.com/android-developer-console/answer/16561738) ·
  [Distribuição limitada](https://developer.android.com/developer-verification/guides/limited-distribution) ·
  [Blog, mar/2026](https://android-developers.googleblog.com/2026/03/android-developer-verification-rolling-out-to-all-developers.html?hl=pt_BR)

## Decisões da dona (20/12)
- GoPro: TAMBÉM editada no celular (fora de casa). Precisa caber no plano: passar o vídeo da GoPro para o celular
  (GoPro Quik por Wi-Fi ou leitor de cartão USB-C), arquivos de ~4 GB, calor e bateria; prévia por cópia leve.
- Começar o celular pela LEGENDA AUTOMÁTICA (legenda branca, placa, bipe no aparelho); o chat vem depois.
- Instalar FORA da Play Store (APK com o aviso do Android ou conta grátis de até 50 aparelhos).
- O projeto começado no celular deve APARECER SOZINHO no PC (sincronização automática; exige login com a conta do
  Google no app do celular e do PC — planejar Google Drive/appDataFolder ou similar, grátis, sem servidor próprio).

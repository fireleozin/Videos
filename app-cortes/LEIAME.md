# Estúdio de Cortes — guia rápido

App que roda **no seu PC** (Windows) e transforma as gravações do Danilo (celular e GoPro) em:

- **✂️ Cortes**: 5 vídeos curtos verticais por dia (TikTok, Reels, Facebook, Shorts), com legenda animada, gancho, marca d'água, tela final e agenda de horários; pelo menos 2 com mais de 1 minuto (monetização).
- **🎬 Edição completa**: o vídeo longo do YouTube editado (sem pausas, sem takes repetidos, com legendas, capítulos na descrição e sugestão de miniatura).

O Claude escolhe os momentos e monta a edição; um **crítico** revisa as sugestões e outro confere o vídeo final. Você só revisa e aprova.

---

## 1. Instalação (uma vez só, ~15 min)

1. **Python 3.12**: baixe em <https://www.python.org/downloads/> e, na instalação, **marque "Add python.exe to PATH"**.
2. Copie a pasta `app-cortes` para o PC (por exemplo `C:\EstudioCortes`).
3. Dê dois cliques em **`instalar.bat`**. Ele instala o FFmpeg (editor de vídeo usado por trás) e as bibliotecas do app.
   - Se ele instalar o FFmpeg, **feche a janela e rode o `instalar.bat` de novo** (o Windows só enxerga o FFmpeg numa janela nova).
4. Dê dois cliques em **`iniciar.bat`**. O app abre no navegador. (Deixe a janela preta aberta enquanto usa.)

### Acesso ao Claude (uma vez só)
O app usa a API da Anthropic para escolher os momentos. Crie uma conta em <https://console.anthropic.com> (é separada do claude.ai) e adicione créditos. Depois, escolha **uma** das formas:

- **Login pelo navegador (recomendado):** instale a ferramenta `ant` e rode `ant auth login` num terminal; o app passa a usar esse login sozinho.
- **Ou chave de API:** no console, crie uma chave e cole em **⚙️ Configurações → Chave da API** no app.

**Custo estimado:** cerca de US$ 0,50 a 1,00 por lote de vídeos de até ~2 h (transcrição e edição rodam de graça no seu PC; só a escolha dos momentos e os críticos usam a API). Dá para baixar o custo em Configurações → Esforço.

> Na primeira transcrição, o app baixa o modelo de voz (~1,6 GB). Só acontece uma vez.

---

## 2. Rotina diária

1. **➕ Novo lote** → escolha **Cortes** ou **Edição completa**.
2. Coloque os vídeos: cole links (YouTube, TikTok, Instagram, Google Drive — arquivo ou pasta), arraste arquivos, ou informe a **pasta do PC** (melhor para os arquivos grandes da GoPro, pois não copia nada).
3. Clique em **🚀 Começar**. Pode fechar o navegador: ele continua trabalhando.
4. Em **📂 Lotes**, quando aparecer **👀 Aguardando sua revisão**: assista as prévias, veja a nota e a opinião do crítico, troque o gancho se quiser, ajuste os tempos, desligue o que não gostou.
5. Clique em **🎬 Renderizar**. No fim, os vídeos ficam em **✅ Prontos**, com a descrição pronta para copiar e a planilha `agenda.csv` (horário, arquivo, descrição, hashtags) na pasta do lote.

---

## 3. Referências de estilo
Em **🎯 Referências**, cole o link de canais ou vídeos que vocês querem usar como modelo. O app baixa uma amostra, mede o ritmo de cortes e de fala, olha os quadros, e o Claude escreve um **guia de estilo** (que vocês podem editar). Os guias ligados entram em todo lote: nas escolhas, na edição e no crítico.

## 4. Identidade do canal
Em **⚙️ Configurações**: nome, @, marca d'água, hashtags, cor da legenda, foto de perfil (aparece na tela final) ou uma tela final pronta (PNG 1080x1920). As **Regras do canal** (o que vale corte, o que evitar, estilo da descrição) também ficam lá e podem ser editadas a qualquer momento.

---

## 5. Dicas de gravação (fazem diferença no resultado)
- **GoPro:** use a lente **"Linear"** (sem efeito olho de peixe) e, se der, **4K**: o recorte vertical fica nítido e sem distorção. O app junta sozinho os arquivos que a GoPro divide (GX01…, GX02…).
- **Celular:** em pé para os vídeos curtos, deitado para o YouTube.
- Evite música alta no rádio durante a gravação (direitos autorais derrubam vídeo).
- O app mantém risadas e reações, mas silêncios longos viram cortes secos (dá para desligar por vídeo).

## 6. O que cada opção de enquadramento faz (vídeos verticais)
- **Automático**: o app decide por trecho.
- **Seguir rosto**: recorta o vertical acompanhando quem está falando.
- **Duas pessoas**: motorista e passageiro empilhados (um em cima, outro embaixo).
- **Vídeo inteiro + fundo desfocado**: para estrada/paisagem.
- **Desfocar passageiros**: desfoca todos os rostos menos o maior (o do Danilo). Para as cenas encenadas com conhecidos, deixe desligado.

---

## 7. Problemas comuns
- **"Chave da API inválida"**: confira em Configurações ou refaça `ant auth login`.
- **Link do Instagram/TikTok não baixa**: alguns exigem login; baixe o vídeo e arraste o arquivo.
- **Lento para transcrever**: em Configurações → Transcrição, escolha **Rápida** (um pouco menos precisa).
- **Erro em um lote**: em 📂 Lotes aparece o motivo e o botão **Tentar de novo**; o log completo fica em *Detalhes técnicos*.

Arquivos de cada lote: `dados\lotes\<data_nome>\` (entrada, prévias, prontos).

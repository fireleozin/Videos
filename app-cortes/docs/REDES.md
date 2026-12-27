# Postar nas redes: desenho (Instagram primeiro)

Resumo do que já foi provado antes de o código se perder (12/2026). Nada aqui é segredo; chaves ficam só em `segredos.protegido`.

## Regras que não mudam
1. **Nunca postar duas vezes vale mais do que postar na hora.** Na dúvida, o app pergunta à rede; se ela não souber dizer, para e pergunta à pessoa.
2. **Nada sai sem aprovação** daquele vídeo, texto, conta e hora. Mudou qualquer coisa antes do envio, volta a pedir. O "aprovado pelo app" da fila da
   noite não vale como aprovação de postagem.
3. A publicação à mão continua existindo, como reserva de qualquer falha.
4. Sem biblioteca nova: `urllib` dá conta do envio (arquivo lido aos poucos, com progresso e cancelamento).

## Instagram
- Conta profissional ligada a uma Página do Facebook; app da Meta no nome da dona, sem análise (conta própria). Chave colada na tela do app.
- Fluxo: criar o container (Reel, envio direto do arquivo) > mandar o arquivo > esperar ficar pronto > publicar na hora marcada.
- O Instagram não agenda pela API e o container vale 24 h: preparar um pouco antes e publicar na hora, com o PC ligado.
- O vídeo do app sai com "edit list", que o Instagram não aceita: cópia de envio obrigatória (sem quadros B, índice no começo, som e imagem em zero):
  `-bf 0 -g 60 -flags +cgop -use_editlist 0 -movflags +faststart`, 30 fps, AAC 48 kHz 128k, até 290 MB. Só trocar a embalagem não serve (a imagem
  começa 67 ms atrasada). Conferir o arquivo antes de enviar.

## Fila (`dados/redes/postagens.json`)
- Um post vivo por lote + item + versão + rede. `resumo` = sha256 do que foi aprovado (rede, conta, textos, opções, hora, arquivo).
- Gravada em **duas cópias iguais**, cada uma com temporário, `fsync` e troca; ao abrir vale a de `rev` maior. Só depois das duas o app dá um passo sem
  volta. Uma cópia "da versão anterior" não basta: na prova, ela fez o Instagram postar duas vezes.
- Ordem: primeiro o segredo da sessão de envio, depois a fila.
- Interface de cada rede: `conferir`, `avancar` (um passo por vez, salvando antes e depois), `perguntar` (achou / não achou / não sei), `resultado`, `numeros`.

## Segredos
- Nomes de campo com `token`, `chave` ou `segredo` (é assim que o diagnóstico os esconde). Antes do primeiro login: o "Copiar diagnóstico" precisa
  esconder os formatos da Meta (`EAA…`), do Google (`ya29.`, `1//0`, `GOCSPX-`) e do TikTok (`act.`, `rft.`), e `Authorization`/`access_token`.

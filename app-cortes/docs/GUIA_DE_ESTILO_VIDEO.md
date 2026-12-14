# Guia de estilo dos vídeos do app (vale para todos os canais)

Referência para o render automático e para o crítico de qualidade visual. Saída em 1080×1920 a 30 fps.

1. **O rosto é o efeito.** Nada cobre a zona testa–boca (legenda, card, meme, seta, overlay, logo). Olhos entre
   38% e 42% da altura no recorte. Se o rosto não cabe, o efeito muda de lugar ou não entra.
2. **Todo efeito precisa de motivo** na fala ou na reação (número, grito, risada, surpresa). Pausa sem efeito também
   é ritmo.
3. **Orçamento de densidade, por 30 s:** até 2 zooms de ênfase, 2 pop-ups, 1 comentário, 1 meme (e 1 por corte),
   3 SFX, 1 efeito pronto, 1 transição (só entre cenas). Nunca mais de 2 coisas na tela além da legenda, nem 2
   elementos novos no mesmo segundo.
4. **Uma família visual:** Inter (Black para impacto, Bold para cartões). Cores: branco, amarelo #FFE14D (destaque),
   verde #3EE58A (dinheiro/resultado), preto 60–85% nos cartões. Cantos com raio 0,36× o tamanho. Movimento: entrada
   de 120–250 ms com desaceleração, saída ≤200 ms, nunca linear. Nada de star wipe, cubo 3D, glitch em série.
5. **Lugares fixos:** gancho em y 19% (72 px, até 2 linhas, 3,5–6 s); legenda em y 68% (60–72% se desviar do rosto),
   88 px, até 3 palavras, bloco ≤800 px, muda de altura só na troca de plano; card/comentário acima da cabeça
   (0,21–0,30H) ou entre rosto e legenda; selos em y 250–290, um por vez. **Área proibida:** y < 230, y > 1440 e
   x > 900 entre y 800 e 1700 (botões das plataformas). **Área segura comum:** x 60–900, y 230–1440.
6. **Tempo de leitura:** texto por ≥ 0,35 s + 65 ms por letra (mínimo 1,8 s). Nada além do gancho nos 2,5 s iniciais
   nem nos 2 s finais.
7. **Começo e fim:** primeira fala em ≤ 0,3 s, com a frase-gancho e rosto ou objeto no quadro. Fim com respiro de
   0,35–1,2 s numa pausa (≤3 dB acima do ruído), fade de 0,2 s; a legenda sai 0,15 s antes do fim. Nunca cortar
   risada nem terminar em "…".
8. **Cortes e transições:** o corte segue a fala, nunca a música. Emendas de pausa: corte seco, microfade de 8 ms,
   zoom alternado 1,10, ≤1 emenda a cada 1,5 s. Transições só entre cenas/arquivos (chicote 0,2 s; preto 0,4 s só
   na edição longa). Câmera lenta nunca na fala; fala acelerada no máximo 1,15×.
9. **Som:** voz −14 LUFS ±0,5, pico real ≤ −1,5 dBTP, ≤1 LU de diferença entre cortes. Música sob a fala 18–22 LU
   abaixo (22+ se tiver letra), nas pausas 10–12 LU abaixo; ducking desce 0,12–0,15 s antes da fala e sobe em
   0,45–0,6 s; fade da música 0,5 s na entrada e 0,8–1,2 s no fim. SFX 12–16 LU abaixo; meme 4–6 LU abaixo;
   bipe 1 kHz a −20 dBFS com 40 ms de folga e fade de 10 ms.
10. **Privacidade e confiança:** GPS e voz do app nunca na legenda; endereço/nome de passageiro com bipe ou "•••";
    palavra duvidosa do Whisper não aparece; valor da meta sempre o informado pela pessoa.
11. **Variedade sem template:** o mesmo meme, molde de comentário ou efeito pronto não se repete no lote; dois cortes
    não têm a mesma sequência de efeitos.
12. **Teste final de todo corte:** assistir no celular sem som e com som; folha de contato de 1 quadro/s; composição
    com a interface das plataformas; `ebur128`. Pergunta de editor: "se eu tirar este efeito, o vídeo piora?" Se não,
    o efeito sai.
13. **Marca:** logo ≤ 18% da largura, opacidade 70–85%, na área segura, fora do rosto e do gancho; só se ligada.
14. **Corte manual:** as regras automáticas de emenda, legenda, volume e fim continuam valendo. O manual decide o quê;
    o app garante o como.

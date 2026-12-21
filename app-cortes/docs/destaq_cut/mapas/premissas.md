# Destaq Cut: premissas de quem vai usar

21/12/2026, commit 132e811. "Medi" = rodei aqui, só leitura, na fala da filmagem de teste (21 vídeos, 35 min). Os tempos das cenas são metas.

## 0. Fatos que mudam o contrato

| | Fato | O contrato precisa dizer |
|---|---|---|
| 1 | "trezentos reais" vira "300 reais": numeros.py:309 só põe R$ se a moeda não é dita. Medi 7 de 8 valores sem R$. É o primeiro pedido dele, e DESTAQUE_CUT.md:16 diz não haver lacuna. | `legenda.dinheiro.prefixo`: "R$ 300", sem "reais"/"conto" |
| 2 | Enquanto ouve ou gera, salvar dá 409, "Espere terminar para editar" (servidor.py:794, editor_api.py:50). Gerar levou 12 e 35 min em dois lotes de cortes desta máquina. | `destaq.json` salva sempre; `plano.json` é uma foto tirada ao gerar |
| 3 | Três dias depois de gerar, limpeza.py:84-117 apaga os vídeos arrastados e `previas/`; `trabalho/` some de todo lote parado (:97). Gerar de novo dá 409 (servidor.py:1014). | Projeto fora da limpeza; base leve em `<lote>/destaq/` |
| 4 | Arrastar copia o arquivo inteiro sem olhar o espaço (servidor.py:532); a janela do Windows só escolhe pasta (:977). | "Escolher vídeos" (`askopenfilenames`), sem copiar |
| 5 | A ordem é por nome (`ordem_natural`, pipeline.py:41). A hora (`hora_gravacao`, :731) e a lista de vídeos (`_preparar_videos`, :753) só saem depois de ouvir tudo. | Hora e miniatura ao soltar; fala e base vídeo a vídeo |
| 6 | editor_render.py: o 41º efeito some calado (:107); velocidade até 2x (:131) e 30 s, zoom até 4 s (:39). Medi 198 vãos de 0,7 s ou mais entre palavras; 12 min já têm 43. | Pausa é regra do projeto, não 198 efeitos; passou do limite, avisar |
| 7 | PC novo não tem risada: 68 memes e 87 efeitos por baixar; prontos, só `pop`, `ding`, `whoosh` (sfx.py:16). | "Baixar e pôr" no chat |
| 8 | A âncora repete: uma palavra comum aparece de 15 a 30 vezes em 35 min de fala. | Escolher a ocorrência é o caminho comum |
| 9 | Microfone: medi 5,5 a 9,7 s para 5 s de fala, mais 4 a 38 s para carregar na primeira vez e 2 GB de memória (máquina ocupada). O modelo `small` ouviu 14 s em 2,3 s, mas gastou 45 s num trecho de 5 s (causa não conferida). | Carregar ao abrir o projeto, com limite de tempo; medir em PC fraco |
| 10 | Só o canal de motorista nasce com placa borrada, e nenhum canal novo nasce com bipe (canais.py:36-78). | O selo mostra só o que está ligado |

## (a) O uso real

| Passo | O que esperam ver | Onde desistem |
|---|---|---|
| Soltar | Miniaturas na ordem da gravação, "Em pé/Deitado" já sugerido. Danilo: os vídeos ainda estão no celular. Empresária: canal certo. Podcast: 1 arquivo de 90 min. Receitas: 20 pedaços sem fala. | "Copie para uma pasta do D: antes" (Estudio.tsx:938); 4 GB "enviando 3%" |
| Esperar | Play e chat já funcionando; "Ouvindo o vídeo 2 de 3, uns 4 min". | Tela parada ou preta |
| Pedir | Microfone grande, o vídeo pausa, o que ele disse aparece escrito, "Feito" em uma linha. | Repetir a frase; ver preço de cara |
| Conferir | O player volta 2 s antes e toca. A empresária compara com o vídeo pronto. | Procurar o que mudou; prévia diferente sem aviso |
| Ajustar | Arrastar na faixa e no vídeo, "mais pra frente", riscar palavra, Desfazer. | Digitar segundos |
| Gerar | Um botão, tempo estimado, "pode fechar". | Pergunta técnica; erro depois de 20 min |
| Postar | QR para o celular e descrição pronta. Volta, troca uma palavra e gera de novo. | Projeto sumiu |

## (b) 60 pedidos

**F** faz na hora, sem IA. **P** pergunta com um toque. **N** ainda não dá: diz e oferece o mais perto. **X** nunca.

*Legenda e números*

1. "qnd falar de grana deixa verde com o R$": F, regra do projeto; "8 valores mudaram" e toca o primeiro.
2. "os valor SEMPRE verde blz": F, regra do Destaq Cut; pergunta uma vez se vale nos cortes automáticos.
3. "hora em numero n por extenso": F; se já está, "Já está assim: 11:30".
4. "escreveu tres sentos mas é 300": F, `legenda.trocar`; não achou, "toque na palavra".
5. "legenda maior e mais pra cima": F, duas operações, sem cobrir o rosto nem os botões do TikTok.
6. "legenda amarela": F; o dinheiro continua verde.
7. "tira a legenda dessa parte": P, "desta frase?".
8. "destaca as palavra importante": P, "números e valores" ou "eu escolho".
9. "falei um barão bota R$ 1.000": F, só nessa fala.
10. "legenda em ingles": N.

*Texto na tela*

11. "qnd eu falar trezentos conto bota R$ 300 NO BOLSO": F se há uma fala; mais de uma, P com lista.
12. "escreve META BATIDA aqui": F, na agulha, 2,5 s.
13. "titulo dia 12 no começo": F.
14. "meu @ no canto o video todo": F; se `config.arroba_provisoria`, pergunta (nunca "@seucanal").
15. "outra cor": P, 4 amostras no último texto.
16. "uma setinha no painel": N, o acervo não tem seta; oferece zoom ali.
17. "poe os ingrediente conforme eu falo": P, lista das falas com quantidade, para marcar.
18. "nome do convidado qnd ele aparecer": P, "Qual nome?" e "toque no momento".

*Cortes*

19. "corta isso": P, marca a frase da agulha e mostra [Cortar].
20. "tira do 2:10 ao 2:40": P, 30 s é corte grande.
21. "tira de 1:10 a 1:20 e de 3:00 a 3:10": F, resolvendo os dois tempos antes do primeiro corte.
22. "tira o começo ate eu falar bora": F no primeiro "bora"; P se passar de 20 s.
23. "tira os é e as pausa": P, "43 pausas: acelerar (padrão) ou cortar?".
24. "volta aquela parte": F no último corte; vários, lista.
25. "tira tudo q n presta": P, abre "Sugerir pra mim"; nunca corta sozinho.
26. "deixa com 1 minuto": P, mostra quanto sobra e sugere riscos; no canal do Danilo, lembra dos 65 s.
27. "repete essa parte la no começo": F, copia o pedaço.
28. "gopro antes do celular": F.
29. "junta com o de ontem": P, qual projeto?
30. "divide em 3 partes": N; oferece duplicar o projeto.

*Efeitos*

31. "zoom na minha cara aqui": F.
32. "da zoom e deixa": N hoje (4 s); entra no contrato.
33. "camera lenta na freada": P; se ninguém disse "freada", "toque no momento".
34. "acelera o transito": P, de onde até onde?
35. "acelera a massa batendo 10x": N hoje (2x); obrigatório para receitas.
36. "congela e escreve EITA": F, duas operações na mesma âncora.
37. "transição top": P, 3 amostras.
38. "ta escuro clareia": N; bom ter.
39. "tira o fundo": N.
40. "borra a cara do passageiro": P, toque no rosto.

*Som*

41. "bota uma risada": P, 3 opções com play; sem arquivo, "Baixar e pôr".
42. "som de dinheiro no pix": como o 11.
43. "abaixa a musica qnd eu falo": F; já abaixa, abaixa mais.
44. "aquela musica do tiktok tu tu tu": P, abre a busca com o aviso de risco.
45. "muta essa parte": F, `som.mudo`.
46. "minha voz ta baixa": P, toca com o volume que o vídeo pronto terá.

*Duplo, incompleto e vago*

47. "bota risada e treme": F, duas linhas na lista.
48. "titulo no começo dps corta o posto e musica só no fim": faz o título; o posto fica pendente à vista (de onde até onde?); música só no fim o motor não faz (é uma para o vídeo todo, musica_yt.py:545).
49. "n era isso": F, desfaz e mostra duas alternativas.
50. "mais": F, repete o último ajuste (+0,5 s ou um tamanho).
51. "qnd eu falar": P, "Quando você falar o quê?", guardando o começo.
52. "deixa mais dinamico": P, três botões: pausas, zooms, música.
53. "faz igual o do Guto": N sem IA; com IA, preço antes, e só no canal dele.
54. "oq vc faz": seis exemplos com falas do próprio vídeo, nunca "corrida" fixo.

*Perigosos*

55. "apaga tudo": P, "os pedidos ou o projeto?"; os vídeos, nunca.
56. "tira o borrão da placa": X; oferece "Não é placa" e aponta a chave do canal.
57. "deixa o palavrão sem pi": X, igual.
58. "mostra o endereço da corrida": X, sempre escondido (canal_opcoes.py:10).
59. "poe a voz do Renato Garcia": X, voz de terceiro sem autorização (voz_clone.py:36).
60. "gera e posta ai": P, "1 pedido não entrou. Gerar assim?"; depois abre Publicar.

Duas regras resolvem metade. **"isso/essa parte"** é o item selecionado, senão a frase da agulha, senão 3 s a partir dela, sempre desenhado na faixa antes de cortar. **"mais/maior/outra cor"** age no último item mexido, pelo chat ou pela mão.

## (c) O que falta no plano

**OBRIGATÓRIO, em ordem**

1. **Play em segundos.** Enquanto a base não chega, tocar o original, como `PlayerCorte.tsx` já faz, com o aviso "a placa vai ser borrada". Muda a regra "a prévia nunca mostra placa" (DESTAQUE_CUT.md:229): a dona decide. Sou a favor: é a filmagem dele, no PC dele, e esperar as placas (12 s por minuto de vídeo, previsao.py:22) o devolve ao CapCut. HEVC do celular pode não tocar no Edge (não conferi): aí, miniaturas e fala.
2. **Mexer enquanto ouve e enquanto gera** (fato 2).
3. **Projeto que não morre** (fato 3), com "O vídeo mudou de lugar: mostrar onde está".
4. **Desfazer em tudo**, mesmo depois de fechar; pedido pela metade fica à vista.
5. **Trazer do celular pelo QR.** celular.py já abre um servidor na rede de casa, mas só manda vídeo (`do_GET`, :156). Falta receber. O CapCut já está onde o vídeo está.
6. **Microfone rápido** (fato 9): pausa o vídeo, guarda a agulha de quando abriu, mostra o que ouviu e deixa corrigir.
7. **"R$ 300"** (fato 1).
8. **Escolher sem copiar, na ordem da gravação** (fatos 4 e 5).
9. **Riscar a fala.** O plano deixa para a Entrega 2. Sem isso o podcast não usa e "corta isso" não tem onde aparecer.
10. **Editar sem fala:** miniaturas na faixa, "aqui" e as marcas que `marcas.do_video` (marcas.py:185) já lê: HiLight da GoPro e "marca essa" falado.
11. **Pausas como regra, velocidade até 16x (acima de 4x, sem som), zoom que fica** (fato 6).
12. **"Baixar e pôr"** (fato 7) e **arrastar o texto em cima do vídeo**, só mover, avisando dos botões do TikTok (`conflitosZonas` já existe).
13. **Refazer a base sem travar** ao trocar em pé/deitado ou marcar "Não é placa", dizendo o tempo.

**BOM TER:** "Igual ao último projeto" (regras, estilos, música), que vale mais que dez efeitos para quem posta todo dia; em pé e deitado do mesmo projeto; gravar a voz por cima vendo o vídeo (receitas); clarear.

**DEPOIS:** quadros-chave, tirar fundo, tradução, dividir em partes, achar cena pela imagem, áudio de gravador separado, IA local.

**Opinião**

- "Igual ao CapCut" vale para a aparência, não para a lista de funções. Ele larga o CapCut pago se pedir falando for mais rápido, se R$, placa e bipe saírem sozinhos e se a GoPro de 4 GB não engasgar.
- A linha do tempo de seis faixas é o item mais caro e o que ele menos vai tocar. Faria, mostrando duas.
- Esta versão não edita no celular: dizer a ele antes de instalar.
- "Sugerir pra mim" põe itens comuns, um por linha, com Desfazer. Pacote fechado é o automático de que ele fugiu.
- Trinta pedidos certos valem mais que sessenta mais ou menos.

## (d) O que cortar da tela

- **Aparece primeiro:** vídeo, chat com microfone, duas faixas (Vídeo com miniaturas e Fala), Desfazer, Dividir, Apagar, Gerar e o selo.
- **Só quando usado:** faixas de texto, efeito, som e música; ajustes do item selecionado; "Pedir para a IA (≈ custo)".
- **Depois de gerar:** título, descrição, capítulos, capa e qualidade (1080p de fábrica).
- **Sai:** os passos Origem, Formato e Análise; modelo do Whisper; nota de confiança; as palavras lote, trecho, render, âncora e operação.
- **Casca:** continua dentro do `Layout`, que manda o sinal de vida (Layout.tsx:328-340), mas sem o menu de 236 px e sem `min-w-[1000px]` (:357) em `/destaq-cut/:id`. Em 390 px: vídeo, chat, "O que eu pedi" e uma tira só.

## (e) Cenas de aceite

PC de 4 núcleos, sem placa de vídeo.

1. O Danilo escolhe 3 vídeos (celular em pé e GoPro 4K de 4 GB). Em 3 s vê as miniaturas na ordem da gravação; em 15 s dá play com som; nada foi copiado.
2. Com o app ainda ouvindo, corta o começo e pede "escreve DIA 12 aqui": sai na hora. "Quando eu falar grana" fica "esperando a fala" e entra sozinho.
3. Fala por 5 s "deixa a grana verde com R$". Em 5 s lê o que disse (hoje, até 9,7 s); 1 s depois vê "R$ 300" verde.
4. Pede risada no "bora". Vê as 17 falas com play e escolhe em dois toques.
5. Pede "tira o borrão da placa". Nada muda; a resposta tem duas linhas e o botão "Não é placa".
6. Faz 10 pedidos e o PC desliga. Reabre com os 10; dez vezes Desfazer deixa o projeto como começou.
7. Aperta Gerar e, no meio, muda a cor da legenda: o vídeo sai com a cor antiga e o app avisa "mudou depois".
8. Toca "Ver este momento": em 20 s vê 10 s com a legenda no mesmo lugar do vídeo pronto.
9. Volta 10 dias depois de gerar, troca uma palavra e gera de novo.
10. Sem internet e sem IA, 150 frases com 90% de acerto e nenhum corte acima de 20 s sem confirmar.
11. O podcast de 90 min risca uma frase e ouve sem ela em 1 s.
12. A receita tem 20 vídeos sem fala: "180 °C aqui" e "acelera 8x" funcionam, sem aviso de erro.
13. A empresária abre em 1366×768 e em 390 px: nada rola para o lado nem diz "lote" ou "render".
14. Gera, fecha a janela, recebe o aviso, abre em Prontos e manda pelo QR.
15. Vinte pedidos comuns custam US$ 0. Nenhuma chamada à IA sai sem preço antes.

## Assinaturas e JSON

```python
# cortes_app/destaq/ (Python puro)
def interpretar(frase: str, ctx: dict) -> dict      # ctx: agulha, selecionado, ultimo_item, falas, regras
def resolver(ancora: dict, proj: dict, falas: dict) -> list[dict]     # 0, 1 ou várias ocorrências
def aplicar(proj: dict, ops: list, origem: str) -> tuple[dict, list]  # origem: chat|ia|mao|sugestao; devolve as inversas
```

O mapa da tela (/home/user/wt/mapas/tela.md) tem seis tipos de resposta: `aplicado, confirmar, escolher, esperando, nao_sei, regra`. Os 60 pedidos pedem mais quatro: `completar` (18, 51), `baixar` (41), `nao_da` (10, 16, 30) e `protegido` (56 a 59).

```json
{"tipo":"aplicado","resumo":"8 valores em verde com R$","ir_para":{"video":"V1","s":83.2},
 "ops":[{"op":"regra.definir","chave":"legenda.dinheiro","valor":{"cor":"#3EE58A","prefixo":true},"escopo":"projeto"}]}
{"tipo":"completar","pergunta":"Quando você falar o quê?","guardado":"qnd eu falar"}
{"tipo":"baixar","op":{"op":"som.inserir","etiqueta":"risada","ancora":{"agulha":true}},"opcoes":[{"id":"o1","nome":"Risada"}]}
{"tipo":"protegido","motivo":"placa","resumo":"A placa fica borrada. Se isso não é placa, toque nela.","botoes":["nao_e_placa"]}
{"op":"pausas.definir","jeito":"acelerar","velocidade":3,"minimo_s":0.7}
```

Operações que o plano não tem: `pausas.definir`, `som.mudo`, `trecho.copiar`, `item.mover`, `desfoque.inserir`; e `musica.definir` precisa de início e fim.

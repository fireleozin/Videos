# Provas do Destaq Cut

Protótipos que já rodaram e foram medidos em 21/12/2026. **São referência, não código do app**: cada equipe aproveita o
que servir, escreve a versão boa no lugar certo (com teste) e, no fim da construção, esta pasta sai do repositório. Os
caminhos `/home/user/wt/...` dentro dos scripts são da máquina onde a prova foi feita.

| Pasta | O que tem |
|---|---|
| `motor/manter_tudo_e_riscos.diff` | as quatro guardas do "Manter tudo", palavra riscada e a regra local da linha 882 de `legendas.py` |
| `motor/textos.py` | texto livre desenhado no `.ass` |
| `motor/seco.py`, `sintetico.py`, `raiva.py` | ensaio seco (tudo menos o FFmpeg final), clipe sintético, efeito "raiva" |
| `janela/remendo_ramo.diff` | efeito longe do começo não enche mais a memória (`tpad`), margem da cópia leve |
| `janela/texto_livre.py`, `textos_9x16.jpg` | estilos de texto com as medidas escolhidas |
| `janela/receita_riscar.py`, `audio_*.py` | emenda sem estalo ao riscar palavra; pausa acelerada com o som ambiente |
| `janela/ass_desloc2.py`, `seco_manter.py` | janela com o `.ass` do projeto inteiro; duração exata com "Manter tudo" |
| `tela/` | linha do tempo de faixas (canvas + DOM), medições e o esqueleto da página |
| `player/legenda_e_player_ao_vivo.diff` | legenda ao vivo (libass em WebAssembly) e player que pula cortes sem engasgo |
| `ia/` | camada de provedores, montagem do pedido, validador e casos de ataque |

# Destaq Cut: lote, plano e processos

Base: commit 132e811 (1.7.4). **[rodei]** = confirmado numa cópia isolada do motor (`/home/user/wt/rascunho/plano`, Linux); o resto foi lido no código. `.py` sem pasta = `app-cortes/cortes_app/`; `.tsx` = `web/src/`. Rotas e campos seguem `mapas/tela.md`; o item de render segue `mapas/motor.md`.

## 0. O que o contrato precisa fixar
1. Projeto = lote `modo:"edicao"` com `lote.json.origem:"destaq"`. `destaq.json` é a verdade; `plano.json` é compilado dele.
2. Etapa nova `editando`. O preparo (fala, placas, base) nunca escreve em `status.json`; usa `<lote>/destaq/preparo.json`.
3. Campo novo no item: `manter_tudo:true`. Só `tirar_pausas:false` não mantém tudo.
4. A limpeza decide por `origem`, não por etapa: hoje ela apaga, 3 dias depois do "Gerar", os originais que o app copiou.
5. Um preparo por vez, sempre (não só no PC leve), em pedaços e cancelável.
6. Narração: clipe de áudio entra no 1º lançamento; encaixe automático não.

```python
# destaq/projeto.py
def criar(arquivos: list[str], links: list[str], nome="", formato="vertical", canal="") -> str
def mandar(lote: str, corpo: dict) -> dict     # trava + ops + grava -> {rev, projeto, pedido, recusadas}
def compilar(lote: str, gravar=True) -> dict   # destaq.json -> plano.json (janela: gravar=False)
# destaq/preparo.py e destaq/janela.py (processos)
def preparar(lote: str) -> None                # etapa "destaq_preparar"
def cancelar(lote: str, qual: str) -> None     # "preparo" | "janela"
def renderizar_janela(lote: str, em: float, dur: float, geracao: int) -> Path   # etapa "destaq_janela"
```

## (a) "Manter tudo", editável antes da fala

**Não dá para reusar `analisar`.** `_preparar_videos` (pipeline.py L753-818) só grava `videos[]` depois de transcrever todos, `_analisar_edicao` (L1373) escolhe cenas e tipo de vídeo desconhecido dá `ValueError` (narracao.py L950).

**Criação**, `POST /api/destaq {arquivos, links, nome, formato, canal}` → `{id}`:
1. `pipeline.criar_lote(..., modo="edicao")` (L379) com dois ajustes: parâmetro `origem` e sufixo aleatório no id. Hoje, dois pedidos com o mesmo nome no mesmo segundo recebem o mesmo id e dividem o `plano.json` **[rodei]**.
2. Só ffprobe (`midia.info`, `hora_gravacao` L731): grava `videos[]` na ordem da gravação, `destaq.json`, `plano.json` e a etapa `editando`. Em `na_fila` sem processo vivo, `status_real` (L193) vira "erro" em 60 s; em `editando`, não **[rodei]**.
3. `iniciar_em_segundo_plano("destaq_preparar", lote)`.

```json
// lote.json
{"origem":"destaq","modo":"edicao","formato":"vertical","opcoes":{},"videos":[{"id":"V1","nome":"GH010580.MP4",
 "caminho":"D:\\...","duracao":1843.2,"vertical":false,"tamanho":4001234567,"mtime":1766266931,"gravado_em":"..."}]}
// plano.json (só o que é desta parte)
{"modo":"edicao","versao":2,"edicao":{"id":"E1","destaq_rev":41,"manter_tudo":true,"tirar_pausas":false,"aprovado":true,
 "_plano_versao":2,"ocultar":[],"capitulos_ajustes":{"ligado":false},"trechos":[{"id":"t1","video":"V1","inicio":0,"fim":1843.2,"capitulo":""}]}}
// destaq/preparo.json
{"geracao":3,"pid":4312,"pid_criado":1766349920.1,"videos":{"V1":{"arquivo":"ok","onda":"ok",
 "fala":{"estado":"fazendo","ate_s":620.0},"placas":{"estado":"na_fila","ate_s":0},
 "base":{"estado":"na_fila","prontas":0,"partes":31}},"V2":{"arquivo":"copiando","feito":0.42}}}
```

`videos[]`: id nunca renumerado nem reusado (hoje é `V{i+1}` pela ordem, L798); vídeo acrescentado depois ganha o próximo; `nome` é obrigatório, senão `ver_lote` quebra (servidor.py L676, **[rodei]**); `tamanho`, `mtime` e `gravado_em` reencontram o vídeo no celular.

**Preparo por vídeo, na ordem arquivo → onda → fala → placas → base:**
- *Arquivo:* baixar, `_copiar_de_cartao` (L834), `gopro.juntar_capitulos` (gopro.py L25). A cópia muda o mtime, que entra na chave da transcrição (transcrever.py L78): copiar antes de transcrever. Capítulos da GoPro já nascem como um vídeo só.
- *Fala aos poucos:* `transcrever.transcrever(caminho, cfg, progresso, parcial=None)`. O laço de `_transcrever_agora` (L647) já recebe segmentos definitivos e em ordem; o callback grava `destaq/fala_V1.parcial.json` a cada ~5 s. Em projeto, `cfg_do_lote` (L351) põe `_transcricao_nova=True` e `_lote_existente=False`. Sem isso, com `videos[]` já gravado, canal com gíria é ouvido sem ela, e gerar no meio da fala não espera: ouve de novo, sem gíria, e a legenda sai diferente da editada. Com os dois, espera e lê o mesmo cache **[rodei]**. No fim, gravar a `transcricao_chave` daquele vídeo, recalcular bipes (`editor_render.garantir_palavroes` L1306) e resolver os pedidos `esperando`.
- *Placas:* a chave do cache de `placas_do_trecho` (placas.py L801) inclui início, fim e cortes, então cada corte à mão procuraria tudo de novo. Procurar por vídeo, em janelas de ~60 s com folga, gravar `destaq/placas/V1.json`, e `areas_borrar` (editor_render.py L526) aceitar trilhas prontas. Base e vídeo final borram igual.
- Enquanto a base não chega, `GET /api/video` (servidor.py L1127) toca o original, com aviso de que a placa ainda aparece.

**`manter_tudo`** **[rodei]**: só com `tirar_pausas:false`, 14,0 s saíram com 9,7 s (preto e fim removidos), um pedido de 3,5 s com 4,0 s e um clipe repetido (4 + 4 s) com 4,0 s. São `_fim_com_respiro` (renderizar.py L172), a retirada de preto (L2461-2497) e `_sem_sobreposicao` (L888), que também desfaz a divisão na agulha. Guardas em `mapas/motor.md` (a).

**Projeto limpo:** `manter_tudo` desliga os automáticos dentro de `renderizar_corte` (`mapas/motor.md`), igual no final, na prévia e na janela. Sobram dois por fora **[rodei]**: com 3 ou mais vídeos de 10 s ou mais, a descrição ganha capítulos sozinha ("0:20 Sem fala"), daí o `capitulos_ajustes` acima; e com desafio por episódio, `serie_do_lote` (L1717) gasta um número no 1º render de cada projeto: pular. O selo pedido pela pessoa vira camada por `desafio.selo_do_lote` (desafio.py L477), que já existe e não grava nada. Não gravar `desfocar_placas`/`bipe_palavrao` em `opcoes` nem `placas_auto` no item: L340 e `placas_ligadas` (editor_render.py L367) fariam o projeto valer mais que a chave do canal.

## (b) Onde aparece

| Lugar | Lê | Mudança |
|---|---|---|
| `_resumo_lote` L551, `biblioteca` L1245, `atividade` L224 (servidor.py) | `lote.json` | devolver `origem` (tipos em `api/types.ts` L456, L889) |
| Meus lotes (Lotes.tsx L33), Hoje (Hoje.tsx L89, lista L406) | `/api/lotes` | esconder `origem==='destaq'` (a aba lista por `GET /api/destaq`); no Hoje, no máximo um "Continuar editando" |
| Publicar, celular, exportar | `/api/cortes`, `prontos` | nada: leem E1 com `arquivo` |
| Meus cortes | `/api/cortes` | o filtro (L1254) é por `modo` e põe projeto em pé em "Edição": opção "Destaq Cut" |
| Chip e avisos (Layout.tsx L251, contexto.tsx L74-98) | `trabalhos` | tipo novo `destaq` para o preparo |
| 16 links para `/lotes/:id` | – | `LotePagina` redireciona para `/destaq-cut/:id` |
| `_redes_item` L1198 | `modo` | projeto em pé cairia nas redes da edição longa: ramo novo → `_redes(cfg,"cortes")` |
| `postar_em` | criação | recalcular ao gerar; senão nasce "Atrasado" |

- `ETAPA_ROTULO` (lib/formato.ts L65) exige a chave `editando`. O preparo tem de estar em `trabalhos`: é o que mantém o app aberto (`trabalho_ativo` L2002) e segura a atualização (pc_api.py L159). O editor precisa do sinal da janela (Layout.tsx L329), senão o app fecha sozinho em 10 min.
- Recusam projeto com 409, porque reescrevem o plano: PUT `/plano` L790, `reanalisar` L1054, `refazer_pedido` (dia_a_dia_api.py L454), narração, versão curta e meus trechos.

## (c) Travas e concorrência

**Quem grava hoje.** `plano.json`: análise (L1204, L1408, sem trava), render (só resultados, L1981-2000), servidor, agenda, capítulos, curta, editor, narração, fila e resultados (com trava). `lote.json`: `gravar_lote` (L74), que do disco só preserva `nome, postar_em, modo_seguro, canal`. Quem grava com cópia velha na memória desfaz o que o preparo anotou: em projeto, preservar também `videos[]`, que só o preparo muda (ler, alterar e gravar na mesma trava).

**Fatos [rodei]:**
- `config.trava` (config.py L590) não é reentrante: aninhada, espera 15 s e segue sem trava. Já acontece em POST e DELETE `selo_serie` (servidor.py L846, L859): o DELETE levou 15,0 s. No pacote novo, trava só na função de fora; `minha == False` responde 503. Trava com mais de 30 s é tomada por outro (L614, lido): nada demorado dentro dela.
- `pipeline.ler` devolve "não existe" para JSON estragado. Um `destaq.json` truncado viraria projeto vazio e seria salvo por cima.
- `gravar_atomico` (config.py L563) não faz fsync (lido).

**Gravar `destaq.json`:** trava → `uid` já visto? → linha em `destaq/ops.jsonl` com fsync → arquivo por temporário, fsync e `os.replace`, guardando `.bak`. Ao abrir, reaplicar as linhas de `rev` maior, ignorando a última se cortada. Ilegível = erro com "Voltar à última versão", nunca vazio. Protótipo, 3 processos × 100 operações e 1 leitor: 300 de 300, nenhuma leitura estragada, p95 até 38 ms **[rodei]**.

```json
POST /api/destaq/{lote}/ops {"uid":"m-8f2c","rev_base":41,"origem":"mao","ops":[…]}
200 {"rev":44,"projeto":{…},"pedido":{…},"recusadas":[{"i":0,"motivo":"Esse pedaço foi apagado na outra janela."}]}
```
- `rev_base` velha não é recusa: aplica se o alvo ainda existe. Desfazer é outra operação; `rev` só sobe. O `uid` serve depois ao celular.
- Duas abas: `BroadcastChannel` mais `GET /api/destaq/{lote}/estado?rev=44`, que traz preparo, janela e render na mesma consulta.
- `compilar` escreve só campos de edição e preserva os de publicação (título, descrição, hashtags, horário, `postado_em`, resultados). Roda no Gerar e no começo de `renderizar()`, antes de L1715: assim a fila da noite pega a versão mais nova. A janela compila só na memória, senão trocaria o plano no meio de um render.

**Editar durante o render: permitido.** `renderizar` lê o plano uma vez e no fim grava só os campos da lista de L1985. Pôr `rev_gerada` nela e mostrar "O vídeo pronto é de antes das suas últimas 3 mudanças. Gerar de novo". Se já foi postado, perguntar se volta para o Publicar.

**Mídia sem uso não pode travar nada.** `servidor.renderizar` (L1013) e `fila.conferir_render` (fila.py L120) exigem todos os `videos[]`, e `renderizar` (L1725) transcreve todos. Em projeto, só os da linha do tempo. A assinatura da fila ganha `destaq_rev`.

## (d) Limpeza, lixeira e original sumido

**Com lotes falsos [rodei]:** lote "pronto" há 4 dias perde envios, `entrada/` (menos `do_cartao`) e prévias. `trabalho/` some em todo lote parado, inclusive `editando`. Um áudio enviado há 10 dias e citado só no `destaq.json` foi apagado. `originais_apagados` fica `true` mesmo quando só prévias saíram, e a tela diz que os originais sumiram.

1. `limpeza.executar` (limpeza.py L84): projeto nunca é `vencido`, a menos que a pessoa clique "Terminei: liberar espaço deste projeto".
2. `usados_ativos` (L85-89) soma tudo que o `destaq.json` cita; idem no "download em uso" (servidor.py L1608).
3. Base, placas, sons e janelas moram em `<lote>/destaq/`. Nunca em `trabalho/` (o render também apaga, L2004) nem em `dados/tmp` (some em 24 h).
4. `disco.copias_postados` (disco.py L83) pula projetos: `apagar_copias` leva até `do_cartao`, às vezes a única cópia do bruto.
5. "Liberar espaço" oferece só a base de projetos parados ("dá para refazer"), com o tamanho.
6. Não existe lixeira de lotes: DELETE (servidor.py L1082) apaga na hora. Criar `dados/lixeira_projetos/` por 30 dias, no modelo de memes.py L118, cancelando o preparo antes.

**Original sumiu:** conferir vídeo a vídeo se o arquivo existe. Mostrar nome, última pasta e [Procurar o arquivo]; seguir editando pela base; bloquear só "Gerar" e "Ver este momento", se o vídeo está em uso. `POST /api/destaq/{lote}/religar {video, caminho}` compara tamanho e duração; diferente → 409 dizendo a diferença. Mantendo `transcricao_chave`, a fala não é refeita (`em_cache`, transcrever.py L172).

## (e) Segundo plano

Hoje `iniciar_em_segundo_plano` (L412) devolve só o pid, não há cancelar, `leve.vez` (leve.py L140) só espera no PC leve e a prévia fica fora da vez (L2202).

- **Vez própria:** `leve.vez(..., arq=DADOS/"destaq.vez", sempre=True)`: um preparo no app inteiro; abrir outro projeto pausa o anterior no fim do pedaço. Prioridade sempre baixa (`IDLE`, leve.py L22, existe sem uso).
- **Só o preparo cede.** Render e janela começam na hora, como a prévia de hoje. Entre pedaços, o preparo espera se houver janela ou `fila._algum_ativo()` (fila.py L286). No PC leve, soltar e pegar a `vez` de novo não basta: sem pausa, o render esperou mais de 12 s, até o preparo parar; com 2,2 s de pausa, entrou em 2,0 s **[rodei]**.
- **A fala nunca cede no meio.** O render do mesmo projeto espera, sem limite, a trava dessa transcrição (`_pegar_trava`, transcrever.py L490). Com o preparo pausado ali, o render ficou preso 25 s e só andou quando ele voltou **[rodei]**: os dois se esperariam para sempre. No PC leve, pegar a `vez` antes de começar cada fala.
- **Base em pedaços de ~60 s**, só imagem, `.parcial` + `os.replace`; som do vídeo inteiro à parte (`som_V1.m4a`, com bipe), porque `loudnorm` por pedaço mudaria o volume a cada emenda (dedução). Mudou um bipe, refaz só o som; "Não é placa" refaz só os pedaços tocados. Parou no meio, continua do último. Conferir o espaço antes (`disco._livre_gb`, L36).
- **Cancelar:** `geracao += 1`, conferir `processo_vivo(pid, criado)` (L162) e encerrar filhos e pai. Matar só o pai deixa o FFmpeg rodando; `children(recursive=True)` do psutil resolve **[rodei]**.
- **Janela:** `POST /api/destaq/{lote}/janela {"em":83.4,"dur":10}` → `{geracao}`; pedido novo cancela o anterior. Fatia os trechos e chama `renderizar_corte(..., previa=True)` (renderizar.py L2103), numa pasta por geração. Nunca cair em `gerar_previa` (L1571): sai sem borrão e sem bipe.
- **`main` (L2178):** etapas novas fora do ramo que grava "erro" no lote (L2230); o erro vai para `preparo.json`. Pid morto: retomar ao abrir o projeto, não ao ligar o app.

## (f) Narração como faixa de áudio

**Dá, com clipe, corte de entrada e volume.** Nunca criar `narracao.json` no projeto: `narracao.ativa` (narracao.py L938) troca de renderizador e perde edições, textos e memes.

- **Simples:** é mais um item `midia` de `mapas/acervo.md` (a.1), na lista nova `Mistura.itens`; a de hoje (`extras`, efeitos.py L579) não corta a entrada. Só a âncora muda: posição na linha do tempo (`linha`, segundos do montado), porque item preso a um momento do vídeo some quando a cena sai (`_janela`, editor_render.py L198). Abaixar o som original vem depois do `loudnorm` (renderizar.py L2993), senão ele compensa: envelope no molde de `envelope_ducking` (efeitos.py L328). Somar a narração às `falas`, para a música abaixar.
- **Obrigatório junto:** transcrever a narração e bipar palavrão, que é proteção do canal (molde: narracao.py L1605-1647). Voz clonada: `voz_clone.marcar_lote` (L635), para o aviso de IA na descrição.
- **Médio:** legenda da narração no lugar da fala original; velocidade e replay, que esticam o som já misturado (`pos_processar`, editor_render.py L1182) e pedem mistura depois, como `musica_depois` (L1384).
- **Caro, fora do 1º lançamento:** casar cenas com a narração (`preparar_edicao`, narracao.py L1160) e esticar cena para caber.

```json
{"id":"a1","tipo":"midia","midia":"som","origem":"arquivo","papel":"narracao","ref":"destaq/sons/a1.m4a",
 "linha":12.4,"comeco":0.0,"dur":31.2,"volume_db":0,"abaixar_original_db":-14,"ligado":true}
```

## Testes e pendências
- **Já cobrem parte:** `test_pc_leve_fila.py`, `test_162_pc_noite.py`, `test_api_fila_noite.py`, `test_api_basico.py` (L150, L201), `test_fim_respiro.py`. Nenhum confere o que `limpeza.executar` apaga.
- **Criar:** id sem colisão; duração exata com `manter_tudo`, sem capítulos nem episódio gasto; limpeza por `origem`; dois processos em `mandar`; diário cortado no fim; cancelar sem FFmpeg órfão; gerar no meio da fala, com e sem gíria; 409 nas rotas do plano; mídia sem uso que sumiu não bloqueia.
- **Consertar já, fora do Destaq Cut:** os 15 s do selo da série e o `originais_apagados` falso.
- **Não conferi:** nada em Windows (`os.replace` com arquivo aberto, cancelamento, trava); tempo e tamanho da base; HEVC/HDR tocando na janela do app; os −14 dB da narração são palpite.

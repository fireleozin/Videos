# Efeitos prontos

Lista curada de transições, overlays, elementos e efeitos sonoros **grátis** e com licença que
permite usar em vídeo **monetizado** (YouTube, TikTok, Reels, Facebook).

## Os arquivos não ficam aqui

O `lista.json` só tem **links, etiquetas e dicas de uso**. Os arquivos são baixados no PC de quem usa o
app (no D:, junto com o resto do app) e **nunca vão para o GitHub**: o repositório é público e as
licenças da Mixkit, Pixabay, Pexels e Coverr proíbem redistribuir os arquivos soltos. É o mesmo esquema
da biblioteca de memes (`memes/lista.json`).

Todo item começa como `a_conferir`: a dona olha na tela (prévia + link da página) e aprova antes de usar.

## Licenças (resumo; o texto que vale é o do site)

| Fonte | Uso comercial | Crédito | Pode redistribuir o arquivo? | Cuidado |
|---|---|---|---|---|
| Mixkit | Sim, só itens **Free License** | Não | Não | Itens **Restricted License** são só uso pessoal: não servem para o canal |
| Freesound | Sim, só **CC0** (ou CC-BY com crédito) | CC0 não; CC-BY sim | CC0 sim, mas não fazemos | **Nunca CC-BY-NC** nem Sampling+ |
| Pixabay | Sim | Não | Não ("standalone") | Marcas e pessoas reconhecíveis |
| Pexels | Sim | Não | Não | Pessoas identificáveis, marcas |
| Coverr | Sim (Premium exige plano) | Não | Não | Não registrar no Content ID; marcas |

Detalhes, trechos e links de cada licença: campo `fontes` do `lista.json`.

Nenhuma licença impede um **Content ID indevido** (alguém pode ter registrado o mesmo som/clipe numa obra
dele). Se acontecer, contestar mostrando a página do item. Editar o som (cortar, mudar tom) reduz a chance.

## Segurança: o que o app confere ao baixar

Implementado na 1.5.0 (`cortes_app/efeitos_prontos.py` e `cortes_app/seguranca_midia.py`; tela **Efeitos prontos**). O arquivo baixado só entra na
biblioteca se passar em **tudo**; se falhar em qualquer ponto, é apagado na hora, sem abrir nem executar:

1. **Origem:** só `https` e só os hosts oficiais da lista (`seguranca.hosts_permitidos`), sem
   encurtador, espelho ou redirecionamento para outro site.
2. **Formato:** só `.mp4 .mov .webm .mp3 .wav .ogg .png`. Nunca zip, rar, exe, msi, scr, bat, js, html
   ou "instalador".
3. **Tipo declarado:** o `Content-Type` da resposta tem de ser `video/*`, `audio/*` ou `image/*`.
4. **Tipo real:** os primeiros bytes do arquivo (assinatura) têm de bater com a extensão.
5. **Abre no ffprobe** sem erro e com a trilha esperada (vídeo para transição/overlay/elemento, áudio
   para som).
6. **Nada grudado no fim:** o conteúdo de mídia tem de ir até o fim do arquivo (tolerância pequena para
   a etiqueta de texto do MP3) e o tamanho tem de bater (±10%) com o da lista.
7. **Hash:** se a lista já traz `conferencia.sha256` para aquela URL, o arquivo tem de ter o mesmo
   sha256. Se não traz, o app grava tamanho e sha256 no primeiro download aprovado e passa a exigir os
   mesmos nos downloads seguintes.

Mídia (vídeo, áudio, PNG) não executa sozinha; essas checagens garantem que o arquivo é mesmo mídia e
não um executável disfarçado.

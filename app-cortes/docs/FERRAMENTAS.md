# Ferramentas e arquitetura do Destaq (antes Estúdio de Cortes)

Tudo é gratuito e de código aberto. A única exceção é o Claude, que usa a assinatura da usuária ou, se ela
quiser, uma chave da API.

## Como as peças se encaixam
```
[Janela do app (Edge/Chrome em modo app)]  ←→  [Servidor local (FastAPI, 127.0.0.1:8765)]
        interface React (web/dist)                         │
                                                           ├─ dispara processos de fundo (cortes_app.pipeline)
                                                           │     baixar → juntar GoPro → transcrever → achar rostos
                                                           │     → escolher momentos (Claude ou Sem IA) → crítico
                                                           │     → prévias → (revisão humana) → renderizar → agenda
                                                           └─ guarda tudo em app/dados (lotes, cache, modelos)
```

## Motor (Python 3.12)
| Ferramenta | Para quê | Licença |
|---|---|---|
| **FFmpeg** (build BtbN) | Cortar, enquadrar, legendar, juntar e exportar os vídeos. Usa a placa AMD (h264_amf) quando há; senão, o processador | GPL |
| **faster-whisper** (modelo large-v3-turbo) | Transcrição em português com o tempo de cada palavra (base das legendas e da escolha dos momentos) | MIT |
| **OpenCV + YuNet** | Detectar rostos: enquadramento automático 9:16, "dois rostos" e desfoque de passageiros | Apache 2 / MIT |
| **NumPy** | Volume do áudio: cortar silêncios, achar risadas e picos | BSD |
| **Pillow** | Imagens: tela final, selo do canal, emojis, avatar | MIT-CMU |
| **yt-dlp** (+ deno) | Baixar vídeos por link (YouTube, TikTok, Instagram, Twitch, Kick) | Unlicense |
| **gdown** | Baixar arquivos e pastas do Google Drive | MIT |
| **anthropic** (SDK) | Falar com o Claude pela chave da API (opcional) | MIT |
| **Claude Code** | Usar a **assinatura** do Claude no próprio PC (modo padrão) | Termos da Anthropic |
| **FastAPI + Uvicorn** | Servidor local que liga a interface ao motor | MIT / BSD |
| **psutil** | Saber se um processo de fundo ainda está vivo; espaço em disco | BSD |
| **uv** | Instala o Python e as bibliotecas dentro da pasta do app (nada no C:) | MIT/Apache |

Fontes e imagens: **Inter** (fonte das legendas, OFL) e **Noto Color Emoji** (emojis dos memes, OFL).

## Interface (pasta `web/`)
| Ferramenta | Para quê |
|---|---|
| **React 18 + TypeScript** | As telas do app |
| **Vite** | Monta a interface (`npm run build` gera `web/dist`, que vai junto no app) |
| **Tailwind CSS** | Visual (fundo claro ou escuro e 4 cores; o guia das cores está no topo de `web/src/index.css`) |
| **React Router** | Navegação entre as páginas |
| **lucide-react** | Ícones |

Quem usa o app só precisa do que o instalador baixa. Node.js só é necessário para quem for desenvolver a interface.

## O Claude dentro do app
- **Escolha dos momentos:** o Claude lê a transcrição (texto) e devolve os cortes, com gancho, descrição, notas e
  horário. Os vídeos nunca saem do PC.
- **Crítico editorial:** um segundo Claude revisa as sugestões antes de você ver.
- **Crítico visual:** confere um mosaico de quadros do vídeo pronto.
- **Referências:** estuda canais modelo e escreve um guia de estilo.
- **Sem IA:** o mesmo fluxo, mas a escolha é feita por regras (áudio, fala, rostos), sem internet.

## Ferramentas de desenvolvimento (só para quem constrói o app)
- **Claude Code**, rodando na nuvem nesta conversa: escreve o código e testa com os vídeos reais.
- **Agentes críticos**: revisores independentes de funções/Windows, interface/design e qualidade visual. Toda
  função nova passa por eles antes de ser entregue.
- **Playwright/Chromium**: tira prints das telas para conferir a interface.
- **GitHub** (repositório `fireleozin/Videos`, ramo `claude/viral-shorts-cuts-y1hbv5`): guarda o código. O
  instalador baixa daqui.

## Pastas do app instalado (`D:\CortesApp`)
```
app\            o programa (código + interface pronta)
app\dados\      lotes, vídeos prontos, cache de transcrições, modelos, configurações (nunca é sobrescrito)
app\marca\      foto do canal e tela final própria
app\regras.md   regras do canal (editáveis no app)
ferramentas\    ffmpeg, claude (Claude Code), uv
python\, venv\  Python e bibliotecas
cache\, tmp\, perfil\, claude-config\   caches, temporários, perfil do navegador e login do Claude
```

## Arquivos do motor (`app/cortes_app/`)
- `pipeline.py`: etapas do lote.
- `servidor.py`: API e interface.
- `renderizar.py`: montagem do vídeo.
- `legendas.py`: legendas, gancho e .srt.
- `rostos.py`: rostos, enquadramento e desfoque.
- `pausas.py`: cortes secos e risadas.
- `selecionar.py`: Claude.
- `heuristica.py`: modo Sem IA.
- `critico.py`: checagens de qualidade.
- `referencias.py`: guias de estilo.
- `gopro.py`: junta os capítulos da GoPro.
- `transcrever.py`: Whisper.
- `limpeza.py`: limpeza automática.
- `instalador.py`: baixa as ferramentas.
- `config.py`, `midia.py`, `telafinal.py`.

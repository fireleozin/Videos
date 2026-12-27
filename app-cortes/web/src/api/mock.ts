// Dados de exemplo para desenvolver e fotografar a interface sem o motor Python.
// Ative com `npm run dev:mock` ou abrindo qualquer página com ?mock=1.
import type {
  Aparencia, Atividade, Config, Corte, CorteBiblioteca, Download, Edicao, EstiloPronto, Lote, LoteResumo,
  LinhaDoTempo, NovoLote, Plano, Plataforma, Pronto, Referencia, Sistema, Trabalho, VideoPasta,
  BibliotecaMemes, EdicaoMeme, FilaMemes, Meme, NovoMemeLink,
  CidadeClima, Clima, HoraClima, IconeClima, SeloSerie, Desafio, Canal, ListaCanais, TipoCanal, LoteCanal, IdentidadeCanal, RecursosCanal,
} from './types'
import { ErroApi } from './client'
import { PADRAO as PADRAO_DESAFIO, novoCiclo as novoCicloDesafio, paraUi as paraUiDesafio, textoDoSelo as textoDoSeloDesafio } from '../lib/desafio'
import { responderMockEditor } from './mockEditor'

const AGORA = Date.now() / 1000
const H = 3600
const T0 = Date.now()
const segundos = () => (Date.now() - T0) / 1000

function rng(seed: number) {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

// Miniaturas desenhadas (estrada à noite / interior do carro) para as telas terem imagem sem vídeo real.
const PALETAS = [
  ['#1b2550', '#e2744b', '#2b1f3a'], ['#0f2d3a', '#f2b544', '#152027'], ['#2a1b46', '#ff6f91', '#1d1530'],
  ['#13283d', '#7cc6fe', '#0d1a26'], ['#33251a', '#ffb347', '#1f1712'], ['#1a2e22', '#a6e36b', '#121d16'],
]
export function miniatura(seed: number, vertical = true): string {
  const [ceu, sol, chao] = PALETAS[seed % PALETAS.length]
  const w = vertical ? 360 : 640
  const h = vertical ? 640 : 360
  const r = rng(seed * 7 + 3)
  const hz = h * (vertical ? 0.42 : 0.5)
  const luzes = Array.from({ length: 6 }, () =>
    `<circle cx="${(r() * w).toFixed(0)}" cy="${(hz - 4 - r() * 30).toFixed(0)}" r="${(1 + r() * 2.5).toFixed(1)}" fill="${sol}" opacity=".8"/>`,
  ).join('')
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}"><defs><linearGradient id="c" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${ceu}"/><stop offset="1" stop-color="${sol}" stop-opacity=".55"/></linearGradient></defs><rect width="${w}" height="${hz}" fill="url(#c)"/><circle cx="${w * 0.66}" cy="${hz - 10}" r="${w * 0.08}" fill="${sol}" opacity=".7"/>${luzes}<rect y="${hz}" width="${w}" height="${h - hz}" fill="${chao}"/><path d="M${w * 0.46} ${hz} L${w * 0.54} ${hz} L${w * 0.95} ${h} L${w * 0.05} ${h} Z" fill="#00000055"/><path d="M${w / 2} ${hz + 8} L${w / 2} ${h}" stroke="#ffd34d" stroke-width="${w * 0.012}" stroke-dasharray="${h * 0.05} ${h * 0.04}" opacity=".85"/><path d="M0 ${h * 0.78} Q${w / 2} ${h * 0.68} ${w} ${h * 0.78} L${w} ${h} L0 ${h} Z" fill="#07080c" opacity=".92"/><circle cx="${w * 0.3}" cy="${h * 0.9}" r="${w * 0.13}" fill="none" stroke="#2a2c38" stroke-width="${w * 0.03}"/></svg>`
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

// ------------------------------------------------------------------ sistema e config
// ?cenario=nome-novo (1.7.0): app na 1.6.3 com a 1.7.0 (troca do nome para Destaq) para atualizar.
// Testa só a LÓGICA da 1.7.0 (avisoNomeNovo, novidades): na vida real quem está na 1.6.3 roda a interface da 1.6.3,
// que mostra as novidades do versao.json remoto e não conhece o aviso do nome novo.
const NOME_NOVO = new URLSearchParams(window.location.search).get('cenario') === 'nome-novo'
// ?cenario=novo-cliente (1.7.2): instalação nova NEUTRA — um canal "Meu canal" (Vlog), sem lotes, sem referências,
// sem hashtags/hotwords de ninguém (como um cliente que acabou de comprar o app).
const NOVO_CLIENTE = new URLSearchParams(window.location.search).get('cenario') === 'novo-cliente'
/** 1.7.2: ?cenario=sem-assinatura mostra uma versão nova que não passou na conferência da assinatura */
const SEM_ASSINATURA = new URLSearchParams(window.location.search).get('cenario') === 'sem-assinatura'
/** 1.7.2: ?cenario=chave-ilegivel simula o Windows recusando o arquivo protegido das chaves */
const CHAVE_ILEGIVEL = new URLSearchParams(window.location.search).get('cenario') === 'chave-ilegivel'
/** ?versao=1.7.2: PC antigo (com o canal do Danilo) já atualizado para outra versão (testa as Novidades dela) */
const VERSAO_URL = new URLSearchParams(window.location.search).get('versao')
const sistema: Sistema = {
  versao: VERSAO_URL && /^\d+\.\d+\.\d+$/.test(VERSAO_URL) ? VERSAO_URL : NOME_NOVO ? '1.6.3' : NOVO_CLIENTE ? '1.7.2' : '1.7.1',
  versao_instalada: NOVO_CLIENTE ? '1.7.2' : '',
  simulacao: false,
  credencial_ok: true,
  encoder: 'h264_amf',
  armazenamento: [
    { nome: 'D:', livre_gb: 612.0, total_gb: 931.5 },
    { nome: 'C:', livre_gb: 86.4, total_gb: 465.6 },
  ],
  ocupado_gb_dados: 38.7,
  claude: { modo: NOVO_CLIENTE ? 'offline' : 'assinatura', claude_code_instalado: true, claude_code_logado: true, tem_chave: false },
  disco_app: 'D:',
  pasta_dados: 'D:\\CortesApp\\dados',
  limpeza_voz: true,
}

// ?tema=painel|grafite (exemplo): começa com outro tema da interface.
let temaInicial: string | null = null
try { temaInicial = new URLSearchParams(window.location.search).get('tema') } catch { /* sem janela */ }
// ?fundo=claro|escuro|windows (exemplo): começa com outro fundo; sem ele, fica o último escolhido neste navegador.
// Quem lê o endereço e a lembrança é o <script> do index.html; aqui é só repetir o que ele escreveu na página.
let fundoInicial: string | undefined
try { fundoInicial = document.documentElement.dataset.fundoEscolhido } catch { /* sem janela */ }

// ?claude=sem (Claude Code não instalado) ou ?claude=sem_login, para ver os avisos da tela.
try {
  const c = new URLSearchParams(window.location.search).get('claude')
  if (c === 'sem') sistema.claude = { ...sistema.claude, claude_code_instalado: false, claude_code_logado: false }
  if (c === 'sem_login') sistema.claude = { ...sistema.claude, claude_code_logado: false }
} catch { /* sem janela */ }

let config: Config = {
  tem_chave: false,
  chave_final: '',
  chave_erro: CHAVE_ILEGIVEL ? 'Não consegui abrir as chaves guardadas neste PC (o Windows recusou: o usuário do Windows mudou, o perfil foi recriado ou o arquivo estragou). Cole a chave de novo; o resto do app continua igual.' : null,
  chaves_protegidas: true,
  acesso_claude: CHAVE_ILEGIVEL ? 'api' : NOVO_CLIENTE ? 'offline' : 'assinatura',   // 1.7.2: instalação nova começa Sem IA
  modelo_claude: 'claude-opus-5-5',
  esforco: 'medium',
  whisper_modelo: 'large-v3-turbo',
  whisper_threads: 0,
  cortes_por_lote: 5,
  cortes_longos: 2,
  duracao_longa_min: 66,
  horarios: ['09:00', '12:00', '15:00', '18:00', '21:00'],
  redes_cortes: ['tiktok', 'reels', 'shorts', 'facebook'],
  redes_edicao: ['youtube'],
  nome_canal: '',
  arroba: '',
  marca_dagua: '',
  hashtags: '#motoristadeaplicativo #uber #99pop #humor #fyp',
  cor_destaque: '#FFE14D',
  usar_tela_final: false,
  desfocar_padrao: false,
  tirar_pausas: true,
  pausa_max_cortes: 0.6,
  pausa_max_edicao: 0.9,
  duracao_edicao_min: 8,
  duracao_edicao_max: 15,
  limpar_audio: true,
  legendas_edicao: true,
  critico_editorial: true,
  critico_visual: true,
  encoder: 'auto',
  fps_saida: 'auto',
  sfx_cortes: true,
  sfx_edicao: false,
  chicote_cortes: true,
  transicao_capitulos: true,
  jcut_edicao: true,
  musica_cortes: false,
  musica_edicao: false,
  musica_arquivo: '',
  musica_pasta: '',
  musica_lu_abaixo_voz: 18,
  cookies_navegador: '',
  cookies_arquivo: '',
  limpeza_ativa: true,
  limpeza_dias: 3,
  tema_interface: 'faixa',
  fundo_interface: 'escuro',
  limite_mensal_usd: 10,
  ocultar_dados_pessoais: true,
  hotwords: { danilo: 'Comfort, Black, X, dinâmico, 99, Uber' },
  temas: { danilo: 'motorista' },
  jeito_de_falar: { danilo: 'mesmo = memo' },
  cold_open: true,
}
if (NOVO_CLIENTE) config = { ...config, hashtags: '', hotwords: {}, temas: {}, jeito_de_falar: {}, cortes_longos: 0, tema_interface: 'brasa' }
if (temaInicial === 'painel' || temaInicial === 'grafite' || temaInicial === 'faixa' || temaInicial === 'brasa') config.tema_interface = temaInicial
if (fundoInicial === 'claro' || fundoInicial === 'escuro' || fundoInicial === 'windows') config.fundo_interface = fundoInicial
// ?clima=sem (nenhuma cidade escolhida), ?clima=erro (sem internet e sem cache) ou ?clima=velho (sem internet, cache antigo)
let modoClima: string | null = null
try { modoClima = new URLSearchParams(window.location.search).get('clima') } catch { /* sem janela */ }
// cidade de exemplo, só no modo de demonstração (o app de verdade não tem cidade padrão)
config.cidade_clima = modoClima === 'sem' ? null
  : { nome: 'Campinas', admin1: 'São Paulo', latitude: -22.9056, longitude: -47.0608, timezone: 'America/Sao_Paulo' }
let lixoGb = 21.4
let cartaoGb = 12.8

let regras = `# Regras do canal

- Cada lote tem 5 cortes; pelo menos 2 passam de 1 minuto (com a tela final, mínimo de 65 s).
- Nunca encher linguiça para chegar a 1 minuto: se a história não sustenta, não é corte longo.
- Começar no meio da ação. Os primeiros 2 segundos têm que prender.
- Evitar música alta tocando no carro e qualquer transmissão com direitos (futebol, novela, rádio).
- Nas novelinhas encenadas, não desfocar ninguém.
- Os cortes mais fortes e os longos vão para 18h e 21h.
`

// ------------------------------------------------------------------ aparência
const aparenciaPadrao: Aparencia = {
  estilo: 'padrao',
  titulo: {
    mostrar: true, fonte: 'Inter Black', cor: '#FFFFFF', tamanho_pct: 100, largura_max_pct: 86,
    fundo: { mostrar: true, cor: '#E5243B', opacidade_pct: 100 }, espacamento_pct: 100, pos_x_pct: 50, pos_y_pct: 14,
  },
  legenda: {
    fonte: 'Inter Black', cor: '#FFFFFF', cor_destaque: '#FFE14D', tamanho_pct: 100, contorno: true,
    pos_y_pct: 68, max_palavras: 3, estilo: '', emoji: false,
  },
  identidade: { mostrar: true, nome: 'SEU CANAL', arroba: '@seucanal', avatar_url: null },
  marca_dagua: { mostrar: false, texto: 'SEU CANAL' },
  barra_progresso: { mostrar: false, posicao: 'baixo', cor: '#F5C518', so_longos: true },
  memes: { emojis: true, zoom: true, popup_dinheiro: true, zoom_enfase: true, emoji_animado: true, comentarios: true, cor_por_voz: false,
    auto: false, comentarios_auto: false, abertura_forte: false },
}
aparenciaPadrao.titulo.estilo = 'palavra_destaque'
aparenciaPadrao.titulo.rotulo_noticia = 'URGENTE'
let aparencia: Aparencia = structuredClone(aparenciaPadrao)
if (NOVO_CLIENTE) { aparencia.titulo.estilo = ''; aparencia.legenda.estilo = '' }   // 1.7.2: instalação nova segue o padrão do canal
// ?popup=card (exemplo): outro estilo do pop-up de dinheiro (o "card" é o mais alto e o que mais encostava no gancho)
try { const pp = new URLSearchParams(window.location.search).get('popup'); if (pp) aparencia.memes.estilo_popup = pp } catch { /* sem janela */ }

function estilo(id: string, nome: string, cores: [string, string], mudar: (a: Aparencia) => void): EstiloPronto {
  const a = structuredClone(aparenciaPadrao)
  a.estilo = id
  mudar(a)
  return { id, nome, cores, aparencia: a }
}
const estilos: EstiloPronto[] = [
  estilo('padrao', 'Padrão', ['#E5243B', '#FFE14D'], () => {}),
  estilo('neon', 'Neon', ['#00E5FF', '#FF3DF2'], (a) => {
    a.titulo.fundo = { mostrar: true, cor: '#0A0A1F', opacidade_pct: 80 }
    a.titulo.cor = '#00E5FF'
    a.legenda.cor_destaque = '#FF3DF2'
  }),
  estilo('minimal', 'Minimal', ['#FFFFFF', '#111111'], (a) => {
    a.titulo.fundo = { mostrar: true, cor: '#FFFFFF', opacidade_pct: 100 }
    a.titulo.cor = '#111111'
    a.titulo.fonte = 'Inter Bold'
    a.legenda.cor_destaque = '#FFFFFF'
    a.legenda.fonte = 'Inter Bold'
    a.memes = { emojis: false, zoom: false }
  }),
  // 1.7.3 (decisão de 21/12): o Podcast saiu do roxo (coral da marca); quem usava o roxo ficou com o "Podcast roxo"
  estilo('podcast', 'Podcast', ['#FF5A36', '#FFFFFF'], (a) => {
    a.titulo.fundo = { mostrar: true, cor: '#FF5A36', opacidade_pct: 100 }
    a.titulo.cor = '#1A0A05'
    a.legenda.cor_destaque = '#FFB547'
    a.legenda.max_palavras = 4
  }),
  // 1.7.3: as mesmas cores do motor (config._ESTILO_DADOS["gamer"]): verde neon com letra quase preta
  estilo('gamer', 'Gamer', ['#39FF14', '#0B0B0B'], (a) => {
    a.titulo.fundo = { mostrar: true, cor: '#39FF14', opacidade_pct: 100 }
    a.titulo.cor = '#0B0B0B'
    a.legenda.cor_destaque = '#39FF14'
  }),
  estilo('podcast_roxo', 'Podcast roxo', ['#7C5CFF', '#FFFFFF'], (a) => {
    a.titulo.fundo = { mostrar: true, cor: '#7C5CFF', opacidade_pct: 100 }
    a.titulo.cor = '#FFFFFF'
    a.legenda.cor_destaque = '#B9A8FF'
    a.legenda.max_palavras = 4
  }),
]

// ------------------------------------------------------------------ lotes
const tr = (video: string, inicio: number, fim: number, capitulo?: string) => ({ video, inicio, fim, capitulo })
const durDe = (ts: { inicio: number; fim: number }[]) => ts.reduce((s, t) => s + t.fim - t.inicio, 0)

function corte(p: Partial<Corte> & Pick<Corte, 'id' | 'titulo_gancho' | 'trechos' | 'forca'>): Corte {
  const dur = durDe(p.trechos)
  return {
    aprovado: true, ganchos_alternativos: [], descricao: '', motivo: '', nota_gancho: 70, nota_arco: 70,
    nota_emocao: 70, nota_autonomia: 70, longo: false, horario: '09:00', modo: 'auto', desfocar: false,
    tirar_pausas: true, formato: 'vertical', duracao: dur, duracao_estimada: +(dur * 0.92).toFixed(1),
    etiquetas: [], critica: null, previa_url: null, previa_estado: 'pronta', ...p,
  }
}

function cortesSexta(): Corte[] {
  return [
    corte({
      id: 'C1', forca: 92, longo: true, horario: '21:00', titulo_gancho: 'Ela jurou que eu era o ex dela 😳',
      ganchos_alternativos: ['A passageira me confundiu com o ex', 'Corrida com plot twist no final', 'Nunca fui tão acusado na vida'],
      descricao: 'A passageira entrou no carro certa de que eu era o ex-namorado dela. O final ninguém esperava 😂',
      motivo: 'História completa com começo, confusão e virada; risada forte dos dois no final.',
      nota_gancho: 94, nota_arco: 90, nota_emocao: 95, nota_autonomia: 88,
      trechos: [tr('V1', 72.4, 118.9), tr('V1', 124.2, 156.0)],
      etiquetas: ['Risadas · pico de áudio', 'Virada no final'],
      critica: { veredito: 'aprovar', nota: 91, problemas: [] }, emojis: [{ video: 'V1', tempo: 103.4, emoji: 'susto' }, { video: 'V1', tempo: 142.0, emoji: 'risada' }],
    }),
    corte({
      id: 'C2', forca: 84, longo: true, horario: '18:00', titulo_gancho: 'Pediu pra parar no drive-thru… às 3 da manhã',
      ganchos_alternativos: ['O passageiro mais faminto da madrugada', 'Drive-thru de madrugada deu ruim'],
      descricao: 'Corrida de madrugada, passageiro com fome e um drive-thru fechando. Deu tudo errado do jeito certo 🍔',
      motivo: 'Diálogo rápido, bom ritmo; a atendente do drive-thru entra na conversa.',
      nota_gancho: 82, nota_arco: 86, nota_emocao: 80, nota_autonomia: 85,
      trechos: [tr('V1', 402.0, 471.5)],
      etiquetas: ['Densidade de fala', 'Risadas · pico de áudio'],
      critica: { veredito: 'aprovar', nota: 84, problemas: [] },
    }),
    corte({
      id: 'C3', forca: 77, horario: '15:00', titulo_gancho: 'A corrida mais curta da minha vida: 200 metros',
      ganchos_alternativos: ['Chamou o Uber pra atravessar a rua', 'R$ 7,90 por 200 metros'],
      descricao: 'Ele chamou corrida pra atravessar a avenida. E ainda pediu pra eu esperar 🤡',
      motivo: 'Situação absurda que se entende em 3 segundos.',
      nota_gancho: 88, nota_arco: 66, nota_emocao: 72, nota_autonomia: 90,
      trechos: [tr('V1', 905.3, 939.8)],
      etiquetas: ['Palavras-chave · ênfase'],
      critica: { veredito: 'ajustar', nota: 74, problemas: ['O começo demora 3 s para engrenar; o crítico adiantou o início.'] },
    }),
    corte({
      id: 'C4', forca: 63, horario: '12:00', titulo_gancho: 'Quando o GPS manda você entrar no rio',
      ganchos_alternativos: ['Confia no GPS, disseram', 'O GPS quer me ver nadando'],
      descricao: 'O aplicativo jurou que tinha uma ponte ali. Não tinha 🌊',
      motivo: 'Boa reação, mas depende de ver a tela do celular por alguns segundos.',
      nota_gancho: 70, nota_arco: 58, nota_emocao: 64, nota_autonomia: 60,
      trechos: [tr('V2', 210.0, 251.2)], modo: 'cinema',
      etiquetas: ['Pico de áudio'],
      critica: { veredito: 'aprovar', nota: 66, problemas: [] },
    }),
    corte({
      id: 'C5', forca: 48, longo: true, horario: '09:00', aprovado: false,
      titulo_gancho: 'A avaliação 5 estrelas mais suada do mês',
      ganchos_alternativos: ['Fiz de tudo por essas 5 estrelas'],
      descricao: 'Ar no máximo, bala, água e playlist personalizada. Valeu a pena? ⭐',
      motivo: 'Tem bons momentos, mas a história se arrasta no meio.',
      nota_gancho: 52, nota_arco: 44, nota_emocao: 50, nota_autonomia: 46,
      trechos: [tr('V2', 540.0, 576.0), tr('V2', 590.0, 618.0)], duracao_estimada: 57.2, alerta_longo: true,
      etiquetas: ['Densidade de fala'], previa_estado: null,
      critica: { veredito: 'rejeitar', nota: 41, problemas: ['Depende da corrida anterior para fazer sentido.', 'Fica abaixo de 1 min depois de tirar as pausas.'] },
    }),
  ]
}

/** 1.4.0: o que o app fez sozinho em cada corte (poda, bipe, palavra escondida, abertura forte, selos). */
function comCamposNovos(cs: Corte[]): Corte[] {
  const c1 = cs.find((c) => c.id === 'C1')
  if (c1) {
    c1.trechos_antes_da_poda = [tr('V1', 72.4, 118.9), tr('V1', 124.2, 156.0)]
    c1.trechos = [tr('V1', 72.4, 88.2), tr('V1', 91.6, 118.9), tr('V1', 124.2, 140.1), tr('V1', 142.0, 156.0)]
    c1.podas = [
      { video: 'V1', inicio: 88.2, fim: 91.6, motivo: 'retake', texto: 'ela entrou e falou… não, pera, ela entrou no carro e falou' },
      { video: 'V1', inicio: 140.1, fim: 142.0, motivo: 'gagueira', texto: 'e-e-ela' },
    ]
    c1.ocultar = [
      { video: 'V1', inicio: 79.1, fim: 80.9, motivo: 'endereço', acao: 'bipar', texto: 'Rua Doutor Arnaldo, 1200' },
      { video: 'V1', inicio: 101.3, fim: 101.8, motivo: 'baixa_confianca', acao: 'mascarar', texto: 'Comfortt', prob: 0.18 },
      { video: 'V1', inicio: 131.0, fim: 132.4, motivo: 'gps', acao: 'sem_legenda', texto: 'em duzentos metros vire à direita' },
      { video: 'V1', inicio: 110.2, fim: 110.7, motivo: 'palavra_duvidosa', acao: 'sem_legenda', texto: 'Taboão' },
    ]
    c1.abrir_com = { video: 'V1', inicio: 145.2, fim: 147.6, texto: 'Moço, você é o Rodrigo?', t_no_corte: 58.3, motivo: 'Frase mais forte do corte aparece depois dos 5 s' }
    c1.abrir_com_ligado = false
    c1.memes_auto = true
    c1.efeitos_usados = { meme: [44.1, 'Fahh', 'som', 1.2], comentario_auto: null }
    c1.ajustes_inicio = ['puxado para a frase-gancho', 'começa com rosto na câmera']
    c1.sugerido_por = 'claude'
    c1.fala_chave = 'Moço, você é o Rodrigo?'
    c1.fala_chave_ok = true
    c1.duracao = durDe(c1.trechos)
    c1.duracao_estimada = +(c1.duracao * 0.92).toFixed(1)
  }
  const c2 = cs.find((c) => c.id === 'C2')
  if (c2) {
    c2.arco_do_dia = true
    c2.trechos = [tr('V1', 402.0, 431.5), tr('V2', 12.0, 30.0), tr('V4', 380.0, 402.0)]
    c2.duracao = durDe(c2.trechos)
    c2.duracao_estimada = +(c2.duracao * 0.92).toFixed(1)
    c2.selos = [
      { t: 0, trecho: 0, video: 'V1', inicio: 402.0, texto: '06:17 · META', papel: 'setup' },
      { t: 29.5, trecho: 1, video: 'V2', inicio: 12.0, texto: '13:40 · ALMOÇO', papel: 'meio' },
      { t: 47.5, trecho: 2, video: 'V4', inicio: 380.0, texto: '20:44 · RESULTADO R$ 1.008', papel: 'payoff' },
    ]
    c2.selos_ligado = false
    c2.aviso_selos = 'A hora da câmera não bateu com a hora que o Danilo fala no vídeo (diferença de 3 h). Confira antes de ligar.'
    c2.comentarios_auto = true
    c2.ocultar = [{ video: 'V1', inicio: 415.0, fim: 415.9, motivo: 'nome', acao: 'bipar', texto: 'Juliana' }]
  }
  if (c1) { c1.fala_chave_ok = 'aproximada'; c1.avisos = ['A fala-chave do Claude não é literal (confira o trecho).'] }
  const c4 = cs.find((c) => c.id === 'C4')
  if (c4) {
    c4.parte = { n: 1, de: 2, grupo: 'gps' }
    c4.desfocar = true
    c4.relatorio_render = { aviso_previa: 'A prévia sai sem o desfoque; o vídeo final sai com desfoque', avisos: ['A prévia sai sem o desfoque; o vídeo final sai com desfoque'] }
    c4.avisos = ['Começa sem ninguém na câmera (só o painel/estrada nos primeiros segundos).']
  }
  const c3 = cs.find((c) => c.id === 'C3')
  if (c3) {
    c3.podas = [{ video: 'V1', inicio: 918.0, fim: 919.6, motivo: 'retake', texto: 'foi duzentos… foi duzentos metros' }]
    c3.trechos_antes_da_poda = [tr('V1', 905.3, 939.8)]
    c3.trechos = [tr('V1', 905.3, 918.0), tr('V1', 919.6, 939.8)]
  }
  return cs
}

/** 1.4.0: "Outras ideias" (fora do lote) com nota e motivo. */
function sugestoesSexta(): Corte[] {
  const ideias: [string, number, string, string, number, number, boolean][] = [
    ['Quanto eu fiz de Uber hoje: o fechamento', 74, 'Fechamento do dia com valor; bom para a série da meta.', 'V4', 300, 372, true],
    ['O passageiro que dormiu no banco de trás', 69, 'Situação engraçada que se entende sem contexto.', 'V2', 640, 676, false],
    ['Dinâmico de 2,1x na chuva', 66, 'Fala do valor da corrida com reação forte.', 'V2', 720, 752, false],
    ['A corrida que pagou o almoço', 64, 'Pilar da meta: valor e disciplina.', 'V3', 90, 125, false],
    ['Ele pediu pra eu esperar 20 minutos', 61, 'Começa forte, mas o fim é fraco.', 'V1', 1200, 1236, false],
    ['O GPS mandou entrar na contramão', 58, 'Boa reação, mas depende da tela do celular.', 'V1', 1500, 1530, false],
    ['Passageira gringa tentando falar português', 57, 'Diálogo divertido; áudio um pouco baixo.', 'V4', 30, 96, true],
    ['Abasteci e o carro ainda deu ruim', 52, 'Perrengue com começo lento.', 'V2', 820, 860, false],
    ['Quanto meu passageiro ganha por mês', 71, 'Precisa de autorização: fala da vida privada de outra pessoa (salário, aposentadoria, aluguel...). Conversa forte sobre dinheiro e rotina.', 'V3', 20, 70, false],
  ]
  return ideias.map(([g, f, m, v, a, b, longo], i) => corte({
    id: `S${i + 1}`, forca: f, titulo_gancho: g, motivo: m, trechos: [tr(v, a, b)], longo, aprovado: false, reserva: false, sugestao: true,
    horario: '', previa_estado: null, etiquetas: ['Densidade de fala'], sugerido_por: 'heuristica',
    ...(g.startsWith('Quanto meu passageiro') ? { exige_consentimento: true } : {}),
    ...(g.startsWith('O passageiro que dormiu') ? { parte: { n: 2, de: 2, grupo: 'gps' } } : {}),
    ...(g.startsWith('Dinâmico de 2,1x') ? { marcado_pelo_criador: { tempo: 731, hora: '14h32', tipo: 'hilight' as const } } : {}),
  }))
}

/** Sexta: os 5 cortes + 2 reservas (sugestões extras, fora dos horários). */
function cortesSextaComReservas(): Corte[] {
  const base = comCamposNovos(cortesSexta())
  const c5 = base.find((c) => c.id === 'C5')
  if (c5) c5.horario = ''
  return [
    ...base,
    corte({
      id: 'C6', forca: 71, longo: true, horario: '', aprovado: false, reserva: true,
      titulo_gancho: 'O passageiro que pagou em moedas de 1 real',
      ganchos_alternativos: ['Ele trouxe um saco de moedas'],
      descricao: 'Corrida de R$ 23 paga inteirinha em moedas. Contei uma por uma 🪙',
      motivo: 'Situação engraçada com boa reação; passa de 1 minuto sem enrolar.',
      nota_gancho: 78, nota_arco: 70, nota_emocao: 74, nota_autonomia: 80,
      trechos: [tr('V3', 10.0, 84.0)], etiquetas: ['Risadas · pico de áudio'],
      critica: { veredito: 'aprovar', nota: 72, problemas: [] },
    }),
    corte({
      id: 'C7', forca: 58, horario: '', aprovado: false, reserva: true,
      titulo_gancho: 'Quando o passageiro pede pra trocar a música',
      descricao: 'Toda corrida tem um DJ 🎧',
      motivo: 'Curto e direto, mas a piada depende do final.',
      nota_gancho: 64, nota_arco: 55, nota_emocao: 60, nota_autonomia: 58,
      trechos: [tr('V4', 120.0, 151.0)], etiquetas: ['Densidade de fala'],
      critica: { veredito: 'aprovar', nota: 60, problemas: [] },
    }),
  ]
}

function edicaoVlog(): Edicao {
  const caps: [string, [number, number][]][] = [
    ['Abertura', [[12, 41]]],
    ['Primeira corrida: aeroporto', [[95, 182], [190, 260], [301, 355]]],
    ['Hora do almoço no carro', [[610, 668], [690, 742]]],
    ['O passageiro filósofo', [[1020, 1111], [1125, 1209], [1230, 1302]]],
    ['Chuva e trânsito', [[1540, 1601], [1622, 1700]]],
    ['Fechamento do dia', [[2101, 2160]]],
  ]
  const trechos = caps.flatMap(([c, ts]) => ts.map(([a, b]) => tr('V1', a, b, c)))
  const d = durDe(trechos)
  return {
    id: 'E1',
    titulos: [
      'UM DIA INTEIRO COMO MOTORISTA DE APLICATIVO (deu tudo errado)',
      'Quanto ganhei em 12 horas rodando de Uber',
      'O passageiro que mudou meu dia',
    ],
    titulo: 'UM DIA INTEIRO COMO MOTORISTA DE APLICATIVO (deu tudo errado)',
    descricao: 'Acompanhe um dia completo rodando de aplicativo: aeroporto, almoço no carro, um passageiro filósofo e muita chuva no fim da tarde.\n\nDeixe nos comentários a corrida mais estranha que você já fez!',
    formato: 'horizontal', legendas: true, tirar_pausas: true, desfocar: false, modo: 'auto', trechos,
    duracao: d, duracao_estimada: +(d * 0.88).toFixed(1), previa_url: null, previa_estado: 'pronta',
    momento_thumbnail: { video: 'V1', inicio: 1060, fim: 1064 },
  }
}

interface LoteMock extends Lote {
  _renderComeco?: number
  _inicio?: number
  _renderAte?: number
  _fimAnalise?: number
}

const videosSexta = [
  { id: 'V1', nome: 'GH010142.MP4', duracao: 1843.2, vertical: false, url: '', miniatura_url: miniatura(1, false) },
  { id: 'V2', nome: 'GH010147.MP4', duracao: 922.6, vertical: false, url: '', miniatura_url: miniatura(4, false), gravado_em: '2026-12-13T14:20:15', hilights: [731, 402] },
  { id: 'V3', nome: 'GH010148.MP4', duracao: 131.0, vertical: false, url: '', miniatura_url: miniatura(6, false) },
  { id: 'V4', nome: 'GH010149.MP4', duracao: 412.5, vertical: false, url: '', miniatura_url: miniatura(8, false) },
]
const REDES_C = () => config.redes_cortes
const semPostar = (redes: string[]) => Object.fromEntries(redes.map((r) => [r, false]))

function prontoDe(c: Corte, seed: number, extra: Partial<Pronto> = {}): Pronto {
  const hashtags = config.hashtags
  return {
    item_id: c.id, arquivo: `${c.horario.replace(':', 'h')}_${c.id}.mp4`, url: '', duracao: c.duracao_estimada + 3.5,
    titulo: c.titulo_gancho, horario: c.horario, descricao: c.descricao, hashtags,
    legenda_completa: `${c.titulo_gancho}\n\n${c.descricao}\n\n${hashtags}`,
    qualidade: { tecnico: [], visual: { nota: 80 + (seed % 15), aprovado: true, problemas: [] } }, postado: false,
    postado_em: semPostar(REDES_C()), miniatura_url: miniatura(seed), ...extra,
  }
}

function cortesNovelinha(): Corte[] {
  const base = cortesSexta()
  const t = [
    ['Passageira esqueceu o bebê… reborn 👶', '21:00', 'C1'],
    ['Ele entrou no carro errado e não quis sair', '18:00', 'C2'],
    ['Pagou a corrida com um bilhete de rifa', '15:00', 'C3'],
    ['A mãe dela ligou no meio da corrida', '12:00', 'C4'],
    ['Quando o passageiro é mais motorista que você', '09:00', 'C5'],
  ]
  return base.map((c, i) => ({ ...c, titulo_gancho: t[i][0], horario: t[i][1], aprovado: true, critica: { veredito: 'aprovar', nota: 85 - i * 4, problemas: [] } }))
}

const lotes: LoteMock[] = [
  {
    id: '2026-12-13_101500_corridas_sexta', nome: 'Corridas de sexta à noite', criado: AGORA - 2 * H, modo: 'cortes',
    formato: 'vertical', etapa: 'revisao', progresso: 1, mensagem: '5 sugestões prontas para revisar', erro: null,
    log_final: null, videos: videosSexta, plano: { modo: 'cortes', versao: 2, cortes: cortesSextaComReservas(), sugestoes: sugestoesSexta(),
      horas_camera: { confiavel: false, ajuste_min: 0, n_horas_faladas: 1, aviso: 'A hora da câmera não foi confirmada por 2 horas ditas na fala: os selos de horário ficaram desligados.' } }, prontos: [],
    opcoes: { quantidade: 5, qualidade: '1080p', duracao_alvo_s: 45, avaliador: 'claude', whisper: 'large-v3-turbo' },
    copiado_do_cartao: 3, postar_em: diaLocal(AGORA), avaliador: 'claude', canal: 'danilo',
    serie_faturamento_pendente: { data: diaLocal(AGORA - 86400), canal: 'danilo', pergunta: `Quanto você fez em ${diaLocal(AGORA - 86400).slice(8, 10)}/${diaLocal(AGORA - 86400).slice(5, 7)}?` },
  },
  {
    id: '2026-12-13_143000_sabado_aeroporto', nome: 'Sábado no aeroporto', criado: AGORA - 0.3 * H, modo: 'cortes',
    formato: 'vertical', etapa: 'transcrevendo', progresso: 0.34, mensagem: 'Ouvindo o vídeo 1 de 1 (34%)',
    erro: null, log_final: null,
    videos: [{ id: 'V1', nome: 'GH010150.MP4', duracao: 2232, vertical: false, url: '', miniatura_url: miniatura(3, false) }],
    plano: null, prontos: [], _inicio: 0, opcoes: { quantidade: 5, qualidade: '1080p' }, etapa_desde: AGORA - 14 * 60,
  },
  {
    id: '2026-12-12_091000_novelinha_bebe', nome: 'Novelinha do bebê reborn', criado: AGORA - 27 * H, modo: 'cortes',
    formato: 'vertical', etapa: 'pronto', progresso: 1, mensagem: '5 vídeos prontos', erro: null, log_final: null,
    videos: [{ id: 'V1', nome: 'novelinha_take3.mp4', duracao: 1210, vertical: true, url: '', miniatura_url: miniatura(2) }],
    plano: { modo: 'cortes', versao: 2, cortes: cortesNovelinha().map((c, i) => ({ ...c,
      relatorio_render: { linha: i === 3 ? 'Feito no processador (a placa falhou: memória cheia) · 7 min' : `Feito com a placa de vídeo (AMD) · ${3 + (i % 3)} min`, encoder: 'h264_amf', placa: i !== 3 } })) },
    prontos: [],
    opcoes: { quantidade: 5, qualidade: '1080p' }, originais_apagados: true,
    postar_em: diaLocal(AGORA),   // gerado ontem para postar hoje (tela Hoje)
  },
  {
    id: '2026-12-11_200000_vlog_semana', nome: 'Vlog: um dia inteiro rodando', criado: AGORA - 46 * H, modo: 'edicao',
    formato: 'horizontal', etapa: 'revisao', progresso: 1, mensagem: 'Roteiro pronto para revisar', erro: null,
    log_final: null,
    // 1.6.3: original em 4K (com ?pc=fraco aparece "Vídeo pesado para este PC" antes de gerar)
    videos: [{ id: 'V1', nome: 'dia_completo_celular.mp4', duracao: 2280, vertical: false, url: '', miniatura_url: miniatura(5, false), largura: 3840, altura: 2160 }],
    plano: { modo: 'edicao', edicao: edicaoVlog() }, prontos: [], opcoes: { qualidade: '1080p' },
  },
  {
    id: '2026-12-10_183000_domingo_chuva', nome: 'Domingo de chuva', criado: AGORA - 3.2 * H, modo: 'cortes',
    formato: 'vertical', etapa: 'renderizando', progresso: 0.64, mensagem: 'Vídeo 3 de 4: Montando o vídeo final',
    erro: null, log_final: null, videos: videosSexta, plano: { modo: 'cortes', cortes: cortesSexta() }, prontos: [],
    opcoes: { quantidade: 5, qualidade: '1080p' }, eta_s: 252, avaliador: 'heuristica', etapa_desde: AGORA - 9 * 60,
    aviso: 'O limite de uso do Claude na sua assinatura acabou por agora. Este lote foi analisado no modo sem IA (sem revisor). Você pode analisar de novo mais tarde.',
  },
  {
    id: '2026-12-09_120000_link_drive', nome: 'Pasta do Drive (terça)', criado: AGORA - 4 * 24 * H, modo: 'cortes',
    formato: 'vertical', etapa: 'erro', progresso: 0.1, mensagem: 'Não consegui baixar os vídeos', erro:
      'A pasta do Google Drive está privada. Abra o compartilhamento da pasta e escolha "Qualquer pessoa com o link".',
    log_final: 'gdown: Access denied\nCannot retrieve the public link of the file.', videos: [], plano: null, prontos: [], canal: 'alanzoka',
  },
]
// Novelinha: prontos a partir dos cortes
{
  const nov = lotes[2]
  const cs = (nov.plano as { cortes: Corte[] }).cortes
  nov.prontos = cs.map((c, i) =>
    prontoDe(c, i + 2, i === 1
      ? { postado: true }
      : i === 3
        ? { qualidade: { tecnico: ['Silêncio longo em 00:41 (2,3 s)'], visual: { nota: 68, aprovado: true, problemas: ['Rosto cortado na borda entre 00:12 e 00:15'] } } }
        : i === 0 ? { postado: true } : {}),
  )
}

// Domingo de chuva: 2 dos 4 cortes já prontos durante a renderização.
{
  const dom = lotes[4]
  const cs = (dom.plano as { cortes: Corte[] }).cortes.filter((c) => c.aprovado)
  dom.prontos = cs.slice(0, 2).map((c, i) => prontoDe(c, i + 6))
}
// Novelinha: postagem parcial por rede.
{
  const nov = lotes[2]
  nov.prontos.forEach((p) => {
    p.postado_em = Object.fromEntries(REDES_C().map((r) => [r, p.postado]))
  })
  // modo sem IA: descrição vazia para a dona escrever
  nov.avaliador = 'heuristica'
  const doze = nov.prontos.find((p) => p.horario === '12:00')
  if (doze) { doze.descricao = ''; doze.legenda_completa = `${doze.titulo}\n\n${doze.hashtags}` }
  const terceiro = nov.prontos.find((p) => p.horario === '15:00')
  if (terceiro) terceiro.postado_em = { ...semPostar(REDES_C()), tiktok: true, reels: true }
}

// v1.3.1: lote com poucos cortes fortes (revisão) e lote com cortes que não foram gerados (erro_render)
{
  const videosQuinta = videosSexta.map((v) => ({ ...v, caminho: `D:\\Videos\\Danilo\\gopro_quinta\\${v.nome}` }))
  const fracos = cortesSextaComReservas().map((c) => {
    if (c.id === 'C3') return { ...c, forca: 55, critica: { veredito: 'aprovar' as const, nota: 56, problemas: [] } }
    if (c.id === 'C4') return { ...c, forca: 52, critica: { veredito: 'ajustar' as const, nota: 54, problemas: ['A reação demora para chegar; o começo pode ser mais curto.'] } }
    if (c.id === 'C5') return { ...c, aprovado: true, horario: '09:00' }
    return c
  })
  const falhou = cortesSexta()
  const c3 = falhou.find((c) => c.id === 'C3')
  const c4 = falhou.find((c) => c.id === 'C4')
  if (c3) c3.erro_render = 'erro na montagem do vídeo (ffmpeg: Invalid data found when processing input; frame 412 de GH010142.MP4)'
  if (c4) c4.erro_render = 'trecho 1 do V2 começa depois do fim do vídeo'
  lotes.push(
    {
      id: '2026-12-12_210000_quinta_poucas', nome: 'Quinta: poucas corridas boas', criado: AGORA - 20 * H, modo: 'cortes',
      formato: 'vertical', etapa: 'revisao', progresso: 1, mensagem: '5 sugestões prontas para revisar', erro: null,
      log_final: null, videos: videosQuinta, plano: { modo: 'cortes', cortes: fracos }, prontos: [],
      opcoes: { quantidade: 5, qualidade: '1080p' }, avaliador: 'claude', canal: 'danilo', postar_em: diaLocal(AGORA),
    },
    {
      id: '2026-12-11_190000_quarta_falhou', nome: 'Quarta: 2 cortes não saíram', criado: AGORA - 44 * H, modo: 'cortes',
      formato: 'vertical', etapa: 'pronto', progresso: 1, mensagem: '2 vídeo(s) pronto(s) e 2 com erro', erro: null,
      log_final: null, videos: videosQuinta, plano: { modo: 'cortes', cortes: falhou },
      prontos: falhou.filter((c) => c.aprovado && !c.erro_render).map((c, i) => prontoDe(c, i + 9)),
      opcoes: { quantidade: 5, qualidade: '1080p' }, avaliador: 'claude', canal: 'danilo', postar_em: diaLocal(AGORA),
    },
  )
}

// ?cenario=travou (1.6.3): prévia que travou (revisão de cortes e da edição) e montagem que travou (o caso do Danilo:
// Edição completa parada em erro; lote de cortes pronto com um corte que ficou lento demais).
try {
  if (new URLSearchParams(window.location.search).get('cenario') === 'travou') {
    // frase do motor (renderizar.DICA_SEGURO) na ordem nova: o modo seguro primeiro (tentar igual tende a travar de novo)
    const dica = 'Use “Gerar no modo seguro” ou feche outros programas e tente de novo.'
    const rev = cortesSexta().map((c) => c.id === 'C2'
      ? { ...c, previa_travou: true, previa_falha: 'Tempo esgotado: ffmpeg.exe ficou 120 s sem avançar (ffmpeg.exe)' }
      : c.id === 'C4' ? { ...c, previa_falha: 'Falha ao executar ffmpeg: Error while filtering: Cannot allocate memory' } : c)
    const vlog = lotes.find((l) => l.id === '2026-12-11_200000_vlog_semana')
    if (vlog?.plano?.modo === 'edicao') {
      vlog.plano.edicao.previa_travou = true
      vlog.plano.edicao.previa_falha = 'A montagem do vídeo travou (parou de avançar) e foi interrompida.'
    }
    const ed = edicaoVlog()
    const msgEd = `A montagem do vídeo travou 2 vezes e foi interrompida para não perder mais tempo. ${dica}`
    ed.erro_render = msgEd
    ed.previa_travou = true
    const pronto = cortesSexta()
    const c3 = pronto.find((c) => c.id === 'C3')
    if (c3) c3.erro_render = `A montagem do vídeo travou: andava devagar demais e ia levar horas, então foi interrompida. ${dica}`
    // um corte que já saiu no modo seguro (sem memes e efeitos): oferece "Gerar de novo com tudo"
    const c2 = pronto.find((c) => c.id === 'C2')
    if (c2) c2.relatorio_render = { linha: 'Feito no modo seguro (processador, sem efeitos extras) · 9 min', seguro: true, placa: false, encoder: 'libx264' }
    // 1.6.3: "Tentar de novo" no corte das 21:00 travou, mas o vídeo de antes continua (erro_render_mantido)
    const c1 = pronto.find((c) => c.id === 'C1')
    if (c1) {
      c1.erro_render = `A montagem do vídeo travou (parou de avançar) e foi interrompida. ${dica}`
      c1.erro_render_mantido = true
      c1.erro_render_em = Date.now() / 1000 - 40 * 60
    }
    // Edição completa feita no modo seguro; "Gerar de novo com tudo" travou de novo: o motor deixa o lote "com erro",
    // mas o vídeo do modo seguro continua (a tela mostra o lote como pronto, com o aviso no cartão)
    const edMantida = { ...edicaoVlog(), erro_render: `A montagem do vídeo travou 2 vezes e foi interrompida para não perder mais tempo. ${dica}`,
      erro_render_mantido: true, erro_render_em: Date.now() / 1000 - 15 * 60,
      relatorio_render: { linha: 'Feito no modo seguro (processador, sem efeitos extras) · 31 min', seguro: true, placa: false, encoder: 'libx264' } }
    // Edição completa com "Os dois": a nova versão curta não saiu, mas a de antes continua em Prontos
    const edCurta = { ...edicaoVlog(), erro_curta: 'A montagem da versão curta travou e foi interrompida' }
    const prontoEd = (e: Edicao, extra: Partial<Pronto> = {}): Pronto => ({
      item_id: e.id, arquivo: 'edicao_completa.mp4', url: '', duracao: e.duracao_estimada, titulo: e.titulo,
      horario: '', descricao: e.descricao, hashtags: config.hashtags, legenda_completa: `${e.titulo}\n\n${e.descricao}`,
      postado: false, miniatura_url: miniatura(5, false), postado_em: semPostar(config.redes_edicao),
      qualidade: { tecnico: [], visual: { nota: 84, aprovado: true, problemas: [] } }, ...extra,
    })
    lotes.push(
      {
        id: '2026-12-20_020400_travou_edicao', nome: 'Sex 18/12 · Edição completa', criado: AGORA - 2 * H, modo: 'edicao',
        formato: 'horizontal', etapa: 'erro', progresso: 0.4, mensagem: 'Erro na etapa renderizar',
        erro: `Nenhum vídeo foi gerado. ${msgEd}`,
        log_final: '[02:04:09] Iniciando etapa renderizar\n[02:08:15] Vigia encerrou ffmpeg.exe: ffmpeg.exe ficou 120 s sem avançar\n[02:10:20] Vigia encerrou ffmpeg.exe: ffmpeg.exe ficou 120 s sem avançar',
        videos: [{ id: 'V1', nome: 'dia_completo_celular.mp4', duracao: 2280, vertical: false, url: '', miniatura_url: miniatura(5, false) }],
        plano: { modo: 'edicao', edicao: ed }, prontos: [], opcoes: { qualidade: '1080p' }, canal: 'danilo',
      },
      {
        id: '2026-12-20_011500_travou_cortes', nome: 'Sáb 19/12 · 4 cortes', criado: AGORA - 3 * H, modo: 'cortes',
        formato: 'vertical', etapa: 'pronto', progresso: 1, mensagem: '3 de 4 vídeos prontos. Faltou o corte das 15:00: a montagem travou.', erro: null,
        log_final: null, videos: videosSexta, plano: { modo: 'cortes', cortes: pronto },
        prontos: pronto.filter((c) => c.aprovado && (!c.erro_render || c.erro_render_mantido)).map((c, i) => prontoDe(c, i + 3)),
        opcoes: { quantidade: 5, qualidade: '1080p' }, avaliador: 'claude', canal: 'danilo', postar_em: diaLocal(AGORA),
      },
      {
        id: '2026-12-20_030000_mantido_edicao', nome: 'Qui 17/12 · Edição completa', criado: AGORA - 5 * H, modo: 'edicao',
        formato: 'horizontal', etapa: 'erro', progresso: 1, mensagem: 'Erro na etapa renderizar',
        erro: `O vídeo não foi gerado: ${edMantida.erro_render}`, log_final: null,
        videos: [{ id: 'V1', nome: 'dia_completo_celular.mp4', duracao: 2280, vertical: false, url: '', miniatura_url: miniatura(5, false) }],
        plano: { modo: 'edicao', edicao: edMantida }, prontos: [prontoEd(edMantida)], opcoes: { qualidade: '1080p' }, canal: 'danilo',
      },
      {
        id: '2026-12-20_033000_mantida_curta', nome: 'Qua 16/12 · Edição completa + curta', criado: AGORA - 6 * H, modo: 'edicao',
        formato: 'horizontal', etapa: 'pronto', progresso: 1, mensagem: 'A versão curta não saiu. O vídeo longo continua pronto.', erro: null, log_final: null,
        videos: [{ id: 'V1', nome: 'dia_completo_celular.mp4', duracao: 2280, vertical: false, url: '', miniatura_url: miniatura(5, false) }],
        plano: { modo: 'edicao', edicao: edCurta },
        prontos: [prontoEd(edCurta, { versao: 'longa' }), prontoEd(edCurta, { versao: 'curta', arquivo: 'edicao_completa_curta.mp4', duracao: 176, formato: 'vertical', miniatura_url: miniatura(6), postado_em: semPostar(REDES_C()) })],
        opcoes: { qualidade: '1080p' }, canal: 'danilo',
      },
      {
        id: '2026-12-20_010000_travou_revisao', nome: 'Sáb 19/12 · prévia travou', criado: AGORA - 1 * H, modo: 'cortes',
        formato: 'vertical', etapa: 'revisao', progresso: 1, mensagem: '5 sugestões prontas para revisar', erro: null,
        log_final: null, videos: videosSexta, plano: { modo: 'cortes', cortes: rev }, prontos: [],
        opcoes: { quantidade: 5, qualidade: '1080p' }, avaliador: 'claude', canal: 'danilo', postar_em: diaLocal(AGORA),
      },
    )
  }
} catch { /* sem janela */ }

// ?cenario=novato: app recém-instalado, sem nenhum lote (primeiros passos, novidades).
// ?cenario=curto: um lote de um vídeo curto (2:10) que rendeu só 1 corte, sem reservas nem outras sugestões.
try {
  const cenario = new URLSearchParams(window.location.search).get('cenario')
  if (cenario === 'novato' || cenario === 'novo-cliente') lotes.splice(0)
  if (cenario === 'curto') {
    lotes.push({
      id: '2026-12-20_121500_curto', nome: 'Dom 20/12 · Corte · 1 vídeo', criado: AGORA - 0.05 * H, modo: 'cortes',
      formato: 'vertical', etapa: 'revisao', progresso: 1, mensagem: '1 sugestão pronta para revisar', erro: null, log_final: null,
      videos: [{ id: 'V1', nome: 'teste_curto.mp4', duracao: 130.0, vertical: false, url: '', miniatura_url: miniatura(4, false), caminho: 'D:\\Videos\\teste_curto.mp4' }],
      plano: { modo: 'cortes', cortes: [corte({
        id: 'C1', forca: 95, longo: true, horario: '21:00', titulo_gancho: 'Quanto eu gasto de combustível por dia',
        trechos: [tr('V1', 35, 114)], critica: { veredito: 'aprovar', nota: 95, problemas: [] },
      })], sugestoes: [] },
      prontos: [], opcoes: { quantidade: 5, qualidade: '1080p' }, avaliador: 'heuristica', canal: 'danilo', postar_em: diaLocal(AGORA), n_links: 0,
    })
  }
} catch { /* sem janela */ }

const ANDAMENTO = ['na_fila', 'baixando', 'transcrevendo', 'escolhendo', 'criticando', 'previas', 'renderizando']

function atualizarSimulacao() {
  for (const l of lotes) {
    if (l._inicio !== undefined && l.etapa !== 'revisao' && l.etapa !== 'pronto') {
      const seq: [string, string][] = [
        ['baixando', 'Baixando os vídeos'], ['transcrevendo', 'Ouvindo o vídeo 1 de 1'],
        ['escolhendo', 'O Claude está escolhendo os melhores momentos'], ['criticando', 'O crítico está revisando as sugestões'],
        ['previas', 'Gerando prévias dos cortes'],
      ]
      const passo = 25
      const t = segundos() - l._inicio + 30
      const idx = Math.min(seq.length - 1, Math.floor(t / passo))
      const fim = l._fimAnalise
      if (fim !== undefined && segundos() > fim) {
        l.etapa = 'revisao'
        l.progresso = 1
        l.mensagem = '5 sugestões prontas para revisar'
        l.plano = { modo: 'cortes', cortes: cortesSexta() }
        l.videos = videosSexta
        continue
      }
      l.etapa = seq[idx][0] as Lote['etapa']
      l.progresso = Math.min(0.97, (idx + (t % passo) / passo) / seq.length)
      l.eta_s = Math.round((1 - l.progresso) * 540)
      const sub = Math.round(((t % passo) / passo) * 100)
      l.mensagem = `${seq[idx][1]} (${sub}%)\n[${new Date().toLocaleTimeString('pt-BR')}] ${seq[idx][1].toLowerCase()} (${sub}%)`
    }
    if (l._renderAte !== undefined && l.etapa === 'renderizando') {
      const falta = l._renderAte - segundos()
      if (falta <= 0) {
        l.etapa = 'pronto'
        l.progresso = 1
        l.mensagem = 'Vídeos prontos'
        l.eta_s = null
        // 1.6.3: o que saiu no modo seguro fica marcado no relatório (selo "Feito no modo seguro" e "Gerar de novo com tudo")
        const rel = { linha: l.modo_seguro ? 'Feito no modo seguro (processador, sem efeitos extras) · 6 min' : 'Feito com a placa de vídeo (AMD) · 3 min', seguro: !!l.modo_seguro }
        if (l.plano?.modo === 'cortes') l.plano.cortes.filter((c) => c.aprovado).forEach((c) => { c.relatorio_render = { ...c.relatorio_render, ...rel }; delete c.erro_render; delete c.erro_render_mantido; delete c.erro_render_em })
        else if (l.plano?.modo === 'edicao') { l.plano.edicao.relatorio_render = { ...l.plano.edicao.relatorio_render, ...rel }; delete l.plano.edicao.erro_render; delete l.plano.edicao.erro_render_mantido; delete l.plano.edicao.erro_render_em }
        if (l.plano?.modo === 'cortes') l.prontos = l.plano.cortes.filter((c) => c.aprovado).map((c, i) => prontoDe(c, i))
        else if (l.plano?.modo === 'edicao') {
          const e = l.plano.edicao
          l.prontos = [{
            item_id: e.id, arquivo: 'edicao_completa.mp4', url: '', duracao: e.duracao_estimada, titulo: e.titulo,
            horario: '', descricao: e.descricao, hashtags: config.hashtags,
            legenda_completa: `${e.titulo}\n\n${e.descricao}`, postado: false, miniatura_url: miniatura(5, false),
            postado_em: semPostar(config.redes_edicao),
            qualidade: { tecnico: [], visual: { nota: 86, aprovado: true, problemas: [] } },
          }]
        }
        delete l._renderAte
      } else {
        l.progresso = 1 - falta / 12
        l.eta_s = Math.round(falta * 20)
        const aprov = l.plano?.modo === 'cortes' ? l.plano.cortes.filter((c) => c.aprovado) : []
        const n = aprov.length || 1
        const atual = Math.min(n, 1 + Math.floor(l.progresso * n))
        const etapas = ['Cortando os trechos', 'Enquadrando os rostos', 'Colocando as legendas', 'Montando o vídeo final']
        l.mensagem = `${l.plano?.modo === 'cortes' ? `Vídeo ${atual} de ${n}` : 'Vídeo'}: ${etapas[Math.floor((l.progresso * n * 4) % 4)]}`
        l.prontos = aprov.slice(0, atual - 1).map((c, i) => prontoDe(c, i))
      }
    }
    if (l.plano?.modo === 'cortes') {
      for (const c of l.plano.cortes) {
        const fim = (c as Corte & { _previaAte?: number })._previaAte
        if (c.previa_estado === 'gerando' && fim !== undefined && segundos() > fim) c.previa_estado = 'pronta'
      }
    }
  }
}

function resumo(l: LoteMock): LoteResumo {
  const cs = l.plano?.modo === 'cortes' ? l.plano.cortes : []
  return {
    id: l.id, nome: l.nome, criado: l.criado, modo: l.modo, formato: l.formato, etapa: l.etapa, progresso: l.progresso,
    mensagem: l.mensagem.split('\n')[0], n_sugestoes: l.plano?.modo === 'edicao' ? 1 : cs.length,
    n_aprovados: l.plano?.modo === 'edicao' ? 1 : cs.filter((c) => c.aprovado).length, n_prontos: l.prontos.length,
    n_reservas: cs.filter((c) => c.reserva && !c.aprovado).length, canal: l.canal ?? 'danilo',
    miniatura_url: l.videos[0]?.miniatura_url ?? null, eta_s: l.eta_s ?? null, postar_em: l.postar_em ?? null, etapa_desde: l.etapa_desde ?? null,
  }
}

function publico(l: LoteMock): Lote {
  const { _inicio, _renderAte, _fimAnalise, _renderComeco, ...resto } = l
  void _inicio; void _renderAte; void _fimAnalise; void _renderComeco
  return structuredClone(resto)
}

function linhaDoTempo(loteId: string, video: string, nBarras: number): LinhaDoTempo {
  const l = lotes.find((x) => x.id === loteId)
  const v = l?.videos.find((x) => x.id === video)
  const duracao = v?.duracao ?? 1200
  const r = rng(duracao * 13 + video.charCodeAt(1))
  const reacoes: [number, number][] = []
  const cortes = l?.plano?.modo === 'cortes' ? l.plano.cortes : []
  for (const c of cortes) for (const t of c.trechos) if (t.video === video) reacoes.push([t.fim - 9, t.fim - 4])
  for (let i = 0; i < 6; i++) {
    const a = r() * duracao
    reacoes.push([a, a + 2 + r() * 4])
  }
  const barras: number[] = []
  let base = 0.3
  for (let i = 0; i < nBarras; i++) {
    const t = (i / nBarras) * duracao
    base = Math.max(0.08, Math.min(0.7, base + (r() - 0.5) * 0.12))
    const pico = reacoes.some(([a, b]) => t >= a - 2 && t <= b + 2) ? 0.35 + r() * 0.3 : 0
    barras.push(Math.min(1, base * (0.6 + r() * 0.5) + pico))
  }
  const fala: [number, number][] = []
  for (let t = 0; t < duracao; ) {
    const d = 5 + r() * 40
    fala.push([t, Math.min(duracao, t + d)])
    t += d + 2 + r() * 15
  }
  return { duracao, barras, reacoes, fala }
}

// ------------------------------------------------------------------ biblioteca
const antigos: CorteBiblioteca[] = [
  'Passageiro pediu pra eu cantar parabéns pra mãe dele', 'O cachorro que avaliou a corrida', 'Corrida de R$ 4 até o outro lado da cidade',
  'Ela perguntou se o carro era meu mesmo', 'Fiquei preso no lava-rápido com passageiro', 'O troco mais caro da história',
].map((titulo, i) => ({
  lote: '2026-12-05_090000_semana_passada', item_id: `C${i + 1}`, titulo, url: '', miniatura_url: miniatura(i + 7),
  duracao: [38, 71, 29, 66, 44, 52][i], formato: 'vertical' as const, criado: AGORA - (8 + i) * 24 * H,
  horario: config.horarios[i % 5], postado: i !== 4, postado_em: Object.fromEntries(config.redes_cortes.map((r) => [r, i !== 4])),
  dia: new Date((AGORA - (8 + i) * 24 * H) * 1000).toISOString().slice(0, 10), descricao: 'Mais uma do dia a dia de motorista 🚗', hashtags: config.hashtags,
  legenda_completa: `${titulo}\n\nMais uma do dia a dia de motorista 🚗\n\n${config.hashtags}`, nota_visual: 70 + i * 4,
  modo: 'cortes' as const, lote_nome: 'Semana passada',
}))
if (NOVO_CLIENTE) antigos.splice(0)   // 1.7.2: instalação nova não tem cortes de ninguém

function diaLocal(epoch: number) {
  const d = new Date(epoch * 1000)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

function biblioteca(): CorteBiblioteca[] {
  const lista: CorteBiblioteca[] = []
  for (const l of lotes)
    for (const p of l.prontos)
      lista.push({
        lote: l.id, item_id: p.item_id, titulo: p.titulo, url: p.url, miniatura_url: p.miniatura_url ?? null,
        duracao: p.duracao, formato: p.formato ?? l.formato, criado: l.criado, horario: p.horario, postado: p.postado, versao: p.versao,
        postado_em: p.postado_em, dia: l.postar_em || diaLocal(l.criado), descartado: p.descartado,
        descricao: p.descricao, hashtags: p.hashtags, legenda_completa: p.legenda_completa,
        nota_visual: p.qualidade.visual?.nota ?? null, modo: l.modo, lote_nome: l.nome, avaliador: l.avaliador,
        // 1.4.1: comentário para fixar (H1) e resultado do post (H2)
        comentario_fixar: p.comentario_fixar ?? (/R\$|fiz|meta/i.test(p.titulo) ? 'Chuta aí: quanto eu fiz hoje? O resultado sai no próximo vídeo 👇' : 'Motorista de app, já passou por isso? Conta aqui 👇'),
        comentario_editado: !!p.comentario_editado, resultado_post: p.resultado_post ?? null,
      })
  if (!NOVO_CLIENTE) lista.push({
    lote: '2026-12-01_080000_vlog_novembro', item_id: 'E1', titulo: 'Rodei 300 km num dia só: valeu a pena?',
    url: '', miniatura_url: miniatura(9, false), duracao: 742, formato: 'horizontal', criado: AGORA - 12 * 24 * H, horario: '',
    postado: true, postado_em: { youtube: true }, dia: diaLocal(AGORA - 12 * 24 * H), descricao: 'Um dia inteiro na estrada.', hashtags: config.hashtags, legenda_completa: 'Rodei 300 km num dia só',
    nota_visual: 88, modo: 'edicao', lote_nome: 'Vlog de novembro',
  })
  return lista.concat(antigos)
}

// ------------------------------------------------------------------ downloads
// 25 vídeos curtos da GoPro (números faltando, como vieram do Drive)
const GOPRO_VLOG = [580, 581, 583, 584, 585, 587, 588, 590, 591, 592, 594, 595, 596, 598, 600, 601, 602, 604, 605, 607, 608, 610, 611, 613, 614]
  .map((n) => `GH01${String(n).padStart(4, '0')}.MP4`)

/** GET /api/pasta_videos de exemplo: a pasta do Drive tem os 25 da GoPro; outras pastas, 6 vídeos (5 da GoPro + 1 do YouTube). */
function videosDaPasta(caminho: string): VideoPasta[] {
  const sep = caminho.includes('/') && !caminho.includes('\\') ? '/' : '\\'
  const item = (c: string, i: number): VideoPasta => ({
    caminho: c, nome: c.split(/[\\/]/).pop() || c, tamanho: Math.round((0.15 + ((i * 37) % 23) / 50) * 1024 ** 3),
    duracao: 45 + ((i * 53) % 280), miniatura_url: null,
    // pasta com "celular" ou "em pé" no nome: vídeos gravados com o celular em pé
    vertical: /celular|em[ _-]?p[ée]/i.test(caminho),
    gravado_em: /Vlog do/.test(c) ? null : `2026-12-22T${String(8 + ((i * 5) % 12)).padStart(2, '0')}:1${i % 10}:00`,
  })
  if (/\.(mp4|mov|mkv|webm|m4v|avi|3gp)$/i.test(caminho)) return [item(caminho, 3)]
  // a pasta de downloads do app tem os arquivos dos downloads de exemplo (os nomes batem com Download.arquivo)
  const nomes = /vlog_drive/i.test(caminho) ? GOPRO_VLOG
    : /dados[\\/]downloads[\\/]?$/i.test(caminho) ? ['bebe_reborn.mp4', 'corrida_madrugada_sp.mp4', 'live_sabado_1.mp4']
    : ['GH010612.MP4', 'GH010615.MP4', 'Vlog do Danilo - Fui buscar meu carro novo.mp4', 'GH010616.MP4', 'GH010619.MP4', 'GH010620.MP4']
  const naturais = [...nomes].sort((a, b) => a.localeCompare(b, 'pt-BR', { numeric: true, sensitivity: 'base' }))
  return naturais.map((n, i) => item(`${caminho.replace(/[\\/]+$/, '')}${sep}${n}`, i))
}

const downloads: (Download & { _inicio?: number })[] = NOVO_CLIENTE ? [] : [
  {
    id: 'd1', url: 'https://www.youtube.com/watch?v=x8Kq2mZt0aQ', plataforma: 'youtube', titulo: 'Corrida inteira — madrugada em SP',
    progresso: 0.42, velocidade: '8,4 MB/s', eta: '1 min 12 s', estado: 'baixando', erro: null, arquivo: null, duracao: 1520,
    miniatura_url: miniatura(10, false), criado: AGORA - 120, _inicio: 0,
  },
  {
    id: 'd2', url: 'https://drive.google.com/file/d/1aB9xQ/view', plataforma: 'drive', titulo: 'GH010151.MP4',
    progresso: 0, velocidade: null, eta: null, estado: 'na_fila', erro: null, arquivo: null, duracao: null,
    miniatura_url: null, criado: AGORA - 60,
  },
  {
    id: 'd6', url: 'https://drive.google.com/drive/folders/1VlogDanilo', plataforma: 'drive', titulo: 'Vlog do Danilo — GoPro',
    progresso: 1, velocidade: null, eta: null, estado: 'pronto', erro: null, arquivo: 'D:\\Videos\\Danilo\\vlog_drive\\GH010580.MP4',
    arquivos: GOPRO_VLOG.map((n) => `D:\\Videos\\Danilo\\vlog_drive\\${n}`), tamanho: 9_420_000_000,
    duracao: 94, miniatura_url: miniatura(7, false), criado: AGORA - 2 * H,
  },
  {
    id: 'd3', url: 'https://www.tiktok.com/@seucanal/video/7449', plataforma: 'tiktok', titulo: 'Passageiro do bebê reborn (versão do TikTok)',
    progresso: 1, velocidade: null, eta: null, estado: 'pronto', erro: null, arquivo: 'D:\\CortesApp\\dados\\downloads\\bebe_reborn.mp4',
    duracao: 64, miniatura_url: miniatura(2), criado: AGORA - 5 * H, lote: '2026-12-12_091000_novelinha_bebe', tamanho: 48_000_000,
  },
  {
    id: 'd4', url: 'https://www.youtube.com/watch?v=Pq7rA', plataforma: 'youtube', titulo: 'Live de sábado — parte 1',
    progresso: 1, velocidade: null, eta: null, estado: 'pronto', erro: null, arquivo: 'D:\\CortesApp\\dados\\downloads\\live_sabado_1.mp4',
    duracao: 3610, miniatura_url: miniatura(11, false), criado: AGORA - 26 * H, tamanho: 2_310_000_000,
  },
  {
    id: 'd5', url: 'https://www.instagram.com/reel/Cx0', plataforma: 'instagram', titulo: 'Reel privado',
    progresso: 0, velocidade: null, eta: null, estado: 'erro', erro: 'O site pediu login ou verificação e não deixou baixar este reel. Entre na sua conta do Instagram em “Entrar nas suas contas” e tente de novo.', pede_login: 'instagram',
    arquivo: null, duracao: null, miniatura_url: null, criado: AGORA - 30 * H,
  },
]

function detectar(url: string): Plataforma {
  const u = url.toLowerCase()
  if (/youtu\.?be/.test(u)) return 'youtube'
  if (u.includes('tiktok')) return 'tiktok'
  if (u.includes('instagram')) return 'instagram'
  if (u.includes('twitch')) return 'twitch'
  if (u.includes('kick.com')) return 'kick'
  if (u.includes('drive.google')) return 'drive'
  return 'outro'
}

function atualizarDownloads() {
  for (const d of downloads) {
    if (d.estado === 'baixando' && d._inicio !== undefined) {
      d.progresso = Math.min(1, 0.42 + (segundos() - d._inicio) / 40)
      const resta = Math.max(0, Math.round((1 - d.progresso) * 40))
      d.eta = `${resta} s`
      if (d.progresso >= 1) {
        d.estado = 'pronto'
        d.arquivo = `D:\\CortesApp\\dados\\downloads\\${d.id}.${d.formato ?? 'mp4'}`
        d.velocidade = null
        d.eta = null
        const prox = downloads.find((x) => x.estado === 'na_fila')
        if (prox) {
          prox.estado = 'baixando'
          prox._inicio = segundos() + 16.8 // começa em 42% na fórmula
          prox.velocidade = '5,1 MB/s'
        }
      }
    }
  }
}

// ------------------------------------------------------------------ referências
const referencias: Referencia[] = [
  {
    id: 'r1', nome: 'Canal de motorista com humor', links: ['https://www.youtube.com/@exemplomotorista'], ativa: true,
    resumo: 'Cortes de 35 a 75 s, começo direto na fala mais engraçada, legendas grandes com 2–3 palavras, zoom nas reações.',
    guia: `## Ritmo
- Corte seco a cada 2–3 s; nenhum silêncio acima de meio segundo.
- O corte começa na frase mais forte da história e volta para explicar depois.

## Legendas
- 2 a 3 palavras por vez, palavra ativa em amarelo.

## Ganchos
- Título curto em caixa vermelha, no máximo 8 palavras, sempre com uma pergunta ou exagero.

## Memes
- Zoom rápido (punch-in) só nas risadas; emoji de reação em no máximo 2 momentos.`,
    videos: [
      { titulo: 'Passageiro tentou pagar com pix agendado', duracao_total_s: 58, cortes_por_minuto: 24, palavras_por_minuto: 182 },
      { titulo: 'A corrida que virou mudança', duracao_total_s: 71, cortes_por_minuto: 21, palavras_por_minuto: 170 },
      { titulo: 'Ela pediu pra eu fingir ser o namorado', duracao_total_s: 46, cortes_por_minuto: 27, palavras_por_minuto: 195 },
    ],
    status: { etapa: 'pronto', mensagem: '3 vídeos assistidos', erro: null },
    completo: true, assistidos: 3, tentados: 3, analisado: Date.now() / 1000 - 86400, guia_editado: true,
    guia_anterior: { texto: '## Ritmo\n- (texto antigo escrito à mão)', quando: Date.now() / 1000 - 2 * 86400 },
  },
  {
    id: 'r2', nome: 'Novelinhas de carro', links: ['https://www.tiktok.com/@exemplonovelinha', 'https://www.tiktok.com/@outroperfil'],
    ativa: false, canal: 'alanzoka', resumo: '', guia: '', videos: [],
    status: { etapa: 'analisando', mensagem: 'Baixando amostra (2 de 6 vídeos)', erro: null },
  },
  {
    id: 'danilo_meta_financeira', nome: 'Meta financeira e vida de motorista', canal: 'danilo', tema: 'meta_financeira', ativa: true,
    links: ['https://www.instagram.com/oclandesttino', 'https://youtube.com/@gutomachadooficial', 'https://www.instagram.com/creuzin_driver', 'https://youtube.com/@uber99life'],
    resumo: 'Número primeiro (R$ com centavos, km, horas), série da meta de R$ 30 mil, cada Short completo sozinho.',
    guia: '## Gancho\n- O primeiro frame tem um número ou a dúvida.\n\n## Regras objetivas para o editor\n- Todo valor dito vira texto na tela.',
    videos: [
      { titulo: 'QUANTO GANHEI EM 12 HORAS DE UBER', duracao_total_s: 732, cortes_por_minuto: 14, palavras_por_minuto: 176 },
      { titulo: 'Fiz R$ 500 num sábado?', duracao_total_s: 48, cortes_por_minuto: 26, palavras_por_minuto: 190 },
    ],
    assistidos: 6, tentados: 9, completo: true, analisado: Date.now() / 1000 - 3600, bloqueados: [{ site: 'Instagram', motivo: 'pede login' }],
    status: { etapa: 'pronto', mensagem: '6 vídeos assistidos', erro: null },
  },
  {
    id: 'danilo_vlog_pessoal', nome: 'Vlog pessoal (Renato Garcia)', canal: 'danilo', tema: 'vlog_pessoal', ativa: true,
    links: ['https://youtube.com/@renatogarciayoutuber'], resumo: 'Vlog pessoal e emocional: viagens, conquistas, carro; história com começo, meio e fim.',
    guia: '## Vlog pessoal\n- História com começo, meio e fim.', videos: [], analise_leve: true, titulos_lidos: 54, completo: false,
    status: { etapa: 'pronto', mensagem: 'Feito só com os títulos dos vídeos', erro: null },
  },
  {
    id: 'danilo_carros', nome: 'Carros (ACF Performance, Lucas Fontana)', canal: 'danilo', tema: 'carros', ativa: false,
    links: ['https://www.youtube.com/@acfperformance', 'https://www.youtube.com/@LucasFontanaAS'],
    resumo: 'Conteúdo de carro: cada Short completo (teaser rende pouco); tutoriais do próprio Danilo já foram os mais vistos.',
    guia: '## Carros\n- Detalhe do carro em close.', videos: [], analise_leve: true, titulos_lidos: 38, completo: false, analisado: Date.now() / 1000 - 9 * 3600,
    status: { etapa: 'pronto', mensagem: 'Feito só com os títulos dos vídeos', erro: null },
  },
  {
    id: 'alan_cortes', nome: 'Cortes de live de games', links: ['https://youtube.com/@exemplocortes'], ativa: true, canal: 'alanzoka', tema: '',
    resumo: 'Reação exagerada primeiro, contexto depois; legendas em caixa alta.', guia: '## Cortes de live\n- Reação primeiro.', videos: [],
    status: { etapa: 'pronto', mensagem: 'Guia pronto · 4 vídeos analisados', erro: null },
  },
]
referencias.forEach((r) => { r.canal ??= 'danilo'; r.tema ??= '' })
if (NOVO_CLIENTE) referencias.splice(0)
// 1.7.2: canais com tipo, regras do lote e identidade (como o motor depois da migração)
type CanalMock = { id: string; nome: string; tipo: TipoCanal; selo_serie?: SeloSerie; hashtags?: string; lote?: Partial<LoteCanal>; identidade?: IdentidadeCanal; estilo_legenda?: string; estilo_gancho?: string }
const HORARIOS_PADRAO = ['09:00', '12:00', '15:00', '18:00', '21:00']
const TIPOS_MOCK: { id: TipoCanal; nome: string; descricao: string; recursos: RecursosCanal; lote: { cortes: number; longos: number; mais_sugestoes?: boolean }; ocultar_nomes: boolean }[] = [
  { id: 'vlog', nome: 'Vlog / dia a dia', descricao: 'Você grava o seu dia, conta histórias e fala para a câmera.', recursos: { motorista: false, duas_pessoas: false, gravacao: 'vlog' }, lote: { cortes: 5, longos: 0 }, ocultar_nomes: true },
  { id: 'motorista', nome: 'Motorista de app', descricao: 'Vlog dentro do carro: corridas, passageiros, estrada, quanto rendeu o dia.', recursos: { motorista: true, duas_pessoas: true, gravacao: 'motorista' }, lote: { cortes: 5, longos: 2 }, ocultar_nomes: true },
  { id: 'podcast', nome: 'Podcast / entrevista', descricao: 'Cortes de conversa entre duas ou mais pessoas (o seu podcast ou o de outra pessoa).', recursos: { motorista: false, duas_pessoas: true, gravacao: '' }, lote: { cortes: 8, longos: 0, mais_sugestoes: true }, ocultar_nomes: false },
]
const tipoMock = (t?: string) => TIPOS_MOCK.find((x) => x.id === t) ?? TIPOS_MOCK[0]
const IDENT_VAZIA: IdentidadeCanal = { nome: '', arroba: '', marca_dagua: '', tela_final: false }
// como o motor (canais.identidade_do_nome e sem_provisorio): o nome do canal vira o nome no vídeo e a marca d'água, o @ fica
// vazio, e o provisório de antes ("SEU CANAL") vai vazio para a tela
const identDoNome = (nome: string): IdentidadeCanal => {
  const curto = nome.length <= 40 ? nome : (nome.slice(0, 41).replace(/\s\S*$/, '') || nome).slice(0, 40)
  return { ...IDENT_VAZIA, nome: curto, marca_dagua: curto }
}
const semProvisorio = (i: IdentidadeCanal): IdentidadeCanal => ({ ...i, nome: /^seu canal$/i.test(i.nome.trim()) ? '' : i.nome,
  arroba: /^@?seucanal$/i.test(i.arroba.trim()) ? '' : i.arroba, marca_dagua: /^seu canal$/i.test(i.marca_dagua.trim()) ? '' : i.marca_dagua })
// 1.7.4, como o motor (canais.renomear): o nome no vídeo e a marca d'água que eram o nome antigo (ou estavam vazios) mudam
// junto; o que a pessoa escreveu fica
function renomearMock(c: CanalMock, nome: string) {
  const antigo = c.nome
  c.nome = nome
  if (nome === antigo) return
  const i = { ...IDENT_VAZIA, ...(c.identidade ?? {}) }, limpo = semProvisorio(i), curto = (n: string) => identDoNome(n).nome
  const novo = (k: 'nome' | 'marca_dagua') => (!limpo[k].trim() || [antigo, curto(antigo)].includes(i[k].trim()) ? curto(nome) : i[k])
  c.identidade = { ...i, nome: novo('nome'), marca_dagua: novo('marca_dagua') }
}
// ?tipo_canal=podcast|motorista (com ?cenario=novo-cliente): o "Meu canal" nasce com esse tipo
const TIPO_NOVO = ((): TipoCanal => { try { const t = new URLSearchParams(window.location.search).get('tipo_canal'); return (t === 'podcast' || t === 'motorista' ? t : 'vlog') as TipoCanal } catch { return 'vlog' as TipoCanal } })()
const canais: CanalMock[] = NOVO_CLIENTE ? [{ id: 'meu_canal', nome: 'Meu canal', tipo: TIPO_NOVO }] : [
  { id: 'danilo', nome: 'Danilo (motorista de app)', tipo: 'motorista', estilo_legenda: 'revelar', estilo_gancho: 'palavra_destaque',
    lote: { cortes: 5, longos: 2, duracao_longa_min: 66, horarios: HORARIOS_PADRAO, reserva: 2 },
    identidade: { nome: 'SEU CANAL', arroba: '@seucanal', marca_dagua: 'SEU CANAL', tela_final: false },
    selo_serie: {
    ligado: true, tipo: 'dia', texto: 'DIA {n} · META {total_curto}: R$ {acumulado}', n: 25, acumulado: 8400, valor_total: 30000,
    comeco: diaLocal(AGORA - 24 * 86400), dias: { [diaLocal(AGORA - 86400)]: 312.5 } } },
  { id: 'alanzoka', nome: 'Cortes de games', tipo: 'vlog', identidade: { nome: 'SEU CANAL', arroba: '@seucanal', marca_dagua: 'SEU CANAL', tela_final: false },
    lote: { cortes: 5, longos: 2, duracao_longa_min: 66, horarios: HORARIOS_PADRAO, reserva: 2 } },
]
let canalPadraoMock = canais[0].id
/** ?cenario=novo-cliente: boas-vindas na primeira abertura (some depois de responder ou pular; ?boasvindas=0 esconde) */
function boasVindasMock() {
  try {
    if (new URLSearchParams(window.location.search).get('boasvindas') === '0' || sessionStorage.getItem('mock-boas-vindas')) return false
  } catch { /* sem armazenamento */ }
  return NOVO_CLIENTE && canais.length === 1 && canais[0].nome === 'Meu canal'
}
const canaisApagados = new Set<string>()
function canalUi(c: CanalMock): Canal {
  const t = tipoMock(c.tipo)
  return { id: c.id, nome: c.nome, tipo: t.id, tipo_nome: t.nome, recursos: { ...t.recursos }, selo_serie: c.selo_serie, hashtags: c.hashtags,
    lote: { cortes: t.lote.cortes, longos: t.lote.longos, duracao_longa_min: 66, horarios: HORARIOS_PADRAO, reserva: 2, mais_sugestoes: !!t.lote.mais_sugestoes, sugestoes_total: 20, ...(c.lote ?? {}) },
    identidade: semProvisorio({ ...IDENT_VAZIA, ...(c.identidade ?? {}) }), estilo_legenda: c.estilo_legenda ?? 'padrao', estilo_gancho: c.estilo_gancho ?? 'atual',
    padrao: c.id === canalPadraoMock }
}
function listaCanaisMock(): ListaCanais {
  return { canais: canais.map(canalUi), padrao: canalPadraoMock, tipos: TIPOS_MOCK.map(({ id, nome, descricao }) => ({ id, nome, descricao })) }
}
const MODELO_REGRAS = (nome: string) => `# Regras do canal ${nome}\n\n(O Claude segue isto ao escolher e editar os cortes deste canal. Escreva como se explicasse para um editor novo.)\n\n## Sobre o canal\n- Quem fala, sobre o quê, para que público.\n\n## O que vale corte\n- Ex.: histórias com começo, meio e fim; reações; opiniões fortes; dicas úteis.\n\n## O que evitar\n- Ex.: dados pessoais de outras pessoas; trechos parados; cortar antes do desfecho.\n`
// ?serie=0: série do Danilo desligada (a tela Hoje fica sem a meta)
try { if (new URLSearchParams(window.location.search).get('serie') === '0') canais[0].selo_serie!.ligado = false } catch { /* sem janela */ }

const BASE_SERIE: SeloSerie = { ligado: false, texto: 'DIA {n}', n: 1, acumulado: 0, valor_total: 0, comeco: '', dias: {} }
function nDaSerie(s: SeloSerie) {
  if ((s.tipo ?? 'dia') !== 'dia' || !s.comeco) return
  const [a, m, d] = s.comeco.split('-').map(Number)
  const hoje = new Date(); hoje.setHours(0, 0, 0, 0)
  s.n = Math.max(1, Math.round((hoje.getTime() - new Date(a, m - 1, d).getTime()) / 86400000) + 1)
}
function serieDo(id: string): SeloSerie {
  const c = canais.find((x) => x.id === decodeURIComponent(id))
  if (!c) throw new ErroApi(404, 'Canal não encontrado.')
  c.selo_serie = { ...BASE_SERIE, ...(c.selo_serie ?? {}) }
  nDaSerie(c.selo_serie)
  return c.selo_serie
}
// 1.7.3: Desafio do canal (o do Danilo migrado da série: mesmo texto do selo)
const desafiosMock: Record<string, Desafio> = {}
function desafioDo(id: string): Desafio {
  const cid = decodeURIComponent(id)
  const c = canais.find((x) => x.id === cid)
  if (!c) throw new ErroApi(404, 'Canal não encontrado.')
  if (!desafiosMock[cid]) {
    const s = c.selo_serie
    desafiosMock[cid] = s
      ? { ...PADRAO_DESAFIO, ligado: s.ligado, tipo: 'meta', nome: 'Meta do ano', texto: s.texto, comeco: s.comeco ?? '', alvo: s.valor_total, feito: s.acumulado,
          dias: { ...(s.dias ?? {}) }, pergunta: 'Quanto você fez hoje?', pedir_na_revisao: true, ouvir_no_video: true }
      : structuredClone(PADRAO_DESAFIO)
    // ?desafio=fim: o prazo do Danilo já passou (cartão "terminou" e "Começar novo ciclo")
    try { if (cid === 'danilo' && new URLSearchParams(window.location.search).get('desafio') === 'fim') desafiosMock[cid].prazo = diaLocal(AGORA - 2 * 86400) } catch { /* sem janela */ }
  }
  return desafiosMock[cid]
}
const desafioUiMock = (cid: string) => {
  const c = canais.find((x) => x.id === cid)!
  return { ...paraUiDesafio(desafioDo(cid)), canal: cid, nome_canal: c.nome, tipo_canal: c.tipo }
}
const opcoesPorCanal: Record<string, Record<string, unknown>> = {}
const regrasPorCanal: Record<string, string> = { alanzoka: '# Regras do canal Cortes Alanzoka\n\n- Cortes de 30 a 60 s das lives.\n' }

const FALAS = [
  'Bom dia, rapaziada! Bora pra mais um dia de corrida.', 'Primeira corrida já é pro aeroporto, olha isso.',
  'Ele pediu pra ligar o ar no máximo, eu falei: tá ligado, irmão.', 'Moço, você conhece algum restaurante bom por aqui?',
  'E aí, quanto você acha que eu fiz até agora?', 'Não acredito que tá chovendo de novo.',
  'Hora do almoço: marmita no banco do carro mesmo.', 'Esse passageiro aí falou umas coisas que me fizeram pensar.',
]

// ------------------------------------------------------------------ roteador
const espera = (ms: number) => new Promise((r) => setTimeout(r, ms))
const nomesLiberados: Record<string, string[]> = {}
const liberadosMock = (id: string) => (nomesLiberados[id] ??= id === 'danilo' ? ['Rodrigo'] : [])

const aparenciaCanais: Record<string, Aparencia> = {}
export async function responderMock(metodo: string, caminho: string, corpo?: unknown): Promise<unknown> {
  await espera(120 + Math.random() * 180)
  atualizarSimulacao()
  atualizarDownloads()
  const [rota, qs] = caminho.split('?')
  const params = new URLSearchParams(qs || '')
  const m = (re: RegExp) => rota.match(re)
  const achar = (id: string) => {
    const l = lotes.find((x) => x.id === decodeURIComponent(id))
    if (!l) throw new ErroApi(404, 'Lote não encontrado.')
    return l
  }
  let r: RegExpMatchArray | null
  // 1.6: rotas do editor do corte (onda, vistas da GoPro, placas, Meus trechos)
  const doEditor = await responderMockEditor(metodo, rota, params, corpo, achar)
  if (doEditor !== undefined) return doEditor

  if (rota === '/api/sistema') return structuredClone(sistema)
  if (rota === '/api/atividade') {
    const trabalhos: Trabalho[] = []
    for (const l of lotes) {
      if (l.etapa === 'renderizando') {
        const n = l.plano?.modo === 'cortes' ? l.plano.cortes.filter((c) => c.aprovado).length : 1
        trabalhos.push({ tipo: 'renderizacao', lote: l.id, titulo: l.nome, progresso: l.progresso, mensagem: l.mensagem,
          atual: Math.min(n, 1 + Math.floor(l.progresso * n)), total: n, eta_s: l.eta_s ?? null })
      } else if (ANDAMENTO.includes(l.etapa))
        trabalhos.push({ tipo: 'analise', lote: l.id, titulo: l.nome, progresso: l.progresso, mensagem: l.mensagem.split('\n')[0] })
    }
    for (const d of downloads) if (d.estado === 'baixando')
      trabalhos.push({ tipo: 'download', titulo: d.titulo, progresso: d.progresso, mensagem: d.velocidade ?? '' })
    const a: Atividade = { trabalhos, aguardando_revisao: lotes.filter((l) => l.etapa === 'revisao').length, n_cortes: biblioteca().length }
    return a
  }
  if (rota === '/api/config') {
    if (metodo === 'PUT') {
      const c = corpo as Partial<Config>
      const { anthropic_api_key, ...resto } = c
      config = { ...config, ...resto }
      if (anthropic_api_key === '-') { config.tem_chave = false; config.chave_final = '' }
      else if (anthropic_api_key) { config.tem_chave = true; config.chave_final = anthropic_api_key.slice(-4); config.chave_erro = null }
      sistema.claude = { ...sistema.claude, modo: config.acesso_claude, tem_chave: config.tem_chave }
      sistema.credencial_ok = config.acesso_claude === 'api' ? config.tem_chave : config.acesso_claude === 'assinatura' ? sistema.claude.claude_code_logado : true
    }
    return structuredClone(config)
  }
  if (rota === '/api/regras') {
    const canal = params.get('canal') || canalPadraoMock
    if (canal === 'danilo') {
      if (metodo === 'PUT') regras = (corpo as { texto: string }).texto
      return { texto: regras, canal }
    }
    if (metodo === 'PUT') regrasPorCanal[canal] = (corpo as { texto: string }).texto
    return { texto: regrasPorCanal[canal] ?? MODELO_REGRAS(canais.find((c) => c.id === canal)?.nome ?? canal), canal }
  }
  {
    const mOp = rota.match(/^\/api\/canais\/([^/]+)\/opcoes$/)
    if (mOp) {
      const id = decodeURIComponent(mOp[1])
      // 1.7.2: padrão neutro (pelo tipo); o canal do Danilo tem os dele GRAVADOS (migração)
      const padroes = { bipe_palavrao: false, desfocar_placas: tipoMock(canais.find((c) => c.id === id)?.tipo).id === 'motorista', atraso_narracao_s: 0.3, giria_transcricao: false, hora_algarismo: false,
        ocultar_nomes: tipoMock(canais.find((c) => c.id === id)?.tipo).ocultar_nomes }
      if (id === 'danilo') opcoesPorCanal[id] ??= { bipe_palavrao: true, desfocar_placas: true, giria_transcricao: true, hora_algarismo: true }
      if (metodo === 'PUT') opcoesPorCanal[id] = { ...(opcoesPorCanal[id] ?? padroes), ...(corpo as object) }
      return { opcoes: { ...padroes, ...(opcoesPorCanal[id] ?? {}) }, padroes }
    }
  }
  if (rota === '/api/canais' && metodo === 'GET') return listaCanaisMock()
  if (rota === '/api/canais' && metodo === 'POST') {
    const { nome: n0, tipo, padrao } = corpo as { nome: string; tipo?: TipoCanal; padrao?: boolean }
    const nome = n0.trim()
    if (!nome) throw new ErroApi(400, 'Dê um nome ao canal.')
    const base = nome.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '').slice(0, 30) || 'canal'
    let id = base
    for (let k = 2; canais.some((c) => c.id === id) || canaisApagados.has(id); k++) id = `${base}_${k}`   // nunca herda nada
    // como o motor: o nome digitado vira o nome no vídeo e os nomes liberados do canal padrão vêm junto
    canais.push({ id, nome, tipo: tipoMock(tipo).id, identidade: identDoNome(nome) })
    nomesLiberados[id] = [...liberadosMock(canalPadraoMock)]
    regrasPorCanal[id] = MODELO_REGRAS(nome)
    if (padrao) canalPadraoMock = id
    return canalUi(canais[canais.length - 1])
  }
  if (rota === '/api/canais/padrao' && metodo === 'PUT') {
    const id = (corpo as { id: string }).id
    if (!canais.some((c) => c.id === id)) throw new ErroApi(404, 'Canal não encontrado.')
    canalPadraoMock = id
    return listaCanaisMock()
  }
  if (rota === '/api/boas-vindas') {
    if (metodo === 'GET') return { mostrar: boasVindasMock(), canal: canalPadraoMock }
    const d = corpo as { nome_canal?: string; tipo?: TipoCanal; seu_nome?: string; pular?: boolean }
    if (!d.pular) {
      if (!d.nome_canal?.trim()) throw new ErroApi(400, 'Dê um nome ao canal.')
      const c = canais.find((x) => x.id === canalPadraoMock)!
      c.nome = d.nome_canal.trim().slice(0, 60)
      if (d.tipo) c.tipo = tipoMock(d.tipo).id     // 1.7.4: a tela não manda mais o tipo
      c.identidade = identDoNome(c.nome)
      const seu = d.seu_nome?.trim().replace(/\s+/g, ' ')
      if (seu) nomesLiberados[c.id] = [...new Set([...liberadosMock(c.id), seu, seu.split(' ')[0]])]
    }
    try { sessionStorage.setItem('mock-boas-vindas', '1') } catch { /* sem armazenamento */ }
    return { ok: true }
  }
  if ((r = m(/^\/api\/canais\/([^/]+)\/detalhes$/))) {
    const c = canais.find((x) => x.id === decodeURIComponent(r![1]))
    if (!c) throw new ErroApi(404, 'Canal não encontrado.')
    return { ...canalUi(c), n_lotes: lotes.filter((l) => (l.canal ?? 'danilo') === c.id).length, serie_ligada: !!c.selo_serie?.ligado, ocupado: '' }
  }
  if ((r = m(/^\/api\/canais\/([^/]+)$/)) && (metodo === 'PUT' || metodo === 'DELETE')) {
    const id = decodeURIComponent(r[1])
    const c = canais.find((x) => x.id === id)
    if (!c) throw new ErroApi(404, 'Canal não encontrado.')
    if (metodo === 'PUT') {
      const d = corpo as { nome?: string; tipo?: TipoCanal; lote?: Partial<LoteCanal>; identidade?: Partial<IdentidadeCanal> }
      if (d.nome !== undefined) { if (!d.nome.trim()) throw new ErroApi(400, 'Dê um nome ao canal.'); renomearMock(c, d.nome.trim().slice(0, 60)) }
      if (d.tipo) c.tipo = tipoMock(d.tipo).id
      if (d.lote) { const atual = canalUi(c).lote!; c.lote = { ...atual, ...d.lote }; c.lote.longos = Math.min(c.lote.longos ?? 0, c.lote.cortes ?? 5) }
      if (d.identidade) c.identidade = { ...IDENT_VAZIA, ...(c.identidade ?? {}), ...d.identidade }
      return canalUi(c)
    }
    if (canais.length <= 1) throw new ErroApi(409, 'Este é o único canal: crie outro antes de apagar este.')
    const destino = params.get('destino') || (canalPadraoMock !== id ? canalPadraoMock : canais.find((x) => x.id !== id)!.id)
    if (destino === id || !canais.some((x) => x.id === destino)) throw new ErroApi(400, 'Escolha para qual canal vão os lotes deste canal.')
    let movidos = 0
    for (const l of lotes) if ((l.canal ?? 'danilo') === id) { l.canal = destino; movidos++ }
    canais.splice(canais.indexOf(c), 1)
    canaisApagados.add(id)
    if (canalPadraoMock === id) canalPadraoMock = destino
    return { ...listaCanaisMock(), lotes_movidos: movidos, destino }
  }
  if (rota === '/api/aparencia') {
    // P12 (1.4.1): estilo por canal (canal sem o próprio usa o geral)
    const cn = params.get('canal') || ''
    if (metodo === 'PUT') {
      const { segue_canal, canal: _c, estilo_proprio: _p, ...resto } = corpo as Aparencia; void segue_canal; void _c; void _p
      if (cn && cn !== canalPadraoMock) aparenciaCanais[cn] = structuredClone(resto)
      else aparencia = structuredClone(resto)
    }
    if (metodo === 'DELETE') delete aparenciaCanais[cn]
    // como o motor: estilo salvo vazio = o padrão do canal (Danilo: legenda "revelar", gancho "palavra_destaque")
    const r = structuredClone(aparenciaCanais[cn] ?? aparencia)
    const dono = canais.find((x) => x.id === (cn || canalPadraoMock))
    r.canal = cn || canalPadraoMock
    r.estilo_proprio = !!aparenciaCanais[cn]
    r.estilo_geral = !cn || cn === canalPadraoMock
    r.segue_canal = { legenda: !r.legenda.estilo, gancho: !r.titulo.estilo }
    r.legenda.estilo ||= dono?.estilo_legenda ?? 'padrao'
    r.titulo.estilo ||= dono?.estilo_gancho ?? 'atual'
    const ident = dono && semProvisorio({ ...IDENT_VAZIA, ...(dono.identidade ?? {}) })
    if (ident) { r.identidade.nome = ident.nome; r.identidade.arroba = ident.arroba; if (ident.marca_dagua) r.marca_dagua.texto = ident.marca_dagua }
    if (!r.marca_dagua.mostrar && r.marca_dagua.texto === 'SEU CANAL') r.marca_dagua.texto = ''
    return r
  }
  if (rota === '/api/aparencia/estilos') return structuredClone(estilos)
  if (rota === '/api/aparencia/opcoes') return {
    // o motor pode trazer mais estilos: a tela monta a lista a partir daqui
    estilos_legenda: ['padrao', 'caixa', 'karaoke', 'pulo', 'enfase', 'revelar', 'explosao', 'uma_palavra', 'minimalista', 'marca_texto', 'empilhado', 'neon', 'editorial', 'conversa', 'branca'],
    estilos_gancho: ['atual', 'palavra_destaque', 'fita', 'pergunta', 'contorno_gigante', 'noticia'],
    gancho_padrao_canal: Object.fromEntries(canais.map((c) => [c.id, c.estilo_gancho ?? 'atual'])),
    legenda_padrao_canal: Object.fromEntries(canais.map((c) => [c.id, c.estilo_legenda ?? 'padrao'])),
  }
  if ((r = m(/^\/api\/canais\/([^/]+)\/desafio$/))) {
    const d = desafioDo(r[1])
    if (metodo === 'PUT') {
      const novo = corpo as Partial<Desafio>
      const cid = decodeURIComponent(r[1])
      // igual ao servidor (desafio_api.salvar): unidade ou jeito de anotar trocado não herda o feito velho
      const trocou = d.tipo === 'meta' && (novo.tipo ?? d.tipo) === 'meta' && ((novo.unidade && novo.unidade !== d.unidade) || (novo.registro && novo.registro !== d.registro))
      const feitoVelho = novo.feito === undefined || novo.feito === d.feito
      if (trocou && Object.keys(d.dias).length) {
        const fechado = novoCicloDesafio(d, { comeco: diaLocal(Date.now() / 1000) })
        Object.assign(d, { ciclos_anteriores: fechado.ciclos_anteriores, dias: {} })
      }
      Object.assign(d, novo)
      if (trocou && feitoVelho) d.feito = d.registro === 'valor_atual' ? d.inicial : 0
      desafiosMock[cid] = d
    }
    return desafioUiMock(decodeURIComponent(r[1]))
  }
  if ((r = m(/^\/api\/canais\/([^/]+)\/desafio\/novo_ciclo$/))) {
    const cid = decodeURIComponent(r[1])
    desafiosMock[cid] = novoCicloDesafio(desafioDo(cid), corpo as { comeco?: string; prazo?: string; alvo?: number; nome?: string })
    return desafioUiMock(cid)
  }
  if (rota === '/api/desafios') {
    return { desafios: canais.filter((c) => { const d = desafioDo(c.id); return d.ligado && (d.tipo === 'dias' || d.tipo === 'meta') }).map((c) => desafioUiMock(c.id)) }
  }
  if ((r = m(/^\/api\/canais\/([^/]+)\/serie$/))) {
    const sel = serieDo(r[1])
    if (metodo === 'PUT') Object.assign(sel, corpo as Partial<SeloSerie>)
    nDaSerie(sel)
    return structuredClone(sel)
  }
  if ((r = m(/^\/api\/canais\/([^/]+)\/nomes_liberados$/))) {
    const lista = liberadosMock(r[1])
    if (metodo === 'POST') { const n = String((corpo as { nome?: string })?.nome ?? '').trim().replace(/\s+/g, ' ').slice(0, 40); if (!/^[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ' -]+$/.test(n)) throw new ErroApi(400, 'Use só letras, sem número nem símbolo. Ex.: Marlene'); if (!lista.some((x) => x.toLowerCase() === n.toLowerCase())) lista.push(n) }
    if (metodo === 'DELETE') { const n = params.get('nome') ?? ''; nomesLiberados[r[1]] = lista.filter((x) => x.toLowerCase() !== n.toLowerCase()) }
    return { nomes: [...nomesLiberados[r[1]]] }
  }
  if ((r = m(/^\/api\/lotes\/([^/]+)\/selo_serie$/)) && metodo === 'PUT') {
    const l = achar(r[1]) as Lote
    const n = Number((corpo as { n?: number }).n)
    if (!(n >= 1)) throw new ErroApi(400, 'Número inválido.')
    l.selo_serie = { texto: `EP ${n}`, data: diaLocal(l.criado), fixado_em: Date.now() / 1000, ep: n, editado: true }
    return { ok: true }
  }
  if ((r = m(/^\/api\/lotes\/([^/]+)\/selo_serie$/))) { delete (achar(r[1]) as Lote & { selo_serie?: unknown }).selo_serie; return { ok: true } }
  if ((r = m(/^\/api\/canais\/([^/]+)\/hashtags$/))) {
    const c = canais.find((x) => x.id === decodeURIComponent(r![1]))
    if (!c) throw new ErroApi(404, 'Canal não encontrado.')
    if (metodo === 'PUT') {
      const vistas = new Set<string>()
      const tags = String((corpo as { hashtags?: string }).hashtags ?? '').split(/[\s,;]+/)
        .map((t) => t.replace(/^#+/, '').replace(/[^\p{L}\p{N}_]/gu, '')).filter((t) => t && !vistas.has(t.toLowerCase()) && vistas.add(t.toLowerCase()))
      c.hashtags = tags.slice(0, 30).map((t) => `#${t}`).join(' ')
    }
    return { hashtags: c.hashtags ?? (c.id === 'danilo' ? config.hashtags : '') }
  }
  if ((r = m(/^\/api\/canais\/([^/]+)\/faturamento$/))) {
    const sel = serieDo(r[1])
    const { valor, data } = corpo as { valor: number; data?: string }
    if (!(valor >= 0)) throw new ErroApi(400, 'Valor inválido.')
    const dia = data || diaLocal(Date.now() / 1000)
    const antes = sel.dias?.[dia] ?? 0
    sel.dias = { ...(sel.dias ?? {}), [dia]: valor }
    sel.acumulado = Math.round((sel.acumulado - antes + valor) * 100) / 100
    const d = desafioDo(r[1])
    const antesD = d.dias[dia] ?? 0
    d.dias = { ...d.dias, [dia]: valor }
    d.feito = d.registro === 'valor_atual' ? d.dias[Object.keys(d.dias).sort().pop()!] : Math.round((d.feito - antesD + valor) * 100) / 100
    return { ...structuredClone(sel), desafio: desafioUiMock(decodeURIComponent(r[1])) }
  }

  if (rota === '/api/lotes' && metodo === 'GET') return [...lotes].sort((a, b) => b.criado - a.criado).map(resumo)
  if (rota === '/api/lotes' && metodo === 'POST') {
    const n = corpo as NovoLote
    if (!n.links.length && !n.caminhos.length) throw new ErroApi(422, 'Escolha pelo menos um vídeo, link ou pasta.')
    const agora = new Date()
    const id = `${agora.toISOString().slice(0, 10)}_${agora.toTimeString().slice(0, 8).replace(/:/g, '')}_novo`
    lotes.push({
      id, nome: n.nome || `${['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb'][agora.getDay()]} ${agora.toLocaleDateString('pt-BR').slice(0, 5)} · ${n.modo === 'edicao' ? 'Edição' : 'Corte'} · ${n.caminhos.length + n.links.length} vídeos`, criado: Date.now() / 1000, modo: n.modo,
      formato: n.formato, etapa: 'na_fila', progresso: 0, mensagem: 'Na fila', erro: null, log_final: null,
      videos: [], plano: null, prontos: [], _inicio: segundos() - 30, _fimAnalise: segundos() + 40, opcoes: n.opcoes,
      postar_em: diaLocal(Date.now() / 1000 + (agora.getHours() >= 18 ? 86400 : 0)), canal: n.canal ?? canalPadraoMock,
      n_links: n.links.length,
    })
    return { id }
  }
  if ((r = m(/^\/api\/lotes\/([^/]+)$/))) {
    const l = achar(r[1])
    if (metodo === 'PUT') {
      const d = corpo as { nome?: string; postar_em?: string }
      if (d.nome) l.nome = d.nome
      if (d.postar_em) l.postar_em = d.postar_em
      return resumo(l)
    }
    if (metodo === 'DELETE') {
      lotes.splice(lotes.indexOf(l), 1)
      return null
    }
    const pub = publico(l)
    try {   // 1.7.3: o selo do desafio deste lote (no app vem do motor: desafio.selo_do_lote)
      const d = desafioDo(l.canal ?? 'danilo')
      const dia = diaLocal(l.criado)
      const fixo = (l as Lote).selo_serie
      const ep = d.tipo === 'episodio' ? (fixo?.ep ?? d.n) : null
      const ui = paraUiDesafio(d, dia)
      pub.selo_desafio = d.ligado ? { mostrar: true, texto: fixo?.texto ?? textoDoSeloDesafio(d, dia), congelado: !!fixo, ep, tipo: d.tipo, data: dia,
        terminou: ui.estado.terminou ? { fim: ui.estado.fim, nome: d.nome || 'O desafio' } : null } : null
    } catch { /* lote de canal apagado */ }
    return pub
  }
  if ((r = m(/^\/api\/lotes\/([^/]+)\/plano$/))) {
    const l = achar(r[1])
    if (ANDAMENTO.includes(l.etapa)) throw new ErroApi(409, 'O lote está sendo processado agora; espere terminar para editar.')
    const p = structuredClone(corpo as Plano)
    // prévia e durações são do servidor: o que vem no PUT é ignorado
    if (p.modo === 'cortes' && l.plano?.modo === 'cortes') {
      const antigos = l.plano.cortes
      p.cortes = p.cortes.map((c) => {
        const a = antigos.find((x) => x.id === c.id) as (Corte & { _previaAte?: number }) | undefined
        return a ? { ...c, previa_url: a.previa_url, previa_estado: a.previa_estado, _previaAte: a._previaAte } as Corte : c
      })
    }
    if (p.modo === 'cortes')
      for (const c of p.cortes) {
        c.duracao = durDe(c.trechos)
        c.duracao_estimada = +(c.duracao * (c.tirar_pausas ? 0.92 : 1)).toFixed(1)
      }
    else {
      p.edicao.duracao = durDe(p.edicao.trechos)
      p.edicao.duracao_estimada = +(p.edicao.duracao * (p.edicao.tirar_pausas ? 0.88 : 1)).toFixed(1)
    }
    l.plano = p
    return null
  }
  if ((r = m(/^\/api\/lotes\/([^/]+)\/renderizar$/))) {
    const l = achar(r[1])
    if (l.originais_apagados) throw new ErroApi(409, 'Os vídeos originais deste lote já foram apagados para liberar espaço.')
    // 1.6.3: o último pedido (os testes conferem o "+seguro")
    try { (window as unknown as { __ultimoRender?: unknown }).__ultimoRender = { lote: l.id, ...(corpo as object ?? {}) } } catch { /* sem janela */ }
    l.etapa = 'renderizando'
    l.modo_seguro = !!(corpo as { itens?: string[] } | null)?.itens?.includes('+seguro')
    l.etapa_desde = Date.now() / 1000
    l.progresso = 0
    l._renderAte = segundos() + 12
    l.prontos = []
    l.eta_s = 240
    l.mensagem = 'Preparando a renderização'
    return null
  }
  if ((r = m(/^\/api\/lotes\/([^/]+)\/reagendar$/))) {
    const l = achar(r[1])
    if (l.plano?.modo !== 'cortes') throw new ErroApi(400, 'Só lotes de cortes têm horários.')
    // os mais fortes (e os longos) vão para os últimos horários do dia
    const hs = [...config.horarios].sort()
    const marcados = l.plano.cortes.filter((c) => c.aprovado).sort((a, b) => (Number(a.longo) - Number(b.longo)) || a.forca - b.forca)
    l.plano.cortes.forEach((c) => { if (!c.aprovado) c.horario = '' })
    marcados.forEach((c, i) => { c.horario = hs[Math.max(0, hs.length - marcados.length + i)] ?? '' })
    l.plano.cortes.sort((a, b) => (a.horario || '99').localeCompare(b.horario || '99'))
    return { ok: true, plano: structuredClone(l.plano) }
  }
  if ((r = m(/^\/api\/lotes\/([^/]+)\/reanalisar$/))) {
    const l = achar(r[1])
    l.etapa = 'na_fila'
    l.erro = null
    l._inicio = segundos() - 30
    l._fimAnalise = segundos() + 40
    return null
  }
  if ((r = m(/^\/api\/lotes\/([^/]+)\/previa\/([^/]+)$/))) {
    const l = achar(r[1])
    if (l.plano?.modo === 'cortes') {
      const c = l.plano.cortes.find((x) => x.id === r![2]) as (Corte & { _previaAte?: number }) | undefined
      if (c) {
        c.previa_estado = 'gerando'
        c._previaAte = segundos() + 4
      }
    } else if (l.plano?.modo === 'edicao') l.plano.edicao.previa_estado = 'pronta'
    return null
  }
  if ((r = m(/^\/api\/lotes\/([^/]+)\/linha_do_tempo\/([^/]+)$/)))
    return linhaDoTempo(decodeURIComponent(r[1]), r[2], Number(params.get('barras') || 400))
  if ((r = m(/^\/api\/lotes\/([^/]+)\/transcricao\/([^/]+)$/)))
    return { segmentos: FALAS.map((texto, i) => ({ ini: i * 37 + 3, fim: i * 37 + 9, texto })).concat(
      Array.from({ length: 70 }, (_, i) => ({ ini: 300 + i * 30, fim: 306 + i * 30, texto: FALAS[i % FALAS.length] }))) }

  if (rota === '/api/cortes') {
    let lista = biblioteca()
    const busca = (params.get('busca') || '').toLowerCase()
    const filtro = params.get('filtro') || 'todos'
    if (busca) lista = lista.filter((c) => (c.titulo + c.hashtags + c.descricao).toLowerCase().includes(busca))
    if (filtro !== 'todos') lista = lista.filter((c) => (filtro === 'edicao' ? c.modo === 'edicao' : c.modo !== 'edicao'))
    if (params.get('ordem') === 'nota') lista.sort((a, b) => (b.nota_visual ?? 0) - (a.nota_visual ?? 0))
    else lista.sort((a, b) => b.criado - a.criado)
    return lista
  }
  if ((r = m(/^\/api\/cortes\/([^/]+)\/([^/]+)$/))) {
    const d = { ...(corpo as Partial<Pronto>) }
    const l = lotes.find((x) => x.id === decodeURIComponent(r![1]))
    const alvo: { postado: boolean; postado_em?: Record<string, boolean> } | undefined =
      l?.prontos.find((x) => x.item_id === r![2]) ?? antigos.find((x) => x.lote === decodeURIComponent(r![1]) && x.item_id === r![2])
    if (alvo) {
      const redes = Object.keys(alvo.postado_em ?? {}).length ? Object.keys(alvo.postado_em!) : REDES_C()
      const em = { ...(alvo.postado_em ?? semPostar(redes)) }
      if (d.postado_em) Object.assign(em, d.postado_em)
      else if (d.postado !== undefined) redes.forEach((x) => (em[x] = !!d.postado))
      delete d.postado_em
      delete d.postado
      Object.assign(alvo, d, { postado_em: em, postado: redes.every((x) => em[x]) })
    }
    return null
  }

  if (rota === '/api/sinal') return { ok: true }
  if (rota === '/api/eventos') {
    const agora = Date.now() / 1000
    if (NOVO_CLIENTE) return []           // 1.7.2: instalação nova sem histórico de ninguém
    return [
      { quando: agora - 40, tipo: 'etapa', titulo: 'Revisor conferindo', texto: 'Sáb 13/12 · Corte · 25 vídeos', lote: lotes[0]?.id ?? '', nivel: 'info' },
      { quando: agora - 300, tipo: 'etapa', titulo: 'Escolhendo os momentos', texto: 'Sáb 13/12 · Corte · 25 vídeos', lote: lotes[0]?.id ?? '', nivel: 'info' },
      { quando: agora - 900, tipo: 'etapa', titulo: 'Ouvindo os vídeos', texto: 'Sáb 13/12 · Corte · 25 vídeos', lote: lotes[0]?.id ?? '', nivel: 'info' },
      { quando: agora - 1200, tipo: 'download', titulo: 'Download pronto', texto: '25 vídeos · vlog_drive', lote: '', nivel: 'ok' },
      { quando: agora - 7200, tipo: 'etapa', titulo: 'Vídeos prontos', texto: 'Sex 12/12 · Corte · 6 vídeos', lote: lotes[1]?.id ?? '', nivel: 'ok' },
    ]
  }
  if (rota === '/api/atualizacao') {
    if (NOME_NOVO) return { atual: '1.6.3', disponivel: '1.7.0', ha_nova: true, data: '2026-12-21', erro: null, ultima: null,
      novidades: ['O Estúdio de Cortes agora se chama Destaq (logo e ícone novos)', 'Seus lotes, canais e ajustes continuam iguais'] }
    if (NOVO_CLIENTE) return { atual: '1.7.2', disponivel: '1.7.2', ha_nova: false, data: '2026-12-28', erro: null, ultima: null, novidades: [] }
    if (SEM_ASSINATURA) return { atual: '1.7.2', disponivel: '1.7.3', ha_nova: false, data: '2027-01-05', ultima: null, novidades: [], bloqueada: '1.7.3',
      assinatura: { estado: 'invalida', chave: null, motivo: 'a assinatura não confere com nenhuma chave do Destaq' },
      erro: 'A versão 1.7.3 apareceu, mas não passou na conferência de segurança (a assinatura não confere com nenhuma chave do Destaq). Por segurança, o app não instala. Avise quem te passou o app; se precisar instalar mesmo assim, use o modo de recuperação (instalar.bat), sabendo de onde ele veio.' }
    return { atual: '1.7.1', disponivel: '1.7.2', ha_nova: true, data: '2026-12-28', erro: null, ultima: null,
      assinatura: { estado: 'ok', chave: 'principal', motivo: '' },
      novidades: ['Exemplo: correções pequenas depois do visual novo', 'Atualiza por aqui, com um clique'] }
  }
  if (rota === '/api/atualizacao/instalar') { await espera(800); return { ok: true, versao: NOME_NOVO ? '1.7.0' : '1.7.2' } }
  if (rota === '/api/claude/entrar') {
    setTimeout(() => { sistema.claude = { ...sistema.claude, claude_code_instalado: true, claude_code_logado: true } }, 6000)
    return { ok: true }
  }
  if (rota === '/api/abrir_site') return { aberto: false }
  if (rota === '/api/escolher_videos') {
    await espera(500)
    return { caminhos: [596, 597, 598, 599, 600].map((n) => `D:\\Videos\\viagem\\GH010${n}.MP4`) }
  }
  if (rota === '/api/escolher_pasta') {
    await espera(500)
    return { caminho: 'D:\\Videos\\Danilo\\gopro_sabado', videos: 6, minutos: 36 }
  }
  if (rota === '/api/custo_ia') {
    const min = Number(params.get('minutos') || 36)
    // 1.7.2: "Mais sugestões" do canal pede mais cortes ao Claude (≈ 850 tokens de saída e 300 de entrada a mais por corte)
    const canalC = canais.find((c) => c.id === params.get('canal'))
    const lt = canalC ? canalUi(canalC).lote : undefined
    const cortesQ = Number(params.get('cortes')) || lt?.cortes || 5
    const ligado = params.has('mais_sugestoes') ? params.get('mais_sugestoes') === '1' : !!lt?.mais_sugestoes
    const base = cortesQ + (lt?.reserva ?? 2)
    const extras = ligado ? Math.max(0, Math.min(20, Number(params.get('total')) || lt?.sugestoes_total || 20) - base) : 0
    const ent = Math.round(9000 + min * 465 + 300 * extras), sai = Math.round(4200 + min * 229 + 850 * extras)
    const precos: [string, string, number, number][] = [
      ['claude-opus-5-5', 'Opus 5.5 (melhor)', 5, 25], ['claude-sonnet-5-5', 'Sonnet 5.5 (equilíbrio)', 2.5, 12.5], ['claude-haiku-5-5', 'Haiku 5.5 (econômico)', 0.125, 0.625],
    ]
    return {
      minutos: min, modelo_atual: config.modelo_claude, n_cortes: base + extras, extras_ia: extras,
      modelos: precos.map(([modelo, nome, pe, ps]) => {
        const usd = +((ent * pe + sai * ps) / 1e6).toFixed(4)
        return { modelo, nome, tokens_entrada: ent, tokens_saida: sai, usd, lotes_com_10_usd: Math.floor(10 / usd) }
      }),
    }
  }
  if (rota === '/api/uso_ia') return { mes: diaLocal(AGORA).slice(0, 7), chamadas: 14, usd_api: 0, usd_assinatura_equivalente: 4.37, limite_usd: config.limite_mensal_usd ?? 0 }
  if (rota === '/api/limpeza') {
    if (metodo === 'POST') {
      const liberado = +(lixoGb + (params.get('incluir_cartao') === 'true' ? cartaoGb : 0)).toFixed(1)
      lixoGb = 0
      if (params.get('incluir_cartao') === 'true') cartaoGb = 0
      sistema.ocupado_gb_dados = Math.max(0, +(sistema.ocupado_gb_dados - liberado).toFixed(1))
      sistema.armazenamento[0].livre_gb = +(sistema.armazenamento[0].livre_gb + liberado).toFixed(1)
      return { liberado_gb: liberado, itens: ['3 vídeos baixados', 'GoPro juntada de sexta', 'prévias de 2 lotes prontos'] }
    }
    const comCartao = params.get('incluir_cartao') === 'true'
    return { liberaria_gb: +(lixoGb + (comCartao ? cartaoGb : 0)).toFixed(1), itens: lixoGb ? ['3 vídeos baixados', 'GoPro juntada de sexta', ...(comCartao && cartaoGb ? ['cópias do cartão de 2 lotes'] : [])] : [], ativa: config.limpeza_ativa, dias: config.limpeza_dias }
  }
  if (rota === '/api/abrir_pasta') {
    const b = corpo as { alvo: string; lote?: string }
    const caminho = b.alvo === 'prontos' ? `D:\\CortesApp\\dados\\lotes\\${b.lote}\\prontos` : b.alvo === 'downloads' ? 'D:\\CortesApp\\dados\\downloads' : 'D:\\CortesApp\\dados'
    return { ok: true, caminho }
  }
  if (rota === '/api/pasta_videos') {
    const c = params.get('caminho') ?? ''
    if (!/^([a-zA-Z]:[\\/]|\\\\|\/)/.test(c)) throw new ErroApi(400, 'Use o caminho completo, começando pela letra do disco (ex.: D:\\Videos\\Danilo).')
    // exemplo de pasta que sumiu do PC (rascunho do Estúdio com caminho apagado)
    if (/sumiu|apagad/i.test(c)) throw new ErroApi(400, `Não encontrei no PC: ${c}`)
    return videosDaPasta(c)
  }
  if (rota === '/api/miniatura_video') return null   // sem imagens no modo de demonstração (miniatura_url é null)
  if (rota === '/api/downloads' && metodo === 'GET') return downloads.map(({ _inicio, ...d }) => (void _inicio, { ...d }))
  if (rota === '/api/downloads/consultar') {
    const u = (corpo as { url: string }).url
    if (/semqualidade/.test(u)) return { titulo: null, duracao: null, opcoes: [] }
    return { titulo: 'Vlog: um dia inteiro rodando em SP', duracao: 1325, opcoes: ([[2160, 2900], [1440, 1450], [1080, 412], [720, 214], [480, 118], [360, 71]] as const)
      .map(([q, m]) => ({ qualidade: `${q}p`, tamanho: m * 1024 ** 2 })) }
  }
  if (rota === '/api/downloads' && metodo === 'POST') {
    const b = corpo as { url: string; formato?: Download['formato'] }
    if (!/^https?:\/\//.test(b.url)) throw new ErroApi(422, 'Esse link não parece válido. Ele precisa começar com https://')
    const id = `d${downloads.length + 1}${Math.round(Math.random() * 999)}`
    const ocupado = downloads.some((d) => d.estado === 'baixando')
    downloads.unshift({
      id, url: b.url, plataforma: detectar(b.url), titulo: 'Buscando informações do vídeo…', progresso: 0,
      velocidade: ocupado ? null : '6,2 MB/s', eta: null, estado: ocupado ? 'na_fila' : 'baixando', erro: null,
      arquivo: null, duracao: null, miniatura_url: miniatura(downloads.length + 12, false), criado: Date.now() / 1000,
      formato: b.formato ?? 'mp4', audio: !!b.formato && b.formato !== 'mp4',
      _inicio: ocupado ? undefined : segundos() + 16.8,
    })
    return { id }
  }
  if ((r = m(/^\/api\/downloads\/([^/]+)$/))) {
    const i = downloads.findIndex((d) => d.id === r![1])
    if (i >= 0) downloads.splice(i, 1)
    return null
  }

  if (rota === '/api/referencias' && metodo === 'GET') {
    const canal = params.get('canal')
    return structuredClone(canal ? referencias.filter((r) => r.canal === canal) : referencias)
  }
  if (rota === '/api/referencias' && metodo === 'POST') {
    const b = corpo as { nome: string; links: string[]; canal?: string; tema?: Referencia['tema'] }
    const id = `r${referencias.length + 1}${Math.round(Math.random() * 99)}`
    referencias.push({ id, nome: b.nome, links: b.links, canal: b.canal ?? canalPadraoMock, tema: b.tema ?? '', ativa: true, guia: '', resumo: '', videos: [],
      status: { etapa: 'analisando', mensagem: 'Na fila para análise', erro: null } })
    return { id }
  }
  if (rota === '/api/referencias/completar') {
    const alvo = referencias.filter((x) => x.canal === (params.get('canal') || canalPadraoMock) && !x.completo)
    alvo.forEach((x, k) => {
      x.status = k === 0
        ? { etapa: 'analisando', mensagem: `Assistindo vídeo 2 de 6 · ${x.links[0]?.split('/').pop() ?? ''}`, erro: null, atual: 2, total: 6, posicao_fila: 0 }
        : { etapa: 'na_fila', mensagem: 'Na fila', erro: null, posicao_fila: k }
    })
    return { ok: true, n: alvo.length }
  }
  if ((r = m(/^\/api\/referencias\/([^/]+)(\/analisar)?$/))) {
    const i = referencias.findIndex((x) => x.id === r![1])
    if (i < 0) throw new ErroApi(404, 'Referência não encontrada.')
    if (metodo === 'DELETE') referencias.splice(i, 1)
    else if (r[2]) referencias[i].status = { etapa: 'analisando', mensagem: 'Analisando de novo…', erro: null }
    else Object.assign(referencias[i], corpo as object)
    return null
  }
  const rc = responderClimaMock(rota, params)
  if (rc !== undefined) return rc
  const rm = await responderMemesMock(metodo, rota, corpo)
  if (rm !== undefined) return rm
  throw new ErroApi(404, `Rota de exemplo não existe: ${metodo} ${rota}`)
}

// ------------------------------------------------------------------ biblioteca de memes (exemplo)
const memeBase = (m: Partial<Meme> & Pick<Meme, 'id' | 'nome' | 'tipo' | 'tags'>): Meme => ({
  titulo: m.nome, url: `https://www.youtube.com/watch?v=${m.id.replace(/^yt_/, '')}`, inicio: 0, fim: m.tipo === 'video' ? 4 : 5,
  duracao_original: 8, visualizacoes: 120000, em_alta: false, classico: false, status: 'a_conferir', proprio: false, origem: 'lista',
  baixado: false, duracao: null, arquivo_url: null, original_url: null, baixado_em: null, erro: null, baixando: null, trocado: false,
  url_original: null, ...m,
})
const memes: Meme[] = [
  memeBase({ id: 'p_buzina01', nome: NOVO_CLIENTE ? 'Buzina' : 'Buzina do Danilo', tipo: 'som', tags: ['risada', 'tchau'], status: 'aprovado', proprio: true,
    origem: 'arquivo', url: null, baixado: true, duracao: 1.8, fim: 2.1, baixado_em: AGORA - 2 * H, duracao_original: 6 }),
  memeBase({ id: 'yt_VP6eZu3SAak', nome: 'Fahh', tipo: 'som', tags: ['choque', 'fail'], status: 'aprovado', em_alta: true,
    baixado: true, duracao: 2.4, baixado_em: AGORA - 26 * H, visualizacoes: 2400000 }),
  memeBase({ id: 'yt_4VTBMznLrWs', nome: 'Risada de sitcom', tipo: 'video', tags: ['risada'], status: 'aprovado', classico: true,
    baixado: true, duracao: 3.8, baixado_em: AGORA - 26 * H, visualizacoes: 1713887 }),
  memeBase({ id: 'yt_Q1vBoomx01', nome: 'Vine boom', tipo: 'som', tags: ['choque', 'suspense'], classico: true, baixado: true,
    duracao: 1.2, fim: 1.6, baixado_em: AGORA - 25 * H }),
  memeBase({ id: 'yt_PixCaiu0002', nome: 'O pix caiu', tipo: 'som', tags: ['dinheiro', 'vitoria'], em_alta: true }),
  memeBase({ id: 'yt_DunDunDun03', nome: 'Dun dun duuun', tipo: 'som', tags: ['suspense'], classico: true }),
  memeBase({ id: 'yt_Aplausos004', nome: 'Aplausos da plateia', tipo: 'som', tags: ['vitoria'], trocado: true,
    url_original: 'https://www.youtube.com/watch?v=VideoSaiu00', baixado: true, duracao: 4.6, baixado_em: AGORA - 3 * H }),
  memeBase({ id: 'yt_Tchau000005', nome: 'Tchau, querida', tipo: 'video', tags: ['tchau', 'vergonha'],
    erro: 'O YouTube pediu login ou verificação. Em Configurações › Downloads, escolha o navegador em que você está logada no YouTube e tente de novo.' }),
  memeBase({ id: 'yt_Errou000006', nome: 'Errou!', tipo: 'som', tags: ['fail', 'vergonha'], status: 'fora', classico: true }),
  memeBase({ id: 'yt_Confuso0007', nome: 'Matemática da confusão', tipo: 'video', tags: ['confusao'], em_alta: true }),
]
const filaMemes: { ids: string[]; inicio: number; total: number } = { ids: [], inicio: 0, total: 0 }

function atualizarFilaMemes(): FilaMemes {
  const passo = 1.4
  if (filaMemes.ids.length) {
    const feitos = Math.min(filaMemes.ids.length, Math.floor((segundos() - filaMemes.inicio) / passo))
    filaMemes.ids.forEach((id, i) => {
      const m = memes.find((x) => x.id === id)
      if (!m) return
      if (i < feitos) Object.assign(m, { baixando: null, baixado: true, duracao: m.tipo === 'video' ? 3.6 : 2.2, baixado_em: AGORA, erro: null })
      else m.baixando = i === feitos ? 'baixando' : 'fila'
    })
    if (feitos >= filaMemes.ids.length) filaMemes.ids = []
    else return { ativa: true, atual: filaMemes.ids[feitos], pendentes: filaMemes.ids.length - feitos - 1, total: filaMemes.total, feitos: feitos + (filaMemes.total - filaMemes.ids.length), erros: 0 }
  }
  const baixandoAgora = memes.find((m) => m.baixando === 'baixando')
  return baixandoAgora
    ? { ativa: true, atual: baixandoAgora.id, pendentes: 0, total: 1, feitos: 0, erros: 0 }
    : { ativa: false, atual: null, pendentes: 0, total: 0, feitos: 0, erros: 0 }
}

async function responderMemesMock(metodo: string, rota: string, corpo?: unknown): Promise<unknown> {
  if (!rota.startsWith('/api/memes')) return undefined
  const fila = atualizarFilaMemes()
  const biblioteca = (): BibliotecaMemes => ({
    memes: structuredClone(memes), fila: atualizarFilaMemes(), pasta: 'D:\\CortesApp\\dados\\memes',
    etiquetas: ['risada', 'choque', 'vergonha', 'fail', 'vitoria', 'suspense', 'dinheiro', 'confusao', 'raiva', 'tchau'],
  })
  if (rota === '/api/memes' && metodo === 'GET') return biblioteca()
  if (rota === '/api/memes/baixar') {
    const b = (corpo ?? {}) as { ids?: string[]; todos?: boolean }
    const alvo = memes.filter((m) => m.status !== 'fora' && !m.baixado && !m.baixando && (b.todos || b.ids?.includes(m.id)))
    alvo.forEach((m) => { m.erro = null; m.baixando = 'fila' })
    const restantes = filaMemes.ids.length ? filaMemes.ids : []
    filaMemes.ids = [...restantes, ...alvo.map((m) => m.id)]
    if (!restantes.length) { filaMemes.inicio = segundos(); filaMemes.total = alvo.length } else filaMemes.total += alvo.length
    return { na_fila: alvo.length, fila: atualizarFilaMemes() }
  }
  if (rota === '/api/memes/parar') {
    const n = filaMemes.ids.length
    memes.forEach((m) => { if (m.baixando === 'fila') m.baixando = null })
    filaMemes.ids = filaMemes.ids.filter((id) => memes.find((m) => m.id === id)?.baixando === 'baixando')
    return { tirados: n - filaMemes.ids.length, fila }
  }
  if (rota === '/api/memes/exportar') return null
  if (rota === '/api/memes' && metodo === 'POST') {
    const b = corpo as NovoMemeLink
    if (!/^https?:\/\/\S+$/.test(b.url ?? '')) throw new ErroApi(400, 'Cole o link completo, começando com https://')
    const m = memeBase({ id: `p_${Math.random().toString(16).slice(2, 12)}`, nome: b.nome || 'Meme sem nome', tipo: b.tipo, tags: b.tags,
      url: b.url, inicio: b.inicio ?? 0, fim: b.fim ?? (b.tipo === 'video' ? 4 : 5), status: 'aprovado', proprio: true, origem: 'link', baixando: 'fila' })
    memes.unshift(m)
    filaMemes.ids = [...filaMemes.ids, m.id]
    if (filaMemes.ids.length === 1) { filaMemes.inicio = segundos(); filaMemes.total = 1 } else filaMemes.total += 1
    return structuredClone(m)
  }
  const r = rota.match(/^\/api\/memes\/([^/]+)$/)
  if (r) {
    const i = memes.findIndex((m) => m.id === decodeURIComponent(r[1]))
    if (i < 0) throw new ErroApi(404, 'Meme não encontrado.')
    const m = memes[i]
    if (metodo === 'DELETE') {
      if (m.proprio) { memes.splice(i, 1); return { meme: null } }
      m.status = 'fora'
      return { meme: structuredClone(m) }
    }
    const d = corpo as EdicaoMeme
    if (d.inicio !== undefined && d.fim !== undefined && d.fim <= d.inicio) throw new ErroApi(400, 'O fim do trecho precisa vir depois do início.')
    const mudouTrecho = (d.inicio !== undefined && d.inicio !== m.inicio) || (d.fim !== undefined && d.fim !== m.fim)
    Object.assign(m, d)
    if (mudouTrecho && m.status !== 'fora') {
      Object.assign(m, { baixado: false, duracao: null, baixando: 'fila' })
      filaMemes.ids = [...filaMemes.ids, m.id]
      if (filaMemes.ids.length === 1) { filaMemes.inicio = segundos(); filaMemes.total = 1 } else filaMemes.total += 1
    }
    return structuredClone(m)
  }
  return undefined
}

export function respostaUploadMock(rota: string, arquivo: File, campos?: Record<string, string>): unknown {
  if (rota === '/api/memes/upload') {
    const ehImagem = arquivo.type.startsWith('image/')
    const tipo: Meme['tipo'] = ehImagem ? 'imagem' : campos?.tipo === 'video' || arquivo.type.startsWith('video/') ? 'video' : 'som'
    const m = memeBase({ id: `p_${Math.random().toString(16).slice(2, 12)}`, nome: campos?.nome || arquivo.name.replace(/\.[^.]+$/, ''), tipo,
      tags: (campos?.tags ?? '').split(',').filter(Boolean) as Meme['tags'], url: null, status: 'aprovado', proprio: true, origem: 'arquivo',
      baixado: true, duracao: tipo === 'imagem' ? null : 2.5, arquivo_url: URL.createObjectURL(arquivo), baixado_em: AGORA })
    memes.unshift(m)
    return structuredClone({ ...m, arquivo_url: m.arquivo_url })
  }
  if (rota === '/api/memes/importar') {
    return { memes: structuredClone(memes), fila: atualizarFilaMemes(), pasta: 'D:\\CortesApp\\dados\\memes', importados: 3, arquivos: 3,
      etiquetas: ['risada', 'choque', 'vergonha', 'fail', 'vitoria', 'suspense', 'dinheiro', 'confusao', 'raiva', 'tchau'] }
  }
  if (rota.includes('avatar')) {
    const url = URL.createObjectURL(arquivo)
    aparencia.identidade.avatar_url = url
    return { avatar_url: url }
  }
  return { caminho: `D:\\CortesApp\\dados\\uploads\\${arquivo.name}`, nome: arquivo.name, tamanho: arquivo.size }
}

// ------------------------------------------------------------------ previsão do tempo (exemplo): chuva forte às 17–19 h de hoje
const CIDADES_EXEMPLO: CidadeClima[] = [
  { nome: 'Campinas', admin1: 'São Paulo', latitude: -22.9056, longitude: -47.0608, timezone: 'America/Sao_Paulo', pais: 'Brasil', pais_codigo: 'BR' },
  { nome: 'Campina Grande', admin1: 'Paraíba', latitude: -7.2306, longitude: -35.8811, timezone: 'America/Fortaleza', pais: 'Brasil', pais_codigo: 'BR' },
  { nome: 'Campinas do Sul', admin1: 'Rio Grande do Sul', latitude: -27.7172, longitude: -52.6247, timezone: 'America/Sao_Paulo', pais: 'Brasil', pais_codigo: 'BR' },
  { nome: 'Campinas do Piauí', admin1: 'Piauí', latitude: -7.6589, longitude: -41.8775, timezone: 'America/Fortaleza', pais: 'Brasil', pais_codigo: 'BR' },
  { nome: 'Campina Grande do Sul', admin1: 'Paraná', latitude: -25.3044, longitude: -49.055, timezone: 'America/Sao_Paulo', pais: 'Brasil', pais_codigo: 'BR' },
  { nome: 'Campinas', admin1: 'Galiza', latitude: 42.53, longitude: -8.22, timezone: 'Europe/Madrid', pais: 'Espanha', pais_codigo: 'ES' },
  { nome: 'São Paulo', admin1: 'São Paulo', latitude: -23.5475, longitude: -46.6361, timezone: 'America/Sao_Paulo', pais: 'Brasil', pais_codigo: 'BR' },
  { nome: 'São José dos Campos', admin1: 'São Paulo', latitude: -23.1794, longitude: -45.8869, timezone: 'America/Sao_Paulo', pais: 'Brasil', pais_codigo: 'BR' },
  { nome: 'Manaus', admin1: 'Amazonas', latitude: -3.1019, longitude: -60.025, timezone: 'America/Manaus', pais: 'Brasil', pais_codigo: 'BR' },
]
const DESCRICAO_WMO: Record<number, string> = { 1: 'Poucas nuvens', 2: 'Parcialmente nublado', 3: 'Nublado', 51: 'Garoa fraca', 61: 'Chuva fraca', 63: 'Chuva moderada', 65: 'Chuva forte', 95: 'Trovoada' }
const semAcento = (t: string) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()

function dataNoFuso(epochMs: number, tz: string): { data: string; hora: number } {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-CA', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', hourCycle: 'h23' })
    .formatToParts(new Date(epochMs)).map((x) => [x.type, x.value]))
  return { data: `${p.year}-${p.month}-${p.day}`, hora: Number(p.hour) }
}

function climaExemplo(): Clima {
  const cid = config.cidade_clima!
  const tz = cid.timezone || 'America/Sao_Paulo'
  const agora = Date.now()
  const { data: hoje, hora } = dataNoFuso(agora, tz)
  const amanha = dataNoFuso(agora + 24 * H * 1000, tz).data
  const aleatorio = rng(7)
  // [chance %, mm, código WMO] das horas com chuva
  const chuva: Record<string, [number, number, number]> = {
    'hoje-16': [35, 0, 3], 'hoje-17': [85, 4.2, 65], 'hoje-18': [90, 6.1, 95], 'hoje-19': [45, 0.3, 61],
    'amanha-6': [70, 1.6, 63], 'amanha-7': [65, 1.1, 63], 'amanha-8': [40, 0.2, 51],
  }
  const icones: Record<number, [IconeClima, IconeClima]> = { 1: ['sol', 'lua'], 2: ['sol-nuvem', 'lua-nuvem'], 3: ['nuvem', 'nuvem'], 51: ['garoa', 'garoa'], 61: ['chuva', 'chuva'], 63: ['chuva', 'chuva'], 65: ['chuva-forte', 'chuva-forte'], 95: ['trovoada', 'trovoada'] }
  const horas: HoraClima[] = []
  for (const [dia, data] of [['hoje', hoje], ['amanha', amanha]] as const) {
    for (let h = 0; h < 24; h++) {
      const [chance, mm, codigo] = chuva[`${dia}-${h}`] ?? [Math.round(aleatorio() * 15), 0, h >= 10 && h <= 15 ? 1 : 2]
      const temp = 22 + 7 * Math.sin(((h - 9) / 24) * 2 * Math.PI) - (dia === 'amanha' ? 1.5 : 0) - (chance >= 60 ? 3 : 0)
      horas.push({ data, dia, hora: h, temperatura: Math.round(temp * 10) / 10, chance, mm, codigo, icone: icones[codigo]?.[h >= 6 && h < 18 ? 0 : 1] ?? 'nuvem' })
    }
  }
  const dSem = ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb']
  const base = new Date(`${hoje}T12:00:00Z`)
  const prev: [number, number, number, number, number, IconeClima, string][] = [
    [95, 30, 19, 90, 10.6, 'trovoada', 'Trovoada'], [63, 27, 18, 75, 2.9, 'chuva', 'Chuva moderada'], [2, 30, 19, 10, 0, 'sol-nuvem', 'Parcialmente nublado'],
    [3, 28, 19, 20, 0.2, 'nuvem', 'Nublado'], [80, 26, 17, 65, 5.5, 'chuva', 'Pancadas de chuva fracas'], [0, 31, 20, 0, 0, 'sol', 'Céu limpo'], [1, 31, 20, 5, 0, 'sol', 'Poucas nuvens'],
  ]
  const dias = prev.map(([codigo, max, min, chance, mm, icone, descricao], i) => {
    const d = new Date(base.getTime() + i * 24 * H * 1000)
    return { data: d.toISOString().slice(0, 10), dia_semana: dSem[d.getUTCDay()], max, min, chance, mm, codigo, icone, descricao }
  })
  const agoraH = horas.find((x) => x.dia === 'hoje' && x.hora === hora)!
  const deDia = hora >= 6 && hora < 18
  const velho = modoClima === 'velho'
  return {
    cidade: { nome: cid.nome, admin1: cid.admin1 }, timezone: tz, utc_offset: tz === 'America/Manaus' ? -14400 : -10800,
    atualizado_em: Math.floor(agora / 1000 - (velho ? 5 * H + 1260 : 12 * 60)), desatualizado: velho,
    atual: { temperatura: agoraH.temperatura ?? 24, codigo: agoraH.codigo, descricao: DESCRICAO_WMO[agoraH.codigo ?? 3] ?? 'Nublado',
      icone: agoraH.icone, mm: agoraH.mm, de_dia: deDia },
    horas, dias, fonte: 'Open-Meteo',
  }
}

function responderClimaMock(rota: string, params: URLSearchParams): unknown {
  if (rota === '/api/clima') {
    if (!config.cidade_clima) return { cidade: null, timezone: 'America/Sao_Paulo', utc_offset: -10800, atualizado_em: null, desatualizado: false, atual: null, horas: [], dias: [] }
    if (modoClima === 'erro') throw new ErroApi(503, `Sem internet agora e ainda não há previsão guardada para ${config.cidade_clima.nome}. O app tenta de novo sozinho daqui a pouco.`)
    return climaExemplo()
  }
  if (rota === '/api/clima/cidades') {
    const t = semAcento((params.get('q') || '').trim())
    if (t.length < 2) return []
    if (modoClima === 'erro') throw new ErroApi(503, 'Sem internet agora: não deu para buscar as cidades. Tente de novo daqui a pouco.')
    return structuredClone(CIDADES_EXEMPLO.filter((c) => semAcento(c.nome).includes(t)).slice(0, 8))
  }
  return undefined
}

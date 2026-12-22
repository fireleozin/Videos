// Dados de exemplo da Música (?mock=1): biblioteca, busca, trecho para ouvir e download simulado.
import { ErroApi } from './client'
import type { AudioExtraido, BibliotecaMusica, Faixa, ResultadoBusca } from './musica'

const AGORA = Math.floor(Date.now() / 1000)
const espera = (ms: number) => new Promise((r) => setTimeout(r, ms))

/** Um "click track" curto gerado aqui mesmo (WAV em memória): dá para apertar o play na demonstração. */
const somDemo = new Map<string, string>()
function urlSom(chave = ''): string {
  const pronto = somDemo.get(chave)
  if (pronto) return pronto
  const sr = 22050, seg = 6, n = sr * seg
  const buf = new ArrayBuffer(44 + n * 2)
  const v = new DataView(buf)
  const txt = (o: number, s: string) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)) }
  txt(0, 'RIFF'); v.setUint32(4, 36 + n * 2, true); txt(8, 'WAVE'); txt(12, 'fmt ')
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, sr, true)
  v.setUint32(28, sr * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); txt(36, 'data'); v.setUint32(40, n * 2, true)
  const per = 60 / 118
  for (let i = 0; i < n; i++) {
    const t = i / sr, f = t % per
    const kick = Math.sin(2 * Math.PI * 55 * t) * Math.exp(-18 * f)
    const pad = 0.12 * Math.sin(2 * Math.PI * 220 * t) * (0.6 + 0.4 * Math.sin(2 * Math.PI * 0.3 * t))
    v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, 0.7 * kick + pad)) * 32767 * 0.6, true)
  }
  const url = URL.createObjectURL(new Blob([buf], { type: 'audio/wav' }))
  somDemo.set(chave, url)
  return url
}

const faixa = (f: Partial<Faixa> & Pick<Faixa, 'id' | 'titulo' | 'origem'>): Faixa => ({
  autor: '', url_origem: '', duracao: 180, arquivo_url: null, nome_arquivo: `${f.id}.m4a`, tamanho: 3_400_000, bpm: 120,
  confianca: 0.9, estado: 'pronto', progresso: null, erro: '', criado: AGORA - 3600, risco: f.origem === 'youtube',
  miniatura_url: null, ...f,
})

const NOVO_CLIENTE = (() => { try { return new URLSearchParams(window.location.search).get('cenario') === 'novo-cliente' } catch { return false } })()

const estado = {
  aviso: new Set<string>(),
  faixas: [
    faixa({ id: 'yt_Q8n3kd9Pq1A', origem: 'youtube', titulo: NOVO_CLIENTE ? 'Funk animado (instrumental)' : 'Funk do motorista (instrumental)', autor: 'Batidas BR', bpm: 130, duracao: 196, criado: AGORA - 600 }),
    faixa({ id: 'lv_9f2c1d0a7b3e', origem: 'livre', titulo: 'Pixabay - Lofi Estrada', autor: '', bpm: 84, duracao: 142, criado: AGORA - 86400 }),
    faixa({ id: 'lv_1a2b3c4d5e6f', origem: 'livre', titulo: 'Biblioteca YouTube - Morning Drive', bpm: 118, duracao: 165, criado: AGORA - 2 * 86400 }),
    faixa({ id: 'lv_77aa88bb99cc', origem: 'livre', titulo: 'Piano calmo (ambiente)', bpm: 71, confianca: 0.12, duracao: 210, criado: AGORA - 3 * 86400 }),
  ] as (Faixa & { _ate?: number })[],
}

const RESULTADOS: ResultadoBusca[] = [
  ['dQw1x2c3v4b', 'Phonk Brasileiro 2026 (sem copyright?) — versão estendida', 'DriftKing', 213],
  ['aS9dF8gH7jK', 'Beat de funk para vlog de carro', 'Produtor Zé', 158],
  ['zX1cV2bN3mQ', 'Lofi para dirigir à noite — 1 hora', 'Lofi Rodovia', 3612],
  ['pO9iU8yT7rE', 'Música animada para vídeos de Uber', 'Trilhas Livres', 124],
  ['lK2jH3gF4dS', 'Trap instrumental pesado', 'Beatmaker 22', 187],
].map(([id, titulo, autor, dur]) => ({
  video_id: String(id), titulo: String(titulo), autor: String(autor), duracao: Number(dur), url: `https://www.youtube.com/watch?v=${id}`,
  miniatura_url: null, baixada: false, longa: Number(dur) > 1200, ao_vivo: false,
}))

function publico(canal: string): BibliotecaMusica {
  const agora = Date.now()
  for (const f of estado.faixas) {
    if (f.estado === 'baixando' && f._ate) {
      const p = 1 - (f._ate - agora) / 6000
      if (p >= 1) { f.estado = 'pronto'; f.progresso = null; f.bpm = 126; delete f._ate } else f.progresso = Math.max(0.05, p * 0.9)
    }
    f.arquivo_url = f.estado === 'pronto' ? urlSom(f.id) : null
  }
  return {
    faixas: structuredClone(estado.faixas.map(({ _ate, ...f }) => f)).sort((a, b) => b.criado - a.criado),
    aviso_aceito: estado.aviso.has(canal), canal, baixando: estado.faixas.filter((f) => f.estado === 'baixando').length,
    fontes_livres: [
      { id: 'yt_audio_library', nome: 'Biblioteca de Áudio do YouTube', url: 'https://www.youtube.com/audiolibrary',
        descricao: 'Grátis para usar em vídeos do YouTube, sem strike. Algumas pedem crédito na descrição (aparece o ícone de atribuição ao lado da faixa).',
        passos: ['Abra o YouTube Studio, com a conta do canal aberta › Biblioteca de áudio.', 'Filtre por gênero, humor ou duração e clique em Baixar.',
          'Mova o arquivo baixado para a pasta Músicas livres do app (botão Abrir pasta).', 'Se a faixa pedir atribuição, copie o texto de crédito para a descrição do vídeo.'] },
      { id: 'pixabay_music', nome: 'Pixabay Music', url: 'https://pixabay.com/music/',
        descricao: 'Músicas livres de royalties para uso comercial, sem precisar dar crédito. Vale para TikTok, Reels, Shorts e YouTube.',
        passos: ['Abra pixabay.com/music e procure pelo clima (ex.: "upbeat", "lofi", "funk").', 'Clique em Download (precisa de conta grátis).',
          'Mova o arquivo para a pasta Músicas livres do app.', 'Guarde o nome do autor: se alguém reclamar, o certificado fica na página da faixa.'] },
    ],
    pastas: { livres: 'D:\\CortesApp\\app\\dados\\musicas\\livres', youtube: 'D:\\CortesApp\\app\\dados\\musicas\\youtube', audios: 'D:\\CortesApp\\app\\dados\\musicas\\audios' },
    config: { musica_cortes: false, musica_edicao: false, musica_arquivo: '', musica_pasta: '', musica_lu_abaixo_voz: 18 },
  }
}

export async function responderMockMusica(metodo: string, caminho: string, corpo?: unknown): Promise<unknown> {
  await espera(150 + Math.random() * 150)
  const [rota, qs] = caminho.split('?')
  const params = new URLSearchParams(qs || '')
  const d = (corpo ?? {}) as Record<string, unknown>
  if (rota === '/api/musica' && metodo === 'GET') return publico(params.get('canal') || 'danilo')
  if (rota === '/api/musica/aviso') { estado.aviso.add(String(d.canal || 'danilo')); return { ok: true } }
  if (rota === '/api/musica/buscar') {
    const q = (params.get('q') || '').trim()
    if (q.length < 2) throw new ErroApi(400, 'Escreva o nome da música (pelo menos 2 letras).')
    await espera(700)
    const baixadas = new Set(estado.faixas.map((f) => f.id))
    return { resultados: RESULTADOS.map((r) => ({ ...r, baixada: baixadas.has(`yt_${r.video_id}`) })) }
  }
  if (rota === '/api/musica/previa') { await espera(1500); return { url: urlSom(`previa_${d.video_id}`), segundos: 20 } }
  if (rota === '/api/musica/baixar') {
    if (!estado.aviso.has(String(d.canal || 'danilo'))) throw new ErroApi(409, 'Leia o aviso sobre direitos autorais e clique em "Entendi" antes de baixar.')
    if (Number(d.duracao) > 1200) throw new ErroApi(400, 'Essa faixa passa de 20 minutos (mix ou live). Escolha a música sozinha.')
    const id = `yt_${d.video_id}`
    if (!estado.faixas.some((f) => f.id === id))
      estado.faixas.push({ ...faixa({ id, origem: 'youtube', titulo: String(d.titulo || ''), autor: String(d.autor || ''), duracao: Number(d.duracao) || null }),
        estado: 'baixando', progresso: 0.05, bpm: null, criado: Math.floor(Date.now() / 1000), _ate: Date.now() + 6000 })
    return { id }
  }
  if (rota === '/api/musica/abrir_pasta') return { ok: true, caminho: publico('danilo').pastas[(d.qual as 'livres') || 'livres'] }
  if (rota === '/api/musica/extrair_audio') {
    await espera(900)
    const nome = `${d.item_id ? `18h00_${d.item_id}_corte` : `${d.lote}_${d.video}`}.mp3`
    const r: AudioExtraido = { nome, caminho: `D:\\CortesApp\\app\\dados\\musicas\\audios\\${nome}`, tamanho: 1_250_000, url: urlSom(nome) }
    return r
  }
  const m = rota.match(/^\/api\/musica\/([\w-]+)$/)
  if (m && metodo === 'DELETE') {
    const antes = estado.faixas.length
    estado.faixas = estado.faixas.filter((f) => f.id !== m[1])
    if (estado.faixas.length === antes) throw new ErroApi(404, 'Música não encontrada.')
    return { ok: true }
  }
  throw new ErroApi(404, 'Não encontrado.')
}

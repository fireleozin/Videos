// Dados de exemplo da tela Voz (?mock=1): sem motor Python, sem ElevenLabs de verdade.
import { ErroApi } from './client'
import type { EstadoEleven, EstadoMotores, EstadoVoiceStudio, EstadoVoiceStudioApp, ModeloVoiceStudio, MotorVoiceStudio, ItemRegistro, NovaGeracao, PerfilVoz, PreferenciasVoz, TarefaVoz, TelaVoz } from './voz'

const AGORA = Date.now() / 1000
const espera = (ms: number) => new Promise((r) => setTimeout(r, ms))
const CONSENT = 'Esta voz é minha ou tenho autorização por escrito da pessoa'

// tom curtinho gerado na hora (para o player ter o que tocar)
function tom(f = 180, s = 1.2): string {
  const sr = 8000, n = Math.floor(sr * s)
  const buf = new ArrayBuffer(44 + n * 2), v = new DataView(buf)
  const w = (o: number, t: string) => [...t].forEach((c, i) => v.setUint8(o + i, c.charCodeAt(0)))
  w(0, 'RIFF'); v.setUint32(4, 36 + n * 2, true); w(8, 'WAVE'); w(12, 'fmt '); v.setUint32(16, 16, true)
  v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, sr, true); v.setUint32(28, sr * 2, true)
  v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, 'data'); v.setUint32(40, n * 2, true)
  for (let i = 0; i < n; i++) v.setInt16(44 + i * 2, Math.sin((2 * Math.PI * f * i) / sr) * 6000 * Math.min(1, (n - i) / 800), true)
  return URL.createObjectURL(new Blob([buf], { type: 'audio/wav' }))
}

let prefs: PreferenciasVoz = { provedor: 'local', motor: 'chatterbox', formato: 'm4a', velocidade: 1 }
const motores: EstadoMotores = {
  motores: [
    { id: 'chatterbox', nome: 'Chatterbox Multilingual', autor: 'Resemble AI', licenca: 'MIT (código e modelo)', tamanho_gb: 4.7, baixar_gb: 3.0,
      descricao: 'A voz mais parecida com a original no teste, e fala o texto certinho.', monetizado: true, exemplo_url: null, exemplo_estado: null,
      velocidade: 'Médio: uns 3 a 5 s de espera para cada 1 s de fala num PC comum.',
      nota: "Põe uma marca d'água inaudível (Perth) no áudio, que identifica fala feita por IA.", ram_gb: null,
      precisa_texto_ref: false, instalado: true, ocupado_gb: 4.6, rtf: 3.1 },
    { id: 'voxcpm2', nome: 'VoxCPM2', autor: 'OpenBMB', licenca: 'Apache-2.0 (código e modelo)', tamanho_gb: 7.2, baixar_gb: 5.0,
      descricao: 'Som limpo (48 kHz) e voz parecida; às vezes pula ou troca uma palavra, então o app confere.', monetizado: true, exemplo_url: null, exemplo_estado: null,
      velocidade: 'Mais pesado: leva uns 4 min para carregar e uns 4 a 8 s para cada 1 s de fala.',
      nota: 'Precisa de uns 8 GB de memória (RAM) livres enquanto fala: feche o render e outros programas pesados.', ram_gb: 8,
      precisa_texto_ref: false, instalado: true, ocupado_gb: 7.1, rtf: null },
  ],
  padrao: 'chatterbox',
  instalacao: { rodando: false, motor: null, etapa: '', progresso: 0, erro: null },
  livre_gb: 612,
  uv: true,
  pasta: 'D:\\CortesApp\\app\\dados\\voz\\motor',
}
const NOVO_CLIENTE = (() => { try { return new URLSearchParams(window.location.search).get('cenario') === 'novo-cliente' } catch { return false } })()

const perfis: PerfilVoz[] = [
  { id: 'a1b2c3d4e5f6', nome: 'Danilo', criado: AGORA - 86400 * 2, duracao: 18.4, transcrevendo: false, elevenlabs: false, voicestudio: false, aviso: null,
    ref_texto: 'Precisava vir pra casa, e aí, será que ia chover ou não chover? Eu pensei que ia chover, mas não foi não.',
    consentimento: { texto: CONSENT, marcado: true, em: '2026-12-13 21:04:11' }, audio_url: '' },
]
const MOTORES_VS: MotorVoiceStudio[] = [
  { id: 'eleven_multilingual_v2', nome: 'O modelo ativo no VoiceStudio', licenca: 'o motor que estiver ativo no VoiceStudio (licença desconhecida)', comercial: null, clona: true },
  { id: 'omnivoice', nome: 'VoiceStudio (OmniVoice)', licenca: 'CC-BY-NC 4.0 (só uso não comercial)', comercial: false, clona: true },
  { id: 'voxcpm2', nome: 'VoxCPM2', licenca: 'Apache-2.0', comercial: true, clona: true },
]
const licencaVS = (id: string) => { const m = MOTORES_VS.find((x) => x.id === id); return { texto: m?.licenca ?? 'desconhecida', comercial: m ? m.comercial : null } }
let vs: EstadoVoiceStudio = { url: 'http://127.0.0.1:3900', configurado: false, tem_chave: false, chave_mascarada: '', ok: null, local: true, motor: '', gerenciado: false,
  pagina_download: 'https://github.com/debpalash/VoiceStudio/releases/latest',
  aviso_padrao: 'O modelo padrão do VoiceStudio (OmniVoice) é só para uso NÃO comercial: não use em vídeo monetizado. Escolha no VoiceStudio um modelo com licença comercial.' }
let vsApp: EstadoVoiceStudioApp = { instalado: false, instalacao: { rodando: false, etapa: '', progresso: 0, erro: null }, ligado: false, iniciando: false,
  erro: null, porta: null, tag: 'v0.6.1', tamanho_gb: 5, gpu: false, dispositivo: null, pasta: 'D:\\CortesApp\\app\\dados\\voz\\voicestudio' }
const MODELOS_VS: ModeloVoiceStudio[] = [
  { repo_id: 'k2-fsa/OmniVoice', nome: 'VoiceStudio (OmniVoice)', instalado: true, suportado: true, tamanho_gb: 3.3, licenca: 'CC-BY-NC 4.0 (só uso não comercial)', comercial: false },
  { repo_id: 'openbmb/VoxCPM2', nome: 'VoxCPM2', instalado: false, suportado: true, tamanho_gb: 5, licenca: 'Apache-2.0', comercial: true },
]
let eleven: EstadoEleven = {
  tem_chave: false, chave_mascarada: '', chave_ok: null, logado: false, login_desde: null, mcp_clona: null, login_disponivel: true,
  pagina_chaves: 'https://elevenlabs.io/app/settings/api-keys', pagina_vozes: 'https://elevenlabs.io/app/voice-lab',
  modelo: 'eleven_multilingual_v2', confirmar_acima: 1000, limite_texto: 5000,
}
const tarefas: TarefaVoz[] = [
  { id: 't0', estado: 'pronto', criado: AGORA - 3600, perfil: 'a1b2c3d4e5f6', perfil_nome: 'Danilo', provedor: 'local', motor: 'chatterbox',
    texto: 'Fala rapaziada! Hoje rodei oitenta e seis quilômetros em cinco horas e fiz trezentos e quarenta reais.', velocidade: 1,
    formato: 'm4a', lote: null, progresso: 1, mensagem: 'Pronto', arquivo: 'D:\\CortesApp\\downloads\\Voz clonada\\voz_danilo_20261215-101500.m4a',
    url: null, duracao: 9.8, erro: null, via: null, licenca: null, semente: 7, conferencia: { wer: 0, faltou: [], sobrou: [], ouvido: '', aviso: false } },
]
const registro: ItemRegistro[] = [
  { em: '2026-12-15 10:15:00', acao: 'gerado', nome: 'Danilo', provedor: 'local', motor: 'chatterbox', caracteres: 104,
    texto: tarefas[0].texto, arquivo: tarefas[0].arquivo ?? '', duracao: 9.8 },
  { em: '2026-12-13 21:04:11', acao: 'perfil_criado', nome: 'Danilo' },
]
// 1.7.2: instalação nova não tem a voz de ninguém
if (NOVO_CLIENTE) { perfis.splice(0); tarefas.splice(0); registro.splice(0) }

function avancar() {
  for (const t of tarefas) {
    if (t.estado === 'na_fila') { t.estado = 'gerando'; t.mensagem = 'Carregando o modelo de voz (leva ~1 min)'; t.progresso = 0.06 }
    else if (t.estado === 'gerando') {
      t.progresso = Math.min(1, t.progresso + 0.18)
      t.mensagem = t.progresso < 0.95 ? `Falando a frase ${Math.ceil(t.progresso * 3)} de 3` : 'Ajustando o volume'
      if (t.progresso >= 1) {
        Object.assign(t, { estado: 'pronto', mensagem: 'Pronto', duracao: Math.max(2, t.texto.length / 14),
          url: tom(170), arquivo: `D:\\CortesApp\\downloads\\Voz clonada\\voz_danilo_${t.id}.${t.formato}`, via: t.provedor === 'elevenlabs' ? 'chave' : null,
          conferencia: t.motor === 'voxcpm2' && t.semente === 7
            ? { wer: 0.13, faltou: ['bora que'], sobrou: ['eu'], ouvido: '', aviso: true }
            : { wer: 0, faltou: [], sobrou: [], ouvido: '', aviso: false } })
        registro.unshift({ em: new Date().toISOString().slice(0, 19).replace('T', ' '), acao: 'gerado', nome: t.perfil_nome, provedor: t.provedor,
          motor: t.motor, texto: t.texto, caracteres: t.texto.length, arquivo: t.arquivo ?? '', duracao: t.duracao ?? 0 })
      }
    }
  }
  if (vsApp.instalacao.rodando) {
    const pr = Math.min(1, vsApp.instalacao.progresso + 0.2)
    vsApp.instalacao = { ...vsApp.instalacao, progresso: pr, etapa: pr < 0.15 ? 'Baixando o VoiceStudio' : 'Instalando o motor do VoiceStudio (PyTorch e bibliotecas, ~4 GB)' }
    if (pr >= 1) { vsApp = { ...vsApp, instalado: true, instalacao: { rodando: false, etapa: 'Pronto', progresso: 1, erro: null } }; vs = { ...vs, configurado: true, gerenciado: true } }
  }
  if (motores.instalacao.rodando) {
    motores.instalacao.progresso = Math.min(1, motores.instalacao.progresso + 0.12)
    motores.instalacao.etapa = motores.instalacao.progresso < 0.45 ? 'Baixando as bibliotecas (PyTorch e o modelo, ~1,5 GB)' : 'Baixando o modelo de voz (~2,9 GB)'
    if (motores.instalacao.progresso >= 1) {
      const m = motores.motores.find((x) => x.id === motores.instalacao.motor)
      if (m) { m.instalado = true; m.ocupado_gb = m.tamanho_gb }
      motores.instalacao = { rodando: false, motor: null, etapa: 'Pronto', progresso: 1, erro: null }
    }
  }
}

const tela = (): TelaVoz => ({
  consentimento: CONSENT,
  aviso_descricao: 'Aviso: conteúdo gerado/alterado por IA (narração com a voz do criador clonada por IA).',
  preferencias: { ...prefs }, motor: { ...structuredClone(motores), motores: motores.motores.map((m, i) => ({ ...m, exemplo_url: m.id === 'chatterbox' ? tom(200 + 60 * i, 2) : null })) }, perfis: perfis.map((p) => ({ ...p, audio_url: p.audio_url || tom(150, 2) })),
  tarefas: structuredClone(tarefas), elevenlabs: { ...eleven }, voicestudio: { ...vs }, voicestudio_app: structuredClone(vsApp),
  limites: { texto: 5000, ref_min: 6, ref_max: 30, vel_min: 0.8, vel_max: 1.25, upload_mb: 60 },
})

export async function criarPerfilMock(arquivo: File, nome: string, consentimento: boolean): Promise<PerfilVoz> {
  await espera(700)
  if (!consentimento) throw new ErroApi(403, `Para criar uma voz, marque: "${CONSENT}".`)
  const p: PerfilVoz = { id: Math.random().toString(16).slice(2, 14), nome: nome || 'Minha voz', criado: Date.now() / 1000, duracao: 14.2,
    ref_texto: '', transcrevendo: true, elevenlabs: false, voicestudio: false, aviso: null, consentimento: { texto: CONSENT, marcado: true, em: 'agora' },
    audio_url: URL.createObjectURL(arquivo) }
  perfis.unshift(p)
  setTimeout(() => { p.transcrevendo = false; p.ref_texto = 'Texto de exemplo do que foi falado na gravação.' }, 2500)
  return { ...p }
}

export async function responderMockVoz(metodo: string, caminho: string, corpo?: unknown): Promise<unknown> {
  await espera(120 + Math.random() * 150)
  avancar()
  const [rota] = caminho.split('?')
  const c = (corpo ?? {}) as Record<string, unknown>
  let r: RegExpMatchArray | null
  if (rota === '/api/voz') return tela()
  if (rota === '/api/voz/preferencias') { prefs = { ...prefs, ...(c as Partial<PreferenciasVoz>) }; return { ...prefs } }
  if (rota === '/api/voz/motor') return structuredClone(motores)
  if (rota === '/api/voz/vcredist' || rota === '/api/voz/vcredist/instalar') {
    return { windows: true, falta: false, faltando: [], tamanho_mb: 25, explicacao: '', sem_ele: '', rodando: false, etapa: '', erro: null, reiniciar: false }
  }
  if ((r = rota.match(/^\/api\/voz\/exemplo\/([^/]+)$/)) && metodo === 'POST') {
    const m = motores.motores.find((x) => x.id === decodeURIComponent(r![1]))
    if (!m?.instalado) throw new ErroApi(409, 'O exemplo fica disponível depois de instalar o modelo.')
    m.exemplo_estado = 'gerando'
    setTimeout(() => { m.exemplo_estado = null }, 2500)
    return { estado: 'gerando' }
  }
  if ((r = rota.match(/^\/api\/voz\/motor\/([^/]+)\/instalar$/))) {
    motores.instalacao = { rodando: true, motor: decodeURIComponent(r[1]), etapa: 'Preparando o Python do modelo', progresso: 0.03, erro: null }
    return structuredClone(motores)
  }
  if ((r = rota.match(/^\/api\/voz\/motor\/([^/]+)$/)) && metodo === 'DELETE') {
    const m = motores.motores.find((x) => x.id === decodeURIComponent(r![1]))
    if (m) { m.instalado = false; m.ocupado_gb = 0 }
    return structuredClone(motores)
  }
  if (rota === '/api/voz/perfis') return tela().perfis
  if ((r = rota.match(/^\/api\/voz\/perfis\/([^/]+)\/elevenlabs$/))) {
    if (!eleven.tem_chave && !eleven.logado) throw new ErroApi(400, 'Entre com a ElevenLabs ou adicione sua chave de API primeiro.')
    if (!eleven.tem_chave) throw new ErroApi(400, 'Para clonar pela conta logada, adicione também sua chave de API (a ElevenLabs ainda não deixa clonar só com o login). Depois disso o app continua gerando a fala pelo login.')
    const p = perfis.find((x) => x.id === decodeURIComponent(r![1]))
    if (p) p.elevenlabs = true
    return { ...p, via: 'chave' }
  }
  if ((r = rota.match(/^\/api\/voz\/perfis\/([^/]+)$/))) {
    const i = perfis.findIndex((x) => x.id === decodeURIComponent(r![1]))
    if (i < 0) throw new ErroApi(404, 'Perfil de voz não encontrado.')
    if (metodo === 'DELETE') { perfis.splice(i, 1); registro.unshift({ em: 'agora', acao: 'perfil_apagado' }); return { ok: true, aviso: null } }
    Object.assign(perfis[i], c)
    if ('elevenlabs_voice_id' in c) perfis[i].elevenlabs = !!c.elevenlabs_voice_id
    return { ...perfis[i] }
  }
  if (rota === '/api/voz/estimar') {
    const n = String(c.texto ?? '').trim().length
    const fala = n / 14
    if (c.provedor === 'voicestudio') { const l = licencaVS(String(c.motor || vs.motor)); return { caracteres: n, fala_s: +fala.toFixed(1), licenca: l.texto, comercial: l.comercial } }
    return c.provedor === 'elevenlabs' ? { caracteres: n, fala_s: +fala.toFixed(1), creditos: n, confirmar: n > 1000 }
      : { caracteres: n, fala_s: +fala.toFixed(1), tempo_s: Math.round(fala * (prefs.motor === 'voxcpm2' ? 6 : 3.1) + (prefs.motor === 'voxcpm2' ? 260 : 50)) }
  }
  if (rota === '/api/voz/gerar') {
    const d = c as unknown as NovaGeracao
    const p = perfis.find((x) => x.id === d.perfil)
    if (!p) throw new ErroApi(404, 'Perfil de voz não encontrado.')
    if (!d.texto?.trim()) throw new ErroApi(400, 'Escreva o texto que a voz vai falar.')
    if (d.provedor === 'elevenlabs') {
      if (!eleven.tem_chave && !eleven.logado) throw new ErroApi(400, 'Entre com a ElevenLabs ou adicione sua chave de API primeiro.')
      if (!p.elevenlabs) throw new ErroApi(409, 'Essa voz ainda não foi criada na ElevenLabs. Clique em "Criar na ElevenLabs" no perfil.')
      if (d.texto.length > 1000 && !d.confirmado) throw new ErroApi(402, `Esse texto gasta ~${d.texto.length} créditos da ElevenLabs. Confirme para continuar.`)
    } else if (d.provedor === 'voicestudio') {
      if (!vs.configurado) throw new ErroApi(400, 'Conecte o VoiceStudio primeiro (seção "Onde gerar").')
      const l = licencaVS(d.motor_vs ?? vs.motor)
      if (l.comercial !== true && !d.ciente_licenca)
        throw new ErroApi(428, `${l.comercial === false ? 'Esse modelo do VoiceStudio é só para uso NÃO comercial' : 'Não sei a licença desse modelo do VoiceStudio'} (${l.texto}): não use em vídeo monetizado. Confirme para continuar.`)
    } else if (!motores.motores.find((m) => m.id === (d.motor ?? prefs.motor))?.instalado) {
      throw new ErroApi(409, 'O modelo ainda não está instalado. Instale na seção "Modelo de voz".')
    }
    const t: TarefaVoz = { id: Math.random().toString(16).slice(2, 12), estado: 'na_fila', criado: Date.now() / 1000, perfil: p.id, perfil_nome: p.nome,
      provedor: d.provedor, motor: d.provedor === 'local' ? (d.motor ?? prefs.motor) : d.provedor === 'voicestudio' ? (d.motor_vs ?? vs.motor) : 'elevenlabs', texto: d.texto, velocidade: d.velocidade,
      formato: d.formato, lote: d.destino.startsWith('lote:') ? d.destino.slice(5) : null, progresso: 0, mensagem: 'Na fila', arquivo: null,
      url: null, duracao: null, erro: null, via: null, semente: d.semente ?? 7, conferencia: null,
      licenca: d.provedor === 'voicestudio' ? { texto: licencaVS(d.motor_vs ?? vs.motor).texto, comercial: licencaVS(d.motor_vs ?? vs.motor).comercial,
        aviso: licencaVS(d.motor_vs ?? vs.motor).comercial === true ? null : 'Modelo sem licença comercial: não use esta fala em vídeo monetizado.' } : null }
    tarefas.unshift(t)
    return { ...t }
  }
  if (rota === '/api/voz/tarefas') return structuredClone(tarefas)
  if ((r = rota.match(/^\/api\/voz\/tarefas\/([^/]+)\/cancelar$/))) {
    const t = tarefas.find((x) => x.id === r![1])
    if (t && (t.estado === 'na_fila' || t.estado === 'gerando')) Object.assign(t, { estado: 'cancelado', mensagem: 'Cancelado' })
    return { ...t }
  }
  if (metodo === 'DELETE' && (r = rota.match(/^\/api\/voz\/tarefas\/([^/]+)$/))) {
    const k = tarefas.findIndex((x) => x.id === r![1])
    if (k >= 0) tarefas.splice(k, 1)
    return { ok: true }
  }
  if (rota === '/api/voz/narracao') return { ok: true, caminho: c.arquivo, narracao_disponivel: true,
    como: 'No Estúdio, escolha "Edição completa", depois "Narração por cima", e use este arquivo como narração. O aviso de IA entra sozinho na descrição.' }
  if (rota === '/api/voz/mostrar') return { ok: true, caminho: c.arquivo }
  if (rota === '/api/voz/registro') return structuredClone(registro)
  if (rota === '/api/voz/voicestudio/app') {
    if (metodo === 'DELETE') { vsApp = { ...vsApp, instalado: false, ligado: false }; vs = { ...vs, configurado: false, gerenciado: false } }
    return structuredClone(vsApp)
  }
  if (rota === '/api/voz/voicestudio/app/instalar') { vsApp.instalacao = { rodando: true, etapa: 'Baixando o VoiceStudio', progresso: 0.03, erro: null }; return structuredClone(vsApp) }
  if (rota === '/api/voz/voicestudio/app/ligar') { vsApp = { ...vsApp, ligado: true, dispositivo: 'cpu', porta: 51234 }; return structuredClone(vsApp) }
  if (rota === '/api/voz/voicestudio/app/desligar') { vsApp = { ...vsApp, ligado: false, porta: null }; return structuredClone(vsApp) }
  if (rota === '/api/voz/voicestudio/modelos') return { modelos: structuredClone(MODELOS_VS), progresso: {} }
  if (rota === '/api/voz/voicestudio/modelos/instalar') {
    const b = c as { repo_id: string; aceito: boolean }
    if (b.repo_id === 'openbmb/VoxCPM2' && !b.aceito) throw new ErroApi(428, 'Esse modelo pede para aceitar a licença dele (Apache-2.0). Confirme para continuar.')
    const m = MODELOS_VS.find((x) => x.repo_id === b.repo_id); if (m) m.instalado = true
    return { ok: true }
  }
  if (rota === '/api/voz/voicestudio') {
    if (metodo === 'DELETE') { vs = { ...vs, configurado: false, tem_chave: false, chave_mascarada: '', ok: null, motor: '' }; return { ...vs } }
    if (metodo === 'PUT') {
      if (c.url !== undefined) vs = { ...vs, url: String(c.url || 'http://127.0.0.1:3900'), configurado: true, ok: null }
      if (c.chave !== undefined) vs = { ...vs, tem_chave: !!c.chave, chave_mascarada: c.chave ? `${String(c.chave).slice(0, 3)}…${String(c.chave).slice(-4)}` : '' }
      if (c.motor !== undefined) vs = { ...vs, motor: String(c.motor) }
    }
    return { ...vs }
  }
  if (rota === '/api/voz/voicestudio/testar') {
    vs = { ...vs, ok: true, configurado: true, motor: vs.motor || 'omnivoice' }
    return { ...vs, motores: structuredClone(MOTORES_VS), vozes: [{ voice_id: 'default', nome: 'Padrão', tipo: 'premade' }] }
  }
  if (rota === '/api/voz/elevenlabs') return { ...eleven }
  if (rota === '/api/voz/elevenlabs/chave') {
    if (metodo === 'DELETE') { eleven = { ...eleven, tem_chave: false, chave_mascarada: '', chave_ok: null }; return { ...eleven } }
    const k = String(c.chave ?? '').trim()
    if (k.length < 20) throw new ErroApi(400, 'Essa chave não parece uma chave da ElevenLabs. Copie de novo em Perfil › API Keys (começa com sk_), sem espaços.')
    eleven = { ...eleven, tem_chave: true, chave_mascarada: `${k.slice(0, 3)}…${k.slice(-4)}`, chave_ok: null }
    return { ...eleven }
  }
  if (rota === '/api/voz/elevenlabs/testar') {
    eleven.chave_ok = true
    return { ...eleven, ok: true, conta: { plano: 'starter', usados: 4210, limite: 30000, restantes: 25790, renova_em: AGORA + 86400 * 12, pode_clonar: true } }
  }
  if (rota === '/api/voz/elevenlabs/vozes') return [{ voice_id: 'Abc123Danilo', nome: 'Danilo (criada no site)', tipo: 'cloned' }, { voice_id: 'Xyz789Pronta', nome: 'Rafael', tipo: 'premade' }]
  if (rota === '/api/voz/elevenlabs/saldo') return { plano: 'starter', usados: 4210, limite: 30000, restantes: 25790, renova_em: AGORA + 86400 * 12, pode_clonar: true }
  if (rota === '/api/voz/elevenlabs/entrar') {
    setTimeout(() => { eleven = { ...eleven, logado: true, login_desde: Date.now() / 1000, mcp_clona: false } }, 1500)
    return { url: 'about:blank' }
  }
  if (rota === '/api/voz/elevenlabs/sair') { eleven = { ...eleven, logado: false, login_desde: null, mcp_clona: null }; return { ...eleven } }
  if (rota === '/api/voz/elevenlabs/conferir_login') return { ...eleven, ferramentas: ['creative_generate_speech', 'creative_list_voices'] }
  throw new ErroApi(404, 'Não encontrado.')
}

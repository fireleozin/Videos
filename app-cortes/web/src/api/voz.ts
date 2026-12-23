// Clonar voz (1.6.0): perfis de voz com consentimento, modelo local grátis ou ElevenLabs (paga), fila de geração.
// Contrato em docs/API.md (seção Voz). No modo de demonstração (?mock=1) responde com dados de exemplo (vozMock.ts).
import { ErroApi, MOCK, enviarArquivo, pedirAoApp } from './client'

export type Provedor = 'local' | 'elevenlabs' | 'voicestudio'
export type Formato = 'wav' | 'm4a'

export interface MotorVoz {
  id: 'chatterbox' | 'voxcpm2'
  nome: string
  autor: string
  licenca: string
  tamanho_gb: number
  baixar_gb: number
  nota: string
  /** uma linha para o cartão */
  descricao: string
  /** velocidade esperada, em palavras */
  velocidade: string
  /** licença permite canal monetizado */
  monetizado: boolean
  /** memória livre necessária para gerar (null = modelo leve) */
  ram_gb: number | null
  /** "Ouvir exemplo": gerado NESTE PC depois de instalar, com a voz padrão do modelo (ninguém real) */
  exemplo_url: string | null
  /** "gerando" | "erro: ..." | null */
  exemplo_estado: string | null
  precisa_texto_ref: boolean
  instalado: boolean
  ocupado_gb: number
  /** segundos de processamento por segundo de fala, medido neste PC (null = ainda não mediu) */
  rtf: number | null
}

export interface EstadoMotores {
  motores: MotorVoz[]
  padrao: string
  instalacao: { rodando: boolean; motor: string | null; etapa: string; progresso: number; erro: string | null }
  livre_gb: number | null
  uv: boolean
  pasta: string
}

export interface PerfilVoz {
  id: string
  nome: string
  criado: number
  duracao: number
  ref_texto: string
  transcrevendo: boolean
  consentimento: { texto: string; marcado: boolean; em: string } | null
  /** a voz já foi criada na conta ElevenLabs */
  elevenlabs: boolean
  /** a voz já foi criada no VoiceStudio (o app cria sozinho na 1ª fala) */
  voicestudio: boolean
  aviso: string | null
  audio_url: string
}

export type EstadoTarefa = 'na_fila' | 'gerando' | 'pronto' | 'erro' | 'cancelado'

export interface TarefaVoz {
  id: string
  estado: EstadoTarefa
  criado: number
  perfil: string
  perfil_nome: string
  provedor: Provedor
  motor: string
  texto: string
  velocidade: number
  formato: Formato
  lote: string | null
  progresso: number
  mensagem: string
  arquivo: string | null
  url: string | null
  duracao: number | null
  erro: string | null
  /** ElevenLabs: gerou pela "chave" ou pelo "login" */
  via: 'chave' | 'login' | null
  semente: number
  /** VoiceStudio: licença do modelo usado (aviso quando não é comercial ou é desconhecida) */
  licenca: { texto: string; comercial: boolean | null; aviso: string | null } | null
  /** o Whisper ouviu a fala gerada e comparou com o texto (null = não deu para conferir) */
  conferencia: ConferenciaFala | null
}

export interface ConferenciaFala {
  /** fração de palavras diferentes (0 = igual) */
  wer: number
  faltou: string[]
  sobrou: string[]
  ouvido: string
  /** pulou/acrescentou palavras: ouvir antes de usar */
  aviso: boolean
}

export interface EstadoEleven {
  tem_chave: boolean
  chave_mascarada: string
  chave_ok: boolean | null
  logado: boolean
  login_desde: number | null
  /** o login (MCP) consegue clonar voz? null = ainda não conferido */
  mcp_clona: boolean | null
  login_disponivel: boolean
  pagina_chaves: string
  pagina_vozes: string
  modelo: string
  confirmar_acima: number
  limite_texto: number
}

export interface EstadoVoiceStudio {
  url: string
  configurado: boolean
  tem_chave: boolean
  chave_mascarada: string
  ok: boolean | null
  local: boolean
  /** id do modelo escolhido */
  motor: string
  pagina_download: string
  aviso_padrao: string
  /** VoiceStudio instalado e ligado pelo próprio app */
  gerenciado: boolean
}

export interface EstadoVoiceStudioApp {
  instalado: boolean
  instalacao: { rodando: boolean; etapa: string; progresso: number; erro: string | null }
  ligado: boolean
  iniciando: boolean
  erro: string | null
  porta: number | null
  tag: string
  tamanho_gb: number
  /** instalou com a placa de vídeo (ROCm, experimental) */
  gpu: boolean
  dispositivo: string | null
  pasta: string
}

export interface ModeloVoiceStudio {
  repo_id: string
  nome: string
  instalado: boolean
  suportado: boolean
  tamanho_gb: number | null
  licenca: string
  comercial: boolean | null
}

export interface MotorVoiceStudio {
  id: string
  nome: string
  licenca: string
  /** true = pode em canal monetizado; false = não comercial; null = desconhecida */
  comercial: boolean | null
  clona: boolean
}

export interface ContaEleven {
  plano: string
  usados: number
  limite: number
  restantes: number
  renova_em: number | null
  pode_clonar: boolean
}

export interface PreferenciasVoz {
  provedor: Provedor
  motor: MotorVoz['id']
  formato: Formato
  velocidade: number
}

export interface EstadoVcRedist {
  windows: boolean
  /** true = falta no Windows (precisa instalar antes do modelo de voz) */
  falta: boolean
  faltando: string[]
  tamanho_mb: number
  explicacao: string
  sem_ele: string
  rodando: boolean
  etapa: string
  erro: string | null
  /** instalado, mas o Windows recomenda reiniciar o PC */
  reiniciar: boolean
}

export interface TelaVoz {
  consentimento: string
  aviso_descricao: string
  preferencias: PreferenciasVoz
  motor: EstadoMotores
  perfis: PerfilVoz[]
  tarefas: TarefaVoz[]
  elevenlabs: EstadoEleven
  voicestudio: EstadoVoiceStudio
  voicestudio_app: EstadoVoiceStudioApp
  /** 1.6.1: componente da Microsoft exigido pelos modelos de voz no PC (único item que vai para o C:) */
  vcredist?: EstadoVcRedist
  limites: { texto: number; ref_min: number; ref_max: number; vel_min: number; vel_max: number; upload_mb: number }
}

export interface Estimativa {
  caracteres: number
  /** VoiceStudio: licença do modelo escolhido */
  licenca?: string
  comercial?: boolean | null
  fala_s: number
  tempo_s?: number
  creditos?: number
  confirmar?: boolean
}

export interface NovaGeracao {
  perfil: string
  texto: string
  provedor: Provedor
  motor?: string
  formato: Formato
  velocidade: number
  /** "downloads" ou "lote:<id>" */
  destino: string
  /** ElevenLabs: confirma o gasto de créditos de um texto longo */
  confirmado?: boolean
  /** "Gerar de novo": outra semente dá outra leitura do mesmo texto */
  semente?: number
  /** VoiceStudio: id do modelo (de /voicestudio/testar) */
  motor_vs?: string
  /** confirmou que NÃO vai usar em vídeo monetizado (modelo não comercial ou de licença desconhecida) */
  ciente_licenca?: boolean
}

export interface ItemRegistro {
  em: string
  acao: 'gerado' | 'perfil_criado' | 'perfil_apagado' | 'voz_criada_elevenlabs'
  nome?: string
  texto?: string
  provedor?: Provedor
  motor?: string
  arquivo?: string
  lote?: string | null
  duracao?: number
  caracteres?: number
}

function chamar<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  if (MOCK) return import('./vozMock').then((m) => m.responderMockVoz(metodo, caminho, corpo) as Promise<T>)
  return pedirAoApp<T>(metodo, caminho, corpo)
}

const id = encodeURIComponent

export const apiVoz = {
  tela: () => chamar<TelaVoz>('GET', '/api/voz'),
  preferencias: (p: Partial<PreferenciasVoz>) => chamar<PreferenciasVoz>('PUT', '/api/voz/preferencias', p),
  motores: () => chamar<EstadoMotores>('GET', '/api/voz/motor'),
  vcredist: () => chamar<EstadoVcRedist>('GET', '/api/voz/vcredist'),
  instalarVcRedist: () => chamar<EstadoVcRedist>('POST', '/api/voz/vcredist/instalar', { confirmo: true }),
  instalarMotor: (m: string) => chamar<EstadoMotores>('POST', `/api/voz/motor/${id(m)}/instalar`),
  gerarExemplo: (m: string) => chamar<{ estado: string }>('POST', `/api/voz/exemplo/${id(m)}`),
  removerMotor: (m: string) => chamar<EstadoMotores>('DELETE', `/api/voz/motor/${id(m)}`),

  perfis: () => chamar<PerfilVoz[]>('GET', '/api/voz/perfis'),
  /** A gravação vai com o consentimento marcado; sem ele o app recusa antes de guardar o áudio. */
  criarPerfil: (arquivo: File, nome: string, consentimento: boolean, p?: (x: number) => void) => {
    if (MOCK) {
      const promessa = import('./vozMock').then((m) => m.criarPerfilMock(arquivo, nome, consentimento))
      return { promessa, cancelar: () => {} }
    }
    return enviarArquivo('/api/voz/perfis', arquivo, p, { nome, consentimento: consentimento ? 'true' : 'false' }) as
      { promessa: Promise<PerfilVoz>; cancelar: () => void }
  },
  editarPerfil: (pid: string, d: { nome?: string; ref_texto?: string; elevenlabs_voice_id?: string }) => chamar<PerfilVoz>('PUT', `/api/voz/perfis/${id(pid)}`, d),
  apagarPerfil: (pid: string) => chamar<{ ok: boolean; aviso: string | null }>('DELETE', `/api/voz/perfis/${id(pid)}`),
  criarNaEleven: (pid: string) => chamar<PerfilVoz & { via: 'chave' | 'login' }>('POST', `/api/voz/perfis/${id(pid)}/elevenlabs`),

  estimar: (provedor: Provedor, motor: string, texto: string) => chamar<Estimativa>('POST', '/api/voz/estimar', { provedor, motor, texto }),
  gerar: (d: NovaGeracao) => chamar<TarefaVoz>('POST', '/api/voz/gerar', d),
  tarefas: () => chamar<TarefaVoz[]>('GET', '/api/voz/tarefas'),
  excluir: (tid: string) => chamar<{ ok: boolean }>('DELETE', `/api/voz/tarefas/${id(tid)}`),
  cancelar: (tid: string) => chamar<TarefaVoz>('POST', `/api/voz/tarefas/${id(tid)}/cancelar`),
  usarComoNarracao: (arquivo: string, lote?: string) =>
    chamar<{ ok: boolean; caminho: string; como: string; narracao_disponivel: boolean }>('POST', '/api/voz/narracao', { arquivo, lote }),
  mostrar: (arquivo: string) => chamar<{ ok: boolean; caminho: string }>('POST', '/api/voz/mostrar', { arquivo }),
  registro: () => chamar<ItemRegistro[]>('GET', '/api/voz/registro'),

  voicestudio: () => chamar<EstadoVoiceStudio>('GET', '/api/voz/voicestudio'),
  configurarVoiceStudio: (d: { url?: string; chave?: string; motor?: string }) => chamar<EstadoVoiceStudio>('PUT', '/api/voz/voicestudio', d),
  esquecerVoiceStudio: () => chamar<EstadoVoiceStudio>('DELETE', '/api/voz/voicestudio'),
  testarVoiceStudio: () =>
    chamar<EstadoVoiceStudio & { motores: MotorVoiceStudio[]; vozes: { voice_id: string; nome: string; tipo: string | null }[] }>('POST', '/api/voz/voicestudio/testar'),
  voicestudioApp: () => chamar<EstadoVoiceStudioApp>('GET', '/api/voz/voicestudio/app'),
  instalarVoiceStudio: (gpu: boolean) => chamar<EstadoVoiceStudioApp>('POST', '/api/voz/voicestudio/app/instalar', { gpu }),
  ligarVoiceStudio: () => chamar<EstadoVoiceStudioApp>('POST', '/api/voz/voicestudio/app/ligar'),
  desligarVoiceStudio: () => chamar<EstadoVoiceStudioApp>('POST', '/api/voz/voicestudio/app/desligar'),
  removerVoiceStudio: () => chamar<EstadoVoiceStudioApp>('DELETE', '/api/voz/voicestudio/app'),
  modelosVoiceStudio: () => chamar<{ modelos: ModeloVoiceStudio[]; progresso: unknown }>('GET', '/api/voz/voicestudio/modelos'),
  instalarModeloVS: (repo_id: string, aceito: boolean) => chamar<unknown>('POST', '/api/voz/voicestudio/modelos/instalar', { repo_id, aceito }),
  eleven: () => chamar<EstadoEleven>('GET', '/api/voz/elevenlabs'),
  salvarChave: (chave: string) => chamar<EstadoEleven>('PUT', '/api/voz/elevenlabs/chave', { chave }),
  removerChave: () => chamar<EstadoEleven>('DELETE', '/api/voz/elevenlabs/chave'),
  testarChave: () => chamar<EstadoEleven & { ok: boolean; conta: ContaEleven | null }>('POST', '/api/voz/elevenlabs/testar'),
  vozesDaConta: () => chamar<{ voice_id: string; nome: string; tipo: string | null }[]>('GET', '/api/voz/elevenlabs/vozes'),
  saldo: () => chamar<ContaEleven>('GET', '/api/voz/elevenlabs/saldo'),
  entrar: () => chamar<{ url: string }>('POST', '/api/voz/elevenlabs/entrar'),
  sair: () => chamar<EstadoEleven>('POST', '/api/voz/elevenlabs/sair'),
  conferirLogin: () => chamar<EstadoEleven & { ferramentas: string[] }>('POST', '/api/voz/elevenlabs/conferir_login'),
}

export { ErroApi }

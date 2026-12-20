// 1.6.2: placa de vídeo (teste e DirectML), ficha do PC, sugestão do modo PC leve, "Abrir o Estúdio quando o Windows
// ligar" e "Atualizar quando terminar". Contrato em docs/API.md ("PC e placa de vídeo").
import { MOCK, pedirAoApp } from './client'

export interface ResumoTestePlaca {
  frase: string
  recomendado: boolean
  detalhe_detector: string
  detalhe_exportacao: string
  pc_lento: boolean
  driver_velho: boolean
  driver: string
}

export interface EstadoPlaca {
  windows: boolean
  /** versão do componente DirectML instalado na pasta do app (ou null) */
  componente: string | null
  instalando: boolean
  erro_instalar: string | null
  /** "Usar a placa de vídeo" (config) */
  ligado: boolean
  /** ligado e com o componente: o detector usa a placa */
  em_uso: boolean
  testando: boolean
  /** 1.6.3: modo PC leve, esperando outra tarefa pesada terminar para começar o teste */
  teste_esperando?: boolean
  teste_desde: number | null
  erro_teste: string | null
  ultimo_teste: { quando: number } | null
  resumo: ResumoTestePlaca | null
  falhas_recentes: number
}

export interface EstadoPC {
  hardware: { nucleos: number; nucleos_fisicos: number; ram_gb: number; processador: string }
  modesto: boolean
  /** "" = não sugerir; "medido" (o teste mostrou o PC devagar) ou "ficha" (poucos núcleos/memória) */
  sugerir_pc_leve: '' | 'medido' | 'ficha'
  abrir_com_windows: { suportado: boolean; ligado: boolean }
  primeiros_passos: { tem_foto: boolean; pacote_importado: boolean; teste_feito: boolean; pc_lento: boolean }
}

// ?pc=fraco (exemplo): PC com poucos núcleos e pouca memória; o teste da placa espera o lote que está rodando
// (modo PC leve, teste_esperando)
const PC_FRACO = (() => { try { return new URLSearchParams(window.location.search).get('pc') === 'fraco' } catch { return false } })()
const PLACA_MOCK: EstadoPlaca = {
  windows: true, componente: null, instalando: false, erro_instalar: null, ligado: false, em_uso: false, testando: PC_FRACO,
  teste_esperando: PC_FRACO, teste_desde: PC_FRACO ? Date.now() / 1000 - 40 : null, erro_teste: null, ultimo_teste: null, resumo: null,
  falhas_recentes: 0,
}
const PC_MOCK: EstadoPC = {
  hardware: PC_FRACO ? { nucleos: 4, nucleos_fisicos: 2, ram_gb: 8, processador: 'Processador de exemplo' }
    : { nucleos: 12, nucleos_fisicos: 6, ram_gb: 32, processador: 'Processador de exemplo' }, modesto: PC_FRACO,
  sugerir_pc_leve: '', abrir_com_windows: { suportado: true, ligado: false },
  primeiros_passos: { tem_foto: false, pacote_importado: false, teste_feito: false, pc_lento: false },
}

export const apiPC = {
  placa: () => (MOCK ? Promise.resolve(PLACA_MOCK) : pedirAoApp<EstadoPlaca>('GET', '/api/placa-video')),
  ligarPlaca: (ligado: boolean) => (MOCK ? Promise.resolve({ ...PLACA_MOCK, ligado }) : pedirAoApp<EstadoPlaca>('PUT', '/api/placa-video', { ligado })),
  instalarComponente: () => (MOCK ? Promise.resolve(PLACA_MOCK) : pedirAoApp<EstadoPlaca>('POST', '/api/placa-video/instalar')),
  removerComponente: () => (MOCK ? Promise.resolve(PLACA_MOCK) : pedirAoApp<EstadoPlaca>('DELETE', '/api/placa-video/componente')),
  testar: () => (MOCK ? Promise.resolve(PLACA_MOCK) : pedirAoApp<EstadoPlaca>('POST', '/api/placa-video/testar')),
  relatorio: () => (MOCK ? Promise.resolve({ texto: '=== Teste da placa de vídeo (exemplo) ===' }) : pedirAoApp<{ texto: string }>('GET', '/api/placa-video/relatorio')),
  pc: () => (MOCK ? Promise.resolve(PC_MOCK) : pedirAoApp<EstadoPC>('GET', '/api/pc')),
  responderPcLeve: (resposta: 'ligar' | 'agora_nao') =>
    (MOCK ? Promise.resolve({ ok: true, pc_leve: resposta === 'ligar' }) : pedirAoApp<{ ok: boolean; pc_leve: boolean }>('POST', '/api/pc/sugestao-pc-leve', { resposta })),
  abrirComWindows: (ligado: boolean) =>
    (MOCK ? Promise.resolve({ suportado: true, ligado }) : pedirAoApp<{ suportado: boolean; ligado: boolean }>('PUT', '/api/pc/abrir-com-windows', { ligado })),
  esperaAtualizacao: () => (MOCK ? Promise.resolve({ esperando: false, desde: null }) : pedirAoApp<{ esperando: boolean; desde: number | null }>('GET', '/api/atualizacao/espera')),
  cancelarEspera: () => (MOCK ? Promise.resolve({ esperando: false }) : pedirAoApp<{ esperando: boolean }>('DELETE', '/api/atualizacao/espera')),
  atualizarQuandoTerminar: () => (MOCK ? Promise.resolve({ esperando: true, motivo: '' }) : pedirAoApp<{ esperando: boolean; motivo: string }>('POST', '/api/atualizacao/instalar', { quando_terminar: true })),
}

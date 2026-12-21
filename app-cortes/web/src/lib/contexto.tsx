import { createContext, useContext, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import type { ReactNode } from 'react'
import { api } from '../api/client'
import type { OpcoesCanal } from '../api/client'
import type { Atividade, Canal, Config, RecursosCanal, Sistema } from '../api/types'
import { useDados } from './hooks'
import { coresDaConfig } from './tema'

interface Ctx {
  atividade?: Atividade
  sistema?: Sistema
  /** Configuração do app (horários, redes…). Recarregada ao salvar em Configurações. */
  config?: Config
  /** O app (motor) não responde: a página está aberta, mas o app foi fechado. */
  semConexao: boolean
  /** Busca de novo atividade, sistema e configuração (botão "Tentar de novo" da faixa de app fechado). */
  tentarConectar: () => void
  atualizarAtividade: () => void
  atualizarSistema: () => void
  atualizarConfig: () => void
}
const AppCtx = createContext<Ctx>({ semConexao: false, tentarConectar: () => {}, atualizarAtividade: () => {}, atualizarSistema: () => {}, atualizarConfig: () => {} })
export const useApp = () => useContext(AppCtx)

export const HORARIOS_PADRAO = ['09:00', '12:00', '15:00', '18:00', '21:00']
export const REDES_CORTES_PADRAO = ['tiktok', 'reels', 'shorts', 'facebook']
export const REDES_EDICAO_PADRAO = ['youtube']

export function ProvedorApp({ children }: { children: ReactNode }) {
  // 2 s enquanto há trabalhos rodando; 10 s quando está tudo parado.
  const at = useDados(api.atividade, [], (d) => (d && d.trabalhos.length ? 2000 : 10000))
  const si = useDados(api.sistema, [], 60000)
  const cf = useDados(api.config, [], 120000)
  useAvisosDeFim(at.dados)
  // o app voltou depois de fechado: atualiza também o sistema e a configuração
  const semConexao = at.erroCodigo === 0
  const antes = useRef(semConexao)
  useEffect(() => {
    if (antes.current && !semConexao) { si.recarregar(); cf.recarregar() }
    antes.current = semConexao
  }, [semConexao]) // eslint-disable-line react-hooks/exhaustive-deps
  // a cor e o fundo salvos na configuração valem mais que os do navegador (outra janela pode ter trocado)
  useEffect(() => coresDaConfig(cf.dados?.tema_interface, cf.dados?.fundo_interface), [cf.dados?.tema_interface, cf.dados?.fundo_interface])
  return (
    <AppCtx.Provider value={{
      atividade: at.dados, sistema: si.dados, config: cf.dados,
      // só "sem conexão" de verdade (o pedido nem chegou); um erro interno do app não é "app fechado"
      semConexao,
      tentarConectar: () => { at.recarregar(); si.recarregar(); cf.recarregar() },
      atualizarAtividade: at.recarregar, atualizarSistema: si.recarregar, atualizarConfig: cf.recarregar,
    }}>
      {children}
    </AppCtx.Provider>
  )
}

/** Horários de postagem da configuração (fallback: os 5 do canal). */
export function useHorarios(): string[] {
  const { config } = useApp()
  return config?.horarios?.length ? [...config.horarios].sort() : HORARIOS_PADRAO
}

const TITULO = 'Destaq'

/** Avisa pelo Windows quando uma análise ou geração termina, e mostra o andamento no título da aba. */
function useAvisosDeFim(atividade?: Atividade) {
  const nav = useNavigate()
  const antes = useRef<{ trabalhos: Atividade['trabalhos']; aguardando: number } | null>(null)

  useEffect(() => {
    if (!atividade) return
    const ant = antes.current
    antes.current = { trabalhos: atividade.trabalhos, aguardando: atividade.aguardando_revisao }
    if (ant) {
      const chave = (t: Atividade['trabalhos'][number]) => `${t.tipo}:${t.lote ?? t.titulo}`
      const agora = new Set(atividade.trabalhos.map(chave))
      for (const t of ant.trabalhos) {
        if (agora.has(chave(t))) continue
        if (t.tipo === 'analise' && atividade.aguardando_revisao > ant.aguardando) notificar('Pronto para revisar', t.titulo, t.lote)
        if (t.tipo === 'renderizacao') notificar('Vídeos prontos', t.titulo, t.lote)
      }
    }
    // título da aba
    const rodando = atividade.trabalhos.filter((t) => t.tipo === 'analise' || t.tipo === 'renderizacao')
    if (rodando.length) document.title = `(${Math.round(rodando[0].progresso * 100)}%) ${TITULO}`
    else if (atividade.aguardando_revisao > 0) document.title = `● Revisar (${atividade.aguardando_revisao}) · ${TITULO}`
    else document.title = TITULO
  }, [atividade]) // eslint-disable-line react-hooks/exhaustive-deps

  function notificar(titulo: string, corpo: string, lote?: string) {
    try {
      if (!('Notification' in window) || Notification.permission !== 'granted') return
      if (!document.hidden && document.hasFocus()) return
      const n = new Notification(titulo, { body: corpo })
      n.onclick = () => {
        window.focus()
        if (lote) nav(`/lotes/${encodeURIComponent(lote)}`)
        n.close()
      }
    } catch { /* sem suporte a notificações */ }
  }
}

/** Canais (cada um com regras e referências próprias). */
/** 1.7.2: avisa todas as telas que a lista de canais mudou (ex.: boas-vindas deu nome e tipo ao canal). */
export const EVENTO_CANAIS = 'destaq:canais-mudaram'
export const avisarCanaisMudaram = () => window.dispatchEvent(new Event(EVENTO_CANAIS))

export function useCanais() {
  const r = useDados(api.canais, [])
  const { recarregar } = r
  useEffect(() => {
    window.addEventListener(EVENTO_CANAIS, recarregar)
    return () => window.removeEventListener(EVENTO_CANAIS, recarregar)
  }, [recarregar])
  const nomeDe = (id?: string) => r.dados?.canais.find((c) => c.id === id)?.nome ?? id ?? ''
  /** 1.7.2: o canal (com tipo, regras do lote e identidade); sem id, o canal padrão */
  const canalDe = (id?: string | null) => r.dados?.canais.find((c) => c.id === (id || r.dados?.padrao))
  return { ...r, nomeDe, canalDe }
}

/** 1.7.2: avisa as telas que as opções de privacidade de um canal mudaram (ex.: "Esconder nomes" desligado). */
export const EVENTO_OPCOES_CANAL = 'destaq:opcoes-canal-mudaram'
export const avisarOpcoesCanal = (canal: string, opcoes: OpcoesCanal) =>
  window.dispatchEvent(new CustomEvent(EVENTO_OPCOES_CANAL, { detail: { canal, opcoes } }))

/** 1.7.2: as opções de privacidade do canal (null enquanto carrega ou se falhar); acompanha as mudanças na hora. */
export function useOpcoesCanal(canal?: string | null): OpcoesCanal | null {
  const [op, setOp] = useState<OpcoesCanal | null>(null)
  useEffect(() => {
    setOp(null)
    if (!canal) return
    let vivo = true
    api.opcoesCanal(canal).then((r) => vivo && setOp(r.opcoes)).catch(() => vivo && setOp(null))
    const f = (e: Event) => {
      const d = (e as CustomEvent<{ canal: string; opcoes: OpcoesCanal }>).detail
      if (d?.canal === canal) setOp(d.opcoes)
    }
    window.addEventListener(EVENTO_OPCOES_CANAL, f)
    return () => { vivo = false; window.removeEventListener(EVENTO_OPCOES_CANAL, f) }
  }, [canal])
  return op
}

/** 1.7.2: o que o tipo do canal mostra (sem o canal carregado: nada de motorista). */
export function recursosDo(c?: Canal | null): RecursosCanal {
  return c?.recursos ?? { motorista: false, duas_pessoas: false, gravacao: 'vlog' }
}

/** "5 cortes, 2 com mais de 1 minuto" com os números do canal (regras do lote). */
export function textoLote(c?: Canal | null, padrao = { cortes: 5, longos: 0 }): string {
  const n = c?.lote?.cortes ?? padrao.cortes
  const l = c?.lote?.longos ?? padrao.longos
  return `${n} ${n === 1 ? 'corte' : 'cortes'}${l > 0 ? `, ${l} com mais de 1 minuto` : ''}`
}

export const ROTULO_TEMA: Record<string, string> = {
  meta_financeira: 'Meta financeira', vlog_pessoal: 'Vlog pessoal', carros: 'Carros', '': 'Outras',
}

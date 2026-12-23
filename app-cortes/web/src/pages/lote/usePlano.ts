import { useCallback, useEffect, useRef, useState } from 'react'
import { saidaLivre } from '../../lib/sairSemSalvar'
import { api } from '../../api/client'
import type { Corte, Edicao, Plano } from '../../api/types'
import { useToast } from '../../components/Toast'

export type EstadoSalvar = 'salvo' | 'pendente' | 'salvando' | 'erro'

// Campos que o servidor calcula e que sempre vêm dele (prévia e durações).
function mesclarItem<T extends Corte | Edicao>(local: T, srv: T | undefined): T {
  if (!srv) return local
  // 1.7.7: o tipo do vídeo mudou no servidor ("Só juntar os vídeos"): as cenas mudaram com ele e valem as de lá
  if ((local as Edicao).tipo_video !== (srv as Edicao).tipo_video) return srv
  // A prévia pedida agora fica "gerando" até o servidor responder com um estado novo.
  const estado = local.previa_estado === 'gerando' && !srv.previa_estado ? 'gerando' : srv.previa_estado
  const novo = { ...local, previa_url: srv.previa_url, previa_estado: estado, duracao: srv.duracao, duracao_estimada: srv.duracao_estimada }
  // 1.4.0: o que esconder e o relatório do vídeo são calculados pelo motor (a tela só filtra o que foi liberado)
  if ('ocultar' in srv) (novo as Corte).ocultar = (srv as Corte).ocultar
  if ('relatorio_render' in srv) (novo as Corte).relatorio_render = (srv as Corte).relatorio_render
  if ('efeitos_usados' in srv) (novo as Corte).efeitos_usados = (srv as Corte).efeitos_usados
  // avisos do motor (partes, cache) mudam ao salvar
  if ('avisos' in srv) (novo as Corte).avisos = (srv as Corte).avisos
  else if ((novo as Corte).avisos) delete (novo as Corte).avisos
  return novo
}

function mesclar(local: Plano, srv: Plano, temMudancaLocal = false): Plano {
  if (local.modo !== srv.modo) return srv
  if (local.modo === 'cortes' && srv.modo === 'cortes') {
    // junta POR ID: o servidor pode devolver os cortes em outra ordem (ex.: depois de redistribuir os horários)
    const ids = (p: { cortes: Corte[] }) => p.cortes.map((c) => c.id).sort().join()
    // corte novo na tela (veio de "Mais sugestões") ainda não salvo: a tela manda até salvar
    if (ids(local) !== ids(srv) && temMudancaLocal) {
      return { ...local, cortes: local.cortes.map((c) => { const x = srv.cortes.find((y) => y.id === c.id); return x ? mesclarItem(c, x) : c }) }
    }
    if (ids(local) !== ids(srv)) return srv
    return { ...local, cortes: local.cortes.map((c) => mesclarItem(c, srv.cortes.find((x) => x.id === c.id))) }
  }
  if (local.modo === 'edicao' && srv.modo === 'edicao') return { ...local, edicao: mesclarItem(local.edicao, srv.edicao) }
  return srv
}

/** Plano editável com salvamento automático (PUT /plano 800 ms depois da última mudança). */
export function usePlano(loteId: string, servidor: Plano | null | undefined, versao: string) {
  const toast = useToast()
  const [plano, setPlano] = useState<Plano | null>(servidor ?? null)
  const [estado, setEstado] = useState<EstadoSalvar>('salvo')
  const ref = useRef(plano)
  const timer = useRef<ReturnType<typeof setTimeout>>()
  const pendente = useRef(false)
  const versaoRef = useRef(versao)

  // quando o lote muda de etapa (nova análise, renderização terminada) o plano do servidor manda
  useEffect(() => {
    if (!servidor) return
    if (versaoRef.current !== versao) {
      versaoRef.current = versao
      ref.current = servidor
      setPlano(servidor)
      return
    }
    setPlano((l) => {
      const novo = l ? mesclar(l, servidor, pendente.current) : servidor
      ref.current = novo
      return novo
    })
  }, [servidor, versao])

  const salvar = useCallback(async () => {
    clearTimeout(timer.current)
    if (!pendente.current || !ref.current) return true
    pendente.current = false
    setEstado('salvando')
    try {
      await api.salvarPlano(loteId, ref.current)
      if (!pendente.current) setEstado('salvo')
      return true
    } catch (e) {
      pendente.current = true
      setEstado('erro')
      toast.erro(e)
      return false
    }
  }, [loteId, toast])

  const mudar = useCallback((fn: (p: Plano) => Plano) => {
    setPlano((atual) => {
      if (!atual) return atual
      const novo = fn(structuredClone(atual))
      ref.current = novo
      return novo
    })
    pendente.current = true
    setEstado('pendente')
    clearTimeout(timer.current)
    timer.current = setTimeout(salvar, 800)
  }, [salvar])

  // salva o que faltar ao sair da página
  useEffect(() => () => { if (pendente.current && ref.current) api.salvarPlano(loteId, ref.current).catch(() => {}) }, [loteId])
  useEffect(() => {
    const f = (e: BeforeUnloadEvent) => { if (pendente.current) { salvar(); if (!saidaLivre()) e.preventDefault() } }
    window.addEventListener('beforeunload', f)
    return () => window.removeEventListener('beforeunload', f)
  }, [salvar])

  const mudarCorte = useCallback((id: string, fn: (c: Corte) => void) =>
    mudar((p) => { if (p.modo === 'cortes') { const c = p.cortes.find((x) => x.id === id); if (c) fn(c) } return p }), [mudar])
  const mudarEdicao = useCallback((fn: (e: Edicao) => void) =>
    mudar((p) => { if (p.modo === 'edicao') fn(p.edicao); return p }), [mudar])
  const marcarLocal = useCallback((fn: (p: Plano) => void) => setPlano((a) => {
    if (!a) return a
    const n = structuredClone(a); fn(n); ref.current = n; return n
  }), [])

  return { plano, estado, salvar, mudar, mudarCorte, mudarEdicao, marcarLocal }
}

import { useEffect } from 'react'
import { useBlocker } from 'react-router-dom'
import { useConfirmar } from '../components/ui'

let telasComMudanca = 0
let livre = false
/** Alguma tela aberta tem mudança não salva? (a atualização avisa antes de fechar o app) */
export const temMudancaSemSalvar = () => telasComMudanca > 0
/** A página vai se recarregar sozinha no fim da atualização: o navegador não pode parar para perguntar. */
export const liberarSaida = () => { livre = true }
export const saidaLivre = () => livre

/** Pergunta antes de trocar de página (ou fechar a aba) quando há mudanças não salvas. */
export function useAvisoSairSemSalvar(mudou: boolean) {
  const confirmar = useConfirmar()
  const bloqueio = useBlocker(({ currentLocation, nextLocation }) => mudou && currentLocation.pathname !== nextLocation.pathname)

  useEffect(() => {
    if (bloqueio.state !== 'blocked') return
    let ativo = true
    confirmar({
      titulo: 'Sair sem salvar?',
      texto: 'Você mudou coisas nesta página e ainda não salvou. Se sair agora, essas mudanças se perdem.',
      confirmar: 'Sair sem salvar',
      perigo: true,
    }).then((sair) => {
      if (!ativo) return
      if (sair) bloqueio.proceed()
      else bloqueio.reset()
    })
    return () => { ativo = false }
  }, [bloqueio.state]) // eslint-disable-line react-hooks/exhaustive-deps

  useContaMudanca(mudou)
}

/** Só conta a mudança (fechar a aba e atualizar o app avisam). Para um pedaço de tela que já mora numa página com o aviso de troca:
 *  o React Router aceita um bloqueio por vez. */
export function useContaMudanca(mudou: boolean) {
  useEffect(() => {
    if (!mudou) return
    const f = (e: BeforeUnloadEvent) => { if (livre) return; e.preventDefault(); e.returnValue = '' }
    telasComMudanca++
    window.addEventListener('beforeunload', f)
    return () => { telasComMudanca--; window.removeEventListener('beforeunload', f) }
  }, [mudou])
}

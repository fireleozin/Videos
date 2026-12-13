import { useEffect } from 'react'
import { useBlocker } from 'react-router-dom'
import { useConfirmar } from '../components/ui'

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

  useEffect(() => {
    if (!mudou) return
    const f = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = '' }
    window.addEventListener('beforeunload', f)
    return () => window.removeEventListener('beforeunload', f)
  }, [mudou])
}

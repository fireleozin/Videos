// Sem internet o editor continua inteiro; só o que vem de fora (baixar meme, IA) espera.
import { useSyncExternalStore } from 'react'

const assinar = (f: () => void) => {
  window.addEventListener('online', f); window.addEventListener('offline', f)
  return () => { window.removeEventListener('online', f); window.removeEventListener('offline', f) }
}
export const useSemInternet = () => useSyncExternalStore(assinar, () => navigator.onLine === false)

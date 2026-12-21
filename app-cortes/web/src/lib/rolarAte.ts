/** Rola até a seção e fica nela enquanto o que está acima ainda carrega (a página cresce e empurraria a seção para fora).
 *  Larga assim que a pessoa mexe (rolagem, clique, tecla) ou depois de 4 s. Devolve a função que cancela. */
export function rolarAte(id: string): () => void {
  const el = () => document.getElementById(id)
  const espera = setTimeout(() => el()?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 80)
  const eventos = ['wheel', 'touchstart', 'pointerdown', 'keydown'] as const
  let vezes = 0
  const olho = new ResizeObserver(() => { if (vezes++) el()?.scrollIntoView({ block: 'start' }) })  // a 1ª chamada é só o tamanho atual
  const pagina = document.getElementById('conteudo')?.firstElementChild
  if (pagina) olho.observe(pagina)
  const largar = () => {
    clearTimeout(espera)
    clearTimeout(limite)
    olho.disconnect()
    eventos.forEach((e) => window.removeEventListener(e, largar))
  }
  const limite = setTimeout(largar, 4000)
  eventos.forEach((e) => window.addEventListener(e, largar, { passive: true }))
  return largar
}

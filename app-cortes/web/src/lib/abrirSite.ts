import { api } from '../api/client'

/** Página de fora no navegador do dia a dia, onde a pessoa já está logada (a janela do app é do Edge). */
export async function abrirSite(url: string): Promise<void> {
  const aberto = await api.abrirSite(url).then((r) => r.aberto, () => false)
  if (!aberto) window.open(url, '_blank', 'noopener')
}

/** Todo link de fora do app passa por aqui: um lugar só, em vez de trocar cada <a>. */
export function ouvirLinksDeFora(): void {
  document.addEventListener('click', (e) => {
    if (e.defaultPrevented || e.button !== 0) return
    const a = (e.target as Element | null)?.closest?.<HTMLAnchorElement>('a[target="_blank"]')
    if (!a || !/^https?:/.test(a.href) || a.origin === window.location.origin) return
    e.preventDefault()
    void abrirSite(a.href)
  })
}

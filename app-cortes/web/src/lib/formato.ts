import type { Etapa } from '../api/types'

/** 72.4 → "1:12" ; 3725 → "1:02:05" */
export function mmss(s: number | null | undefined): string {
  if (s == null || !isFinite(s)) return '–'
  const t = Math.max(0, Math.round(s))
  const h = Math.floor(t / 3600)
  const m = Math.floor((t % 3600) / 60)
  const ss = String(t % 60).padStart(2, '0')
  return h ? `${h}:${String(m).padStart(2, '0')}:${ss}` : `${m}:${ss}`
}

/** "01:12" (sempre 2 dígitos no minuto, para o cartão "#1 01:12–01:42") */
export function mmss2(s: number): string {
  const t = Math.max(0, Math.round(s))
  const h = Math.floor(t / 3600)
  const m = String(Math.floor((t % 3600) / 60)).padStart(2, '0')
  const ss = String(t % 60).padStart(2, '0')
  return h ? `${h}:${m}:${ss}` : `${m}:${ss}`
}

/** "1:12" | "72" | "1:12,5" → segundos; inválido → null */
export function lerTempo(txt: string): number | null {
  const t = txt.trim().replace(',', '.')
  if (!t) return null
  const partes = t.split(':').map(Number)
  if (partes.some((p) => isNaN(p) || p < 0)) return null
  return partes.reduce((acc, p) => acc * 60 + p, 0)
}

/** 190 → "3 min 10 s" ; 45 → "45 s" */
export function duracaoLonga(s: number): string {
  const t = Math.round(s)
  if (t < 60) return `${t} s`
  const h = Math.floor(t / 3600)
  const m = Math.floor((t % 3600) / 60)
  const r = t % 60
  if (h) return `${h} h ${m} min`
  return r ? `${m} min ${r} s` : `${m} min`
}

export function relativo(epoch: number): string {
  const d = Date.now() / 1000 - epoch
  if (d < 60) return 'agora'
  if (d < 3600) return `há ${Math.floor(d / 60)} min`
  if (d < 86400) return `há ${Math.floor(d / 3600)} h`
  const dias = Math.floor(d / 86400)
  if (dias === 1) return 'ontem'
  if (dias < 7) return `há ${dias} dias`
  return new Date(epoch * 1000).toLocaleDateString('pt-BR', { day: '2-digit', month: 'short' })
}

export function dataHora(epoch: number): string {
  return new Date(epoch * 1000).toLocaleString('pt-BR', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })
}

export function bytes(n: number): string {
  if (n < 1024 * 1024) return `${Math.max(1, Math.round(n / 1024))} KB`
  if (n < 1024 ** 3) return `${(n / 1024 / 1024).toFixed(0)} MB`
  return `${(n / 1024 ** 3).toFixed(1).replace('.', ',')} GB`
}

export const gb = (n: number) => `${n.toFixed(n >= 100 ? 0 : 1).replace('.', ',')} GB`

export const ETAPA_ROTULO: Record<Etapa, string> = {
  na_fila: 'Na fila', baixando: 'Baixando', transcrevendo: 'Transcrevendo', escolhendo: 'Escolhendo momentos',
  criticando: 'Crítico revisando', previas: 'Gerando prévias', revisao: 'Esperando você', renderizando: 'Renderizando',
  pronto: 'Pronto', erro: 'Erro',
}
export const EM_ANDAMENTO: Etapa[] = ['na_fila', 'baixando', 'transcrevendo', 'escolhendo', 'criticando', 'previas', 'renderizando']
export const andamento = (e: Etapa) => EM_ANDAMENTO.includes(e)

export const HORARIOS = ['09:00', '12:00', '15:00', '18:00', '21:00']

export async function copiar(texto: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(texto)
    return true
  } catch {
    const ta = document.createElement('textarea')
    ta.value = texto
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    const ok = document.execCommand('copy')
    ta.remove()
    return ok
  }
}

export function cx(...c: (string | false | null | undefined)[]): string {
  return c.filter(Boolean).join(' ')
}

export const plural = (n: number, um: string, varios: string) => `${n} ${n === 1 ? um : varios}`

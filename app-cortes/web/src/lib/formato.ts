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
  na_fila: 'Na fila', agendado: 'Agendado', parado: 'Não começou', baixando: 'Baixando', transcrevendo: 'Ouvindo os vídeos', escolhendo: 'Escolhendo momentos',
  criticando: 'Revisor conferindo', previas: 'Gerando prévias', revisao: 'Esperando você', renderizando: 'Gerando vídeos',
  pronto: 'Pronto', erro: 'Erro',
}
/** 1.6.3: na Edição completa sai um vídeo só ("Gerando o vídeo", não "Gerando vídeos") */
export const rotuloEtapa = (e: Etapa, modo?: string) => (e === 'renderizando' && modo === 'edicao' ? 'Gerando o vídeo' : ETAPA_ROTULO[e])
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

/** Data local "YYYY-MM-DD". */
export function diaISO(d: Date = new Date()): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
export const diaDeEpoch = (epoch: number) => diaISO(new Date(epoch * 1000))

/** "2026-12-13" → "hoje" | "amanhã" | "ontem" | "sáb 13/12" */
export function rotuloDia(dia: string | undefined | null): string {
  if (!dia) return ''
  const [a, m, d] = dia.split('-').map(Number)
  const data = new Date(a, m - 1, d)
  const hoje = new Date()
  hoje.setHours(0, 0, 0, 0)
  const dif = Math.round((data.getTime() - hoje.getTime()) / 86400000)
  if (dif === 0) return 'hoje'
  if (dif === 1) return 'amanhã'
  if (dif === -1) return 'ontem'
  const sem = data.toLocaleDateString('pt-BR', { weekday: 'short' }).replace('.', '')
  return `${sem} ${String(d).padStart(2, '0')}/${String(m).padStart(2, '0')}`
}

/** "Hoje" / "Ontem" / "Sáb 13/12" (para cabeçalhos de grupo) */
export const diaMaiusculo = (dia: string | undefined | null) => {
  const r = rotuloDia(dia)
  return r ? r[0].toUpperCase() + r.slice(1) : ''
}

export function agoraHHMM(): string {
  const d = new Date()
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

/** 250 → "falta ~4 min" ; 40 → "falta menos de 1 min" */
export function faltam(eta: number | null | undefined): string | null {
  if (eta == null || !isFinite(eta) || eta < 0) return null
  if (eta < 60) return 'falta menos de 1 min'
  const m = Math.round(eta / 60)
  if (m < 60) return `falta ~${m} min`
  return `falta ~${Math.floor(m / 60)} h ${m % 60 ? `${m % 60} min` : ''}`.trim()
}

/** Nome amigável do lote: se vier um id técnico ("2026-12-13_162453_..."), monta "Sáb 13/12 · Cortes · 4 vídeos". */
export function nomeLote(l: { nome: string; id: string; criado: number; modo: string; videos?: unknown[] }): string {
  const n = (l.nome || '').trim()
  if (n && !/^\d{4}-\d{2}-\d{2}_\d{6}/.test(n)) return n
  const d = new Date(l.criado * 1000)
  const sem = d.toLocaleDateString('pt-BR', { weekday: 'short' }).replace('.', '')
  const dia = `${sem[0].toUpperCase()}${sem.slice(1)} ${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')}`
  const partes = [dia, l.modo === 'edicao' ? 'Edição' : 'Cortes']
  if (l.videos?.length) partes.push(plural(l.videos.length, 'vídeo', 'vídeos'))
  return partes.join(' · ')
}

/** Dia em que os vídeos do lote vão ao ar: o escolhido (postar_em) ou o dia em que o lote foi criado. */
export const diaDePostar = (l: { postar_em?: string | null; criado: number }) => l.postar_em || diaDeEpoch(l.criado)

/** Situação de um horário de postagem em relação a agora: ainda vai chegar, já passou hoje, ou era de um dia anterior. */
export function situacaoHorario(dia: string, horario: string): 'futuro' | 'passou' | 'atrasado' {
  const hoje = diaISO()
  if (dia < hoje) return 'atrasado'
  if (dia > hoje) return 'futuro'
  return !horario || horario >= agoraHHMM() ? 'futuro' : 'passou'
}

/** Texto curto do horário: "Postar às 12:00", "Passou das 09:00 · postar agora ou amanhã", "Era para ontem às 09:00". */
export function textoHorario(dia: string, horario: string): string {
  const s = situacaoHorario(dia, horario)
  if (s === 'passou') return `Passou das ${horario} · postar agora ou amanhã`
  if (s === 'atrasado') return `Era para ${rotuloDia(dia)}${horario ? ` às ${horario}` : ''}`
  return horario ? `Postar às ${horario}` : 'Sem horário'
}

/** 1.6.3: tira os ids internos do motor das mensagens ("E1: A montagem…", "C2: …", "(C1, C2 e C5)"). O motor novo já
 *  manda o texto sem eles; isto é só por garantia (motor antigo ou mensagem que escapou). */
export function semIdsInternos(t: string): string {
  return t
    .replace(/\s*\((?:[CE]\d+(?:\s*,\s*|\s+e\s+))*[CE]\d+\)/g, '')
    .replace(/(^|[\s(—–-])[CE]\d+:\s*/g, '$1')
    .replace(/ {2,}/g, ' ')
}

/** 1ª linha da mensagem do lote, sem ids internos e sem o nome técnico da etapa ("Erro na etapa renderizar"). */
export function linhaMensagem(m: string, modo?: string): string {
  return semIdsInternos(m.split('\n')[0] ?? '')
    .replace(/^Erro na etapa renderizar\.?$/i, modo === 'edicao' ? 'gerando o vídeo' : 'gerando os vídeos')
}

import { AlertTriangle, CheckCircle2, CloudOff, KeyRound, Sparkles } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { AcessoClaude, EstadoClaude } from '../api/types'
import { cx } from '../lib/formato'

export const OPCOES_ACESSO: { id: AcessoClaude; nome: string; selo: string; texto: string; icone: LucideIcon }[] = [
  { id: 'assinatura', nome: 'Assinatura do Claude', selo: 'Recomendado · sem custo extra', icone: Sparkles,
    texto: 'Usa o Claude Code instalado no PC, com a assinatura que vocês já têm. Entende as histórias e escreve os ganchos.' },
  { id: 'api', nome: 'Chave da API', selo: 'Opcional · cobrado à parte', icone: KeyRound,
    texto: 'Para quem prefere pagar por uso, com uma chave do console da Anthropic.' },
  { id: 'offline', nome: 'Sem IA', selo: 'Offline', icone: CloudOff,
    texto: 'Escolhe pelos picos de áudio, risadas e ritmo da fala. Você escreve os ganchos.' },
]

/** Situação do acesso escolhido: pronto (verde) ou o que falta (âmbar). */
export function situacaoClaude(modo: AcessoClaude, e?: EstadoClaude): { ok: boolean; texto: string } | null {
  if (!e) return null
  if (modo === 'assinatura') {
    if (!e.claude_code_instalado) return { ok: false, texto: 'Claude Code não encontrado — veja o guia de instalação' }
    if (!e.claude_code_logado) return { ok: false, texto: 'Faça login no Claude Code' }
    return { ok: true, texto: 'Claude Code conectado à sua assinatura' }
  }
  if (modo === 'api') return e.tem_chave ? { ok: true, texto: 'Chave da API configurada' } : { ok: false, texto: 'Falta colocar a chave da API' }
  return { ok: true, texto: 'Funciona sem internet' }
}

export function StatusClaude({ modo, estado, className }: { modo: AcessoClaude; estado?: EstadoClaude; className?: string }) {
  const s = situacaoClaude(modo, estado)
  if (!s) return null
  const Icone = s.ok ? CheckCircle2 : AlertTriangle
  return (
    <div className={cx('flex items-center gap-2 rounded-xl border px-3.5 py-2.5 text-[13px]',
      s.ok ? 'border-verde/25 bg-verde/[0.06] text-texto' : 'border-faixa/30 bg-faixa/[0.06] text-texto', className)}>
      <Icone className={cx('h-4 w-4 shrink-0', s.ok ? 'text-verde' : 'text-faixa')} />
      <span>{s.texto}</span>
    </div>
  )
}

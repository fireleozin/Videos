import { useEffect, useRef, useState } from 'react'
import { AlertTriangle, CheckCircle2, CloudOff, KeyRound, LogIn, Sparkles } from 'lucide-react'
import { api } from '../api/client'
import { useApp } from '../lib/contexto'
import { useToast } from './Toast'
import { Botao } from './ui'
import type { LucideIcon } from 'lucide-react'
import type { AcessoClaude, EstadoClaude } from '../api/types'
import { cx } from '../lib/formato'

export const OPCOES_ACESSO: { id: AcessoClaude; nome: string; selo: string; texto: string; icone: LucideIcon }[] = [
  // Sem IA é um modo completo (a IA é um extra): vem primeiro
  { id: 'offline', nome: 'Sem IA', selo: 'Grátis · no seu PC', icone: CloudOff,
    texto: 'O app escolhe os momentos pela risada, pelo tom de voz e pelas palavras fortes, monta a sequência do vídeo, junta histórias em Parte 1/2, tira repetições e escreve os ganchos e as descrições.' },
  { id: 'assinatura', nome: 'Assinatura do Claude', selo: 'Extra · usa a assinatura', icone: Sparkles,
    texto: 'Usa o Claude Code no PC, com a assinatura que você já tem. Ele entende melhor as histórias e escreve ganchos mais caprichados. Gasta o limite da assinatura.' },
  { id: 'api', nome: 'Chave da API', selo: 'Extra · cobrado à parte', icone: KeyRound,
    texto: 'O mesmo que a assinatura, pagando por uso com uma chave do console da Anthropic. Dá para pôr um teto por mês.' },
]

/** Situação do acesso escolhido: pronto (verde) ou o que falta (âmbar). */
export function situacaoClaude(modo: AcessoClaude, e?: EstadoClaude): { ok: boolean; texto: string } | null {
  if (!e) return null
  if (modo === 'assinatura') {
    if (!e.claude_code_instalado) return { ok: false, texto: 'Claude Code não instalado. Rode o instalar.bat de novo' }
    if (!e.claude_code_logado) return { ok: false, texto: 'Falta entrar no Claude' }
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
      s.ok ? 'border-sucesso/25 bg-sucesso/[0.06] text-texto' : 'border-atencao/30 bg-atencao/[0.06] text-texto', className)}>
      <Icone className={cx('h-4 w-4 shrink-0', s.ok ? 'text-sucesso' : 'text-atencao')} />
      <span>{s.texto}</span>
    </div>
  )
}

/** "Entrar no Claude": abre a janela de login do Claude Code e espera a tela ficar verde sozinha. */
export function BotaoEntrarClaude({ tam = 'md' }: { tam?: 'sm' | 'md' }) {
  const toast = useToast()
  const { sistema, atualizarSistema } = useApp()
  const [esperando, setEsperando] = useState(false)
  const [link, setLink] = useState<string | null>(null)
  const inicio = useRef(0)

  useEffect(() => {
    if (!esperando) return
    if (sistema?.claude.claude_code_logado) {
      setEsperando(false)
      toast.ok('Claude conectado.')
      return
    }
    const t = setInterval(() => {
      if (Date.now() - inicio.current > 300000) {
        setEsperando(false)
        toast.erro('Não conseguimos confirmar o login. Clique em Entrar no Claude para tentar de novo.')
        return
      }
      atualizarSistema()
      // se o navegador não abriu sozinho em ~10 s, mostra o link do login
      if (Date.now() - inicio.current > 10000) api.estadoEntrarClaude().then((e) => setLink(e.logado ? null : e.link)).catch(() => {})
    }, 3000)
    return () => clearInterval(t)
  }, [esperando, sistema?.claude.claude_code_logado]) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <span className="inline-flex flex-col items-start gap-1.5">
    <Botao variante="primario" tam={tam} icone={LogIn} carregando={esperando}
      onClick={async () => {
        try {
          await api.entrarClaude()
          toast.info('Abrimos o navegador. Entre com a conta da assinatura e clique em Autorizar.')
          inicio.current = Date.now()
          setLink(null)
          setEsperando(true)
        } catch (e) {
          toast.erro(e)
        }
      }}>
      {esperando ? 'Esperando o login…' : 'Entrar no Claude'}
    </Botao>
    {esperando && (
      <button type="button" onClick={() => setEsperando(false)} className="text-[12px] text-texto3 hover:text-texto">Cancelar</button>
    )}
    {esperando && link && (
      <a href={link} target="_blank" rel="noreferrer" className="text-[12px] text-primario-claro underline underline-offset-2">
        O navegador não abriu? Clique aqui para entrar
      </a>
    )}
    </span>
  )
}

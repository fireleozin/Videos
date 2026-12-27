import { useEffect, useRef, useState } from 'react'
import { CheckCircle2, LogIn, LogOut, Loader2, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import { apiContas } from '../api/contas'
import type { ContaSite, SiteConta } from '../api/contas'
import { useApp } from '../lib/contexto'
import { useDados } from '../lib/hooks'
import { PLATAFORMA } from '../lib/plataforma'
import { BotaoEntrarClaude, situacaoClaude } from './AcessoClaude'
import { useToast } from './Toast'
import { Botao, Modal, Selo } from './ui'

const EVENTO = 'estudio:entrar-contas'
interface Pedido { site?: SiteConta; aoEntrar?: () => void }

/** Abre o quadro "Entrar nas suas contas" de qualquer tela. Com `aoEntrar` (erro de download): fecha e chama quando o login daquele site termina. */
export const abrirContas = (p: Pedido = {}) => window.dispatchEvent(new CustomEvent<Pedido>(EVENTO, { detail: p }))

const PARA_QUE: Record<SiteConta, string> = {
  youtube: 'Só quando um download pedir login ou “confirme que não é um robô”.',
  instagram: 'Só para baixar Reels e posts que pedem login.',
}
const ENCERRAR: Record<SiteConta, string> = {
  youtube: 'https://myaccount.google.com/device-activity', instagram: 'https://www.instagram.com/accounts/login_activity/',
}

function LinhaSite({ s, ocupado, focado, entrar, pronto, cancelar, sair }:
  { s: ContaSite; ocupado: boolean; focado: boolean; entrar: () => void; pronto: () => void; cancelar: () => void; sair: () => void }) {
  const P = PLATAFORMA[s.id]
  return (
    <li className="flex items-start gap-3.5 py-4">
      <P.icone className="mt-0.5 h-5 w-5 shrink-0" style={{ color: P.cor }} />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[14px] font-medium">{s.nome}</span>
          {s.conectada && !s.recusada && <Selo cor="verde" icone={CheckCircle2}>Conectada</Selo>}
          {s.recusada && <Selo cor="amarelo">Entre de novo</Selo>}
        </div>
        <p className="mt-0.5 text-[13px] leading-5 text-texto2">
          {s.recusada ? `O ${s.nome} não aceita mais este login. Isso acontece de tempos em tempos.` : s.conectada ? `Pronto. O app só usa quando o ${s.nome} pedir.` : PARA_QUE[s.id]}
        </p>
        {s.entrando && (
          <p role="status" className="mt-1.5 flex items-start gap-2 text-[13px] leading-5 text-texto">
            <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-primario-claro" />
            {s.conferindo ? 'Conferindo o login… pode levar até meio minuto.' : <span>Entre na janela que abriu e, quando aparecer a sua conta, <b>feche a janela</b> ou clique em “Já entrei”. Se ela não apareceu, veja na barra de tarefas.</span>}
          </p>
        )}
        {s.aviso && !s.entrando && <p className="mt-1.5 text-[13px] leading-5 text-atencao">{s.aviso}</p>}
      </div>
      {s.entrando ? (
        <span className="flex shrink-0 flex-col items-stretch gap-1.5">
          <Botao tam="sm" variante="primario" disabled={s.conferindo} onClick={pronto}>Já entrei</Botao>
          <Botao tam="sm" variante="fantasma" disabled={s.conferindo} onClick={cancelar}>Cancelar</Botao>
        </span>
      )
        : s.conectada && !s.recusada ? (
          <span className="flex shrink-0 flex-col items-stretch gap-1.5">
            {focado && <Botao tam="sm" variante="primario" icone={LogIn} disabled={ocupado} onClick={entrar}>Entrar de novo</Botao>}
            <Botao tam="sm" variante="fantasma" icone={LogOut} onClick={sair}>Sair</Botao>
          </span>
        )
          : <Botao tam="sm" variante={focado ? 'primario' : 'secundario'} icone={LogIn} disabled={ocupado} onClick={entrar}>Entrar</Botao>}
    </li>
  )
}

/** O quadro (montado uma vez no Layout). */
export function EntrarContas() {
  const [pedido, setPedido] = useState<Pedido | null>(null)
  useEffect(() => {
    const abrir = (e: Event) => setPedido((e as CustomEvent<Pedido>).detail ?? {})
    window.addEventListener(EVENTO, abrir)
    return () => window.removeEventListener(EVENTO, abrir)
  }, [])
  return pedido ? <Quadro pedido={pedido} fechar={() => setPedido(null)} /> : null
}

function Quadro({ pedido, fechar }: { pedido: Pedido; fechar: () => void }) {
  const toast = useToast()
  const { sistema, atualizarConfig, atualizarSistema } = useApp()
  const { dados, setDados, erro, recarregar } = useDados(apiContas.listar)
  const { dados: config, recarregar: relerConfig } = useDados(api.config)
  const entrando = dados?.sites.find((s) => s.entrando)
  const esperando = !!entrando
  useEffect(() => {
    if (!esperando) return
    const t = setInterval(() => { apiContas.listar().then(setDados).catch(() => {}) }, 1200)
    return () => clearInterval(t)
  }, [esperando, setDados])
  const antes = useRef<SiteConta | null>(null)
  const meu = useRef(false)          // o login começou neste quadro (e não em outra janela do app)
  // a janela de login fechou: diz como terminou e, se veio de um download, tenta de novo
  useEffect(() => {
    if (entrando) { antes.current = entrando.id; return }
    const s = dados?.sites.find((x) => x.id === antes.current)
    if (!s) return
    antes.current = null
    if (s.aviso || !s.conectada || s.recusada) return
    toast.ok(`Conta do ${s.nome} conectada.`)
    if (pedido.site === s.id && pedido.aoEntrar) { pedido.aoEntrar(); fechar() }
  }, [dados]) // eslint-disable-line react-hooks/exhaustive-deps

  const acao = (f: () => Promise<{ sites: ContaSite[] }>) => f().then(setDados).catch((e) => { toast.erro(e); recarregar() })
  const acesso = config?.acesso_claude ?? 'assinatura'
  const situacao = situacaoClaude(acesso, sistema?.claude ? { ...sistema.claude, tem_chave: config?.tem_chave ?? sistema.claude.tem_chave } : undefined)
  async function semIA() {
    try { await api.salvarConfig({ acesso_claude: 'offline' }); relerConfig(); atualizarConfig(); atualizarSistema(); toast.ok('Pronto: o app vai trabalhar sem IA.') } catch (e) { toast.erro(e) }
  }
  const sites = (dados?.sites ?? []).filter((s) => !pedido.site || s.id === pedido.site)     // veio de um erro: só o site que importa
  // com a janela de login aberta, clicar fora ou Esc não fecha (a pessoa clica aqui só para voltar ao app); o X avisa que cancelou
  return (
    <Modal aberto soNoBotao={esperando} titulo="Entrar nas suas contas (opcional)" largura="max-w-[620px]"
      fechar={() => { if (entrando && meu.current && !entrando.conferindo) { void apiContas.cancelar().catch(() => {}); toast.info('Login cancelado.') } fechar() }}>
      <p className="text-[13px] leading-5 text-texto2">O app funciona sem nenhuma delas. <b className="font-semibold text-texto">Isto não posta nada por você</b>: para postar, use a tela Publicar.</p>
      <ul className="mt-2 divide-y divide-linha">
        {!pedido.site && (
          <li className="flex items-start gap-3.5 py-4">
            <Sparkles className="mt-0.5 h-5 w-5 shrink-0 text-primario-claro" />
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-[14px] font-medium">Claude (IA)</span>
                {situacao?.ok && <Selo cor="verde" icone={CheckCircle2}>{acesso === 'offline' ? 'Sem IA' : 'Conectado'}</Selo>}
              </div>
              <p className="mt-0.5 text-[13px] leading-5 text-texto2">
                {acesso === 'offline' ? 'O app corta, edita e legenda sozinho, de graça.' : 'Extra pago: entende melhor as histórias e escreve ganchos mais caprichados. Sem ele, o app corta do mesmo jeito.'}
              </p>
              <Link to="/configuracoes?aba=ia#claude" onClick={fechar} className="mt-1 inline-block text-[13px] text-primario-claro hover:underline">Ver as opções de IA</Link>
            </div>
            {config && situacao && !situacao.ok && (
              <span className="flex shrink-0 flex-col items-end gap-1.5">
                {acesso === 'assinatura' && sistema?.claude.claude_code_instalado && <BotaoEntrarClaude tam="sm" />}
                <Botao tam="sm" variante="fantasma" onClick={semIA}>Usar sem IA</Botao>
              </span>
            )}
          </li>
        )}
        {sites.map((s) => (
          <LinhaSite key={s.id} s={s} ocupado={!!entrando} focado={pedido.site === s.id}
            entrar={() => { meu.current = true; void acao(() => apiContas.entrar(s.id)) }} pronto={() => acao(apiContas.pronto)} cancelar={() => acao(apiContas.cancelar)}
            sair={() => acao(async () => { const r = await apiContas.sair(s.id); toast.ok(`O login do ${s.nome} foi apagado deste PC.`); return r })} />
        ))}
      </ul>
      {erro && !dados && <p className="py-2 text-[13px] text-erro">{erro}</p>}
      <div className="mt-1 space-y-1.5 rounded-xl bg-painel2/60 px-4 py-3 text-[12px] leading-[18px] text-texto2">
        <p><b className="font-semibold text-texto">Prefira uma conta secundária, não a do seu canal.</b> O site pode limitar ou bloquear a conta usada para baixar. É raro com pouco uso, mas acontece.</p>
        <p>Você digita a senha na página do próprio site: o app não vê nem guarda a senha. Ele guarda só o login daquele site, protegido pelo Windows, neste PC. Baixe o que é seu ou o que você pode usar.</p>
        {sites.some((s) => s.conectada) && (
          <p>“Sair” apaga o login deste PC. Para encerrar também no site:{' '}
            {sites.filter((s) => s.conectada).map((s, i) => <span key={s.id}>{i > 0 && ' · '}<a href={ENCERRAR[s.id]} target="_blank" rel="noreferrer" className="text-primario-claro hover:underline">{s.nome}</a></span>)}</p>
        )}
      </div>
    </Modal>
  )
}

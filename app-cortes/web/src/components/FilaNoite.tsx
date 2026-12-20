// 1.6.1 (L4): fila da noite. Selo na lista de lotes, aviso na página do lote e cartão na tela Hoje.
import { PrevisaoFila } from './PrevisaoFila'   // 1.6.2: quando a fila termina
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, BadgeCheck, Check, CheckCircle2, Moon, Play, PlugZap, Sunrise, Trash2, X } from 'lucide-react'
import { useLiberarEspaco } from './Limpeza'
import { apiFila, rotuloEtapaFila, type NaFila } from '../api/fila'
import { apiPC } from '../api/pc'
import { MOCK } from '../api/client'
import { useToast } from './Toast'
import { Aviso, Botao, Cartao, Modal, Selo, useConfirmar } from './ui'
import { useApp } from '../lib/contexto'
import { useDados } from '../lib/hooks'
import { lerGuardado, gravarGuardado } from '../lib/guardado'

/** 1.6.2: onde a fila é marcada (Estúdio, revisão, Configurações e o cartão da tela Hoje). */
export const DICA_TOMADA = 'Deixe o PC na tomada e, se for notebook, com a tampa aberta.'

/** 1.6.2: corte aprovado sozinho pela fila "Analisar e gerar à noite" (Prontos, Publicar e Meus cortes). */
export function SeloAprovadoPeloApp({ className, curto }: { className?: string; curto?: boolean }) {
  // violeta (não amarelo): não vira um segundo aviso amarelo ao lado de "Passou da hora" e afins
  return <Selo cor="violeta" icone={BadgeCheck} className={className}
    titulo="Aprovado pelo app — confira antes de postar. A fila da noite escolheu e gerou este corte sem revisão.">{curto ? 'Confira antes de postar' : 'Aprovado pelo app — confira antes de postar'}</Selo>
}

const CHAVE_RECUSA = 'abrir-com-windows-recusado-em'

/** 1.6.2: ao pôr um lote na fila da noite, oferece "Abrir o Estúdio quando o Windows ligar" (se estiver desligado).
 *  Quem disse "Agora não" não é perguntado de novo por 7 dias. */
export function useOferecerAbrirComWindows() {
  const confirmar = useConfirmar()
  const toast = useToast()
  return async function oferecer() {
    if (MOCK) return
    let pc
    try { pc = await apiPC.pc() } catch { return }
    const a = pc.abrir_com_windows
    if (!a.suportado || a.ligado) return
    const recusou = Number(lerGuardado(CHAVE_RECUSA, 0)) || 0
    if (Date.now() - recusou < 7 * 24 * 3600 * 1000) return
    const ok = await confirmar({
      titulo: 'Abrir o Estúdio quando o Windows ligar?',
      texto: (
        <div className="space-y-2">
          <p>Se o PC reiniciar de madrugada (atualização do Windows, queda de luz), o Estúdio abre quando você entrar no Windows e pergunta se continua a fila. Ainda na madrugada, ele continua sozinho depois de 60 segundos.</p>
          <p className="text-[13px] text-texto3">O app cria um atalho pequeno na pasta Inicializar do Windows (fica no disco C:, como o atalho da Área de Trabalho). Dá para desligar em Configurações › Sistema.</p>
          <p className="text-[13px] text-texto3">{DICA_TOMADA}</p>
        </div>
      ),
      confirmar: 'Ligar', cancelar: 'Agora não',
    })
    if (!ok) {
      gravarGuardado(CHAVE_RECUSA, Date.now())
      toast.info('Tudo bem. Se o PC reiniciar, a fila só volta quando você abrir o app.')
      return
    }
    try {
      await apiPC.abrirComWindows(true)
      toast.ok('Pronto: o Estúdio abre sozinho quando o Windows ligar.')
    } catch (e) {
      toast.erro(e)
    }
  }
}

export function SeloNoite({ noite }: { noite?: NaFila | null }) {
  if (!noite) return null
  return <Selo cor="violeta" icone={Moon} titulo={`Fila da noite: vai ${rotuloEtapaFila(noite.etapa, noite.gerar_depois)} ${noite.comeca}`}>Na fila da noite · {noite.hora}</Selo>
}

function useAcoesFila(aoMudar: () => void) {
  const toast = useToast()
  const { atualizarAtividade } = useApp()
  const [ocupado, setOcupado] = useState<string | null>(null)
  async function agora(lote: string) {
    setOcupado(`agora:${lote}`)
    try {
      const r = await apiFila.agora(lote)
      toast.ok(r?.esperando ? 'Vai começar logo depois do lote que está rodando agora.' : 'Começou agora. Dá para acompanhar no topo da tela.')
      aoMudar()
      atualizarAtividade()
    } catch (e) {
      toast.erro(e)
    } finally {
      setOcupado(null)
    }
  }
  async function tirar(lote: string) {
    setOcupado(`tirar:${lote}`)
    try {
      await apiFila.tirar(lote)
      toast.ok('Saiu da fila da noite.')
      aoMudar()
    } catch (e) {
      toast.erro(e)
    } finally {
      setOcupado(null)
    }
  }
  return { agora, tirar, ocupado }
}

/** Página do lote: "Na fila da noite: vai gerar os vídeos hoje à 01:00" + Começar agora / Tirar da fila. */
export function AvisoNoite({ lote, noite, aoMudar, className }: { lote: string; noite?: NaFila | null; aoMudar: () => void; className?: string }) {
  const { agora, tirar, ocupado } = useAcoesFila(aoMudar)
  if (!noite) return null
  return (
    <Aviso icone={Moon} className={className} titulo={`Na fila da noite: vai ${rotuloEtapaFila(noite.etapa, noite.gerar_depois)} ${noite.comeca}`}
      acao={<span className="flex flex-wrap gap-2">
        <Botao tam="sm" variante="primario" icone={Play} carregando={ocupado === `agora:${lote}`} onClick={() => agora(lote)}>Começar agora</Botao>
        <Botao tam="sm" icone={X} carregando={ocupado === `tirar:${lote}`} onClick={() => tirar(lote)}>Tirar da fila</Botao>
      </span>}>
      Deixe o app aberto (pode fechar a janela: ele fica perto do relógio). Um lote por vez; se o PC estiver desligado nessa hora, fica para a noite seguinte.
      {noite.gerar_depois && <> De manhã os vídeos estão prontos, com o selo “Aprovado pelo app”: confira antes de postar.</>}
    </Aviso>
  )
}

/** Tela Hoje: o que vai rodar à noite (some quando a fila está vazia). */
export function CartaoFilaNoite() {
  const fila = useDados(apiFila.ver, [], 30000)
  const { agora, tirar, ocupado } = useAcoesFila(fila.recarregar)
  const d = fila.dados
  const toast = useToast()
  const avisos = d?.avisos ?? []
  if (!d || (d.itens.length === 0 && avisos.length === 0)) return null
  async function entendi(lote: string) {
    try {
      await apiFila.fecharAviso(lote)
      fila.recarregar()
    } catch (e) {
      toast.erro(e)
    }
  }
  return (
    <Cartao className="overflow-hidden">
      <div className="flex items-center gap-2 border-b border-linha px-5 py-3.5">
        <Moon className="h-4 w-4 text-texto2" />
        <h2 className="text-[16px] font-semibold">Fila da noite</h2>
        {d.itens.length > 0 && <span className="ml-auto text-[13px] text-texto2">Começa {d.comeca}</span>}
      </div>
      {avisos.map((a) => (
        <Aviso key={a.lote} tipo="alerta" icone={AlertTriangle} className="m-4 mb-0" titulo={a.nome}
          acao={<span className="flex flex-wrap gap-2">
            <Link to={`/lotes/${encodeURIComponent(a.lote)}`} className="inline-flex h-8 items-center rounded-lg px-2 text-[13px] font-medium hover:underline">Abrir o lote</Link>
            <Botao tam="sm" icone={Check} onClick={() => entendi(a.lote)}>Entendi</Botao>
          </span>}>
          {a.texto}
        </Aviso>
      ))}
      <ul className="divide-y divide-linha">
        {d.itens.map((it) => (
          <li key={it.lote} className="flex flex-wrap items-center gap-3 px-5 py-3">
            <span className="num w-5 text-[13px] text-texto3">{it.posicao}º</span>
            <span className="min-w-0 flex-1">
              <Link to={`/lotes/${encodeURIComponent(it.lote)}`} className="block truncate text-[14px] font-medium hover:underline">{it.nome}</Link>
              <span className="block text-[12px] text-texto3">Vai {rotuloEtapaFila(it.etapa, it.gerar_depois)}</span>
            </span>
            <Botao tam="sm" icone={Play} carregando={ocupado === `agora:${it.lote}`} onClick={() => agora(it.lote)}>Começar agora</Botao>
            <Botao tam="sm" variante="fantasma" icone={X} carregando={ocupado === `tirar:${it.lote}`} onClick={() => tirar(it.lote)}>Tirar</Botao>
          </li>
        ))}
      </ul>
      {d.itens.length > 0 && <PrevisaoFila chave={d.itens.map((it) => `${it.lote}:${it.etapa}`).join(',')} className="border-t border-linha px-5 pt-2.5" />}
      {d.itens.length > 0 && <p className="flex items-center gap-1.5 border-t border-linha px-5 py-2.5 text-[12px] text-texto3"><PlugZap className="h-3.5 w-3.5 shrink-0" aria-hidden />Deixe o app aberto. Um lote por vez, das {d.hora} até 6 h depois. {DICA_TOMADA}</p>}
    </Cartao>
  )
}

/** 1.6.2: tela Hoje, "O que a noite fez": vídeos feitos, o que falhou (e por quê) e o que pede uma olhada.
 *  Some com "Entendi" (ou na noite seguinte). */
export function CartaoNoiteFez() {
  const fila = useDados(apiFila.ver, [], 60000)
  const toast = useToast()
  const { liberar, limpando } = useLiberarEspaco()
  const rel = fila.dados?.relatorio
  if (!rel || !rel.lotes.length) return null
  async function entendi() {
    try { await apiFila.fecharRelatorio(); fila.recarregar() } catch (e) { toast.erro(e) }
  }
  const total = rel.lotes.reduce((n, l) => n + (l.feitos ?? 0), 0)
  // o rodapé "aprovados pelo app" só quando algum lote gerou vídeo aprovado pelo app
  const temAprovados = rel.lotes.some((l) => (l.conferir ?? []).some((c) => c.motivo === 'aprovado pelo app'))
  const link = (lote: string) => `/lotes/${encodeURIComponent(lote)}`
  const ehDisco = (m: string) => /espaço|disco|cheio|no space/i.test(m)
  return (
    <Cartao className="overflow-hidden" aria-labelledby="noite-fez">
      <div className="flex items-center gap-2 border-b border-linha px-5 py-3.5">
        <Sunrise className="h-4 w-4 text-texto2" aria-hidden />
        <h2 id="noite-fez" className="text-[16px] font-semibold">O que a noite fez</h2>
        <span className="num ml-auto text-[13px] text-texto2">{total} {total === 1 ? 'vídeo pronto' : 'vídeos prontos'}</span>
      </div>
      <ul className="divide-y divide-linha">
        {rel.lotes.map((l) => {
          // 1.6.3: "mantido" = a nova tentativa falhou, mas o vídeo de antes continua pronto: não é falha
          const falhas = (l.falhas ?? []).filter((f) => !f.mantido)
          const mantidos = (l.falhas ?? []).filter((f) => f.mantido)
          const conferir = l.conferir ?? []
          const disco = falhas.some((f) => ehDisco(f.motivo)) || ehDisco(l.erro ?? '')
          return (
            <li key={l.lote} className="px-5 py-3">
              <div className="flex flex-wrap items-center gap-2">
                {l.etapa === 'gerou' && !falhas.length
                  ? <CheckCircle2 className="h-4 w-4 shrink-0 text-sucesso" aria-hidden />
                  : <AlertTriangle className="h-4 w-4 shrink-0 text-atencao" aria-hidden />}
                <Link to={link(l.lote)} className="min-w-0 flex-1 truncate text-[14px] font-medium text-primario-claro underline decoration-primario-claro/40 underline-offset-2 hover:decoration-primario-claro">{l.nome}</Link>
                <span className="text-[13px] text-texto2">
                  {l.etapa === 'gerou' ? `${l.feitos ?? 0} ${(l.feitos ?? 0) === 1 ? 'pronto' : 'prontos'}` : l.etapa === 'so_analisou' ? 'Só analisou' : 'Não terminou'}
                </span>
              </div>
              {l.erro && <p className="mt-1 pl-6 text-[13px] leading-5 text-texto2">{l.erro}</p>}
              {falhas.length > 0 && (
                <ul className="mt-1 space-y-0.5 pl-6 text-[13px] leading-5 text-texto2">
                  {falhas.map((f) => <li key={f.id}><span className="font-medium text-texto">{f.titulo}</span>: não saiu ({f.motivo})</li>)}
                </ul>
              )}
              {mantidos.length > 0 && (
                <ul className="mt-1 space-y-0.5 pl-6 text-[13px] leading-5 text-texto3">
                  {mantidos.map((f) => <li key={f.id}><span className="text-texto2">{f.titulo}</span>: a nova tentativa não deu certo; o vídeo anterior continua valendo</li>)}
                </ul>
              )}
              {(falhas.length > 0 || l.etapa !== 'gerou') && (
                <div className="mt-2 flex flex-wrap gap-2 pl-6">
                  <Link to={link(l.lote)} className="inline-flex h-8 items-center rounded-lg border border-linha bg-painel2 px-2.5 text-[13px] font-medium hover:border-linha2">
                    {l.etapa === 'so_analisou' ? 'Revisar e gerar' : 'Ver e gerar de novo'}
                  </Link>
                  {disco && <Botao tam="sm" icone={Trash2} carregando={limpando} onClick={liberar}>Liberar espaço</Botao>}
                </div>
              )}
              {conferir.length > 0 && (
                <p className="mt-1.5 pl-6 text-[13px] leading-5 text-texto3">
                  Para conferir:{' '}
                  {conferir.map((c, k) => (
                    <span key={`${c.id}-${k}`}>{k > 0 && ' · '}
                      <Link to={link(l.lote)} className="text-texto2 underline underline-offset-2 hover:text-texto">{c.titulo}</Link>
                      {c.motivo !== 'aprovado pelo app' && <> ({c.motivo})</>}
                    </span>
                  ))}
                </p>
              )}
            </li>
          )
        })}
      </ul>
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-linha px-5 py-2.5">
        <span className="text-[12px] text-texto3">{temAprovados ? 'Os cortes foram aprovados pelo app: assista antes de postar. Dá para revisar e gerar de novo.' : 'Some quando você clicar em Entendi (ou na próxima noite).'}</span>
        <Botao tam="sm" icone={Check} onClick={entendi}>Entendi</Botao>
      </div>
    </Cartao>
  )
}

/** 1.6.2: ao abrir o app depois de ele ficar fechado (ou o PC reiniciar) na hora da fila: "Continuar agora?". */
export function PerguntaRetomarFila() {
  const toast = useToast()
  const [ret, setRet] = useState<{ desde: number; lotes: string[]; auto_em?: number } | null>(null)
  const [agoraS, setAgoraS] = useState(Date.now() / 1000)
  // aberto pelo Windows na hora da fila: contagem de 60 s e o app continua sozinho (o servidor também conta)
  useEffect(() => {
    if (!ret?.auto_em) return
    const t = setInterval(() => {
      const s = Date.now() / 1000
      setAgoraS(s)
      if (s >= (ret.auto_em ?? 0)) { setRet(null); toast.ok('A fila da noite continuou.') }
    }, 500)
    return () => clearInterval(t)
  }, [ret, toast])
  const [ocupado, setOcupado] = useState<'agora' | 'noite' | null>(null)
  const visto = useRef(false)
  useEffect(() => {
    if (MOCK || visto.current) return
    visto.current = true
    // o servidor confere ao abrir; pergunta de novo em alguns segundos se a resposta ainda não estava pronta
    let n = 0
    const ver = () => apiFila.ver().then((d) => { if (d.retomar) setRet(d.retomar); else if (++n < 3) setTimeout(ver, 8000) }).catch(() => {})
    ver()
  }, [])
  async function responder(quando: 'agora' | 'noite') {
    setOcupado(quando)
    try {
      const d = await apiFila.retomar(quando)
      toast.ok(quando === 'agora' ? 'A fila continua agora, um lote por vez.' : `Fica para a próxima noite (${d.hora}).`)
      setRet(null)
    } catch (e) {
      toast.erro(e)
    } finally {
      setOcupado(null)
    }
  }
  if (!ret) return null
  if (ret.auto_em) {
    const falta = Math.max(0, Math.ceil(ret.auto_em - agoraS))
    return (
      <Modal aberto fechar={() => setRet(null)} titulo="A fila da noite não terminou">
        <p className="text-[14px] leading-6 text-texto2">O PC reiniciou na hora da fila. Ainda {ret.lotes.length === 1 ? 'falta' : 'faltam'}: <span className="font-medium text-texto">{ret.lotes.join(', ')}</span>.</p>
        <p className="num mt-2 text-[15px] font-medium text-texto" aria-live="polite">Continuando a fila em {falta} s…</p>
        <p className="mt-1 text-[13px] leading-5 text-texto3">Fechar esta janela não para a contagem. Para deixar para a próxima noite, clique em “Hoje à noite”.</p>
        <div className="mt-5 flex flex-wrap justify-end gap-2">
          <Botao variante="fantasma" icone={Moon} carregando={ocupado === 'noite'} onClick={() => responder('noite')}>Hoje à noite</Botao>
          <Botao variante="primario" icone={Play} carregando={ocupado === 'agora'} onClick={() => responder('agora')}>Agora</Botao>
        </div>
      </Modal>
    )
  }
  return (
    <Modal aberto fechar={() => void responder('noite')} titulo="A fila da noite não terminou">
      <p className="text-[14px] leading-6 text-texto2">O app ficou fechado (ou o PC reiniciou) na hora da fila. Ainda {ret.lotes.length === 1 ? 'falta' : 'faltam'}: <span className="font-medium text-texto">{ret.lotes.join(', ')}</span>.</p>
      <p className="mt-2 text-[14px] leading-6 text-texto2">Continuar agora? O PC pode ficar mais lento enquanto isso. Se fechar esta janela, a fila continua hoje à noite.</p>
      <div className="mt-5 flex flex-wrap justify-end gap-2">
        <Botao variante="fantasma" icone={Moon} carregando={ocupado === 'noite'} onClick={() => responder('noite')}>Hoje à noite</Botao>
        <Botao variante="primario" icone={Play} carregando={ocupado === 'agora'} onClick={() => responder('agora')}>Agora</Botao>
      </div>
    </Modal>
  )
}

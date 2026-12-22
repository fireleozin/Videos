// A conversa do Destaq Cut: o que a pessoa pediu, os cartões de resposta e o campo.
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { ArrowDown, CloudOff, Ear, Loader2, RotateCcw } from 'lucide-react'
import { Botao } from '../../components/ui'
import { cx } from '../../lib/formato'
import type { Mensagem } from '../../lib/destaq/controle'
import type { RespostaChat, RespostaPedido } from '../../api/tiposDestaq'
import { useEditor } from './editor'
import { BotaoSugerir, CampoChat } from './chat/CampoChat'
import { naoOuvi, semOuvir, useOuvirDeNovo } from './chat/acoes'
import { Cartao, Exemplo, Extras } from './chat/Cartao'
import { exemplosDaFala } from './chat/exemplos'
import { cancelarEspera, useEsperasIA } from './chat/esperaIA'
import { Lendo } from './chat/PedidoIA'
import { levadaPeloApp, quemRolou, rolarPeloApp } from './chat/pe'
import { aoResponderEscrevendo } from './chat/perguntas'

export function Chat() {
  const { id, conversa, controle, projeto } = useEditor()
  const lendo = useEsperasIA(id, controle)
  const caixa = useRef<HTMLDivElement>(null)
  const miolo = useRef<HTMLDivElement>(null)
  const noFim = useRef(true)
  /** a pessoa respondeu um cartão: a resposta do app aparece, esteja a conversa onde estiver */
  const quer = useRef(false)
  const altura = useRef(0), falta = useRef(0)      // falta: quanto há abaixo do que se vê
  const [novas, setNovas] = useState(false)
  // "Tentar de novo" repete a frase: a que falhou sai da conversa
  const [trocadas, setTrocadas] = useState<string[]>([])
  const visiveis = conversa.filter((m) => !trocadas.includes(m.id))

  const descer = useCallback(() => {
    const c = caixa.current, u = miolo.current?.lastElementChild
    if (!c) return
    rolarPeloApp(c, c.scrollHeight, true)
    // resposta mais alta que a conversa (celular): mostra do começo dela, senão a pergunta fica escondida
    if (u?.id && u.getBoundingClientRect().height > c.clientHeight - 24) rolarPeloApp(c, c.scrollTop + u.getBoundingClientRect().top - c.getBoundingClientRect().top - 8, true)
    falta.current = c.scrollHeight - c.scrollTop - c.clientHeight
    noFim.current = true
    setNovas(false)
  }, [])
  const ult = visiveis[visiveis.length - 1]
  const antes = useRef(ult?.id)
  useLayoutEffect(() => {
    if (antes.current === ult?.id) return
    antes.current = ult?.id
    if (noFim.current || quer.current || levadaPeloApp(caixa.current) || ult?.de === 'eu') descer(); else if (ult) setNovas(true)
    if (ult?.de === 'app') quer.current = false
  }, [ult, descer])
  // cartão que abriu, campo que cresceu, aba que voltou: quem estava no fim continua no fim
  useEffect(() => {
    const c = caixa.current, m = miolo.current
    if (!c || !m) return
    const o = new ResizeObserver(() => {
      if (!c.clientHeight) return
      if (!antes.current) c.scrollTop = 0        // convite: começa pelo título
      else if (noFim.current) { if (falta.current > 4) descer(); else rolarPeloApp(c, c.scrollHeight, true) }
      else if (c.scrollTop === 0 && altura.current > 0) c.scrollTop = altura.current
    })
    o.observe(c); o.observe(m)
    return () => o.disconnect()
  }, [descer])

  const responder = useCallback((m: string, pend: string, opcao: string, texto = '', parte?: number) => { noFim.current = true; quer.current = true; return controle.responder(m, pend, opcao, texto, parte) }, [controle])

  // com várias perguntas abertas, vale a do cartão em que a pessoa tocou em "Escrever a resposta"
  const [alvo, setAlvo] = useState<string | null>(null)
  useEffect(() => aoResponderEscrevendo(setAlvo), [])
  // a pergunta pela metade que ainda espera resposta: a próxima frase completa
  const completar = useMemo(() => {
    // vale a resposta que está no projeto: a pergunta pode ter mudado depois que o cartão nasceu
    const viva = (r?: RespostaChat, p?: string | null, ja?: string | null) => {
      const x = p && !ja ? projeto.pendencias.find((y) => y.id === p) : undefined
      const agora = x ? (x.resposta?.tipo ? x.resposta : r) : undefined
      return agora?.tipo === 'completar' ? { pend: p!, pergunta: agora.pergunta || agora.resumo } : null
    }
    for (const soAlvo of alvo ? [true, false] : [false]) for (const m of [...visiveis].reverse()) {
      const inteira = viva(m.resposta, m.pendencia, m.respondida)
      if (inteira && (!soAlvo || inteira.pend === alvo)) return { m: m.id, parte: undefined, ...inteira }
      for (const [k, x] of (m.resposta?.partes ?? []).entries()) { const v = viva(x, x.pendencia, m.partesRespondidas?.[k]); if (v && (!soAlvo || v.pend === alvo)) return { m: m.id, parte: k, ...v } }
    }
    return null
  }, [visiveis, projeto.pendencias, alvo])
  const primeira = !visiveis.length && !lendo.length
  // a última frase da pessoa que o app já respondeu: o que veio antes dela está superado
  const respondida = visiveis.reduce((ate, m, k) => (m.de === 'eu' && visiveis.slice(k + 1).some((x) => x.de === 'app') ? k : ate), -1)

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="relative min-h-0 flex-1">
        <div ref={caixa} data-rolagem tabIndex={0} role="log" aria-label="Conversa" aria-live="polite" aria-relevant="additions"
          onScroll={(e) => {
            const c = e.currentTarget
            if (!c.clientHeight) return
            altura.current = c.scrollTop
            falta.current = c.scrollHeight - c.scrollTop - c.clientHeight
            // o cartão ainda pode crescer depois que o app desceu até ele: quem estava no fim continua no fim
            noFim.current = quemRolou(c) === 'fim' || falta.current < 48
            if (noFim.current && novas) setNovas(false)
          }}
          className="h-full overflow-y-auto overscroll-contain px-3 focus-visible:outline-offset-[-2px]">
          <div ref={miolo} className="flex min-h-full flex-col justify-end gap-2.5 py-3">
            {visiveis.length ? visiveis.map((m, k) => (m.de === 'eu'
              ? <Minha key={m.id} m={m} deNovo={() => { setTrocadas((x) => [...x, m.id]); void controle.pedir(m.texto, m.agulha ?? null, m.selecionado ?? null) }} />
              : <DoApp key={m.id} m={m} pergunta={[...visiveis.slice(0, k)].reverse().find((x) => x.de === 'eu')} velho={k < respondida} responder={responder} />)) : primeira && <Convite />}
            {/* pedidos à IA de antes de sair do projeto ou recarregar */}
            {lendo.map((x) => (
              <div key={x.pedido} role="group" aria-label="Pedido à IA" className="dc-toque flex flex-col gap-2.5">
                <Minha m={{ id: x.pedido, de: 'eu', texto: x.frase }} deNovo={() => {}} />
                <div className="rounded-card border border-linha bg-painel2/60 px-3 py-2.5"><Lendo pedido={x.pedido} cancelar={() => cancelarEspera(id, x.pedido)} /></div>
              </div>
            ))}
          </div>
        </div>
        {novas && <Botao tam="sm" icone={ArrowDown} onClick={descer} className="!absolute bottom-2 left-1/2 -translate-x-1/2 border-linha2 !bg-painel3 shadow-flutua">Novas respostas</Botao>}
      </div>
      <CampoChat primeira={primeira} completar={completar && { pergunta: completar.pergunta, desistir: () => responder(completar.m, completar.pend, 'nao', '', completar.parte).then(() => {}) }}
        mandar={(frase, agulha, selecionado) => {
          if (completar) void responder(completar.m, completar.pend, 'texto', frase, completar.parte)
          else void controle.pedir(frase, agulha, selecionado)
        }} />
    </div>
  )
}

/** Leva a conversa até um cartão (botão "Responder no chat" da aba Pedidos). */
export function mostrarCartao(id: string) {
  const el = document.getElementById(`dc-msg-${id}`)
  if (!el) return
  el.scrollIntoView({ block: 'nearest' })
  el.focus({ preventScroll: true })
}

function Minha({ m, deNovo }: { m: Mensagem; deNovo: () => void }) {
  const { salvar, ocupado, discoCheio, semGuarda } = useEditor()
  const esperando = m.estado === 'mandando' && salvar === 'esperando_app'
  return (
    <div className="flex flex-col items-end gap-1">
      <p className="max-w-[88%] whitespace-pre-wrap break-words rounded-card rounded-br-[4px] border border-linha2 bg-painel3 px-3 py-2 text-[14px] leading-5 text-texto">{m.texto}</p>
      {esperando ? <span role="status" className="flex items-start gap-1.5 text-[12px] leading-4 text-atencao"><CloudOff className="mt-px h-3.5 w-3.5 shrink-0" aria-hidden />{discoCheio !== null ? 'Ainda não foi: o disco encheu. Seu pedido entra quando houver espaço.' : semGuarda ? 'Ainda não foi guardado. Não feche esta tela.' : ocupado ? 'Guardado. O app está ocupado agora.' : 'Guardado. Entra quando o app abrir.'}</span>
        : m.estado === 'desfeita' ? <span role="status" className="text-[12px] text-texto2">Desfeito. Não vai entrar.</span>
        : m.estado === 'mandando' ? <Demora />
          : m.estado === 'erro' && <span className="flex items-center gap-2 text-[13px] text-texto2">Não foi.<Botao tam="sm" icone={RotateCcw} onClick={deNovo}>Tentar de novo</Botao></span>}
    </div>
  )
}
/** Só aparece quando a resposta demora: a maioria chega antes de dar para ler. */
function Demora() {
  const [v, setV] = useState(false)
  useEffect(() => { const t = setTimeout(() => setV(true), 500); return () => clearTimeout(t) }, [])
  return v ? <span className="flex items-center gap-1.5 text-[12px] text-texto2"><Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden />Fazendo…</span> : null
}

function DoApp({ m, pergunta, velho, responder }: { m: Mensagem; pergunta?: Mensagem; velho: boolean; responder: (m: string, pend: string, opcao: string, texto?: string, parte?: number) => Promise<RespostaPedido | null> }) {
  const { controle } = useEditor()
  const r = m.resposta ?? { tipo: 'info' as const, resumo: m.texto }
  const base = { frase: pergunta?.texto ?? '', agulha: pergunta?.agulha, selecionado: pergunta?.selecionado, velho }
  const alvo = { id: `dc-msg-${m.id}`, tabIndex: -1, className: 'rounded-card outline-none focus:ring-2 focus:ring-primario-borda' }
  if (r.tipo !== 'varios') {
    return <div {...alvo}><Cartao key={m.pendencia ?? ''} {...base} reabrir={r.guardado ? () => controle.responderDeNovo(m.id) : undefined} naoFoi={m.naoFoi} resposta={r} pendencia={m.pendencia} respondida={m.respondida} marcar={(o) => controle.marcar(m.id, { respondida: o })}
      responder={(o, txt) => (m.pendencia ? responder(m.id, m.pendencia, o, txt) : undefined)} /></div>
  }
  const partes = r.partes ?? []
  const marcarParte = (k: number, o: string) => controle.marcar(m.id, { partesRespondidas: { ...controle.ler().conversa.find((x) => x.id === m.id)?.partesRespondidas, [k]: o } })
  return (
    <div {...alvo} className={`flex flex-col gap-1.5 ${alvo.className}`} role="group" aria-label={`${partes.length} pedidos`}>
      {r.resumo && <p className="text-[14px] leading-5 text-texto2">{r.resumo}</p>}
      {partes.map((p, k) => {
        const pend = p.pendencia ?? null
        return <Cartao key={`${k}:${pend ?? ''}`} {...base} naoFoi={m.naoFoi} resposta={p} pendencia={pend} respondida={m.partesRespondidas?.[k]} marcar={(o) => marcarParte(k, o)} responder={(o, txt) => (pend ? responder(m.id, pend, o, txt, k) : undefined)} />
      })}
      {!!r.botoes?.length && <Extras {...base} velho={false} resposta={r} respondida={m.respondida} marcar={(o) => controle.marcar(m.id, { respondida: o })} responder={() => {}} />}
    </div>
  )
}

/** A conversa ainda vazia: numa olhada a pessoa entende que é só falar. Some assim que ela pede a primeira coisa. */
function Convite() {
  const { fala, projeto, preparo, escreverNoChat, largura } = useEditor()
  const surdos = semOuvir(projeto, preparo), ouvirDeNovo = useOuvirDeNovo()
  const celular = largura === 'celular', baixo = largura !== 'pc'
  const exemplos = useMemo(() => exemplosDaFala(fala), [fala])
  const ouvindo = projeto.videos.some((v) => fala?.[v.id]?.estado === 'ouvindo')
  return (
    <div className={cx('flex flex-col', baixo ? 'gap-2' : 'my-auto gap-3 py-2')}>
      <div>
        <h2 className={cx('font-titulo font-bold tracking-[-0.02em] text-texto', baixo ? 'text-[18px] leading-6' : 'text-[22px] leading-7')}>Diga o que quer</h2>
        <p className={cx('mt-0.5 text-texto2', baixo ? 'text-[13px] leading-[18px]' : 'text-[14px] leading-[21px]')}>{baixo ? `${celular ? 'Toque' : 'Clique'} em Falar e peça. Tudo tem Desfazer.` : 'Clique em Falar e peça do seu jeito. O app faz na hora, e tudo tem Desfazer.'}</p>
      </div>
      {surdos.length > 0 && (
        <div role="status" className="dc-toque flex flex-wrap items-center gap-2 text-[13px] leading-[19px] text-texto"><span className="min-w-0 flex-1 basis-[200px]">{naoOuvi(surdos.map((v) => v.nome))}</span>
          <Botao tam="sm" icone={Ear} onClick={ouvirDeNovo}>Ouvir de novo</Botao></div>
      )}
      <div className="dc-toque flex flex-col gap-1.5" role="group" aria-label="Exemplos">
        <p className={cx('text-[13px] text-texto2', baixo && 'sr-only')}>Por exemplo:</p>
        <div className={cx('flex gap-1.5', largura === 'pc' ? 'flex-col' : 'flex-wrap')}>{exemplos.map((e) => <Exemplo key={e} frase={e} largo={largura === 'pc'} usar={() => escreverNoChat(e)} />)}</div>
      </div>
      {ouvindo && <p className="text-[13px] leading-[19px] text-texto2">Ainda estou ouvindo o vídeo. Já dá para pedir: o que depender da fala entra sozinho.</p>}
      {celular && <div className="flex items-center gap-2 text-[13px] text-texto2">Sem ideia? <BotaoSugerir /></div>}
    </div>
  )
}

// O campo do chat: texto que cresce, microfone, o ponto do vídeo ("aqui") e o escolhido ("isto") à vista, Sugerir pra mim.
// No celular tudo cabe em duas linhas, para sobrar conversa.
import { forwardRef, useEffect, useImperativeHandle, useLayoutEffect, useRef, useState } from 'react'
import { ArrowUp, Info, Loader2, MapPin, MousePointer2, X } from 'lucide-react'
import { apiDestaq } from '../../../api/destaq'
import type { CorpoChat } from '../../../api/destaq'
import { BotaoMicrofone, toque } from '../../../components/CampoPedido'
import type { Demora } from '../../../components/CampoPedido'
import { useToast } from '../../../components/Toast'
import { Botao, BotaoIcone, Interruptor } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { gravarGuardado, lerGuardado, useGuardado } from '../../../lib/guardado'
import { finalMaisPerto } from '../../../lib/destaq/edl.ts'
import { useEditor } from '../editor'
import { mmssCurto } from '../nomes'
import { nomeCompleto } from './pedidos'
import { aoDevolverFrase } from './perguntas'

const MAX = 1500
const semFoco = (e: React.MouseEvent) => e.preventDefault()
type Agulha = CorpoChat['agulha']
/** O app carrega o que usa para ouvir assim que o projeto abre, e solta depois de 10 min parado: quem fala não espera. */
let aquecidoEm = 0
function aquecer() {
  if (Date.now() - aquecidoEm < 540000) return
  aquecidoEm = Date.now()
  void apiDestaq.aquecerDitado().catch(() => { aquecidoEm = 0 })
}
export interface CampoChatRef { focar: () => void }

export const CampoChat = forwardRef<CampoChatRef, {
  mandar: (frase: string, agulha: Agulha, selecionado: string | null) => void
  completar: { pergunta: string; desistir: () => void } | null
  /** nada foi pedido ainda: o microfone é a coisa mais chamativa da conversa */
  primeira?: boolean
}>(function CampoChat({ mandar, completar, primeira }, ref) {
  const { id, relogio, pontoDoChat, textoDoChat, selecao, escolher, itemEscolhido, trechoEscolhido, musicaEscolhida, projeto, largura, aba, foco } = useEditor()
  const chave = `destaq-rascunho:${id}`
  const [texto, mudarTexto] = useState(() => lerGuardado<string>(chave, ''))
  const [direto, setDireto] = useGuardado('destaq-falar-direto', false)
  const [aviso, setAviso] = useState<{ tipo: 'erro' | 'info'; texto: string } | null>(null)
  /** recado do app sobre o que ouviu (gravação cortada, som baixo): fica até a pessoa mandar ou gravar de novo */
  const [recado, setRecado] = useState<string | null>(null)
  const [ouvindo, setOuvindo] = useState(false)
  const [demora, setDemora] = useState<Demora | null>(null)
  useEffect(aquecer, [id])
  // o que está no campo veio do microfone: é a hora de perguntar se da próxima vez pode ir direto
  const [falado, setFalado] = useState(false)
  // o ponto do vídeo de quando o microfone abriu: "aqui" é lá, mesmo que a pessoa ande com o vídeo depois
  const [guardada, setGuardada] = useState<Agulha>(null)
  const guardadaRef = useRef<Agulha>(null)
  const campo = useRef<HTMLTextAreaElement>(null)
  const jaTeve = useRef(false)
  const celular = largura === 'celular'
  // Quantas vezes o campo já ficou vazio com texto antes (volta) ou depois (vai): é quando o Ctrl+Z e o Ctrl+Y do campo vazio
  // ainda são do texto, e não do projeto (useAtalhosEditor). Texto posto pela tela, ou mandado, recomeça a conta
  const passos = useRef({ volta: 0, vai: 0, antes: texto })
  const anotar = (volta: number, vai: number, antes: string) => {
    passos.current = { volta, vai, antes }
    const el = campo.current
    if (el) { el.toggleAttribute('data-volta-texto', volta > 0); el.toggleAttribute('data-vai-texto', vai > 0) }
  }
  const setTexto = (t: string) => { anotar(0, 0, t); mudarTexto(t) }
  const contar = (agora: string, jeito?: string) => {
    let { volta, vai } = passos.current
    const encheu = !passos.current.antes && !!agora, esvaziou = !!passos.current.antes && !agora
    if (jeito === 'historyUndo') { if (encheu) volta--; if (esvaziou) vai++ } else if (jeito === 'historyRedo') { if (encheu) vai--; if (esvaziou) volta++ } else { vai = 0; if (esvaziou) volta++ }
    anotar(Math.max(0, volta), Math.max(0, vai), agora)
  }
  const prender = (a: Agulha) => { guardadaRef.current = a; setGuardada(a) }

  useEffect(() => { gravarGuardado(chave, texto || undefined) }, [chave, texto])
  useEffect(() => {
    if (!texto && !ouvindo) { prender(null); setFalado(false); if (jaTeve.current) setRecado(null) }
    jaTeve.current = !!texto
  }, [texto, ouvindo])
  useLayoutEffect(() => {
    const el = campo.current
    if (!el || !el.offsetParent) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight + 2, celular ? 116 : 160)}px`
  }, [texto, aba, largura, foco, celular, ouvindo])

  /** Escreve pelo navegador, para o Ctrl+Z do campo continuar valendo. */
  const escrever = (t: string, tudo: boolean) => {
    const el = campo.current
    if (!el) { setTexto(t); return }
    el.focus({ preventScroll: true })
    const junta = !tudo && el.value.trim()
    if (tudo) el.select(); else el.setSelectionRange(el.value.length, el.value.length)
    const novo = junta ? `${/\s$/.test(el.value) ? '' : ' '}${t}` : t
    let ok = false
    try { ok = document.activeElement === el && document.execCommand('insertText', false, novo) } catch { /* navegador sem isso */ }
    if (!ok) setTexto(junta ? `${el.value}${novo}` : novo)
  }
  useImperativeHandle(ref, () => ({ focar: () => campo.current?.focus() }))
  const vez = useRef(textoDoChat.vez)
  useEffect(() => {
    if (textoDoChat.vez === vez.current) return
    vez.current = textoDoChat.vez
    // a aba pode estar abrindo agora
    const t = setTimeout(() => { if (textoDoChat.texto) escrever(textoDoChat.texto, true); else campo.current?.focus() }, 30)
    return () => clearTimeout(t)
  }, [textoDoChat]) // eslint-disable-line react-hooks/exhaustive-deps

  // "Não era isso": a frase volta com o ponto em que foi dita, sem passar por cima do que já está sendo escrito
  const cheio = !!texto.trim()
  useEffect(() => aoDevolverFrase((x) => { if (cheio) { if (x.deNovo) setRecado('Mande ou apague o que está escrito e toque de novo.'); return } setTexto(x.frase); if (x.agulha) prender(x.agulha) }), [cheio])
  // enquanto grava, o botão continua o mesmo: trocá-lo de lugar perderia a gravação
  const heroi = !!primeira && !completar && (!texto || ouvindo)

  // "isto": só o que tem id no projeto
  const isto = itemEscolhido ? nomeCompleto(itemEscolhido) : musicaEscolhida ? `Música "${musicaEscolhida.nome}"` : trechoEscolhido ? 'este pedaço do vídeo'
    : selecao?.tipo === 'risco' ? `palavra "${projeto.riscos.find((r) => r.id === selecao.id)?.texto ?? ''}"` : null

  const sobra = texto.trim().length - MAX
  const podeMandar = !!texto.trim() && sobra <= 0
  /** no celular, com o campo vazio, o lugar da direita é do Falar */
  const temMandar = !celular || !!texto.trim()
  const enviar = (t: string) => {
    const a = guardadaRef.current ?? pontoDoChat()
    mandar(t.trim(), a ? { video: a.video, s: a.s } : null, isto ? selecao!.id : null)
    setTexto('')
    prender(null)
    setAviso(null)
    // o teclado do celular desce: a resposta aparece no lugar dele
    if (toque()) campo.current?.blur()
  }

  const microfone = (
    <BotaoMicrofone grande destaque={heroi} curto={!celular || heroi ? undefined : texto ? 'icone' : 'nome'} className={celular && !heroi && !texto ? 'order-last' : undefined} rotulo="Falar" transcrever={apiDestaq.ditado} aoAviso={setAviso} aoDemorar={setDemora}
      aoComecar={() => { aquecer(); relogio.pausar(); setRecado(null); setOuvindo(true); prender(pontoDoChat()) }}
      aoTerminar={() => setOuvindo(false)}
      aoTexto={(t, recadoDoApp) => {
        setRecado(t.trim() ? recadoDoApp : recadoDoApp ?? 'Não ouvi nada. Fale mais perto e tente de novo.')
        if (!t.trim()) return
        // com recado, a pessoa confere antes, mesmo com "mandar assim que eu falar"
        const vaiDireto = direto && !recadoDoApp
        if (!vaiDireto) setFalado(true)
        const atual = campo.current?.value.trim() ?? ''
        if (vaiDireto) enviar(atual ? `${atual} ${t}` : t)
        else if (celular) setTexto(atual ? `${atual} ${t}` : t)        // sem abrir o teclado por cima do vídeo
        else escrever(t, false)
      }} />
  )

  return (
    <div data-campo-chat data-primeira={primeira || undefined} className={cx('dc-toque flex shrink-0 flex-col border-t border-linha bg-painel px-3', celular ? cx('pb-1.5', (heroi || completar) && 'pt-1.5') : 'pb-3 pt-2')}>
      {completar && (
        <div className="mb-1.5 flex items-center gap-2 rounded-lg border border-linha2 bg-painel2 py-0.5 pl-2.5 pr-0.5 text-[13px] text-texto">
          <span className="min-w-0 flex-1"><span className="block text-[12px] leading-4 text-texto2">Sua resposta para:</span><span className={cx('leading-[18px]', celular ? 'line-clamp-1' : 'line-clamp-2')}>{completar.pergunta}</span></span>
          <BotaoIcone icone={X} rotulo="Deixar esta pergunta de lado" className={celular ? '!w-11' : 'h-7 w-7'} onMouseDown={semFoco} onClick={completar.desistir} />
        </div>
      )}
      {/* no celular, a primeira vez e a hora de responder uma pergunta deixam o lugar para a conversa */}
      {(!celular || !(heroi || completar) || ouvindo || falado || isto) && <div className={cx('flex flex-wrap items-center gap-x-1.5 gap-y-1', celular ? '-mb-0.5 min-h-[44px]' : 'mb-1.5')}>
        {guardada
          ? <Etiqueta icone={MapPin} rotulo="Ponto" titulo="O ponto do vídeo de quando você abriu o microfone" soltar={ouvindo || (celular && falado) ? undefined : () => prender(null)} rotuloSoltar="Usar o ponto em que o vídeo está agora" celular={celular}><Hora guardada={guardada} /></Etiqueta>
          : <Etiqueta icone={MapPin} rotulo="Ponto" titulo={'Quando você diz "aqui", é este ponto do vídeo'} celular={celular}><Aqui relogio={relogio} /></Etiqueta>}
        {isto && <Etiqueta icone={MousePointer2} rotulo="Escolhido" titulo={'Quando você diz "isto", "maior" ou "mais", é o que está escolhido'} soltar={() => escolher(null)} rotuloSoltar="Soltar o que está escolhido" celular={celular}><span className={cx('truncate', celular ? 'max-w-[104px]' : 'max-w-[210px]')}>{isto}</span></Etiqueta>}
        {(ouvindo || falado) && <span className="ml-auto flex items-center">
          <Interruptor ligado={direto} mudar={setDireto} estados={{ ligado: 'Mandar assim que eu falar', desligado: 'Mandar assim que eu falar' }} />
        </span>}
        {celular && !ouvindo && !falado && !isto && <span className="ml-auto"><BotaoSugerir /></span>}
      </div>}
      <div className={cx('flex', celular ? cx('gap-1.5', heroi && 'flex-wrap') : 'flex-col')}>
        {celular && microfone}
        <div className={cx('relative min-w-0 flex-1', celular && ouvindo && 'hidden')}>
          <textarea ref={campo} rows={celular ? 1 : 2} value={texto} aria-label="Diga o que quer" aria-describedby={sobra > -200 || aviso || recado ? 'dc-chat-aviso' : undefined} aria-invalid={sobra > 0 || undefined}
            placeholder={completar ? 'Escreva só o que faltou' : heroi ? 'Ou escreva aqui' : celular ? 'Ex.: bota uma risada aqui' : 'Diga o que quer. Ex.: "bota uma risada aqui"'} enterKeyHint="send"
            onInput={(e) => contar(e.currentTarget.value, (e.nativeEvent as InputEvent).inputType)}
            onChange={(e) => mudarTexto(e.target.value)}
            onKeyDown={(e) => {
              if (e.key !== 'Enter' || e.shiftKey || e.nativeEvent.isComposing) return
              e.preventDefault()
              if (podeMandar) enviar(texto)
            }}
            className={cx('campo block resize-none overflow-y-auto py-[10px] leading-[22px]', temMandar && 'pr-14')} />
          {temMandar && <Botao variante="primario" icone={ArrowUp} aria-label="Mandar" title="Mandar (Enter). Shift+Enter pula linha" disabled={!podeMandar} onMouseDown={semFoco} onClick={() => enviar(texto)}
            className={cx('!absolute !px-0', celular ? 'bottom-px right-px' : 'bottom-1 right-1', celular ? '!h-11 !w-11' : 'h-9 w-9')} />}
        </div>
      </div>
      {demora && (
        <div role="status" aria-label="Está demorando" className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[13px] text-texto"><span className="mr-1">Está demorando.</span>
          <Botao tam="sm" onMouseDown={semFoco} onClick={demora.esperar}>Esperar</Botao>
          <Botao tam="sm" onMouseDown={semFoco} onClick={() => { demora.escrever(); setTimeout(() => campo.current?.focus(), 60) }}>Escrever</Botao></div>
      )}
      <div id="dc-chat-aviso" aria-live="polite" className="text-[12px] leading-4">
        {sobra > 0 ? <p className="mt-1 text-atencao"><Info className="mr-1 inline h-3.5 w-3.5 align-[-2px]" aria-hidden />Passou {sobra} {sobra === 1 ? 'letra' : 'letras'}. Mande em duas partes.</p>
          : aviso?.tipo === 'erro' ? <p role="alert" className="mt-1 text-atencao"><Info className="mr-1 inline h-3.5 w-3.5 align-[-2px]" aria-hidden />{aviso.texto}</p>
          : recado ? <p role="status" className="mt-1 text-atencao"><Info className="mr-1 inline h-3.5 w-3.5 align-[-2px]" aria-hidden />{recado}</p>
            : sobra > -200 ? <p className="num mt-1 text-texto2">Cabem mais {-sobra} {sobra === -1 ? 'letra' : 'letras'}.</p> : null}
      </div>
      {!celular && heroi && !ouvindo && <div className="mt-2 flex items-center gap-2 text-[13px] text-texto2">Sem ideia? <BotaoSugerir /></div>}
      {!celular && <div className={cx('flex gap-2', heroi ? 'order-first mb-2.5 mt-1' : 'mt-2')}>{microfone}{!ouvindo && !heroi && <BotaoSugerir />}</div>}
    </div>
  )
})

export function BotaoSugerir() {
  const { controle, largura } = useEditor()
  const toast = useToast()
  const [sugerindo, setSugerindo] = useState(false)
  const vivo = useRef(true)
  useEffect(() => { vivo.current = true; return () => { vivo.current = false } }, [])
  const sugerir = async () => {
    setSugerindo(true)
    try { await controle.sugerir() } catch (e) { toast.erro(e instanceof Error ? e.message : String(e)) } finally { if (vivo.current) setSugerindo(false) }
  }
  const dica = 'Põe ideias na lista, uma por linha, cada uma com Desfazer'
  // no celular o toque tem 44 px e o desenho, 32: sem encostar na linha de cima nem no campo
  return largura === 'celular'
    ? <Botao variante="fantasma" disabled={sugerindo} onMouseDown={semFoco} onClick={() => void sugerir()} title={dica} className="!h-11 !border-0 !bg-transparent !p-0 !text-[13px]">
      <span className="inline-flex h-8 items-center gap-1.5 rounded-[9px] border border-linha2 bg-painel2 px-2.5 text-texto">{sugerindo && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden />}Sugerir pra mim</span></Botao>
    : <Botao carregando={sugerindo} onMouseDown={semFoco} onClick={() => void sugerir()} title={dica} className="!h-11 !px-2.5 !text-[13px]">Sugerir pra mim</Botao>
}
function Etiqueta({ icone: Icone, rotulo, titulo, children, soltar, rotuloSoltar, celular }: { icone: typeof MapPin; rotulo: string; titulo: string; children: React.ReactNode; soltar?: () => void; rotuloSoltar?: string; celular: boolean }) {
  return (
    <span title={titulo} className={cx('inline-flex min-w-0 items-center gap-1 rounded-md border border-linha bg-painel2 pl-1.5 text-[12px] text-texto2', celular ? 'min-h-8' : 'h-7', !soltar && 'pr-2')}>
      <Icone className="h-3.5 w-3.5 shrink-0" aria-hidden />{rotulo}: <span className="flex min-w-0 font-medium text-texto">{children}</span>
      {soltar && <BotaoIcone icone={X} rotulo={rotuloSoltar!} className={cx('h-6 w-6 rounded-md', celular && '!w-11')} onMouseDown={semFoco} onClick={soltar} />}
    </span>
  )
}
/** Acompanha o vídeo sem redesenhar o chat. */
function Aqui({ relogio }: { relogio: ReturnType<typeof useEditor>['relogio'] }) {
  const el = useRef<HTMLSpanElement>(null)
  useEffect(() => { let antes = ''; return relogio.assinar((t) => { const x = mmssCurto(t); if (x !== antes && el.current) { antes = x; el.current.textContent = x } }) }, [relogio])
  return <span ref={el} className="num" />
}
function Hora({ guardada }: { guardada: NonNullable<Agulha> }) {
  const { edl } = useEditor()
  return <span className="num">{mmssCurto(finalMaisPerto(edl, guardada.video, guardada.s))}</span>
}

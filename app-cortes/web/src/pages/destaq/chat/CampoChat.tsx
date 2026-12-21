// O campo do chat: texto que cresce, microfone grande, "aqui" e "isto" à vista, Sugerir pra mim.
import { forwardRef, useEffect, useImperativeHandle, useLayoutEffect, useRef, useState } from 'react'
import { ArrowUp, Info, MapPin, MousePointer2, X } from 'lucide-react'
import type { CorpoChat } from '../../../api/destaq'
import { BotaoMicrofone } from '../../../components/CampoPedido'
import { useToast } from '../../../components/Toast'
import { Botao, BotaoIcone, Interruptor } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { gravarGuardado, lerGuardado, useGuardado } from '../../../lib/guardado'
import { finalMaisPerto } from '../../../lib/destaq/edl.ts'
import { useEditor } from '../editor'
import { mmssd } from '../nomes'
import { nomeCompleto } from './pedidos'

const MAX = 1500
const semFoco = (e: React.MouseEvent) => e.preventDefault()
type Agulha = CorpoChat['agulha']
export interface CampoChatRef { focar: () => void }

export const CampoChat = forwardRef<CampoChatRef, {
  mandar: (frase: string, agulha: Agulha, selecionado: string | null) => void
  completar: { pergunta: string; desistir: () => void } | null
}>(function CampoChat({ mandar, completar }, ref) {
  const { id, controle, relogio, agulha, textoDoChat, selecao, escolher, itemEscolhido, trechoEscolhido, musicaEscolhida, projeto, largura, aba, foco } = useEditor()
  const toast = useToast()
  const chave = `destaq-rascunho:${id}`
  const [texto, setTexto] = useState(() => lerGuardado<string>(chave, ''))
  const [direto, setDireto] = useGuardado('destaq-falar-direto', false)
  const [aviso, setAviso] = useState<{ tipo: 'erro' | 'info'; texto: string } | null>(null)
  const [ouvindo, setOuvindo] = useState(false)
  const [sugerindo, setSugerindo] = useState(false)
  // o ponto do vídeo de quando o microfone abriu: "aqui" é lá, mesmo que a pessoa ande com o vídeo depois
  const [guardada, setGuardada] = useState<Agulha>(null)
  const guardadaRef = useRef<Agulha>(null)
  const campo = useRef<HTMLTextAreaElement>(null)
  const celular = largura === 'celular'
  const prender = (a: Agulha) => { guardadaRef.current = a; setGuardada(a) }

  useEffect(() => { gravarGuardado(chave, texto || undefined) }, [chave, texto])
  useEffect(() => { if (!texto && !ouvindo) prender(null) }, [texto, ouvindo])
  useLayoutEffect(() => {
    const el = campo.current
    if (!el || !el.offsetParent) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight + 2, celular ? 116 : 160)}px`
  }, [texto, aba, largura, foco, celular])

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

  // "isto": só o que tem id no projeto
  const isto = itemEscolhido ? nomeCompleto(itemEscolhido) : musicaEscolhida ? `Música "${musicaEscolhida.nome}"` : trechoEscolhido ? 'este pedaço do vídeo'
    : selecao?.tipo === 'risco' ? `palavra "${projeto.riscos.find((r) => r.id === selecao.id)?.texto ?? ''}"` : null

  const sobra = texto.trim().length - MAX
  const podeMandar = !!texto.trim() && sobra <= 0
  const enviar = (t: string) => {
    const a = guardadaRef.current ?? agulha()
    mandar(t.trim(), a ? { video: a.video, s: a.s } : null, isto ? selecao!.id : null)
    setTexto('')
    prender(null)
    setAviso(null)
  }
  const sugerir = async () => {
    setSugerindo(true)
    try { await controle.sugerir() } catch (e) { toast.erro(e instanceof Error ? e.message : String(e)) } finally { setSugerindo(false) }
  }

  return (
    <div data-campo-chat className="dc-toque shrink-0 border-t border-linha bg-painel px-3 pb-3 pt-2">
      {completar && (
        <div className="mb-1.5 flex items-center gap-2 rounded-lg border border-linha2 bg-painel2 py-0.5 pl-2.5 pr-0.5 text-[13px] text-texto">
          <span className="min-w-0 flex-1 truncate">{completar.pergunta}</span>
          <BotaoIcone icone={X} rotulo="Deixar esta pergunta de lado" className={celular ? 'w-11' : 'h-7 w-7'} onMouseDown={semFoco} onClick={completar.desistir} />
        </div>
      )}
      <div className="mb-1.5 flex flex-wrap items-center gap-x-1.5 gap-y-1">
        {guardada
          ? <Etiqueta icone={MapPin} rotulo="aqui" titulo="O ponto do vídeo de quando você abriu o microfone" soltar={ouvindo ? undefined : () => prender(null)} rotuloSoltar="Usar o ponto em que o vídeo está agora" celular={celular}><Hora guardada={guardada} /></Etiqueta>
          : <Etiqueta icone={MapPin} rotulo="aqui" titulo={'Quando você diz "aqui", é este ponto do vídeo'} celular={celular}><Aqui relogio={relogio} /></Etiqueta>}
        <span className="ml-auto flex items-center" title="Ligado: o que você falar vai direto, sem conferir antes">
          <Interruptor ligado={direto} mudar={setDireto} estados={{ ligado: 'Mandar direto', desligado: 'Mandar direto' }} />
        </span>
        {isto && <Etiqueta icone={MousePointer2} rotulo="isto" titulo={'Quando você diz "isto", "maior" ou "mais", é o que está escolhido'} soltar={() => escolher(null)} rotuloSoltar="Soltar o que está escolhido" celular={celular}><span className="max-w-[210px] truncate">{isto}</span></Etiqueta>}
      </div>
      <div className="relative">
        <textarea ref={campo} rows={celular ? 1 : 2} value={texto} aria-label="Diga o que quer" aria-describedby={sobra > -200 || aviso ? 'dc-chat-aviso' : undefined} aria-invalid={sobra > 0 || undefined}
          placeholder={completar ? 'Escreva só o que faltou' : 'Diga o que quer. Ex.: "bota uma risada aqui"'} enterKeyHint="send"
          onChange={(e) => setTexto(e.target.value)}
          onKeyDown={(e) => {
            if (e.key !== 'Enter' || e.shiftKey || e.nativeEvent.isComposing) return
            e.preventDefault()
            if (podeMandar) enviar(texto)
          }}
          className="campo block resize-none overflow-y-auto py-[10px] pr-14 leading-[22px]" />
        <Botao variante="primario" icone={ArrowUp} aria-label="Mandar" title="Mandar (Enter). Shift+Enter pula linha" disabled={!podeMandar} onMouseDown={semFoco} onClick={() => enviar(texto)}
          className={cx('!absolute !px-0', celular ? 'bottom-px right-px' : 'bottom-1 right-1', celular ? 'h-11 w-11' : 'h-9 w-9')} />
      </div>
      <div id="dc-chat-aviso" aria-live="polite" className="text-[12px] leading-4">
        {sobra > 0 ? <p className="mt-1 text-atencao"><Info className="mr-1 inline h-3.5 w-3.5 align-[-2px]" aria-hidden />Passou {sobra} {sobra === 1 ? 'letra' : 'letras'}. Mande em duas partes.</p>
          : aviso?.tipo === 'erro' ? <p role="alert" className="mt-1 text-atencao"><Info className="mr-1 inline h-3.5 w-3.5 align-[-2px]" aria-hidden />{aviso.texto}</p>
            : sobra > -200 ? <p className="num mt-1 text-texto2">Cabem mais {-sobra} {sobra === -1 ? 'letra' : 'letras'}.</p> : null}
      </div>
      <div className="mt-2 flex gap-2">
        <BotaoMicrofone grande rotulo="Falar" exemploMock="escreve META BATIDA aqui" aoAviso={setAviso}
          aoComecar={() => { relogio.pausar(); setOuvindo(true); const a = agulha(); prender(a && { video: a.video, s: a.s }) }}
          aoTerminar={() => setOuvindo(false)}
          aoTexto={(t) => {
            if (!t.trim()) { setAviso({ tipo: 'erro', texto: 'Não ouvi nada. Fale mais perto do microfone.' }); return }
            const atual = campo.current?.value.trim() ?? ''
            if (direto) enviar(atual ? `${atual} ${t}` : t)
            else if (celular) setTexto(atual ? `${atual} ${t}` : t)        // sem abrir o teclado por cima do vídeo
            else escrever(t, false)
          }} />
        {!ouvindo && <Botao carregando={sugerindo} onMouseDown={semFoco} onClick={() => void sugerir()} title="Põe ideias na lista, uma por linha, cada uma com Desfazer" className="!h-11 !px-2.5 !text-[13px]">Sugerir pra mim</Botao>}
      </div>
    </div>
  )
})

function Etiqueta({ icone: Icone, rotulo, titulo, children, soltar, rotuloSoltar, celular }: { icone: typeof MapPin; rotulo: string; titulo: string; children: React.ReactNode; soltar?: () => void; rotuloSoltar?: string; celular: boolean }) {
  return (
    <span title={titulo} className={cx('inline-flex min-w-0 items-center gap-1 rounded-md border border-linha bg-painel2 pl-1.5 text-[12px] text-texto2', celular ? 'min-h-[28px]' : 'h-7', !soltar && 'pr-2')}>
      <Icone className="h-3.5 w-3.5 shrink-0" aria-hidden />{rotulo} = <span className="flex min-w-0 font-medium text-texto">{children}</span>
      {soltar && <BotaoIcone icone={X} rotulo={rotuloSoltar!} className={cx('h-6 w-6 rounded-md', celular && 'w-11')} onMouseDown={semFoco} onClick={soltar} />}
    </span>
  )
}
/** Acompanha o vídeo sem redesenhar o chat. */
function Aqui({ relogio }: { relogio: ReturnType<typeof useEditor>['relogio'] }) {
  const el = useRef<HTMLSpanElement>(null)
  useEffect(() => { let antes = ''; return relogio.assinar((t) => { const x = mmssd(t); if (x !== antes && el.current) { antes = x; el.current.textContent = x } }) }, [relogio])
  return <span ref={el} className="num" />
}
function Hora({ guardada }: { guardada: NonNullable<Agulha> }) {
  const { edl } = useEditor()
  return <span className="num">{mmssd(finalMaisPerto(edl, guardada.video, guardada.s))}</span>
}

// "Pedir à IA": primeiro o preço, depois a confirmação, depois a espera com Cancelar. A resposta entra na conversa.
import { useEffect, useRef, useState } from 'react'
import { Info, Loader2, Sparkles } from 'lucide-react'
import { FaltaVerCusto, apiDestaq } from '../../../api/destaq'
import type { CorpoChat } from '../../../api/destaq'
import { ErroApi } from '../../../api/client'
import type { EstimativaIA } from '../../../api/tiposDestaq'
import { Botao } from '../../../components/ui'
import { novoUid } from '../../../lib/destaq/controle'
import { useEditor } from '../editor'
import { useSemInternet } from './internet'
import { NoPe, useAparecer, usePe } from './pe'
import { cancelarEspera, mandarPedido, naoSeSabe, semNumero, useFimIA, useTropecando } from './esperaIA'

type Fase = { f: 'vendo' } | { f: 'preco'; e: EstimativaIA; deNovo?: boolean } | { f: 'lendo'; pedido: string | null } | { f: 'fim'; texto: string } | { f: 'erro'; texto: string }

function preco(e: EstimativaIA): string {
  if (e.texto) return /^(menos|cerca|até|uns|us\$|r\$)/i.test(e.texto) ? `Custa ${e.texto.replace(/\.$/, '')}.` : `${e.texto.charAt(0).toUpperCase()}${e.texto.slice(1).replace(/\.$/, '')}.`
  const v = e.usd_max ?? e.usd
  return v < 0.01 ? 'Custa menos de 1 centavo.' : `Custa até US$ ${v.toFixed(2).replace('.', ',')}.`
}
const msg = (e: unknown) => (e instanceof Error ? e.message : String(e))

export function PedidoIA({ frase, agulha, selecionado, velho, fechar, acabou }: { frase: string; agulha: CorpoChat['agulha']; selecionado: string | null; /** a pessoa já pediu outra coisa */ velho?: boolean; /** `cancelou`: o cartão volta ao começo, com o recado */ fechar: (cancelou?: boolean) => void; acabou: () => void }) {
  const { id, escreverNoChat, controle } = useEditor()
  const [fase, setFase] = useState<Fase>({ f: 'vendo' })
  const semInternet = useSemInternet()
  const [aberto, setAberto] = useState(false)
  const vivo = useRef(true)
  const vez = useRef(0)
  /** o mesmo até o app responder: se a resposta se perdeu no caminho, pedir de novo não cobra duas vezes */
  const uid = useRef(novoUid())
  useEffect(() => { vivo.current = true; void estimar(); return () => { vivo.current = false } }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // a espera e a resposta ficam com o Chat: continuam mesmo se este cartão sair da tela
  const pedido = fase.f === 'lendo' ? fase.pedido : null
  /** mandei e o app não disse se recebeu: continua sendo deste cartão até a pessoa tentar de novo ou desistir */
  const [preso, setPreso] = useState<string | null>(null)
  const fim = useFimIA(pedido ?? preso)
  useEffect(() => {
    if (!fim) return
    if (fim.f === 'fim' && !fim.leu) { fechar(true); return }
    setFase(fim)
    if (fim.f === 'fim') acabou()
  }, [fim]) // eslint-disable-line react-hooks/exhaustive-deps

  // no cartão, largar a pergunta ou responder de outro jeito larga também este pedido; e, enquanto a IA lê, só há o Cancelar
  const pe = usePe(), espera = fim ? null : pedido ?? preso, lendo = fase.f === 'lendo'
  useEffect(() => {
    if (!pe) return
    pe.soltarIA.current = espera ? () => cancelarEspera(id, espera) : null
    return () => { pe.soltarIA.current = null }
  }, [espera, id]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { pe?.setLendo(lendo); return () => pe?.setLendo(false) }, [lendo]) // eslint-disable-line react-hooks/exhaustive-deps
  const caixa = useRef<HTMLDivElement>(null)
  // no fim, a conversa já desceu até a resposta: voltar a este quadro a esconderia
  useAparecer(caixa, fase.f !== 'fim' && `${fase.f}${aberto}`)
  // só viu o preço e pediu outra coisa: o quadro se recolhe. O que já foi mandado continua à vista
  useEffect(() => { if (velho && !preso && (fase.f === 'vendo' || fase.f === 'preco')) fechar() }, [velho]) // eslint-disable-line react-hooks/exhaustive-deps
  // o Pedir nasce onde estava o "Pedir à IA": no toque duplo, o segundo cairia nele antes de dar para ler o preço
  const [daParaLer, setDaParaLer] = useState(false), estimativa = fase.f === 'preco' ? fase.e : null
  useEffect(() => { setDaParaLer(false); if (!estimativa) return; const t = setTimeout(() => setDaParaLer(true), 600); return () => clearTimeout(t) }, [estimativa])

  async function estimar() {
    setFase({ f: 'vendo' })
    try { const e = await apiDestaq.iaEstimar(id, { frase, agulha, selecionado }); if (vivo.current) setFase({ f: 'preco', e }) } catch (e) { if (vivo.current) setFase({ f: 'erro', texto: msg(e) }) }
  }
  async function pedir() {
    const eu = ++vez.current, gestos = controle.gestos?.()
    setFase({ f: 'lendo', pedido: null })
    setPreso(semNumero(uid.current))
    try {
      const pedido = await mandarPedido(id, { uid: uid.current, frase, agulha, selecionado }, vivo.current, { controle, gestos })
      uid.current = novoUid()
      if (pedido === null || eu !== vez.current || !vivo.current) return
      setPreso(null)
      setFase({ f: 'lendo', pedido })
    } catch (e) {
      if (!vivo.current || eu !== vez.current) return
      if (!naoSeSabe(e)) setPreso(null)
      // o custo que a pessoa viu já não vale (passou muito tempo, a frase mudou): mostra o de agora e espera outro clique
      if (e instanceof FaltaVerCusto) setFase({ f: 'preco', e: e.estimativa, deNovo: true })
      else if (e instanceof ErroApi && e.status === 428) void estimar()
      else setFase({ f: 'erro', texto: msg(e) })
    }
  }
  function cancelar() {
    vez.current++
    const qual = pedido ?? preso
    if (qual) cancelarEspera(id, qual)
    fechar(true)
  }

  /** a pessoa largou este pedido: não vai de novo sozinho */
  const largar = () => { if (preso) cancelarEspera(id, preso); fechar() }

  const envio = fase.f === 'preco' ? fase.e.envio : undefined
  return (
    <div ref={caixa} className="mt-2 rounded-xl border border-linha2 bg-painel p-2.5" role="group" aria-label="Pedir à IA">
      {(fase.f === 'vendo' || fase.f === 'lendo') && (
        <Lendo texto={fase.f === 'vendo' ? 'Vendo quanto custa…' : undefined} pedido={pedido} cancelar={fase.f === 'lendo' ? cancelar : undefined} />
      )}
      {fase.f === 'preco' && (
        <>
          {fase.deNovo && <p role="status" className="mb-1 text-[13px] leading-5 text-texto2">Confira o custo de agora antes de pedir.</p>}
          <p className="text-[14px] leading-5 text-texto">{preco(fase.e)} <span className="text-texto2">Nada entra no vídeo sem você confirmar.</span></p>
          {fase.e.aviso && <p className="mt-1.5 flex items-start gap-1.5 text-[13px] leading-5 text-atencao"><Info className="mt-[3px] h-3.5 w-3.5 shrink-0" aria-hidden /><span className="min-w-0 break-words">{fase.e.aviso}</span></p>}
          {aberto && <p className="mt-2 max-h-[140px] overflow-y-auto whitespace-pre-wrap break-words rounded-lg border border-linha bg-painel2 px-2.5 py-2 text-[13px] leading-5 text-texto2" data-rolagem tabIndex={0}>{envio || `Só o seu pedido ("${frase}") e as frases perto deste ponto do vídeo. Nenhuma imagem e nenhum som.`}</p>}
          {semInternet && <p role="status" className="mt-1.5 text-[13px] leading-5 text-atencao">Sem internet: a IA só responde quando ela voltar. O resto do chat continua funcionando.</p>}
          <div className="mt-2 flex flex-wrap gap-1.5">
            <NoPe><Botao tam="sm" variante={velho ? 'secundario' : 'primario'} icone={Sparkles} disabled={semInternet || !daParaLer} onClick={() => void pedir()}>Pedir</Botao></NoPe>
            <Botao tam="sm" aria-expanded={aberto} onClick={() => setAberto(!aberto)}>{aberto ? 'Esconder' : 'Ver o que vai'}</Botao>
            <Botao tam="sm" variante="fantasma" onClick={() => { largar(); escreverNoChat(frase) }}>Escrever de outro jeito</Botao>
          </div>
        </>
      )}
      {fase.f === 'fim' && <p className="text-[14px] leading-5 text-texto2">{fase.texto}</p>}
      {fase.f === 'erro' && (
        <div className="flex flex-wrap items-center gap-2"><p role="alert" className="min-w-0 flex-1 basis-[160px] text-[14px] leading-5 text-texto">{fase.texto}{preso && <span className="block text-[13px] text-texto2">Se o pedido já chegou à IA, tentar de novo não cobra outra vez.</span>}</p>
          <Botao tam="sm" onClick={() => void estimar()}>Tentar de novo</Botao><Botao tam="sm" variante="fantasma" onClick={largar}>Desistir</Botao></div>
      )}
    </div>
  )
}

export function Lendo({ texto, pedido = null, cancelar }: { texto?: string; pedido?: string | null; cancelar?: () => void }) {
  const insistindo = useTropecando(pedido)
  return (
    <div className="flex items-center gap-2 text-[14px] text-texto">
      <Loader2 className="h-4 w-4 shrink-0 animate-spin text-texto2" aria-hidden /><span role="status" className="min-w-0 flex-1">{texto ?? (insistindo ? 'O app está demorando para responder. Continuo buscando a resposta da IA, sem cobrar de novo.' : 'A IA está lendo o seu pedido.')}</span>
      {cancelar && <Botao tam="sm" onClick={cancelar}>Cancelar</Botao>}
    </div>
  )
}

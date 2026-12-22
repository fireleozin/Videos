// "Pedir à IA": primeiro o preço, depois a confirmação, depois a espera com Cancelar. A resposta entra na conversa.
import { useEffect, useRef, useState } from 'react'
import { Loader2, Sparkles } from 'lucide-react'
import { FaltaVerCusto, apiDestaq } from '../../../api/destaq'
import type { CorpoChat } from '../../../api/destaq'
import { ErroApi } from '../../../api/client'
import type { EstimativaIA } from '../../../api/tiposDestaq'
import { Botao } from '../../../components/ui'
import { novoUid } from '../../../lib/destaq/controle'
import { useEditor } from '../editor'

type Fase = { f: 'vendo' } | { f: 'preco'; e: EstimativaIA; deNovo?: boolean } | { f: 'lendo'; pedido: string | null } | { f: 'fim'; texto: string } | { f: 'erro'; texto: string }

function preco(e: EstimativaIA): string {
  if (e.texto) return /^(menos|cerca|até|uns|us\$|r\$)/i.test(e.texto) ? `Custa ${e.texto.replace(/\.$/, '')}.` : `${e.texto.charAt(0).toUpperCase()}${e.texto.slice(1).replace(/\.$/, '')}.`
  const v = e.usd_max ?? e.usd
  return v < 0.01 ? 'Custa menos de 1 centavo.' : `Custa até US$ ${v.toFixed(2).replace('.', ',')}.`
}
const msg = (e: unknown) => (e instanceof Error ? e.message : String(e))

export function PedidoIA({ frase, agulha, selecionado, fechar, acabou }: { frase: string; agulha: CorpoChat['agulha']; selecionado: string | null; fechar: () => void; acabou: () => void }) {
  const { id, controle, escreverNoChat } = useEditor()
  const [fase, setFase] = useState<Fase>({ f: 'vendo' })
  const [aberto, setAberto] = useState(false)
  const vivo = useRef(true)
  const corrida = useRef(0)
  const espera = useRef<ReturnType<typeof setTimeout>>()
  useEffect(() => { vivo.current = true; void estimar(); return () => { vivo.current = false; clearTimeout(espera.current) } }, []) // eslint-disable-line react-hooks/exhaustive-deps

  async function estimar() {
    setFase({ f: 'vendo' })
    try { const e = await apiDestaq.iaEstimar(id, { frase, agulha, selecionado }); if (vivo.current) setFase({ f: 'preco', e }) } catch (e) { if (vivo.current) setFase({ f: 'erro', texto: msg(e) }) }
  }
  async function pedir() {
    const eu = ++corrida.current
    setFase({ f: 'lendo', pedido: null })
    try {
      const { pedido } = await apiDestaq.iaPedir(id, { uid: novoUid(), frase, agulha, selecionado })
      // cancelou antes de o app responder
      if (eu !== corrida.current) { void apiDestaq.iaCancelar(pedido).catch(() => {}); return }
      if (!vivo.current) return
      setFase({ f: 'lendo', pedido })
      olhar(pedido, eu)
    } catch (e) {
      if (!vivo.current || eu !== corrida.current) return
      // o custo que a pessoa viu já não vale (passou muito tempo, a frase mudou): mostra o de agora e espera outro clique
      if (e instanceof FaltaVerCusto) setFase({ f: 'preco', e: e.estimativa, deNovo: true })
      else if (e instanceof ErroApi && e.status === 428) void estimar()
      else setFase({ f: 'erro', texto: msg(e) })
    }
  }
  function olhar(pedido: string, eu: number) {
    espera.current = setTimeout(async () => {
      try {
        const r = await apiDestaq.iaVer(pedido)
        if (!vivo.current || eu !== corrida.current) return
        if (r.estado === 'fazendo') { olhar(pedido, eu); return }
        if (r.estado === 'pronto' && r.resposta) {
          setFase({ f: 'fim', texto: 'A IA leu. A resposta está logo abaixo.' })
          await controle.consultar()
          controle.falar(r.resposta, r.pendencia ?? null)
          acabou()
        } else setFase(r.estado === 'cancelado' ? { f: 'fim', texto: 'Cancelado. Nada mudou no vídeo.' } : { f: 'erro', texto: r.mensagem || 'A IA não conseguiu responder.' })
      } catch (e) {
        if (!vivo.current || eu !== corrida.current) return
        if (e instanceof ErroApi && e.status === 0) olhar(pedido, eu)      // app fechado: continua olhando
        else setFase({ f: 'erro', texto: msg(e) })
      }
    }, 1000)
  }
  function cancelar() {
    corrida.current++
    clearTimeout(espera.current)
    if (fase.f === 'lendo' && fase.pedido) void apiDestaq.iaCancelar(fase.pedido).catch(() => {})
    setFase({ f: 'fim', texto: 'Cancelado. Nada mudou no vídeo.' })
  }

  const envio = fase.f === 'preco' ? fase.e.envio : undefined
  return (
    <div className="mt-2 rounded-xl border border-linha2 bg-painel p-2.5" role="group" aria-label="Pedir à IA">
      {(fase.f === 'vendo' || fase.f === 'lendo') && (
        <div className="flex items-center gap-2 text-[14px] text-texto">
          <Loader2 className="h-4 w-4 shrink-0 animate-spin text-texto2" aria-hidden /><span className="min-w-0 flex-1">{fase.f === 'vendo' ? 'Vendo quanto custa…' : 'A IA está lendo o seu pedido.'}</span>
          {fase.f === 'lendo' && <Botao tam="sm" onClick={cancelar}>Cancelar</Botao>}
        </div>
      )}
      {fase.f === 'preco' && (
        <>
          {fase.deNovo && <p role="status" className="mb-1 text-[13px] leading-5 text-texto2">Confira o custo de agora antes de pedir.</p>}
          <p className="text-[14px] leading-5 text-texto">{preco(fase.e)} <span className="text-texto2">Nada entra no vídeo sem você confirmar.</span></p>
          {aberto && <p className="mt-2 max-h-[140px] overflow-y-auto whitespace-pre-wrap break-words rounded-lg border border-linha bg-painel2 px-2.5 py-2 text-[13px] leading-5 text-texto2" data-rolagem tabIndex={0}>{envio || `Só o seu pedido ("${frase}") e as frases perto deste ponto do vídeo. Nenhuma imagem e nenhum som.`}</p>}
          <div className="mt-2 flex flex-wrap gap-1.5">
            <Botao tam="sm" variante="primario" icone={Sparkles} onClick={() => void pedir()}>Pedir</Botao>
            <Botao tam="sm" aria-expanded={aberto} onClick={() => setAberto(!aberto)}>{aberto ? 'Esconder' : 'Ver o que vai'}</Botao>
            <Botao tam="sm" variante="fantasma" onClick={() => { fechar(); escreverNoChat(frase) }}>Escrever de outro jeito</Botao>
          </div>
        </>
      )}
      {fase.f === 'fim' && <p className="text-[14px] leading-5 text-texto2">{fase.texto}</p>}
      {fase.f === 'erro' && (
        <div className="flex flex-wrap items-center gap-2"><p role="alert" className="min-w-0 flex-1 basis-[160px] text-[14px] leading-5 text-texto">{fase.texto}</p>
          <Botao tam="sm" onClick={() => void estimar()}>Tentar de novo</Botao><Botao tam="sm" variante="fantasma" onClick={fechar}>Deixa pra lá</Botao></div>
      )}
    </div>
  )
}

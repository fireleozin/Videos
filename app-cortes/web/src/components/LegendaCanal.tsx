import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { OpcoesCanal } from '../api/client'
import { useToast } from './Toast'
import { ErroCarregar, Esqueleto, Interruptor } from './ui'

/** Configurações › Canal › Legenda (1.6.3): "Hora e números em algarismo", por canal. Grava na hora. */
export function LegendaCanal({ canal, nomeCanal }: { canal: string; nomeCanal: string }) {
  const toast = useToast()
  const [op, setOp] = useState<OpcoesCanal | null>(null)
  const [padroes, setPadroes] = useState<OpcoesCanal | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [salvando, setSalvando] = useState(false)
  const carregar = () => {
    setErro(null)
    api.opcoesCanal(canal).then((r) => { setOp(r.opcoes); setPadroes(r.padroes) }).catch((e) => setErro(String(e?.message ?? e)))
  }
  useEffect(carregar, [canal]) // eslint-disable-line react-hooks/exhaustive-deps

  async function mudar(v: boolean) {
    if (!op) return
    const antes = op
    setOp({ ...op, hora_algarismo: v })
    setSalvando(true)
    try {
      const r = await api.salvarOpcoesCanal(canal, { hora_algarismo: v })
      setOp(r.opcoes)
      toast.ok(`Hora e números em algarismo ${v ? 'ligado' : 'desligado'} em ${nomeCanal}. Vale para os próximos vídeos.`)
    } catch (e) {
      setOp(antes)
      toast.erro(e)
    } finally {
      setSalvando(false)
    }
  }

  if (erro) return <ErroCarregar titulo="Não consegui carregar a legenda do canal" erro={erro} tentar={carregar} />
  if (!op) return <Esqueleto className="h-[64px] w-full" />
  const ligado = !!op.hora_algarismo
  const padrao = padroes && !!padroes.hora_algarismo === ligado ? ' (padrão do canal)' : ''
  return (
    <Interruptor ligado={ligado} desativado={salvando} mudar={(v) => void mudar(v)}
      rotulo={`Hora e números em algarismo${padrao}`}
      descricao={<>
        <span className="block font-medium text-texto2">às onze e meia → às 11:30 · três corridas → 3 corridas</span>
        <span className="block">“Um cara”, “uma vez” e “meio-dia” ficam por extenso. Valor em reais continua verde, com R$.</span>
      </>} />
  )
}

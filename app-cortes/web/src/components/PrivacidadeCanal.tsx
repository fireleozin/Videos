import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { OpcoesCanal } from '../api/client'
import { useToast } from './Toast'
import { ErroCarregar, Esqueleto, Interruptor } from './ui'

/** Configurações › Privacidade: o que vale por canal (placas desfocadas, bipe no palavrão). Grava na hora. */
export function PrivacidadeCanal({ canal, nomeCanal }: { canal: string; nomeCanal: string }) {
  const toast = useToast()
  const [op, setOp] = useState<OpcoesCanal | null>(null)
  const [padroes, setPadroes] = useState<OpcoesCanal | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [salvando, setSalvando] = useState<keyof OpcoesCanal | null>(null)
  const carregar = () => {
    setErro(null)
    api.opcoesCanal(canal).then((r) => { setOp(r.opcoes); setPadroes(r.padroes) }).catch((e) => setErro(String(e?.message ?? e)))
  }
  useEffect(carregar, [canal]) // eslint-disable-line react-hooks/exhaustive-deps

  async function mudar(chave: 'desfocar_placas' | 'bipe_palavrao', v: boolean) {
    if (!op) return
    const antes = op
    setOp({ ...op, [chave]: v })
    setSalvando(chave)
    try {
      const r = await api.salvarOpcoesCanal(canal, { [chave]: v })
      setOp(r.opcoes)
      toast.ok(`${chave === 'desfocar_placas' ? 'Placas desfocadas' : 'Bipe no palavrão'} ${v ? 'ligado' : 'desligado'} em ${nomeCanal}. Vale para os próximos lotes.`)
    } catch (e) {
      setOp(antes)
      toast.erro(e)
    } finally {
      setSalvando(null)
    }
  }

  if (erro) return <ErroCarregar titulo="Não consegui carregar a privacidade do canal" erro={erro} tentar={carregar} />
  if (!op) return <Esqueleto className="h-[112px] w-full" />
  const padrao = (k: 'desfocar_placas' | 'bipe_palavrao') => padroes && padroes[k] === op[k] ? ' (padrão do canal)' : ''
  return (
    <div className="divide-y divide-linha">
      <Interruptor ligado={op.desfocar_placas} desativado={salvando === 'desfocar_placas'} mudar={(v) => void mudar('desfocar_placas', v)}
        rotulo={`Desfocar placas de carro${padrao('desfocar_placas')}`}
        descricao="Desde o primeiro quadro, em cortes e na edição completa. Cada lote pode mudar no Estúdio e cada corte em Editar › Desfoque." />
      <Interruptor ligado={op.bipe_palavrao} desativado={salvando === 'bipe_palavrao'} mudar={(v) => void mudar('bipe_palavrao', v)}
        rotulo={`Bipe no palavrão${padrao('bipe_palavrao')}`}
        descricao="A voz some na palavra e entra o bipe; a legenda mostra a palavra com asterisco (C*RALHO)." />
    </div>
  )
}

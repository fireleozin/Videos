import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { OpcoesCanal } from '../api/client'
import { avisarOpcoesCanal } from '../lib/contexto'
import { PLACAS_PODE_ESCAPAR } from '../lib/placas'
import { DetectorPlacas } from './DetectorPlacas'
import { useToast } from './Toast'
import { ErroCarregar, Esqueleto, Interruptor } from './ui'

type Chave = 'desfocar_placas' | 'bipe_palavrao' | 'ocultar_nomes'
const NOME_OPCAO: Record<Chave, string> = { desfocar_placas: 'Placas desfocadas', bipe_palavrao: 'Bipe no palavrão', ocultar_nomes: 'Esconder nomes de outras pessoas' }

/** Configurações › Privacidade: o que vale por canal (placas desfocadas, bipe no palavrão, nomes). Grava na hora.
 *  1.7.4: tudo aparece em qualquer canal (placas desligadas no canal novo). O detector de placas à parte (licença AGPL)
 *  só é oferecido no canal de motorista, o do Danilo; nos outros aparece só para quem já baixou (para desligar ou apagar). */
export function PrivacidadeCanal({ canal, nomeCanal, motorista = false }: { canal: string; nomeCanal: string; motorista?: boolean }) {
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

  async function mudar(chave: Chave, v: boolean) {
    if (!op) return
    const antes = op
    setOp({ ...op, [chave]: v })
    setSalvando(chave)
    try {
      const r = await api.salvarOpcoesCanal(canal, { [chave]: v })
      setOp(r.opcoes)
      avisarOpcoesCanal(canal, r.opcoes)
      toast.ok(`${NOME_OPCAO[chave]}: ${v ? 'ligado' : 'desligado'} em ${nomeCanal}. Vale para os próximos lotes.`)
    } catch (e) {
      setOp(antes)
      toast.erro(e)
    } finally {
      setSalvando(null)
    }
  }

  if (erro) return <ErroCarregar titulo="Não consegui carregar a privacidade do canal" erro={erro} tentar={carregar} />
  if (!op) return <Esqueleto className="h-[112px] w-full" />
  const padrao = (k: Chave) => padroes && padroes[k] === op[k] ? ' (padrão do canal)' : ''
  return (
    <div className="divide-y divide-linha">
      <Interruptor ligado={op.desfocar_placas} desativado={salvando === 'desfocar_placas'} mudar={(v) => void mudar('desfocar_placas', v)}
        rotulo={`Desfocar placas de carro${padrao('desfocar_placas')}`}
        descricao={motorista ? 'Desde o primeiro quadro, em cortes e na edição completa. Cada lote pode mudar no Estúdio e cada corte em Editar › Desfoque.'
          : `${PLACAS_PODE_ESCAPAR} Dá para mudar em cada lote, no Estúdio.`} />
      <Interruptor ligado={op.bipe_palavrao} desativado={salvando === 'bipe_palavrao'} mudar={(v) => void mudar('bipe_palavrao', v)}
        rotulo={`Bipe no palavrão${padrao('bipe_palavrao')}`}
        descricao="A voz some na palavra e entra o bipe; a legenda mostra a palavra com asterisco (C*RALHO)." />
      <Interruptor ligado={op.ocultar_nomes ?? true} desativado={salvando === 'ocultar_nomes'} mudar={(v) => void mudar('ocultar_nomes', v)}
        rotulo={`Esconder nomes de outras pessoas${padrao('ocultar_nomes')}`}
        descricao={motorista ? 'Nome de passageiro dito na fala ganha bipe e ••• na legenda. Endereço e telefone são sempre escondidos.'
          : 'Nome de outra pessoa dito na fala ganha bipe e ••• na legenda (desligue para cortes de entrevista, em que o nome do convidado importa). Endereço e telefone são sempre escondidos.'} />
      <DetectorPlacas soSeInstalado={!motorista} />
    </div>
  )
}

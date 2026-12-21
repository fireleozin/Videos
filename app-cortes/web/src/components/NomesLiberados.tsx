import { useState } from 'react'
import { X } from 'lucide-react'
import { api } from '../api/client'
import { useOpcoesCanal } from '../lib/contexto'
import { useDados } from '../lib/hooks'
import { useToast } from './Toast'
import { ErroCarregar, Esqueleto } from './ui'

/** Configurações › Canal: nomes que este canal nunca bipa ("Liberar sempre" da revisão). O "x" volta a bipar. */
export function NomesLiberados({ canal }: { canal: string }) {
  const toast = useToast()
  const { dados, setDados, erro, carregando, recarregar } = useDados(() => api.nomesLiberados(canal), [canal])
  const [tirando, setTirando] = useState<string | null>(null)
  const op = useOpcoesCanal(canal)
  const semBipe = op?.ocultar_nomes === false
  if (!dados) {
    if (erro && !carregando) return <ErroCarregar compacto titulo="Não consegui ler os nomes liberados" erro={erro} tentar={recarregar} />
    return <Esqueleto className="h-9" />
  }
  async function tirar(nome: string) {
    setTirando(nome)
    try {
      setDados(await api.tirarNomeLiberado(canal, nome))
      toast.ok(`“${nome}” volta a levar bipe nos próximos lotes deste canal.`)
    } catch (e) {
      toast.erro(e)
    } finally {
      setTirando(null)
    }
  }
  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        {dados.nomes.length === 0 && <span className="text-[13px] text-texto3">{semBipe
          ? 'Os nomes não levam bipe neste canal (Privacidade › Esconder nomes está desligado).'
          : 'Nenhum nome liberado. Todo nome de outra pessoa dito na fala leva bipe.'}</span>}
        {dados.nomes.map((n) => (
          <span key={n} className="flex h-8 items-center gap-0.5 rounded-full border border-linha bg-painel2 pl-3 text-[13px] text-texto">
            {n}
            <button type="button" aria-label={`Voltar a bipar ${n}`} title={`Voltar a bipar ${n}`} disabled={tirando === n} onClick={() => tirar(n)}
              className="flex h-8 w-8 items-center justify-center rounded-full text-texto3 hover:bg-painel3 hover:text-texto disabled:opacity-50"><X className="h-3.5 w-3.5" /></button>
          </span>
        ))}
      </div>
      {!(semBipe && dados.nomes.length === 0) && <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">{semBipe && dados.nomes.length > 0
        ? 'Os nomes não levam bipe neste canal (Privacidade › Esconder nomes está desligado). A lista volta a valer se você ligar de novo.'
        : 'Liberados na revisão com “Liberar sempre no canal”. Tire com o “x” para o nome voltar a levar bipe.'}</p>}
    </div>
  )
}

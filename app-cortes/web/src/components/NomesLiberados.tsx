import { useState } from 'react'
import { Plus, X } from 'lucide-react'
import { api } from '../api/client'
import { useOpcoesCanal } from '../lib/contexto'
import { useDados } from '../lib/hooks'
import { useToast } from './Toast'
import { Botao, ErroCarregar, Esqueleto } from './ui'

/** o que o servidor aceita como nome (servidor._nome_ok) */
export const nomeValido = (n: string) => /^[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ' -]+$/.test(n)
export const NOME_INVALIDO = 'Use só letras, sem número nem símbolo. Ex.: Marlene'

/** Configurações › Canal: nomes que este canal nunca bipa (escritos aqui ou com "Liberar sempre" na revisão). O "x" volta
 *  a bipar. 1.7.4: dá para escrever o nome antes de o bipe aparecer num vídeo. */
export function NomesLiberados({ canal }: { canal: string }) {
  const toast = useToast()
  const { dados, setDados, erro, carregando, recarregar } = useDados(() => api.nomesLiberados(canal), [canal])
  const [tirando, setTirando] = useState<string | null>(null)
  const [novo, setNovo] = useState('')
  const [pondo, setPondo] = useState(false)
  const [invalido, setInvalido] = useState(false)
  const op = useOpcoesCanal(canal)
  const semBipe = op?.ocultar_nomes === false
  if (!dados) {
    if (erro && !carregando) return <ErroCarregar compacto titulo="Não consegui ler os nomes liberados" erro={erro} tentar={recarregar} />
    return <Esqueleto className="h-9" />
  }
  async function adicionar() {
    const nome = novo.trim().replace(/\s+/g, ' ')
    if (nome.length < 2 || pondo) return
    if (!nomeValido(nome)) { setInvalido(true); return }
    setPondo(true)
    try {
      setDados(await api.liberarNome(canal, nome))
      setNovo('')
      toast.ok(`“${nome}” não leva mais bipe nos próximos lotes deste canal.`)
    } catch (e) {
      toast.erro(e)
    } finally {
      setPondo(false)
    }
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
      {!semBipe && (
        <form className="mt-2.5 flex max-w-sm gap-2" onSubmit={(e) => { e.preventDefault(); void adicionar() }}>
          <input className="campo h-9 min-w-0 flex-1" value={novo} maxLength={40} placeholder="Ex.: Ana" aria-label="Nome para nunca levar bipe" autoComplete="off"
            aria-invalid={invalido} aria-describedby={invalido ? 'nome-invalido' : undefined} onChange={(e) => { setNovo(e.target.value); setInvalido(false) }} />
          <Botao type="submit" icone={Plus} variante="secundario" className="h-9 shrink-0" carregando={pondo} disabled={novo.trim().length < 2}>Adicionar nome</Botao>
        </form>
      )}
      {!semBipe && invalido && <p id="nome-invalido" role="alert" className="mt-1.5 text-[13px] leading-[19px] text-erro">{NOME_INVALIDO}</p>}
      {!(semBipe && dados.nomes.length === 0) && <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">{semBipe && dados.nomes.length > 0
        ? 'Os nomes não levam bipe neste canal (Privacidade › Esconder nomes está desligado). A lista volta a valer se você ligar de novo.'
        : 'O seu nome e o de quem sempre aparece com você. Na revisão, “Liberar sempre no canal” também põe aqui. O “x” faz o nome voltar a levar bipe.'}</p>}
    </div>
  )
}

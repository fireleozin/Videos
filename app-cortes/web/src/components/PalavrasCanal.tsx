import { useState } from 'react'
import { Plus, X } from 'lucide-react'
import { Botao, Segmentado } from './ui'

const MAX = 20
export const separarPalavras = (t: string) => t.split(/[,\n]/).map((x) => x.trim()).filter(Boolean)

/** Lista curta de nomes que a transcrição costuma errar (hotwords do canal), em fichas. */
export function NomesDoCanal({ valor, mudar }: { valor: string; mudar: (v: string) => void }) {
  const [novo, setNovo] = useState('')
  const lista = separarPalavras(valor)
  const cheio = lista.length >= MAX
  function adicionar() {
    const partes = separarPalavras(novo).filter((p) => !lista.some((x) => x.toLowerCase() === p.toLowerCase()))
    if (!partes.length) { setNovo(''); return }
    mudar([...lista, ...partes].slice(0, MAX).join(', '))
    setNovo('')
  }
  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        {lista.map((p) => (
          <span key={p} className="flex h-8 items-center gap-0.5 rounded-full border border-linha bg-painel2 pl-3 text-[13px] text-texto">
            {p}
            <button type="button" aria-label={`Tirar ${p}`} title={`Tirar ${p}`} onClick={() => mudar(lista.filter((x) => x !== p).join(', '))}
              className="flex h-8 w-8 items-center justify-center rounded-full text-texto3 hover:bg-painel3 hover:text-texto"><X className="h-3.5 w-3.5" /></button>
          </span>
        ))}
        <span className="flex items-center gap-1">
          <input className="campo h-8 w-[200px] rounded-full py-1 text-[13px]" value={novo} disabled={cheio} aria-label="Nova palavra"
            placeholder={cheio ? 'Lista cheia' : 'Ex.: um nome ou marca'} onChange={(e) => setNovo(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); adicionar() } }} />
          <Botao tam="sm" variante="fantasma" icone={Plus} disabled={!novo.trim() || cheio} onClick={adicionar}>Adicionar</Botao>
        </span>
      </div>
      <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">
        <span className="num">{lista.length} de {MAX}</span> · Lista curta: só nomes que a legenda erra (bairros, apps, marcas). Vale para os vídeos analisados daqui para a frente.
      </p>
    </div>
  )
}

export const TEMAS_CANAL: { valor: string; rotulo: string; texto: string }[] = [
  { valor: 'motorista', rotulo: 'Motorista de app', texto: 'Dá mais peso a falas de corrida, dinâmico, km e faturamento.' },
  { valor: 'generico', rotulo: 'Outro assunto', texto: 'Sem palavras de tema: vale só a história, a risada e a reação.' },
  { valor: 'auto', rotulo: 'Descobrir sozinho', texto: 'Liga o assunto de motorista só quando a fala do lote tem palavras que só motorista usa (passageiro, Uber, dinâmico); senão fica como outro assunto.' },
]

export function TemaDoCanal({ valor, mudar }: { valor: string; mudar: (v: string) => void }) {
  // canal sem assunto salvo = "Outro assunto" (é o que o motor faz: sem tema, nada de motorista)
  const atual = TEMAS_CANAL.find((t) => t.valor === valor) ?? TEMAS_CANAL[1]
  return (
    <div>
      <Segmentado valor={atual.valor} mudar={mudar} opcoes={TEMAS_CANAL.map((t) => ({ valor: t.valor, rotulo: t.rotulo }))} />
      <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">{atual.texto} Só pesa na escolha sem IA.</p>
    </div>
  )
}

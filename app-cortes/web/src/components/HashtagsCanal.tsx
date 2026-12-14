import { useEffect, useState } from 'react'
import { Hash, Plus, Save, Undo2, X } from 'lucide-react'
import { api } from '../api/client'
import { useDados } from '../lib/hooks'
import { useToast } from './Toast'
import { Botao, ErroCarregar, Esqueleto } from './ui'

const MAX = 30
/** "motorista, #Uber 99pop" -> ["#motorista", "#Uber", "#99pop"]: "#" automático, sem espaço, sem repetir. */
export function separarHashtags(texto: string): string[] {
  const vistas = new Set<string>()
  const out: string[] = []
  for (const parte of texto.split(/[\s,;]+/)) {
    const t = parte.replace(/^#+/, '').replace(/[^\p{L}\p{N}_]/gu, '').slice(0, 60)
    if (t && !vistas.has(t.toLowerCase())) { vistas.add(t.toLowerCase()); out.push(`#${t}`) }
  }
  return out.slice(0, MAX)
}

/** Configurações › Canal: "Hashtags deste canal" (fichas). Grava à parte, por canal. */
export function HashtagsCanal({ canal, nomeCanal }: { canal: string; nomeCanal: string }) {
  const toast = useToast()
  const { dados, setDados, erro, carregando, recarregar } = useDados(() => api.hashtagsCanal(canal), [canal])
  const [lista, setLista] = useState<string[] | null>(null)
  const [novo, setNovo] = useState('')
  const [salvando, setSalvando] = useState(false)
  useEffect(() => { setLista(null); setNovo('') }, [canal])
  useEffect(() => { if (dados && lista === null) setLista(separarHashtags(dados.hashtags)) }, [dados, lista])

  if (lista === null) {
    if (erro && !carregando) return <ErroCarregar compacto titulo="Não consegui ler as hashtags deste canal" erro={erro} tentar={recarregar} />
    return <Esqueleto className="h-20" />
  }
  const original = separarHashtags(dados?.hashtags ?? '')
  const mudou = lista.join(' ') !== original.join(' ')
  function adicionar() {
    const novas = separarHashtags(`${lista!.join(' ')} ${novo}`)
    setLista(novas)
    setNovo('')
  }
  async function salvar() {
    setSalvando(true)
    try {
      const r = await api.salvarHashtagsCanal(canal, lista!.join(' '))
      setDados(r)
      setLista(separarHashtags(r.hashtags))
      toast.ok(`Hashtags de ${nomeCanal} salvas. Valem para os próximos lotes.`)
    } catch (e) {
      toast.erro(e)
    } finally {
      setSalvando(false)
    }
  }
  const n = lista.length
  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        {n === 0 && <span className="text-[13px] text-texto3">Nenhuma hashtag ainda.</span>}
        {lista.map((t) => (
          <span key={t} className="flex h-8 items-center gap-0.5 rounded-full border border-linha bg-painel2 pl-3 text-[13px] text-texto">
            {t}
            <button type="button" aria-label={`Tirar ${t}`} title={`Tirar ${t}`} onClick={() => setLista(lista.filter((x) => x !== t))}
              className="flex h-8 w-8 items-center justify-center rounded-full text-texto3 hover:bg-painel3 hover:text-texto"><X className="h-3.5 w-3.5" /></button>
          </span>
        ))}
        <span className="flex items-center gap-1">
          <span className="relative">
            <Hash className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-texto3" aria-hidden />
            <input className="campo h-8 w-[180px] rounded-full py-1 pl-8 text-[13px]" value={novo} disabled={n >= MAX} aria-label="Nova hashtag"
              placeholder={n >= MAX ? 'Lista cheia' : 'nova hashtag'} onChange={(e) => setNovo(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ',' || e.key === ' ') { e.preventDefault(); if (novo.trim()) adicionar() } }} />
          </span>
          <Botao tam="sm" variante="fantasma" icone={Plus} disabled={!novo.trim() || n >= MAX} onClick={adicionar}>Adicionar</Botao>
        </span>
      </div>
      <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">
        Vão no fim da descrição de cada corte deste canal. Use de 3 a 5.
        {n > 5 && <span className="text-atencao"> Agora são {n}: muitas parecem propaganda e não ajudam.</span>}
      </p>
      {mudou && (
        <div className="mt-2 flex justify-end gap-2">
          <Botao tam="sm" variante="fantasma" icone={Undo2} onClick={() => setLista(original)}>Desfazer</Botao>
          <Botao tam="sm" icone={Save} carregando={salvando} onClick={salvar}>Salvar hashtags</Botao>
        </div>
      )}
    </div>
  )
}

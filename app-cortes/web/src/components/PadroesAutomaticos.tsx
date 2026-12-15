import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import type { Aparencia } from '../api/types'
import { useDados } from '../lib/hooks'
import { useNovo } from '../lib/guardado'
import { SeloNovo } from './Dica'
import { useToast } from './Toast'
import { Esqueleto, Interruptor } from './ui'

type Chave = 'auto' | 'comentarios_auto' | 'abertura_forte'
const ITENS: { chave: Chave; rotulo: string; texto: string }[] = [
  { chave: 'auto', rotulo: 'Memes automáticos', texto: 'Um meme aprovado da sua biblioteca numa pausa do corte, no máximo um por vídeo.' },
  { chave: 'comentarios_auto', rotulo: 'Comentário automático (sem IA)', texto: 'Uma frase pronta de “narrador” por corte. Só entra quando o Claude não escreveu comentários e com “Comentários na tela” ligado em Estilo dos vídeos.' },
  { chave: 'abertura_forte', rotulo: 'Abertura forte', texto: 'Quando o app acha uma frase forte no meio do corte, ela também abre o vídeo (2 a 3 s).' },
]

/** Padrões dos enfeites automáticos para os próximos lotes (gravam na hora). Cada corte muda o seu na revisão. */
export function PadroesAutomaticos() {
  const toast = useToast()
  const { dados, setDados } = useDados(api.aparencia, [])
  const bib = useDados(api.memes, [])
  const semMemes = !!bib.dados && !bib.dados.memes.some((m) => m.status === 'aprovado' && m.baixado)
  const [salvando, setSalvando] = useState<Chave | null>(null)
  const novo = useNovo('padroes-auto')
  if (!dados) return <Esqueleto className="h-28" />
  async function mudar(k: Chave, v: boolean) {
    setSalvando(k)
    novo.usar()
    const antes = dados!
    const otimista: Aparencia = { ...antes, memes: { ...antes.memes, [k]: v } }
    setDados(otimista)
    try {
      const atual = await api.aparencia()       // lê de novo: não desfaz o que outra tela salvou
      await api.salvarAparencia({ ...atual, memes: { ...atual.memes, [k]: v } })
      toast.ok(`${ITENS.find((i) => i.chave === k)!.rotulo}: ${v ? 'ligado' : 'desligado'} nos próximos lotes.`)
    } catch (e) {
      setDados(antes)
      toast.erro(e)
    } finally {
      setSalvando(null)
    }
  }
  return (
    <div className="mt-4 border-t border-linha pt-3">
      <div className="flex items-center gap-2 text-[14px] font-medium">Enfeites automáticos <SeloNovo mostrar={novo.mostrar} /></div>
      <p className="mt-0.5 text-[12px] leading-[18px] text-texto3">Desligados por padrão. Gravam na hora e valem para os próximos lotes; na revisão, cada corte pode ligar ou desligar o seu em “O que o app fez”.</p>
      <div className="mt-1 grid grid-cols-1 gap-x-6 lg:grid-cols-3">
        {ITENS.map((i) => (
          <div key={i.chave}>
            <Interruptor ligado={!!dados.memes[i.chave]} desativado={salvando === i.chave} mudar={(v) => mudar(i.chave, v)} rotulo={i.rotulo} descricao={i.texto} />
            {i.chave === 'auto' && dados.memes.auto && semMemes && (
              <p className="-mt-1 pb-2 text-[12px] leading-[18px] text-atencao">
                Nenhum meme aprovado neste PC: sem eles, o meme não entra. <Link to="/memes" className="font-medium underline-offset-2 hover:underline">Abrir Memes</Link>
              </p>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}

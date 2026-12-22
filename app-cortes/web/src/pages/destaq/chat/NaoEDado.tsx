// "Não é dado pessoal": o app pôs um bipe numa fala que não é telefone, endereço nem documento. Só pela mão da pessoa, uma
// fala por vez e sempre perguntando antes.
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Play, Settings } from 'lucide-react'
import type { FalaVideo, Projeto } from '../../../api/tiposDestaq'
import { Botao, useConfirmar } from '../../../components/ui'
import { finalMaisPerto, janelaFinal } from '../../../lib/destaq/edl.ts'
import { useEditor } from '../editor'
import { mmssCurto } from '../nomes'

const semFoco = (e: React.MouseEvent) => e.preventDefault()
interface Faixa { inicio: number; fim: number }
/** a operação aceita até 15 s de fala */
const MAX_S = 15
/** o bipe de palavrão é outra proteção: não sai por aqui */
const dadosDe = (v?: FalaVideo) => v?.protegidas?.filter((x) => !/palavr|bipe|xing/i.test(x.motivo))
/** O bipe que está na agulha; sem essa informação do app, a palavra da agulha. */
function falaDaAgulha(v: FalaVideo | undefined, s: number): Faixa | null {
  const dados = dadosDe(v)
  const longe = (x: Faixa) => Math.max(0, x.inicio - s, s - x.fim)
  const perto = <T extends Faixa>(l: T[], folga: number) => l.filter((x) => longe(x) <= folga).sort((a, b) => longe(a) - longe(b))[0] ?? null
  return dados ? perto(dados, 0.5) : perto((v?.frases ?? []).flatMap((f) => f.palavras).map((p) => ({ inicio: p[0], fim: p[1] })), 1)
}
const dito = (v: FalaVideo | undefined, x: Faixa) => (v?.frases ?? []).flatMap((f) => f.palavras).filter((p) => p[1] > x.inicio + 0.02 && p[0] < x.fim - 0.02).map((p) => p[2]).join(' ')
const jaSolto = (p: Projeto, video: string, x: Faixa) => (p.dados_ignorados ?? []).some((y) => y.video === video && y.inicio <= x.inicio + 0.05 && y.fim >= x.fim - 0.05)

/** Pergunta e solta o bipe da agulha. `procurando`: não há bipe ali; o cartão mostra onde estão. */
export function useNaoEDado(aoPor: (resumo: string) => void) {
  const { agulha, relogio, fala, projeto, edl, mandar } = useEditor()
  const confirmar = useConfirmar()
  const [procurando, setProcurando] = useState(false)
  const pedir = async () => {
    relogio.pausar()
    const a = agulha(), v = a ? fala?.[a.video] : undefined, x = a && falaDaAgulha(v, a.s)
    if (!a || !x || jaSolto(projeto, a.video, x)) { setProcurando(true); return }
    const q = dito(v, x), quando = mmssCurto(finalMaisPerto(edl, a.video, x.inicio))
    if (!(await confirmar({ titulo: 'Isso não é dado pessoal?', texto: `${q ? `A fala "${q}"` : 'A fala'} em ${quando} sai sem bipe e aparece na legenda. Confira bem: se for um telefone, documento ou endereço de verdade, todo mundo vai saber.`, confirmar: 'Não é dado pessoal', perigo: true }))) return
    setProcurando(false)
    aoPor(`Tirei o bipe de ${q ? `"${q}"` : 'uma fala'} em ${quando}.`)
    mandar([{ op: 'dado.ignorar', video: a.video, inicio: x.inicio, fim: Math.min(x.fim, x.inicio + MAX_S) }])
  }
  return { pedir, procurando }
}

/** Não há bipe onde o vídeo está: leva até cada um. */
export function OndeTemBipe() {
  const { fala, projeto, edl, irPara } = useEditor()
  const nav = useNavigate()
  const lista = projeto.videos.flatMap((v) => (dadosDe(fala?.[v.id]) ?? []).filter((x) => !jaSolto(projeto, v.id, x) && janelaFinal(edl, { video: v.id, ...x })).map((x) => ({ video: v.id, s: x.inicio, t: finalMaisPerto(edl, v.id, x.inicio) })))
    .sort((a, b) => a.t - b.t).slice(0, 6)
  return (
    <div role="status" className="mt-1.5 text-texto2">
      <p>{lista.length ? 'Neste ponto não há bipe de dado pessoal. Vá até ele e toque de novo em "Não é dado pessoal":' : 'Pare o vídeo na fala que saiu com bipe e toque de novo em "Não é dado pessoal".'}</p>
      <div className="mt-2 flex flex-wrap gap-1.5">
        {lista.map((x) => <Botao key={`${x.video}${x.s}`} tam="sm" icone={Play} aria-label={`Ir para o bipe em ${mmssCurto(x.t)}`} onMouseDown={semFoco} onClick={() => irPara(x.video, x.s)}><span className="num">{mmssCurto(x.t)}</span></Botao>)}
        <Botao tam="sm" variante="fantasma" icone={Settings} onClick={() => nav(`/configuracoes?aba=canal${projeto.canal ? `&canal=${encodeURIComponent(projeto.canal)}` : ''}#privacidade`)}>Abrir Privacidade</Botao>
      </div>
    </div>
  )
}

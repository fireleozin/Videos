// "Não é placa": a pessoa aponta no vídeo a parte borrada que não é placa. Tirar um borrão sempre pergunta antes.
import { useEffect, useState } from 'react'
import { X } from 'lucide-react'
import { Botao, useConfirmar } from '../../../components/ui'
import { useEditor } from '../editor'

const LARG = 0.16
const prender = (v: number, a: number, b: number) => Math.min(Math.max(v, a), b)
const r3 = (v: number) => Math.round(v * 1000) / 1000

export function ApontarPlaca() {
  const { agulha, relogio, projeto, mandar, controle } = useEditor()
  const confirmar = useConfirmar()
  const [ligado, setLigado] = useState(false)
  useEffect(() => {
    const f = () => { relogio.pausar(); setLigado(true) }
    window.addEventListener('destaq:apontar-placa', f)
    return () => window.removeEventListener('destaq:apontar-placa', f)
  }, [relogio])
  useEffect(() => {
    if (!ligado) return
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') { e.stopPropagation(); setLigado(false) } }
    window.addEventListener('keydown', esc, true)
    return () => window.removeEventListener('keydown', esc, true)
  }, [ligado])
  if (!ligado) return null

  async function marcar(fx: number, fy: number) {
    const o = agulha(), v = projeto.videos.find((x) => x.id === o?.video)
    if (!o || !v) return
    setLigado(false)
    // só dá para saber o lugar no vídeo original quando ele tem o mesmo formato do projeto (nada foi recortado)
    if ((v.h > v.w) !== (projeto.formato === 'vertical')) {
      controle.falar({ tipo: 'nao_da', resumo: 'Neste vídeo a imagem foi recortada para caber no formato, e ainda não sei soltar um borrão assim. A placa continua borrada.' })
      return
    }
    const alt = LARG * (v.w / v.h) * 0.6
    if (!(await confirmar({ titulo: 'Isso não é placa?', texto: 'O borrão deste ponto sai do vídeo pronto. Confira bem: se for uma placa de verdade, ela vai aparecer.', confirmar: 'Não é placa', perigo: true }))) return
    mandar([{ op: 'placa.ignorar', video: o.video, inicio: Math.max(0, o.s - 1), fim: Math.min(v.dur, o.s + 1), x: r3(prender(fx - LARG / 2, 0, 1 - LARG)), y: r3(prender(fy - alt / 2, 0, 1 - alt)), w: LARG, h: r3(alt) }])
  }
  return (
    <div role="application" aria-label="Clique na parte borrada que não é placa. Esc desiste."
      className="absolute inset-0 z-30 cursor-crosshair bg-black/30"
      onClick={(e) => { e.stopPropagation(); const r = e.currentTarget.getBoundingClientRect(); void marcar((e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height) }}>
      <div className="absolute inset-x-2 top-2 flex items-center justify-between gap-2 rounded-xl border border-linha2 bg-painel px-3 py-2 text-[13px] text-texto" onClick={(e) => e.stopPropagation()}>
        <span>Clique na parte borrada</span>
        <Botao tam="sm" icone={X} onClick={() => setLigado(false)}>Desistir</Botao>
      </div>
    </div>
  )
}

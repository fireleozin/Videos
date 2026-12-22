// "Não é placa": a pessoa aponta no vídeo a parte borrada que não é placa. Tirar um borrão sempre pergunta antes.
import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { X } from 'lucide-react'
import { Botao, useConfirmar } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { useEditor } from '../editor'
import type { PlayerEditor } from './usePlayer'

const prender = (v: number, a: number, b: number) => Math.min(Math.max(v, a), b)
const r3 = (v: number) => Math.round(v * 1000) / 1000

export function ApontarPlaca({ p }: { p: PlayerEditor }) {
  const { agulha, relogio, mandar, largura } = useEditor()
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
  // só a prévia preparada mostra o borrão; sem ela não há em que clicar
  const comBorrao = p.agora.fonte === 'base'

  async function marcar(fx: number, fy: number) {
    const o = agulha()
    if (!o) return
    setLigado(false)
    if (!(await confirmar({ titulo: 'Isso não é placa?', texto: 'O borrão deste ponto sai do vídeo pronto. Confira bem: se for uma placa de verdade, ela vai aparecer.', confirmar: 'Não é placa', perigo: true }))) return
    // o servidor sabe como o vídeo foi recortado e acha o borrão que está neste ponto do quadro
    mandar([{ op: 'placa.ignorar', video: o.video, s: r3(o.s), ponto_no_quadro: { x: r3(prender(fx, 0, 1)), y: r3(prender(fy, 0, 1)) } }])
  }
  const quadro = p.refA.current?.closest('.dc-tela')
  return (
    <>
      <div role="application" aria-label="Clique na parte borrada que não é placa. Esc desiste."
        className={cx('absolute inset-0 z-30', comBorrao ? 'cursor-crosshair' : 'cursor-not-allowed')}
        onClick={(e) => { e.stopPropagation(); if (!comBorrao) return; const r = e.currentTarget.getBoundingClientRect(); void marcar((e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height) }} />
      {/* fora do quadro: num vídeo em pé, o recado não caberia nele */}
      {quadro && createPortal(
        <div data-apontar className="absolute inset-x-2 top-2 z-40 mx-auto flex max-w-[460px] items-center justify-between gap-2 rounded-xl border border-linha2 bg-painel px-3 py-2 text-[13px] leading-[18px] text-texto shadow-flutua">
          <span role="status">{comBorrao ? `Vá até o momento em que o borrão aparece e ${largura === 'celular' ? 'toque' : 'clique'} nele.` : 'Neste ponto a prévia ainda não mostra borrão. Vá até onde ele aparece ou espere a prévia ficar pronta.'}</span>
          <Botao tam="sm" icone={X} className={largura === 'celular' ? '!h-11' : undefined} onClick={() => setLigado(false)}>Desistir</Botao>
        </div>, quadro)}
    </>
  )
}

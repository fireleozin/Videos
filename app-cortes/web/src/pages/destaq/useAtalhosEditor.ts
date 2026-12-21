// Atalhos do teclado do editor. Não brigam com quem está escrevendo, com janela aberta nem com botão em foco.
import { useEffect, useRef } from 'react'
import { opsDeApagar, useEditor } from './editor'
import { paraOrigem } from '../../lib/destaq/edl.ts'

const escrevendo = (e: KeyboardEvent) => {
  const a = e.target as HTMLElement | null
  return !!a && (a.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(a.tagName) && !(a instanceof HTMLInputElement && ['checkbox', 'radio'].includes(a.type)))
}

export function useAtalhosEditor() {
  const ed = useEditor()
  const ref = useRef(ed)
  ref.current = ed
  useEffect(() => {
    // a janela aberta é anotada na captura: quando o Esc chega aqui, o Modal já saiu da página
    let comJanela = false
    const anotar = () => { comJanela = !!document.querySelector('[role="dialog"][aria-modal="true"]') }
    const f = (e: KeyboardEvent) => {
      if (e.defaultPrevented || comJanela || escrevendo(e)) return
      const x = ref.current, { relogio, edl } = x, k = e.key.toLowerCase()
      const feito = () => e.preventDefault()
      if ((e.ctrlKey || e.metaKey) && !e.altKey) {
        if (k === 'z') { feito(); if (e.shiftKey) x.controle.refazer(); else x.controle.desfazer() } else if (k === 'y') { feito(); x.controle.refazer() }
        return
      }
      if (e.altKey) return
      const alvo = e.target as HTMLElement
      const emBotao = !!alvo.closest?.('button, a, [role="button"], [role="slider"], [role="separator"], input')
      const item = x.itemEscolhido
      const passo = e.shiftKey ? 1 : 0.1
      switch (k) {
        case ' ': if (!emBotao) { feito(); relogio.alternar() } return
        case 'k': feito(); return relogio.alternar()
        case 'j': feito(); return relogio.ir(relogio.t - 5)
        case 'l': feito(); return relogio.ir(relogio.t + 5)
        case 'arrowleft': case 'arrowright': feito(); relogio.pausar(); return relogio.ir(relogio.t + (k === 'arrowleft' ? -1 : 1) * (e.shiftKey ? 1 : 1 / edl.fps))
        case 'home': feito(); return relogio.ir(0)
        case 'end': feito(); return relogio.ir(edl.total_final)
        case 's': { const o = paraOrigem(edl, relogio.t); if (o) { feito(); x.mandar([{ op: 'trecho.dividir', trecho: o.trecho, em: o.s }]) } return }
        case 'delete': case 'backspace': { const ops = opsDeApagar(x.selecao, x.projeto); if (ops.length) { feito(); x.mandar(ops); x.escolher(null) } return }
        case ',': case '.': case '<': case '>':
          if (item) { feito(); const d = k === ',' || k === '<' ? -passo : passo; x.mandar([{ op: 'item.mover', id: item.id, video: item.video, inicio: Math.max(0, item.inicio + d), fim: item.fim + d }], { grupo: `setas-${item.id}` }) }
          return
        case '[': case ']': {
          const o = x.agulha()
          if (!item || !o || o.video !== item.video) return
          feito()
          const inicio = k === '[' ? o.s : item.inicio, fim = k === ']' ? o.s : item.fim
          if (fim - inicio >= 0.1) x.mandar([{ op: 'item.mover', id: item.id, video: item.video, inicio, fim }])
          return
        }
        case 'f': feito(); return x.setFoco(!x.foco)
        case 'escape': if (x.momento) x.fecharMomento(); else if (x.selecao) x.escolher(null); else if (x.foco) x.setFoco(false); return
        case '?': feito(); window.dispatchEvent(new Event('destaq:atalhos'))
      }
    }
    window.addEventListener('keydown', anotar, true)
    window.addEventListener('keydown', f)
    return () => { window.removeEventListener('keydown', anotar, true); window.removeEventListener('keydown', f) }
  }, [])
}

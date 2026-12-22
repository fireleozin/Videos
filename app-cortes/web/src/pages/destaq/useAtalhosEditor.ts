// Atalhos do teclado do editor. Não brigam com quem está escrevendo, com janela aberta nem com botão em foco.
import { useEffect, useRef } from 'react'
import { useToast } from '../../components/Toast'
import { opsDeApagar, useEditor } from './editor'
import { colar, copiar, duplicar } from './linha/copiar'
import { apararNarracao } from './linha/tempo'
import { ehNarracao } from './nomes'
import { mudarDesfoque } from './paineis/AjusteDesfoque'
import { finalParaMontado, janelaFinal, paraOrigem, temLugar } from '../../lib/destaq/edl.ts'

const escrevendo = (e: KeyboardEvent) => {
  const a = e.target as HTMLElement | null
  return !!a && (a.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(a.tagName) && !(a instanceof HTMLInputElement && ['checkbox', 'radio'].includes(a.type)))
}

/** Ctrl+Z, Ctrl+Y ou Ctrl+Shift+Z com o campo do chat vazio (é onde o foco fica depois de mandar): vale o projeto, a não ser que
 *  haja texto para trazer de volta (a pessoa apagou o que escrevia; quem marca é o CampoChat) */
const voltaDoCampoVazio = (e: KeyboardEvent) => (e.ctrlKey || e.metaKey) && !e.altKey && (e.key.toLowerCase() === 'z' || (!e.shiftKey && e.key.toLowerCase() === 'y'))
  && e.target instanceof HTMLTextAreaElement && !e.target.value && !!e.target.closest('[data-campo-chat]')
  && !e.target.hasAttribute(e.key.toLowerCase() === 'z' && !e.shiftKey ? 'data-volta-texto' : 'data-vai-texto')

export function useAtalhosEditor() {
  const ed = useEditor()
  const ref = useRef(ed)
  ref.current = ed
  const toast = useToast(), aviso = useRef(toast)
  aviso.current = toast
  useEffect(() => {
    // a janela aberta é anotada na captura: quando o Esc chega aqui, o Modal já saiu da página
    let comJanela = false
    const anotar = () => { comJanela = !!document.querySelector('[role="dialog"][aria-modal="true"]') }
    // Ctrl+S: o projeto já se salva sozinho. Em qualquer lugar da tela, a janela de salvar a página nunca abre
    const salvar = (e: KeyboardEvent) => {
      if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey || e.key.toLowerCase() !== 's') return
      e.preventDefault()
      if (e.repeat) return
      const { salvar: s, pendentes, semGuarda } = ref.current.controle.ler()
      if (s !== 'salvando' && !pendentes) aviso.current.ok('Tudo salvo')
      else aviso.current.info(s === 'salvo' || s === 'salvando' ? 'Salvando…' : semGuarda ? 'Ainda não foi salvo. Não feche esta tela.' : 'Guardado aqui. Entra no projeto assim que der.')
    }
    const f = (e: KeyboardEvent) => {
      if (e.defaultPrevented || comJanela || (escrevendo(e) && !voltaDoCampoVazio(e))) return
      const x = ref.current, { relogio, edl } = x, k = e.key.toLowerCase()
      const feito = () => e.preventDefault()
      // liga e desliga: segurar a tecla vale uma vez só
      if (e.repeat && !e.ctrlKey && !e.metaKey && [' ', 'k', 'f', 's', '?'].includes(k)) { if (k !== ' ' || !(e.target as HTMLElement).closest?.('button, a, [role="button"]')) feito(); return }
      if ((e.ctrlKey || e.metaKey) && !e.altKey) {
        if (e.shiftKey ? k === 'z' : 'zycvd'.includes(k)) {
          // com um texto marcado na página, Ctrl+C copia o texto. A marca que sobrou num campo já fechado não conta
          const marca = getSelection()
          if (k === 'c' && marca && !marca.isCollapsed && marca.toString()) return
          if (e.repeat && 'cvd'.includes(k)) { feito(); return }
          if (k === 'c' || k === 'v' || k === 'd') { feito(); const r = (k === 'c' ? copiar : k === 'v' ? colar : duplicar)(x); if (r.texto) aviso.current[r.ok ? 'ok' : 'info'](r.texto); return }
        }
        if (k === 'z') { feito(); if (e.shiftKey) x.controle.refazer(); else x.controle.desfazer() } else if (k === 'y') { feito(); x.controle.refazer() }
        return
      }
      if (e.altKey) return
      const alvo = e.target as HTMLElement
      const emBotao = !!alvo.closest?.('button, a, [role="button"], [role="slider"], [role="separator"], input')
      const item = x.itemEscolhido && temLugar(x.itemEscolhido) ? x.itemEscolhido : null      // "vídeo todo" não anda
      const narra = x.itemEscolhido && ehNarracao(x.itemEscolhido) ? x.itemEscolhido : null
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
          if (x.selecao?.tipo === 'desfoque') { const id = x.selecao.id, b = x.projeto.desfoques.find((i) => i.id === id), d = k === ',' || k === '<' ? -passo : passo; if (b && b.inicio + d >= 0) { feito(); mudarDesfoque(x, b, { video: b.video, inicio: b.inicio + d, fim: b.fim + d }, `setas-${b.x}-${b.y}`) } return }
          if (item) { feito(); const d = k === ',' || k === '<' ? -passo : passo; x.mandar([{ op: 'item.mover', id: item.id, video: item.video, inicio: Math.max(0, item.inicio + d), fim: item.fim + d }], { grupo: `setas-${item.id}` }) }
          else if (narra) { const j = janelaFinal(edl, narra), t = Math.max(0, (j?.[0] ?? 0) + (k === ',' || k === '<' ? -passo : passo)); feito(); if (t < edl.total_final - 0.1) x.mandar([{ op: 'item.mover', id: narra.id, linha: Math.round(finalParaMontado(edl, t) * 1000) / 1000 }], { grupo: `setas-${narra.id}` }) }
          return
        case '[': case ']': {
          if (narra) {          // a narração não tem lugar numa cena: apara no tempo do vídeo pronto
            const j = janelaFinal(edl, narra), c = j && relogio.t > j[0] + 0.01 && relogio.t < j[1] - 0.01 ? apararNarracao(edl, narra, k === '[' ? 'ini' : 'fim', relogio.t) : null
            feito()
            if (c) x.mandar([{ op: 'midia.mudar', id: narra.id, ...c }])
            return
          }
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
    window.addEventListener('keydown', salvar, true)
    window.addEventListener('keydown', f)
    return () => { window.removeEventListener('keydown', anotar, true); window.removeEventListener('keydown', salvar, true); window.removeEventListener('keydown', f) }
  }, [])
}

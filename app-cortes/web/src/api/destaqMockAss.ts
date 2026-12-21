// Legenda (.ass) do modo de exemplo: imita o que o app monta de verdade, só para a tela ter o que desenhar sem o motor.
import type { Fala, Item, Projeto } from './tiposDestaq'
import { janelaMontada, montarEdl, paraMontado } from '../lib/destaq/edl.ts'

const hora = (s: number) => {
  const c = Math.max(0, Math.round(s * 100))
  return `${Math.floor(c / 360000)}:${String(Math.floor(c / 6000) % 60).padStart(2, '0')}:${String(Math.floor(c / 100) % 60).padStart(2, '0')}.${String(c % 100).padStart(2, '0')}`
}
/** "#3EE58A" → "&H8AE53E&" */
const corAss = (h: string) => { const x = h.replace('#', '').padEnd(6, '0'); return `&H${x.slice(4, 6)}${x.slice(2, 4)}${x.slice(0, 2)}&`.toUpperCase() }
const limpo = (t: string) => t.replace(/[{}\\]/g, '')
export const regra = <T,>(p: Projeto, chave: string, padrao: T): T => (p.regras.find((r) => r.chave === chave)?.valor as T) ?? padrao

const DINHEIRO: Record<string, string> = { trezentos: '300', cento: '100', duzentos: '200', cinquenta: '50' }

function textoDe(i: Item, W: number, H: number, a: number, b: number): string {
  const k = (i.tamanho ?? 100) / 100
  const x = i.pos?.modo === 'livre' ? ((i.pos.x_pct ?? 50) / 100) * W : W / 2
  const y = i.pos?.modo === 'livre' ? ((i.pos.y_pct ?? 50) / 100) * H : (i.pos?.modo === 'baixa' ? 0.62 : i.pos?.modo === 'media' ? 0.44 : H > W ? 0.205 : 0.14) * H
  const estilo = i.estilo === 'dinheiro' ? 'Dinheiro' : i.estilo === 'tarja' ? 'Tarja' : 'Contorno'
  const base = estilo === 'Dinheiro' ? 150 : estilo === 'Tarja' ? 76 : 124
  const anim = i.animacao === 'nenhuma' ? '' : i.animacao === 'aparecer' ? '\\fad(200,250)' : '\\fscx85\\fscy85\\t(0,140,\\fscx103\\fscy103)\\t(140,240,\\fscx100\\fscy100)\\fad(0,250)'
  const t = limpo(i.texto ?? '')
  const linhas = quebrar(estilo === 'Dinheiro' ? t.toUpperCase() : t, Math.floor((W * 0.84) / (base * k * 0.6)))
  return `Dialogue: 12,${hora(a)},${hora(b)},${estilo},,0,0,0,,{\\an5\\pos(${Math.round(x)},${Math.round(y)})\\fs${Math.round(base * k)}${i.cor ? `\\1c${corAss(i.cor)}` : ''}${anim}}${linhas.join('\\N')}`
}
function quebrar(t: string, max: number): string[] {
  const out: string[] = []
  for (const w of t.split(/\s+/)) {
    const u = out[out.length - 1]
    if (u !== undefined && (u + ' ' + w).length <= Math.max(6, max)) out[out.length - 1] = `${u} ${w}`
    else out.push(w)
  }
  return out.slice(0, 3)
}

export function assDeExemplo(p: Projeto, fala: Fala): string {
  const [W, H] = p.formato === 'vertical' ? [1080, 1920] : [1920, 1080]
  const e = montarEdl(p, { fala })
  const tam = Math.round((W < H ? 96 : 72) * (Number(regra(p, 'legenda.tamanho', 100)) / 100))
  const altura = Number(regra(p, 'legenda.altura', W < H ? 70 : 84))
  const cor = regra(p, 'legenda.cor', '#FFFFFF')
  const grana = regra<{ cor?: string; prefixo?: boolean } | null>(p, 'legenda.dinheiro', null)
  const caixaAlta = regra(p, 'legenda.caixa_alta', true)
  const fundo = regra(p, 'legenda.fundo', false)
  const porVez = Math.min(6, Math.max(1, Number(regra(p, 'legenda.palavras_por_vez', 3))))
  const est = (nome: string, fonte: string, tamanho: number, c: string, borda: string, contorno: number, sombra: number, tipo = 1) =>
    `Style: ${nome},${fonte},${tamanho},${corAss(c).replace('&H', '&H00').slice(0, -1)},&H00FFFFFF,${borda},&H60000000,0,0,0,0,100,100,0,0,${tipo},${contorno},${sombra},5,40,40,40,1`
  const linhas = [
    '[Script Info]', 'ScriptType: v4.00+', `PlayResX: ${W}`, `PlayResY: ${H}`, 'WrapStyle: 2', 'ScaledBorderAndShadow: yes', 'YCbCr Matrix: TV.709', '',
    '[V4+ Styles]', 'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
    est('Legenda', 'Montserrat ExtraBold', tam, cor, fundo ? '&H50000000' : '&H00101010', fundo ? 14 : 6, fundo ? 0 : 3, fundo ? 3 : 1),
    est('Contorno', 'Montserrat Black', 124, '#FFFFFF', '&H00000000', 6.5, 3),
    est('Dinheiro', 'Montserrat Black', 150, '#3EE58A', '&H000B1404', 7, 4),
    est('Tarja', 'Inter Black', 76, '#111111', '&H00FFFFFF', 18, 0, 3), '',
    '[Events]', 'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text',
  ]
  if (regra(p, 'legenda.ligada', true)) {
    for (const v of p.videos) {
      const vivas = (fala[v.id]?.frases ?? []).flatMap((f) => {
        const ws = f.palavras.flatMap(([ini, fim, w]) => {
          if (p.riscos.some((r) => r.ligado && r.video === v.id && Math.min(r.fim, fim) - Math.max(r.inicio, ini) > (fim - ini) / 2)) return []
          if (p.legenda.esconder.some((x) => x.video === v.id && ini >= x.inicio - 0.01 && fim <= x.fim + 0.01)) return []
          const a = paraMontado(e, v.id, ini)
          if (a === null) return []
          const nu = w.toLowerCase().replace(/[^\p{L}]/gu, '')
          const troca = p.legenda.trocas.find((t) => (t.todas ? t.de.toLowerCase() === nu : t.video === v.id && Math.abs((t.inicio ?? -1) - ini) < 0.05))
          let txt = troca ? troca.para : w, eGrana = false
          if (DINHEIRO[nu]) { txt = `${grana?.prefixo ? 'R$ ' : ''}${DINHEIRO[nu]}`; eGrana = true }
          return [{ a, b: a + fim - ini, txt: limpo(caixaAlta ? txt.toUpperCase() : txt), eGrana }]
        })
        const blocos: (typeof ws)[] = []
        ws.forEach((x, k) => { if (k % porVez === 0) blocos.push([x]); else blocos[blocos.length - 1].push(x) })
        return blocos
      })
      vivas.forEach((b, k) => {
        const fim = Math.min(b[b.length - 1].b + 0.25, vivas[k + 1]?.[0].a ?? Infinity)
        if (fim <= b[0].a) return
        const t = b.map((x) => (x.eGrana ? `{\\1c${corAss(grana?.cor ?? '#3EE58A')}}${x.txt}{\\1c${corAss(cor)}}` : x.txt)).join(' ')
        linhas.push(`Dialogue: 5,${hora(b[0].a)},${hora(fim)},Legenda,,0,0,0,,{\\an5\\pos(${W / 2},${Math.round((altura / 100) * H)})}${t}`)
      })
    }
  }
  for (const i of p.itens) {
    if (i.tipo !== 'texto' || !i.ligado) continue
    const j = janelaMontada(e, i)
    if (j) linhas.push(textoDe(i, W, H, j[0], j[1]))
  }
  return linhas.join('\n') + '\n'
}

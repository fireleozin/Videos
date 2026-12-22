// Liga os dois <video> ao projeto e ao relógio do editor.
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { MOCK } from '../../../api/client'
import { PlayerBase } from '../../../lib/playerBase'
import type { Ouvinte } from '../../../lib/playerBase'
import type { ParteEnquadro } from '../../../api/tiposDestaq'
import { pedacosFinais } from '../../../lib/destaq/edl.ts'
import { useEditor } from '../editor'
import { fonteEm, fontesDoVideo, ondeMudou, pedacosDaPrevia } from './pedacos.ts'
import type { Fonte1 } from './pedacos.ts'

export interface PlayerEditor {
  refA: React.RefObject<HTMLVideoElement>
  refB: React.RefObject<HTMLVideoElement>
  player: React.MutableRefObject<PlayerBase | null>
  /** (final, montado) a cada quadro, sem React */
  aoQuadro: (f: Ouvinte) => () => void
  esperando: boolean
  fontes: Record<string, Fonte1[]>
  /** o que está na agulha agora: de que vídeo e de que fonte (muda só na troca) */
  agora: { video: string; fonte: Fonte1['fonte']; ruim: boolean }
  /** o navegador não abre o original de algum vídeo */
  ruins: ReadonlyMap<string, boolean>
}

export function usePlayer(): PlayerEditor {
  const { edl, preparo, projeto, relogio, protecoes, previaOriginal } = useEditor()
  const refA = useRef<HTMLVideoElement>(null), refB = useRef<HTMLVideoElement>(null)
  const player = useRef<PlayerBase | null>(null)
  const espera = useRef(new Set<Ouvinte>())
  const [esperando, setEsperando] = useState(false)
  const [ruins, setRuins] = useState<ReadonlyMap<string, boolean>>(() => new Map())
  const placa = protecoes.some((p) => p.id === 'placa' && p.ligada)
  const original = previaOriginal || !placa

  // o preparo chega de 1 em 1 s: só refaz quando algum endereço muda
  const chaveFontes = JSON.stringify([original, Object.entries(preparo).map(([v, p]) => [v, p.base.url, p.base.estado === 'ok', p.base.partes, p.original?.url, p.som?.url])])
  // cada parte da base mostra o enquadramento de quando chegou. Mudou à mão depois disso: ela só vale onde ficou igual
  const feitaCom = useRef(new Map<string, ParteEnquadro[]>())
  const chaveEnquadre = JSON.stringify(Object.entries(projeto.enquadramento).map(([v, e]) => [v, e.partes]))
  const fontes = useMemo(() => {
    const quais = (v: string) => projeto.enquadramento[v]?.partes ?? []
    return Object.fromEntries(Object.entries(preparo).map(([v, p]) => {
      for (const u of [p.base.url, ...(p.base.partes ?? []).map((x) => x.url)]) if (u && !feitaCom.current.has(u)) feitaCom.current.set(u, quais(v))
      return [v, fontesDoVideo(p, { original, ruins, mudou: (u, de, ate) => ondeMudou(feitaCom.current.get(u) ?? [], quais(v), de, ate) })]
    }))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chaveFontes, chaveEnquadre, ruins])
  const lista = useMemo(() => pedacosDaPrevia(pedacosFinais(edl), fontes, projeto.volumes), [edl, fontes, projeto.volumes])

  const [agora, setAgora] = useState<PlayerEditor['agora']>({ video: '', fonte: 'sem', ruim: false })
  const contexto = useRef({ fontes, ruins, preparo })
  contexto.current = { fontes, ruins, preparo }
  const olhar = useCallback(() => {
    const p = player.current?.atual, c = contexto.current
    if (!p) return
    const f = fonteEm(c.fontes[p.origem], player.current!.origem)
    const o = c.preparo[p.origem]?.original?.url
    const x = { video: p.origem, fonte: f?.fonte ?? 'sem' as const, ruim: !!o && c.ruins.has(o) }
    setAgora((y) => (y.video === x.video && y.fonte === x.fonte && y.ruim === x.ruim ? y : x))
  }, [])

  const inicio = useRef(0)
  const pronto = useRef(false)      // antes da primeira lista, o player ainda não sabe onde a agulha está
  useEffect(() => {
    if (!refA.current || !refB.current) return
    const p: PlayerBase = new PlayerBase([refA.current, refB.current], (e) => {
      setEsperando(e.esperando)
      if (e.tocando !== relogio.tocando) relogio.doMotor(relogio.t, e.tocando)
    }, { aoFalhar: (url, soImagem) => setRuins((r) => new Map(r).set(url, soImagem)) })
    player.current = p
    if (MOCK) (window as unknown as { __previa: PlayerBase }).__previa = p      // os testes medem por aqui
    pronto.current = false
    let k: unknown = null
    const ouvir: Ouvinte = (t) => {
      if (!pronto.current) return
      relogio.doMotor(t, p.tocando)
      if (p.atual !== k) { k = p.atual; olhar() }
    }
    const soltar = [p.aoQuadro(ouvir), ...[...espera.current].map((f) => p.aoQuadro(f))]
    const t = relogio.t
    soltar.push(relogio.ligarMotor({ ir: (x) => p.ir(x), tocar: () => p.tocar(), pausar: () => p.pausar() }))
    inicio.current = t
    return () => { inicio.current = relogio.t; soltar.forEach((f) => f()); p.destruir(); player.current = null }
  }, [relogio, olhar])

  useEffect(() => {
    const p = player.current
    if (!p) return
    if (!pronto.current) {
      p.definir(lista, true)
      pronto.current = true
      p.ir(inicio.current)
    } else p.definir(lista, !p.tocando)      // parado, quem recoloca a agulha é o editor
    olhar()
  }, [lista, relogio, olhar])

  const aoQuadro = useCallback((f: Ouvinte) => {
    espera.current.add(f)
    const soltar = player.current?.aoQuadro(f)
    return () => { espera.current.delete(f); soltar?.() }
  }, [])
  return { refA, refB, player, aoQuadro, esperando, fontes, agora, ruins }
}

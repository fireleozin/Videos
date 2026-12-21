import { PlayerBase, montarPedacos, type PedacoBase } from '../src/lib/playerBase'

type Reg = { v: number; agora: number; exp: number; mt: number }
const vs = [document.getElementById('a') as HTMLVideoElement, document.getElementById('b') as HTMLVideoElement]
const quadros: Reg[] = []
const trocas: { agora: number; v: number }[] = []
let visivel = 0
vs.forEach((v, i) => { const f = (_n: number, m: VideoFrameCallbackMetadata) => { quadros.push({ v: i, agora: performance.now(), exp: m.expectedDisplayTime, mt: m.mediaTime }); v.requestVideoFrameCallback(f) }; v.requestVideoFrameCallback(f) })
const marcar = (i: number) => { if (visivel !== i || !trocas.length) { visivel = i; trocas.push({ agora: performance.now(), v: i }) } }
const quando = (v: HTMLVideoElement, e: string) => new Promise((r) => v.addEventListener(e, r, { once: true }))
const abre = async (v: HTMLVideoElement, url: string, s: number) => { v.muted = false; v.preload = 'auto'; v.src = url; await quando(v, 'loadeddata'); const p = quando(v, 'seeked'); v.currentTime = s; await p }

// medidor de som: tudo o que alguém ligar na saída passa por uma soma, e um worklet anota o nível a cada 128 amostras
let som: { t: number; r: number }[] = []
const somas = new Map<BaseAudioContext, GainNode>()
const ligar = AudioNode.prototype.connect as (this: AudioNode, d: AudioNode, ...r: number[]) => AudioNode
AudioNode.prototype.connect = function (this: AudioNode, d: AudioNode, ...r: number[]) {
  if (!(d instanceof AudioDestinationNode) || [...somas.values()].includes(this as GainNode)) return ligar.call(this, d, ...r)
  let s = somas.get(d.context)
  if (!s) { s = d.context.createGain(); somas.set(d.context, s); ligar.call(s, d); void medidor(d.context as AudioContext, s) }
  return ligar.call(this, s)
} as typeof AudioNode.prototype.connect
async function medidor(ac: AudioContext, s: GainNode) {
  const cod = `registerProcessor('medidor', class extends AudioWorkletProcessor { process(e){ const x=e[0][0]; let s=0; if(x) for(const a of x) s+=a*a; this.port.postMessage([currentTime, x?Math.sqrt(s/x.length):0]); return true } })`
  await ac.audioWorklet.addModule(URL.createObjectURL(new Blob([cod], { type: 'text/javascript' })))
  const med = new AudioWorkletNode(ac, 'medidor')
  med.port.onmessage = (e) => som.push({ t: e.data[0], r: e.data[1] })
  ligar.call(s, med)
}
async function ligarSom() {
  const ac = new AudioContext({ latencyHint: 'interactive' })
  vs.forEach((v) => ac.createMediaElementSource(v).connect(ac.destination))
  await ac.resume()
}

const metodos = {
  /** um <video> só: chegou no fim do pedaço, salta (é o que o PlayerCorte de hoje faz) */
  async um(ps: PedacoBase[]) {
    const v = vs[0]; await abre(v, ps[0].url, ps[0].inicio); marcar(0); await v.play()
    for (let k = 0; k < ps.length; k++) {
      await new Promise<void>((r) => { const f = () => (!v.seeking && v.currentTime >= ps[k].fim - 0.008 && v.currentTime < ps[k].fim + 3 ? r() : requestAnimationFrame(f)); f() })
      if (k + 1 < ps.length) v.currentTime = ps[k + 1].inicio
    }
    v.pause()
  },
  /** dois <video>: o próximo espera parado no 1º quadro e só recebe o play() na emenda */
  async dois(ps: PedacoBase[]) {
    await Promise.all([abre(vs[0], ps[0].url, ps[0].inicio), abre(vs[1], ps[1].url, ps[1].inicio)])
    vs[1].style.zIndex = '0'; vs[0].style.zIndex = '1'; marcar(0); await vs[0].play()
    for (let k = 0; k < ps.length; k++) {
      const v = vs[k % 2], o = vs[1 - (k % 2)]
      await new Promise<void>((r) => { const f = () => (v.currentTime >= ps[k].fim - 0.008 ? r() : requestAnimationFrame(f)); f() })
      if (k + 1 < ps.length) {
        void o.play(); o.style.zIndex = '1'; v.style.zIndex = '0'; marcar(1 - (k % 2)); v.pause()
        if (k + 2 < ps.length) v.currentTime = ps[k + 2].inicio
      } else v.pause()
    }
  },
  /** PlayerBase: o próximo entra andando ("embalo") e a emenda só troca quem aparece */
  async player(ps: PedacoBase[]) {
    const fim = new Promise<void>((r) => {
      let tocou = false
      const p = new PlayerBase([vs[0], vs[1]], (e) => { marcar(e.ativo); if (e.tocando) tocou = true; else if (tocou) r() })
      ;(window as unknown as { p: PlayerBase }).p = p
      p.definir(ps)
      setTimeout(() => p.tocar(), 1500)
    })
    await fim
  },
}

async function medir(metodo: keyof typeof metodos, ps: PedacoBase[], comSom: boolean) {
  if (comSom && metodo !== 'player') await ligarSom()      // o PlayerBase liga o dele
  await metodos[metodo](ps)
  const pecas = montarPedacos(ps)
  // linha do que aparece na tela: quadro do elemento visível em cada momento
  const vistos: { t: number; mt: number }[] = []
  const quem = (t: number) => { let v = trocas[0]?.v ?? 0; for (const x of trocas) if (x.agora <= t) v = x.v; return v }
  for (const q of quadros) if (quem(q.agora) === q.v) vistos.push({ t: q.agora, mt: q.mt })
  for (const x of trocas.slice(1)) {       // na troca, aparece o último quadro que o outro já tinha
    const ult = [...quadros].reverse().find((q) => q.v === x.v && q.agora <= x.agora)
    if (ult) vistos.push({ t: x.agora, mt: ult.mt })
  }
  vistos.sort((a, b) => a.t - b.t)
  const Q = 1 / 30, res: { buraco: number; fora: number; comeu: number }[] = []
  let i0 = 0
  for (let k = 0; k + 1 < pecas.length; k++) {
    const p = pecas[k], n = pecas[k + 1]
    // último quadro do pedaço k
    let ult = -1
    for (let i = i0; i < vistos.length; i++) { const m = vistos[i].mt; if (m >= p.inicio - Q && m < p.fim - 0.001) ult = i; else if (ult >= 0 && m >= n.inicio - Q / 2 && m < n.fim) break }
    let pri = -1
    for (let i = ult + 1; i < vistos.length; i++) if (vistos[i].mt >= n.inicio - Q / 2 && vistos[i].mt < n.fim) { pri = i; break }
    if (ult < 0 || pri < 0) { res.push({ buraco: NaN, fora: -1, comeu: NaN }); continue }
    res.push({ buraco: vistos[pri].t - vistos[ult].t - Q * 1000, fora: pri - ult - 1, comeu: (vistos[pri].mt - n.inicio) * 1000 })
    i0 = pri
  }
  let silencio: number[] | null = null
  if (som.length) {
    const nivel = som.map((x) => x.r).sort((a, b) => a - b)[Math.floor(som.length * 0.8)] || 0
    silencio = []; let ini = -1
    for (let i = 0; i < som.length; i++) {
      const mudo = som[i].r < nivel * 0.2
      if (mudo && ini < 0) ini = i
      if (!mudo && ini >= 0) { if (ini > 0) silencio.push((som[i].t - som[ini].t) * 1000); ini = -1 }
    }
  }
  const p = (window as unknown as { p?: PlayerBase }).p
  return { res, silencio, emendas: p?.emendas ?? null, quadros: quadros.length, amostrasSom: som.length }
}
declare global { interface Window { medir: typeof medir } }
window.medir = medir
document.title = 'pronta'

// A prévia do Destaq Cut no navegador, com vídeos inventados que trazem o próprio número de quadro desenhado: tocar pulando
// cortes, som à parte, velocidade, congelar, troca de arquivo com o player andando, arrastar texto, ver o momento e o gasto
// por quadro. Precisa do FFmpeg.   PASTA=/caminho guarda fotos; FOTOS=1 tira só as fotos; MEDIR=1 mede o gasto por quadro.
import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { emParalelo, iniciar, vazando } from './comum.mjs'

const FPS = 30, L = 270, A = 480, BITS = 12, DUR = { V1: 30, V2: 6, V3: 4 }
const pasta = process.env.MIDIA_TESTE || fs.mkdtempSync(path.join(os.tmpdir(), 'previa-'))
fs.mkdirSync(pasta, { recursive: true })
const ff = (...a) => execFileSync('ffmpeg', ['-v', 'error', '-y', ...a])
const caixas = (cor) => [`drawbox=x=0:y=0:w=${L}:h=26:color=black:t=fill`, ...Array.from({ length: BITS }, (_, b) => `drawbox=x=${5 + b * 22}:y=4:w=18:h=18:color=white:t=fill:enable='gt(bitand(n,${1 << b}),0)'`), `drawbox=x=0:y=440:w=${L}:h=40:color=${cor}:t=fill`].join(',')
const video = (nome, dur, cor, som) => { if (!fs.existsSync(path.join(pasta, nome))) ff('-f', 'lavfi', '-i', `testsrc2=s=${L}x${A}:r=${FPS}:d=${dur}`, ...(som ? ['-f', 'lavfi', '-i', `sine=frequency=440:sample_rate=48000:duration=${dur}`] : []), '-vf', caixas(cor), '-c:v', 'libx264', '-preset', 'ultrafast', '-g', '15', '-pix_fmt', 'yuv420p', ...(som ? ['-c:a', 'aac'] : []), '-movflags', '+faststart', path.join(pasta, nome)) }
for (const v of ['V1', 'V2', 'V3']) {
  video(`${v}.mp4`, DUR[v], 'darkred', true)          // o original: faixa vermelha embaixo
  video(`${v}-base.mp4`, DUR[v], 'darkgreen', false)  // a base: faixa verde, sem som
  if (!fs.existsSync(path.join(pasta, `${v}.m4a`))) ff('-f', 'lavfi', '-i', `sine=frequency=440:sample_rate=48000:duration=${DUR[v]}`, '-c:a', 'aac', '-b:a', '128k', path.join(pasta, `${v}.m4a`))
}
video('janela.mp4', 10, 'gold', true)
// filmagem deitada para um projeto em pé: a cor diz de que parte dela é a imagem (esquerda vermelha, meio verde, direita azul)
if (!fs.existsSync(path.join(pasta, 'deitada-V1.mp4'))) ff('-f', 'lavfi', '-i', `color=c=red:s=640x360:r=${FPS}:d=20`, '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000:duration=20', '-vf', 'drawbox=x=214:y=0:w=213:h=360:color=green:t=fill,drawbox=x=427:y=0:w=213:h=360:color=blue:t=fill', '-c:v', 'libx264', '-preset', 'ultrafast', '-g', '15', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-movflags', '+faststart', path.join(pasta, 'deitada-V1.mp4'))
// como o HEVC num navegador que não o conhece: abre, tem som e não tem imagem
fs.copyFileSync(path.join(pasta, 'V1.m4a'), path.join(pasta, 'mudo-V1.mp4'))
// a base de V1 em partes de 4 s, cada uma num arquivo que começa em 0; a segunda também refeita (faixa azul)
const PARTE = 4
for (let k = 0; k < 5; k++) for (const novo of k === 1 ? [false, true] : [false]) {
  const arq = path.join(pasta, `V1-parte-${k}${novo ? '-novo' : ''}.mp4`)
  if (!fs.existsSync(arq)) ff('-ss', String(k * PARTE), '-t', String(PARTE), '-i', path.join(pasta, 'V1-base.mp4'), ...(novo ? ['-vf', `drawbox=x=0:y=440:w=${L}:h=40:color=navy:t=fill`] : []), '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '16', '-g', '15', '-pix_fmt', 'yuv420p', '-an', '-movflags', '+faststart', arq)
}
const t = await iniciar('previa', { midia: pasta })
const ROTA = '/destaq-cut/exemplo?midia=/teste-midia/'

/** muda o projeto por fora, como se fosse outra janela, e espera a tela pegar */
const mudar = async (p, ops) => {
  await p.evaluate(async (ops) => {
    const { apiDestaq } = await import('/src/api/destaq.ts')
    const r = await apiDestaq.ops('exemplo', { uid: 'teste-' + Math.random(), rev_base: 0, por: 'mao', grupo: null, ops })
    if (r.recusadas.length) throw new Error(r.recusadas[0].motivo)
    window.dispatchEvent(new Event('focus'))
  }, ops)
  await p.waitForTimeout(500)
}
/** número do quadro na tela (segundo da origem x 30) e a cor da faixa de baixo */
const numero = async (p) => {
  const r = await p.locator('.dc-quadro').boundingBox()
  const png = (await p.screenshot({ clip: { x: r.x, y: r.y, width: r.width, height: r.height } })).toString('base64')
  return p.evaluate(async ([png, BITS, L]) => {
    const im = await createImageBitmap(await (await fetch('data:image/png;base64,' + png)).blob())
    const c = new OffscreenCanvas(im.width, im.height).getContext('2d'); c.drawImage(im, 0, 0)
    const k = im.width / L; let n = 0
    for (let b = 0; b < BITS; b++) if (c.getImageData((14 + b * 22) * k, 13 * k, 1, 1).data[1] > 125) n |= 1 << b
    const f = c.getImageData(6 * k, 460 * k, 1, 1).data
    return { n, fonte: f[0] > 90 && f[1] < 60 ? 'original' : f[1] > 70 && f[0] < 60 ? 'base' : '?' }
  }, [png, BITS, L])
}
const eu = (p) => p.evaluate(() => { const x = window.__previa; return { t: x.tempo, o: x.origem, m: x.montado, dur: x.duracao, tocando: x.tocando, emendas: [...x.emendas], imagem: x.imagem } })
const ir = async (p, s) => { await p.evaluate((s) => window.__previa.ir(s), s); await p.waitForTimeout(450) }
const comImagem = (p) => p.waitForFunction(() => window.__previa?.imagem, null, { timeout: 20000 })
const rotulo = (p) => p.locator('[data-barra-previa] .num span').first().textContent()
const fechar = (p) => p.context().close()

const cortes = async () => {      // cortes, sincronia e emendas
  const p = await t.editor({ rota: ROTA + '&base=video&cenario=destaq-limpo' })
  await comImagem(p)
  await mudar(p, [[2, 5], [6, 8.5], [9, 12], [13, 20]].map(([inicio, fim]) => ({ op: 'trecho.cortar', video: 'V1', inicio, fim })))
  await mudar(p, [{ op: 'trecho.cortar', video: 'V1', inicio: 21, fim: 82 }])
  for (const [s, o] of [[0.5, 0.5], [2.5, 5.5], [3.2, 8.7], [5, 21]]) {      // 5 s = o 1º quadro do V2
    if (o === 21) continue
    await ir(p, s)
    const n = await numero(p)
    t.conferir(`parado em ${s} s`, Math.abs(n.n - o * FPS) <= 1.01 && n.fonte === 'original', `quadro ${n.n} de ${o * FPS}; relógio ${await rotulo(p)}`)
  }
  await ir(p, 0)
  await p.getByRole('button', { name: /^Tocar/ }).click()
  let passou = 0, prints = 0, tarde = []
  const ficou = [[0, 2], [5, 6], [8.5, 9], [12, 13], [20, 21]]
  for (;;) {
    const a = await eu(p), n = await numero(p), b = await eu(p)
    if (b.t > 6 || !b.tocando) break
    const s = n.n / FPS
    if (a.t > 4.9) continue
    prints++
    passou = Math.max(passou, Math.min(...ficou.map(([i, f]) => (s < i - 0.001 ? i - s : s >= f ? s - f + 1 / FPS : 0))) * FPS)
    if (Math.abs(a.o - b.o) < 0.5) tarde.push(Math.max(0, Math.max(a.o - s, s - b.o) * FPS))
  }
  const e = await eu(p)
  t.conferir('passou por todas as emendas', e.emendas.length >= 5, `esperas em ms: ${JSON.stringify(e.emendas)}`)
  t.conferir('nada cortado aparece', passou <= 2.01, `${passou.toFixed(1)} quadro(s) além do corte em ${prints} prints`)
  tarde.sort((a, b) => a - b)
  t.conferir('relógio junto da imagem', tarde[tarde.length >> 1] <= 2, `mediana ${tarde[tarde.length >> 1]?.toFixed(1)}, pior ${tarde.at(-1)?.toFixed(1)} quadro(s)`)
  t.conferir('trocou para o segundo vídeo', e.o < 3, `origem ${e.o.toFixed(2)} s`)
  await fechar(p)
}

/** grava tudo o que sai da prévia */
const gravar = (p) => p.evaluate(async () => {
  const { ctx, mestre } = (await import('/src/lib/playerBase.ts')).saidaDeSom()
  const modulo = 'registerProcessor("grava", class extends AudioWorkletProcessor { process([e]) { this.port.postMessage([currentTime, e[0] ? e[0].slice() : null]); return true } })'
  await ctx.audioWorklet.addModule(URL.createObjectURL(new Blob([modulo], { type: 'text/javascript' })))
  const g = new AudioWorkletNode(ctx, 'grava'), partes = []
  window.__som = { partes, taxa: ctx.sampleRate, marcas: [], junto: [] }
  g.port.onmessage = (e) => partes.push(e.data)
  mestre.connect(g); g.connect(ctx.destination)
  window.__tick = setInterval(() => {
    const v = window.__previa.videoAtivo, c = window.__previa.canais.find((x) => x.v === v), a = c?.som
    if (a && !a.paused && !v.paused && !a.seeking && !v.seeking) window.__som.junto.push([window.__previa.tempo, (a.currentTime - v.currentTime) * 1000])
    if (!v.paused) window.__som.marcas.push([ctx.currentTime, window.__previa.tempo])
  }, 40)
})
const analisar = (p) => p.evaluate(() => {
  clearInterval(window.__tick)
  const { partes, taxa, junto, marcas } = window.__som, x = new Float32Array(partes.length * 128)
  partes.forEach(([, q], i) => { if (q) x.set(q, i * 128) })
  const noVideo = (s) => { const c = partes[0][0] + s, m = marcas.reduce((a, b) => (Math.abs(b[0] - c) < Math.abs(a[0] - c) ? b : a)); return m[1] + c - m[0] }
  // nível a cada 5 ms, do primeiro som ao último
  const n = Math.round(taxa * 0.005), nivel = []
  for (let k = 0; k + n < x.length; k += n) { let s = 0; for (let j = k; j < k + n; j++) s += x[j] * x[j]; nivel.push(Math.sqrt(s / n)) }
  const alto = [...nivel].sort((a, b) => b - a)[nivel.length >> 2] || 0, a = nivel.findIndex((v) => v > alto * 0.5)
  let buraco = 0, maior = 0, onde = 0, buracos = 0
  for (let k = a; k < nivel.length; k++) { if (nivel[k] < alto * 0.3) { buraco++; if (buraco > maior) { maior = buraco; onde = k - maior } } else { if (buraco) buracos++; buraco = 0 } }
  // degrau: diferença entre amostras vizinhas acima do que o 440 Hz faz
  let pico = 0; for (const v of x) pico = Math.max(pico, Math.abs(v))
  const limite = pico * 2 * Math.sin(Math.PI * 440 / taxa) * 1.25
  const onde_estalo = []; let estalos = 0; for (let k = 1; k < x.length; k++) if (Math.abs(x[k] - x[k - 1]) > limite) { estalos++; onde_estalo.push(noVideo(k / taxa).toFixed(3) + ':' + (Math.abs(x[k] - x[k - 1]) / limite).toFixed(1)) }
  const d = junto.map((q) => Math.abs(q[1])).sort((p, q) => p - q)
  return { segundos: (nivel.length - a) * 0.005, maior: maior * 5, onde: noVideo(onde * 0.005), buracos, estalos, onde_estalo: onde_estalo.slice(0, 12), mediana: d[d.length >> 1], p95: d[Math.floor(d.length * 0.95)], n: d.length, alto }
})

const som = async () => {      // base sem som + voz à parte: emendas sem buraco nem estalo, e o som junto da imagem
  const p = await t.editor({ rota: ROTA + '&base=inteira&cenario=destaq-limpo' })
  await comImagem(p)
  // cortes de períodos inteiros do 440 Hz (0,025 s = 11 voltas): a onda continua exata, qualquer degrau é da emenda
  await mudar(p, [[2, 5], [6, 8.5], [9, 12]].map(([inicio, fim]) => ({ op: 'trecho.cortar', video: 'V1', inicio, fim })))
  await mudar(p, [{ op: 'volume.definir', video: 'V1', inicio: 13, fim: 14, ganho_db: -60 }])
  await gravar(p)
  await p.getByRole('button', { name: /^Tocar/ }).click()
  await p.waitForFunction(() => window.__previa.tempo > 5.45, null, { timeout: 15000 })
  await p.keyboard.press('k')
  const r = await analisar(p)
  const e = await eu(p)
  t.conferir('som: tocou a voz da base', r.alto > 0.02, `esperas nas emendas: ${JSON.stringify(e.emendas)} ms`)
  // o "sem som" pedido de 13 a 14 s ocupa 1 s; os outros buracos seriam das emendas
  t.conferir('som: só fica mudo onde foi pedido', r.maior >= 850 && r.maior <= 1150, `${r.maior} ms sem som a partir de ${r.onde.toFixed(2)} s do vídeo`)
  t.conferir('som: sem estalo nas emendas', r.estalos === 0, r.estalos ? r.onde_estalo.join(' ') : `3 emendas em ${r.segundos.toFixed(1)} s`)
  t.conferir('som: junto da imagem', r.mediana <= 60, `mediana ${r.mediana?.toFixed(0)} ms, 95% até ${r.p95?.toFixed(0)} ms (${r.n} leituras)`)
  await fechar(p)
}

/** o app responde com estas partes prontas da base de V1 (trocar `window.__partes` = o preparo andou) */
const porPartes = async (p, quais, estado = 'fazendo') => {
  await p.evaluate(async ([quais, estado, PARTE]) => {
    const { apiDestaq } = await import('/src/api/destaq.ts')
    window.__partes = { estado, partes: quais.map((x) => { const k = parseInt(x); return { de: k * PARTE, ate: (k + 1) * PARTE, url: `/teste-midia/V1-parte-${x}.mp4` } }) }
    if (!window.__estado) {
      const certo = window.__estado = apiDestaq.estado
      apiDestaq.estado = async (...a) => { const r = await certo(...a); r.preparo.V1 = { ...r.preparo.V1, base: { url: null, ...window.__partes }, som: { url: '/teste-midia/V1.m4a' } }; return r }
    }
    window.dispatchEvent(new Event('focus'))
  }, [quais, estado, PARTE])
  await p.waitForTimeout(450)
}
/** a cada desenho da tela: hora, número do quadro que está no <video> da frente, cor da faixa, relógio e se o som anda */
const filmar = (p) => p.evaluate(([BITS, L]) => {
  const c = new OffscreenCanvas(L, 2).getContext('2d', { willReadFrequently: true }), r = window.__filme = []
  const f = () => {
    const x = window.__previa, v = x.videoAtivo, a = x.canais.find((q) => q.v === v).som
    if (v.videoWidth) {
      c.drawImage(v, 0, 13, L, 1, 0, 0, L, 1); c.drawImage(v, 0, 460, L, 1, 0, 1, L, 1)
      const d = c.getImageData(0, 0, L, 2).data; let n = 0
      for (let b = 0; b < BITS; b++) if (d[(14 + b * 22) * 4 + 1] > 125) n |= 1 << b
      const q = (L + 6) * 4
      r.push({ h: performance.now(), n, cor: d[q] > 90 ? 'original' : d[q + 1] > 70 ? 'base' : d[q + 2] > 70 ? 'novo' : '?', t: x.tempo, s: a && !a.paused ? (a.currentTime - n / 30) * 1000 : null, tocando: x.tocando })
    }
    window.__filmando = requestAnimationFrame(f)
  }
  f()
}, [BITS, L])
/** o que se viu perto da emenda no segundo `s` da origem: quanto cada quadro ficou na tela, quantos faltaram, se voltou */
const naEmenda = (filme, s) => {
  const alvo = s * FPS, vistos = []
  for (const q of filme) { const u = vistos.at(-1); if (u?.n === q.n) u.fim = q.h; else { if (u) u.fim = q.h; vistos.push({ n: q.n, ini: q.h, fim: q.h }) } }
  const perto = vistos.filter((q) => Math.abs(q.n - alvo) <= 6)
  let pulou = 0, voltou = 0
  for (let k = 1; k < perto.length; k++) { pulou = Math.max(pulou, perto[k].n - perto[k - 1].n - 1); if (perto[k].n <= perto[k - 1].n) voltou++ }
  return { parou: Math.round(Math.max(...perto.map((q) => q.fim - q.ini))), pulou, voltou, vistos: perto.length }
}

const partes = async () => {      // a base só em partes: a emenda entre elas não se vê nem se ouve
  const p = await t.editor({ rota: ROTA + '&cenario=destaq-limpo' })
  await porPartes(p, ['0', '1', '2', '3', '4'], 'fazendo')
  await comImagem(p); await ir(p, 2.5); await gravar(p); await filmar(p)
  await p.getByRole('button', { name: /^Tocar/ }).click()
  await p.waitForFunction(() => window.__previa.tempo > 17.6, null, { timeout: 25000 }); await p.keyboard.press('k')
  const r = await analisar(p), filme = (await p.evaluate(() => { cancelAnimationFrame(window.__filmando); return window.__filme })).filter((x) => x.tocando), e = await eu(p)
  const es = [4, 8, 12, 16].map((s) => naEmenda(filme, s)), meio = [6, 10, 14].map((s) => naEmenda(filme, s)), junto = filme.filter((x) => x.s !== null).map((x) => Math.abs(x.s)).sort((a, b) => a - b)
  t.conferir('partes: quatro emendas, nenhuma esperou o arquivo', e.emendas.length === 4 && e.emendas.every((x) => x === 0), JSON.stringify(e.emendas))
  t.conferir('partes: a imagem não para, não volta e não pula', es.every((x) => x.parou <= 85 && !x.voltou && x.pulou <= 1 && x.vistos >= 11), `nas emendas ${JSON.stringify(es)}; no meio das partes ${JSON.stringify(meio)}`)
  t.conferir('partes: tudo veio da base', filme.every((x) => x.cor === 'base'))
  t.conferir('partes: som sem buraco nem estalo', r.maior === 0 && r.estalos === 0 && r.alto > 0.02, `${r.maior} ms sem som, ${r.estalos} estalo(s) em ${r.segundos.toFixed(1)} s ${r.onde_estalo.join(' ')}`)
  t.conferir('partes: som junto da imagem', junto[Math.floor(junto.length * 0.95)] <= 110, `mediana ${junto[junto.length >> 1]?.toFixed(0)} ms, 95% até ${junto[Math.floor(junto.length * 0.95)]?.toFixed(0)} ms`)
  await fechar(p)
}

const partesChegando = async () => {      // chegam com o vídeo tocando; uma refeita só entra quando não está tocando
  const p = await t.editor({ rota: ROTA + '&cenario=destaq-limpo' })
  await porPartes(p, ['0']); await comImagem(p); await ir(p, 2); await gravar(p); await filmar(p)
  await p.getByRole('button', { name: /^Tocar/ }).click()
  await p.waitForFunction(() => window.__previa.tempo > 3); await porPartes(p, ['0', '1'])
  await p.waitForFunction(() => window.__previa.tempo > 5); const antes = await p.evaluate(() => window.__previa.emendas.length); await porPartes(p, ['0', '1-novo', '2'])
  await p.waitForFunction(() => window.__previa.tempo > 7); const durante = await p.evaluate(() => [window.__previa.emendas.length, window.__previa.atual.url])
  await p.waitForFunction(() => window.__previa.tempo > 13, null, { timeout: 15000 }); await p.keyboard.press('k')
  const r = await analisar(p), filme = (await p.evaluate(() => { cancelAnimationFrame(window.__filmando); return window.__filme })).filter((x) => x.tocando)
  const cor = (a, b) => [...new Set(filme.filter((x) => x.n >= a * FPS && x.n < b * FPS).map((x) => x.cor))].join('+'), es = [4, 8, 12].map((s) => naEmenda(filme, s))
  t.conferir('parte que chega tocando entra na emenda; o que falta usa o original', cor(2, 4) === 'base' && cor(4, 8) === 'base' && cor(8, 12) === 'base' && cor(12, 13) === 'original', [cor(2, 4), cor(4, 8), cor(8, 12), cor(12, 13)].join(' '))
  t.conferir('parte refeita não entra enquanto a antiga toca', durante[0] === antes && /parte-1\.mp4/.test(durante[1]), durante.join(' '))
  t.conferir('partes chegando: a imagem não para nem volta', es.every((x) => x.parou <= 85 && !x.voltou && x.pulou <= 1), JSON.stringify(es))
  t.conferir('partes chegando: som sem buraco', r.maior <= 10, `${r.maior} ms sem som em ${r.onde.toFixed(2)} s, ${r.estalos} degrau(s) ${r.onde_estalo.join(' ')}`)
  await ir(p, 5); t.conferir('voltou à parte refeita: já é a nova', await p.evaluate(() => /parte-1-novo/.test(window.__previa.atual.url) && /parte-1-novo/.test(window.__previa.videoAtivo.src) && window.__previa.imagem))
  // tocando a parte antiga e a pessoa para: a nova entra na mesma imagem
  await p.keyboard.press('k'); await p.waitForTimeout(500); await porPartes(p, ['0', '1', '2']); const tocava = await p.evaluate(() => window.__previa.atual.url); await p.keyboard.press('k'); await p.waitForTimeout(500)
  const x = await eu(p), n = await numero(p)
  t.conferir('parou: a parte refeita entra no mesmo ponto', /novo/.test(tocava) && n.fonte === 'base' && Math.abs(n.n / FPS - x.o) < 0.07, `quadro ${n.n}, relógio ${(x.o * FPS).toFixed(1)}`)
  await fechar(p)
}

const volumes = async () => {      // o volume de cada som é o que o app manda: memes, música e a narração por cima da voz
  const p = await t.editor({ rota: ROTA + '&base=inteira&cenario=destaq-limpo' })
  await comImagem(p)
  const r = await p.evaluate(async () => {
    const { apiDestaq } = await import('/src/api/destaq.ts'), { saidaDeSom } = await import('/src/lib/playerBase.ts'), certo = apiDestaq.estado, x = saidaDeSom(), criar = x.ctx.createBufferSource.bind(x.ctx)
    window.__nos = []      // cada som que sai: ganho, velocidade, quando, de onde e por quanto tempo
    x.ctx.createBufferSource = () => { const no = criar(), ligar = no.connect.bind(no), start = no.start.bind(no); let g
      no.connect = (d) => { g = d; const por = d.gain.setValueAtTime.bind(d.gain); d.gain.setValueAtTime = (v, q) => { if (v > 0 || !('v' in g)) g.v = v; return por(v, q) }; return ligar(d) }
      no.start = (q, de, dur) => { window.__nos.push({ ganho: g.v, vel: no.playbackRate.value, t: window.__previa.tempo + q - x.ctx.currentTime, de, dur, canais: no.buffer.numberOfChannels }); return start(q, de, dur) }
      return no }
    const som = (id, inicio, m) => ({ id, faixa: 'midia', tipo: 'midia', midia: 'som', origem: 'meme', ref: 'risada1', nome: 'Risada', video: 'V1', inicio, fim: inicio + 0.6, comeco: 0, ligado: true, por: 'mao', estado: 'pronto', ...m })
    apiDestaq.estado = async (id) => { const e = await certo(id, 0); e.tempo = null; e.rev = e.projeto.rev = 900; e.projeto.itens = [
      som('a', 0.5, { ganho_db: -4, volume_db: -3 }), som('b', 1.5, { ganho_db: null, volume_db: 0 }), som('c', 2.5, { volume_db: 2 }), som('d', 3.5, { ganho_db: 12, volume_db: -60 }),
      { id: 'v', faixa: 'efeito', tipo: 'velocidade', video: 'V1', inicio: 5, fim: 9, velocidade: 2, ligado: true, por: 'mao' },
      som('n', 0, { papel: 'narracao', linha: 6, dur: 1.2, comeco: 0.2, ganho_db: -2, volume_db: 0, abaixar_original_db: -14 }) ]; return e }
    window.dispatchEvent(new Event('focus'))
    await new Promise((ok) => setTimeout(ok, 600)); window.__previa.ir(0); window.__previa.tocar(); const voz = []
    await new Promise((ok) => { const f = () => { const q = window.__previa, c = q.canais.find((y) => y.v === q.videoAtivo); voz.push([q.tempo, c.nivel]); if (q.tempo < 7.6) setTimeout(f, 20); else ok() }; f() })
    window.__previa.pausar(); apiDestaq.estado = certo
    return { nos: window.__nos, voz }
  })
  const db = (g) => Math.round(200 * Math.log10(g)) / 10, [a, b, c] = r.nos, n = r.nos.at(-1), perto = (x, y, f = 0.12) => Math.abs(x - y) <= f
  t.conferir('volume: ganho do arquivo + o da pessoa, sem mexer no som de um canal', r.nos.length === 5 && a.canais === 1 && db(a.ganho) === -7 && db(b.ganho) === -6 && db(c.ganho) === -1 && r.nos[3].ganho === 0, r.nos.map((x) => (x.ganho ? db(x.ganho) : 'mudo')).join(' '))
  // linha 6 no montado = 5,5 s no final (de 5 em diante a cena vai a 2x), e a gravação não acelera junto
  t.conferir('narração: velocidade normal por cima da cena acelerada', n.vel === 1 && perto(n.t, 5.5, 0.05) && perto(n.de, 0.2) && perto(n.dur, 1.2), JSON.stringify(n))
  const nivel = (x, y) => [...new Set(r.voz.filter((q) => q[0] > x && q[0] < y).map((q) => q[1].toFixed(2)))].join('/')
  t.conferir('narração: a voz do vídeo baixa só enquanto ela toca', nivel(4, 5.4) === '1.00' && nivel(5.6, 6.6) === '0.20' && nivel(6.8, 7.5) === '1.00', [nivel(4, 5.4), nivel(5.6, 6.6), nivel(6.8, 7.5)].join(' '))
  const m = await p.evaluate(async () => { const { ganhosDaMusica: g } = await import('/src/pages/destaq/previa/mistura.ts'); return [g({ volume: 'alto', ajuste: 0, ganho_previa: -10 }), g({ volume: 'medio', ajuste: 0 })] })
  t.conferir('música: o número do app vale nas pausas, 8 dB a menos com fala', JSON.stringify(m.map((x) => [db(x.ganho), db(x.ganhoFala)])) === '[[-10,-18],[-10,-18]]', JSON.stringify(m))
  await fechar(p)
}

const sozinho = async () => {      // o app muda o projeto sozinho: o meme que baixava entra sem recarregar; replay repete
  const p = await t.editor({ rota: ROTA + '&base=inteira&cenario=destaq-limpo' })
  await comImagem(p); await ir(p, 2)
  await mudar(p, [{ op: 'midia.inserir', video: 'V1', inicio: 1, fim: 4, origem: 'meme', ref: 'risada3', midia: 'imagem', nome: 'Rindo alto', estado: 'esperando' }])
  t.conferir('meme que falta: aparece "Baixando"', await p.locator('.dc-midia').getByText('Baixando').isVisible())
  await p.evaluate(() => { window.__marca = 1 }); await p.locator('.dc-midia img').waitFor({ timeout: 8000 })
  t.conferir('baixou: entra na prévia sem recarregar', await p.evaluate(() => window.__marca === 1) && !(await p.locator('.dc-midia').getByText('Baixando').count()))
  await mudar(p, [{ op: 'efeito.inserir', tipo: 'replay', video: 'V1', inicio: 6, fim: 7, velocidade: 1, vezes: 3 }])
  await ir(p, 5.5); await filmar(p); await p.keyboard.press('k'); await p.waitForFunction(() => window.__previa.tempo > 10.6, null, { timeout: 15000 }); await p.keyboard.press('k')
  const f = await p.evaluate(() => { cancelAnimationFrame(window.__filmando); return window.__filme.filter((x) => x.tocando).map((x) => x.n) })
  let voltas = 0; for (let k = 1; k < f.length; k++) if (f[k] < f[k - 1] - 15) voltas++
  t.conferir('replay de 3 vezes repete 3 vezes e segue', voltas === 3 && Math.max(...f) > 7.4 * FPS, `${voltas} voltas, até o quadro ${Math.max(...f)}`)
  await fechar(p)
  // vídeo comprido: as miniaturas vêm em várias fileiras (40 por fileira, uma a cada 2 s)
  const q = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-longo' }); await q.waitForFunction(() => window.__previa?.atual); await ir(q, 150)
  const m = await q.evaluate(() => { const x = window.__previa, d = document.querySelector('.dc-tira > div').style, r = d.backgroundPosition.split(' ').map(parseFloat); return { i: Math.floor(x.origem / 2), v: x.atual.origem, tam: d.backgroundSize, i2: Math.round(r[0] * 0.39) + 40 * Math.round((r[1] / 100) * 3) } })
  t.conferir('miniatura certa na tira de várias fileiras', m.tam === '4000% 400%' && m.i === m.i2 && m.i > 40, JSON.stringify(m)); await fechar(q)
}

const picotado = async () => {      // PC fraco: o próximo pedaço demora e a página pesa enquanto toca. Espera por ele e segue; não trava na emenda
  const p = await t.editor({ rota: ROTA + '&base=video&cenario=destaq-limpo' })
  await comImagem(p)
  await p.evaluate(() => {
    const x = window.__previa, { url, origem, som } = x.pedacos[0], certo = x.chegou.bind(x)
    x.definir(Array.from({ length: 12 }, (_, k) => ({ url, origem, som, inicio: 0.1 + k * 0.6, fim: 0.4 + k * 0.6 })), true)
    x.chegou = (i) => { if (i !== x.a && x.tocando) setTimeout(() => certo(i), 260); else certo(i) }
    // pesa só tocando: parada na emenda, a página volta a andar depressa (era aí que travava)
    const pesar = () => { const t0 = performance.now(); while (x.tocando && !x.segurando && performance.now() - t0 < 38); window.__pesa = requestAnimationFrame(pesar) }
    pesar(); x.ir(0); x.tocar()
  })
  await p.waitForFunction(() => !window.__previa.tocando, null, { timeout: 25000 }).catch(() => undefined)
  const e = await eu(p)
  t.conferir('PC fraco: 12 pedaços de 0,3 s chegam ao fim', !e.tocando && Math.abs(e.t - 3.6) < 0.05, `${e.t.toFixed(2)} de 3.60 s; esperas ${JSON.stringify(e.emendas)} ms`)
  // pular para o último pedaço com o vídeo de trás ainda a caminho do que vinha depois: tem de parar no fim, sem mostrar o cortado
  await p.evaluate(() => {
    cancelAnimationFrame(window.__pesa)
    const x = window.__previa, { url, origem } = x.pedacos[0], som = '/teste-midia/V1.m4a'
    delete x.chegou; x.pausar()
    x.definir([[0, 1], [5, 6], [10, 11]].map(([inicio, fim]) => ({ url, origem, som, inicio, fim })), true)
    x.ir(0); x.tocar(); x.ir(1.2); x.ir(2.1)
  })
  await p.waitForFunction(() => !window.__previa.tocando, null, { timeout: 6000 }).catch(() => undefined)
  const f = await eu(p)
  t.conferir('pulou para o último pedaço: para no fim', !f.tocando && Math.abs(f.t - 3) < 0.05, `${f.tocando ? 'seguiu tocando' : 'parou'} em ${f.t.toFixed(2)} de 3.00 s, no segundo ${f.o.toFixed(1)} da gravação (11.0)`)
  await fechar(p)
}

const velocidade = async () => {      // 8x sem som, congelar que põe tempo a mais
  const p = await t.editor({ rota: ROTA + '&base=inteira&cenario=destaq-limpo' })
  await comImagem(p)
  await mudar(p, [{ op: 'efeito.inserir', tipo: 'velocidade', video: 'V1', inicio: 1, fim: 13, velocidade: 12 }, { op: 'efeito.inserir', tipo: 'congelar', video: 'V1', inicio: 14, fim: 15, acrescenta: true }])
  await ir(p, 0)
  await p.locator('.dc-quadro').click({ position: { x: 20, y: 200 } })
  const v = await p.evaluate(() => new Promise((ok) => {
    const r = [], x = window.__previa, t0 = performance.now()
    const f = () => { const a = x.canais.find((c) => c.v === x.videoAtivo); r.push([performance.now() - t0, x.tempo, x.origem, a.v.playbackRate, a.som ? !a.som.paused && a.nivel > 0 : false, x.atual.parado]); if (x.tempo < 4.2 && r.length < 900) requestAnimationFrame(f); else ok(r) }
    f()
  }))
  const rapido = v.filter((x) => x[2] > 2 && x[2] < 12), parado = v.filter((x) => x[5] > 0), ult = v.at(-1)
  t.conferir('12x: chega lá e fica sem som', rapido.length > 5 && rapido.every((x) => x[3] === 12 && !x[4]), `${rapido.length} leituras`)
  t.conferir('congelar: segura a imagem por 1 s', parado.length > 5 && Math.abs((parado.at(-1)[0] - parado[0][0]) / 1000 - 1) < 0.15 && parado.every((x) => Math.abs(x[2] - 14) < 0.01), `${((parado.at(-1)?.[0] - parado[0]?.[0]) / 1000).toFixed(2)} s`)
  t.conferir('o relógio anda no tempo certo', Math.abs(ult[0] / 1000 - (ult[1] - v[0][1])) < 0.45, `${(ult[0] / 1000).toFixed(2)} s de relógio para ${(ult[1] - v[0][1]).toFixed(2)} s de vídeo; emendas ${JSON.stringify((await eu(p)).emendas)}`)
  await fechar(p)
}

const troca = async () => {      // preparando: original com aviso, e a base entra com o player andando
  const p = await t.editor({ rota: ROTA + '&base=inteira&cenario=destaq-preparando' })
  await comImagem(p)
  t.conferir('original com o aviso da placa', (await numero(p)).fonte === 'original' && await p.getByText('Prévia provisória: a placa, o palavrão e o telefone falado ainda aparecem aqui. No vídeo pronto saem protegidos.').isVisible())
  await t.foto(p, 'previa-original')
  await p.waitForFunction(() => document.querySelector('[data-recado]') && window.__previa.imagem)
  await p.keyboard.press(' ')
  const r = await p.evaluate(() => new Promise((ok) => {
    const x = window.__previa, t0 = performance.now(); let antes = x.tempo, quando = t0, pior = 0, volta = 0, url = x.atual.url, trocou = 0
    const f = () => {
      const a = performance.now()
      if (x.tempo !== antes) { pior = Math.max(pior, a - quando); volta = Math.max(volta, antes - x.tempo); antes = x.tempo; quando = a }
      if (!trocou && x.atual.url !== url) trocou = a
      if ((trocou && a - trocou > 1200) || a - t0 > 26000) ok({ trocou: !!trocou, pior, volta, url: x.atual.url }); else requestAnimationFrame(f)
    }
    f()
  }))
  await p.waitForTimeout(100)
  t.conferir('a base entra sem parar o vídeo', r.trocou && r.pior < 250 && r.volta < 0.06 && /base/.test(r.url), `maior parada ${r.pior.toFixed(0)} ms; voltou ${(r.volta * 1000).toFixed(0)} ms`)
  t.conferir('o aviso da placa some', !(await p.getByText('ainda aparecem aqui').count()) && (await numero(p)).fonte === 'base')
  await fechar(p)
}

const arrastar = async () => {      // clicar escolhe, arrastar move, a alça aumenta, a zona do TikTok avisa
  const p = await t.editor({ rota: '/destaq-cut/exemplo' })
  await p.waitForSelector('.dc-palco canvas', { state: 'attached', timeout: 20000 })
  const texto = await p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.itens.find((i) => i.tipo === 'texto'))
  await ir(p, texto.inicio + 1)
  const alvo = p.locator(`[data-alvo="${texto.id}"]`)
  await alvo.waitFor()
  const q = await p.locator('.dc-quadro').boundingBox(), c = await alvo.boundingBox()
  await p.mouse.click(c.x + c.width / 2, c.y + c.height / 2)
  t.conferir('clicar no texto escolhe (e não toca)', await alvo.getAttribute('data-escolhido') !== null && !(await eu(p)).tocando)
  await t.foto(p, 'previa-escolhido')
  await p.mouse.move(c.x + c.width / 2, c.y + c.height / 2); await p.mouse.down()
  await p.mouse.move(q.x + q.width * 0.52, q.y + q.height * 0.4, { steps: 6 }); await p.mouse.move(q.x + q.width * 0.502, q.y + q.height * 0.8, { steps: 6 })
  await p.waitForTimeout(250)
  t.conferir('guia do centro aparece', await p.locator('.dc-guia[data-eixo="x"][data-ligada]').count() === 1)
  await t.foto(p, 'previa-arrastando')
  await p.mouse.up()
  await p.waitForTimeout(700)
  const ler = () => p.evaluate(async (id) => { const r = (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto; return { i: r.itens.find((x) => x.id === id), n: r.pedidos.length } }, texto.id)
  const d = await ler()
  t.conferir('soltar guarda o lugar (uma mudança)', d.i.pos?.modo === 'livre' && d.i.pos.x_pct === 50 && Math.abs(d.i.pos.y_pct - 80) < 1.5, JSON.stringify(d.i.pos))
  t.conferir('avisa que cai nos botões do TikTok', await p.locator('[data-recado="zona"]').isVisible(), await p.locator('[data-recado="zona"]').textContent().catch(() => ''))
  await p.getByRole('button', { name: 'Ver onde' }).click()
  t.conferir('o botão liga as áreas', await p.getByRole('img', { name: /TikTok/ }).isVisible())
  await t.foto(p, 'previa-zonas')
  const h = await alvo.locator('.dc-alca').boundingBox()
  await p.mouse.move(h.x + 8, h.y + 8); await p.mouse.down(); await p.mouse.move(h.x - 22, h.y + 2, { steps: 5 }); await p.mouse.up()
  await p.waitForTimeout(500)
  const g = await ler()
  t.conferir('a alça muda o tamanho', g.i.tamanho < 95 && g.i.pos.y_pct === d.i.pos.y_pct && g.n === d.n + 1, `${g.i.tamanho}%`)
  await alvo.focus(); await p.keyboard.press('ArrowUp'); await p.keyboard.press('ArrowUp'); await p.waitForTimeout(500)
  t.conferir('as setas também movem', Math.abs((await ler()).i.pos.y_pct - (d.i.pos.y_pct - 2)) < 0.11)
  // meme: arrastar com o dedo do mouse
  await mudar(p, [{ op: 'midia.inserir', video: 'V1', inicio: texto.inicio, fim: texto.inicio + 3, origem: 'meme', ref: 'risada3', midia: 'imagem', nome: 'Rindo alto' }])
  const meme = p.locator('.dc-alvo[aria-label^="Meme"]'); await meme.waitFor(); await p.waitForTimeout(600)
  const b = await meme.boundingBox()
  await p.mouse.move(b.x + b.width / 2, b.y + b.height / 2); await p.mouse.down(); await p.mouse.move(b.x + b.width / 2 - 60, b.y + b.height / 2 + 5, { steps: 5 }); await p.mouse.up(); await p.waitForTimeout(500)
  await t.foto(p, 'previa-meme')
  const m = await p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.itens.find((i) => i.nome === 'Rindo alto'))
  t.conferir('arrastar o meme guarda o lugar', m.pos.modo === 'livre' && m.pos.x_pct < 50 && m.pos.larg_pct === 40, JSON.stringify(m.pos))
  await fechar(p)
}

const cancelar = async () => {      // Esc no meio do arrasto volta tudo ao lugar, no texto e no meme
  const p = await t.editor({ rota: '/destaq-cut/exemplo' })
  await p.waitForSelector('.dc-palco canvas', { state: 'attached', timeout: 20000 })
  const ler = () => p.evaluate(async () => { const r = (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto; return { i: r.itens, n: r.pedidos.length } })
  const texto = (await ler()).i.find((i) => i.tipo === 'texto')
  await mudar(p, [{ op: 'midia.inserir', video: 'V1', inicio: texto.inicio, fim: texto.inicio + 3, origem: 'meme', ref: 'risada3', midia: 'imagem', nome: 'Rindo alto' }])
  await ir(p, texto.inicio + 1)
  const antes = await ler()
  for (const [nome, alvo] of [['texto', p.locator(`[data-alvo="${texto.id}"]`)], ['meme', p.locator('.dc-alvo[aria-label^="Meme"]')]]) {
    await alvo.waitFor(); await p.waitForTimeout(300)
    const c = await alvo.boundingBox(), x = c.x + c.width / 2, y = c.y + c.height / 2
    await p.mouse.move(x, y); await p.mouse.down(); await p.mouse.move(x + 10, y + 70, { steps: 6 }); await p.keyboard.press('Escape'); await p.mouse.move(x + 10, y + 90, { steps: 2 }); await p.mouse.up(); await p.waitForTimeout(500)
    const d = await alvo.boundingBox(), r = await ler()
    t.conferir(`Esc cancela o arrasto do ${nome}`, Math.abs(d.y - c.y) < 1.5 && Math.abs(d.x - c.x) < 1.5 && r.n === antes.n && JSON.stringify(r.i) === JSON.stringify(antes.i), `${Math.round(d.y - c.y)} px, ${r.n - antes.n} pedido(s)`)
  }
  await fechar(p)
}

const ateOFim = async () => {      // End com o vídeo tocando vai para o fim e para, com três arquivos
  const p = await t.editor({ rota: ROTA + '&base=inteira&cenario=destaq-limpo' })
  await comImagem(p)
  await mudar(p, [{ op: 'trecho.cortar', video: 'V1', inicio: 5, fim: 82 }, { op: 'trecho.cortar', video: 'V2', inicio: 5, fim: 64 }, { op: 'trecho.cortar', video: 'V3', inicio: 4, fim: 38 }])
  await ir(p, 0); await p.keyboard.press('k'); await p.waitForTimeout(700)
  const antes = await eu(p); await p.keyboard.press('End'); await p.waitForTimeout(900)
  const e = await eu(p), n = await numero(p)
  t.conferir('End tocando: vai para o fim e para', antes.tocando && !e.tocando && e.t > e.dur - 0.06 && n.n >= 4 * FPS - 3, `${e.t.toFixed(2)} de ${e.dur.toFixed(2)} s, quadro ${n.n}`)
  await p.keyboard.press('k'); await p.waitForTimeout(500); t.conferir('tocar no fim recomeça', (await eu(p)).tocando && (await eu(p)).t < 2)
  // e o salto para o meio de outro arquivo continua tocando de lá
  await p.evaluate(() => window.__previa.ir(7)); await p.waitForTimeout(800); const m = await eu(p); t.conferir('saltar para outro arquivo tocando continua dali', m.tocando && m.t > 7.1 && m.t < 8.5, m.t.toFixed(2))
  await fechar(p)
}

const apontar = async () => {      // "Não é placa": diz para ir até o borrão; onde a prévia não mostra borrão, não aceita o clique
  const avisar = (p) => p.evaluate(() => window.dispatchEvent(new Event('destaq:apontar-placa')))
  const p = await t.editor({ rota: '/destaq-cut/exemplo' }); await avisar(p)
  await p.getByText('ainda não mostra borrão').waitFor({ timeout: 5000 }); await p.locator('.dc-quadro').click({ position: { x: 60, y: 200 } }); await p.waitForTimeout(300)
  t.conferir('sem borrão na prévia: não pergunta nada', !(await p.getByText('Isso não é placa?').count())); await t.foto(p, 'previa-apontar-sem'); await fechar(p)
  const q = await t.editor({ rota: ROTA + '&base=inteira', largura: 390, altura: 844, dedo: true }); await comImagem(q); await avisar(q)
  await q.getByText('Vá até o momento em que o borrão aparece').waitFor({ timeout: 5000 }); await t.foto(q, 'previa-apontar'); await q.locator('.dc-quadro').click({ position: { x: 60, y: 150 } })
  t.conferir('com a prévia pronta: pergunta antes de tirar', await q.getByText('Isso não é placa?').isVisible()); await fechar(q)
  const r = await t.editor({ largura: 390, altura: 844, dedo: true, rota: ROTA + '&base=inteira&cenario=destaq-preparando' })
  const b = r.locator('[data-recado="fonte"] button'); await b.waitFor(); await b.tap(); t.conferir('celular: a etiqueta curta abre a explicação', await r.getByText(/No vídeo pronto saem protegidos/).isVisible() && (await b.boundingBox()).height >= 44); await t.foto(r, 'previa-etiqueta'); await fechar(r)
}

const dedo = async () => {      // o mesmo com o dedo, no celular
  const p = await t.editor({ largura: 390, altura: 844, dedo: true })
  await p.waitForSelector('.dc-palco canvas', { state: 'attached', timeout: 20000 })
  const ler = () => p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.itens.find((i) => i.tipo === 'texto'))
  const i = await ler()
  await ir(p, i.inicio + 1)
  const c = await p.locator('.dc-alvo').first().boundingBox(), x = c.x + c.width / 2, y = c.y + c.height / 2
  t.conferir('alvo de 44 px no dedo', c.height >= 44 && c.width >= 44, `${Math.round(c.width)}x${Math.round(c.height)}`)
  const cdp = await p.context().newCDPSession(p), toque = (type, x, y) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x, y }] })
  await toque('touchStart', x, y); for (let k = 1; k <= 8; k++) await toque('touchMove', x + 3 * k, y + 14 * k); await toque('touchEnd'); await p.waitForTimeout(700)
  const d = await ler()
  t.conferir('arrastar com o dedo', d.pos.modo === 'livre' && d.pos.y_pct > 45, JSON.stringify(d.pos))
  await t.foto(p, 'previa-dedo')
  t.conferir('o celular mostra quanto o vídeo tem', /\/ 2:52$/.test(await p.locator('[data-barra-previa] .num').first().textContent()), await p.locator('[data-barra-previa] .num').first().textContent())
  // texto embaixo, à direita: o toque escolhe (a prévia cresce) sem dar play, e o aviso é uma etiqueta que abre
  await mudar(p, [{ op: 'texto.mudar', id: i.id, pos: { modo: 'livre', x_pct: 70, y_pct: 85 } }])
  await p.locator('#dc-aba-chat').click(); await p.waitForTimeout(300); await ir(p, i.inicio + 1)
  const b = await p.locator('.dc-alvo').first().boundingBox(); await p.touchscreen.tap(b.x + b.width / 2, b.y + b.height / 2); await p.waitForTimeout(500)
  t.conferir('tocar no texto não dá play', !(await eu(p)).tocando)
  const z = await p.locator('[data-recado="zona"]').boundingBox(); t.conferir('aviso do TikTok curto no celular', z.height <= 60, JSON.stringify(z)); await t.foto(p, 'previa-zona-celular')
  await p.locator('[data-recado="zona"] button').click(); await p.getByRole('dialog').getByRole('button', { name: 'Ver onde' }).click(); await p.waitForTimeout(200)
  t.conferir('a etiqueta explica e mostra onde', await p.getByLabel('Áreas cobertas pelo TikTok').isVisible())
  await p.getByRole('button', { name: 'Conferir este momento' }).click(); await p.waitForTimeout(300)
  const w = await p.locator('[data-momento]').boundingBox(); t.conferir('a espera do momento usa a largura toda no celular', w.width >= 380, w.width); await t.foto(p, 'previa-momento-celular')
  await fechar(p)
  // o teclado encolhe a prévia: o texto no lugar de fábrica continua fora da área do TikTok
  for (const [largura, altura] of [[390, 844], [360, 640]]) {
    const q = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo', largura, altura, dedo: true })
    await q.getByRole('button', { name: 'Colocar' }).first().tap(); await q.getByRole('dialog', { name: 'Colocar' }).getByText('Texto', { exact: true }).tap(); await q.locator('.dc-alvo').waitFor(); await q.waitForTimeout(400)
    const zona = q.locator('[data-recado="zona"]'), antes = await zona.count(); await q.setViewportSize({ width: largura, height: 500 }); await q.waitForTimeout(500); await t.foto(q, `previa-zona-teclado-${largura}`)
    t.conferir(`${largura}x500, teclado aberto: sem aviso falso do TikTok`, !antes && !(await zona.count()) && await q.locator('.dc-alvo').count() === 1, `${antes} ${await zona.count()}`); await fechar(q)
  }
}

const momento = async () => {
  const p = await t.editor({ rota: ROTA + '&base=video' })
  await comImagem(p)
  const meio = async (nome) => { const c = await p.locator('[data-barra-previa]').getByRole('button', { name: nome }).boundingBox(); return [c.x, c.y, c.width].map(Math.round).join() }, antes = await meio(/^Tocar/)
  await p.getByRole('button', { name: 'Ver este momento' }).click()
  await p.getByText(/Preparando 10 segundos de verdade/).waitFor({ timeout: 5000 }); await t.foto(p, 'previa-momento-fazendo')
  await p.locator('[data-momento="pronta"]').waitFor({ timeout: 12000 }); await p.waitForTimeout(500)
  t.conferir('ver este momento toca o de verdade', await p.getByText('De verdade').isVisible() && await p.evaluate(() => !document.querySelector('[data-momento] video').paused))
  await t.foto(p, 'previa-momento')
  t.conferir('o botão de tocar não sai do lugar', await meio(/^(Pausar|Tocar de novo)/) === antes, `${antes} e ${await meio(/^(Pausar|Tocar de novo)/)}`)
  await p.locator('[data-barra-previa]').getByRole('button', { name: 'Voltar', exact: true }).click()
  t.conferir('voltar fecha o momento', !(await p.locator('[data-momento]').count()))
  await p.getByRole('button', { name: 'Tela cheia' }).click(); await p.waitForTimeout(400); await t.foto(p, 'previa-cheia')
  const r = await p.locator('.dc-previa').boundingBox()
  t.conferir('tela cheia ocupa a janela', r.width >= 1366 && r.x === 0, JSON.stringify(r)); await p.getByRole('button', { name: /Sair da tela cheia/ }).click()
  await fechar(p)
}

const ruim = async () => {      // o navegador não abre o arquivo: miniatura, e o relógio anda
  const p = await t.editor({ rota: '/destaq-cut/exemplo?midia=/teste-midia/nao-existe-&base=video&cenario=destaq-preparando' })
  await p.locator('[data-recado="fonte"]').getByText(/^O navegador não abre esta filmagem\. A prévia (chega em (uns \d+ min|menos de 1 min)|está sendo preparada); enquanto isso, dá para cortar pela fala e pelas miniaturas\.$/).waitFor({ timeout: 15000 })
  await p.keyboard.press(' '); await p.waitForTimeout(700)
  t.conferir('sem abrir o arquivo, o tempo anda sobre a amostra', (await eu(p)).t > 0.3 && !(await eu(p)).imagem)
  await t.foto(p, 'previa-amostra')
  await fechar(p)
}

const efeitos = async () => {      // zoom, raiva, "To be continued", meme com som e música, no exemplo sem vídeo
  const p = await t.editor({ rota: ROTA + '&base=video&cenario=destaq-limpo' })
  await comImagem(p)
  const faixa = await p.evaluate(async () => (await (await import('/src/api/musica.ts')).apiMusica.biblioteca()).faixas.find((f) => f.arquivo_url)?.id)
  const ef = (tipo, inicio, fim, m = {}) => ({ op: 'efeito.inserir', tipo, video: 'V1', inicio, fim, ...m })
  await mudar(p, [ef('zoom', 1, 3, { intensidade: 'forte' }), ef('raiva', 4, 6), ef('continua', 7, 10), ef('transicao', 12, 12.5), { op: 'midia.inserir', video: 'V1', inicio: 1, fim: 2.6, origem: 'meme', ref: 'risada1', midia: 'som', nome: 'Risada' },
    { op: 'volume.definir', video: 'V1', inicio: 0, fim: 82, ganho_db: -60 }])
  const css = () => p.evaluate(() => { const c = document.querySelector('.dc-camera'); return { t: c.style.transform, f: c.style.filter } })
  await ir(p, 2); const z = await css(); t.conferir('zoom', /scale\(1\.3/.test(z.t), z.t)
  await ir(p, 5); await t.foto(p, 'previa-raiva'); t.conferir('raiva treme e avermelha', /translate/.test((await css()).t))
  await ir(p, 6.5); await ir(p, 8.5); await t.foto(p, 'previa-continua'); t.conferir('"To be continued" aparece', await p.getByText('To be continued', { exact: true }).last().isVisible() && /sepia/.test((await css()).f))
  await ir(p, 6.5); t.conferir('fora do efeito, a imagem volta ao normal', JSON.stringify(await css()) === '{"t":"","f":""}')
  await ir(p, 0.4)
  await p.evaluate(async () => { const { ctx, mestre } = (await import('/src/lib/playerBase.ts')).saidaDeSom(); const a = ctx.createAnalyser(); a.fftSize = 2048; mestre.connect(a); window.__nivel = () => { const b = new Float32Array(2048); a.getFloatTimeDomainData(b); return Math.max(...b) } })
  await p.keyboard.press('k')
  const l = await p.evaluate(() => new Promise((ok) => { const r = []; const f = () => { const t = window.__previa.tempo; r.push([t, window.__nivel()]); if (t < 3.2) setTimeout(f, 40); else ok(r) }; f() }))
  await p.keyboard.press('k')
  const maior = (a, b) => Math.max(0, ...l.filter((x) => x[0] >= a && x[0] < b).map((x) => x[1]))
  t.conferir('a risada toca na hora dela', maior(0.5, 0.95) < 0.005 && maior(1.1, 2) > 0.05 && maior(2.8, 3.2) < 0.005, `antes ${maior(0.5, 0.95).toFixed(3)}, durante ${maior(1.1, 2).toFixed(3)}, depois ${maior(2.8, 3.2).toFixed(3)}; música de exemplo: ${faixa ?? 'nenhuma'}`)
  if (faixa) {
    await mudar(p, [{ op: 'musica.inserir', faixa, nome: 'x', video: 'V1', inicio: 20, fim: 40, comeco: 0, volume: 'alto', ajuste: 0 }]); await ir(p, 24.5);        // o "To be continued" pôs 3 s
    await p.keyboard.press('k'); await p.waitForTimeout(1500)
    const n = await p.evaluate(() => window.__nivel()); await p.keyboard.press('k'); t.conferir('a música toca', n > 0.002, n.toFixed(4))
  }
  await fechar(p)
}

const numeros = async () => {      // os efeitos usam os números do motor: zoom, entrada, tremor, imagem parada e o letreiro
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo' })
  const r = await p.evaluate(async () => {
    const { quadroEm, efeitosDoProjeto } = await import('/src/pages/destaq/previa/efeitos.ts'), { montarEdl } = await import('/src/lib/destaq/edl.ts'), { apiDestaq } = await import('/src/api/destaq.ts')
    const e = (tipo, o = {}) => ({ id: 'x', tipo, de: 10, ate: 12, forca: 'media', estilo: 'flash', fica: false, lento: true, parou: false, texto: 'T', ...o }), em = (x, m) => quadroEm([x], m), r3 = (v) => Math.round(v * 1000) / 1000
    const proj = (await apiDestaq.abrir('exemplo')).projeto, item = { id: 'c', faixa: 'efeito', tipo: 'continua', video: 'V1', inicio: 5, fim: 8, ligado: true }, com = { ...proj, itens: [item, { ...item, id: 'g', tipo: 'congelar', acrescenta: true, inicio: 2, fim: 3 }] }
    return {
      suave: r3(em(e('zoom', { forca: 'suave', ate: 20 }), 15).escala), forte: r3(em(e('zoom', { forca: 'forte', ate: 20 }), 15).escala),
      entrada: [r3(em(e('zoom', { forca: 'suave', ate: 20 }), 10.35).escala), r3(em(e('zoom', { fica: true, ate: 20 }), 10.175).escala)], fica: r3(em(e('zoom', { fica: true }), 11.99).escala), volta: r3(em(e('zoom'), 11.85).escala),
      tremor: [r3(em(e('tremor', { forca: 'forte' }), 10).escala), r3(em(e('tremor', { forca: 'forte' }), 10).y), r3(em(e('tremor', { forca: 'forte' }), 11).x - 0), em(e('tremor'), 11).ancora, em(e('zoom'), 11).ancora],
      parada: [r3(em(e('congelar'), 11).escala), r3(em(e('congelar'), 10).clarao)], letreiro: [em(e('continua'), 10).continua.falta, r3(em(e('continua'), 10.175).continua.falta), em(e('continua'), 11).continua.falta],
      vivos: efeitosDoProjeto(montarEdl(com), com.itens).map((x) => [x.tipo, x.de, x.ate, x.parou]),
    }
  })
  const certo = { suave: 1.07, forte: 1.35, entrada: [1.053, 1.165], fica: 1.22, volta: 1.11, tremor: [1.06, -2.222, 0, 0.5, 0.4], parada: [1.03, 0.45], letreiro: [1, 0.125, 0], vivos: [['continua', 6, 9, true]] }
  for (const k of Object.keys(certo)) t.conferir(`números do motor: ${k}`, JSON.stringify(r[k]) === JSON.stringify(certo[k]), JSON.stringify(r[k]))
  await fechar(p)
}

const misturas = async () => {      // meme no lugar que o app achou; fumaça no quadro inteiro, somada ao vídeo; fundo verde só no de verdade; animação não se desenha
  const p = await t.editor({ rota: ROTA + '&base=video&cenario=destaq-limpo' }); await comImagem(p)
  await p.evaluate(async () => {
    const { apiDestaq } = await import('/src/api/destaq.ts'), certo = apiDestaq.estado, base = { faixa: 'midia', tipo: 'midia', video: 'V1', comeco: 0, volume_db: 0, ligado: true, por: 'mao', estado: 'pronto', midia: 'imagem', origem: 'meme', ref: 'risada3', nome: 'Meme' }
    let rev = 900
    window.__itens = (l) => { apiDestaq.estado = async (id) => { const e = await certo(id, 0); e.rev = e.projeto.rev = ++rev; delete e.tempo; e.projeto.itens = l.map((x) => ({ ...base, ...x })); apiDestaq.estado = certo; return e }; window.dispatchEvent(new Event('focus')) }
  })
  const por = async (l) => { await p.evaluate((l) => window.__itens(l), l); await p.waitForTimeout(500) }
  await por([{ id: 'a', inicio: 1, fim: 3, pos: { modo: 'auto', x_pct: 30, y_pct: 70, larg_pct: 48 } }, { id: 'b', inicio: 4, fim: 6, modo: 'screen', tela_cheia: true }, { id: 'c', inicio: 7, fim: 9, modo: 'colorkey', tela_cheia: true, nome: 'Fogo' },
    { id: 'd', inicio: 10, fim: 12, origem: 'animacao', ref: 'seta', tela_cheia: true, modo: 'alfa' }, { id: 'e', inicio: 13, fim: 15, modo: 'multiply', tela_cheia: true }])
  const ver = (id) => p.evaluate((id) => { const q = document.querySelector('.dc-palco').getBoundingClientRect(), el = document.querySelector(`[data-midia="${id}"]`), r = el?.getBoundingClientRect(); return el && { x: Math.round(((r.left + r.width / 2 - q.left) / q.width) * 100), y: Math.round(((r.top + r.height / 2 - q.top) / q.height) * 100), l: Math.round((r.width / q.width) * 100), a: Math.round((r.height / q.height) * 100), mistura: getComputedStyle(el).mixBlendMode, img: !!el.querySelector('img'), diz: el.textContent, vis: el.style.visibility } }, id)
  await ir(p, 2); const a = await ver('a'); t.conferir('meme em "auto": no lugar que o app achou', a?.x === 30 && a.y === 70 && a.l === 48, JSON.stringify(a))
  // a imagem do exemplo é clara: somada (screen), o vídeo debaixo só clareia; por cima do quadro inteiro
  await ir(p, 3.5); const pixel = async () => { const r = await p.locator('.dc-quadro').boundingBox(), png = (await p.screenshot({ clip: r })).toString('base64'); return p.evaluate(async (png) => { const im = await createImageBitmap(await (await fetch('data:image/png;base64,' + png)).blob()), c = new OffscreenCanvas(im.width, im.height).getContext('2d'); c.drawImage(im, 0, 0); return [...c.getImageData(Math.round(im.width * 0.06), Math.round(im.height * 0.35), 1, 1).data].slice(0, 3) }, png) }
  const antes = await pixel(); await ir(p, 5); const b = await ver('b'), depois = await pixel(); await t.foto(p, 'previa-fumaca')
  t.conferir('fumaça: quadro inteiro, misturada', b?.l === 100 && b.a === 100 && b.mistura === 'screen' && b.img, JSON.stringify(b)); t.conferir('fumaça: soma com o vídeo, não tampa', depois.every((v, k) => v >= antes[k] - 3) && depois[1] > antes[1] + 40 && depois[2] < 200, `${antes} -> ${depois}`)
  t.conferir('fumaça: não toma o clique do vídeo', !(await p.locator('[data-alvo="b"]').count()))
  await ir(p, 8); const c = await ver('c'); await t.foto(p, 'previa-fundo-verde'); t.conferir('fundo verde: não tampa a cena e diz onde ver', c && !c.img && /Fogo: veja em "Ver este momento"/.test(c.diz) && c.vis === 'visible', JSON.stringify(c))
  await ir(p, 11); t.conferir('animação do app: a tela não desenha outra', !(await ver('d'))); await ir(p, 14); t.conferir('multiply', (await ver('e'))?.mistura === 'multiply'); await fechar(p)
}

const pedirArea = (p, com) => p.evaluate((com) => { window.__area = null; window.dispatchEvent(com ? new CustomEvent('destaq:marcar-area', { detail: { pronto: (a) => { window.__area = a } } }) : new Event('destaq:marcar-area')) }, com)
const marca = (p) => p.evaluate(() => { const q = document.querySelector('.dc-quadro').getBoundingClientRect(), r = document.querySelector('.dc-marca')?.getBoundingClientRect(); return r && { x: (r.left - q.left) / q.width, y: (r.top - q.top) / q.height, w: r.width / q.width, h: r.height / q.height, q: [q.left, q.top, q.width, q.height] } })
const desfoques = (p) => p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.desfoques)
const perto = (a, b, f = 0.02) => ['x', 'y', 'w', 'h'].every((k) => Math.abs(a[k] - b[k]) <= f)

const marcar = async () => {      // borrar à mão: arrastar a caixa, os cantos, desenhar outra, teclado, desistir
  const p = await t.editor({ rota: ROTA + '&base=video&cenario=destaq-limpo' }); await comImagem(p); await ir(p, 2)
  await mudar(p, [{ op: 'efeito.inserir', tipo: 'zoom', video: 'V1', inicio: 1, fim: 4, intensidade: 'forte' }]); await ir(p, 2)
  await pedirArea(p, true); await p.locator('.dc-marca').waitFor(); const m0 = await marca(p), [X, Y, W, H] = m0.q
  t.conferir('marcar: abre com a caixa no meio e o vídeo parado', m0.w > 0.2 && !(await eu(p)).tocando && await p.evaluate(() => document.activeElement.classList.contains('dc-marca'))); t.conferir('marcar: a imagem fica inteira, sem o zoom do efeito', await p.evaluate(() => getComputedStyle(document.querySelector('.dc-camera')).transform === 'none'))
  await t.foto(p, 'marcar')
  const puxar = async (de, ate) => { await p.mouse.move(X + de[0] * W, Y + de[1] * H); await p.mouse.down(); await p.mouse.move(X + ate[0] * W, Y + ate[1] * H, { steps: 6 }); await p.mouse.up() }
  await puxar([m0.x + m0.w / 2, m0.y + m0.h / 2], [m0.x + m0.w / 2 + 0.1, m0.y + m0.h / 2 - 0.2]); const m1 = await marca(p); t.conferir('marcar: arrastar leva a caixa', perto(m1, { ...m0, x: m0.x + 0.1, y: m0.y - 0.2 }), JSON.stringify(m1))
  await puxar([m1.x + m1.w, m1.y + m1.h], [m1.x + m1.w + 0.1, m1.y + m1.h + 0.1]); const m2 = await marca(p); t.conferir('marcar: o canto muda o tamanho', perto(m2, { ...m1, w: m1.w + 0.1, h: m1.h + 0.1 }), JSON.stringify(m2))
  await puxar([m2.x, m2.y], [m2.x + 0.05, m2.y + 0.05]); const m3 = await marca(p); t.conferir('marcar: o canto do alto também', perto(m3, { x: m2.x + 0.05, y: m2.y + 0.05, w: m2.w - 0.05, h: m2.h - 0.05 }), JSON.stringify(m3))
  await puxar([0.1, 0.7], [0.35, 0.9]); const m4 = await marca(p); t.conferir('marcar: arrastar fora desenha outra', perto(m4, { x: 0.1, y: 0.7, w: 0.25, h: 0.2 }), JSON.stringify(m4))
  await puxar([0.2, 0.8], [-0.6, 2]); const m5 = await marca(p); t.conferir('marcar: não sai do quadro', m5.x > -0.001 && m5.y + m5.h < 1.001 && Math.abs(m5.w - m4.w) < 0.01, JSON.stringify(m5))
  for (const k of ['ArrowRight', 'Shift+ArrowRight', 'ArrowUp', '+']) await p.keyboard.press(k)
  const m6 = await marca(p); t.conferir('marcar: setas movem e + aumenta', m6.x > m5.x + 0.03 && m6.w > m5.w * 1.05, JSON.stringify(m6))
  await p.keyboard.press('s'); await p.keyboard.press(' '); await p.keyboard.press('Delete'); await p.waitForTimeout(200); t.conferir('marcar: as teclas do editor não agem por baixo', !(await eu(p)).tocando && await p.locator('.dc-linha [data-chave^="trecho:"]').count() === 3)
  await p.keyboard.press('Enter'); await p.waitForTimeout(200); const a = await p.evaluate(() => window.__area); t.conferir('marcar: Enter devolve a área a quem pediu', a && perto(a, m6) && !(await p.locator('.dc-marca').count()) && !(await desfoques(p)).length, JSON.stringify(a))
  await pedirArea(p, true); await p.locator('.dc-marca').waitFor(); await p.keyboard.press('Escape'); await p.waitForTimeout(150); t.conferir('marcar: Esc desiste, sem área', !(await p.locator('.dc-marca').count()) && await p.evaluate(() => window.__area) === null)
  await fechar(p)
}

const borrao = async () => {      // sem ninguém esperando a área: o borrão entra no projeto, aparece no tempo dele, escolhe e apaga
  const p = await t.editor({ rota: ROTA + '&base=video&cenario=destaq-limpo' }); await comImagem(p); await ir(p, 2)
  await pedirArea(p, false); await p.locator('.dc-marca').waitFor(); await p.getByRole('radio', { name: 'Outra coisa' }).click(); await p.locator('.dc-marca').focus(); await p.keyboard.press('ArrowDown'); const m = await marca(p); await p.getByRole('button', { name: 'Borrar aqui' }).click()
  const b = p.locator('.dc-borrao'); await b.waitFor({ timeout: 5000 }); await p.waitForTimeout(300); const [d] = await desfoques(p)
  t.conferir('borrão: entra por 3 s a partir da agulha', d && Math.abs(d.inicio - 2) < 0.04 && Math.abs(d.fim - 5) < 0.04 && perto(((q) => ({ x: q[1], y: q[2], w: q[3], h: q[4] }))(d.quadros[0]), m), JSON.stringify(d)); t.conferir('borrão: já aparece escolhido', await b.getAttribute('data-escolhido') !== null); await t.foto(p, 'borrao')
  const liso = async () => { const r = await b.boundingBox(), png = (await p.screenshot({ clip: { x: r.x + r.width * 0.25, y: r.y + r.height * 0.25, width: r.width / 2, height: r.height / 2 } })).toString('base64'); return p.evaluate(async (png) => { const im = await createImageBitmap(await (await fetch('data:image/png;base64,' + png)).blob()), c = new OffscreenCanvas(im.width, im.height).getContext('2d'); c.drawImage(im, 0, 0); const q = c.getImageData(0, 0, im.width, im.height).data; let s = 0; for (let y = 0; y < im.height; y++) for (let x = 1; x < im.width; x++) { const k = (y * im.width + x) * 4; s = Math.max(s, Math.abs(q[k + 1] - q[k - 3])) } return s }, png) }
  const com = await liso(); await p.evaluate(() => { document.querySelector('.dc-borrao').style.backdropFilter = 'none' }); const sem = await liso(); await p.evaluate(() => { document.querySelector('.dc-borrao').style.backdropFilter = '' }); t.conferir('borrão: a imagem embaixo fica borrada', sem > 100 && com < 40, `maior degrau entre dois pontos: ${sem} -> ${com}`)
  const visto = async (s) => { await ir(p, s); return b.isVisible() }; t.conferir('borrão: só no tempo dele', !(await visto(1.8)) && await visto(2.5) && await visto(4.9) && !(await visto(5.1)))
  // o zoom leva o borrão junto com a imagem (em fração do quadro: a linha do tempo cresce com o efeito, e a prévia encolhe)
  await ir(p, 3); const largo = async () => ({ width: (await b.boundingBox()).width / (await p.locator('.dc-quadro').boundingBox()).width }), antes = await largo(); await mudar(p, [{ op: 'efeito.inserir', tipo: 'zoom', video: 'V1', inicio: 2, fim: 4.5, intensidade: 'forte' }]); await ir(p, 3); const depois = await largo(); t.conferir('borrão: cresce junto com o zoom', Math.abs(depois.width / antes.width - 1.35) < 0.02, (depois.width / antes.width).toFixed(2))
  await p.keyboard.press('Escape'); await p.waitForTimeout(150); t.conferir('borrão: Esc solta', await b.getAttribute('data-escolhido') === null); await b.click({ position: { x: 20, y: 20 } }); t.conferir('borrão: clicar escolhe, sem tocar', await b.getAttribute('data-escolhido') !== null && !(await eu(p)).tocando)
  await b.focus(); await p.keyboard.press('Delete'); await p.waitForTimeout(500); t.conferir('borrão: Delete apaga', !(await b.count()) && !(await desfoques(p)).length); await p.keyboard.press('Control+z'); await p.waitForTimeout(600); t.conferir('borrão: Ctrl+Z devolve', await b.count() === 1)
  // o que anda com o alvo: a caixa segue os pontos que o app mandou
  await p.evaluate(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'), certo = apiDestaq.estado; apiDestaq.estado = async (...a) => { const r = await certo(...a); if (r.projeto) r.projeto.desfoques = r.projeto.desfoques.map((d) => ({ ...d, quadros: [[2, 0, 0, 0.2, 0.2], [4, 0.4, 0.2, 0.4, 0.2]] })); return r } })
  await p.evaluate(() => window.__previa.ir(3)); await mudar(p, [{ op: 'texto.inserir', video: 'V1', inicio: 20, fim: 22, texto: 'longe' }]); await p.waitForTimeout(500)
  const onde = async (s) => { await ir(p, s); return p.evaluate(() => { const s = document.querySelector('.dc-borrao').style; return [s.left, s.top, s.width].map((v) => Math.round(parseFloat(v))).join() }) }
  const lugares = [await onde(2.05), await onde(3), await onde(4.8)]; t.conferir('borrão que anda: segue os pontos do app', lugares[1] === '20,10,30' && lugares[2] === '40,20,40' && Number(lugares[0].split(',')[0]) <= 2, lugares.join(' | '))
  await fechar(p)
}

const marcarTelas = [[1366, 688], [1093, 534], [390, 844], [360, 640], [844, 390]].map(([largura, altura]) => async () => {
  const dedo = largura < 900, p = await t.editor({ largura, altura, dedo, rota: ROTA + '&base=video&cenario=destaq-limpo' }), nome = `${largura}x${altura}`; await comImagem(p); await ir(p, 2)
  await pedirArea(p, false); await p.locator('.dc-marca').waitFor(); await p.waitForTimeout(200); await t.foto(p, `marcar-${largura}`)
  const m = await marca(p), v = await vazando(p), bs = await p.locator('[data-barra-marcar] button').evaluateAll((l) => l.map((b) => { const r = b.getBoundingClientRect(); return [Math.round(r.height), Math.round(r.bottom), Math.round(r.right)] }))
  t.conferir(`${nome}: marcar cabe`, !v.length && bs.length === 5 && bs.every(([h, b, d]) => b <= altura && d <= largura && (!dedo || h >= 44)) && m.q[1] >= 0 && m.q[1] + m.q[3] <= altura && (largura !== 390 || m.q[3] > 500), `vídeo ${m.q.slice(2).map(Math.round)} botões ${JSON.stringify(bs)} ${v.join(' ')}`)
  if (dedo) {
    const [X, Y, W, H] = m.q, cdp = await p.context().newCDPSession(p), toque = (type, x, y) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x, y }] }), x = X + (m.x + m.w / 2) * W, y = Y + (m.y + m.h / 2) * H
    await toque('touchStart', x, y); for (let k = 1; k <= 6; k++) await toque('touchMove', x + (k / 6) * 0.1 * W, y + (k / 6) * 0.1 * H); await toque('touchEnd'); await p.waitForTimeout(150); const n = await marca(p)
    t.conferir(`${nome}: o dedo leva a caixa`, perto(n, { ...m, x: m.x + 0.1, y: m.y + 0.1 }), JSON.stringify(n))
    const cx = X + (n.x + n.w) * W, cy = Y + (n.y + n.h) * H; await toque('touchStart', cx + 6, cy + 6); for (let k = 1; k <= 6; k++) await toque('touchMove', cx + 6 - (k / 6) * 0.1 * W, cy + 6 - (k / 6) * 0.05 * H); await toque('touchEnd'); await p.waitForTimeout(150); const q = await marca(p)
    t.conferir(`${nome}: o dedo puxa o canto`, perto(q, { ...n, w: n.w - 0.1, h: n.h - 0.05 }, 0.03), JSON.stringify(q))
  }
  await p.getByRole('button', { name: 'Borrar aqui' }).click(); await p.locator('.dc-borrao').waitFor({ timeout: 5000 }); await p.waitForTimeout(400); await t.foto(p, `borrao-${largura}`)
  t.conferir(`${nome}: voltou ao editor com o borrão`, !(await p.locator('[data-barra-marcar]').count()) && !(await vazando(p)).length); await fechar(p)
})

const espiar = (p) => p.evaluate(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'), certo = apiDestaq.ops; window.__ops = []; apiDestaq.ops = (id, c) => { window.__ops.push(...c.ops); return certo(id, c) } })
const projetoDe = (p) => p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto)
/** a cor que está no meio do quadro da prévia */
const corNoMeio = async (p) => { const r = await p.locator('.dc-quadro').boundingBox(), png = (await p.screenshot({ clip: { x: r.x + r.width / 2 - 2, y: r.y + r.height * 0.3, width: 4, height: 4 } })).toString('base64'); return p.evaluate(async (png) => { const im = await createImageBitmap(await (await fetch('data:image/png;base64,' + png)).blob()), c = new OffscreenCanvas(4, 4).getContext('2d'); c.drawImage(im, 0, 0); const [r, g, b] = c.getImageData(1, 1, 1, 1).data; return r > g && r > b ? 'esquerda' : g > b ? 'meio' : 'direita' }, png) }
const recorte = (p) => p.evaluate(() => { const f = document.querySelector('.dc-filme').getBoundingClientRect(), r = document.querySelector('.dc-recorte').getBoundingClientRect(); return { x: (r.left - f.left) / f.width, y: (r.top - f.top) / f.height, w: r.width / f.width, h: r.height / f.height, f: [f.left, f.top, f.width, f.height] } })
const DEITADA = '/destaq-cut/exemplo?midia=/teste-midia/deitada-&cenario=destaq-longo'
const abrirDeitada = async (o = {}) => { const p = await t.editor({ rota: DEITADA, ...o }); await comImagem(p); await p.waitForFunction(() => /V1\.mp4$/.test(window.__previa.atual?.url ?? ''), null, { timeout: 15000 }); await ir(p, 3); return p }

const mover = async () => {      // mover a imagem: arrasta, aproxima, guarda, desfaz, volta ao automático
  const p = await abrirDeitada(), livres = async () => ((await projetoDe(p)).enquadramento.V1?.partes ?? []).filter((q) => q.modo === 'livre')
  t.conferir('mover: sem mexer, o original mostra o meio da filmagem', await corNoMeio(p) === 'meio')
  t.conferir('mover: o botão só aparece com um pedaço escolhido', !(await p.getByRole('button', { name: 'Mover a imagem' }).count()))
  await p.locator('.dc-linha [data-chave^="trecho:"]').first().click(); await ir(p, 3); await p.locator('[data-barra-previa]').getByRole('button', { name: 'Mover a imagem' }).click()
  await p.locator('[data-mover] video[data-quadro]').waitFor({ state: 'attached', timeout: 8000 }); const r0 = await recorte(p), [X, Y, W, H] = r0.f; await t.foto(p, 'mover')
  t.conferir('mover: mostra a filmagem inteira com o recorte no meio', Math.abs(W / H - 16 / 9) < 0.02 && Math.abs(r0.w - 0.3164) < 0.005 && Math.abs(r0.x - 0.3418) < 0.005 && r0.h > 0.99, JSON.stringify(r0))
  const cx = X + W / 2, cy = Y + H / 2; await p.mouse.move(cx, cy); await p.mouse.down(); await p.mouse.move(cx + W * 0.2, cy, { steps: 6 }); await p.mouse.up(); const r1 = await recorte(p); t.conferir('mover: arrastar leva o recorte', Math.abs(r1.x - r0.x - 0.2) < 0.01, JSON.stringify(r1))
  await p.mouse.wheel(0, -400); await p.waitForTimeout(150); const r2 = await recorte(p); t.conferir('mover: a roda do mouse aproxima, sem sair do centro', r2.w < r1.w * 0.8 && Math.abs(r2.x + r2.w / 2 - r1.x - r1.w / 2) < 0.01, JSON.stringify(r2))
  await p.mouse.move(cx, cy); await p.mouse.down(); await p.mouse.move(cx + W, cy + H, { steps: 6 }); await p.mouse.up(); const r3 = await recorte(p); t.conferir('mover: não sai da filmagem', Math.abs(r3.x + r3.w - 1) < 0.005 && Math.abs(r3.y + r3.h - 1) < 0.005, JSON.stringify(r3))
  await p.keyboard.press('ArrowLeft'); await p.keyboard.press('Shift+ArrowUp'); await p.keyboard.press('-'); const r4 = await recorte(p); t.conferir('mover: as setas e o menos também', r4.x < r3.x && r4.y < r3.y && r4.w > r3.w, JSON.stringify(r4))
  await p.keyboard.press(' '); await p.keyboard.press('Delete'); await p.waitForTimeout(150); t.conferir('mover: as teclas do editor não agem por baixo', !(await eu(p)).tocando && (await projetoDe(p)).trechos.length === 6)
  await espiar(p); await p.getByRole('button', { name: 'Pronto', exact: true }).click(); await p.waitForTimeout(700); const [op] = await p.evaluate(() => window.__ops), [q] = await livres()
  t.conferir('mover: guarda no pedaço, com começo e fim', op.op === 'enquadramento.definir' && op.modo === 'livre' && op.inicio === 0 && op.fim === 300 && q && q.escala > 1.25 && q.x_pct > 80 && Math.abs(q.x_pct / 100 - r4.x - r4.w / 2) < 0.01, JSON.stringify(op))
  t.conferir('mover: o original tocando mostra o mesmo recorte', await corNoMeio(p) === 'direita' && !(await p.locator('[data-mover]').count())); await t.foto(p, 'mover-feito')
  await p.keyboard.press('Control+z'); await p.waitForTimeout(700); t.conferir('mover: Ctrl+Z volta', await corNoMeio(p) === 'meio' && !(await livres()).length); await p.keyboard.press('Control+y'); await p.waitForTimeout(700)
  await p.evaluate(() => window.dispatchEvent(new CustomEvent('destaq:mover-imagem', { detail: { id: 't1' } }))); await p.locator('[data-mover]').waitFor(); t.conferir('mover: reabre onde ficou', Math.abs((await recorte(p)).x - r4.x) < 0.01)
  await p.keyboard.press('Escape'); await p.waitForTimeout(200); t.conferir('mover: Esc sai sem mudar', !(await p.locator('[data-mover]').count()) && (await livres()).length === 1)
  await p.evaluate(() => window.dispatchEvent(new Event('destaq:mover-imagem'))); await p.locator('[data-barra-marcar]').getByRole('button', { name: 'Voltar ao automático' }).click(); await p.waitForTimeout(700); t.conferir('mover: "Voltar ao automático"', !(await livres()).length && await corNoMeio(p) === 'meio'); await fechar(p)
}

const moverBase = async () => {      // a parte da base feita antes de mexer não vale: toca o original com o recorte até a nova chegar
  const p = await abrirDeitada(), url = () => p.evaluate(() => window.__previa.atual.url), base = async (x) => { await p.evaluate(async (x) => { const { apiDestaq } = await import('/src/api/destaq.ts'), certo = window.__e ??= apiDestaq.estado; apiDestaq.estado = async (...a) => { const r = await certo(...a); r.preparo.V1 = { ...r.preparo.V1, base: { estado: 'fazendo', url: null, partes: [{ de: 0, ate: 4, url: `/teste-midia/V1-parte-${x}.mp4` }] } }; return r }; window.dispatchEvent(new Event('focus')) }, x); await p.waitForTimeout(700) }
  await base('0'); const a = await url(); await mudar(p, [{ op: 'enquadramento.definir', video: 'V1', modo: 'livre', x_pct: 90, y_pct: 50, escala: 1, inicio: 2, fim: 20 }]); await ir(p, 3); const b = await url(), cor = await corNoMeio(p); await ir(p, 1); const c = await url()
  t.conferir('base antiga: só onde mudou toca o original com o recorte novo', /parte-0/.test(a) && /deitada/.test(b) && cor === 'direita' && /parte-0/.test(c), [a, b, cor, c].join(' '))
  await base('1'); await ir(p, 3); t.conferir('a parte nova chegou: volta a base', /parte-1/.test(await url()), await url()); await fechar(p)
}

const mirar = async () => {      // o zoom cresce para o ponto que a pessoa toca
  const p = await t.editor({ rota: ROTA + '&base=video&cenario=destaq-limpo' }); await comImagem(p); const pedir = (id) => p.evaluate((id) => window.dispatchEvent(new CustomEvent('destaq:mirar-zoom', { detail: id ? { id } : null })), id), origem = () => p.evaluate(() => document.querySelector('.dc-camera').style.transformOrigin)
  await pedir(); t.conferir('mirar sem zoom: diz o que fazer', await p.getByText('Ponha um zoom no vídeo primeiro.').isVisible() && !(await p.locator('[data-mirar]').count()))
  await mudar(p, [{ op: 'efeito.inserir', tipo: 'zoom', video: 'V1', inicio: 4, fim: 7, intensidade: 'forte' }, { op: 'efeito.inserir', tipo: 'zoom', video: 'V1', inicio: 6, fim: 9, intensidade: 'media' }]); const [z, z2] = (await projetoDe(p)).itens
  await pedir(z.id); await p.locator('[data-mirar]').waitFor(); const e = await eu(p); t.conferir('mirar: vai até o zoom e mostra a imagem inteira', Math.abs(e.t - 5.5) < 0.05 && await p.evaluate(() => getComputedStyle(document.querySelector('.dc-camera')).transform === 'none'), e.t); await t.foto(p, 'mirar')
  const q = await p.locator('.dc-quadro').boundingBox(); await p.mouse.click(q.x + q.width * 0.2, q.y + q.height * 0.7); await p.waitForTimeout(500); const i = (await projetoDe(p)).itens[0]
  t.conferir('mirar: o toque guarda o ponto', Math.abs(i.x_pct - 20) < 1 && Math.abs(i.y_pct - 70) < 1 && !(await p.locator('[data-mirar]').count()), `${i.x_pct} ${i.y_pct}`); const o = (await origem()).split(' ').map(parseFloat); t.conferir('mirar: a prévia cresce em volta dele', Math.abs(o[0] - 20) < 1 && Math.abs(o[1] - 70) < 1, o.join()); await t.foto(p, 'mirar-feito')
  await ir(p, 6.5); t.conferir('dois zooms ao mesmo tempo: vale a mira do que começou depois', await origem() === '50% 40%', await origem())
  await pedir(z2.id); await p.locator('[data-mirar]').waitFor(); await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('ArrowDown'); await p.keyboard.press('Enter'); await p.waitForTimeout(500); const j = (await projetoDe(p)).itens[1]; t.conferir('mirar: pelo teclado', j.x_pct === 55 && j.y_pct === 41, `${j.x_pct} ${j.y_pct}`)
  await pedir(z2.id); await p.keyboard.press('Escape'); await p.waitForTimeout(150); t.conferir('mirar: Esc desiste', !(await p.locator('[data-mirar]').count())); await pedir(z2.id); await p.getByRole('button', { name: 'Voltar ao meio' }).click(); await p.waitForTimeout(400); const k = (await projetoDe(p)).itens[1]; t.conferir('mirar: volta ao meio', k.x_pct === 50 && k.y_pct === 40); await fechar(p)
}

const marcarTipos = async () => {      // placa e rosto andam com o alvo; sobre o original vai a área da filmagem, sobre a base vai a do quadro
  const p = await abrirDeitada(); await espiar(p); await pedirArea(p, false); await p.locator('.dc-marca').waitFor(); const m = await marca(p); await t.foto(p, 'marcar-tipo')
  t.conferir('marcar: pergunta o que é, com placa escolhida', await p.getByRole('radio', { name: 'Placa' }).getAttribute('aria-checked') === 'true' && await p.locator('[data-barra-marcar]').getByRole('radio').count() === 3); await p.getByRole('button', { name: 'Borrar aqui' }).click(); await p.locator('.dc-borrao').waitFor({ timeout: 5000 })
  const [op] = await p.evaluate(() => window.__ops), w = 0.31640625; t.conferir('marcar sobre o original: a área vai na filmagem', op.segue === true && op.motivo === 'placa' && Math.abs(op.s - 3) < 0.05 && !op.area_no_quadro && Math.abs(op.x - (0.5 - w / 2 + m.x * w)) < 0.003 && Math.abs(op.w - m.w * w) < 0.003 && Math.abs(op.h - m.h) < 0.003, JSON.stringify(op))
  const onde = async () => p.evaluate(() => { const q = document.querySelector('.dc-quadro').getBoundingClientRect(), r = document.querySelector('.dc-borrao').getBoundingClientRect(); return { x: (r.left - q.left) / q.width, y: (r.top - q.top) / q.height, w: r.width / q.width, h: r.height / q.height } })
  t.conferir('marcar sobre o original: a caixa fica onde a pessoa marcou', perto(await onde(), m), JSON.stringify(await onde())); t.conferir('borrão novo: "Seguindo a placa…"', await p.locator('[data-recado="seguindo"]').getByText('Seguindo a placa…').isVisible()); await t.foto(p, 'seguindo'); await fechar(p)
  const q = await t.editor({ rota: ROTA + '&base=video&cenario=destaq-limpo' }); await comImagem(q); await ir(q, 2); await espiar(q)
  await pedirArea(q, false); await q.getByRole('radio', { name: 'Rosto' }).click(); await q.getByRole('button', { name: 'Borrar aqui' }).click(); await q.waitForTimeout(500); await pedirArea(q, false); await q.getByRole('radio', { name: 'Outra coisa' }).click(); await q.getByRole('button', { name: 'Borrar aqui' }).click(); await q.waitForTimeout(500)
  const [r, o] = await q.evaluate(() => window.__ops); t.conferir('marcar sobre a base: manda a área do quadro, o instante e se segue', r.area_no_quadro && r.x === undefined && r.segue === true && r.motivo === 'rosto' && r.fim === undefined && Math.abs(r.s - 2) < 0.05 && o.segue === false && o.motivo === 'outro' && Math.abs(o.fim - 5) < 0.05, JSON.stringify([r, o])); await fechar(q)
}

const paradas = [[1366, 688], [390, 844], [360, 640]].map(([largura, altura]) => async () => {      // todo lugar em que o borrão acaba: na prévia, na linha do tempo, nos ajustes e no Gerar
  const dedo = largura < 900, nome = `paradas ${largura}`, p = await t.editor({ largura, altura, dedo, rota: '/destaq-cut/exemplo?cenario=destaq-borrao-paradas' }), tocar = (l) => (dedo ? l.tap() : l.click()), perto1 = (a, b) => Math.abs(a - b) < 0.06
  await p.locator('[data-recado="perdeu"]').waitFor(); await p.locator('[data-recado="saiu"]').waitFor(); await t.foto(p, `paradas-previa-${largura}`)
  // longe do ponto, o aviso diz o quê e quando; no ponto, diz "aqui"
  const aviso1 = p.locator('[data-recado="perdeu"]'), hora = async () => { if (dedo) { await aviso1.getByRole('button').tap(); return p.getByRole('dialog').getByRole('button', { name: 'Ir para 0:14' }) } return aviso1.getByRole('button', { name: 'Ir para 0:14' }) }
  if (dedo) t.conferir(`${nome}: a etiqueta diz o que ficou sem borrão`, (await aviso1.textContent()).trim() === 'Placa sem borrão' && (await p.locator('[data-recado="saiu"]').textContent()).trim() === 'Placa pode aparecer' && await aviso1.locator('svg.text-atencao').count() === 1, await aviso1.textContent())
  const b0 = await hora(); await t.foto(p, `paradas-hora-${largura}`); t.conferir(`${nome}: a prévia diz de onde em diante`, await p.getByText('A placa fica SEM borrão a partir de 0:14.').count() === 1 && !(await p.getByText(/Perdi .* aqui/).count()))
  await tocar(b0); await p.waitForTimeout(300); if (dedo) await aviso1.getByRole('button').tap(); await p.getByText('Perdi a placa aqui. Marque de novo.').waitFor(); t.conferir(`${nome}: a hora leva ao ponto, e ali o aviso diz "aqui"`, perto1((await eu(p)).o, 14), (await eu(p)).o); await t.foto(p, `paradas-aqui-${largura}`); if (dedo) await p.keyboard.press('Escape')
  await ir(p, 0)
  const gerar = p.locator('[data-gerar] > button'), aviso = p.getByRole('region', { name: 'O que vai no vídeo' }).locator('[data-sem-borrao]'), abrirGerar = async () => { await tocar(gerar); await aviso.first().waitFor() }
  await abrirGerar(); await p.waitForTimeout(400); const l = await aviso.allTextContents(); await t.foto(p, `paradas-gerar-${largura}`)
  t.conferir(`${nome}: Gerar lista as quatro, primeiro as que se perderam`, (await aviso.evaluateAll((x) => x.map((e) => e.dataset.semBorrao))).join() === 'troca,perdeu,limite,saiu', l.join(' | ')); t.conferir(`${nome}: diz de onde em diante`, /^A placa fica SEM borrão a partir de 0:14\. Perdi a placa\. Marque de novo\./.test(l[0]) && /^O rosto fica SEM borrão a partir de 0:26\./.test(l[1]) && /^A placa pode aparecer SEM borrão depois de 0:08\. Saiu da imagem\. Se voltar, marque de novo\./.test(l[3]), l.join(' | '))
  t.conferir(`${nome}: no alto, e o aviso do app não repete`, await aviso.first().evaluate((e) => { const r = e.getBoundingClientRect(), d = e.closest('[role="dialog"]').getBoundingClientRect(); return r.top >= d.top && r.bottom <= Math.min(d.bottom, innerHeight) }) && !(await p.locator('[data-aviso]').getByText(/alvo|saiu da imagem/).count()) && !(await vazando(p)).length)
  if (dedo) t.conferir(`${nome}: 44 px`, await aviso.getByRole('button').evaluateAll((x) => x.every((b) => b.offsetHeight >= 43.5)))
  await tocar(aviso.nth(1).getByRole('button').first()); const painel = p.locator('[data-borrao="perdeu"]'); await painel.waitFor(); t.conferir(`${nome}: tocar na linha leva ao ponto e mostra [Marcar de novo]`, perto1((await eu(p)).o, 26) && await painel.getByRole('button', { name: 'Marcar de novo' }).isVisible(), (await eu(p)).o); await t.foto(p, `paradas-ajuste-${largura}`)
  if (dedo) await tocar(p.locator('.dc-mini').getByRole('button', { name: /linha do tempo|Editar/ }).last())
  const marca1 = p.locator('[data-parada="troca"]'); if (dedo) await ir(p, 13.5); await marca1.waitFor(); await p.waitForTimeout(300); t.conferir(`${nome}: a linha do tempo marca cada parada`, (await p.locator('[data-parada]').count()) >= (dedo ? 2 : 4), await p.locator('[data-parada]').count()); await t.foto(p, `paradas-linha-${largura}`)
  await marca1.scrollIntoViewIfNeeded(); await tocar(marca1); await p.locator('[data-borrao="troca"]').waitFor(); t.conferir(`${nome}: tocar na marca leva ao ponto`, perto1((await eu(p)).o, 14), (await eu(p)).o); t.conferir(`${nome}: duas paradas no mesmo borrão, cada uma com a sua frase`, await p.locator('[data-borrao="saiu"]').getByText('Saiu da imagem aqui. Se voltar, marque de novo.').count() === 1 && await p.locator('[data-borrao="troca"]').getByText('Perdi a placa aqui. Marque de novo.').count() === 1)
  // outra cena: o que já estava coberto fica como está, e outro borrão continua dali
  const antes = (await projetoDe(p)).desfoques; await tocar(p.locator('[data-borrao="troca"]').getByRole('button', { name: 'Marcar de novo' })); await p.locator('.dc-marca').waitFor(); await t.foto(p, `paradas-marcar-${largura}`); await tocar(p.getByRole('button', { name: 'Borrar aqui' })); await p.locator('[data-parada="troca"]').waitFor({ state: 'detached', timeout: 8000 }).catch(() => {}); await p.waitForTimeout(400)
  const depois = (await projetoDe(p)).desfoques, novo = depois.at(-1); t.conferir(`${nome}: marcar depois da troca de cena não descobre o de antes`, depois.length === antes.length + 1 && JSON.stringify(depois.find((d) => d.id === 'd1').paradas) === JSON.stringify(antes[0].paradas) && novo.motivo === 'placa' && novo.segue && perto1(novo.s, 14), JSON.stringify(novo))
  await abrirGerar(); const m = await aviso.evaluateAll((x) => x.map((e) => e.dataset.semBorrao)); t.conferir(`${nome}: a marca nova resolve só o aviso dela`, m.join() === 'perdeu,limite,saiu', m.join()); await p.keyboard.press('Escape'); await fechar(p)
  // "Está certo": o alvo saiu e não volta
  const q = await t.editor({ largura, altura, dedo, rota: '/destaq-cut/exemplo?cenario=destaq-borrao-paradas' }), r = q.locator('[data-recado="saiu"]'); await r.waitFor()
  if (dedo) { await r.getByRole('button').tap(); await t.foto(q, `paradas-balao-${largura}`); await q.getByRole('dialog').getByRole('button', { name: 'Está certo' }).tap() } else await r.getByRole('button', { name: 'Está certo' }).click()
  await r.waitFor({ state: 'detached' }); await q.reload(); await q.waitForSelector('.dc-grade'); await q.locator('[data-recado="perdeu"]').waitFor(); await q.waitForTimeout(300); t.conferir(`${nome}: "Está certo" some, e fica lembrado`, !(await r.count()))
  // em Gerar ele continua, como conferido, sem alarme; o toque leva ao ponto
  await tocar(q.locator('[data-gerar] > button')); const g = q.getByRole('region', { name: 'O que vai no vídeo' }), certa = g.getByRole('button', { name: /Já conferido/ }); await certa.waitFor({ timeout: 4000 }).catch(() => {}); t.conferir(`${nome}: conferida: continua em "O que vai no vídeo", sem alarme`, await certa.count() === 1 && /^ProteçãoBorrão na placa, até sair da imagem\. Já conferido0:08$/.test(await certa.textContent()) && !(await g.locator('[data-sem-borrao="saiu"]').count()) && await g.locator('[data-sem-borrao]').count() === 3, await g.textContent())
  await certa.scrollIntoViewIfNeeded(); await t.foto(q, `paradas-conferida-${largura}`); if (dedo) t.conferir(`${nome}: conferida: 44 px`, (await certa.boundingBox()).height >= 43.5); await tocar(certa); await q.waitForTimeout(300); t.conferir(`${nome}: conferida: o toque leva ao ponto`, perto1((await eu(q)).o, 8), (await eu(q)).o); await fechar(q)
})

const perdeuAlvo = [[1366, 688, ''], [390, 844, ''], [360, 640, ''], [844, 390, ''], [1093, 534, '']].map(([largura, altura]) => async () => {      // o alvo sumiu: a tela diz, leva ao ponto e marca de novo dali
  const dedo = largura < 900, p = await t.editor({ largura, altura, dedo, rota: '/destaq-cut/exemplo?cenario=destaq-borrao' }), nome = `${largura}x${altura}`, r = p.locator('[data-recado="perdeu"]')
  await r.waitFor({ timeout: 9000 }); await t.foto(p, `perdeu-${largura}`); const d = (await projetoDe(p)).desfoques[0]
  if (largura === 1093) { const n = (await projetoDe(p)).rev; await mudar(p, [{ op: 'desfoque.inserir', video: 'V1', inicio: d.fim, fim: d.fim + 4, motivo: 'rosto', x: 0.1, y: 0.1, w: 0.2, h: 0.1 }]); await p.waitForTimeout(500); t.conferir('outro borrão por perto não esconde o aviso', await r.isVisible() && (await projetoDe(p)).rev > n); await p.keyboard.press('Escape'); await mudar(p, [{ op: 'desfoque.apagar', id: (await projetoDe(p)).desfoques[1].id }]); await p.waitForTimeout(400) }
  if (dedo) { await r.getByRole('button').tap(); await p.getByRole('dialog').getByText('A placa fica SEM borrão a partir de 0:06.').waitFor(); await p.getByRole('dialog').getByRole('button', { name: 'Marcar' }).tap() }
  else { t.conferir(`${nome}: diz o que ficou sem borrão e de onde em diante`, await r.getByText('A placa fica SEM borrão a partir de 0:06.').isVisible()); await r.getByRole('button', { name: 'Marcar' }).click() }
  await p.locator('.dc-marca').waitFor(); const e = await eu(p), m = await marca(p), u = d.quadros.at(-1); await t.foto(p, `remarcar-${largura}`)
  t.conferir(`${nome}: leva ao ponto onde ele sumiu, com a caixa de antes`, Math.abs(e.o - d.fim) < 0.05 && perto(m, { x: u[1], y: u[2], w: u[3], h: u[4] }) && !(await vazando(p)).length, `${e.o} de ${d.fim}`)
  t.conferir(`${nome}: não pergunta de novo o que é`, !(await p.locator('[data-barra-marcar] [role="radio"]').count()) && await p.getByText('Cubra a placa com a caixa. O mesmo borrão volta a andar junto.').isVisible())
  await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), certo = a.ops; window.__ops = []; a.ops = (...x) => { window.__ops.push(...x[1].ops); return certo(...x) } }); await p.locator('.dc-marca').focus(); for (let k = 0; k < 5; k++) await p.keyboard.press('ArrowDown'); const nova = await marca(p)
  await p.getByRole('button', { name: 'Borrar aqui' }).click(); await r.waitFor({ state: 'detached', timeout: 5000 }); await p.waitForTimeout(400); const ds = (await projetoDe(p)).desfoques, [op] = await p.evaluate(() => window.__ops)
  t.conferir(`${nome}: muda o mesmo borrão, dali, e o aviso some`, ds.length === 1 && ds[0].id === d.id && Math.abs(ds[0].s - d.fim) < 0.05 && ds[0].motivo === d.motivo && ds[0].estado !== 'perdeu' && Math.abs(ds[0].y - nova.y) < 0.01, JSON.stringify(ds.map((x) => [x.id, x.s, x.y, x.estado])))
  t.conferir(`${nome}: vai um pedido só, com o ponto e a área`, op.op === 'desfoque.mudar' && op.id === d.id && typeof op.s === 'number' && !!(op.area_no_quadro ?? (op.w > 0)) && !('motivo' in op) && (await p.evaluate(() => window.__ops.length)) === 1, JSON.stringify(op))
  await p.waitForFunction(async (id) => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.desfoques.find((x) => x.id === id).estado === 'pronto', d.id, { timeout: 9000 }); t.conferir(`${nome}: depois ele segue até o fim, sem perder outra vez`, !(await r.count()))
  // sem ter perdido: o mesmo botão nos ajustes, para acertar uma caixa que ficou fora do lugar
  const b = p.getByRole('button', { name: 'Marcar de novo' }); await b.waitFor({ timeout: 5000 }); await b.scrollIntoViewIfNeeded(); await t.foto(p, `ajuste-remarcar-${largura}`); t.conferir(`${nome}: "Marcar de novo" nos ajustes cabe`, !(await vazando(p)).length && (!dedo || (await b.boundingBox()).height >= 44)); const s0 = (await eu(p)).o
  await b.click(); await p.locator('.dc-marca').waitFor(); t.conferir(`${nome}: marca de novo ali mesmo, sem sair do ponto`, Math.abs((await eu(p)).o - s0) < 0.05); await p.keyboard.press('Escape'); await p.locator('.dc-marca').waitFor({ state: 'detached' }); await fechar(p)
})

const moverTelas = [[1093, 534], [390, 844], [360, 640], [844, 390]].map(([largura, altura]) => async () => {
  const dedo = largura < 900, p = await abrirDeitada({ largura, altura, dedo }), nome = `${largura}x${altura}`, cabe = async (n) => { const v = await vazando(p), bs = await p.locator('[data-barra-marcar] button').evaluateAll((l) => l.map((b) => { const r = b.getBoundingClientRect(); return [Math.round(r.height), Math.round(r.bottom), Math.round(r.right)] })); return [!v.length && bs.length === n && bs.every(([h, b, d]) => b <= altura && d <= largura && (!dedo || h >= 44)), JSON.stringify(bs) + v.join(' ')] }
  await p.evaluate(() => window.dispatchEvent(new Event('destaq:mover-imagem'))); await p.locator('[data-mover]').waitFor(); await p.waitForTimeout(500); await t.foto(p, `mover-${largura}`); const r0 = await recorte(p), c = await cabe(3)
  t.conferir(`${nome}: mover a imagem cabe`, c[0] && r0.f[0] >= 0 && r0.f[1] >= 0 && r0.f[0] + r0.f[2] <= largura + 1 && r0.f[2] >= Math.min(330, largura * 0.6), `filme ${r0.f.map(Math.round)} ${c[1]}`)
  if (dedo) {
    const [X, Y, W, H] = r0.f, cdp = await p.context().newCDPSession(p), toque = (type, ...ps) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: ps.map(([x, y], id) => ({ x, y, id })) }), x = X + W / 2, y = Y + H / 2
    await toque('touchStart', [x, y]); for (let k = 1; k <= 6; k++) await toque('touchMove', [x - (k / 6) * 0.15 * W, y]); await toque('touchEnd'); await p.waitForTimeout(150); const r1 = await recorte(p); t.conferir(`${nome}: o dedo leva o recorte`, Math.abs(r0.x - r1.x - 0.15) < 0.02, JSON.stringify(r1))
    await toque('touchStart', [x - 30, y], [x + 30, y]); for (let k = 1; k <= 6; k++) await toque('touchMove', [x - 30 - k * 5, y], [x + 30 + k * 5, y]); await toque('touchEnd'); await p.waitForTimeout(150); const r2 = await recorte(p); t.conferir(`${nome}: dois dedos aproximam`, Math.abs(r2.w / r1.w - 0.5) < 0.06, `${(r2.w / r1.w).toFixed(2)}`)
  }
  await p.getByRole('button', { name: 'Pronto', exact: true }).click(); await p.waitForTimeout(400); t.conferir(`${nome}: voltou ao editor`, !(await p.locator('[data-barra-marcar]').count()) && !(await vazando(p)).length)
  await mudar(p, [{ op: 'efeito.inserir', tipo: 'zoom', video: 'V1', inicio: 2, fim: 5, intensidade: 'forte', x_pct: 30, y_pct: 30 }]); await p.evaluate(() => window.dispatchEvent(new Event('destaq:mirar-zoom'))); await p.locator('[data-mirar]').waitFor(); await p.waitForTimeout(200); await t.foto(p, `mirar-${largura}`); const z = await cabe(2); t.conferir(`${nome}: escolher o ponto cabe`, z[0], z[1]); await fechar(p)
})

const textos = async () => {      // os textos da seção 14: só o que o canal protege, o tempo que falta, e o momento sem a prévia
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo' })
  const r = await p.evaluate(async () => { const { textoProvisoria: f, faltaPrevia: g, tempoQueFalta: h } = await import('/src/pages/destaq/previa/avisos.ts'), on = (...l) => ['placa', 'bipe'].map((id) => ({ id, ligada: l.includes(id) })), v = (id) => ({ id, dur: 60 }), b = (estado, falta_s) => ({ base: { estado }, falta_s }); return [f(on(), false), f(on('placa'), true), f(on('bipe'), false), g([v('a'), v('b')], { a: b('fazendo', 720), b: b('ok') }), g([v('a'), v('b')], { a: b('fazendo', 60), b: b('fila', null) }), g([v('a')], { a: b('fila', null) }), h(720), h(20)] })
  t.conferir('prévia provisória: cita só o que o canal protege, mais o telefone falado', r[0] === 'Prévia provisória: o telefone falado ainda aparece aqui. No vídeo pronto sai protegido.' && r[1] === 'Prévia provisória: a placa e o telefone falado ainda aparecem aqui. No vídeo pronto saem protegidos. O enquadramento ainda vai se ajustar.' && r[2] === 'Prévia provisória: o palavrão e o telefone falado ainda aparecem aqui. No vídeo pronto saem protegidos.', r.slice(0, 3).join(' | '))
  t.conferir('quanto falta: soma a fila, e null = ainda não dá para dizer', r[3] === 720 && r[4] === 120 && r[5] === null && r[6] === 'uns 12 min' && r[7] === 'menos de 1 min', r.slice(3).join(' | '))
  await p.evaluate(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'), certo = apiDestaq.estado; window.__j = {}; apiDestaq.estado = async (...a) => { const r = await certo(...a); if (r.janela) Object.assign(r.janela, window.__j); return r }; window.__j = { estado: 'fazendo', progresso: 0.1, mensagem: 'Preparando este pedaço primeiro: uns 2 min.' } })
  await p.getByRole('button', { name: 'Ver este momento' }).click(); t.conferir('momento sem a prévia pronta: diz quanto leva, com Cancelar', await p.getByText('Preparando este pedaço primeiro: uns 2 min.').waitFor({ timeout: 6000 }).then(() => true, () => false) && await p.locator('[data-barra-previa]').getByRole('button', { name: 'Cancelar' }).isVisible()); await t.foto(p, 'momento-sem-previa')
  await p.evaluate(() => { window.__j = { estado: 'erro', mensagem: '' } }); t.conferir('momento que deu erro: diz e oferece de novo', await p.getByText('Não consegui preparar este momento. Tente de novo.').waitFor({ timeout: 6000 }).then(() => true, () => false) && await p.locator('[data-momento]').getByRole('button', { name: 'Tentar de novo' }).isVisible()); await t.foto(p, 'momento-erro')
  await p.evaluate(() => { window.__j = {} }); await p.locator('[data-momento]').getByRole('button', { name: 'Tentar de novo' }).click(); t.conferir('momento: tentar de novo faz de novo', await p.locator('[data-momento="sem_video"], [data-momento="pronta"]').waitFor({ timeout: 9000 }).then(() => true, () => false)); await fechar(p)
}

const seloDeitado = async () => {      // com o vídeo deitado o aviso não tem lado: vai para a barra e não tapa nada
  for (const [largura, altura] of [[1366, 688], [1093, 534], [390, 844], [844, 390]]) {
    const p = await t.editor({ largura, altura, dedo: largura < 900, rota: '/destaq-cut/exemplo?cenario=destaq-horizontal' }), nome = `${largura}x${altura} deitado`
    await p.evaluate(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'), certo = apiDestaq.estado; apiDestaq.estado = async (...a) => { const r = await certo(...a); r.preparo.V1 = { ...r.preparo.V1, original: { url: '/teste-midia/V1.mp4' }, base: { estado: 'fila', url: null } }; return r }; window.dispatchEvent(new Event('focus')) }); await comImagem(p)
    const b = p.locator('[data-barra-previa] [data-faixa]'); await b.waitFor({ timeout: 5000 }); const tapa = await p.evaluate(() => { const q = document.querySelector('.dc-quadro').getBoundingClientRect(); return [...document.querySelectorAll('.dc-recados > *')].some((e) => { const r = e.getBoundingClientRect(); return r.width && r.right > q.left && r.left < q.right && r.bottom > q.top && r.top < q.bottom }) }); await b.getByRole('button').click(); await p.waitForTimeout(200); await t.foto(p, `selo-deitado-${largura}`)
    t.conferir(`${nome}: a prévia provisória mora na barra, sem tapar o vídeo`, !tapa && (largura < 900 || /^Prévia provisória: \d+%/.test((await b.locator('button').innerText()).trim())) && await p.getByRole('dialog').getByText(/Prévia provisória: a placa, o palavrão e o telefone falado/).isVisible() && !(await vazando(p)).length); await fechar(p)
    const q = await t.editor({ largura, altura, dedo: largura < 900, rota: ROTA + '&base=inteira&cenario=destaq-preparando' }); await comImagem(q); await q.locator('[data-recado="fonte"]').waitFor(); await t.foto(q, `selo-${largura}`)
    t.conferir(`${largura}x${altura} em pé: o selo fica ao lado do vídeo`, await q.evaluate(() => { const v = document.querySelector('.dc-quadro').getBoundingClientRect(), r = document.querySelector('[data-recado="fonte"]').getBoundingClientRect(); return r.right <= v.left + 1 && r.left >= 0 })); await fechar(q)
  }
}

const falhou = async () => {      // o som que não abriu uma vez toca na próxima
  const p = await t.editor()
  await p.waitForFunction(() => window.__previa)
  await p.evaluate(() => {
    const certo = window.fetch, start = AudioBufferSourceNode.prototype.start; let faltam = 1; window.__sons = 0
    window.fetch = (u, ...a) => (String(u).startsWith('data:audio') && faltam-- > 0 ? Promise.reject(new TypeError('caiu')) : certo(u, ...a))
    AudioBufferSourceNode.prototype.start = function (...a) { window.__sons++; return start.apply(this, a) }
  })
  const ouvir = async () => { await p.evaluate(() => { window.__sons = 0; window.__previa.ir(14); window.__previa.tocar() }); await p.waitForTimeout(2600); await p.evaluate(() => window.__previa.pausar()); return p.evaluate(() => window.__sons) }
  const a = await ouvir(); await p.waitForTimeout(500); const b = await ouvir()
  t.conferir('som que falhou uma vez volta a tocar', b === 1, `${a} e ${b}`)
  await fechar(p)
}

const fontes = async () => {      // de onde vem cada pedaço: partes prontas da base, original no resto; e o vídeo que só tem som
  const p = await t.editor({ rota: '/destaq-cut/exemplo?midia=/teste-midia/mudo-&base=video&cenario=destaq-preparando' })
  const r = await p.evaluate(async () => {
    const { fontesDoVideo, pedacosDaPrevia } = await import('/src/pages/destaq/previa/pedacos.ts')
    const pr = { base: { estado: 'fazendo', url: null, partes: [{ de: 10, ate: 20, url: 'b' }] }, original: { url: 'o' }, som: { url: 's' } }
    const f = (o) => pedacosDaPrevia([{ video: 'V1', trecho: 't1', ini: 5, fim: 25, vel: 2, montado: 0, em: 0, dur: 10, parado: false }], { V1: fontesDoVideo(pr, o) }, [])
    return [f({ original: true, ruins: new Map() }), f({ original: false, ruins: new Map() })].map((l) => l.map((x) => `${x.url || '-'}/${x.som || '-'}@${x.desloc}:${x.inicio}-${x.fim}=${x.final}`).join(' '))
  })
  t.conferir('partes da base e original', r[0] === 'o/-@0:5-10=0 b/s@10:10-20=2.5 o/-@0:20-25=7.5' && r[1] === '-/s@0:5-10=0 b/s@10:10-20=2.5 -/s@0:20-25=7.5', r.join(' | '))
  await p.locator('[data-recado="fonte"]').getByText(/^O navegador não abre esta filmagem\. A prévia (chega em (uns \d+ min|menos de 1 min)|está sendo preparada); enquanto isso, dá para cortar pela fala e pelas miniaturas\.$/).waitFor({ timeout: 15000 })
  await p.keyboard.press(' '); await p.waitForTimeout(1200)
  const s = await p.evaluate(() => { const x = window.__previa, c = x.canais.find((q) => q.v === x.videoAtivo); return { t: x.tempo, a: c.som?.currentTime ?? -1, andando: c.som ? !c.som.paused : false } })
  t.conferir('sem imagem, o som do original toca junto da amostra', s.andando && Math.abs(s.a - s.t) < 0.15, JSON.stringify(s))
  await fechar(p)
}

const telas = [[1366, 688, 'brasa'], [1920, 1000, 'painel'], [1093, 534, 'grafite'], [390, 844, 'faixa'], [360, 640, 'brasa']].map(([largura, altura, tema]) => async () => {
  for (const h of [360, 1920].includes(largura) && !process.env.FOTOS ? [false] : [false, true]) {
    const p = await t.editor({ largura, altura, tema, dedo: largura < 500, rota: '/destaq-cut/exemplo' + (h ? '?cenario=destaq-horizontal' : '') })
    await p.waitForSelector('.dc-palco canvas', { state: 'attached', timeout: 20000 }); await ir(p, 5.8); await p.waitForTimeout(500)
    const v = await vazando(p)
    t.conferir(`${largura}x${altura}${h ? ' deitado' : ''}: nada vaza`, !v.length, v.slice(0, 3).join(' · '))
    await t.foto(p, `previa-${largura}${h ? '-h' : ''}`)
    if (largura === 390 && !h) { await p.getByRole('button', { name: 'Mais opções da prévia' }).click(); await p.waitForTimeout(300); await t.foto(p, 'previa-390-mais') }
    await fechar(p)
  }
})

const gasto = async () => {
  for (const [nome, rota] of [['com vídeo', ROTA + '&base=inteira'], ['projeto longo, sem vídeo', '/destaq-cut/exemplo?cenario=destaq-longo']]) {
    const p = await t.editor({ rota })
    await p.waitForSelector('.dc-palco canvas', { state: 'attached', timeout: 20000 }); await p.waitForTimeout(1500)
    const cdp = await p.context().newCDPSession(p)
    await cdp.send('Performance.enable', { timeDomain: 'threadTicks' }); await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 })      // processador, e não relógio: outro teste ao lado não conta
    const ler = async () => { const m = Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map((x) => [x.name, x.value])); return [m.TaskDuration, m.ScriptDuration, m.LayoutDuration + m.RecalcStyleDuration, await p.evaluate(() => { window.__q ??= 0; return window.__q })] }
    await p.evaluate(() => { window.__q = 0; window.__previa.aoQuadro(() => window.__q++); window.__previa.tocar() }); await p.waitForTimeout(500)
    const a = await ler(); await p.waitForTimeout(5000); const b = await ler()
    const n = b[3] - a[3], ms = (k) => (((b[k] - a[k]) * 1000) / n).toFixed(1)
    t.conferir(`gasto por quadro, ${nome} (processador 4x mais lento)`, Number(ms(0)) < 33, `${ms(0)} ms no total, ${ms(1)} de código, ${ms(2)} de desenho da página; ${(n / 5).toFixed(0)} avisos/s`)
    await fechar(p)
  }
}

const so = (process.env.SO || '').split(',').filter(Boolean)
const blocos = { cortes, som, partes, partesChegando, velocidade, picotado, volumes, sozinho, troca, arrastar, cancelar, ateOFim, apontar, dedo, momento, ruim, efeitos, numeros, misturas, marcar, borrao, falhou, fontes, mover, moverBase, mirar, marcarTipos, textos, seloDeitado, perdeuAlvo: () => emParalelo(perdeuAlvo, 2), paradas: () => emParalelo(paradas, 2), moverTelas: () => emParalelo(moverTelas, 2), marcarTelas: () => emParalelo(marcarTelas, 2), telas: () => emParalelo(telas, 3) }
// o que mede tempo roda sozinho; o resto, dois a dois
if (process.env.FOTOS) await emParalelo(telas, 2)
else if (so.length) for (const x of so) await (x === 'gasto' ? gasto : blocos[x])()
else {
  await cortes(); await som(); await partes(); await partesChegando(); await velocidade(); await picotado(); await volumes()
  await emParalelo([sozinho, troca, arrastar, cancelar, ateOFim, apontar, dedo, momento, ruim, efeitos, numeros, misturas, marcar, borrao, falhou, fontes, mover, moverBase, mirar, marcarTipos, textos, seloDeitado, ...perdeuAlvo, ...paradas, ...moverTelas, ...marcarTelas, ...telas], 3)
  if (process.env.MEDIR) await gasto()
}
if (!process.env.MIDIA_TESTE) fs.rmSync(pasta, { recursive: true, force: true })
await t.fim()

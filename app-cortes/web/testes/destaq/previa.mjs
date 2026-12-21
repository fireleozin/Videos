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
// como o HEVC num navegador que não o conhece: abre, tem som e não tem imagem
fs.copyFileSync(path.join(pasta, 'V1.m4a'), path.join(pasta, 'mudo-V1.mp4'))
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
  const p = await t.editor({ rota: ROTA + '&cenario=destaq-limpo' })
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

const som = async () => {      // base sem som + voz à parte: emendas sem buraco nem estalo, e o som junto da imagem
  const p = await t.editor({ rota: ROTA + '&base=1&cenario=destaq-limpo' })
  await comImagem(p)
  // cortes de períodos inteiros do 440 Hz (0,025 s = 11 voltas): a onda continua exata, qualquer degrau é da emenda
  await mudar(p, [[2, 5], [6, 8.5], [9, 12]].map(([inicio, fim]) => ({ op: 'trecho.cortar', video: 'V1', inicio, fim })))
  await mudar(p, [{ op: 'volume.definir', video: 'V1', inicio: 13, fim: 14, ganho_db: -60 }])
  await p.evaluate(async () => {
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
  await p.getByRole('button', { name: /^Tocar/ }).click()
  await p.waitForFunction(() => window.__previa.tempo > 5.45, null, { timeout: 15000 })
  await p.keyboard.press('k')
  const r = await p.evaluate(() => {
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
  const e = await eu(p)
  t.conferir('som: tocou a voz da base', r.alto > 0.02, `esperas nas emendas: ${JSON.stringify(e.emendas)} ms`)
  // o "sem som" pedido de 13 a 14 s ocupa 1 s; os outros buracos seriam das emendas
  t.conferir('som: só fica mudo onde foi pedido', r.maior >= 850 && r.maior <= 1150, `${r.maior} ms sem som a partir de ${r.onde.toFixed(2)} s do vídeo`)
  t.conferir('som: sem estalo nas emendas', r.estalos === 0, r.estalos ? r.onde_estalo.join(' ') : `3 emendas em ${r.segundos.toFixed(1)} s`)
  t.conferir('som: junto da imagem', r.mediana <= 60, `mediana ${r.mediana?.toFixed(0)} ms, 95% até ${r.p95?.toFixed(0)} ms (${r.n} leituras)`)
  await fechar(p)
}

const velocidade = async () => {      // 8x sem som, congelar que põe tempo a mais
  const p = await t.editor({ rota: ROTA + '&base=1&cenario=destaq-limpo' })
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
  const p = await t.editor({ rota: ROTA + '&base=1&cenario=destaq-preparando' })
  await comImagem(p)
  t.conferir('original com o aviso da placa', (await numero(p)).fonte === 'original' && await p.getByText('Aqui a placa ainda aparece').isVisible())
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
  t.conferir('o aviso da placa some', !(await p.getByText('Aqui a placa ainda aparece').count()) && (await numero(p)).fonte === 'base')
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
  await fechar(p)
}

const momento = async () => {
  const p = await t.editor({ rota: ROTA })
  await comImagem(p)
  await p.getByRole('button', { name: 'Ver este momento' }).click()
  await p.getByText(/Preparando 10 segundos de verdade/).waitFor({ timeout: 5000 }); await t.foto(p, 'previa-momento-fazendo')
  await p.locator('[data-momento="pronta"]').waitFor({ timeout: 12000 }); await p.waitForTimeout(500)
  t.conferir('ver este momento toca o de verdade', await p.getByText('De verdade').isVisible() && await p.evaluate(() => !document.querySelector('[data-momento] video').paused))
  await t.foto(p, 'previa-momento')
  await p.getByRole('button', { name: 'Voltar' }).click()
  t.conferir('voltar fecha o momento', !(await p.locator('[data-momento]').count()))
  await p.getByRole('button', { name: 'Tela cheia' }).click(); await p.waitForTimeout(400); await t.foto(p, 'previa-cheia')
  const r = await p.locator('.dc-previa').boundingBox()
  t.conferir('tela cheia ocupa a janela', r.width >= 1366 && r.x === 0, JSON.stringify(r)); await p.getByRole('button', { name: /Sair da tela cheia/ }).click()
  await fechar(p)
}

const ruim = async () => {      // o navegador não abre o arquivo: miniatura, e o relógio anda
  const p = await t.editor({ rota: '/destaq-cut/exemplo?midia=/teste-midia/nao-existe-&cenario=destaq-preparando' })
  await p.getByText('Este navegador não abre a filmagem').waitFor({ timeout: 15000 })
  await p.keyboard.press(' '); await p.waitForTimeout(700)
  t.conferir('sem abrir o arquivo, o tempo anda sobre a amostra', (await eu(p)).t > 0.3 && !(await eu(p)).imagem)
  await t.foto(p, 'previa-amostra')
  await fechar(p)
}

const efeitos = async () => {      // zoom, raiva, "To be continued", meme com som e música, no exemplo sem vídeo
  const p = await t.editor({ rota: ROTA + '&cenario=destaq-limpo' })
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
    await mudar(p, [{ op: 'musica.inserir', faixa, nome: 'x', video: 'V1', inicio: 20, fim: 40, comeco: 0, volume: 'alto', ajuste: 0 }]); await ir(p, 21); await p.keyboard.press('k'); await p.waitForTimeout(1500)
    const n = await p.evaluate(() => window.__nivel()); await p.keyboard.press('k'); t.conferir('a música toca', n > 0.002, n.toFixed(4))
  }
  await fechar(p)
}

const fontes = async () => {      // de onde vem cada pedaço: partes prontas da base, original no resto; e o vídeo que só tem som
  const p = await t.editor({ rota: '/destaq-cut/exemplo?midia=/teste-midia/mudo-&cenario=destaq-preparando' })
  const r = await p.evaluate(async () => {
    const { fontesDoVideo, pedacosDaPrevia } = await import('/src/pages/destaq/previa/pedacos.ts')
    const pr = { base: { estado: 'fazendo', url: null, partes: [{ de: 10, ate: 20, url: 'b' }] }, original: { url: 'o' }, som: { url: 's' } }
    const f = (o) => pedacosDaPrevia([{ video: 'V1', trecho: 't1', ini: 5, fim: 25, vel: 2, montado: 0, em: 0, dur: 10, parado: false }], { V1: fontesDoVideo(pr, o) }, [])
    return [f({ original: true, ruins: new Map() }), f({ original: false, ruins: new Map() })].map((l) => l.map((x) => `${x.url || '-'}/${x.som || '-'}@${x.desloc}:${x.inicio}-${x.fim}=${x.final}`).join(' '))
  })
  t.conferir('partes da base e original', r[0] === 'o/-@0:5-10=0 b/s@10:10-20=2.5 o/-@0:20-25=7.5' && r[1] === '-/s@0:5-10=0 b/s@10:10-20=2.5 -/s@0:20-25=7.5', r.join(' | '))
  await p.getByText('Este navegador não abre a filmagem').waitFor({ timeout: 15000 })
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
  for (const [nome, rota] of [['com vídeo', ROTA + '&base=1'], ['projeto longo, sem vídeo', '/destaq-cut/exemplo?cenario=destaq-longo']]) {
    const p = await t.editor({ rota })
    await p.waitForSelector('.dc-palco canvas', { state: 'attached', timeout: 20000 }); await p.waitForTimeout(1500)
    const cdp = await p.context().newCDPSession(p)
    await cdp.send('Performance.enable'); await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 })
    const ler = async () => { const m = Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map((x) => [x.name, x.value])); return [m.TaskDuration, m.ScriptDuration, m.LayoutDuration + m.RecalcStyleDuration, await p.evaluate(() => { window.__q ??= 0; return window.__q })] }
    await p.evaluate(() => { window.__q = 0; window.__previa.aoQuadro(() => window.__q++); window.__previa.tocar() }); await p.waitForTimeout(500)
    const a = await ler(); await p.waitForTimeout(5000); const b = await ler()
    const n = b[3] - a[3], ms = (k) => (((b[k] - a[k]) * 1000) / n).toFixed(1)
    t.conferir(`gasto por quadro, ${nome} (processador 4x mais lento)`, Number(ms(0)) < 33, `${ms(0)} ms no total, ${ms(1)} de código, ${ms(2)} de desenho da página; ${(n / 5).toFixed(0)} avisos/s`)
    await fechar(p)
  }
}

const so = (process.env.SO || '').split(',').filter(Boolean)
const blocos = { cortes, som, velocidade, troca, arrastar, dedo, momento, ruim, efeitos, fontes }
// o que mede tempo roda sozinho; o resto, dois a dois
if (process.env.FOTOS) await emParalelo(telas, 2)
else if (so.length) for (const x of so) await (x === 'gasto' ? gasto : blocos[x])()
else {
  await cortes(); await som(); await velocidade()
  await emParalelo([troca, arrastar, dedo, momento, ruim, efeitos, fontes, ...telas], 3)
  if (process.env.MEDIR) await gasto()
}
if (!process.env.MIDIA_TESTE) fs.rmSync(pasta, { recursive: true, force: true })
await t.fim()

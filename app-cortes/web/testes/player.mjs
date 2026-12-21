// Teste do player ao vivo no navegador, com vídeo e legenda inventados. Uso: npm run teste:player
// Precisa do FFmpeg no PATH e do Playwright (global, ou o caminho em PLAYWRIGHT). Não usa o motor nem a internet.
//
// Cada quadro da base traz o próprio número em blocos (tempo da ORIGEM) e cada evento do .ass desenha o número do quadro
// do vídeo MONTADO. Um print pega os dois juntos: dá para saber se a legenda está no tempo certo e se apareceu algum
// pedaço cortado.
import { execFileSync, execSync } from 'node:child_process'
import fs from 'node:fs'
import { createRequire } from 'node:module'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

const raiz = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const FPS = 30, L = 270, A = 480, BITS = 9
const CORTES = [[0.5, 2.0], [3.0, 4.2], [4.9, 6.4], [2.2, 3.1], [9.0, 10.5]]      // o quarto volta no tempo
let falhas = 0
const conferir = (nome, certo, detalhe = '') => { if (!certo) falhas++; console.log(`${certo ? 'ok   ' : 'FALHA'} ${nome}${detalhe ? ' | ' + detalhe : ''}`) }

function playwright() {
  const lugares = [process.env.PLAYWRIGHT, raiz + '/', execSync('npm root -g').toString().trim() + '/'].filter(Boolean)
  for (const x of lugares) { try { return createRequire(x)('playwright') } catch { /* tenta o próximo */ } }
  console.error('Playwright não encontrado. Instale com: npm i -g playwright'); process.exit(2)
}

// ------------------------------------------------------------------ mídia e legenda inventadas
const pasta = fs.mkdtempSync(path.join(os.tmpdir(), 'player-'))
const base = path.join(pasta, 'base.mp4')
const bloco = (b) => 9 + b * 28
const caixas = Array.from({ length: BITS }, (_, b) => `drawbox=x=${bloco(b)}:y=8:w=22:h=24:color=white:t=fill:enable='gt(bitand(n,${1 << b}),0)'`)
execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', `testsrc2=s=${L}x${A}:r=${FPS}:d=12`, '-f', 'lavfi', '-i', 'sine=frequency=440:duration=12',
  '-vf', [`drawbox=x=0:y=0:w=${L}:h=40:color=black:t=fill`, ...caixas].join(','), '-c:v', 'libx264', '-preset', 'veryfast', '-g', '15',
  '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-movflags', '+faststart', base])
const hora = (n) => { const c = Math.floor((n * 100) / FPS); return `0:${String(Math.floor(c / 6000)).padStart(2, '0')}:${String(Math.floor(c / 100) % 60).padStart(2, '0')}.${String(c % 100).padStart(2, '0')}` }
const total = CORTES.reduce((s, [i, f]) => s + f - i, 0)
const quadros = Array.from({ length: Math.ceil(total * FPS) + 1 }, (_, n) => n)
const cabeca = `[Script Info]\nScriptType: v4.00+\nPlayResX: ${L}\nPlayResY: ${A}\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\nStyle: D,Inter Black,30,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n`
const ass = cabeca + [`Dialogue: 0,0:00:00.00,0:01:00.00,D,,0,0,0,,{\\pos(0,0)\\p1\\1c&H000000&}m 0 60 l ${L} 60 ${L} 100 0 100`,
  ...quadros.map((n) => [n, Array.from({ length: BITS }, (_, b) => ((n >> b) & 1 ? `m ${bloco(b)} 68 l ${bloco(b) + 22} 68 ${bloco(b) + 22} 92 ${bloco(b)} 92` : '')).filter(Boolean).join(' ')])
    .filter(([, d]) => d).map(([n, d]) => `Dialogue: 1,${hora(n)},${hora(n + 1)},D,,0,0,0,,{\\pos(0,0)\\p1}${d}`),
  'Dialogue: 2,0:00:01.00,0:00:02.00,D,,0,0,0,,{\\an5\\pos(135,300)\\c&H8AE53E&}R$ 300 {\\alpha&HFF&}escondida'].join('\n') + '\n'

// ------------------------------------------------------------------ servidor (o vite de desenvolvimento) e navegador
const servidor = await createServer({
  root: raiz, configFile: path.join(raiz, 'vite.config.ts'), logLevel: 'error',
  // sem vigiar arquivos: alguém salvando um arquivo no meio recarregaria a página do teste
  cacheDir: path.join(raiz, 'node_modules', '.vite-testes', 'player'), server: { port: 5199, hmr: false, watch: null },
  plugins: [{
    name: 'base-do-teste',
    configureServer: (s) => { s.middlewares.use('/teste-base.mp4', (req, res) => {
      const tam = fs.statSync(base).size, m = /bytes=(\d+)-(\d*)/.exec(req.headers.range ?? '')
      const de = m ? Number(m[1]) : 0, ate = m && m[2] ? Number(m[2]) : tam - 1
      res.writeHead(m ? 206 : 200, { 'content-type': 'video/mp4', 'accept-ranges': 'bytes', 'content-length': ate - de + 1, ...(m ? { 'content-range': `bytes ${de}-${ate}/${tam}` } : {}) })
      fs.createReadStream(base, { start: de, end: ate }).pipe(res)
    }) },
  }],
})
await servidor.listen()
const URL_PAGINA = servidor.resolvedUrls.local[0] + 'testes/player.html'
const navegador = await playwright().chromium.launch({ channel: process.env.CANAL || 'chromium', args: ['--autoplay-policy=no-user-gesture-required'] })

async function abrir(antes) {
  const p = await navegador.newPage({ viewport: { width: L, height: A } })
  await antes?.(p)
  await p.goto(URL_PAGINA)
  await p.waitForFunction(() => document.title === 'pronta', null, { timeout: 60000 })
  await p.evaluate((x) => window.prova.montar(x), { ass, fontes: ['/api/fontes/Inter-Black.otf'], largura: L, altura: A, pedacos: CORTES.map(([inicio, fim]) => ({ url: '/teste-base.mp4', inicio, fim })) })
  await p.waitForFunction(() => window.prova.avisos.length > 0, null, { timeout: 60000 })
  return p
}
/** lê os dois números de um print: { origem, montado } em quadros */
async function numeros(p) {
  const png = (await p.screenshot({ clip: { x: 0, y: 0, width: L, height: 100 } })).toString('base64')
  return p.evaluate(async ([png, BITS]) => {
    const im = await createImageBitmap(await (await fetch('data:image/png;base64,' + png)).blob())
    const c = new OffscreenCanvas(im.width, im.height).getContext('2d'); c.drawImage(im, 0, 0)
    const ler = (y) => { let n = 0; for (let b = 0; b < BITS; b++) if (c.getImageData(9 + b * 28 + 11, y, 1, 1).data[1] > 125) n |= 1 << b; return n }
    return { origem: ler(20), montado: ler(80) }
  }, [png, BITS])
}
const pedacos = CORTES.reduce((l, [i, f]) => [...l, { i, f, m: l.length ? l[l.length - 1].m + l[l.length - 1].f - l[l.length - 1].i : 0 }], [])

try {
  let p = await abrir()
  conferir('a libass abriu', (await p.evaluate(() => window.prova.avisos))[0] === 'abriu')

  for (const t of [0, 1.2, 1.55, 3.0, 4.5, 5.5]) {
    await p.evaluate((x) => window.prova.ir(x), t)
    await p.waitForTimeout(700)
    const n = await numeros(p), k = pedacos.findIndex((x) => t < x.m + x.f - x.i), esperado = (pedacos[k].i + t - pedacos[k].m) * FPS
    conferir(`parado em ${t} s`, Math.abs(n.origem - esperado) <= 1.01 && Math.abs(n.montado - t * FPS) <= 1.01, `imagem ${n.origem} (${esperado.toFixed(1)}), legenda ${n.montado} (${(t * FPS).toFixed(1)})`)
  }

  await p.evaluate(() => window.prova.ir(0)); await p.waitForTimeout(700)
  await p.evaluate(() => window.prova.tocar())
  const atrasos = []; let passou = 0      // passou: quantos quadros além de um corte algum print mostrou
  for (;;) {
    const n = await numeros(p), s = n.origem / FPS
    if (!(await p.evaluate(() => window.prova.estado().tocando))) break
    const k = pedacos.map((x, j) => (s >= x.i - 1 / FPS - 0.001 && s < x.f ? j : -1)).filter((j) => j >= 0)
    if (!k.length) { passou = Math.max(passou, Math.min(...pedacos.map((x) => (s < x.i ? x.i - s : s - x.f) * FPS + 1))); continue }
    atrasos.push(Math.min(...k.map((j) => Math.abs(n.montado - (pedacos[j].m + s - pedacos[j].i) * FPS))))
  }
  const e = await p.evaluate(() => window.prova.estado())
  atrasos.sort((a, b) => a - b)
  conferir('tocou até o fim', !e.erro && Math.abs(e.tempo - total) < 0.05, `${e.tempo.toFixed(2)} de ${total.toFixed(2)} s`)
  conferir('passou por todas as emendas', e.emendas.length === CORTES.length - 1, JSON.stringify(e.emendas))
  // com o PC livre dá 0; com o processador cheio o navegador atrasa a troca em 1 ou 2 quadros
  conferir('nada do que foi cortado aparece', passou <= 2.01, `até ${passou.toFixed(1)} quadro(s) além do corte em ${atrasos.length} prints`)
  conferir('legenda junto da imagem', atrasos[atrasos.length >> 1] <= 2, `diferença mediana ${atrasos[atrasos.length >> 1]?.toFixed(1)} quadro(s), pior ${atrasos[atrasos.length - 1]?.toFixed(1)}`)
  await p.close()

  // (com ?url é só o módulo do vite que diz o endereço; o arquivo mesmo é pedido sem nada depois do nome)
  p = await abrir((x) => x.route((u) => u.pathname.endsWith('.wasm') && !u.search, (r) => r.fulfill({ status: 404, body: '' })))
  await p.evaluate(() => window.prova.ir(1.5)); await p.waitForTimeout(500)
  const queda = await p.evaluate(() => ({ aviso: window.prova.avisos[0], textos: [...document.querySelectorAll('[data-legenda-simples]')].map((x) => x.textContent) }))
  conferir('sem o wasm entra a legenda simples', queda.aviso.startsWith('falhou') && queda.textos.some((x) => x.includes('R$ 300')), JSON.stringify(queda))
} finally {
  await navegador.close()
  await servidor.close()
  fs.rmSync(pasta, { recursive: true, force: true })
}
console.log(falhas ? `${falhas} falha(s)` : 'tudo certo')
process.exit(falhas ? 1 : 0)

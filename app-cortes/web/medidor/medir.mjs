// Medidor de contraste: abre todas as telas e janelas do app (cenas.mjs, no modo de exemplo) e mede letra, ícone e campo nas
// 4 cores e nos 2 fundos. Rode depois de juntar funções novas; ele termina com erro (1) se achar algo ilegível ou roxo.
//
//   npx vite build --outDir <pasta>                          (na pasta web; ou use o web/dist da versão)
//   node web/medidor/medir.mjs --dist <pasta>                mede tudo (uns 3 a 5 minutos)
//   node web/medidor/medir.mjs --endereco http://127.0.0.1:5173      usa o "npm run dev:mock" que já está aberto
//   ... --so hoje,editor-*                                   só algumas cenas      --fundo claro   --cor faixa,brasa
//   ... --prints <pasta>                                     guarda também a imagem de cada uma    --larg 1920   --paralelo 4
//   ... --mouse                                              como fica com o mouse em cima (de tudo ao mesmo tempo). No escuro o
//        mínimo aí é 4,1: o vermelho do botão Apagar fica entre 4,1 e 4,4 desde antes do fundo claro
//
// Precisa do Playwright com o Chromium, que não vem no app: instale fora do projeto (npm i playwright && npx playwright install
// chromium) e diga onde em PLAYWRIGHT_PASTA=<pasta que tem o node_modules>. Só o modo de exemplo é aberto e nada sai para a internet.
import fs from 'node:fs'
import http from 'node:http'
import path from 'node:path'
import { createRequire } from 'node:module'
import { fileURLToPath } from 'node:url'
import { cenas } from './cenas.mjs'
import { medirNaPagina } from './contraste.mjs'

const AQUI = path.dirname(fileURLToPath(import.meta.url)), APP = path.resolve(AQUI, '../..')
const op = (nome, padrao = '') => { const i = process.argv.indexOf('--' + nome); return i > 0 ? process.argv[i + 1] : padrao }
const CORES = op('cor', 'faixa,painel,grafite,brasa').split(','), FUNDOS = op('fundo', 'escuro,claro').split(',')
const LARG = Number(op('larg', 1366)), PRINTS = op('prints'), MOUSE = process.argv.includes('--mouse')
const escolhidas = op('so') ? op('so').split(',') : null
const lista = cenas.filter((c) => !escolhidas || escolhidas.some((x) => (x.endsWith('*') ? c.n.startsWith(x.slice(0, -1)) : c.n === x)))

function acharPlaywright() {
  for (const pasta of [process.env.PLAYWRIGHT_PASTA, path.join(AQUI, '..'), '/opt/node-tools']) {
    try { if (pasta) return createRequire(path.join(pasta, 'x.js'))('playwright') } catch { /* tenta a próxima */ }
  }
  console.error('Falta o Playwright. Veja no começo deste arquivo como instalar fora do projeto e use PLAYWRIGHT_PASTA.'); process.exit(2)
}

/** Serve a tela pronta (qualquer endereço volta para o index.html) e as fontes das legendas. */
function servir(dist) {
  const tipos = { '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.html': 'text/html; charset=utf-8', '.woff2': 'font/woff2', '.woff': 'font/woff', '.ttf': 'font/ttf', '.png': 'image/png', '.webm': 'video/webm', '.mp4': 'video/mp4', '.wasm': 'application/wasm' }
  if (!fs.existsSync(path.join(dist, 'index.html'))) { console.error('Não achei a tela pronta em ' + dist); process.exit(2) }
  return new Promise((ok) => {
    const s = http.createServer((req, res) => {
      const u = decodeURIComponent(req.url.split('?')[0])
      let f = u.startsWith('/api/fontes/') ? path.join(APP, 'fontes', path.basename(u)) : path.join(dist, path.normalize('/' + u))
      if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) { if (u.startsWith('/api/')) { res.writeHead(404); return res.end() } f = path.join(dist, 'index.html') }
      res.writeHead(200, { 'content-type': tipos[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(res)
    }).listen(0, '127.0.0.1', () => ok({ endereco: `http://127.0.0.1:${s.address().port}`, fechar: () => s.close() }))
  })
}

/** Abre uma cena com o relógio parado e o acaso fixo: dá sempre a mesma tela. */
async function abrir(navegador, endereco, cena, cor, fundo) {
  const alt = cena.alt || 1800
  const ctx = await navegador.newContext({ viewport: { width: LARG, height: alt }, timezoneId: 'America/Sao_Paulo', locale: 'pt-BR', reducedMotion: 'reduce' })
  await ctx.route((u) => u.hostname !== '127.0.0.1' && u.hostname !== 'localhost' && /^https?:$/.test(u.protocol), (r) => r.abort())
  const p = await ctx.newPage(); p.setDefaultTimeout(8000)
  const erros = []; p.on('pageerror', (e) => erros.push('erro na tela: ' + String(e).slice(0, 160)))
  await p.addInitScript(({ novidades, versaoNova }) => {
    try {
      if (!novidades) localStorage.setItem('estudio:novidades-vistas', '"999.0.0"')
      if (!versaoNova) localStorage.setItem('atualizacao-dispensada', '1.7.2|2026-12-21')
    } catch { /* sem armazenamento */ }
    let s = 12345; Math.random = () => { s = (s * 16807) % 2147483647; return (s - 1) / 2147483646 }
  }, cena)
  const hoje = new Date('2026-12-21T14:30:00-03:00')
  await p.clock.install({ time: hoje }); await p.clock.pauseAt(new Date(hoje.getTime() + 1000))
  const andar = async (n = 10) => { for (let i = 0; i < n; i++) { await p.clock.runFor(200); await p.waitForTimeout(10) } }
  try {
    await p.goto(`${endereco}${cena.r}?mock=1${cena.boasVindas ? '' : '&boasvindas=0'}&tema=${cor}&fundo=${fundo}${cena.q ? '&' + cena.q : ''}`)
    await andar(18); if (cena.a) await cena.a(p, andar)
  } catch (e) { erros.push('não consegui montar a cena: ' + String(e).split('\n')[0].slice(0, 200)) }
  await p.evaluate(() => document.fonts.ready); await p.mouse.move(2, 2)
  for (let i = 0; i < 2 && !cena.alt; i++) {        // página inteira: quem rola é o <main>
    const h = await p.evaluate(() => { const m = document.getElementById('conteudo'); return m ? Math.ceil(m.scrollHeight + innerHeight - m.clientHeight) : innerHeight })
    await p.setViewportSize({ width: LARG, height: Math.min(9000, Math.max(900, h)) }); await andar(3)
  }
  await andar(3)
  return { ctx, p, erros }
}
// sem transição (no meio da troca de cor apareceriam falsos erros) e com tudo respondendo ao "o que está neste ponto?"
const PARADO = '*,*::before,*::after{transition:none!important;animation:none!important} *{pointer-events:auto!important}'

/** O mouse "em cima" de tudo de uma vez: pega a letra que some só quando se passa o mouse no botão. */
async function mouseEmTudo(p) {
  const c = await p.context().newCDPSession(p)
  await c.send('DOM.enable'); await c.send('CSS.enable')
  const { root } = await c.send('DOM.getDocument', { depth: 0 })
  const { nodeIds } = await c.send('DOM.querySelectorAll', { nodeId: root.nodeId, selector: 'body *' })
  await Promise.all(nodeIds.map((nodeId) => c.send('CSS.forcePseudoState', { nodeId, forcedPseudoClasses: ['hover'] }).catch(() => { /* saiu da tela */ })))
}

const { chromium } = acharPlaywright()
const local = op('endereco') ? { endereco: op('endereco').replace(/\/$/, ''), fechar() {} } : await servir(path.resolve(op('dist', path.join(AQUI, '../dist'))))
const navegador = await chromium.launch({ args: ['--disable-background-networking', '--no-first-run'] })
if (PRINTS) fs.mkdirSync(PRINTS, { recursive: true })
const total = { letras: 0, icones: 0, campos: 0 }, fora = {}, falhas = new Map(), quebradas = []
const fila = [...lista]
let feitas = 0
async function trabalhar() {
  for (let cena = fila.shift(); cena; cena = fila.shift()) {
    // para medir basta abrir uma vez e trocar os dois atributos; para o print, cada combinação abre do zero
    const combinacoes = FUNDOS.flatMap((f) => CORES.map((c) => [c, f]))
    for (const grupo of PRINTS ? combinacoes.map((x) => [x]) : [combinacoes]) {
      const { ctx, p, erros } = await abrir(navegador, local.endereco, cena, ...grupo[0])
      if (erros.length) quebradas.push(`${cena.n}: ${erros.join(' | ')}`)
      if (PRINTS) await p.screenshot({ path: path.join(PRINTS, `${grupo[0].join('-')}-${cena.n}.png`), animations: 'disabled', caret: 'hide' })
      await p.addStyleTag({ content: PARADO })
      if (MOUSE) await mouseEmTudo(p)
      for (const [cor, fundo] of grupo) {
        await p.evaluate(([c, f]) => { document.documentElement.dataset.tema = c; document.documentElement.dataset.fundo = f }, [cor, fundo])
        const r = await p.evaluate(medirNaPagina, MOUSE && fundo === 'escuro' ? 4.1 : 4.5)
        for (const k of Object.keys(total)) total[k] += r[k]
        for (const [k, n] of Object.entries(r.fora)) fora[k] = (fora[k] || 0) + n
        for (const x of r.falhas) {
          const chave = `${fundo}/${cor}  ${x.chave}`, f = falhas.get(chave) || { vezes: 0, onde: new Set(), exemplos: new Set() }
          f.vezes += x.vezes; f.onde.add(cena.n); x.exemplos.forEach((e) => f.exemplos.size < 3 && f.exemplos.add(e)); falhas.set(chave, f)
        }
      }
      await ctx.close()
    }
    feitas++; if (process.stderr.isTTY || !(feitas % 20)) process.stderr.write(`${feitas} de ${lista.length} cenas${process.stderr.isTTY ? '\r' : '\n'}`)
  }
}
await Promise.all(Array.from({ length: Number(op('paralelo', 4)) }, trabalhar))
await navegador.close(); local.fechar()

for (const [chave, f] of [...falhas].sort()) console.log(`${chave}  ${f.vezes}x  em ${[...f.onde].slice(0, 6).join(', ')}${f.onde.size > 6 ? ` e mais ${f.onde.size - 6}` : ''}  ex.: ${[...f.exemplos].map((e) => `"${e}"`).join(' ')}`)
quebradas.forEach((q) => console.log('CENA QUEBRADA  ' + q))
console.log(`\n${lista.length} cenas × ${CORES.length} cores × ${FUNDOS.length} fundos: ${total.letras} letras, ${total.icones} ícones e ${total.campos} bordas de campo medidos.`)
console.log('Fora da conta: ' + (Object.entries(fora).map(([k, n]) => `${n} ${k}`).join('; ') || 'nada'))
console.log(falhas.size || quebradas.length ? `REPROVADO: ${falhas.size} pares abaixo do mínimo, ${quebradas.length} cenas quebradas.` : 'APROVADO: nenhum par abaixo do mínimo e nada roxo.')
process.exit(falhas.size || quebradas.length ? 1 : 0)

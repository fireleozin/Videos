// Base dos testes de navegador do Destaq Cut: sobe o vite no modo de exemplo e abre o Chromium. Não usa o motor.
// Uso nos testes:  const t = await iniciar('nome'); const p = await t.pagina({ largura: 1366, altura: 688, rota: '/destaq-cut/exemplo' })
// PASTA=/caminho guarda as fotos de tela (padrão: não guarda). PORTA fixa a porta.
import { execSync } from 'node:child_process'
import fs from 'node:fs'
import { createRequire } from 'node:module'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

export const raizWeb = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
export function playwright() {
  for (const x of [process.env.PLAYWRIGHT, raizWeb + '/', execSync('npm root -g').toString().trim() + '/'].filter(Boolean)) {
    try { return createRequire(x)('playwright') } catch { /* tenta o próximo */ }
  }
  console.error('Playwright não encontrado. Instale com: npm i -g playwright'); process.exit(2)
}

export async function iniciar(nome, { midia } = {}) {
  let falhas = 0
  const conferir = (oque, certo, detalhe = '') => { if (!certo) falhas++; console.log(`${certo ? 'ok   ' : 'FALHA'} ${oque}${detalhe !== '' ? ' | ' + detalhe : ''}`) }
  const servidor = await createServer({
    root: raizWeb, configFile: path.join(raizWeb, 'vite.config.ts'), mode: 'mock', logLevel: 'error',
    cacheDir: path.join(raizWeb, 'node_modules', '.vite-testes', nome),
    server: { port: Number(process.env.PORTA) || 5300 + Math.floor(Math.random() * 400), hmr: false, watch: null },
    plugins: midia ? [{
      name: 'midia-do-teste',
      configureServer: (s) => { s.middlewares.use('/teste-midia/', (req, res) => {
        const arq = path.join(midia, path.basename(decodeURIComponent((req.url ?? '').split('?')[0])))
        if (!fs.existsSync(arq)) { res.statusCode = 404; res.end(); return }
        const tam = fs.statSync(arq).size, m = /bytes=(\d+)-(\d*)/.exec(req.headers.range ?? '')
        const de = m ? Number(m[1]) : 0, ate = m && m[2] ? Number(m[2]) : tam - 1
        res.writeHead(m ? 206 : 200, { 'content-type': arq.endsWith('.m4a') ? 'audio/mp4' : 'video/mp4', 'accept-ranges': 'bytes', 'content-length': ate - de + 1, ...(m ? { 'content-range': `bytes ${de}-${ate}/${tam}` } : {}) })
        fs.createReadStream(arq, { start: de, end: ate }).pipe(res)
      }) },
    }] : [],
  })
  await servidor.listen()
  const base = servidor.resolvedUrls.local[0].replace(/\/$/, '')
  const navegador = await playwright().chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] })
  const erros = []
  async function pagina({ largura = 1366, altura = 688, rota = '/destaq-cut/exemplo', tema = 'brasa', dedo = false, contexto, escala = 1 } = {}) {
    const ctx = contexto ?? await navegador.newContext({ viewport: { width: largura, height: altura }, hasTouch: dedo, isMobile: dedo, deviceScaleFactor: escala })
    await ctx.addInitScript((x) => {
      try {
        localStorage.setItem('atualizacao-dispensada', `1.7.2|${new Date().toISOString().slice(0, 10)}`)      // nem a de versão nova
        localStorage.setItem('estudio:novidades-vistas', '"99.9.9"')      // a janela de novidades não abre por cima do teste
        if (!localStorage.getItem('tema_interface')) localStorage.setItem('tema_interface', x)
      } catch { /* sem armazenamento */ }
    }, tema)
    const p = await ctx.newPage()
    p.on('pageerror', (e) => erros.push(`${rota}: ${e.message}`))
    p.on('console', (m) => { if (m.type() === 'error' && !/favicon|ERR_|Failed to load resource/.test(m.text())) erros.push(`${rota}: ${m.text().slice(0, 300)}`) })
    await p.goto(base + rota, { waitUntil: 'domcontentloaded' })
    // o tema do modo de exemplo vem da configuração: troca depois de abrir
    await p.waitForTimeout(700)
    await p.evaluate((x) => { document.documentElement.dataset.tema = x }, tema)
    return p
  }
  const editor = async (o = {}) => { const p = await pagina(o); await p.waitForSelector('.dc-grade', { timeout: 60000 }); await fecharJanelas(p); return p }
  const foto = async (p, arq) => { if (process.env.PASTA) { fs.mkdirSync(process.env.PASTA, { recursive: true }); await p.screenshot({ path: path.join(process.env.PASTA, `${arq}.png`) }) } }
  async function fim() {
    conferir('sem erro no console', erros.length === 0, [...new Set(erros)].slice(0, 4).join(' || '))
    await navegador.close(); await servidor.close()
    console.log(falhas ? `${falhas} falha(s)` : 'tudo certo')
    process.exit(falhas ? 1 : 0)
  }
  return { base, navegador, pagina, editor, foto, conferir, erros, fim }
}
/** Boas-vindas e novidades do app aparecem na primeira vez: fecha para o teste seguir. */
export async function fecharJanelas(p) {
  for (let k = 0; k < 4; k++) {
    if (!(await p.locator('[role="dialog"][aria-modal="true"]').count())) return
    await p.keyboard.press('Escape'); await p.waitForTimeout(200)
  }
}
/** Nada pode rolar para o lado nem ficar cortado fora da janela. */
export const vazando = (p) => p.evaluate(() => {
  const L = document.documentElement.clientWidth, out = []
  if (document.documentElement.scrollWidth > L + 1) out.push(`página com ${document.documentElement.scrollWidth}px`)
  for (const el of document.querySelectorAll('button, input, textarea, [role="tab"]')) {
    const r = el.getBoundingClientRect()
    if (!r.width || !r.height || el.closest('[data-rolagem], [hidden], .sr-only, .overflow-x-auto, [aria-hidden="true"]')) continue
    if (el.closest('.fixed')) continue
    if (r.right > L + 1 || r.left < -1) out.push(`${el.tagName} "${(el.getAttribute('aria-label') || el.textContent || '').trim().slice(0, 30)}" ${Math.round(r.left)}..${Math.round(r.right)}`)
  }
  return out
})
/** Roda os blocos do teste ao mesmo tempo, no máximo `n` por vez (cada um abre a própria página). */
export async function emParalelo(blocos, n = 3) {
  const fila = [...blocos]
  await Promise.all(Array.from({ length: n }, async () => { while (fila.length) await fila.shift()() }))
}

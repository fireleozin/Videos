const { chromium } = require('/opt/node22/lib/node_modules/playwright')
const base = 'file:///home/user/wt/rascunho/tela/linha/saida/index.html'
const THR = Number(process.argv[2] || 4), REP = Number(process.argv[3] || 3)
const PAL = process.argv[4] || '600', IT = process.argv[5] || '60'
const med = (v) => { const s = [...v].sort((a, b) => a - b); return s[Math.floor(s.length / 2)] }
;(async () => {
  const b = await chromium.launch({ args: ['--disable-background-networking', '--disable-component-update'] })
  const res = {}
  for (let r = 0; r < REP; r++) for (const modo of (process.argv[6] || 'nossa,lib,libsem').split(',')) {
    const p = await (await b.newContext({ viewport: { width: 1366, height: 768 } })).newPage()
    const erros = []; p.on('pageerror', (e) => erros.push(e.message))
    const c = await p.context().newCDPSession(p)
    await c.send('Performance.enable')
    await c.send('Emulation.setCPUThrottlingRate', { rate: THR })
    await p.goto(`${base}?modo=${modo}&palavras=${PAL}&itens=${IT}`)
    await p.waitForFunction(() => window.__montou)
    const met = async () => { const m = await c.send('Performance.getMetrics'); const o = {}; for (const x of m.metrics) o[x.name] = x.value; return o }
    const o = (res[modo] ??= { montar: [], nos: [], tique: [], tiqueP95: [], tiqueR: [], rolar: [], rolarP95: [], rolarR: [], arrastar: [], arrastarP95: [], arrastarR: [], zoom: [], erros: [] })
    o.montar.push(await p.evaluate(() => window.__montou))
    o.nos.push(await p.evaluate(() => document.querySelectorAll('*').length))
    const laco = async (corpo, n) => {
      await p.evaluate(() => { window.__renders = 0 })
      const a = await met()
      const iv = await p.evaluate(async ([corpo, n]) => {
        const f = new Function('i', corpo)
        const iv = []
        let ant = await new Promise(requestAnimationFrame)
        for (let i = 0; i < n; i++) { f(i); const t = await new Promise(requestAnimationFrame); iv.push(t - ant); ant = t }
        return iv
      }, [corpo, n])
      const d = await met()
      const rend = await p.evaluate(() => window.__renders)
      iv.sort((x, y) => x - y)
      return { ms: ((d.TaskDuration - a.TaskDuration) * 1000) / n, p95: iv[Math.floor(n * 0.95)], r: rend / n }
    }
    const t = await laco('window.tique(10 + i / 60)', 90)
    o.tique.push(t.ms); o.tiqueP95.push(t.p95); o.tiqueR.push(t.r)
    const s = await laco('window.rolar(i * 40)', 90)
    o.rolar.push(s.ms); o.rolarP95.push(s.p95); o.rolarR.push(s.r)
    await p.evaluate(() => window.rolar(0)); await p.waitForTimeout(200)
    // arrastar o primeiro texto (t0) com o mouse de verdade
    const alvo = p.locator('[data-id="t0"]').first()
    const cx = await alvo.boundingBox()
    if (cx) {
      const y = cx.y + cx.height / 2, x = cx.x + Math.min(cx.width / 2, 30)
      await p.mouse.move(x, y); await p.mouse.down()
      await p.evaluate(() => { window.__iv = []; let a = performance.now(); window.__par = false; const l = () => { const n = performance.now(); window.__iv.push(n - a); a = n; if (!window.__par) requestAnimationFrame(l) }; requestAnimationFrame(l); window.__renders = 0 })
      const a = await met()
      for (let i = 1; i <= 60; i++) await p.mouse.move(x + i * 4, y)
      const d = await met()
      const iv = await p.evaluate(() => { window.__par = true; return [window.__iv.sort((x, y) => x - y), window.__renders] })
      await p.mouse.up(); await p.waitForTimeout(100)
      o.arrastar.push(((d.TaskDuration - a.TaskDuration) * 1000) / 60); o.arrastarP95.push(iv[0][Math.floor(iv[0].length * 0.95)]); o.arrastarR.push(iv[1] / 60)
    } else o.erros.push('sem t0')
    const z = await p.evaluate(async () => {
      const v = []
      for (const k of [20, 80, 40, 60]) { const a = performance.now(); window.zoom(k); await new Promise(requestAnimationFrame); await new Promise(requestAnimationFrame); v.push(performance.now() - a) }
      return v.sort((x, y) => x - y)[2]
    })
    o.zoom.push(z)
    if (erros.length) o.erros.push(...erros.slice(0, 2))
    if (r === 0) await p.screenshot({ path: `/home/user/wt/rascunho/tela/linha/saida/${modo}.png`, clip: { x: 0, y: 0, width: 1366, height: 330 } })
    await p.context().close()
  }
  await b.close()
  console.log(`CPU ${THR}x mais lenta, ${PAL} palavras, ${IT} itens, ${REP} repeticoes (medianas)`)
  for (const [m, o] of Object.entries(res)) {
    const f = (k) => o[k].length ? med(o[k]).toFixed(1) : '-'
    console.log(m.padEnd(7), `montar ${f('montar')} ms | nos ${f('nos')} | tocar ${f('tique')} ms/quadro (p95 ${f('tiqueP95')}, renders ${f('tiqueR')}) | rolar ${f('rolar')} ms (p95 ${f('rolarP95')}, renders ${f('rolarR')}) | arrastar ${f('arrastar')} ms (p95 ${f('arrastarP95')}, renders ${f('arrastarR')}) | zoom ${f('zoom')} ms`, o.erros.length ? o.erros : '')
  }
})()

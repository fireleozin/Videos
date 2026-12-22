// confere se o canvas aceita rgb(var(--x) / 1), que e o que cor() de lib/tema.ts devolve
const { chromium } = require('/opt/node22/lib/node_modules/playwright')
;(async () => {
  const b = await chromium.launch({ args: ['--disable-background-networking', '--disable-component-update'] })
  const p = await b.newPage()
  await p.setContent('<style>:root{--tl-fala: 76 76 82}</style><canvas id=c width=4 height=4></canvas><svg width=4 height=4><rect id=r width=4 height=4 fill="rgb(var(--tl-fala) / 1)"/></svg>')
  console.log(JSON.stringify(await p.evaluate(() => {
    const g = document.getElementById('c').getContext('2d')
    const px = () => Array.from(g.getImageData(0, 0, 1, 1).data)
    g.fillStyle = '#ff0000'; g.fillStyle = 'rgb(var(--tl-fala) / 1)'; g.fillRect(0, 0, 4, 4)
    const comVar = { fillStyle: g.fillStyle, px: px() }
    const v = getComputedStyle(document.documentElement).getPropertyValue('--tl-fala').trim()
    g.fillStyle = `rgb(${v} / 1)`; g.fillRect(0, 0, 4, 4)
    return { comVar, comComputado: { v, fillStyle: g.fillStyle, px: px() }, svg: getComputedStyle(document.getElementById('r')).fill }
  }), null, 1))
  await b.close()
})()

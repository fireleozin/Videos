// A casca do editor nas quatro larguras e nos quatro temas: nada vaza, o menu vira ícones, a lista abre no celular.
import { emParalelo, iniciar, vazando, fecharJanelas } from './comum.mjs'
const t = await iniciar('casca')
await emParalelo([
...[[1366, 688], [1920, 1000], [1093, 534], [390, 844], [360, 640]].map(([largura, altura]) => async () => {
  const p = await t.editor({ largura, altura, dedo: largura < 500 })
  const v = await vazando(p)
  t.conferir(`${largura}x${altura}: nada vaza`, !v.length, v.slice(0, 4).join(' · '))
  const c = await p.evaluate(() => Object.fromEntries(['topo', 'painel', 'video', 'chat', 'linha'].map((x) => { const r = document.querySelector(`.dc-${x}`)?.getBoundingClientRect(); return [x, r ? `${Math.round(r.width)}x${Math.round(r.height)}` : '-'] })))
  const q = await p.evaluate(() => { const r = document.querySelector('.dc-quadro').getBoundingClientRect(); return [r.width, r.height, r.width / r.height] })
  t.conferir(`${largura}x${altura}: prévia 9:16`, Math.abs(q[2] - 0.5625) < 0.01 && q[1] > 150, `${JSON.stringify(c)} prévia ${q.slice(0, 2).map(Math.round)}`)
  await t.foto(p, `casca-${largura}`)
  await p.context().close()
}),
async () => { const p = await t.editor({ largura: 1366, altura: 688, rota: '/destaq-cut/exemplo?cenario=destaq-horizontal' })
  const q = await p.evaluate(() => { const r = document.querySelector('.dc-quadro').getBoundingClientRect(); return r.width / r.height })
  t.conferir('prévia 16:9', Math.abs(q - 1.7778) < 0.01, q); await p.context().close() },
async () => { const p = await t.pagina({ largura: 390, altura: 844, rota: '/destaq-cut', dedo: true }); await fecharJanelas(p)
  t.conferir('lista em 390 px: nada vaza', !(await vazando(p)).length, (await vazando(p)).slice(0, 3).join(' · '))
  await p.getByRole('button', { name: 'Abrir o menu' }).click()
  t.conferir('gaveta do menu abre', await p.getByRole('dialog', { name: 'Menu' }).isVisible())
  await p.keyboard.press('Escape'); t.conferir('Esc fecha a gaveta', !(await p.getByRole('dialog', { name: 'Menu' }).count())); await p.context().close() },
async () => { const p = await t.pagina({ rota: '/lotes' }); t.conferir('outras telas continuam com o menu largo', await p.locator('aside').first().evaluate((e) => e.clientWidth >= 230)); await p.context().close() },
async () => { // desfazer, refazer, atalhos e app fechado
  const p = await t.editor()
  await p.locator('.dc-quadro').click(); await p.waitForTimeout(300)
  await p.keyboard.press('s'); await p.waitForTimeout(600)
  const n = () => p.evaluate(() => document.querySelector('[id="dc-aba-pedidos"]').textContent)
  const antes = await n(); await p.keyboard.press('Control+z'); await p.waitForTimeout(600)
  t.conferir('S divide e Ctrl+Z desfaz', antes !== await n(), `${antes} -> ${await n()}`)
  await p.keyboard.press('Control+y'); await p.waitForTimeout(600); t.conferir('Ctrl+Y refaz', antes === await n(), await n())
  await p.evaluate(() => { window.__destaq.offline = true }); await p.keyboard.press('ArrowRight'); await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('s'); await p.waitForTimeout(700)
  t.conferir('app fechado: guarda', await p.getByText('1 guardada').isVisible())
  await p.evaluate(() => { window.__destaq.offline = false }); await p.waitForTimeout(3500)
  t.conferir('app voltou: entra sozinha', !(await p.getByText('1 guardada').count())); await p.context().close() },
], 3)
await t.fim()

// A linha do tempo: arrastar, aparar, cortar e devolver, teclado, dedo, zoom, tela pequena e desempenho com CPU 4x mais lenta.
import { emParalelo, iniciar, vazando } from './comum.mjs'
import { montarEdl, pedacosFinais, janelaFinal } from '../../src/lib/destaq/edl.ts'
import { recuar, apararNarracao, apararPara, baseArrasto, empilhar, limitesAparar, moverPara, palavrasNaLinha, pontaDoPedaco, blocos as blocosDe } from '../../src/pages/destaq/linha/tempo.ts'
const so = process.env.SO?.split(',')
const t = await iniciar('linha')
{ // as contas, sem navegador
  const V = (id, dur) => ({ id, nome: id, dur, fps: 30, w: 1080, h: 1920, tem_audio: true })
  const proj = (x) => ({ videos: [V('V1', 20), V('V2', 10)], trechos: [{ id: 't1', video: 'V1', inicio: 0, fim: 20 }, { id: 't2', video: 'V2', inicio: 0, fim: 10 }], itens: [], riscos: [], pausas: { jeito: 'manter', velocidade: 3, minimo_s: 0.7, excecoes: [] }, musicas: [], legenda: { trocas: [], esconder: [] }, ...x })
  const it = (o) => ({ id: 'i1', faixa: 'texto', tipo: 'texto', video: 'V1', inicio: 4, fim: 6, ligado: true, por: 'mao', ...o })
  const base = (p, i) => { const e = montarEdl(p), ps = pedacosFinais(e), j = janelaFinal(e, i); return baseArrasto(p, null, e, ps, i, j[0], j[1]) }
  const perto = (a, b, tol = 0.04) => Math.abs(a - b) <= tol, d = (z) => JSON.stringify(z)
  let i = it(), p = proj({ itens: [i] }), z = base(p, i), m = moverPara(z, 18.6)
  t.conferir('perto do fim do vídeo encosta, sem encolher', perto(m.inicio, 18) && perto(m.fim, 20), d(m))
  m = moverPara(z, 19.4); t.conferir('passou da metade: vai inteiro para o próximo', m.video === 'V2' && perto(m.inicio, 0) && perto(m.fim, 2), d(m))
  p = proj({ itens: [i], trechos: [{ id: 't1', video: 'V1', inicio: 0, fim: 10 }, { id: 't3', video: 'V1', inicio: 15, fim: 20 }, { id: 't2', video: 'V2', inicio: 0, fim: 10 }] })
  m = moverPara(base(p, i), 9); t.conferir('não fica com um pé de cada lado de um corte grande', perto(m.fim - m.inicio, 2), d(m))
  p = proj({ itens: [i], trechos: [{ id: 't1', video: 'V1', inicio: 0, fim: 20 }, { id: 't9', video: 'V1', inicio: 4, fim: 8 }] })
  m = moverPara(base(p, i), 21); t.conferir('em cima de um pedaço copiado diz qual é', m.trecho === 't9' && perto(m.inicio, 5), d(m))
  i = it({ faixa: 'efeito', tipo: 'velocidade', inicio: 4, fim: 8, velocidade: 0.5 }); p = proj({ itens: [i] }); z = base(p, i)
  m = moverPara(z, z.a + 3); t.conferir('câmera lenta: anda o que foi pedido e dura o mesmo', perto(m.inicio, 7) && perto(m.fim, 11), d(m))
  m = apararPara(z, z.a, z.a + (8 + 2) * z.k - 0); t.conferir('câmera lenta: 2 s a mais na linha são 1 s de vídeo', perto(m.fim, 9), d(m)); t.conferir('limite de aparar é o vídeo', perto(limitesAparar(z)[1], 20))
  i = it({ faixa: 'efeito', tipo: 'congelar', acrescenta: true, inicio: 5, fim: 6.5 }); p = proj({ itens: [i] }); z = base(p, i)
  m = moverPara(z, z.a + 2); t.conferir('congelar que põe tempo: muda de lugar e dura o mesmo', perto(m.fim - m.inicio, 1.5) && perto(m.inicio, z.a + 2, 0.1), d(m))
  const e = empilhar([1, 1, 1, 1, 1].map((a, k) => ({ chave: `c${k}`, a, b: a + 2 })).concat({ chave: 'x', a: 9, b: 10 })); t.conferir('empilha até 3', e.filas === 3 && e.sobras.length === 1 && e.sobras[0].chaves.length === 2 && e.itens.find((x) => x.chave === 'x').fila === 0)
  p = proj({ trechos: [{ id: 't1', video: 'V1', inicio: 2, fim: 10 }, { id: 't3', video: 'V1', inicio: 12, fim: 20 }] })
  const ed = montarEdl(p), bs = blocosDe(pedacosFinais(ed))
  t.conferir('ponta não passa do pedaço vizinho', pontaDoPedaco(p, ed, bs[0], 'fim', bs[0].b + 9).valor === 12 && pontaDoPedaco(p, ed, bs[0], 'ini', -9).valor === 0 && perto(pontaDoPedaco(p, ed, bs[1], 'ini', bs[1].a + 1).valor, 13))
  { // pôr perto do fim: recua para caber inteiro
    const e1 = montarEdl(proj({})), e2 = montarEdl(proj({ trechos: [{ id: 't1', video: 'V1', inicio: 0, fim: 1 }, { id: 't2', video: 'V2', inicio: 0, fim: 10 }] }))
    let r = recuar(e1, { video: 'V2', inicio: 9.98 }, 2.5); t.conferir('no fim do vídeo recua o começo', r?.video === 'V2' && perto(r.inicio, 7.5) && perto(r.fim, 10), d(r))
    r = recuar(e1, { video: 'V1', inicio: 20 }, 2); t.conferir('no fim de um pedaço não vai para o seguinte', r?.video === 'V1' && perto(r.inicio, 18), d(r))
    r = recuar(e2, { video: 'V1', inicio: 0.8 }, 2.5); t.conferir('pedaço menor que o item: fica com o pedaço todo', r?.video === 'V1' && r.inicio === 0 && perto(r.fim, 1), d(r))
    t.conferir('onde cabe não mexe', recuar(e1, { video: 'V1', inicio: 17.5 }, 2.5) === null)
  }
  { // narração: aparar no tempo final
    const na = (o) => it({ faixa: 'midia', tipo: 'midia', midia: 'som', papel: 'narracao', linha: 6, comeco: 1, dur: 10, inicio: 0, fim: 10, ...o }), igual = (x, y) => Object.keys(y).every((k) => perto(x[k], y[k], 0.002)) && Object.keys(x).length === Object.keys(y).length
    const e1 = montarEdl(proj({})); let r = apararNarracao(e1, na(), 'ini', 8.5)
    t.conferir('narração: aparar o começo muda a entrada, o ponto da gravação e a duração', igual(r, { linha: 8.5, comeco: 3.5, dur: 7.5 }), d(r))
    r = apararNarracao(e1, na(), 'ini', 2); t.conferir('narração: o começo só volta até o começo da gravação', igual(r, { linha: 5, comeco: 0, dur: 11 }), d(r))
    r = apararNarracao(e1, na(), 'fim', 12); t.conferir('narração: aparar o fim muda só a duração', igual(r, { dur: 6 }), d(r))
    r = [apararNarracao(e1, na(), 'fim', 28), apararNarracao(e1, na(), 'fim', 28, 14), apararNarracao(e1, na({ linha: 25 }), 'fim', 99, 60)]; t.conferir('narração: o fim estica até o fim do arquivo ou do vídeo', igual(r[0], { dur: 10 }) && igual(r[1], { dur: 13 }) && igual(r[2], { dur: 5 }), d(r))
    r = apararNarracao(e1, na(), 'fim', 0); t.conferir('narração: não fica menor que 0,2 s', igual(r, { dur: 0.2 }), d(r))
    const e2 = montarEdl(proj({ itens: [it({ faixa: 'efeito', tipo: 'velocidade', inicio: 0, fim: 10, velocidade: 2 })] })), n2 = na({ comeco: 0 }); r = apararNarracao(e2, n2, 'ini', 4)       // entra em 3 s do final; 1 s final = 2 s do montado
    t.conferir('narração sobre cena 2x: apara em tempo normal', igual(r, { linha: 8, comeco: 1, dur: 9 }), d(r))
  }
  const fala = { V1: { estado: 'ok', ate_s: 20, pausas: [], frases: [{ ini: 1, fim: 5, palavras: [[1, 1.4, 'tres', 1], [1.5, 2, 'sentos', 1], [4, 4.4, 'bora', 1]] }] } }
  p = proj({ riscos: [{ id: 'r1', video: 'V1', inicio: 4, fim: 4.4, texto: 'bora', ligado: true }], legenda: { trocas: [{ id: 'c1', video: 'V1', inicio: 1, fim: 2, de: 'tres sentos', para: 'trezentos', todas: false }], esconder: [] } })
  const w = palavrasNaLinha(pedacosFinais(montarEdl(p)), fala, p.legenda); t.conferir('riscada some e a correção aparece', w.txt.join('|') === 'trezentos|', w.txt.join('|'))
}
const caixa = (p, c) => p.locator(`[data-chave="${c}"]`).first().boundingBox()
const texto = (p, s) => p.evaluate((x) => document.querySelector(x)?.textContent ?? '', s)
const vivo = (p) => p.evaluate(() => [...document.querySelectorAll('.dc-linha [aria-live]')].map((x) => x.textContent).join(' '))
const nome = (p, c) => p.locator(`[data-chave="${c}"]`).first().getAttribute('aria-label')
const pedidos = (p) => p.evaluate(() => document.querySelector('#dc-aba-pedidos').textContent)
const rolagem = (p) => p.evaluate(() => Math.round(document.querySelector('[data-linha]').scrollLeft))
const agulha = (p) => p.evaluate(() => new DOMMatrix(getComputedStyle(document.querySelector('[data-agulha]')).transform).m41)
async function puxar(p, x, y, dx, { passos = 8, soltar = true, dy = 0 } = {}) {
  await p.mouse.move(x, y); await p.mouse.down()
  for (let i = 1; i <= passos; i++) await p.mouse.move(x + (dx * i) / passos, y + (dy * i) / passos)
  if (soltar) { await p.mouse.up(); await p.waitForTimeout(250) }
}
const blocos = {
  async mouse() {
    const p = await t.editor()
    const a0 = await nome(p, 'item:i1')
    let c = await caixa(p, 'item:i1')
    t.conferir('texto na faixa, com nome para leitor de tela', /^Texto R\$ 300 NO BOLSO, de 0:0\d,\d a/.test(a0), a0)
    // mover
    await puxar(p, c.x + c.width / 2, c.y + 10, 90, { soltar: false })
    t.conferir('etiqueta com o tempo enquanto arrasta', /^\d+:\d\d,\d$/.test(await texto(p, '[data-etiqueta]')), await texto(p, '[data-etiqueta]'))
    await t.foto(p, 'arrastando')
    await p.mouse.up(); await p.waitForTimeout(400)
    const a1 = await nome(p, 'item:i1')
    t.conferir('arrastar move o texto', a0 !== a1, a1); t.conferir('avisa onde parou', /Movido para/.test(await vivo(p)), await vivo(p))
    const n1 = await pedidos(p)
    // Esc cancela
    c = await caixa(p, 'item:i1')
    await puxar(p, c.x + c.width / 2, c.y + 10, 150, { soltar: false }); await p.keyboard.press('Escape'); await p.mouse.up(); await p.waitForTimeout(250)
    t.conferir('Esc cancela o arrasto', a1 === await nome(p, 'item:i1') && n1 === await pedidos(p) && Math.abs((await caixa(p, 'item:i1')).x - c.x) < 1)
    t.conferir('Esc no arrasto não solta o escolhido', await p.locator('[data-chave="item:i1"][aria-pressed="true"]').count() === 1)
    // soltar fora da janela
    await puxar(p, c.x + c.width / 2, c.y + 10, 200, { dy: 900 })
    const a2 = await nome(p, 'item:i1'); t.conferir('soltar fora da janela vale', a2 !== a1, a2)
    // perder a janela no meio
    c = await caixa(p, 'item:i1')
    await puxar(p, c.x + c.width / 2, c.y + 10, -80, { soltar: false }); await p.evaluate(() => window.dispatchEvent(new Event('blur'))); await p.mouse.move(c.x + 400, c.y + 10); await p.waitForTimeout(300)
    const a3 = await nome(p, 'item:i1'); await p.mouse.up()
    t.conferir('perder a janela no meio: fica onde estava e não trava', a3 !== a2 && Math.abs((await caixa(p, 'item:i1')).x - (c.x - 80)) < 12, a3)
    // aparar
    c = await caixa(p, 'item:i1')
    await puxar(p, c.x + c.width + 4, c.y + 10, 30); t.conferir('aparar o fim', (await nome(p, 'item:i1')).split(' a ')[0] === a3.split(' a ')[0] && a3 !== await nome(p, 'item:i1'), await nome(p, 'item:i1'))
    t.conferir('avisa o fim novo', /Agora vai até/.test(await vivo(p)), await vivo(p))
    // para outro vídeo
    c = await caixa(p, 'item:i1'); const v2 = await caixa(p, 'trecho:t2')
    await puxar(p, c.x + c.width / 2, c.y + 10, v2.x + 120 - c.x)
    c = await caixa(p, 'item:i1'); t.conferir('texto passa para outro vídeo', c.x > v2.x + 60, await nome(p, 'item:i1'))
    await p.keyboard.press('Control+z'); await p.waitForTimeout(400)
    await p.context().close()
  },
  async encaixe() {
    const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo' })
    t.conferir('sem itens: só vídeo e fala, com a dica', await p.locator('.dc-linha [role="group"]').count() === 2 && await p.getByText('O que você colocar aparece aqui.').isVisible())
    t.conferir('a dica da linha vazia não sai cortada', await p.getByText('O que você colocar aparece aqui.').evaluate((e) => e.scrollWidth <= e.clientWidth && e.scrollHeight <= e.clientHeight + 1))
    await t.foto(p, 'limpo')
    // cortar, aparar, reordenar
    const v1 = await caixa(p, 'trecho:t1')
    await p.mouse.click(v1.x + 200, v1.y + 24); await p.waitForTimeout(150)
    t.conferir('clique no vídeo escolhe e leva a agulha', Math.abs(await agulha(p) - 200) < 4 && await p.locator('[data-chave="trecho:t1"][aria-pressed="true"]').count() === 1, await agulha(p))
    await p.getByRole('button', { name: 'Dividir', exact: true }).click(); await p.waitForTimeout(400)
    t.conferir('Dividir faz dois pedaços', await p.locator('[data-chave^="trecho:"]').count() === 4)
    let c = await caixa(p, 'trecho:t1')
    await puxar(p, c.x + c.width - 4, c.y + 20, -60, { soltar: false }); t.conferir('ponta: diz quanto corta', /^corta \d/.test(await texto(p, '[data-etiqueta]')), await texto(p, '[data-etiqueta]'))
    await t.foto(p, 'ponta'); await p.mouse.up(); await p.waitForTimeout(400)
    t.conferir('ponta cortada vira marca na emenda', await p.locator('[data-chave^="cortado:"]').count() === 1, await p.locator('[data-chave^="cortado:"]').first().getAttribute('aria-label').catch(() => 'nada'))
    c = await caixa(p, 'trecho:t1')
    await puxar(p, c.x + c.width - 4, c.y + 20, 20, { soltar: false }); t.conferir('puxar de volta: diz quanto volta', /^volta \d/.test(await texto(p, '[data-etiqueta]')), await texto(p, '[data-etiqueta]')); await p.keyboard.press('Escape'); await p.mouse.up()
    await p.waitForTimeout(300); await t.foto(p, 'antes-cortado'); await p.locator('[data-chave^="cortado:"]').first().click({ timeout: 4000 }); await p.waitForTimeout(250); await t.foto(p, 'cortado')
    const n = await p.getByRole('button', { name: /^Devolver/ }).count(); t.conferir('clicar no corte oferece Devolver', n >= 1, n)
    await p.locator('[data-linha]').getByRole('button', { name: /^Devolver/ }).click(); await p.waitForTimeout(400)
    t.conferir('Devolver tira a marca', await p.locator('[data-chave^="cortado:"]').count() === 0)
    await p.getByRole('button', { name: 'Ver tudo' }).click(); await p.waitForTimeout(200)
    c = await caixa(p, 'trecho:t3'); const ini = await caixa(p, 'trecho:t1')
    await puxar(p, c.x + 30, c.y + 20, ini.x + 10 - c.x - 30, { soltar: false }); await t.foto(p, 'reordenar'); t.conferir('mostra para onde o pedaço vai', /Vai para o começo/.test(await texto(p, '[data-etiqueta]')), await texto(p, '[data-etiqueta]'))
    await p.mouse.up(); await p.waitForTimeout(400); t.conferir('pedaço mudou de lugar', (await caixa(p, 'trecho:t3')).x < (await caixa(p, 'trecho:t1')).x)
    await p.keyboard.press('Control+z'); await p.waitForTimeout(400)
    // régua: scrub
    const area = await p.locator('[data-linha]').boundingBox()
    await puxar(p, area.x + 300, area.y + 10, 200); t.conferir('arrastar a régua leva a agulha', Math.abs(await agulha(p) - (500 - 124)) < 3, await agulha(p))
    // zoom no ponto do mouse
    const larga = () => p.locator('[data-chave="trecho:t2"]').evaluate((e) => e.getBoundingClientRect().left)
    await p.mouse.move(await larga(), area.y + 50); const antes = await larga()
    await p.keyboard.down('Control'); await p.mouse.wheel(0, -240); await p.waitForTimeout(120); await p.mouse.wheel(0, -240); await p.keyboard.up('Control'); await p.waitForTimeout(200)
    t.conferir('Ctrl+roda aproxima no ponto do mouse', Math.abs(await larga() - antes) < 3, `${antes.toFixed(1)} -> ${(await larga()).toFixed(1)}`)
    const r0 = await rolagem(p); await p.mouse.wheel(0, 300); await p.waitForTimeout(200); t.conferir('roda anda de lado', await rolagem(p) > r0 + 100, `${r0} -> ${await rolagem(p)}`)
    // borda: rola sozinho
    await p.mouse.move(area.x + 500, area.y + 10); await p.mouse.down(); await p.mouse.move(area.x + area.width - 6, area.y + 10, { steps: 4 }); const r1 = await rolagem(p); await p.waitForTimeout(500)
    t.conferir('rola sozinho na borda', await rolagem(p) > r1 + 60, `${r1} -> ${await rolagem(p)}`); await p.mouse.up()
    for (let k = 0; k < 2; k++) await p.keyboard.press('+'); await p.waitForTimeout(200)
    await t.foto(p, 'perto')
    // pausa
    const pausa = await p.evaluate(() => { const c = document.querySelector('[data-fala] canvas').getBoundingClientRect(); return c.top + 13 })
    await p.evaluate(() => { document.querySelector('[data-linha]').scrollLeft = 0 }); await p.waitForTimeout(200)
    let achou = false
    for (let x = area.x + 120; x < area.x + area.width - 20 && !achou; x += 20) { await p.mouse.click(x, pausa); achou = /^Pausa de/.test(await vivo(p)) }
    t.conferir('clicar numa pausa escolhe a pausa', achou, await vivo(p)); await t.foto(p, 'pausa')
    // tocar: a linha segue
    await p.locator('.dc-linha').getByRole('button', { name: 'Ver tudo' }).click(); await p.waitForTimeout(200)
    t.conferir('Ver tudo: cabe inteiro', await p.evaluate(() => { const e = document.querySelector('[data-linha]'); return e.scrollWidth <= e.clientWidth + 2 }), await p.evaluate(() => { const e = document.querySelector('[data-linha]'); return `${e.scrollWidth} em ${e.clientWidth}` }))
    await p.context().close()
  },
  async faixaEscondida() {
    const p = await t.editor({ largura: 1093, altura: 534 }), fora = p.locator('[data-fora]')
    const inteira = (c) => p.evaluate((x) => { const a = document.querySelector('[data-linha]'), r = document.querySelector(`[data-chave="${x}"]`).getBoundingClientRect(); return r.bottom <= a.getBoundingClientRect().top + a.clientHeight + 1 }, c)
    t.conferir('faixa que não coube: o canto diz quantas são', await fora.textContent() === 'Mais 1 faixa' && !(await inteira('item:i3')), await fora.textContent())
    await fora.click(); await p.waitForTimeout(250); t.conferir('clicar mostra a faixa e oferece voltar', await inteira('item:i3') && await fora.textContent() === 'Faixas de cima', await fora.textContent())
    { const b = await fora.boundingBox(); await p.mouse.click(b.x + 40, b.y + 8); await p.waitForTimeout(300) }      // (o click do Playwright rola a linha antes de clicar)
    t.conferir('volta para cima', !(await inteira('item:i3')) && await fora.textContent() === 'Mais 1 faixa')
    // o chat põe uma risada: ela não fica escondida
    const antes = await p.locator('.dc-linha [data-chave^="item:"]').evaluateAll((l) => l.map((x) => x.dataset.chave))
    await p.evaluate(async () => { const m = await import('/src/api/destaq.ts'), r = await m.apiDestaq.abrir('exemplo'); await m.apiDestaq.ops('exemplo', { uid: 'fora1', rev_base: r.projeto.rev, por: 'chat', grupo: null, ops: [{ op: 'midia.inserir', video: 'V1', inicio: 30, fim: 32, origem: 'som', ref: 'risada', nome: 'Risada', midia: 'som' }] }); window.dispatchEvent(new Event('focus')) })
    await p.waitForFunction((n) => document.querySelectorAll('.dc-linha [data-chave^="item:"]').length > n, antes.length); await p.waitForTimeout(250)
    const nova = await p.locator('.dc-linha [data-chave^="item:"]').evaluateAll((l, a) => l.map((x) => x.dataset.chave).find((c) => !a.includes(c)), antes)
    t.conferir('o que entra numa faixa escondida aparece sozinho', await inteira(nova), nova); await t.foto(p, 'faixa-escondida'); await p.context().close()
  },
  async nomeAoLado() {
    for (const [largura, altura] of [[1366, 688], [390, 844]]) {
      const dedo = largura < 500, p = await t.editor({ largura, altura, dedo }); if (dedo) { await p.getByRole('button', { name: 'Abrir a linha do tempo' }).tap(); await p.waitForTimeout(400) }
      const n = p.locator('[data-nome-ao-lado]', { hasText: 'Risada' }), b = await n.boundingBox(), x = b.x + b.width - 6, y = b.y + b.height / 2
      if (dedo) await p.touchscreen.tap(x, y); else await p.mouse.click(x, y)
      await p.waitForTimeout(300)
      t.conferir(`${largura}: tocar no nome ao lado escolhe a peça`, await p.locator('[data-chave="item:i3"][aria-pressed="true"]').count() === 1 && await p.getByRole('toolbar', { name: 'Linha do tempo' }).getByRole('button', { name: 'Apagar' }).isEnabled())
      if (dedo) { const c = await caixa(p, 'item:i3'); t.conferir('dedo: peça fina com 44 px para tocar', b.x + b.width - c.x >= 44, b.x + b.width - c.x) }
      else { const a = await nome(p, 'item:i3'), c = await n.boundingBox(); await puxar(p, c.x + c.width - 6, y, 60); await p.waitForTimeout(300); t.conferir('arrastar pelo nome move a peça', a !== await nome(p, 'item:i3'), await nome(p, 'item:i3')) }
      await p.context().close()
    }
  },
  async copiarTexto() {      // o campo do texto deixa a marca dele para trás: Ctrl+C copia a peça mesmo assim
    const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo' })
    await p.getByRole('button', { name: 'Colocar', exact: true }).click(); await p.getByRole('menuitem', { name: /^Texto/ }).click(); await p.waitForTimeout(500)
    const itens = p.locator('.dc-linha [data-chave^="item:"]'); await itens.first().click(); await p.waitForTimeout(150)
    await p.keyboard.press('Control+c'); await p.keyboard.press('l'); await p.keyboard.press('l'); await p.keyboard.press('Control+v'); await p.waitForTimeout(500)
    t.conferir('pôr texto, clicar na peça, Ctrl+C e Ctrl+V: entra outro igual', await itens.count() === 2 && /Seu texto/i.test(await itens.nth(1).getAttribute('aria-label')), await itens.count()); await p.context().close()
  },
  async copiarComFrase() {      // frase marcada na conversa e depois uma peça escolhida: Ctrl+C é da peça
    const p = await t.editor(); await p.waitForTimeout(400)
    await p.evaluate(() => { const x = document.querySelector('.dc-chat p, .dc-chat li, .dc-chat span'); getSelection().selectAllChildren(x) }); t.conferir('há uma frase marcada', !!(await p.evaluate(() => getSelection().toString().trim())))
    const n = await p.locator('.dc-linha [data-chave^="item:"]').count(); await p.locator('.dc-linha [data-chave^="item:"]').first().click(); await p.waitForTimeout(150)
    await p.keyboard.press('Control+c'); await p.keyboard.press('Home'); await p.keyboard.press('Control+v'); await p.waitForTimeout(500)
    t.conferir('frase marcada no chat não rouba o Ctrl+C da peça', await p.locator('.dc-linha [data-chave^="item:"]').count() === n + 1); await p.context().close()
  },
  ...Object.fromEntries([[1366, 688], [390, 844]].map(([w, h]) => [`marcas${w}`, async () => {      // o aviso do borrão não tapa o nome dele nem a peça ao lado
    const dedo = w < 500, p = await t.editor({ largura: w, altura: h, dedo, rota: '/destaq-cut/exemplo?cenario=destaq-borrao-paradas' })
    if (dedo) await p.getByRole('button', { name: /abrir a linha/ }).tap()
    await p.waitForTimeout(800)
    const olhar = () => p.evaluate(() => {
      const c = (e) => e.getBoundingClientRect(), cruza = (a, b) => a.left < b.right - 0.5 && b.left < a.right - 0.5 && a.top < b.bottom - 1 && b.top < a.bottom - 1, ruins = [], pecas = [...document.querySelectorAll('[data-chave^="desfoque:"], .dc-linha [data-chave^="item:"]')]
      const marcas = [...document.querySelectorAll('[data-parada]')]
      for (const m of marcas) { const v = c(m.querySelector('svg') ? m : m.firstElementChild), nome = m.getAttribute('aria-label')
        for (const x of pecas) { const s = [...x.querySelectorAll('span.truncate')].find((q) => q.textContent); if (!s) continue; const r = document.createRange(); r.selectNodeContents(s); const l = c(r), k = c(s); if (cruza(v, { left: l.left, right: Math.min(l.right, k.right), top: l.top + 3, bottom: l.bottom - 3 })) ruins.push(`${nome} sobre ${s.textContent}`) }
        for (const o of marcas) if (o !== m && cruza(v, c(o.querySelector('svg') ? o : o.firstElementChild))) ruins.push(`${nome} sobre outra marca`) }
      return { n: marcas.length, ruins, nomes: pecas.map((x) => x.textContent) }
    })
    let r = await olhar(); t.conferir(`${w}: aviso do borrão não cai em cima de nome nem de outro aviso`, r.n >= (dedo ? 2 : 4) && !r.ruins.length, JSON.stringify(r)); await t.foto(p, `marcas-${w}`)
    await p.evaluate(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'); await apiDestaq.ops('exemplo', { uid: 'marcas', rev_base: 0, por: 'mao', grupo: null, ops: [{ op: 'efeito.inserir', tipo: 'zoom', video: 'V1', inicio: 14.2, fim: 17.5, intensidade: 'media' }] }); window.dispatchEvent(new Event('focus')) })
    await p.locator('.dc-linha [data-chave^="item:"]').first().waitFor({ timeout: 5000 }); await p.waitForTimeout(300); r = await olhar(); const lado = await p.evaluate(() => { const z = document.querySelector('.dc-linha [data-chave^="item:"]').getBoundingClientRect(), m = document.querySelector('[data-parada="troca"]').getBoundingClientRect(); return z.top === m.top ? z.left - m.right : 1 })
    t.conferir(`${w}: com um efeito colado depois, o aviso fica dentro do borrão dele`, lado >= -0.5 && !r.ruins.length, `${lado} ${JSON.stringify(r)}`); await t.foto(p, `marcas-colado-${w}`)
    await p.locator('[data-chave^="desfoque:"]').first().click({ position: { x: 14, y: 8 } }); await p.waitForTimeout(400); if (dedo && await p.getByRole('button', { name: /abrir a linha/ }).count()) { await p.getByRole('button', { name: /abrir a linha/ }).tap(); await p.waitForTimeout(500) } r = await olhar(); t.conferir(`${w}: nem com o borrão escolhido`, !r.ruins.length, JSON.stringify(r)); await t.foto(p, `marcas-escolhido-${w}`)
    for (let k = 0; k < 3; k++) { await p.getByRole('button', { name: 'Aproximar (tecla +)' }).click({ timeout: 2000 }).catch(() => p.keyboard.press('+')); await p.waitForTimeout(400); r = await olhar(); if (r.ruins.length) break }
    t.conferir(`${w}: nem de perto`, !r.ruins.length, JSON.stringify(r)); await t.foto(p, `marcas-perto-${w}`); await p.context().close()
  }])),
  async teclado() {
    const p = await t.editor()
    const n = await p.locator('.dc-linha [data-chave][tabindex="0"]').count(); t.conferir('um só ponto de entrada do Tab', n === 1, n)
    await p.locator('.dc-linha [data-chave][tabindex="0"]').focus()
    const foco = () => p.evaluate(() => document.activeElement?.dataset?.chave ?? '')
    await p.keyboard.press('ArrowRight'); await p.waitForTimeout(80); const f1 = await foco()
    await p.keyboard.press('ArrowDown'); await p.waitForTimeout(80); const f2 = await foco()
    await p.keyboard.press('ArrowDown'); await p.waitForTimeout(80); const f3 = await foco()
    t.conferir('setas trocam de peça e de faixa', /^(cortado|trecho)/.test(f1) && /^item/.test(f2) && /^item/.test(f3) && f2 !== f3, [f1, f2, f3].join(' · '))
    const a = await nome(p, f3); await p.keyboard.press('.'); await p.keyboard.press('.'); await p.waitForTimeout(500)
    t.conferir('. empurra 0,1 s e o leitor de tela ouve', a !== await nome(p, f3) && /Movido para/.test(await vivo(p)), `${await nome(p, f3)} | ${await vivo(p)}`)
    await p.keyboard.press('Enter'); await p.waitForTimeout(200)
    t.conferir('Enter abre Ajustar', await p.locator('#dc-aba-ajustar').getAttribute('aria-selected') === 'true'); await t.foto(p, 'teclado')
    await p.keyboard.press('Delete'); await p.waitForTimeout(400); t.conferir('Delete apaga', await p.locator(`[data-chave="${f3}"]`).count() === 0)
    await p.context().close()
  },
  async dedo() {
    const p = await t.editor({ largura: 390, altura: 844, dedo: true, escala: 2 })
    const cdp = await p.context().newCDPSession(p)
    const toque = async (pts, passos = 10) => {
      const em = (f) => pts.map(([x1, y1, x2, y2], id) => ({ x: x1 + (x2 - x1) * f, y: y1 + (y2 - y1) * f, id }))
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: em(0) })
      for (let i = 1; i <= passos; i++) { await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: em(i / passos) }); await p.waitForTimeout(16) }
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); await p.waitForTimeout(350)
    }
    const mini = await p.getByRole('slider', { name: 'Ponto do vídeo' }).boundingBox()
    await t.foto(p, 'celular-mini')
    await toque([[mini.x + 40, mini.y + 30, mini.x + 180, mini.y + 30]])
    t.conferir('mini: arrastar leva a agulha', Number(await p.getByRole('slider', { name: 'Ponto do vídeo' }).getAttribute('aria-valuenow')) > 60 && !(await p.locator('[data-linha]').count()), await p.getByRole('slider', { name: 'Ponto do vídeo' }).getAttribute('aria-valuetext'))
    await toque([[mini.x + 90, mini.y + 30, mini.x + 90, mini.y + 30]], 1)
    t.conferir('mini: tocar abre a linha', await p.locator('[data-linha]').isVisible()); await t.foto(p, 'celular-linha')
    await p.evaluate(() => { document.querySelector('[data-linha]').scrollLeft = 0 }); await p.waitForTimeout(200)
    let c = await caixa(p, 'item:i2'); const a0 = await nome(p, 'item:i2')
    const peca = await p.locator('[data-chave="item:i2"]').evaluate((e) => e.getBoundingClientRect().height); t.conferir('peça com 44 px no dedo', peca >= 44, peca)
    await toque([[c.x + 5, c.y + 20, c.x - 45, c.y + 20]]); t.conferir('dedo em item não escolhido só rola', await rolagem(p) > 20 && a0 === await nome(p, 'item:i2'), await rolagem(p))
    c = await caixa(p, 'item:i2'); await toque([[c.x + c.width / 2, c.y + 20, c.x + c.width / 2, c.y + 20]], 1)
    t.conferir('toque escolhe', await p.locator('[data-chave="item:i2"]').getAttribute('aria-pressed') === 'true')
    const r = await rolagem(p); c = await caixa(p, 'item:i2'); await toque([[c.x + c.width / 2, c.y + 20, c.x + c.width / 2 + 60, c.y + 20]])
    t.conferir('escolhido arrasta e a linha fica parada', a0 !== await nome(p, 'item:i2') && await rolagem(p) === r, await nome(p, 'item:i2')); await t.foto(p, 'celular-escolhido')
    const w0 = (await caixa(p, 'trecho:t1')).width; await toque([[180, c.y - 80, 130, c.y - 80], [220, c.y - 80, 300, c.y - 80]])
    t.conferir('pinça aproxima', (await caixa(p, 'trecho:t1')).width > w0 * 1.5, `${Math.round(w0)} -> ${Math.round((await caixa(p, 'trecho:t1')).width)}`)
    const pequenos = await p.evaluate(() => [...document.querySelectorAll('.dc-linha [role="toolbar"] button')].map((b) => [b.getAttribute('aria-label') || b.textContent, b.getBoundingClientRect().height]).filter(([, h]) => h < 44))
    t.conferir('botões da barra com 44 px', !pequenos.length, JSON.stringify(pequenos))
    await p.context().close()
  },
  async telas() {
    { // música, item desligado e item esperando o arquivo
      const p = await t.editor({ rota: '/destaq-cut/exemplo?guardar=1' })
      await p.locator('.dc-linha').getByRole('button', { name: 'Dividir', exact: true }).click().catch(() => {}); await p.mouse.click(700, 526); await p.keyboard.press('s'); await p.waitForTimeout(500)
      await p.evaluate(() => { const m = JSON.parse(localStorage.getItem('destaq-mock')), x = m[0][1].projeto; x.rev++
        x.musicas.push({ id: 'm9', faixa: 'yt_x', nome: 'Batida de estrada', video: 'V1', inicio: 20, fim: 58, comeco: 12.5, volume: 'medio', ajuste: 0, ligado: true })
        x.itens[1].ligado = false; x.itens[2].estado = 'esperando'; localStorage.setItem('destaq-mock', JSON.stringify(m)) })
      await p.reload(); await p.waitForSelector('[data-chave="musica:m9"]', { state: 'attached', timeout: 30000 }); await p.evaluate(() => { document.querySelector('[data-linha]').scrollTop = 999 }); await p.waitForTimeout(300)
      t.conferir('desligado e esperando no nome', /desligado/.test(await nome(p, 'item:i2')) && /esperando o arquivo/.test(await nome(p, 'item:i3')))
      const c = await caixa(p, 'musica:m9'); await puxar(p, c.x + 4, c.y + 10, 60)
      const m = await p.evaluate(() => JSON.parse(localStorage.getItem('destaq-mock'))[0][1].projeto.musicas[0])
      t.conferir('aparar o começo da música não muda o ponto dela', Math.abs(m.comeco - 12.5 - (m.inicio - 20)) < 0.05 && m.inicio > 22 && m.fim === 58, JSON.stringify(m)); await t.foto(p, 'musica')
      await p.context().close()
    }
    { // muita coisa no mesmo ponto
      const p = await t.editor()
      const c = await caixa(p, 'item:i2'); await p.mouse.click(c.x + c.width / 2, c.y + 8); await p.waitForTimeout(200)
      const area = await p.locator('[data-linha]').boundingBox(); await p.mouse.click(area.x + 480, area.y + 10); await p.waitForTimeout(100)
      for (let k = 0; k < 5; k++) { await p.getByRole('toolbar', { name: 'Linha do tempo' }).getByRole('button', { name: 'Copiar' }).click(); await p.waitForTimeout(250) }
      const mais = p.getByRole('button', { name: /^Mais 2 efeitos/ })
      t.conferir('5 no mesmo ponto: 3 filas e "+2"', await mais.count() === 1)
      const tapa = await mais.evaluate((b) => { const r = b.getBoundingClientRect(), q = b.closest('[data-rotulo]')?.getBoundingClientRect(); return !!q && r.left >= q.left && r.right <= q.right && r.bottom <= q.bottom }); t.conferir('"+2" fica na coluna dos nomes, sem tapar item nenhum', tapa)
      await mais.click(); await p.waitForTimeout(300); t.conferir('+2 mostra os escondidos', await p.locator('[data-chave^="item:"][aria-pressed="true"]').count() === 1, await p.locator('[data-chave^="item:"][aria-pressed="true"]').first().getAttribute('aria-label')); await t.foto(p, 'empilhado')
      await p.context().close()
    }
    for (const [largura, altura] of [[1366, 688], [1093, 534], [360, 640]]) {        // tela baixa: as cinco faixas cabem (na janela mais baixa, onde o vídeo não cede mais lugar, rolam por dentro), e a do vídeo fica presa ao rolar
      const p = await t.editor({ largura, altura, dedo: largura < 500 }); if (largura < 500) { await p.getByRole('button', { name: 'Abrir a linha do tempo' }).tap(); await p.waitForTimeout(400) }
      const lugar = () => p.evaluate(() => { const e = document.querySelector('[data-linha]'), r = e.getBoundingClientRect(); return { alt: e.clientHeight, f: [...e.querySelectorAll('[role="group"]')].map((x) => { const q = x.getBoundingClientRect(); return [Math.round(q.top - r.top), Math.round(q.bottom - r.top)] }), mais: !!document.querySelector('[data-mais]') } })
      let m = await lugar(), rola = m.f[4][1] - m.alt
      if (largura === 1093) { await p.evaluate(() => { document.querySelector('[data-linha]').scrollTop = 999 }); await p.waitForFunction(() => !document.querySelector('[data-mais]')); const f = await lugar(); t.conferir('1093x534: 3 das 5 faixas à vista, o resto a menos de uma faixa de rolagem', m.f.length === 5 && m.f[2][1] <= m.alt && rola <= 21 && m.mais && f.f[4][1] <= f.alt && f.f[0][0] === m.f[0][0], JSON.stringify([m, f])); await p.evaluate(() => { document.querySelector('[data-linha]').scrollTop = 0 }) }
      else t.conferir(`${largura}x${altura}: as 5 faixas aparecem inteiras`, m.f.length === 5 && rola <= 0 && !m.mais, JSON.stringify(m)); await t.foto(p, `baixa-${largura}`)
      { const sobre = () => p.evaluate(() => { const selos = [...document.querySelectorAll('[data-chave^="cortado:"]')].map((x) => x.getBoundingClientRect()); return [...document.querySelectorAll('[data-chave^="trecho:"] > span.sticky')].filter((n) => { const r = n.getBoundingClientRect(); return selos.some((s) => s.left < r.right && s.right > r.left && s.top < r.bottom && s.bottom > r.top) }).map((n) => n.textContent) })
        const a = await sobre(); await p.getByRole('button', { name: 'Ver tudo' }).click(); await p.waitForTimeout(400); const b = await sobre(), n = await p.locator('[data-chave^="cortado:"]').count(); await t.foto(p, `selo-${largura}`)
        t.conferir(`${largura}: o selo do corte não tapa nome de vídeo`, n > 0 && !a.length && !b.length, [a, b].join('|')); await p.reload(); await p.waitForSelector('[data-linha], .dc-grade'); await p.waitForTimeout(500); if (largura < 500) { await p.getByRole('button', { name: 'Abrir a linha do tempo' }).tap(); await p.waitForTimeout(400) } }
      const v = await vazando(p), fora = await p.evaluate(() => { const b = document.querySelector('.dc-linha [role="toolbar"]'); return b.scrollWidth - b.clientWidth }); t.conferir(`${largura}: a barra da linha cabe`, !v.length && fora <= 0, `${fora} ${v.join()}`)
      if (largura > 500) {
        // a linha cresce sozinha até caber: aqui a pessoa a deixou baixa
        await p.evaluate((h) => { localStorage.setItem('estudio:destaq-altura-linha', String(h)) }, altura < 600 ? 150 : 170); await p.reload(); await p.waitForSelector('[data-chave="item:i2"]'); await p.waitForTimeout(500)
        const c = await caixa(p, 'item:i2'); await p.mouse.click(c.x + c.width / 2, c.y + 8); await p.waitForTimeout(150); const r = await p.locator('[data-regua]').boundingBox(); await p.mouse.click(r.x + 300, r.y + 8)
        for (let k = 0; k < 4; k++) { await p.getByRole('toolbar', { name: 'Linha do tempo' }).getByRole('button', { name: 'Copiar' }).click(); await p.waitForTimeout(200) }
        const v0 = (await lugar()).f[0]; await p.evaluate(() => { document.querySelector('[data-linha]').scrollTop = 0 }); await p.waitForFunction(() => document.querySelector('[data-mais]')).catch(() => {}); const antes = await lugar(); await t.foto(p, `mais-${largura}`)
        await p.evaluate(() => { document.querySelector('[data-linha]').scrollTop = 999 }); await p.waitForFunction(() => !document.querySelector('[data-mais]')).catch(() => {}); m = await lugar(); await t.foto(p, `presa-${largura}`)
        t.conferir(`${largura}: faixa escondida esmaece e o vídeo não sai da vista`, antes.mais && !m.mais && m.f[0][0] === antes.f[0][0] && m.f[1][0] < antes.f[1][0], JSON.stringify([v0, antes, m]))
        if (largura === 1366) {        // o app demorou a responder à cópia: quando responde, a linha fica onde a pessoa rolou
          const meme = p.getByRole('group', { name: /^Memes e sons/ }).locator('[data-chave]').first(); await meme.click(); await p.waitForTimeout(150); await p.evaluate(() => { window.__destaq.atraso = 900; document.activeElement?.blur() }); await p.keyboard.press('Control+d'); await p.waitForFunction(() => document.querySelector('[data-linha] [data-chave*="tmp"][aria-pressed="true"]')); await p.waitForTimeout(100); const nova = () => p.locator('[data-linha] [data-chave][aria-pressed="true"]').getAttribute('data-chave'), a = await nova(), y0 = await p.evaluate(() => document.querySelector('[data-linha]').scrollTop)
          await p.evaluate(() => { document.querySelector('[data-linha]').scrollTop = 0 }); await p.waitForFunction((a) => document.querySelector('[data-linha] [data-chave][aria-pressed="true"]')?.getAttribute('data-chave') !== a, a, { timeout: 5000 }); await p.waitForTimeout(200); const y = await p.evaluate(() => document.querySelector('[data-linha]').scrollTop)
          t.conferir('a resposta do app não puxa a rolagem de volta', y0 > 10 && a.includes('tmp') && !(await nova()).includes('tmp') && y === 0, `${a} -> ${await nova()}, ${y0} -> ${y}`); await p.evaluate(() => { window.__destaq.atraso = null })
        }
      }
      await p.context().close()
    }
    for (const [largura, altura] of [[1366, 688], [1093, 534], [360, 640]]) {        // "+" depois do último vídeo
      const p = await t.editor({ largura, altura, dedo: largura < 500 }); if (largura < 500) { await p.getByRole('button', { name: 'Abrir a linha do tempo' }).tap(); await p.waitForTimeout(400) }
      await p.getByRole('button', { name: 'Ver tudo' }).click(); await p.waitForTimeout(300); const b = await p.getByRole('button', { name: 'Mais vídeos no fim' }).boundingBox(), v3 = await caixa(p, 'trecho:t3')
      t.conferir(`${largura}: "+" à vista, logo depois do último vídeo`, b.x >= v3.x + v3.width && b.x - v3.x - v3.width < 12 && b.x + b.width <= largura && (largura > 500 || (b.width >= 44 && b.height >= 44)), JSON.stringify([b, v3])); await t.foto(p, `mais-${largura}-fim`)
      await p.getByRole('button', { name: 'Mais vídeos no fim' }).click(); await p.getByRole('dialog').getByText('Mais vídeos no projeto').waitFor(); await p.context().close()
    }
    { // a música passa de um vídeo para o outro
      const p = await t.editor(); await p.getByRole('button', { name: 'Ver tudo' }).click()
      await p.getByRole('button', { name: 'Colocar', exact: true }).click(); await p.getByRole('menuitem', { name: /^Música/ }).click(); await p.getByRole('button', { name: /^Pôr / }).first().click(); await p.waitForTimeout(500)
      const m = p.locator('[data-chave^="musica:"]'), diz = () => m.getAttribute('aria-label')
      t.conferir('música do vídeo todo ocupa a linha inteira', /de 0:00,0 a 2:52,0$/.test(await diz()), await diz())
      let c = await m.boundingBox(); await puxar(p, c.x + c.width - 4, c.y + 10, -c.width * 0.3); const a = await diz(); t.conferir('puxar a ponta para dentro de outro vídeo', /de 0:00,0 a (1:59|2:0\d)/.test(a), a)
      c = await m.boundingBox(); await puxar(p, c.x + c.width / 2, c.y + 10, 60); const b = await diz(); t.conferir('arrastar leva a música inteira', a !== b && Math.abs((await m.boundingBox()).width - c.width) < 2, b)
      c = await m.boundingBox(); await puxar(p, c.x + 4, c.y + 10, 40); t.conferir('puxar o começo não mexe no fim', (await diz()).split(' a ')[1] === b.split(' a ')[1] && await diz() !== b, await diz())
      await t.foto(p, 'musica-entre-videos'); await p.context().close()
    }
    for (const [largura, altura, tema] of [[1366, 688, 'brasa'], [1920, 1000, 'faixa'], [1093, 534, 'painel'], [1366, 688, 'grafite']]) {
      const p = await t.editor({ largura, altura, tema })
      const c = await caixa(p, 'item:i1'); await p.mouse.click(c.x + c.width / 2, c.y + 8); await p.waitForTimeout(250)
      const v = await vazando(p); t.conferir(`${largura}x${altura} ${tema}: nada vaza`, !v.length, v.slice(0, 3).join(' · ')); await t.foto(p, `linha-${largura}-${tema}`)
      await p.context().close()
    }
    { // ouvindo: um aviso por vídeo, sempre depois do último bloco de fala
      const ctx = await t.navegador.newContext({ viewport: { width: 1366, height: 688 } })
      await ctx.addInitScript(() => { const f = CanvasRenderingContext2D.prototype.fillText, r = CanvasRenderingContext2D.prototype.fillRect, l = CanvasRenderingContext2D.prototype.clearRect
        CanvasRenderingContext2D.prototype.clearRect = function (...a) { this.canvas.__t = []; this.canvas.__fim = 0; return l.apply(this, a) }
        CanvasRenderingContext2D.prototype.fillRect = function (x, y, w, h) { this.canvas.__fim = Math.max(this.canvas.__fim ?? 0, x + w); return r.call(this, x, y, w, h) }
        CanvasRenderingContext2D.prototype.fillText = function (t, x, y, ...z) { (this.canvas.__t ??= []).push([t, x]); return f.call(this, t, x, y, ...z) } })
      const p = await t.pagina({ contexto: ctx, rota: '/destaq-cut/exemplo?cenario=destaq-preparando' }); await p.waitForSelector('[data-fala] canvas')
      const ruins = []; let vistos = 0
      for (let k = 0; k < 12; k++) { const { t: a = [], fim } = await p.locator('[data-fala] canvas').evaluate((c) => ({ t: c.__t, fim: c.__fim })), o = a.filter((x) => x[0] === 'Ouvindo…'); if (o.length) vistos++; if (o.length > 1 || (o.length && o[0][1] < fim + 5)) ruins.push(JSON.stringify([o, fim])); if (k === 1) await t.foto(p, 'preparando'); await p.waitForTimeout(250) }
      t.conferir('um "Ouvindo…" só, com respiro depois da fala', vistos > 0 && !ruins.length, `${vistos} ${ruins.slice(0, 2).join(' ')}`); await ctx.close()
    }
  },
  async narracao() {
    for (const [largura, altura, tema] of [[1366, 688, 'brasa'], [390, 844, 'faixa']]) {
      const dedo = largura < 500, p = await t.editor({ largura, altura, tema, dedo, rota: '/destaq-cut/exemplo?cenario=destaq-limpo' })
      const ler = () => p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.itens.at(-1))
      const por = (nomeArq, linha) => p.evaluate(async ([n, l]) => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), x = await a.arquivo('exemplo', { caminho: `D:\\Sons\\${n}` })
        await a.ops('exemplo', { uid: `n${Math.random()}`, rev_base: 0, por: 'mao', grupo: null, ops: [{ op: 'midia.inserir', video: 'V1', inicio: 0, fim: x.dur, origem: x.origem, ref: x.ref, nome: x.nome, midia: 'som', papel: 'narracao', linha: l }] }); window.dispatchEvent(new Event('focus')) }, [nomeArq, linha])
      await p.evaluate(() => { window.__abriu = []; const O = window.OfflineAudioContext; window.OfflineAudioContext = class extends O { constructor(...x) { super(...x); window.__abriu.push(x.join()) } } })
      await por('minha narração.m4a', 6)
      if (dedo) { await p.getByRole('button', { name: 'Abrir a linha do tempo' }).tap(); await p.waitForTimeout(400) }
      const peca = p.getByRole('group', { name: 'Narração, 1 narração' }).locator('[data-chave]'); await peca.waitFor(); const onda = peca.locator('[data-onda]')
      await onda.waitFor({ timeout: 8000 }).catch(() => {})
      const pintado = () => onda.evaluate((c) => { const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i]) n++; return n / (d.length / 4) }).catch(() => 0)
      const cheio = await pintado(); t.conferir(`${largura}: a narração mostra a onda`, cheio > 0.05 && cheio < 0.9, cheio.toFixed(2)); await t.foto(p, `narracao-onda-${largura}`)
      if (dedo) { await p.waitForTimeout(300); await peca.tap(); await p.waitForTimeout(400); const h = await peca.locator('[data-alca]').evaluateAll((l) => l.map((x) => x.getBoundingClientRect().height)); t.conferir('dedo: alças da narração escolhida', h.length === 2 && (await peca.boundingBox()).height >= 44, h.join()); await t.foto(p, 'narracao-dedo'); await p.context().close(); continue }
      for (let k = 0; k < 3; k++) await p.keyboard.press('+'); await p.waitForTimeout(400)
      const a = await ler(); let c = await peca.boundingBox(); const z = c.width / a.dur, um = (x, y) => Math.abs(x - y) < 0.06
      await puxar(p, c.x + 4, c.y + 10, 60, { soltar: false }); const parada = await onda.evaluate((e) => e.getBoundingClientRect().left); await t.foto(p, 'narracao-aparando'); await p.mouse.up(); await p.waitForTimeout(400); let b = await ler()
      t.conferir('aparando o começo, a onda não anda', Math.abs(parada - c.x - 1) < 2, `${parada} ${c.x}`)
      t.conferir('aparar o começo: entra depois, pula o começo e dura menos', b.linha > a.linha + 1 && um(b.linha - a.linha, b.comeco) && um(a.dur - b.dur, b.comeco), JSON.stringify([a.linha, b.linha, b.comeco, b.dur]))
      const fim = c.x + c.width; c = await peca.boundingBox(); t.conferir('o fim ficou no lugar', Math.abs(c.x + c.width - fim) < 1.5)
      await puxar(p, c.x + c.width - 4, c.y + 10, -40); let e = await ler(); t.conferir('aparar o fim: só dura menos', e.linha === b.linha && e.comeco === b.comeco && um(b.dur - e.dur, 40 / z), JSON.stringify([e.linha, e.comeco, e.dur]))
      c = await peca.boundingBox(); await puxar(p, c.x + c.width - 4, c.y + 10, 400); e = await ler(); t.conferir('esticar o fim para no fim da gravação', um(e.comeco + e.dur, 12), e.comeco + e.dur)
      c = await peca.boundingBox(); await puxar(p, c.x + 4, c.y + 10, -300); e = await ler(); t.conferir('puxar o começo de volta para no começo da gravação', e.comeco === 0 && um(e.linha, 6) && um(e.dur, 12), JSON.stringify([e.linha, e.comeco, e.dur]))
      const r = await p.locator('[data-regua]').boundingBox(); await p.mouse.click(r.x + 8 * z, r.y + 8); await p.keyboard.press('['); await p.waitForTimeout(400); e = await ler(); t.conferir('tecla [ começa a narração onde o vídeo está', um(e.linha, 8) && um(e.comeco, 2), JSON.stringify([e.linha, e.comeco]))
      await p.keyboard.press('Control+z'); await p.waitForTimeout(400); e = await ler(); t.conferir('Ctrl+Z devolve a ponta', e.comeco === 0 && um(e.dur, 12))
      for (let k = 0; k < 3; k++) await p.keyboard.press('+'); await p.waitForTimeout(400); t.conferir('faz a onda uma vez só, em 8 kHz', await p.evaluate(() => window.__abriu.join('|')) === '1,1,8000', await p.evaluate(() => window.__abriu.join('|'))); await t.foto(p, 'narracao-perto')
      await p.context().close()
    }
    { const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo' })
      await p.evaluate(async () => { const g = Object.getOwnPropertyDescriptor(HTMLMediaElement.prototype, 'duration'); Object.defineProperty(HTMLMediaElement.prototype, 'duration', { ...g, get() { return 1000 } })
        window.__abriu = 0; const O = window.OfflineAudioContext; window.OfflineAudioContext = class extends O { constructor(...x) { super(...x); window.__abriu++ } }
        const { apiDestaq: a } = await import('/src/api/destaq.ts'), x = await a.arquivo('exemplo', { caminho: 'D:\\minha voz.wav' })
        await a.ops('exemplo', { uid: 'n1', rev_base: 0, por: 'mao', grupo: null, ops: [{ op: 'midia.inserir', video: 'V1', inicio: 0, fim: 12, origem: x.origem, ref: x.ref, nome: x.nome, midia: 'som', papel: 'narracao', linha: 6 }] }); window.dispatchEvent(new Event('focus')) })
      const peca = p.getByRole('group', { name: 'Narração, 1 narração' }).locator('[data-chave]'); await peca.waitFor(); await p.waitForTimeout(1500)
      t.conferir('gravação de mais de 15 min: barra lisa, sem abrir o som', !(await peca.locator('[data-onda]').count()) && await p.evaluate(() => window.__abriu) === 0, await p.evaluate(() => window.__abriu)); await p.context().close() }
  },
  async borrao() {      // o borrão posto à mão, na faixa dos efeitos: arrastar, aparar, teclas, copiar não, apagar e desfazer
    const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo' }), ler = () => p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.desfoques)
    await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'); await a.ops('exemplo', { uid: 'b1', rev_base: 0, por: 'mao', grupo: null, ops: [{ op: 'desfoque.inserir', video: 'V1', inicio: 10, fim: 20, motivo: 'rosto', area_no_quadro: { x: 0.3, y: 0.3, w: 0.3, h: 0.2 } }] }); window.dispatchEvent(new Event('focus')) })
    const peca = p.getByRole('group', { name: 'Efeitos, 1 efeito' }).locator('[data-chave^="desfoque:"]'); await peca.waitFor(); t.conferir('borrão na faixa dos efeitos, com nome', /^Borrão no rosto, de 0:10,0 a 0:20,0$/.test(await peca.getAttribute('aria-label')), await peca.getAttribute('aria-label'))
    const a = (await ler())[0]; let c = await peca.boundingBox(); const z = c.width / 10; await puxar(p, c.x + c.width / 2, c.y + 10, 80); await p.waitForTimeout(400); let l = await ler()
    t.conferir('arrastar leva o borrão inteiro, com a mesma área', l.length === 1 && l[0].inicio > 10 + 40 / z && Math.abs(l[0].fim - l[0].inicio - 10) < 0.02 && l[0].x === a.x && l[0].h === a.h && l[0].motivo === 'rosto', JSON.stringify(l)); t.conferir('continua escolhido depois de mudar', await peca.getAttribute('aria-pressed') === 'true')
    const b = l[0]; c = await peca.boundingBox(); await puxar(p, c.x + c.width - 4, c.y + 10, -30); await p.waitForTimeout(400); l = await ler(); t.conferir('aparar o fim muda só a duração', l[0].inicio === b.inicio && l[0].fim < b.fim - 15 / z, JSON.stringify(l)); await t.foto(p, 'borrao')
    const d = l[0]; await p.keyboard.press('.'); await p.keyboard.press('.'); await p.waitForTimeout(500); l = await ler(); t.conferir('tecla . empurra', l.length === 1 && Math.abs(l[0].inicio - d.inicio - 0.2) < 0.02 && await peca.getAttribute('aria-pressed') === 'true', JSON.stringify(l))
    t.conferir('Copiar apagado, Apagar ligado', await p.getByRole('toolbar', { name: 'Linha do tempo' }).getByRole('button', { name: 'Copiar' }).isDisabled() && await p.getByRole('toolbar', { name: 'Linha do tempo' }).getByRole('button', { name: 'Apagar' }).isEnabled())
    await p.keyboard.press('Delete'); await p.waitForTimeout(400); t.conferir('Delete apaga o borrão', !(await ler()).length && !(await peca.count())); await p.keyboard.press('Control+z'); await p.waitForTimeout(400); t.conferir('Ctrl+Z devolve', (await ler()).length === 1); await p.context().close()
  },
  async copiarColar() {      // Ctrl+C, Ctrl+V, Ctrl+D e Ctrl+S
    const p = await t.editor(), ler = () => p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto), solta = () => p.evaluate(() => document.activeElement?.blur()), diz = (x) => p.locator('[data-avisos]').getByText(x).first().waitFor({ timeout: 4000 }).then(() => true, () => false)
    const ir = async (s) => { await solta(); await p.keyboard.press('Home'); for (let k = 0; k < s; k++) await p.keyboard.press('Shift+ArrowRight'); await p.waitForTimeout(120) }
    const a = await ler(); await p.locator('[data-chave="item:i1"]').click(); await solta(); await p.keyboard.press('Control+c'); t.conferir('Ctrl+C diz o que fazer depois', await diz(/^Copiado\./))
    await ir(30); await p.keyboard.press('Control+v'); await p.waitForTimeout(500); let b = await ler(), n = b.itens.at(-1), i1 = a.itens.find((x) => x.id === 'i1')
    t.conferir('Ctrl+V põe onde o vídeo está, igual e escolhido', b.itens.length === a.itens.length + 1 && n.texto === i1.texto && Math.abs(n.fim - n.inicio - i1.fim + i1.inicio) < 0.01 && /de 0:30,0/.test(await nome(p, `item:${n.id}`)) && await p.locator(`[data-chave="item:${n.id}"][aria-pressed="true"]`).count() === 1, await nome(p, `item:${n.id}`)); await t.foto(p, 'colar')
    await p.keyboard.press('Control+d'); await p.waitForTimeout(500); b = await ler(); const d = b.itens.at(-1); t.conferir('Ctrl+D copia logo depois', b.itens.length === a.itens.length + 2 && Math.abs(d.inicio - n.fim) < 0.12, `${n.fim} -> ${d.inicio}`)
    // um pedaço do vídeo: no meio de outro, divide e entra ali
    await p.locator('[data-chave="trecho:t3"]').first().scrollIntoViewIfNeeded(); await p.locator('[data-chave="trecho:t3"]').first().click({ position: { x: 60, y: 6 } }); await solta(); await p.keyboard.press('Control+c'); await ir(20); const c0 = await ler(); await p.keyboard.press('Control+v'); await p.waitForTimeout(600); const c = await ler(), k = c.trechos.findIndex((x) => x.copia), t3 = c0.trechos.find((x) => x.id === 't3')
    t.conferir('Ctrl+V de um pedaço: divide onde o vídeo está e entra ali', c.trechos.length === c0.trechos.length + 2 && k > 0 && c.trechos[k].video === t3.video && c.trechos[k].inicio === t3.inicio && Math.abs(c.trechos[k - 1].fim - c.trechos[k + 1].inicio) < 0.01, JSON.stringify(c.trechos.map((x) => [x.id, x.video, x.inicio, x.fim, x.copia])))
    await p.keyboard.press('Control+z'); await p.waitForTimeout(500); t.conferir('um Ctrl+Z tira as duas coisas', JSON.stringify((await ler()).trechos) === JSON.stringify(c0.trechos))
    // escrevendo, as teclas são do campo; Ctrl+S nunca abre a janela do navegador
    const campo = p.getByRole('textbox', { name: 'Diga o que quer' }); await campo.fill('oi'); const m = (await ler()).itens.length; await p.keyboard.press('Control+v'); await p.keyboard.press('Control+d'); await p.waitForTimeout(400); t.conferir('escrevendo no chat, nada é colado no vídeo', (await ler()).itens.length === m)
    const segurou = () => p.evaluate(() => { const e = new KeyboardEvent('keydown', { key: 's', ctrlKey: true, bubbles: true, cancelable: true }); (document.activeElement ?? document.body).dispatchEvent(e); return e.defaultPrevented })
    t.conferir('Ctrl+S no campo do chat: segura e diz "Tudo salvo"', await segurou() && await diz('Tudo salvo')); await solta(); await ir(3)
    await p.evaluate(() => { window.__destaq.atraso = 1500 }); await p.keyboard.press('s'); await p.waitForTimeout(100); t.conferir('com mudança a caminho, "Salvando…", e o S com Ctrl não divide', await segurou() && await diz('Salvando…')); await p.evaluate(() => { window.__destaq.atraso = null }); await p.waitForTimeout(1800)
    await p.keyboard.press('Escape'); await solta(); await p.keyboard.press('Control+c'); t.conferir('nada escolhido: explica', await diz('Escolha algo na linha do tempo para copiar.')); await p.context().close()
  },
  async cresce() {      // nasce com Vídeo e Fala, sem rolar; cresce com o que entra; a dica nunca tira altura do vídeo
    for (const [largura, altura, vazia] of [[1366, 688, 152], [1093, 534, 132], [1920, 1000, 222]]) {
      const p = await t.editor({ largura, altura, rota: '/destaq-cut/exemplo?cenario=destaq-limpo' }), alt = () => p.locator('.dc-linha').evaluate((e) => Math.round(e.getBoundingClientRect().height))
      const faixas = () => p.evaluate(() => { const e = document.querySelector('[data-linha]'), r = e.getBoundingClientRect(); return { alt: e.clientHeight, f: [...e.querySelectorAll('[role="group"]')].map((x) => { const q = x.getBoundingClientRect(); return [Math.round(q.height), Math.round(q.bottom - r.top)] }) } })
      const a0 = await alt(), f0 = await faixas(); t.conferir(`${largura}: nasce com duas faixas inteiras`, a0 <= vazia && f0.f.length === 2 && f0.f[1][1] <= f0.alt && f0.f[0][0] >= 38, JSON.stringify([a0, f0])); t.conferir(`${largura}: a dica aparece`, await p.locator('.dc-linha').getByText(/^(O que você colocar aparece aqui\.|Textos, efeitos, memes e música aparecem aqui)/).evaluate((e) => e.checkVisibility() && e.scrollWidth <= e.clientWidth && e.scrollHeight <= e.clientHeight + 1)); await t.foto(p, `nasce-${largura}`)
      await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'); await a.ops('exemplo', { uid: 'c1', rev_base: 0, por: 'mao', grupo: null, ops: [{ op: 'texto.inserir', video: 'V1', inicio: 5, texto: 'OI' }, { op: 'efeito.inserir', tipo: 'zoom', video: 'V1', inicio: 9 }, { op: 'musica.inserir', faixa: 'yt_x', nome: 'Batida', inteiro: true }] }); window.dispatchEvent(new Event('focus')) })
      await p.locator('[data-chave^="musica:"]').waitFor(); await p.waitForTimeout(300); const a1 = await alt(), f1 = await faixas(); t.conferir(`${largura}: cresce até caber, no máximo 40% da janela${largura === 1093 ? ' (aqui o vídeo vem primeiro: falta rolar menos de uma faixa)' : ''}`, a1 >= a0 && a1 <= altura * 0.4 + 1 && f1.f.length === 5 && f1.f[4][1] <= f1.alt + (largura === 1093 ? 21 : 0) && f1.f[2][1] <= f1.alt, JSON.stringify([a0, a1, f1])); await t.foto(p, `cresce-${largura}`); await p.context().close()
    }
  },
  async dicaInteira() {      // o texto ao lado de Copiar: inteiro ou nenhum, nunca com reticências, com e sem item escolhido
    for (const [largura, altura] of [[1366, 688], [1280, 720], [1093, 534], [1920, 700], [1920, 1000]]) {
      const p = await t.editor({ largura, altura, rota: '/destaq-cut/exemplo?cenario=destaq-limpo' })
      const ler = () => p.evaluate(() => { const e = document.querySelector('.dc-linha [data-dica]'); if (!e) return null; const s = e.querySelector('span'), r = s.getBoundingClientRect(), c = e.parentElement.parentElement.getBoundingClientRect(), css = [e, s].map((x) => getComputedStyle(x)); return { vista: css[0].visibility === 'visible', texto: s.textContent, cabe: r.top >= c.top - 1 && r.bottom <= c.bottom + 1 && r.right <= c.right + 1 && s.scrollWidth <= s.clientWidth + 1, pontos: css.some((x) => x.textOverflow === 'ellipsis' || x.webkitLineClamp !== 'none') } })
      for (const com of [false, true]) {
        if (com) { await p.locator('.dc-linha [data-chave^="trecho:"]').first().click({ position: { x: 60, y: 8 } }); await p.getByRole('toolbar', { name: 'Linha do tempo' }).getByRole('button', { name: 'Tirar pedaço' }).waitFor() }
        await p.waitForTimeout(250); const d = await ler(); t.conferir(`${largura}x${altura}, ${com ? 'com' : 'sem'} item: a dica nunca é cortada`, !d ? altura === 1000 : !d.pontos && (d.vista ? d.cabe && d.texto === 'O que você colocar aparece aqui.' : largura === 1093 && com), JSON.stringify(d)); await t.foto(p, `dica-${largura}-${altura}-${com ? 'com' : 'sem'}`)
      }
      await p.context().close()
    }
  },
  async desempenho() {
    const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-longo' })
    await p.waitForTimeout(1200); await t.foto(p, 'longo')
    const c = await p.context().newCDPSession(p)
    // o tempo de processador da página, e não o do relógio: com outro teste rodando ao mesmo tempo, a espera na fila não é gasto dela
    await c.send('Performance.enable', { timeDomain: 'threadTicks' }); await c.send('Emulation.setCPUThrottlingRate', { rate: Number(process.env.LENTA) || 4 })
    const tarefa = async () => (await c.send('Performance.getMetrics')).metrics.find((m) => m.name === 'TaskDuration').value * 1000
    // só a linha: a prévia e os painéis dos lados não entram na conta
    const medir = async (nomeM, n, f, limite) => {
      const a = await tarefa(); await f(); const ms = (await tarefa() - a) / n
      t.conferir(`30 min, 200 itens, CPU 4x: ${nomeM}`, ms < limite, `${ms.toFixed(1)} ms por quadro (limite ${limite})`)
    }
    const quadros = (corpo, n) => p.evaluate(async ([s, m]) => { const g = new Function('i', s); for (let i = 0; i < m; i++) { g(i); await new Promise(requestAnimationFrame) } }, [corpo, n])
    const r = 'const e=document.querySelector("[data-linha]");'
    await medir('parado', 60, () => quadros('', 60), 16)
    await medir('rolar', 90, () => quadros(`${r}e.scrollLeft=i*40`, 90), 16)
    for (let k = 0; k < 4; k++) await p.keyboard.press('+'); await p.waitForTimeout(500)
    await medir('rolar de perto', 90, () => quadros(`${r}e.scrollLeft=i*40`, 90), 16)
    await p.evaluate(() => { document.querySelector('[data-linha]').scrollLeft = 0 }); await p.waitForTimeout(400)
    const b = await caixa(p, 'item:i1'), y = b.y + 8, x = b.x + b.width / 2
    await p.mouse.move(x, y); await p.mouse.down(); await p.mouse.move(x + 6, y); await p.waitForTimeout(900)
    // um passo do ponteiro por quadro, de dentro da página: mandado de fora, num PC ocupado cada passo levava 2 ou 3 quadros, e a conta saía multiplicada
    const e0 = await p.locator('[data-chave="item:i1"]').evaluate((e) => e.style.transform)
    await medir('arrastar', 60, () => quadros(`${r}e.dispatchEvent(new PointerEvent('pointermove',{pointerId:1,pointerType:'mouse',buttons:1,bubbles:true,clientX:${x + 6}+(i+1)*3,clientY:${y}}))`, 60), 25)
    const e1 = await p.locator('[data-chave="item:i1"]').evaluate((e) => e.style.transform); t.conferir('arrastar: a peça andou mesmo durante a medida', e0 !== e1 && parseFloat(e1.split('(')[1]) > 100, `${e0} -> ${e1}`)
    await p.keyboard.press('Escape'); await p.mouse.up(); await p.waitForTimeout(600)
    await p.keyboard.press('Escape'); await p.keyboard.press('Home'); await p.waitForTimeout(400)
    await p.keyboard.press('k'); await p.waitForTimeout(300)
    // a prévia também trabalha enquanto toca: o que a linha custa é a diferença com ela escondida
    const tocando = async () => { const a = await tarefa(); await quadros('', 120); return (await tarefa() - a) / 120 }
    const linha = (v) => p.evaluate((x) => { document.querySelector('.dc-linha').style.display = x }, v)
    const com = [], sem = []
    for (let k = 0; k < 2; k++) { await linha(''); await p.waitForTimeout(200); com.push(await tocando()); await linha('none'); await p.waitForTimeout(200); sem.push(await tocando()) }
    await linha('')
    const [c1, s1] = [Math.min(...com), Math.min(...sem)]
    t.conferir('30 min, 200 itens, CPU 4x: tocar', c1 - s1 + 3 < 16, `tela toda ${c1.toFixed(1)} ms por quadro; sem a linha ${s1.toFixed(1)}; a linha custa ${(c1 - s1).toFixed(1)}`)
    await p.keyboard.press('k'); await p.waitForTimeout(300)
    await p.mouse.move(700, y); await p.keyboard.down('Control')
    await medir('zoom com Ctrl+roda', 20, async () => { for (let i = 0; i < 20; i++) { await p.mouse.wheel(0, i < 10 ? -100 : 100); await p.evaluate(() => new Promise(requestAnimationFrame)) } }, 80)
    await p.keyboard.up('Control')
    console.log('nós na linha:', await p.evaluate(() => document.querySelectorAll('.dc-linha *').length))
    await p.context().close()
  },
}
const { desempenho, ...resto } = blocos
await emParalelo(Object.entries(resto).filter(([k]) => !so || so.includes(k)).map(([k, f]) => async () => { try { await f() } catch (e) { t.conferir(k, false, String(e.message).split('\n').slice(0, 3).join(' ')) } }), 3)
if (!so || so.includes('desempenho')) await desempenho()
await t.fim()

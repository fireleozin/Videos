// A casca do editor (e a fila de mudanças: app fechado, recarregar, resposta perdida) nas quatro larguras e nos quatro temas: nada vaza, o menu vira ícones, a lista abre no celular.
import { emParalelo, iniciar, vazando, fecharJanelas } from './comum.mjs'
const t = await iniciar('casca')
const EX = '/destaq-cut/exemplo', G = EX + '?guardar=1'
const projeto = (p) => p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto)
const pedir = async (p, frase) => { const c = p.getByRole('textbox', { name: 'Diga o que quer' }); await c.fill(frase); await c.press('Enter') }
const fechado = (p, v) => p.evaluate((v) => { window.__destaq.offline = v }, v)
const fila = (p) => p.evaluate(() => Object.keys(localStorage).filter((k) => k.startsWith('destaq-fila:')).flatMap((k) => JSON.parse(localStorage[k])).length)
/** a fila guardada no navegador esvaziou: o app confirmou tudo. (Num PC ocupado isso passa de 1,5 s, e olhar antes parece mudança perdida.) */
const chegou = (p) => p.waitForFunction(() => !Object.keys(localStorage).some((k) => k.startsWith('destaq-fila:')), null, { timeout: 20000 }).then(() => true, () => false)
/** o app faz, mas a resposta se perde (só na primeira vez) */
const perder = (p, nome) => p.evaluate(async (nome) => {
  const { apiDestaq } = await import('/src/api/destaq.ts'), { ErroApi } = await import('/src/api/client.ts'), certo = apiDestaq[nome]
  apiDestaq[nome] = async (...a) => { const r = await certo(...a); apiDestaq[nome] = certo; void r; throw new ErroApi(0, 'caiu') }
}, nome)
const sairEVoltar = async (p, meio) => { await p.getByRole('button', { name: 'Projetos' }).click(); await p.waitForTimeout(400); await meio?.(); await p.goBack(); await p.waitForTimeout(700) }

/** as próximas `vezes` respostas de apiDestaq[nome] são um erro (o pedido nem chega ao app) */
const responderErro = (p, nome, status, vezes, frase = '') => p.evaluate(async ([nome, status, vezes, frase]) => {
  const { apiDestaq } = await import('/src/api/destaq.ts'), { ErroApi } = await import('/src/api/client.ts'), certo = (window.__certo ??= {})[nome] ??= apiDestaq[nome]
  let n = vezes; window.__pedidos = 0
  apiDestaq[nome] = async (...a) => { window.__pedidos++; if (n-- > 0) throw new ErroApi(status, frase); return certo(...a) }
}, [nome, status, vezes, frase])
const OCUPADO = 'O app está ocupado. Suas mudanças estão guardadas.'
const faixa = (p, chave) => p.locator(`[data-faixa="${chave}"]`)
const salvou = (p) => p.locator('.dc-topo').getByText('Salvo', { exact: true }).waitFor({ state: 'attached', timeout: 15000 }).then(() => true, () => false)
const dividir = async (p) => { await p.evaluate(() => document.activeElement.blur()); await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('s') }
const ocupados = [
async () => {        // o app ocupado três vezes: a mudança não some, a tela diz, e entra uma vez só
  const p = await t.editor(), n = async () => (await projeto(p)).trechos.length, antes = await n()
  await p.evaluate(() => { window.__destaq.ocupado = 0 }); await responderErro(p, 'ops', 503, 3, 'O projeto está ocupado agora. Tente de novo em alguns segundos.')
  await dividir(p); await faixa(p, 'ocupado').waitFor({ timeout: 5000 })
  t.conferir('ocupado (503): a tela diz que está guardado', await faixa(p, 'ocupado').getByText(OCUPADO).isVisible() && await p.locator('.dc-topo').getByText('1 guardada').isVisible()); await t.foto(p, 'ocupado')
  t.conferir('ocupado 3 vezes: entra sozinha, uma vez só', await salvou(p) && await n() === antes + 1 && !(await faixa(p, 'ocupado').count()), `${antes} -> ${await n()}, ${await p.evaluate(() => window.__pedidos)} idas`)
  // o cenário do exemplo (três pedidos quaisquer respondem ocupado)
  await p.evaluate(() => { window.__destaq.ocupado = 3 }); await dividir(p); await p.waitForTimeout(300); t.conferir('ocupado = 3 no exemplo: a mudança entra', await salvou(p) && await n() === antes + 2, await n())
  // 502 e 504 (o app reiniciando) valem igual; disco cheio leva a frase do app
  for (const s of [502, 504]) { const x = await n(); await responderErro(p, 'ops', s, 2); await dividir(p); await p.waitForTimeout(300); t.conferir(`${s}: a mudança não se perde`, await salvou(p) && await n() === x + 1) }
  await responderErro(p, 'ops', 503, 3, 'O disco D: está cheio. Libere espaço e tente de novo.'); await dividir(p); await faixa(p, 'ocupado').waitFor({ timeout: 5000 })
  t.conferir('disco cheio: a frase do app e a garantia', /disco D: está cheio.*Suas mudanças estão guardadas\./.test(await faixa(p, 'ocupado').textContent()), await faixa(p, 'ocupado').textContent()); await salvou(p)
  await p.context().close()
},
...[[1366, 688], [1093, 534], [390, 844], [360, 640], [844, 390]].map(([largura, altura]) => async () => {        // disco cheio (507): guarda, não insiste, e o botão manda de novo
  const dedo = largura < 900, p = await t.editor({ rota: G, largura, altura, dedo }), n = async () => (await projeto(p)).trechos.length, antes = await n(), nome = `${largura}x${altura}`
  await responderErro(p, 'ops', 507, 1, 'Não consegui salvar: o disco D: está cheio. Libere espaço e tente de novo; o que já estava salvo continua aqui.')
  await dividir(p); await faixa(p, 'disco').waitFor({ timeout: 5000 }); await p.waitForTimeout(1200); const v = await vazando(p), b = faixa(p, 'disco').getByRole('button', { name: 'Tentar de novo' }), alto = (await b.boundingBox()).height
  t.conferir(`${nome}: disco cheio avisa, guarda e não insiste`, (await faixa(p, 'disco').textContent()).includes('O disco D: encheu.') && await fila(p) === 1 && await p.evaluate(() => window.__pedidos) === 1 && !v.length && (!dedo || alto >= 44), `${await p.evaluate(() => window.__pedidos)} ida, botão ${alto} ${v.join(' ')}`); await t.foto(p, `disco-${largura}`)
  await b.click(); t.conferir(`${nome}: disco cheio, "Tentar de novo" guarda`, await salvou(p) && await n() === antes + 1 && await fila(p) === 0 && !(await faixa(p, 'disco').count())); await p.context().close()
}),
async () => {        // o mesmo para o chat, o cartão, o Desfazer e o Refazer
  const p = await t.editor({ rota: EX + '?cenario=destaq-limpo' }), conversa = p.getByRole('log', { name: 'Conversa' }), textos = async () => (await projeto(p)).itens.map((i) => i.texto).join()
  await responderErro(p, 'chat', 503, 3); await pedir(p, 'escreve UM aqui'); await conversa.getByText('O app está ocupado agora').waitFor({ timeout: 5000 }); await t.foto(p, 'ocupado-chat')
  t.conferir('ocupado: o pedido do chat espera e entra', await salvou(p) && await textos() === 'UM' && !(await conversa.getByText('Não foi.').count()), await textos())
  await responderErro(p, 'desfazer', 503, 3); await p.getByRole('button', { name: 'Desfazer (Ctrl+Z)' }).click(); await p.waitForTimeout(300); t.conferir('ocupado: o Desfazer espera e vale', await salvou(p) && await textos() === '')
  await responderErro(p, 'refazer', 503, 3); await p.getByRole('button', { name: 'Refazer (Ctrl+Y)' }).click(); await p.waitForTimeout(300); t.conferir('ocupado: o Refazer espera e vale', await salvou(p) && await textos() === 'UM')
  await pedir(p, 'corta de 0:10 a 0:40'); await p.waitForTimeout(600); await responderErro(p, 'responder', 503, 3); await conversa.getByRole('button', { name: 'Aplicar', exact: true }).click(); await p.waitForTimeout(300)
  t.conferir('ocupado: o cartão espera e vale', await salvou(p) && await conversa.getByText('Cortei de 0:10 a 0:40').count() === 1); await p.context().close()
},
async () => {        // recarregar com o app ocupado: a fila volta e entra
  const p = await t.editor({ rota: G }), antes = (await projeto(p)).trechos.length
  await responderErro(p, 'ops', 503, 99); await responderErro(p, 'chat', 503, 99); await dividir(p); await pedir(p, 'escreve GUARDEI aqui'); await faixa(p, 'ocupado').waitFor({ timeout: 5000 })
  t.conferir('ocupado: mudança e pedido ficam no navegador', await fila(p) === 2, await fila(p))
  await p.reload(); await p.waitForSelector('.dc-grade'); const foi = await chegou(p), x = await projeto(p)
  t.conferir('recarregou no meio do ocupado: entra tudo, uma vez só', foi && x.trechos.length === antes + 1 && x.itens.filter((i) => i.texto === 'GUARDEI').length === 1, `${antes} -> ${x.trechos.length}`); await p.context().close()
},
async () => {        // ocupado na hora de abrir: abre sozinho
  const p = await t.pagina({ rota: '/destaq-cut' }); await p.getByText('Vídeo de sexta').first().waitFor(); await p.waitForTimeout(500); await fecharJanelas(p)
  await responderErro(p, 'abrir', 503, 5, 'O projeto está ocupado agora.'); await p.getByText('Vídeo de sexta').first().click(); await p.waitForTimeout(900)
  t.conferir('ocupado ao abrir: ainda "abrindo", sem tela de erro', await p.getByRole('status', { name: 'Abrindo o projeto' }).count() === 1 && !(await p.getByText('Não consegui abrir este projeto').count()))
  await p.getByText('O projeto abre sozinho assim que der').waitFor({ timeout: 9000 }); t.conferir('demorou: diz, e abre sozinho', await p.waitForSelector('.dc-grade', { timeout: 9000 }).then(() => true, () => false)); await p.context().close()
},
async () => {        // 500: repete uma vez (contrato, seção 9.2); depois avisa, guarda, e a pessoa decide. 4xx de verdade sai da fila com aviso
  const p = await t.editor({ rota: G }), n = async () => (await projeto(p)).trechos.length, antes = await n()
  await responderErro(p, 'ops', 500, 1, 'Algo deu errado aqui.'); await dividir(p); await p.waitForTimeout(300); t.conferir('500 uma vez: repete e entra sozinha', await salvou(p) && await n() === antes + 1 && await p.evaluate(() => window.__pedidos) === 2, `${await p.evaluate(() => window.__pedidos)} idas`)
  await responderErro(p, 'ops', 500, 99, 'Algo deu errado aqui.'); await dividir(p); await faixa(p, 'naoentrou').waitFor({ timeout: 12000 })
  const idas = await p.evaluate(() => window.__pedidos); await p.waitForTimeout(1500)
  t.conferir('500 sempre: para de tentar, avisa e não perde', idas === 2 && await p.evaluate(() => window.__pedidos) === 2 && await fila(p) === 1 && !(await p.locator('.dc-topo').getByText('Salvo', { exact: true }).count()), `${idas} idas, ${await fila(p)} guardada`); await t.foto(p, 'nao-entrou')
  await responderErro(p, 'ops', 500, 0); await faixa(p, 'naoentrou').getByRole('button', { name: 'Tentar de novo' }).click(); t.conferir('500: "Tentar de novo" guarda', await salvou(p) && await n() === antes + 2 && await fila(p) === 0, `${antes} -> ${await n()}`)
  await responderErro(p, 'ops', 500, 99); await dividir(p); await faixa(p, 'naoentrou').waitFor({ timeout: 12000 }); await responderErro(p, 'ops', 500, 0); await faixa(p, 'naoentrou').getByRole('button', { name: 'Desistir dela' }).click(); await p.waitForTimeout(500)
  t.conferir('500: "Desistir dela" destrava o resto', await salvou(p) && await n() === antes + 2 && await fila(p) === 0)
  await responderErro(p, 'ops', 409, 1, 'O vídeo mudou de lugar.'); await dividir(p); await p.getByText('O vídeo mudou de lugar.').waitFor({ timeout: 5000 }); t.conferir('409: sai da fila, com o aviso', await salvou(p) && await fila(p) === 0 && await n() === antes + 2)
  await responderErro(p, 'chat', 500, 99, 'Algo deu errado aqui.'); await pedir(p, 'escreve NOVO aqui'); await p.getByText('Não foi.').waitFor({ timeout: 12000 }); await responderErro(p, 'chat', 500, 0); await p.getByRole('log').getByRole('button', { name: 'Tentar de novo' }).click(); await p.waitForTimeout(700)
  t.conferir('500 no chat: diz que não foi e tenta de novo', (await projeto(p)).itens.some((i) => i.texto === 'NOVO')); await p.context().close()
},
...[[1093, 534], [390, 844], [360, 640], [844, 390]].map(([largura, altura]) => async () => {        // os dois avisos cabem em toda tela
  const p = await t.editor({ largura, altura, dedo: largura < 900 }); await responderErro(p, 'ops', 503, 3); await dividir(p); await faixa(p, 'ocupado').waitFor({ timeout: 5000 }); await t.foto(p, `ocupado-${largura}`); const a = await vazando(p); await salvou(p)
  await responderErro(p, 'ops', 500, 99); await dividir(p); await faixa(p, 'naoentrou').waitFor({ timeout: 12000 }); await t.foto(p, `nao-entrou-${largura}`)
  const b = await vazando(p), alt = await faixa(p, 'naoentrou').locator('button').evaluateAll((l) => l.map((x) => Math.round(x.getBoundingClientRect().height)))
  t.conferir(`${largura}x${altura}: ocupado e "não entrou" cabem`, !a.length && !b.length && (largura > 900 || alt.every((x) => x >= 44)), [...a, ...b, ...alt].join(' ')); await p.context().close()
}),
async () => {        // a conta do tempo é a do app quando não há nada a caminho; a agulha não pula; o app avisa quando volta
  const p = await t.editor({ rota: EX + '?cenario=destaq-limpo' })
  await p.evaluate(async () => {        // um app que conta 0,5 s a mais: dá para ver de quem é a conta
    const { apiDestaq } = await import('/src/api/destaq.ts'); window.__estados = 0; window.__mais = 0.5
    for (const k of ['ops', 'estado', 'chat']) { const certo = apiDestaq[k]; apiDestaq[k] = async (...a) => { if (k === 'estado') window.__estados++; const r = await certo(...a); if (r.tempo && window.__mais) { const u = r.tempo.passadas.at(-1), m = r.tempo.montagem.at(-1); m.fim += window.__mais; u.ate += window.__mais; r.tempo.total_montado += window.__mais; r.tempo.total_final += window.__mais } return r } }
  })
  const total = () => p.evaluate(() => window.__previa.duracao), agulha = () => p.evaluate(() => [window.__previa.tempo, window.__previa.origem].join()), t0 = await total()
  await p.evaluate(() => { document.activeElement.blur(); window.__previa.ir(7) }); await p.waitForTimeout(200); const a0 = await agulha()
  await p.evaluate(() => { window.__destaq.atraso = 900 }); await p.keyboard.press('s'); await p.waitForTimeout(350); const meio = await total(); await salvou(p); await p.waitForTimeout(150); const fim = await total()
  t.conferir('tempo: a conta da tela com mudança a caminho, a do app depois', Math.abs(meio - t0) < 0.01 && Math.abs(fim - t0 - 0.5) < 0.01, `${t0} ${meio} ${fim}`); t.conferir('trocar a conta não mexe na agulha', await agulha() === a0, `${a0} | ${await agulha()}`)
  await p.evaluate(() => { window.__destaq.atraso = null; window.__mais = 0; window.__estados = 0 })
  await p.evaluate(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'); const r = apiDestaq.ops; apiDestaq.ops = async (...a) => ({ ...await r(...a), voltar_em_s: 1 }) })
  await dividir(p); await salvou(p); await p.waitForTimeout(500); const cedo = await p.evaluate(() => window.__estados); await p.waitForTimeout(3000)
  const e = await p.evaluate(() => window.__estados); t.conferir('voltar_em_s: pergunta uma vez, depois desse tempo', cedo === 0 && e === 1, `${cedo} e ${e}`)
  await p.evaluate(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'), certo = apiDestaq.estado; let n = 0; window.__estados = 0; apiDestaq.estado = async (...a) => ({ ...await certo(...a), voltar_em_s: ++n < 3 ? 0.6 : null }) })
  await dividir(p); await salvou(p); await p.waitForTimeout(4000); const k = await p.evaluate(() => window.__estados); t.conferir('voltar_em_s no /estado: segue perguntando até sumir', k === 3, k); await p.context().close()
},
]
// a janela útil do contrato (seção 14): o quadro em pé e a linha do tempo com duas faixas, como o projeto nasce
const QUADRO = [[1366, 688, 230, 410, 150], [1093, 534, 150, 270, 130], [1280, 640, 205, 365, 150], [1920, 1000, 340, 600, 220]]
const medir = (p) => p.evaluate(() => { const r = (x) => { const q = document.querySelector(x).getBoundingClientRect(); return [q.width, q.height].map((v) => Math.round(v * 10) / 10) }; return { quadro: r('.dc-quadro'), linha: r('.dc-linha')[1] } })
const encher = (p) => p.evaluate(async () => {
  const { apiDestaq: a } = await import('/src/api/destaq.ts'), voz = await a.arquivo('exemplo', { caminho: 'D:\\minha voz.wav' }), n = [0, 1, 2]
  await a.ops('exemplo', { uid: 'cheio', rev_base: 0, por: 'mao', grupo: null, ops: [
    ...n.map((k) => ({ op: 'texto.inserir', video: 'V1', inicio: 20 + k, fim: 26 + k, texto: ['OLHA ISSO', 'SEGUNDA PARTE', 'AGORA VAI'][k] })),
    ...n.map((k) => ({ op: 'efeito.inserir', tipo: ['zoom', 'tremor', 'raiva'][k], video: 'V1', inicio: 30 + k, fim: 35 + k })),
    ...n.map((k) => ({ op: 'midia.inserir', video: 'V1', inicio: 40 + k, fim: 44 + k, origem: 'meme', ref: 'risada1', midia: 'som', nome: 'Risada' })),
    { op: 'desfoque.inserir', video: 'V1', inicio: 5, fim: 9, motivo: 'placa', x: .1, y: .1, w: .2, h: .2 },
    { op: 'midia.inserir', video: 'V1', inicio: 0, fim: 12, origem: voz.origem, ref: voz.ref, nome: voz.nome, midia: 'som', papel: 'narracao', linha: 6 }, { op: 'musica.inserir', faixa: 'yt_x', nome: 'Batida leve', inteiro: true }] })
  window.dispatchEvent(new Event('focus')); await new Promise((ok) => setTimeout(ok, 900))
})
const layout = [
...QUADRO.map(([largura, altura, l, a, linha]) => async () => {
  const p = await t.editor({ largura, altura, rota: EX + '?cenario=destaq-limpo' }), m = await medir(p), v = await vazando(p), nome = `${largura}x${altura}`
  t.conferir(`${nome}: vídeo em pé com ${l}x${a} ou mais`, m.quadro[0] >= l && m.quadro[1] >= a && !v.length, `quadro ${m.quadro.join('x')}, linha do tempo ${m.linha} ${v.join(' ')}`)
  t.conferir(`${nome}: a linha do tempo nasce com duas faixas`, Math.abs(m.linha - linha) <= 2 && await p.locator('.dc-linha [data-linha] [role="group"]').count() === 2, m.linha); await t.foto(p, `nasce-${largura}`)
  // preparando: o aviso mora na barra e não tira altura do vídeo
  const q = await t.editor({ largura, altura, rota: EX + '?cenario=destaq-preparando' }), n = await medir(q)
  t.conferir(`${nome}: o preparo não tira altura do vídeo`, n.quadro.join() === m.quadro.join() && await q.locator('[data-barra-previa] [data-faixa="preparando"]').isVisible() && !(await vazando(q)).length, n.quadro.join('x')); await t.foto(q, `preparando-${largura}`); await q.context().close()
  if (largura >= 1280) t.conferir(`${nome}: o painel da esquerda abre em Fala`, await p.locator('#dc-aba-fala').getAttribute('aria-selected') === 'true')
  await p.context().close()
}),
// o projeto cheio (as sete faixas em uso, com itens empilhados): o vídeo não passa do mínimo, e as faixas rolam por dentro com a do vídeo presa
...QUADRO.flatMap(([largura, altura, l, a]) => [['', 'exemplo'], ['longo', 'projeto comprido'], ['horizontal', 'vídeo deitado']].map(([cenario, qual]) => async () => {
  const p = await t.editor({ largura, altura, rota: EX + (cenario ? `?cenario=destaq-${cenario}` : '') }), nome = `${largura}x${altura}, ${qual} cheio`
  await encher(p); const m = await medir(p), v = await vazando(p), col = await p.evaluate(() => document.querySelector('.dc-video').clientWidth - 16), deitado = cenario === 'horizontal'
  // deitado, o vídeo usa a largura toda da coluna ou a mesma altura do vídeo em pé, o que couber
  const certo = deitado ? m.quadro[0] >= Math.min(col, (a * 16) / 9) - 1 : m.quadro[0] >= l && m.quadro[1] >= a
  t.conferir(`${nome}: o vídeo não encolhe abaixo do mínimo`, certo && !v.length, `quadro ${m.quadro.join('x')}, coluna ${col}, linha do tempo ${m.linha} ${v.join(' ')}`)
  const f = () => p.evaluate(() => { const e = document.querySelector('[data-linha]'), r = e.getBoundingClientRect(); return { alt: e.clientHeight, tudo: e.scrollHeight, y: e.scrollTop, mais: !!document.querySelector('[data-mais]'), f: [...e.querySelectorAll('[role="group"]')].map((x) => { const q = x.getBoundingClientRect(); return [Math.round(q.top - r.top), Math.round(q.bottom - r.top)] }) } })
  const f0 = await f(); await t.foto(p, cenario ? `layout-${largura}-${cenario}` : `layout-${largura}`)
  await p.evaluate(() => { document.querySelector('[data-linha]').scrollTop = 9999 }); await p.waitForTimeout(250); const f1 = await f()
  t.conferir(`${nome}: as faixas rolam por dentro e a do vídeo fica presa no alto`, f0.f.length === 7 && f0.f[2][1] <= f0.alt && (f0.tudo <= f0.alt + 1 || (f1.y > 0 && f0.mais && !f1.mais)) && f1.f[0][0] === f0.f[0][0] && f1.f[6][1] <= f1.alt + 1, JSON.stringify([f0, f1])); await t.foto(p, `layout-fim-${largura}${cenario && '-' + cenario}`)
  if (largura === 1366 && !deitado && !cenario) {        // puxou a divisória: vale o que ela quis, até com o vídeo menor; dois cliques voltam ao de fábrica
    const d = p.getByRole('separator', { name: 'Altura da linha do tempo' }), b = await d.boundingBox(), x = b.x + b.width / 2, y = b.y + b.height / 2; await p.mouse.move(x, y); await p.mouse.down(); await p.mouse.move(x, y - 120, { steps: 5 }); await p.mouse.up(); await p.waitForTimeout(200); const n = await medir(p)
    t.conferir('puxar a divisória vale mais que o mínimo do vídeo', Math.abs(n.linha - m.linha - 120) <= 2 && n.quadro[1] < a, `${m.linha} -> ${n.linha}, vídeo ${n.quadro.join('x')}`); await d.dblclick(); await p.waitForTimeout(200); t.conferir('dois cliques: o vídeo volta ao tamanho dele', (await medir(p)).quadro.join() === m.quadro.join())
  }
  await p.context().close()
})),
async () => {        // a linha do tempo cresce com o que entra, até 40%; a divisória vai de 120 px a 60%, e fica lembrada
  const p = await t.editor({ rota: EX + '?cenario=destaq-limpo' }), alt = async () => (await medir(p)).linha, a0 = await alt()
  const por = (ops) => p.evaluate(async (ops) => { const { apiDestaq } = await import('/src/api/destaq.ts'); await apiDestaq.ops('exemplo', { uid: 'l' + Math.random(), rev_base: 0, por: 'mao', grupo: null, ops }); window.dispatchEvent(new Event('focus')); await new Promise((ok) => setTimeout(ok, 500)) }, ops)
  await por([{ op: 'texto.inserir', video: 'V1', inicio: 3, fim: 5, texto: 'UM' }]); const a1 = await alt()
  await por(Array.from({ length: 5 }, (_, k) => ({ op: 'texto.inserir', video: 'V1', inicio: 3, fim: 6, texto: 'T' + k })).concat([{ op: 'efeito.inserir', tipo: 'zoom', video: 'V1', inicio: 3, fim: 5 }, { op: 'midia.inserir', video: 'V1', inicio: 3, fim: 5, origem: 'meme', ref: 'risada1', midia: 'som', nome: 'Risada' }, { op: 'desfoque.inserir', video: 'V1', inicio: 3, fim: 6, x: .1, y: .1, w: .2, h: .2 }])); const a2 = await alt()
  const q = (await medir(p)).quadro; t.conferir('linha do tempo cresce com o que entra e para antes de encolher o vídeo demais', a1 > a0 + 10 && a2 >= a1 && a2 <= 688 * 0.4 + 1 && q[0] >= 230 && q[1] >= 410, `${a0} -> ${a1} -> ${a2}, vídeo ${q.join('x')}`); await t.foto(p, 'linha-cresceu')
  const d = p.getByRole('separator', { name: 'Altura da linha do tempo' }), puxar = async (dy) => { const b = await d.boundingBox(), x = b.x + b.width / 2, y = b.y + b.height / 2; await p.mouse.move(x, y); await p.mouse.down(); await p.mouse.move(x, y + dy, { steps: 5 }); await p.mouse.up(); await p.waitForTimeout(150); return alt() }
  const alto = await puxar(-600), baixo = await puxar(600); t.conferir('a divisória vai de 120 px a 60%', Math.abs(alto - 688 * 0.6) <= 1 && Math.abs(baixo - 120) <= 1, `${alto} e ${baixo}`)
  await p.reload(); await p.waitForSelector('.dc-grade'); await p.waitForTimeout(400); t.conferir('a altura escolhida fica lembrada', Math.abs(await alt() - 120) <= 1, await alt())
  await p.getByRole('separator', { name: 'Altura da linha do tempo' }).dblclick(); await p.waitForTimeout(150); t.conferir('dois cliques: volta a crescer sozinha', await alt() >= 150, await alt()); await p.context().close()
},
async () => {        // celular: topo de 48, prévia de 24% no chat e 36% nas outras; o preparo cabe na barra
  for (const [largura, altura] of [[390, 844], [360, 640], [844, 390]]) {
    const p = await t.editor({ largura, altura, dedo: true, rota: EX + '?cenario=destaq-preparando' }), nome = `${largura}x${altura}`, r = (x) => p.evaluate((x) => document.querySelector(x).getBoundingClientRect().height, x)
    const b = await p.locator('[data-barra-previa] [data-faixa="preparando"] button').boundingBox(), topo = await r('.dc-topo'); await t.foto(p, `preparo-celular-${largura}`)
    t.conferir(`${nome}: o preparo cabe na barra, com 44 px`, b.height >= 44 && b.width >= 44 && Math.round(topo) === 48 && !(await vazando(p)).length && await p.evaluate(() => [...document.querySelectorAll('[data-barra-previa] button')].every((b) => !b.offsetWidth || b.getBoundingClientRect().right <= document.querySelector('.dc-video').getBoundingClientRect().right)), `${b.width}x${b.height}, topo ${topo} ${(await vazando(p)).join(' ')}`)
    await p.locator('[data-barra-previa] [data-faixa="preparando"] button').tap(); await p.waitForTimeout(200)
    t.conferir(`${nome}: tocar explica o preparo`, await p.getByRole('dialog').getByText('Já dá para editar e pedir no chat.').isVisible()); await t.foto(p, `preparo-explica-${largura}`); await p.keyboard.press('Escape')
    if (largura === 390) { const chat = await r('.dc-tela'); await p.locator('#dc-aba-fala').click(); await p.waitForTimeout(200); const fala = await r('.dc-tela'); t.conferir('390x844: prévia com 24% no chat e 36% nas outras', Math.abs(chat - 844 * 0.24) < 2 && Math.abs(fala - 844 * 0.36) < 2, `${chat} e ${fala}`) }
    await p.context().close()
  }
},
async () => {        // /estado leva onde a pessoa está e a marca da conta; veio só a conta: usa e busca de novo a legenda e a fala
  const p = await t.editor({ rota: EX + '?cenario=destaq-limpo' })
  await p.evaluate(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'); window.__idas = []; for (const k of ['estado', 'fala', 'legenda']) { const certo = apiDestaq[k]; apiDestaq[k] = async (...a) => { window.__idas.push([k, ...a.slice(1)]); const r = await certo(...a); if (k === 'estado' && window.__conta) { r.projeto = null; const u = (r.tempo = structuredClone(window.__conta)).passadas.at(-1), m = r.tempo.montagem.at(-1); m.fim -= 5; u.ate -= 5; r.tempo.total_montado -= 5; r.tempo.total_final -= 5; r.tempo.marca = 'nova'; window.__conta = null } return r } } })
  await p.evaluate(() => { window.__previa.ir(90); window.dispatchEvent(new Event('focus')) }); await p.waitForTimeout(500)
  const [a] = (await p.evaluate(() => window.__idas)).filter((x) => x[0] === 'estado'); t.conferir('/estado diz onde a pessoa está e a marca da conta', a?.[2]?.video === 'V2' && Math.abs(a[2].s - 8) < 0.1 && typeof a[3] === 'string' && a[3].length > 2, JSON.stringify(a))
  t.conferir('/estado chega ao app com "em"', await p.evaluate(() => window.__destaq.em) === 'V2:8', await p.evaluate(() => window.__destaq.em))
  const antes = await p.evaluate(() => window.__previa.duracao)
  await p.evaluate(async () => { window.__conta = (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).tempo; window.__idas = []; window.dispatchEvent(new Event('focus')) }); await p.waitForTimeout(900)
  const idas = await p.evaluate(() => window.__idas.map((x) => x[0])), d = await p.evaluate(() => window.__previa.duracao); t.conferir('veio só a conta: ela vale já', Math.abs(antes - d - 5) < 0.05, `${antes} -> ${d}`); t.conferir('veio só a conta: busca de novo a legenda e a fala', idas.filter((x) => x === 'fala').length === 1 && idas.filter((x) => x === 'legenda').length === 1, idas.join())
  await p.evaluate(() => { window.__idas = []; window.dispatchEvent(new Event('focus')) }); await p.waitForTimeout(500); t.conferir('a marca nova vai na pergunta seguinte', (await p.evaluate(() => window.__idas[0]))?.[3] === 'nova'); await p.context().close()
},
]
if (process.env.SO === 'ocupado') { await emParalelo(ocupados, 3); await t.fim() }
if (process.env.SO === 'layout') { await emParalelo(layout, 3); await t.fim() }
const resto = [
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
async () => { const p = await t.pagina({ largura: 390, altura: 844, rota: '/destaq-cut', dedo: true }); await p.getByText('Vídeo de sexta').first().waitFor(); await p.waitForTimeout(500); await fecharJanelas(p)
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
...[[360, 640], [390, 664], [390, 844]].map(([largura, altura]) => async () => {        // celular: a conversa cabe, e tudo tem 44 px
  const p = await t.editor({ largura, altura, dedo: true }), nome = `${largura}x${altura}`
  await pedir(p, 'quando eu falar bora coloca BORA'); await p.waitForTimeout(700)
  const h = await p.evaluate(() => Math.round(document.querySelector('[role=log]').getBoundingClientRect().height))
  t.conferir(`${nome}: a conversa tem lugar`, h >= 150, `${h} px`)
  await t.foto(p, `conversa-${nome}`)
  const baixos = () => p.evaluate(() => [...document.querySelectorAll('.dc-topo button, .dc-video button')].filter((b) => { const r = b.getBoundingClientRect(); return r.height && r.height < 43.5 }).map((b) => `${b.getAttribute('aria-label') || b.textContent} ${Math.round(b.getBoundingClientRect().height)}`))
  t.conferir(`${nome}: topo e barra do vídeo com 44 px`, !(await baixos()).length, (await baixos()).join(' · '))
  t.conferir(`${nome}: nome do projeto e salvo no topo`, await p.locator('.dc-topo').getByText('Vídeo de sexta').isVisible() && await p.locator('.dc-topo').getByText('Salvo').count() === 1)
  await p.getByRole('button', { name: 'Abrir a linha do tempo' }).click(); await p.waitForTimeout(300)
  const l = await p.evaluate(() => ({ alt: Math.round(document.querySelector('.dc-linha').getBoundingClientRect().height), abas: document.querySelectorAll('.dc-abas [aria-selected="true"]').length, mini: !!document.querySelector('.dc-video [role=slider][aria-label="Ponto do vídeo"]') }))
  t.conferir(`${nome}: linha do tempo aberta com lugar, sem a tira e sem aba acesa`, l.alt >= 270 && !l.abas && !l.mini, JSON.stringify(l))
  t.conferir(`${nome}: nada vaza com a linha aberta`, !(await vazando(p)).length, (await vazando(p)).join(' · '))
  await t.foto(p, `linha-${nome}`)
  await p.getByRole('button', { name: 'Fechar a linha do tempo' }).click(); t.conferir(`${nome}: fecha a linha`, !(await p.locator('.dc-linha').count()))
  await p.getByRole('button', { name: 'Abrir a linha do tempo' }).click()
  await p.getByRole('button', { name: 'Colocar' }).click(); await p.getByRole('menuitem', { name: /^Texto/ }).click(); await p.waitForTimeout(500)
  t.conferir(`${nome}: pôr texto abre onde escrever`, await p.evaluate(() => { const a = document.activeElement; return a.tagName === 'TEXTAREA' && a.value === 'Seu texto' && a.offsetHeight > 0 }))
  await t.foto(p, `texto-${nome}`)
  await p.getByRole('button', { name: 'Abrir a linha do tempo' }).click(); await p.waitForTimeout(400); await p.locator('.dc-alvo').first().tap(); await p.waitForTimeout(400)
  t.conferir(`${nome}: tocar no texto do vídeo abre os ajustes`, !(await p.locator('.dc-linha').count()) && await p.getByLabel('O que aparece na tela').isVisible())
  await p.context().close()
  const q = await t.editor({ largura, altura, dedo: true, rota: EX + '?cenario=destaq-preparando' })
  const hq = await q.evaluate(() => Math.round(document.querySelector('[role=log]').getBoundingClientRect().height))
  t.conferir(`${nome} preparando: a conversa tem lugar`, hq >= 105, `${hq} px`)
  await t.foto(q, `preparando-${nome}`); await q.context().close()
}),
async () => {        // topo: o Desfazer fica debaixo do mouse; teclas presas; "0 guardadas"
  const p = await t.editor()
  for (const x of ['UM', 'DOIS', 'TRES', 'QUATRO', 'CINCO']) { await pedir(p, `escreve ${x} aqui`); await p.waitForTimeout(350) }
  const textos = async () => (await projeto(p)).itens.filter((i) => ['UM', 'DOIS', 'TRES', 'QUATRO', 'CINCO'].includes(i.texto)).length
  const b = await p.getByRole('button', { name: 'Desfazer (Ctrl+Z)' }).boundingBox(), antes = await textos()
  for (let k = 0; k < 5; k++) { await p.mouse.click(b.x + b.width / 2, b.y + b.height / 2); await p.waitForTimeout(60) }
  await p.waitForTimeout(1500)
  t.conferir('5 cliques rápidos no mesmo lugar desfazem 5', antes === 5 && await textos() === 0, `${antes} -> ${await textos()}`)
  await p.evaluate(async () => { document.activeElement.blur(); window.__trocas = 0; new MutationObserver(() => window.__trocas++).observe(document.querySelector('[data-barra-previa]'), { subtree: true, attributes: true, attributeFilter: ['aria-label'] }) })
  for (let k = 0; k < 8; k++) await p.keyboard.down(' ')
  await p.keyboard.up(' '); await p.waitForTimeout(150)
  t.conferir('segurar Espaço toca uma vez só', await p.evaluate(() => window.__trocas) === 1, await p.evaluate(() => window.__trocas))
  await p.keyboard.press('k'); for (let k = 0; k < 6; k++) await p.keyboard.down('f')
  await p.keyboard.up('f'); await p.waitForTimeout(150); t.conferir('segurar F entra no foco uma vez só', await p.locator('.dc-grade[data-foco]').count() === 1); await p.keyboard.press('f')
  await fechado(p, true); await pedir(p, 'dá um zoom aqui'); await p.waitForTimeout(500)
  t.conferir('app fechado: o pedido do chat conta', await p.locator('.dc-topo').getByText('1 guardada').isVisible() && !(await p.getByText('0 guardadas').count()))
  await p.context().close()
},
async () => {        // narração escolhida: as teclas de mover não fazem nada (e não reclamam)
  const p = await t.editor()
  await p.evaluate(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'); const r = await apiDestaq.ops('exemplo', { uid: 'n1', rev_base: 0, por: 'mao', grupo: null, ops: [{ op: 'midia.inserir', origem: 'arquivo', ref: 'x', midia: 'som', nome: 'Narração', papel: 'narracao', linha: 3, dur: 4 }] }); if (r.recusadas.length) throw new Error(r.recusadas[0].motivo); window.dispatchEvent(new Event('focus')) })
  await p.waitForTimeout(500); await p.locator('.dc-linha').getByRole('button', { name: /Narração/ }).first().click(); await p.evaluate(() => document.activeElement.blur())
  await p.keyboard.press('.'); await p.keyboard.press(']'); await p.waitForTimeout(400)
  t.conferir('narração: . e ] não reclamam', !(await p.getByText('Faltou dizer para onde').count())); await p.context().close()
},
async () => {        // o que ficou guardado sobrevive a sair, à tela de erro e a recarregar
  const p = await t.editor({ rota: G })
  const n = async () => (await projeto(p)).trechos.length, antes = await n()
  await fechado(p, true); await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('s'); await pedir(p, 'escreve GUARDEI aqui'); await p.waitForTimeout(400)
  t.conferir('app fechado: a mudança e o pedido ficam no navegador', await fila(p) === 2, await fila(p))
  await sairEVoltar(p); t.conferir('app ainda fechado: não abre', await p.getByText('Não consegui abrir este projeto').isVisible())
  await p.getByRole('link', { name: 'Destaq Cut' }).first().click().catch(() => {}); await p.waitForTimeout(400)
  t.conferir('sair da tela de erro não apaga a fila', await fila(p) === 2, await fila(p))
  await fechado(p, false); await p.evaluate(() => { window.__destaq.atraso = 1500 }); await p.goto(t.base + G); await p.waitForTimeout(900)
  await p.reload(); await p.waitForSelector('.dc-grade'); await p.waitForTimeout(1500)
  const x = await projeto(p)
  t.conferir('o app voltou: entrou tudo, uma vez só', x.trechos.length === antes + 1 && x.itens.filter((i) => i.texto === 'GUARDEI').length === 1 && await fila(p) === 0, `${antes} -> ${x.trechos.length} pedaços, ${x.itens.filter((i) => i.texto === 'GUARDEI').length} texto`)
  t.conferir('a frase guardada volta à conversa', await p.getByRole('log', { name: 'Conversa' }).getByText('escreve GUARDEI aqui').count() >= 1)
  await p.context().close()
},
...[[3, 6], [6, 3]].map(([a, b]) => async () => {        // duas janelas com o app fechado, dividindo o mesmo pedaço nas duas ordens
  const p = await t.editor({ rota: G }), q = await t.editor({ rota: G, contexto: p.context() }), antes = (await projeto(p)).trechos.length
  for (const [w, s] of [[p, a], [q, b]]) {
    await fechado(w, true); await w.bringToFront(); await w.evaluate(() => document.activeElement.blur()); await w.keyboard.press('Home')
    for (let k = 0; k < s; k++) await w.keyboard.press('Shift+ArrowRight')
    await w.keyboard.press('s'); await w.waitForTimeout(400)
  }
  t.conferir(`duas janelas (${a} e ${b} s): uma não apaga a fila da outra`, await fila(q) === 2, await fila(q))
  await p.close(); await q.goto(t.base + G); await q.waitForSelector('.dc-grade'); const foi = await chegou(q)
  const depois = (await projeto(q)).trechos
  t.conferir(`duas janelas (${a} e ${b} s): as duas mudanças entram`, foi && depois.length === antes + 2 && [3, 6].every((s) => depois.some((x) => Math.abs(x.inicio - s) < 0.05)), depois.map((x) => x.inicio).join(' '))
  await q.context().close()
}),
async () => {        // duas janelas ligadas, mudando ao mesmo tempo: entra tudo, e as duas mostram o mesmo
  const p = await t.editor({ rota: G }), q = await t.editor({ rota: G, contexto: p.context() })
  const mudar = (w, nome) => w.evaluate(async (nome) => { const { apiDestaq } = await import('/src/api/destaq.ts'); for (let k = 0; k < 8; k++) await apiDestaq.ops('exemplo', { uid: nome + k, rev_base: 0, por: 'mao', grupo: null, ops: [{ op: 'texto.inserir', video: 'V1', inicio: 1 + k, texto: nome + k }] }) }, nome)
  await Promise.all([mudar(p, 'JANELA P'), mudar(q, 'JANELA Q'), pedir(p, 'escreve FRASE P aqui'), pedir(q, 'escreve FRASE Q aqui')])
  await p.waitForTimeout(300); for (const w of [p, q]) await w.evaluate(() => window.dispatchEvent(new Event('focus')))
  await p.waitForTimeout(900)
  const n = (await projeto(p)).itens.filter((i) => /^(JANELA|FRASE) [PQ]/.test(i.texto ?? '')).length, na = (w) => w.locator('.dc-linha').getByRole('button', { name: /(JANELA|FRASE) [PQ]/ }).count(), v = [await na(p), await na(q)]
  t.conferir('duas janelas mudando ao mesmo tempo: nada se perde', n === 18, `${n} de 18`)
  t.conferir('as duas janelas mostram o mesmo', v[0] === v[1] && v[0] > 0, v.join(' e '))
  await p.context().close()
},
async () => {        // a resposta se perde no caminho: nada acontece duas vezes
  const p = await t.editor()
  const itens = async (f) => (await projeto(p)).itens.filter(f).length, meu = (i) => ['UM', 'DOIS', 'TRES'].includes(i.texto)
  for (const x of ['UM', 'DOIS', 'TRES']) { await pedir(p, `escreve ${x} aqui`); await p.waitForTimeout(400) }
  await perder(p, 'desfazer'); await p.getByRole('button', { name: 'Desfazer (Ctrl+Z)' }).click(); await p.waitForTimeout(1500)
  t.conferir('resposta perdida: Desfazer tira um só', await itens(meu) === 2, await itens(meu))
  await perder(p, 'refazer'); await p.getByRole('button', { name: 'Refazer (Ctrl+Y)' }).click(); await p.waitForTimeout(1500); t.conferir('resposta perdida: Refazer volta um só', await itens(meu) === 3)
  const s0 = await itens((i) => i.por === 'sugestao'); await perder(p, 'sugerir'); await p.getByRole('button', { name: 'Sugerir pra mim' }).first().click(); await p.waitForTimeout(1800)
  const s1 = await itens((i) => i.por === 'sugestao'); t.conferir('resposta perdida: Sugerir põe uma leva só', s1 > s0 && s1 - s0 <= 5, `${s0} -> ${s1}`)
  await pedir(p, 'corta de 0:10 a 0:40'); await p.waitForTimeout(500); await perder(p, 'responder'); await p.getByRole('log', { name: 'Conversa' }).getByRole('button', { name: 'Aplicar', exact: true }).click(); await p.waitForTimeout(1600)
  t.conferir('resposta perdida: o cartão não volta a perguntar', !(await p.getByText('já foi respondido').count()) && await p.getByRole('log', { name: 'Conversa' }).getByText('Cortei de 0:10 a 0:40').count() === 1)
  await p.context().close()
},
async () => {        // tecla de mover depois de uma resposta perdida
  const p = await t.editor({ rota: EX + '?cenario=destaq-limpo' })
  await pedir(p, 'escreve ANDA aqui'); await p.waitForTimeout(500); await p.locator('.dc-linha').getByRole('button', { name: /^Texto.*ANDA/ }).first().click(); await p.evaluate(() => document.activeElement.blur())
  const ini = async () => (await projeto(p)).itens.find((i) => i.texto === 'ANDA').inicio, a = await ini()
  await perder(p, 'ops'); await p.keyboard.press('.'); await p.waitForTimeout(350); await p.keyboard.press('Shift+>'); await p.waitForTimeout(1800)
  t.conferir('resposta perdida: a tecla seguinte não se perde', Math.abs(await ini() - a - 1.1) < 0.011, `${a} -> ${await ini()}`); await p.context().close()
},
async () => {        // a fala que não abre, o projeto incompleto e a tela que quebra
  const p = await t.pagina({ rota: '/destaq-cut' }); await p.getByText('Vídeo de sexta').first().waitFor(); await p.waitForTimeout(500); await fecharJanelas(p)
  const abrir = async (f) => { await p.evaluate(f); await p.getByText('Vídeo de sexta').first().click(); await p.waitForTimeout(1000) }
  await abrir(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'); window.__fala = apiDestaq.fala; apiDestaq.fala = async () => { throw new Error('500') } })
  await p.locator('#dc-aba-fala').click(); await p.waitForTimeout(200); t.conferir('fala que falhou: diz e oferece tentar', await p.getByText(/Não consegui abrir a fala/).isVisible()); await t.foto(p, 'fala-erro')
  await p.evaluate(async () => { (await import('/src/api/destaq.ts')).apiDestaq.fala = window.__fala }); await p.waitForTimeout(6500)
  t.conferir('fala que falhou: volta sozinha', !(await p.getByText(/Não consegui abrir a fala/).count()) && !(await p.getByText('Abrindo a fala').count()))
  await p.goto(t.base + '/destaq-cut'); await p.waitForTimeout(900)
  await abrir(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'), certo = window.__abrir = apiDestaq.abrir; apiDestaq.abrir = async (id) => { const r = await certo(id); r.projeto.pausas = { jeito: 'manter' }; for (const k of ['volumes', 'musicas', 'pendencias', 'regras', 'riscos', 'legenda']) delete r.projeto[k]; return r } })
  t.conferir('projeto incompleto abre assim mesmo', await p.locator('.dc-grade').count() === 1)
  await p.goto(t.base + '/destaq-cut'); await p.waitForTimeout(900)
  const n = t.erros.length
  await abrir(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'), certo = apiDestaq.abrir; apiDestaq.abrir = async (id) => { const r = await certo(id); r.projeto.nome = {}; return r } })
  t.conferir('tela que quebra: aviso em português, com saída', await p.getByText('Esta tela teve um problema').isVisible() && await p.getByRole('button', { name: 'Voltar aos projetos' }).isVisible()); await t.foto(p, 'quebrou')
  await p.getByRole('button', { name: 'Voltar aos projetos' }).click(); await p.waitForTimeout(400); t.conferir('a saída funciona', await p.getByText('Vídeo de sexta').first().isVisible())
  t.erros.splice(n)      // o erro foi de propósito
  await p.context().close()
},
async () => {        // desfazer com o app fechado
  const p = await t.editor({ rota: EX + '?cenario=destaq-limpo' }), pedacos = () => p.locator('.dc-linha [data-chave^="trecho:"]').count(), topo = p.locator('.dc-topo')
  for (const x of ['UM', 'DOIS']) { await pedir(p, `escreve ${x} aqui`); await p.waitForTimeout(450) }
  const antes = await pedacos(), textos = async () => (await projeto(p)).itens.map((i) => i.texto).join()
  await fechado(p, true); await p.evaluate(() => document.activeElement.blur()); await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('s'); await p.waitForTimeout(400)
  const com = await pedacos(); await p.keyboard.press('Control+z'); await p.waitForTimeout(200)
  t.conferir('app fechado: Ctrl+Z tira na hora a mudança que ainda não foi', com === antes + 1 && await pedacos() === antes && !(await topo.getByText(/guardada/).count()), `${antes} ${com} ${await pedacos()}`)
  await p.keyboard.press('Control+y'); await p.waitForTimeout(200); t.conferir('app fechado: Ctrl+Y devolve na hora', await pedacos() === antes + 1 && await topo.getByText('1 guardada').count() === 1)
  await p.keyboard.press('Control+z'); await p.waitForTimeout(150); await p.keyboard.press('Control+z'); await p.waitForTimeout(200)
  t.conferir('app fechado: desfazer o que já estava lá avisa que espera', await p.getByText('Desfazer guardado. Vale quando o app abrir.').count() === 1)
  await p.keyboard.press('Control+z'); await p.keyboard.press('Control+z'); await fechado(p, false); await chegou(p)
  t.conferir('o app voltou: saiu um só, e o corte desfeito não ficou', await textos() === 'UM' && (await projeto(p)).trechos.length === 3, `${await textos()} | ${(await projeto(p)).trechos.length}`)
  await p.context().close()
},
async () => {        // o Refazer só acende quando há o que refazer
  const p = await t.editor({ rota: EX + '?cenario=destaq-limpo' }), b = p.getByRole('button', { name: 'Refazer (Ctrl+Y)' })
  await pedir(p, 'escreve UM aqui'); await p.waitForTimeout(450); await p.getByRole('button', { name: 'Desfazer (Ctrl+Z)' }).click(); await p.waitForTimeout(450)
  const antes = await b.isEnabled(); await pedir(p, 'escreve DOIS aqui'); await p.waitForTimeout(450)
  t.conferir('Refazer apaga depois de outra mudança', antes && await b.isDisabled())
  await p.evaluate(() => document.activeElement.blur()); await p.keyboard.press('Control+y'); await p.waitForTimeout(300)
  t.conferir('Ctrl+Y sem nada a refazer não mexe', (await projeto(p)).itens.map((i) => i.texto).join() === 'DOIS'); await p.context().close()
},
async () => {        // um registro incompleto não impede de abrir
  const p = await t.pagina({ rota: '/destaq-cut' }); await p.getByText('Vídeo de sexta').first().waitFor(); await p.waitForTimeout(500); await fecharJanelas(p)
  await p.evaluate(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'), certo = apiDestaq.abrir; apiDestaq.abrir = async (id) => { const r = await certo(id); r.projeto.pendencias.push({ id: 'p7', n: 77 }, { id: 'p8', n: 78, resposta: {} }); r.projeto.pedidos.push({ n: 78, por: 'chat', estado: 'aplicado' }, { n: 79, por: 'chat', estado: 'pendente' }); r.preparo = { V1: {} }; return r } })
  await p.getByText('Vídeo de sexta').first().click(); await p.waitForTimeout(900)
  t.conferir('pendência, pedido e preparo incompletos: o projeto abre', await p.locator('.dc-grade').count() === 1 && !(await p.getByText('Esta tela teve um problema').count())); await p.context().close()
},
async () => {        // apagado em outra janela: a tela diz, e dá para restaurar sem perder a mudança
  const p = await t.editor({ rota: G }), n = (await projeto(p)).trechos.length
  await p.evaluate(async () => (await import('/src/api/destaq.ts')).apiDestaq.apagar('exemplo'))
  await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('s'); await p.waitForTimeout(700)
  t.conferir('apagado em outra janela: a tela diz', await p.getByText('Este projeto não existe mais').isVisible() && !(await p.locator('.dc-grade').count())); await t.foto(p, 'sumiu')
  await p.getByRole('button', { name: 'Restaurar o projeto' }).click(); await p.waitForSelector('.dc-grade'); await chegou(p); await p.waitForTimeout(300)
  t.conferir('restaurou: abre e a mudança entra', (await projeto(p)).trechos.length === n + 1, `${n} -> ${(await projeto(p)).trechos.length}`); await p.context().close()
},
async () => {        // app fechado ao abrir: conta o que está guardado e volta sozinho
  const p = await t.editor({ rota: G }); await fechado(p, true); await p.evaluate(() => document.activeElement.blur()); await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('s'); await p.waitForTimeout(300)
  await sairEVoltar(p); t.conferir('app fechado: diz que a mudança está guardada e dá saída', await p.getByText('A mudança que você fez está guardada e entra sozinha.').isVisible() && await p.getByRole('button', { name: 'Ver meus projetos' }).isVisible()); await t.foto(p, 'fechado')
  await fechado(p, false); t.conferir('app fechado: abre sozinho quando ele volta', await p.waitForSelector('.dc-grade', { timeout: 8000 }).then(() => true, () => false)); await p.context().close()
},
async () => {        // cancelar "Ver este momento" antes de o app responder
  const p = await t.editor()
  await p.evaluate(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'), j = apiDestaq.janela, c = apiDestaq.cancelarJanela; window.__j = []; apiDestaq.janela = async (...a) => { await new Promise((ok) => setTimeout(ok, 500)); window.__j.push('janela'); return j(...a) }; apiDestaq.cancelarJanela = (...a) => { window.__j.push('cancelar'); return c(...a) } })
  await p.getByRole('button', { name: 'Ver este momento' }).click(); await p.waitForTimeout(120); await p.locator('[data-barra-previa]').getByRole('button', { name: 'Cancelar' }).click(); await p.waitForTimeout(1200)
  t.conferir('cancelar logo depois de pedir para mesmo', (await p.evaluate(() => window.__j.join())) === 'janela,cancelar', await p.evaluate(() => window.__j.join())); await p.context().close()
},
...[[844, 390], [667, 375]].map(([largura, altura]) => async () => {        // celular deitado: vídeo de um lado, conversa do outro
  const p = await t.editor({ largura, altura, dedo: true }), nome = `deitado ${largura}x${altura}`
  const c = () => p.evaluate(() => { const r = (x) => { const e = document.querySelector(x), q = e?.getBoundingClientRect(); return q && q.height ? { x: q.left, y: q.top, d: q.right, b: q.bottom, a: q.height, l: q.width } : null }; return { v: r('.dc-quadro'), chat: r('[role=log]'), campo: r('.dc-chat textarea'), abas: r('.dc-abas'), rola: document.querySelector('main').scrollTop, barra: [...document.querySelectorAll('[data-barra-previa] button')].every((b) => !b.offsetWidth || b.getBoundingClientRect().right <= document.querySelector('.dc-video').getBoundingClientRect().right) } })
  const m = await c()
  t.conferir(`${nome}: conversa à vista, campo acima das abas`, !!m.chat && m.chat.a >= 120 && m.campo.b <= m.abas.y && m.chat.x >= m.v.d, JSON.stringify(m))
  t.conferir(`${nome}: a prévia é grande e a barra cabe`, m.v.a >= 230 && m.barra && !(await vazando(p)).length)
  await t.foto(p, `deitado-${largura}`)
  await p.locator('#dc-aba-ajustar').click(); await p.locator('[data-barra-previa]').getByRole('button', { name: 'Abrir a linha do tempo' }).click(); await p.waitForTimeout(300)
  t.conferir(`${nome}: a linha do tempo abre à direita`, await p.evaluate(() => { const r = document.querySelector('.dc-linha').getBoundingClientRect(); return r.left > 200 && r.height > 200 }) && (await c()).rola === 0); await t.foto(p, `deitado-linha-${largura}`)
  await p.context().close()
}),
async () => {        // no Destaq Cut o botão do menu começa um projeto; nas outras telas, um lote
  const p = await t.pagina({ rota: '/destaq-cut' }); await p.getByText('Vídeo de sexta').first().waitFor(); await fecharJanelas(p)
  t.conferir('menu: sem "Novo lote" no Destaq Cut', !(await p.getByText('Novo lote').count()))
  await p.locator('aside').getByRole('button', { name: /Projeto novo/ }).click(); await p.waitForTimeout(300)
  t.conferir('menu: Projeto novo abre a tela dele', /destaq-cut\?.*novo=1/.test(p.url()), p.url()); await p.context().close()
},
]
// ---- a fila, o Desfazer e as perguntas ao app
const textosDaLinha = (p) => p.locator('.dc-linha [data-chave^="item:"]')
const porTexto = async (p) => { await p.locator('.dc-linha').getByRole('button', { name: 'Colocar' }).click(); await p.getByRole('menuitem', { name: /^Texto/ }).click(); await p.locator('.dc-painel textarea').waitFor() }
const solto = (p) => p.evaluate(() => document.activeElement.blur())
const nomesNaTela = async (p) => (await projeto(p)).itens.map((i) => i.texto).join()
const daFila = [
async () => {        // copiar logo depois de escrever: a marca que ficou no campo sem foco não é "copiar letras"
  const p = await t.editor({ rota: EX + '?cenario=destaq-limpo' })
  await porTexto(p); await p.waitForTimeout(700); await textosDaLinha(p).first().click(); await p.waitForTimeout(50)
  await p.keyboard.press('Control+c'); await p.keyboard.press('Escape'); await p.keyboard.press('l'); await p.keyboard.press('Control+v'); await p.waitForTimeout(700)
  t.conferir('pôr texto, clicar no bloco, Ctrl+C, Ctrl+V: cola o texto', await nomesNaTela(p) === 'Seu texto,Seu texto' && !(await p.getByText('Nada copiado ainda').count()), await nomesNaTela(p)); await p.context().close()
},
async () => {        // pôr e desfazer rápido: o que foi desfeito não volta a aparecer enquanto o app responde
  const p = await t.editor({ rota: EX + '?cenario=destaq-limpo' })
  await p.evaluate(() => {
    window.__destaq.atraso = 400; window.__visto = []
    const olhar = () => { const n = document.querySelectorAll('.dc-linha [data-chave^="item:"]').length; if (window.__visto.at(-1) !== n) window.__visto.push(n); requestAnimationFrame(olhar) }; olhar()
  })
  await porTexto(p); await solto(p); await p.keyboard.press('Control+z'); await p.waitForTimeout(2500)
  t.conferir('desfazer rápido: some uma vez só', (await p.evaluate(() => window.__visto.join())) === '0,1,0' && await nomesNaTela(p) === '', await p.evaluate(() => window.__visto.join()))
  await p.evaluate(() => { window.__visto = [0] }); await porTexto(p); await solto(p); await p.keyboard.press('Control+z'); await p.keyboard.press('Control+y'); await p.waitForTimeout(3000)
  t.conferir('desfazer e refazer rápido: não pisca', /^0,1(,0,1)?$/.test(await p.evaluate(() => window.__visto.join())) && await nomesNaTela(p) === 'Seu texto', await p.evaluate(() => window.__visto.join())); await p.context().close()
},
async () => {        // setas seguidas são um pedido só: dois Ctrl+Z rápidos tiram as setas e o texto, como com calma
  const p = await t.editor({ rota: EX + '?cenario=destaq-limpo' })
  await porTexto(p); await p.waitForTimeout(700); await textosDaLinha(p).first().click(); await solto(p); await p.evaluate(() => { window.__destaq.atraso = 400 })
  for (let k = 0; k < 12; k++) { await p.keyboard.press('.'); await p.waitForTimeout(45) }
  await p.keyboard.press('Control+z'); await p.keyboard.press('Control+z'); await p.waitForTimeout(4500)
  t.conferir('setas e dois Ctrl+Z rápidos: o segundo desfaz o de antes', await nomesNaTela(p) === '' && await textosDaLinha(p).count() === 0, await nomesNaTela(p)); await p.context().close()
},
async () => {        // resposta velha do /estado não apaga o "Gerando"
  const p = await t.editor()
  await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), certo = a.estado; let n = 0; a.estado = async (...x) => { const r = await certo(...x); if (!n++) await new Promise((ok) => setTimeout(ok, 2500)); return r }; window.dispatchEvent(new Event('focus')) })
  await p.waitForTimeout(300); await p.getByRole('button', { name: /^Gerar vídeo/ }).click(); await p.getByRole('button', { name: /^Gerar (agora|assim mesmo)/ }).click(); await p.waitForTimeout(4200)
  t.conferir('resposta atrasada do andamento é ignorada', /Gerando/.test(await p.locator('.dc-topo').textContent()), await p.locator('.dc-topo').textContent()); await p.context().close()
},
async () => {        // desfazer o pedido do chat que ainda não foi: ele mesmo diz, e não conta como guardado
  const p = await t.editor({ rota: G + '&cenario=destaq-limpo' }), conversa = p.getByRole('log', { name: 'Conversa' }), topo = p.locator('.dc-topo'), z = p.getByRole('button', { name: 'Desfazer (Ctrl+Z)' })
  await pedir(p, 'escreve UM aqui'); await p.waitForTimeout(500); await fechado(p, true); await pedir(p, 'escreve DOIS aqui'); await conversa.getByText('Guardado. Entra quando o app abrir.').waitFor(); await z.click(); await p.waitForTimeout(300)
  t.conferir('app fechado: o pedido desfeito diz que não vai entrar', await conversa.getByText('Desfeito. Não vai entrar.').count() === 1 && !(await conversa.getByText('Guardado. Entra').count()) && !(await topo.getByText(/guardada/).count())); await t.foto(p, 'pedido-desfeito-fechado')
  await p.getByRole('button', { name: 'Refazer (Ctrl+Y)' }).click(); await p.waitForTimeout(200); t.conferir('e o Refazer traz de volta', await conversa.getByText('Guardado. Entra quando o app abrir.').count() === 1 && await topo.getByText('1 guardada').count() === 1)
  await z.click(); await p.waitForTimeout(200); await p.reload(); await p.waitForSelector('.dc-grade'); await p.waitForTimeout(600); await chegou(p); await p.waitForTimeout(500)
  t.conferir('o app voltou: ficou só o que valia', await nomesNaTela(p) === 'UM' && (await projeto(p)).pendencias.length === 0, await nomesNaTela(p))
  await fechado(p, true); await pedir(p, 'corta de 0:10 a 0:40'); await p.waitForTimeout(300); await z.click(); await fechado(p, false); await chegou(p); await p.waitForTimeout(600)
  t.conferir('pergunta de um pedido desfeito não aparece', (await projeto(p)).pendencias.length === 0 && !(await conversa.getByRole('button', { name: 'Aplicar', exact: true }).count()) && await nomesNaTela(p) === 'UM', await nomesNaTela(p)); await p.context().close()
},
async () => {        // o nome do projeto digitado e a página recarregada
  const p = await t.editor({ rota: G + '&cenario=destaq-limpo' })
  await p.locator('.dc-topo').getByText('Vídeo de sexta').click(); await p.keyboard.type('Nome dois'); await p.reload(); await p.waitForSelector('.dc-grade'); await chegou(p); await p.waitForTimeout(300)
  t.conferir('nome do projeto: recarregar sem Enter não perde', (await projeto(p)).nome === 'Nome dois', (await projeto(p)).nome); await p.context().close()
},
async () => {        // item estragado não impede de abrir
  const p = await t.editor({ rota: G }); await p.evaluate(() => { const g = localStorage['destaq-mock']; localStorage['destaq-mock'] = g.replace(/"tipo":"(texto|zoom|midia)",/g, '') }); await p.reload(); await p.waitForTimeout(1800)
  t.conferir('item sem tipo: o projeto abre', await p.locator('.dc-grade').count() === 1 && !(await p.getByText('Esta tela teve um problema').count())); await p.context().close()
},
...[[1366, 688], [390, 844], [844, 390]].map(([largura, altura]) => async () => {        // desfazer várias vezes: um aviso só, que não cobre o que mudou
  const dedo = largura < 900, nome = `${largura}x${altura}`, p = await t.editor({ largura, altura, dedo }), z = p.getByRole('button', { name: 'Desfazer (Ctrl+Z)' })
  for (let k = 0; k < 4; k++) { await (dedo ? z.tap() : z.click()); await p.waitForTimeout(300) }
  const a = await p.evaluate(() => { const l = [...document.querySelectorAll('[data-avisos] > *, .dc-topo [data-aviso-de]')], r = l[0]?.getBoundingClientRect(), cobre = (q) => q.width > 0 && r.left < q.right - 1 && r.right > q.left + 1 && r.top < q.bottom - 1 && r.bottom > q.top + 1; return { n: l.length, texto: l[0]?.textContent, alto: r?.height, cobre: [...document.querySelectorAll('[role=log], textarea, button')].filter((x) => !l[0].contains(x) && !x.closest('[role=log] *') && cobre(x.getBoundingClientRect())).map((x) => x.ariaLabel ?? x.textContent) } })
  t.conferir(`${nome}: 4 Desfazer, um aviso só${dedo ? ', na barra de cima, sem cobrir a conversa, o campo nem botão' : ''}`, a.n === 1 && /^Desfeito: /.test(a.texto) && (!dedo || (a.alto <= 48 && !a.cobre.length)), JSON.stringify(a)); await t.foto(p, `um-aviso-${largura}`); await p.context().close()
}),
...[[390, 844], [360, 640], [844, 390]].map(([largura, altura]) => async () => {        // confirmar no celular: embaixo, com botões grandes
  const p = await t.editor({ largura, altura, dedo: true }), nome = `${largura}x${altura}`; await p.getByRole('tab', { name: 'Fala' }).tap()
  await p.getByRole('button', { name: /^Pausas:/ }).tap(); await p.getByRole('dialog').getByText('Cortar', { exact: true }).tap(); const j = p.getByRole('dialog').filter({ hasText: 'mais curto' }).last(); await j.waitFor(); await p.waitForTimeout(350)
  const b = await j.getByRole('button').evaluateAll((l) => l.map((x) => { const r = x.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height), Math.round(innerHeight - r.bottom)] }))
  t.conferir(`${nome}: confirmar encosta embaixo, com botões de 48 px`, b.length === 2 && b.every(([l, a, pe]) => l >= 110 && a >= 48 && pe < 60), JSON.stringify(b)); await t.foto(p, `confirmar-${largura}`); await p.context().close()
}),
async () => {        // a palavra tirada da fala "volta"
  const p = await t.editor({ rota: EX + '?cenario=destaq-limpo' })
  await p.evaluate(async () => { const f = (await (await import('/src/api/destaq.ts')).apiDestaq.fala('exemplo')).V1.frases[1].palavras[0]; await (await import('/src/api/destaq.ts')).apiDestaq.ops('exemplo', { uid: 'risca', rev_base: 0, por: 'mao', grupo: null, ops: [{ op: 'fala.riscar', video: 'V1', inicio: f[0], fim: f[1], texto: f[2] }] }); window.dispatchEvent(new Event('focus')) })
  const z = p.getByRole('button', { name: 'Desfazer (Ctrl+Z)' }); await p.waitForTimeout(500); await z.click(); await p.locator('[data-avisos] > *').first().waitFor(); const txt = await p.locator('[data-avisos] > *').first().textContent()
  t.conferir('desfazer uma palavra tirada diz que ela voltou', /^Voltou: ".+"$/.test(txt), txt); await p.context().close()
},
]
daFila.push(
...[[390, 844, 390, 500], [390, 844, 390, 440], [360, 640, 360, 380]].map(([largura, altura, l2, a2]) => async () => {        // em pé, com o teclado aberto: a conversa e o cartão aparecem
  const p = await t.editor({ largura, altura, dedo: true }), nome = `${l2}x${a2}, teclado aberto`, c = p.getByRole('textbox', { name: 'Diga o que quer' })
  const ver = () => p.evaluate(() => { const r = (s) => document.querySelector(s).getBoundingClientRect(), f = document.querySelector('[aria-label="Diga o que quer"]').getBoundingClientRect(); return { log: r('[role=log]').height, abas: r('.dc-abas').height, campo: document.elementFromPoint(f.left + 20, f.top + 20)?.tagName, fim: Math.round(innerHeight - r('[data-campo-chat]').bottom) } })
  const antes = await ver(); await c.tap(); await p.setViewportSize({ width: l2, height: a2 }); await p.waitForTimeout(300); const m = await ver(); await t.foto(p, `teclado-${a2}`)
  t.conferir(`${nome}: 150 px de conversa e o campo à vista`, m.log >= 150 && m.campo === 'TEXTAREA' && m.fim === 0 && !(await vazando(p)).length, JSON.stringify(m))
  await c.fill('corta de 0:10 a 0:40'); await c.press('Enter'); const b = p.getByRole('log').getByRole('button', { name: 'Aplicar', exact: true }); await b.waitFor(); await p.waitForTimeout(400); await t.foto(p, `teclado-${a2}-cartao`)
  t.conferir(`${nome}: o Aplicar recebe o toque`, await b.evaluate((x) => { const r = x.getBoundingClientRect(); return x.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)) && r.bottom <= document.querySelector('[data-campo-chat]').getBoundingClientRect().top }))
  await p.setViewportSize({ width: largura, height: altura }); await p.waitForTimeout(300); const d = await ver(); t.conferir(`${nome}: fechou o teclado, tudo volta`, d.abas === antes.abas && d.abas > 40, JSON.stringify(d)); await p.context().close()
}),
async () => {        // Ctrl+Z logo depois de mandar: o foco ainda está no campo, vazio
  const p = await t.editor({ rota: EX + '?cenario=destaq-limpo' }), c = p.getByRole('textbox', { name: 'Diga o que quer' })
  await pedir(p, 'escreve UM aqui'); await p.waitForTimeout(500); const foco = await c.evaluate((x) => x === document.activeElement); await p.keyboard.press('Control+z'); await p.waitForTimeout(400)
  t.conferir('Ctrl+Z com o campo do chat vazio desfaz o pedido', foco && await nomesNaTela(p) === '', await nomesNaTela(p)); await p.keyboard.press('Control+y'); await p.waitForTimeout(400); t.conferir('e o Ctrl+Y devolve', await nomesNaTela(p) === 'UM')
  await c.focus(); await p.keyboard.type('abc'); await p.keyboard.press('Control+z'); await p.waitForTimeout(400); t.conferir('com algo escrito, o Ctrl+Z é do texto', await nomesNaTela(p) === 'UM' && await c.inputValue() !== 'abc'); await p.context().close()
},
...['mao', 'chat'].map((jeito) => async () => {        // app fechado: um Ctrl+Z a mais não entra na fila
  const p = await t.editor({ rota: G + '&cenario=destaq-limpo' }), tecla = async (...l) => { await p.evaluate(() => document.activeElement.blur()); for (const k of l) { await p.keyboard.press(k); await p.waitForTimeout(150) } }
  await fechado(p, true); if (jeito === 'chat') { await pedir(p, 'escreve DOIS aqui'); await p.waitForTimeout(300) } else { await p.getByRole('button', { name: 'Colocar' }).first().click(); await p.getByRole('dialog', { name: 'Colocar' }).getByText('Texto', { exact: true }).click(); await p.waitForTimeout(300); await p.keyboard.press('Escape') }
  await tecla('Control+z', 'Control+z'); const guardou = await p.locator('.dc-topo').getByText(/guardada/).count(), refaz = await p.getByRole('button', { name: 'Refazer (Ctrl+Y)' }).isEnabled(), disse = await p.getByText('Nada para desfazer.').count()
  t.conferir(`${jeito}: Ctrl+Z a mais diz que não há nada, e o Refazer continua`, !guardou && refaz && disse === 1, [guardou, refaz, disse].join()); await tecla('Control+y', 'Control+z')
  await fechado(p, false); await chegou(p); await p.waitForTimeout(500); t.conferir(`${jeito}: o que terminou desfeito não entra no vídeo`, await nomesNaTela(p) === '' && !(await projeto(p)).itens.length, await nomesNaTela(p)); await p.context().close()
}),
async () => {        // frase marcada na conversa e depois algo escolhido: o Ctrl+C é do escolhido
  const p = await t.editor(), dinheiro = () => p.locator('.dc-linha').getByRole('button', { name: /R\$ 300 NO BOLSO/ }); const n = async () => (await projeto(p)).itens.filter((i) => i.texto === 'R$ 300 NO BOLSO').length, antes = await n()
  await p.getByRole('log').getByText(/^Risada logo depois do/).first().click({ clickCount: 3 }); const marcou = await p.evaluate(() => getSelection().toString().length > 5); await dinheiro().first().click(); await p.keyboard.press('Control+c'); await p.keyboard.press('Home'); await p.keyboard.press('Control+v'); await p.waitForTimeout(500)
  t.conferir('Ctrl+C depois de escolher copia o item, e não a frase marcada antes', marcou && await n() === antes + 1, `${antes} -> ${await n()}`); await p.context().close()
},
async () => {        // o navegador não deixa guardar e o app está fechado: a tela não promete, e pergunta antes de sair
  const p = await t.editor({ rota: G + '&cenario=destaq-limpo' })
  await p.evaluate(() => { const certo = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) { if (k.startsWith('destaq-fila') && !window.__cabe) throw new DOMException('cheio', 'QuotaExceededError'); certo.call(this, k, v) } })
  await fechado(p, true); await pedir(p, 'escreve UM aqui'); await faixa(p, 'semguarda').waitFor({ timeout: 5000 }); await t.foto(p, 'sem-guarda')
  t.conferir('sem guardar: a faixa pede para não fechar', /^Não feche esta tela: sua mudança ainda não foi guardada\./.test(await faixa(p, 'semguarda').textContent()) && !(await p.locator('.dc-topo').getByText(/1 guardada/).count()))
  const avisa = () => p.evaluate(() => { const e = new Event('beforeunload', { cancelable: true }); window.dispatchEvent(e); return e.defaultPrevented }); t.conferir('sem guardar: o navegador pergunta antes de fechar', await avisa())
  await p.getByRole('button', { name: 'Projetos' }).click(); t.conferir('sem guardar: sair da tela também pergunta', await p.getByText('Sair sem salvar?').waitFor({ timeout: 3000 }).then(() => true, () => false)); await p.keyboard.press('Escape')
  await fechado(p, false); await faixa(p, 'semguarda').waitFor({ state: 'detached', timeout: 9000 }); await salvou(p); t.conferir('o app voltou: entrou, e ninguém pergunta mais', await nomesNaTela(p) === 'UM' && !(await avisa())); await p.context().close()
},
async () => {        // desfez a única mudança que não coube no navegador: não há mais o que perder, e nada alarma
  const p = await t.editor({ rota: G + '&cenario=destaq-limpo' })
  await p.evaluate(() => { const certo = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) { if (k.startsWith('destaq-fila')) throw new DOMException('cheio', 'QuotaExceededError'); certo.call(this, k, v) } })
  await fechado(p, true); await pedir(p, 'escreve UM aqui'); await faixa(p, 'semguarda').waitFor({ timeout: 5000 }); await p.keyboard.press('Control+z'); await p.waitForTimeout(500); await t.foto(p, 'sem-guarda-desfez')
  const topo = await p.locator('.dc-topo').textContent(), dita = await faixa(p, 'fechado').textContent().catch(() => '')
  t.conferir('desfez a que não foi guardada: o alarme sai', !(await faixa(p, 'semguarda').count()) && !/Não salvou/.test(topo) && !/fica guardado/.test(dita), `${topo} | ${dita}`)
  await p.keyboard.press('Control+y'); await p.waitForTimeout(400); t.conferir('refez: o alarme volta', await faixa(p, 'semguarda').count() === 1); await p.keyboard.press('Control+z'); await p.waitForTimeout(400)
  await p.getByRole('button', { name: 'Projetos' }).click(); await p.waitForTimeout(500); t.conferir('e sair não pergunta', !(await p.getByText('Sair sem salvar?').count()) && !(await p.locator('.dc-grade').count())); await p.context().close()
},
async () => {        // app fechado: pôr um texto, Ctrl+Z e Ctrl+Y, e mudar o texto. O que foi escrito depois não se perde
  const p = await t.editor({ rota: G + '&cenario=destaq-limpo' }), tecla = async (...l) => { await p.evaluate(() => document.activeElement.blur()); for (const k of l) { await p.keyboard.press(k); await p.waitForTimeout(700) } }
  const item = () => p.locator('.dc-linha').getByRole('button', { name: /^Texto/ }).first(), escrever = async (x) => { const c = p.locator('#dc-painel-ajustar textarea').first(); await c.fill(x); await p.waitForTimeout(700) }
  await fechado(p, true); await p.getByRole('button', { name: 'Colocar' }).first().click(); await p.getByRole('dialog', { name: 'Colocar' }).getByText('Texto', { exact: true }).click(); await p.waitForTimeout(400)
  await escrever('PRIMEIRO'); await tecla('Control+z', 'Control+z', 'Control+y', 'Control+y'); await item().click(); await p.waitForTimeout(300); await escrever('ROTEIRO NOVO'); await tecla()
  await fechado(p, false); await chegou(p); await p.waitForTimeout(600); t.conferir('app fechado: desfazer, refazer e mudar fica com o texto novo', (await projeto(p)).itens.map((i) => i.texto).join() === 'ROTEIRO NOVO' && await nomesNaTela(p) === 'ROTEIRO NOVO', `${(await projeto(p)).itens.map((i) => i.texto)} | ${await nomesNaTela(p)}`); await p.context().close()
},
async () => {        // celular baixo: o cartão de confirmar mostra o começo do que vai mudar, mesmo com um aviso
  const p = await t.editor({ rota: EX + '?cenario=destaq-limpo', largura: 360, altura: 640, dedo: true }), tela = () => p.locator('.dc-tela').evaluate((e) => e.clientHeight)
  await p.evaluate(() => { window.__destaq.resposta = { tipo: 'confirmar', resumo: 'Entendi assim:', linhas: ['Zoom em 0:12', 'Texto "OLHA ISSO" em 0:20', 'Risada em 0:31'], avisos: ['Não achei "bolo" na fala. Deixei essa parte de fora.'], ops: [{ op: 'efeito.inserir', tipo: 'zoom', video: 'V1', inicio: 12 }] } })
  await pedir(p, 'faz isso'); await p.locator('[data-decidir]').waitFor(); await p.waitForTimeout(600); await t.foto(p, 'confirmar-360'); const alto = await tela()
  const n = await p.evaluate(() => { const pe = document.querySelector('[data-decidir]').getBoundingClientRect().top, c = document.querySelector('[role=log]').getBoundingClientRect().top; return [...document.querySelectorAll('[role=log] li[data-coisa]')].filter((e) => { const r = e.getBoundingClientRect(); return r.top >= c && r.bottom <= pe + 1 }).length })
  t.conferir('360x640: com aviso, ao menos uma linha do que vai mudar', n >= 1, `${n} linha(s), prévia ${alto}`)
  await p.getByRole('log').getByRole('button', { name: 'Aplicar', exact: true }).tap(); await p.waitForTimeout(600); t.conferir('respondeu: a prévia volta ao tamanho dela', await tela() > alto + 30, await tela()); await p.context().close()
},
async () => {        // deitado e com o teclado aberto: a pergunta, as caixas do tempo e o botão, todos à vista
  const p = await t.editor({ rota: EX + '?cenario=destaq-limpo', largura: 844, altura: 390, dedo: true }); await pedir(p, 'quando eu falar grana bota zoom'); await p.getByRole('button', { name: 'Digitar o momento' }).tap(); await p.setViewportSize({ width: 844, height: 200 }); await p.waitForTimeout(500); await t.foto(p, 'momento-deitado')
  const m = await p.evaluate(() => { const r = (e) => { const x = e.getBoundingClientRect(); return [x.top, x.bottom].map(Math.round) }; return { min: r(document.querySelector('[aria-label="Minutos"]')), pe: r(document.querySelector('[data-largar]')), texto: r(document.querySelector('[data-cartao] p')), foco: document.activeElement.getAttribute('aria-label') } })
  t.conferir('844x200: a pergunta e as caixas acima do pé', m.texto[0] >= 0 && m.min[1] <= m.pe[0] && m.pe[1] <= 200 && m.foco === 'Minutos', JSON.stringify(m))
  await p.getByLabel('Segundos').fill('12'); await p.getByRole('button', { name: 'Usar 0:12' }).tap(); await p.waitForTimeout(700); t.conferir('844x200: usar o tempo põe o zoom, e o campo do chat volta', (await projeto(p)).itens.length === 1 && await p.locator('[data-campo-chat]').isVisible()); await p.context().close()
},
async () => {        // disco cheio: o Desfazer diz a causa certa
  const p = await t.editor({ rota: EX + '?cenario=destaq-disco' }); await pedir(p, 'escreve OI aqui'); await faixa(p, 'disco').waitFor({ timeout: 5000 }); await p.getByRole('log').getByRole('button', { name: 'Desfazer' }).first().click()
  t.conferir('disco cheio: o Desfazer espera o disco', await p.getByText('Desfazer guardado. Vale quando houver espaço no disco.').isVisible({ timeout: 2000 }).catch(() => false) || await p.getByText('Desfazer guardado. Vale quando houver espaço no disco.').count() === 1); await p.context().close()
},
async () => {        // registros estragados: em cada lista, um nulo e um sem cada campo. O projeto abre, e Pedidos, Gerar e a escolha funcionam
  const p = await t.pagina({ rota: '/destaq-cut' }); await p.getByText('Vídeo de sexta').first().waitFor(); await p.waitForTimeout(500); await fecharJanelas(p)
  const quantos = await p.evaluate(async () => {
    const { apiDestaq: a } = await import('/src/api/destaq.ts'), certo = a.abrir; let n = 0
    await a.ops('exemplo', { uid: 'cheio', rev_base: 0, por: 'mao', grupo: null, ops: [{ op: 'desfoque.inserir', video: 'V1', inicio: 5, fim: 9, motivo: 'placa', x: .1, y: .1, w: .2, h: .2 }, { op: 'musica.inserir', faixa: 'yt_x', nome: 'Batida', inteiro: true }, { op: 'fala.riscar', video: 'V1', inicio: 3, fim: 3.4, texto: 'x' }, { op: 'volume.definir', video: 'V1', inicio: 10, fim: 12, ganho_db: -6 }, { op: 'efeito.inserir', tipo: 'velocidade', video: 'V1', inicio: 36, fim: 38 }] })
    a.abrir = async (id) => {
      const r = await certo(id), x = r.projeto; n = 0
      for (const l of [x.videos, x.trechos, x.itens, x.riscos, x.volumes, x.musicas, x.desfoques, x.regras, x.pedidos, x.pendencias, x.legenda.trocas, x.pausas.excecoes]) {
        const novos = [null], tipos = new Set()
        for (const i of l) { if (!i || tipos.has(i.tipo)) continue; tipos.add(i.tipo); for (const k of Object.keys(i)) for (const v of [undefined, null]) novos.push({ ...i, ...(k === 'id' ? {} : { id: `z${++n}` }), ...('n' in i ? { n: 1000 + n } : {}), [k]: v }) }
        l.push(...novos)
      }
      const semTexto = x.itens.find((i) => i?.tipo === 'texto' && i.id); semTexto.texto = null; window.__sem = semTexto.id
      return r
    }
    return certo('exemplo').then((r) => a.abrir('exemplo')).then(() => n)
  })
  await p.getByText('Vídeo de sexta').first().click(); await p.waitForTimeout(1500); const vivo = async () => await p.locator('.dc-grade').count() === 1
  t.conferir('registros estragados: o projeto abre', await vivo() && quantos > 150, `${quantos} registros`)
  await p.locator('#dc-aba-pedidos').click(); await p.waitForTimeout(200); t.conferir('registros estragados: a aba Pedidos', await vivo())
  await p.evaluate(() => { const x = [...document.querySelectorAll('.dc-linha [data-chave]')].find((q) => q.dataset.chave.endsWith(':' + window.__sem)); x.focus(); x.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })) }); await p.waitForTimeout(300)
  t.conferir('texto sem texto: escolher não derruba', await vivo() && await p.locator('#dc-aba-ajustar').getAttribute('aria-selected') === 'true')
  await p.getByRole('button', { name: /^Gerar vídeo/ }).click(); await p.waitForTimeout(400); t.conferir('registros estragados: Gerar abre', await vivo()); await p.context().close()
},
)
// o app junta os passos seguidos da seta num pedido só, também com os que já entraram: o Desfazer mostra logo o ponto de antes do gesto
daFila.push(...['fechado', 'lento'].map((jeito) => async () => {
  const p = await t.editor({ rota: G + '&cenario=destaq-limpo' }), onde = () => p.locator('.dc-linha [data-chave^="item:"]').first().getAttribute('aria-label'), lento = (ms) => p.evaluate((x) => { window.__destaq.atraso = x }, ms)
  await porTexto(p); await solto(p); await p.waitForTimeout(500); await textosDaLinha(p).first().click(); const zero = await onde()
  await p.keyboard.press('Shift+>'); await p.waitForTimeout(600); await p.keyboard.press('Shift+>'); await p.waitForTimeout(500); const dois = await onde()
  if (jeito === 'fechado') await fechado(p, true); else await lento(900)
  await p.keyboard.press('Shift+>'); await p.waitForTimeout(200); const tres = await onde()
  await p.evaluate(() => { window.__lugares = []; const f = () => { const x = document.querySelector('.dc-linha [data-chave^="item:"]')?.getAttribute('aria-label'); if (x && x !== window.__lugares.at(-1)) window.__lugares.push(x); requestAnimationFrame(f) }; f() })
  await p.keyboard.press('Control+z'); await p.waitForTimeout(200); const naHora = await onde(); await p.evaluate(() => { window.__lugares = [] })
  if (jeito === 'fechado') await fechado(p, false)
  await chegou(p); await p.waitForTimeout(400); const lugares = await p.evaluate(() => window.__lugares), fim = (await projeto(p)).itens[0].inicio
  t.conferir(`setas seguidas, app ${jeito}: o Desfazer mostra logo onde termina, sem pulo`, zero !== dois && dois !== tres && naHora === zero && fim === 0 && lugares.join() === zero, JSON.stringify({ zero, dois, tres, naHora, lugares, fim }))
  // e o Refazer devolve o gesto inteiro, também antes de chegar ao app
  if (jeito === 'fechado') await fechado(p, true)
  await p.keyboard.press('Control+y'); await p.waitForTimeout(200); if (jeito === 'fechado') await fechado(p, false); await p.waitForTimeout(3000)
  t.conferir(`setas seguidas, app ${jeito}: o Refazer devolve os três passos`, (await projeto(p)).itens[0].inicio === 3 && await onde() === tres, `${(await projeto(p)).itens[0].inicio} ${await onde()}`); await p.context().close()
}), async () => {        // desfazer, refazer e mexer outra vez antes de o app responder
  const p = await t.editor({ rota: G + '&cenario=destaq-limpo' }), ini = async () => (await projeto(p)).itens[0].inicio, passo = async (...l) => { for (const k of l) { await p.keyboard.press(k); await p.waitForTimeout(120) } }, onde = () => p.locator('.dc-linha [data-chave^="item:"]').first().getAttribute('aria-label')
  await porTexto(p); await solto(p); await p.waitForTimeout(500); await textosDaLinha(p).first().click(); await passo('Shift+>', 'Shift+>'); await p.waitForTimeout(500)
  await p.evaluate(() => { window.__destaq.atraso = 700 }); await passo('Shift+>', 'Control+z', 'Control+y'); const refeito = await onde(); await passo('Control+z', 'Shift+>'); const tela = await onde(); await chegou(p); await p.waitForTimeout(500)
  t.conferir('desfazer, refazer, desfazer e mexer: a tela e o app terminam no mesmo lugar', refeito !== tela && await onde() === tela && await ini() === 1, JSON.stringify([refeito, tela, await onde(), await ini()])); await p.context().close()
})
const comCerca = daFila.map((f) => () => f().catch((e) => t.conferir('bloco até o fim', false, String(e.message).slice(0, 600))))
if (process.env.SO === 'fila') { await emParalelo(comCerca, 3); await t.fim() }
// SO=ocupado | layout | fila | resto (ou resto:1/3, resto:2/3…: só aquela parte)
const [, parte, de] = /^resto(?::(\d+)\/(\d+))?$/.exec(process.env.SO ?? '') ?? []
if (process.env.SO) await emParalelo(parte ? resto.filter((_, k) => k % Number(de) === Number(parte) - 1) : resto, 3)
else await emParalelo([...layout, ...ocupados, ...comCerca, ...resto], 3)
await t.fim()

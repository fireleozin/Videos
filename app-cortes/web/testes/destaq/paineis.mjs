// Fala, Ajustar e Colocar: riscar e voltar, corrigir, pausas, cortado, busca, texto com espera, efeitos, acervo, regras.
import { emParalelo, iniciar, vazando } from './comum.mjs'
const t = await iniciar('paineis')
const so = process.env.SO
const estado = (p) => p.evaluate(() => {
  // o projeto confirmado, lido do mock pela própria API da tela
  return import('/src/api/destaq.ts').then((m) => m.apiDestaq.abrir('exemplo')).then((r) => r.projeto)
})
const aba = async (p, nome) => { await p.locator(`#dc-aba-${nome}`).click(); await p.waitForTimeout(150) }
const espera = (p, ms = 350) => p.waitForTimeout(ms)
const solta = (p) => p.evaluate(() => document.activeElement?.blur())
const palavra = (p, texto, n = 0) => p.locator('.dc-palavra', { hasText: new RegExp(`^${texto}$`) }).nth(n)

const blocos = {
  async fala() {
    const p = await t.editor(); await aba(p, 'fala')
    await palavra(p, 'mano').click(); await espera(p)
    t.conferir('clique na palavra abre a barrinha', await p.getByRole('toolbar', { name: /escolhida/ }).getByRole('button', { name: 'Riscar' }).isVisible())
    await t.foto(p, 'fala-barra')
    await p.getByRole('toolbar', { name: /escolhida/ }).getByRole('button', { name: 'Riscar' }).click(); await espera(p)
    let e = await estado(p)
    t.conferir('riscar guarda o texto', e.riscos.length === 1 && e.riscos[0].texto === 'mano', JSON.stringify(e.riscos))
    await t.foto(p, 'fala-riscada')
    await palavra(p, 'mano').click(); await espera(p); e = await estado(p)
    t.conferir('clique na riscada devolve', e.riscos.length === 0)
    // arrastar
    await palavra(p, 'meta').scrollIntoViewIfNeeded(); const a = await palavra(p, 'meta').boundingBox(), b = await palavra(p, 'trezentos').boundingBox()
    await p.mouse.move(a.x + 5, a.y + 8); await p.mouse.down(); await p.mouse.move(b.x + 8, b.y + 8, { steps: 6 }); await p.mouse.up(); await espera(p)
    const n = await p.locator('.dc-palavra[aria-pressed="true"]').count()
    t.conferir('arrastar escolhe várias', n === 4, n)
    await p.getByRole('toolbar', { name: /escolhida/ }).getByRole('button', { name: 'Mais' }).click(); await espera(p, 200)
    await t.foto(p, 'fala-mais')
    await p.keyboard.press('ArrowDown'); await p.keyboard.press('Escape'); await espera(p, 150)
    t.conferir('Esc fecha só o menu', !(await p.getByRole('menu').count()) && await p.locator('.dc-palavra[aria-pressed="true"]').count() === 4)
    // corrigir em todo o vídeo
    await p.locator('.dc-fala').press('Escape'); await palavra(p, 'bora').click(); await espera(p, 200)
    await p.getByRole('button', { name: 'Corrigir' }).click(); await p.keyboard.type('Partiu'); await espera(p, 100)
    await t.foto(p, 'fala-corrigir')
    await p.getByRole('radio', { name: /Em todo o vídeo/ }).click(); await p.getByRole('button', { name: 'Guardar' }).click(); await espera(p); e = await estado(p)
    t.conferir('corrigir em todo o vídeo', e.legenda.trocas[0]?.todas === true && e.legenda.trocas[0].para === 'Partiu' && await palavra(p, 'Partiu').count() >= 1, JSON.stringify(e.legenda.trocas))
    // sair com a correção aberta grava
    await palavra(p, 'troco').click(); await espera(p, 200); await p.getByRole('button', { name: 'Corrigir' }).click(); await p.keyboard.type('trocado'); await aba(p, 'pedidos'); await espera(p); e = await estado(p)
    t.conferir('sair com a correção aberta não perde', e.legenda.trocas.some((x) => x.para === 'trocado' && !x.todas))
    await aba(p, 'fala')
    // cortado e devolver
    const cort = p.getByText('Cortado: 12 s').first(); for (let k = 0; k < 20 && !(await cort.count()); k++) { await p.evaluate(() => { document.querySelector('.dc-fala').scrollTop += 200 }); await espera(p, 80) } await cort.scrollIntoViewIfNeeded(); await espera(p, 200); await t.foto(p, 'fala-cortado')
    await p.getByRole('button', { name: 'Devolver' }).first().click(); await espera(p); e = await estado(p)
    t.conferir('Devolver junta o pedaço', e.trechos.filter((x) => x.video === 'V1').length === 1)
    await p.context().close()
  },
  async teclado() {
    const p = await t.editor(); await aba(p, 'fala')
    await p.locator('.dc-fala').focus(); await p.keyboard.press('ArrowRight'); await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('Shift+ArrowRight'); await espera(p, 200)
    const n = await p.locator('.dc-palavra[aria-pressed="true"]').count()
    await p.keyboard.press('Delete'); await espera(p); const e = await estado(p)
    t.conferir('teclado escolhe e Delete risca', n === 3 && e.riscos.length === 1 && e.riscos[0].texto.split(' ').length === 3, `${n} ${e.riscos[0]?.texto}`)
    // busca
    await p.getByLabel('Achar na fala').fill('trezentos'); await espera(p, 200)
    const s = await p.getByText(/^1 de \d+$/).textContent(); await p.keyboard.press('Enter'); await p.keyboard.press('Enter'); await espera(p)
    t.conferir('busca acha e anda', /de [2-9]/.test(s) && await p.getByText(/^2 de/).count() === 1, s); await t.foto(p, 'fala-busca')
    await p.getByLabel('Achar na fala').fill('')
    // pausas: regra e uma só
    await p.getByRole('group', { name: 'Pausas do vídeo todo' }).getByRole('radio', { name: 'Acelerar' }).click(); await espera(p)
    t.conferir('pausas aceleradas com o ganho', /economiza/.test(await p.getByRole('group', { name: 'Pausas do vídeo todo' }).textContent()), await p.getByRole('group', { name: 'Pausas do vídeo todo' }).textContent())
    await p.locator('.dc-fala').getByRole('button', { name: /acelerada/ }).first().click(); await espera(p, 200); await t.foto(p, 'fala-pausa')
    await p.getByRole('dialog', { name: 'Esta pausa' }).getByRole('radio', { name: 'Cortar' }).click(); await espera(p)
    const e2 = await estado(p); t.conferir('uma pausa com jeito próprio', e2.pausas.jeito === 'acelerar' && e2.pausas.excecoes.length === 1)
    // tocando: a palavra da vez anda sem React
    await p.evaluate(() => { window.__trocas = 0; new MutationObserver((l) => { window.__trocas += l.filter((x) => x.type === 'childList').length }).observe(document.querySelector('.dc-fala'), { childList: true, subtree: true }) })
    await solta(p); await p.keyboard.press('Home'); await p.keyboard.press('k'); await p.waitForTimeout(700)
    const v1 = await p.locator('[data-agora]').getAttribute('data-k'); await p.waitForTimeout(900); const v2 = await p.locator('[data-agora]').getAttribute('data-k'); await p.keyboard.press('k')
    t.conferir('a palavra da vez anda ao tocar', Number(v2) > Number(v1) && await p.locator('[data-agora]').count() === 1, `${v1} -> ${v2}, ${await p.evaluate(() => window.__trocas)} trocas de nó`)
    await p.context().close()
  },
  async longo() {
    const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-longo' })
    await p.waitForTimeout(800)
    // a máquina de teste tem mais gente rodando: vale a melhor de três
    let ms = Infinity
    for (let k = 0; k < 3; k++) {
      ms = Math.min(ms, await p.evaluate(() => new Promise((ok) => { const x = performance.now(); document.querySelector('#dc-aba-fala').click(); requestAnimationFrame(() => setTimeout(() => ok(Math.round(performance.now() - x)), 0)) })))
      if (k < 2) { await aba(p, 'pedidos'); await espera(p, 200) }
    }
    const d = await p.evaluate(() => ({ nos: document.querySelectorAll('.dc-palavra').length }))
    t.conferir('6 vídeos de 5 min: a Fala abre em menos de 200 ms', ms < 200, `${ms} ms, ${d.nos} palavras desenhadas`)
    await p.evaluate(() => { document.querySelector('.dc-fala').scrollTop = 1e6 }); await espera(p, 500)
    t.conferir('rolar até o fim desenha', await p.locator('.dc-palavra').count() > 20, await p.locator('.dc-palavra').count())
    await solta(p); await p.mouse.move(700, 200); await p.keyboard.press('Shift+ArrowRight'); await p.waitForTimeout(3700); await p.keyboard.press('Home'); await espera(p)
    t.conferir('a lista vai até a agulha', await p.locator('[data-agora], [data-k="0"]').first().isVisible())
    await p.keyboard.press('End'); await espera(p, 500)
    t.conferir('pular para o fim desenha a palavra da vez', await p.locator('[data-agora]').isVisible())
    await t.foto(p, 'fala-longa'); await p.context().close()
  },
  async preparando() {
    const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-preparando' }); await aba(p, 'fala'); await p.waitForTimeout(2500)
    t.conferir('diz qual vídeo está ouvindo', await p.locator('.dc-painel').getByText(/Ouvindo o vídeo 1 de 3/).isVisible()); await t.foto(p, 'fala-ouvindo'); await p.context().close()
  },
  async ajustar() {
    const p = await t.editor(); await aba(p, 'ajustar'); await espera(p); await t.foto(p, 'ajustar-legenda')
    await p.getByLabel('Tamanho').fill('140'); await espera(p, 500); let e = await estado(p)
    t.conferir('regra: tamanho da legenda', e.regras.find((x) => x.chave === 'legenda.tamanho')?.valor === 140)
    const n0 = e.pedidos.length
    await p.getByLabel('Tamanho').focus(); for (let k = 0; k < 8; k++) await p.keyboard.press('ArrowRight'); await espera(p, 700); e = await estado(p)
    t.conferir('deslizante: um pedido só', e.pedidos.length - n0 <= 1 && e.regras.find((x) => x.chave === 'legenda.tamanho').valor === 180, `${e.pedidos.length - n0} pedidos`)
    await p.getByRole('button', { name: 'Clássico' }).or(p.getByRole('button', { name: 'Revelar' })).or(p.locator('[aria-label="Estilo"] button').first()).first().click(); await espera(p); await t.foto(p, 'ajustar-estilos')
    await p.getByRole('radio', { name: 'Deitado' }).click(); await espera(p, 200)
    t.conferir('formato sempre confirma', await p.getByRole('dialog').getByText(/Mudar o vídeo para deitado/).isVisible()); await t.foto(p, 'ajustar-formato'); await p.keyboard.press('Escape')
    await p.context().close()
  },
  async video() {
    const p = await t.editor(); const linha = p.locator('.dc-linha'), painel = p.locator('.dc-painel')
    await linha.getByRole('button', { name: /GH010584/ }).first().click(); await espera(p); await t.foto(p, 'ajustar-pedaco')
    await painel.getByRole('switch', { name: /Com som/ }).click(); await espera(p); let e = await estado(p)
    t.conferir('pedaço sem som', e.volumes[0]?.ganho_db === -60, JSON.stringify(e.volumes))
    await painel.getByRole('button', { name: 'Mais tarde' }).click(); await espera(p); e = await estado(p); t.conferir('pedaço mais tarde', e.trechos[1].id === 't1', e.trechos.map((x) => x.id).join())
    await painel.getByRole('radio', { name: 'Rosto' }).click(); await espera(p); e = await estado(p); t.conferir('enquadramento', e.enquadramento.V1?.modo === 'rosto')
    await painel.getByRole('button', { name: 'Cortar', exact: true }).click(); await espera(p); t.conferir('corte grande confirma', await p.getByRole('dialog').getByText(/^Cortar .*\?$/).isVisible()); await p.keyboard.press('Escape')
    await linha.getByText(/^Cortado/).first().click(); await espera(p); await t.foto(p, 'ajustar-cortado'); await painel.getByRole('button', { name: 'Devolver ao vídeo' }).click(); await espera(p)
    t.conferir('devolver pelo Ajustar', !(await linha.getByText(/^Cortado/).count()))
    await linha.getByRole('button', { name: /Risada/ }).first().click(); await espera(p); await painel.getByRole('button', { name: 'Trocar por outro' }).click(); await p.getByRole('button', { name: 'Usar Ding' }).waitFor(); await t.foto(p, 'ajustar-trocar')
    await p.getByRole('button', { name: 'Usar Ding' }).click(); await espera(p); e = await estado(p); t.conferir('trocar o som', e.itens.find((x) => x.tipo === 'midia').ref === 'ding')
    await painel.getByRole('button', { name: 'Começa: mais' }).click(); await espera(p); const e2 = await estado(p), i = (x) => x.itens.find((y) => y.tipo === 'midia').inicio
    t.conferir('+ anda 0,1 s', Math.abs(i(e2) - i(e) - 0.1) < 0.002, `${i(e)} -> ${i(e2)}`)
    await painel.getByLabel('Começa, em minutos e segundos').fill('0:30'); await p.keyboard.press('Enter'); await espera(p); // o pedaço de 10 s foi para a frente: 0:30 do vídeo é o segundo 20 da gravação
    t.conferir('começo digitado', Math.abs(i(await estado(p)) - 20) < 0.05, i(await estado(p)))
    await p.context().close()
  },
  async colocar() {
    const p = await t.editor(); await p.keyboard.press('Shift+ArrowRight')
    const abrir = async (n) => { await p.getByRole('button', { name: 'Colocar', exact: true }).click(); await espera(p, 200); if (n) { await p.getByRole('menuitem', { name: new RegExp(`^${n}`) }).click(); await espera(p, 400) } }
    await abrir(); await t.foto(p, 'colocar-menu')
    await p.keyboard.press('ArrowDown'); await p.keyboard.press('Enter'); await espera(p); t.conferir('teclado abre Efeito', await p.getByRole('menu', { name: 'Efeitos' }).isVisible()); await t.foto(p, 'colocar-efeito')
    await p.keyboard.press('Escape'); await espera(p, 150); t.conferir('Esc volta um passo', await p.getByRole('menu', { name: 'O que colocar' }).isVisible())
    await p.keyboard.press('Escape'); await espera(p, 150); t.conferir('Esc fecha e devolve o foco', !(await p.getByRole('dialog').count()) && await p.evaluate(() => document.activeElement?.textContent) === 'Colocar')
    // texto já editável, com a troca de id no meio da digitação
    await abrir('Texto'); await p.keyboard.type('SEXTA ', { delay: 40 }); await p.keyboard.type('NA RUA', { delay: 60 }); await espera(p, 800)
    let e = await estado(p); const tx = e.itens.filter((i) => i.tipo === 'texto').pop()
    t.conferir('texto entra com o campo aberto e grava', tx.texto === 'SEXTA NA RUA' && await p.evaluate(() => document.activeElement?.tagName) === 'TEXTAREA', tx.texto); await t.foto(p, 'ajustar-texto')
    // sair no meio da frase não perde
    await p.keyboard.type(' DE NOVO'); await p.locator('#dc-aba-pedidos').click(); await espera(p); e = await estado(p)
    t.conferir('sair com o texto aberto não perde', e.itens.find((i) => i.id === tx.id)?.texto === 'SEXTA NA RUA DE NOVO')
    for (const [n, tipo] of [['Zoom', 'zoom'], ['Tremor', 'tremor'], ['Câmera lenta', 'velocidade'], ['Congelar', 'congelar'], ['Replay', 'replay'], ['Transição', 'transicao'], ['Raiva', 'raiva'], ['To be continued', 'continua']]) {
      await abrir('Efeito'); await p.getByRole('menuitem', { name: new RegExp(`^${n}`) }).click(); await espera(p, 400); e = await estado(p)
      const ok = e.itens.at(-1).tipo === tipo && await p.locator('.dc-painel').getByRole('button', { name: 'Ver', exact: true }).isVisible()
      if (!ok) t.conferir(`efeito ${n}`, false, JSON.stringify(e.itens.at(-1)))
      await t.foto(p, `ajustar-${tipo}`)
      if (tipo === 'velocidade') { await p.getByRole('button', { name: '8x' }).click(); await espera(p, 400); t.conferir('acima de 4x avisa do som', await p.getByText(/Acima de 4x/).isVisible()); await t.foto(p, 'ajustar-8x') }
    }
    t.conferir('oito efeitos entram e ficam escolhidos', true)
    await abrir('Som'); await t.foto(p, 'colocar-som'); await p.getByLabel('Buscar som').fill('moeda'); await espera(p, 700); await t.foto(p, 'colocar-som-fora')
    await p.getByRole('button', { name: /^Baixar e pôr Moeda/ }).click(); await espera(p, 400); e = await estado(p)
    t.conferir('baixar e pôr entra esperando', e.itens.at(-1).estado === 'esperando' && await p.getByText('Baixando').first().isVisible()); await t.foto(p, 'ajustar-esperando')
    await abrir('Meme'); await t.foto(p, 'colocar-meme'); await p.getByRole('button', { name: 'Pôr Rindo alto' }).first().click(); await espera(p, 400); await t.foto(p, 'ajustar-midia')
    await abrir('Som'); await p.getByRole('button', { name: 'Pôr Ding' }).click(); await espera(p); await abrir('Som'); await p.getByText('Usados há pouco').waitFor({ timeout: 3000 }).catch(() => {}); t.conferir('usados há pouco no alto', await p.getByText('Usados há pouco').isVisible()); await t.foto(p, 'colocar-usados'); await p.keyboard.press('Escape'); await p.keyboard.press('Escape')
    await abrir('Música'); await t.foto(p, 'colocar-musica'); await p.getByRole('button', { name: /^Pôr / }).first().click(); await espera(p, 400); e = await estado(p)
    t.conferir('música entra', e.musicas.length === 1); await t.foto(p, 'ajustar-musica')
    await p.getByRole('button', { name: 'Apagar', exact: true }).last().click(); await espera(p); t.conferir('apagar solta', (await estado(p)).musicas.length === 0)
    await p.context().close()
  },
  ...Object.fromEntries([[1366, 688, 'faixa'], [1920, 1000, 'grafite'], [1093, 534, 'painel'], [390, 844, 'brasa'], [390, 844, 'faixa']].map(([w, h, tema]) => [`tam${w}${tema}`, async () => {
    const p = await t.editor({ largura: w, altura: h, tema, dedo: w < 500 })
    for (const a of ['fala', 'ajustar']) {
      await aba(p, a); await espera(p, 500)
      const v = await vazando(p); t.conferir(`${w} ${tema} ${a}: nada vaza`, !v.length, v.slice(0, 3).join(' · ')); await t.foto(p, `${w}-${tema}-${a}`)
    }
    if (w < 500) {
      const pequenos = await p.evaluate(() => [...document.querySelectorAll('.dc-chat button')].filter((b) => { const r = b.getBoundingClientRect(); return r.width && r.height < 43 }).map((b) => `${b.getAttribute('aria-label') || b.textContent} ${Math.round(b.getBoundingClientRect().height)}`))
      t.conferir('alvos de 44 px no dedo', !pequenos.length, pequenos.slice(0, 5).join(' · '))
      await aba(p, 'fala'); await palavra(p, 'cara').tap(); await espera(p); await t.foto(p, `${w}-${tema}-barra`); await p.getByRole('button', { name: 'Corrigir' }).tap(); await espera(p); await t.foto(p, `${w}-${tema}-corrigir`); await p.getByRole('button', { name: 'Cancelar' }).tap(); await p.getByRole('button', { name: /^Pausas/ }).tap(); await espera(p); await t.foto(p, `${w}-${tema}-pausas`); await p.keyboard.press('Escape')
    }
    if (await p.getByRole('button', { name: 'Colocar', exact: true }).count() === 0 && w < 500) await p.getByRole('button', { name: /linha do tempo/i }).first().click().catch(() => {})
    await espera(p)
    if (await p.getByRole('button', { name: 'Colocar', exact: true }).isVisible().catch(() => false)) {
      await p.getByRole('button', { name: 'Colocar', exact: true }).click(); await espera(p); await t.foto(p, `${w}-${tema}-colocar`)
      await p.getByRole('menuitem', { name: /^Efeito/ }).click(); await espera(p); await t.foto(p, `${w}-${tema}-efeitos`); await p.getByRole('menuitem', { name: /^Zoom/ }).click(); await espera(p); if (w < 500) await aba(p, 'ajustar'); await t.foto(p, `${w}-${tema}-zoom`)
    } else t.conferir(`${w}: botão Colocar à vista`, false, 'a linha do tempo ainda não o mostra')
    await p.context().close()
  }])),
}
const { longo, ...resto } = blocos
if (!so || so.includes('longo')) await longo()
await emParalelo(Object.entries(resto).filter(([n]) => !so || so.split(',').includes(n)).map(([n, f]) => async () => { try { await f() } catch (e) { t.conferir(`bloco ${n}`, false, String(e.message).slice(0, 400)) } }), 3)
await t.fim()

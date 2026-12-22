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
  async musica() {
    const p = await t.editor(), painel = p.locator('.dc-painel')
    const abrir = async (n) => { await p.getByRole('button', { name: 'Colocar', exact: true }).click(); await espera(p, 200); if (n) { await p.getByRole('menuitem', { name: new RegExp(`^${n}`) }).click(); await espera(p, 300) } }
    await abrir()
    t.conferir('menu Colocar diz o ponto e não corta o primeiro item', await p.getByRole('dialog').getByText('Colocar em 0:00').isVisible() && await p.evaluate(() => { const m = document.querySelector('[role="menu"]'); return m.querySelector('button').getBoundingClientRect().top - m.getBoundingClientRect().top >= 3 }))
    await p.keyboard.press('Escape'); await abrir('Música'); await p.getByRole('button', { name: /^Pôr / }).first().waitFor(); await espera(p, 200)
    const cabe = await p.evaluate(() => { const d = document.querySelector('[role="dialog"]').getBoundingClientRect(); return [...document.querySelectorAll('[role="dialog"] li, [role="dialog"] a')].every((x) => { const r = x.getBoundingClientRect(); return r.bottom <= Math.min(d.bottom, innerHeight) && r.top >= d.top }) })
    t.conferir('a lista de músicas abre para onde cabe', cabe)
    await p.getByRole('button', { name: /^Pôr / }).first().click(); await espera(p, 500)
    let e = await estado(p); t.conferir('música posta no começo toca no vídeo todo', e.musicas[0].inteiro === true, JSON.stringify(e.musicas[0]))
    const chaveTudo = painel.getByRole('switch', { name: /No vídeo todo/ })
    await chaveTudo.click(); await espera(p, 500); e = await estado(p)
    t.conferir('desligar o vídeo todo dá começo e duração, até outro vídeo', !e.musicas[0].inteiro && e.musicas[0].video === 'V1' && e.musicas[0].video_fim === 'V3', JSON.stringify(e.musicas[0]))
    const dura = painel.getByLabel('Dura, em segundos')
    await dura.fill('100'); await p.keyboard.press('Enter'); await espera(p, 500); e = await estado(p)
    t.conferir('duração passa de um vídeo para o outro, no tempo do vídeo pronto', e.musicas[0].video_fim === 'V2' && await dura.inputValue() === '100,0 s' && await painel.getByText('0:00,0 a 1:40,0').isVisible(), `${await dura.inputValue()} ${JSON.stringify(e.musicas[0])}`)
    await painel.getByRole('button', { name: 'Dura: mais' }).click(); await espera(p, 400); t.conferir('+ aumenta a música', await dura.inputValue() === '100,1 s', await dura.inputValue())
    await painel.getByLabel('Começa, em minutos e segundos').fill('1:20'); await p.keyboard.press('Enter'); await espera(p, 500); e = await estado(p)
    t.conferir('começo em outro vídeo', e.musicas[0].video === 'V2' && await painel.getByText('Vai até o fim do vídeo pronto.').isVisible(), JSON.stringify(e.musicas[0])); await t.foto(p, 'musica-tempos')
    await painel.getByRole('button', { name: 'Apagar', exact: true }).click(); await espera(p); await p.locator('[data-regua]').click({ position: { x: 160, y: 8 } }); await espera(p, 200)
    await abrir('Música'); await p.getByRole('button', { name: /^Pôr / }).first().click(); await espera(p, 500); e = await estado(p)
    t.conferir('posta no meio vai dali até o fim do vídeo pronto', e.musicas[0].inicio > 10 && e.musicas[0].video === 'V1' && e.musicas[0].video_fim === 'V3', JSON.stringify(e.musicas[0]))
    // texto no vídeo todo, duração que passa de um corte e as cores
    await p.locator('[data-chave="item:i1"]').click(); await espera(p)
    const nomes = await painel.getByRole('radiogroup', { name: 'Cor' }).getByRole('radio').evaluateAll((l) => l.map((x) => x.getAttribute('aria-label')))
    t.conferir('um amarelo só, e diz que é o do canal', nomes.filter((x) => /marelo|canal/.test(x)).length === 1 && nomes.some((x) => /cor do canal/i.test(x)), nomes.join(' | '))
    await painel.getByRole('switch', { name: /No vídeo todo/ }).click(); await espera(p, 500); e = await estado(p)
    t.conferir('texto no vídeo todo', e.itens.find((x) => x.id === 'i1').inteiro === true && await painel.getByText('0:00,0 a 2:52,0').isVisible()); await t.foto(p, 'texto-inteiro')
    await painel.getByRole('switch', { name: /No vídeo todo/ }).click(); await espera(p, 500); e = await estado(p); const i1 = e.itens.find((x) => x.id === 'i1')
    t.conferir('desligar volta para um pedaço', !i1.inteiro && Math.abs(i1.fim - i1.inicio - 2.5) < 0.01, JSON.stringify(i1))
    await painel.getByLabel('Começa, em minutos e segundos').fill('0:55'); await p.keyboard.press('Enter'); await espera(p); await dura.fill('10'); await p.keyboard.press('Enter'); await espera(p, 500)
    const pr = await painel.getByText(/^\d:\d\d,\d a /).first().textContent(); t.conferir('texto por cima de um corte: a duração é a que se vê', pr === '0:55,0 a 1:05,0' && await dura.inputValue() === '10,0 s', `${pr} | ${await dura.inputValue()}`)
    await dura.fill('90'); await p.keyboard.press('Enter'); await espera(p, 500); t.conferir('no limite, diz qual é', await painel.getByText('Vai até o fim deste vídeo, que é o limite.').isVisible())
    await p.context().close()
  },
  async falhas() {
    const p = await t.editor(); await aba(p, 'fala'); await palavra(p, 'meta').scrollIntoViewIfNeeded()
    // trocar de aba no meio do arrasto: nenhum erro (conferido no fim do teste) e a escolha não continua andando
    const a = await palavra(p, 'meta').boundingBox(), n0 = t.erros.length
    await p.mouse.move(a.x + 5, a.y + 8); await p.mouse.down(); await p.mouse.move(a.x + 90, a.y + 8, { steps: 4 }); await p.evaluate(() => document.querySelector('#dc-aba-pedidos').click()); await espera(p, 400)
    t.conferir('sair da Fala no meio do arrasto não dá erro', t.erros.length === n0, t.erros.slice(n0, n0 + 1).join()); await p.mouse.up(); await p.context().close()
    // a fala não abre: diz e deixa tentar
    const q = await t.pagina({ rota: '/destaq-cut' })
    await q.evaluate(() => import('/src/api/destaq.ts').then((m) => { const f = m.apiDestaq.fala; window.__consertar = () => { m.apiDestaq.fala = f }; m.apiDestaq.fala = () => Promise.reject(new Error('falhou')) }))
    await q.evaluate(() => { history.pushState({}, '', '/destaq-cut/exemplo'); dispatchEvent(new PopStateEvent('popstate')) }); await q.waitForSelector('.dc-grade'); await aba(q, 'fala')
    await q.getByText('Não consegui abrir a fala').waitFor({ timeout: 4000 }).catch(() => {}); t.conferir('fala que não abriu diz e oferece tentar', await q.getByText('Não consegui abrir a fala').isVisible()); await t.foto(q, 'fala-erro')
    await q.evaluate(() => window.__consertar()); await q.getByRole('button', { name: /Tentar de novo/ }).click(); await espera(q, 500); t.conferir('tentar de novo abre a fala', await q.locator('.dc-palavra').count() > 20); await q.context().close()
    // celular: texto posto pela linha do tempo abre já com o campo
    const c = await t.editor({ largura: 390, altura: 844, dedo: true }); await c.getByRole('button', { name: 'Abrir a linha do tempo' }).tap(); await espera(c)
    await c.getByRole('button', { name: 'Colocar', exact: true }).tap(); await espera(c, 200); await c.getByRole('menuitem', { name: /^Texto/ }).tap(); await espera(c, 600)
    t.conferir('celular: pôr texto mostra onde escrever', !(await c.locator('[data-linha]').count()) && await c.evaluate(() => { const a = document.activeElement, r = a.getBoundingClientRect(); return a.tagName === 'TEXTAREA' && a.value === 'Seu texto' && getSelection().toString() === 'Seu texto' && r.height > 20 && document.elementFromPoint(r.left + 20, r.top + 10) === a })); await t.foto(c, 'celular-texto')
    await c.context().close()
  },
  async fala() {
    const p = await t.editor(); await aba(p, 'fala')
    await palavra(p, 'mano').click(); await espera(p)
    t.conferir('clique na palavra abre a barrinha', await p.getByRole('toolbar', { name: /escolhida/ }).getByRole('button', { name: 'Tirar palavra' }).isVisible())
    await t.foto(p, 'fala-barra')
    await p.getByRole('toolbar', { name: /escolhida/ }).getByRole('button', { name: 'Tirar palavra' }).click(); await espera(p)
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
    await painel.getByRole('button', { name: 'Tirar pedaço', exact: true }).click(); await espera(p); t.conferir('corte grande confirma e diz que sai do vídeo', await p.getByRole('dialog').getByText(/^Tirar .* do vídeo\?$/).isVisible() && await p.getByRole('dialog').getByText(/Este pedaço sai do vídeo/).isVisible()); await p.keyboard.press('Escape')
    await linha.locator('[data-chave^="cortado:"][aria-label^="Cortado"]').first().click(); await espera(p); await t.foto(p, 'ajustar-cortado'); await painel.getByRole('button', { name: 'Devolver ao vídeo' }).click(); await espera(p)
    t.conferir('devolver pelo Ajustar', !(await linha.locator('[data-chave^="cortado:"][aria-label^="Cortado"]').count()))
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
blocos.naoBaixou = async () => {
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo' })
  const mudar = (ops) => p.evaluate(async (x) => { const { apiDestaq } = await import('/src/api/destaq.ts'); await apiDestaq.ops('exemplo', { uid: 't' + Math.random(), rev_base: 0, por: 'mao', grupo: null, ops: x }); window.dispatchEvent(new Event('focus')) }, ops)
  await p.evaluate(async () => { await import('/src/api/destaqMock.ts'); window.__destaq.falharBaixar = true })
  await mudar([{ op: 'midia.inserir', video: 'V1', inicio: 3, fim: 6, origem: 'pronto', ref: 'moeda', midia: 'som', nome: 'Moeda', estado: 'esperando' }])
  const peca = p.locator('[data-chave^="item:"]').first()
  await p.locator('[data-chave^="item:"][aria-label*="não baixou"]').waitFor({ timeout: 9000 }); t.conferir('a linha diz que não baixou', true, await peca.getAttribute('aria-label'))
  await peca.click(); await p.getByText('O vídeo sai sem ele').waitFor(); await t.foto(p, 'nao-baixou')
  await p.evaluate(() => { window.__consultas = 0; const m = window.__destaq; let a = m.atraso; Object.defineProperty(m, 'atraso', { get: () => { window.__consultas++; return a }, set: (v) => { a = v } }) })
  await espera(p, 2500); t.conferir('não fica perguntando por ele', await p.evaluate(() => window.__consultas) === 0, await p.evaluate(() => window.__consultas))
  await p.evaluate(() => { window.__destaq.falharBaixar = false }); await p.getByRole('button', { name: 'Tentar de novo' }).click(); await p.getByText('Baixando').first().waitFor()
  await p.locator('[data-chave^="item:"]:not([aria-label*="esperando"]):not([aria-label*="não baixou"])').waitFor({ timeout: 9000 }); t.conferir('tentar de novo baixa', (await estado(p)).itens[0].estado === 'pronto')
  await mudar([{ op: 'placa.ignorar', video: 'V1', s: 3, ponto_no_quadro: { x: 0.4, y: 0.6 } }]); const e = await estado(p), u = e.pedidos.at(-1)
  t.conferir('placa apontada: o pedido entra e diz para onde ir', u.ponto?.s === 3 && u.oculto === false && u.ops === undefined, JSON.stringify(u))
  await p.context().close()
}
blocos.arquivoDoPc = async () => {      // meme, som e narração do PC; vídeo todo; repetição; estilos
  const p = await t.editor(), painel = p.locator('.dc-painel')
  const abrir = async (n) => { await p.getByRole('button', { name: 'Colocar', exact: true }).click(); await espera(p, 200); await p.getByRole('menuitem', { name: new RegExp(`^${n}`) }).click(); await espera(p, 300) }
  const doPc = (x) => p.evaluate(async (y) => { const { apiDestaq } = await import('/src/api/destaq.ts'); window.__tipos = []
    apiDestaq.escolherVideos = async (um, tipo) => { window.__tipos.push([um, tipo]); return { arquivos: y ? [{ caminho: `D:\\Sons\\${y.nome}`, nome: y.nome, tamanho: 1000 }] : [] } }
    apiDestaq.arquivo = async (id, c) => ({ origem: 'arquivo', ref: c.caminho.split('\\').pop(), nome: y.nome.replace(/\.\w+$/, ''), midia: y.midia, dur: y.dur }) }, x)
  await p.locator('[data-regua]').click({ position: { x: 160, y: 8 } }); await espera(p, 200)
  await doPc({ nome: 'foto.png', midia: 'imagem', dur: 2 }); await abrir('Meme'); await t.foto(p, 'colocar-meme-pc'); await p.getByRole('button', { name: 'Do meu PC' }).click(); await espera(p, 500)
  let e = await estado(p), x = e.itens.at(-1)
  t.conferir('imagem do PC entra onde o vídeo está', x.origem === 'arquivo' && x.ref === 'foto.png' && x.midia === 'imagem' && x.inicio > 1 && !x.papel, JSON.stringify(x))
  t.conferir('pede um arquivo só, de qualquer mídia', JSON.stringify(await p.evaluate(() => window.__tipos)) === '[[true,"midia"]]')
  await painel.getByRole('switch', { name: /No vídeo todo/ }).click(); await espera(p, 500); e = await estado(p); t.conferir('imagem no vídeo todo', e.itens.at(-1).inteiro === true); await t.foto(p, 'midia-inteira')
  await abrir('Narração'); await espera(p, 150); t.conferir('Narração é item próprio e ensina a gravar', await p.getByRole('dialog').getByText(/Grave com o gravador/).isVisible()); await t.foto(p, 'colocar-narracao')
  await p.getByRole('button', { name: /Escolher a narração/ }).click(); await p.getByText('A narração precisa ser um arquivo de som').waitFor(); t.conferir('narração que não é som é recusada com explicação', (await estado(p)).itens.length === e.itens.length); await p.keyboard.press('Escape'); await p.keyboard.press('Escape')
  const n0 = (await estado(p)).itens.length; await doPc(null); await abrir('Som'); await p.getByRole('button', { name: /no meu PC|Som do meu PC/ }).click(); await espera(p, 300); t.conferir('fechar a janela sem escolher não põe nada', (await estado(p)).itens.length === n0); await p.keyboard.press('Escape'); await p.keyboard.press('Escape')
  await doPc({ nome: 'minha voz.m4a', midia: 'som', dur: 12 }); await abrir('Narração')
  await p.getByRole('button', { name: /Escolher a narração/ }).click(); await espera(p, 500); e = await estado(p); x = e.itens.at(-1)
  t.conferir('narração presa ao tempo, abaixando o vídeo', x.papel === 'narracao' && x.linha > 1 && Math.abs(x.dur - 12) < 0.01 && x.abaixar_original_db === -14, JSON.stringify(x))
  const faixa = p.getByRole('group', { name: 'Narração, 1 narração' }), peca = faixa.locator('[data-chave]'); t.conferir('narração tem faixa própria', await faixa.count() === 1 && /^Narração minha voz/.test(await peca.getAttribute('aria-label')), await peca.getAttribute('aria-label')); await t.foto(p, 'narracao')
  const c = await peca.boundingBox(); await p.mouse.move(c.x + c.width / 2, c.y + 8); await p.mouse.down(); await p.mouse.move(c.x + c.width / 2 + 120, c.y + 8, { steps: 6 }); await p.mouse.up(); await espera(p, 500)
  let y = (await estado(p)).itens.at(-1); t.conferir('arrastar muda o tempo da narração e nada mais', y.linha > x.linha + 2 && y.dur === x.dur && y.papel === 'narracao', `${x.linha} -> ${y.linha}`)
  await peca.focus(); await p.keyboard.press('.'); await espera(p, 400); const z = (await estado(p)).itens.at(-1); t.conferir('tecla . empurra a narração', Math.abs(z.linha - y.linha - 0.1) < 0.03, `${y.linha} -> ${z.linha}`)
  await painel.getByLabel('Som do vídeo enquanto ela toca').fill('-40'); await espera(p, 500); await painel.getByLabel('Volume', { exact: true }).fill('6'); await espera(p, 500); y = (await estado(p)).itens.at(-1)
  t.conferir('Ajustar: volume e quanto abaixa o vídeo', y.abaixar_original_db === -60 && y.volume_db === 6 && await painel.getByText('sem som').isVisible(), JSON.stringify(y))
  await painel.getByLabel('Começa, em minutos e segundos').fill('2:45'); await p.keyboard.press('Enter'); await espera(p, 500); t.conferir('avisa que a narração passa do fim', await painel.getByText(/O vídeo acaba antes: os últimos/).isVisible()); await t.foto(p, 'ajustar-narracao')
  t.conferir('narração não oferece copiar nem vídeo todo', await painel.getByRole('button', { name: 'Copiar' }).count() === 0 && await painel.getByRole('switch', { name: /vídeo todo/ }).count() === 0)
  await abrir('Efeito'); await p.getByRole('menuitem', { name: /^Replay/ }).click(); await espera(p, 400); const vezes = painel.getByRole('group', { name: 'Quantas vezes' })
  t.conferir('replay começa em 1 vez', await vezes.getByRole('radio', { name: '1' }).getAttribute('aria-checked') === 'true'); await vezes.getByRole('radio', { name: '3' }).click(); await espera(p, 500); e = await estado(p); t.conferir('replay 3 vezes', e.itens.at(-1).vezes === 3 && await vezes.getByRole('radio', { name: '3' }).getAttribute('aria-checked') === 'true', JSON.stringify(e.itens.at(-1))); await t.foto(p, 'ajustar-vezes')
  await p.keyboard.press('Escape'); await aba(p, 'ajustar'); await painel.locator('[role="group"][aria-label="Estilo"] button').first().click(); await espera(p)
  const estilos = painel.getByRole('radiogroup', { name: 'Estilo da legenda' }).getByRole('radio'); t.conferir('os 15 estilos de legenda, cada um com amostra', await estilos.count() === 15, await estilos.count()); await t.foto(p, 'estilos')
  await painel.getByRole('radio', { name: /Só letra branca/ }).click(); await espera(p, 400); t.conferir('estilo entra na regra', (await estado(p)).regras.find((r) => r.chave === 'legenda.estilo')?.valor === 'branca')
  await p.context().close()
}
for (const [w, h, tema] of [[1366, 688, 'brasa'], [390, 844, 'faixa']]) blocos[`narracao${w}`] = async () => {      // a narração gravada na Fala: ler, ir até a palavra, seguir ao tocar
  const dedo = w < 500, p = await t.editor({ largura: w, altura: h, tema, dedo, rota: '/destaq-cut/exemplo?cenario=destaq-limpo' }), painel = p.locator('.dc-fala')
  await aba(p, 'fala'); const pausasAntes = dedo ? '' : await p.getByRole('group', { name: 'Pausas do vídeo todo' }).textContent(), n0 = await p.evaluate(() => document.querySelector('.dc-palavra').dataset.k)
  await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), x = await a.arquivo('exemplo', { caminho: 'D:\\minha voz.wav' })
    await a.ops('exemplo', { uid: 'n1', rev_base: 0, por: 'mao', grupo: null, ops: [{ op: 'midia.inserir', video: 'V1', inicio: 0, fim: 12, origem: x.origem, ref: x.ref, nome: x.nome, midia: 'som', papel: 'narracao', linha: 20 }] }); window.dispatchEvent(new Event('focus')) })
  const bloco = painel.locator('[data-narracao]'); await bloco.waitFor(); t.conferir(`${w}: narração aparece na Fala, ainda ouvindo`, /Narração.*minha voz.*Ouvindo a gravação/.test(await bloco.textContent()), await bloco.textContent())
  await bloco.getByText('Só para ler').waitFor({ timeout: 9000 }); await espera(p); await t.foto(p, `fala-narracao-${w}`)
  const id = await bloco.getAttribute('data-narracao'), f = await p.evaluate(async (x) => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), r = await a.fala('exemplo'); return { chaves: Object.keys(r), ps: r[x].frases.flatMap((y) => y.palavras) } }, id)
  t.conferir('a narração vem em /fala com o id do item', f.chaves.includes(id) && f.ps.length > 8, `${f.chaves} ${f.ps.length} palavras`)
  const agulha = () => p.evaluate(() => document.querySelector('[data-agulha]') ? new DOMMatrix(getComputedStyle(document.querySelector('[data-agulha]')).transform).m41 / (document.querySelector('[data-chave="trecho:t1"]').getBoundingClientRect().width / 82) : Number(document.querySelector('[role="slider"][aria-label="Ponto do vídeo"]').getAttribute('aria-valuenow')))
  const palavraK = (k) => painel.locator(`[data-k="${k}"]`), certo = async (k, linha = 20, comeco = 0) => Math.abs(await agulha() - (linha + f.ps[k][0] - comeco)) < (dedo ? 1 : 0.15)
  await (dedo ? palavraK(5).tap() : palavraK(5).click()); await espera(p)
  t.conferir(`${w}: tocar na palavra leva ao ponto do vídeo pronto`, await certo(5), `${(await agulha()).toFixed(2)} esperado ${20 + f.ps[5][0]}`)
  t.conferir(`${w}: palavra da vez marcada, sem barrinha de riscar`, await palavraK(5).getAttribute('data-agora') === '' && !(await p.getByRole('toolbar', { name: /escolhida/ }).count()) && !(await p.locator('.dc-palavra[aria-pressed="true"]').count()))
  if (!dedo) {
    await p.keyboard.press('Delete'); await espera(p); let e = await estado(p); t.conferir('Delete não risca a narração', e.riscos.length === 0 && e.itens.length === 1)
    await palavraK(5).focus(); await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('Delete'); await espera(p); e = await estado(p); t.conferir('nem pelo teclado', e.riscos.length === 0 && !(await p.getByRole('toolbar', { name: /escolhida/ }).count()))
    t.conferir('a conta de pausas é só da câmera', pausasAntes.length > 5 && await p.getByRole('group', { name: 'Pausas do vídeo todo' }).textContent() === pausasAntes, pausasAntes)
    // busca acha nas duas e não oferece riscar na narração
    const q = f.ps[4][2]; await p.getByLabel('Achar na fala').fill(q); await espera(p, 200); const n = await p.locator('.dc-fala').locator('xpath=..').locator('..').getByText(/^1 de \d+$/).textContent(); await p.keyboard.press('Enter'); await espera(p)
    t.conferir('busca acha na narração e leva até lá', /^1 de/.test(n) && f.ps.findIndex((x) => x[2].startsWith(q)) >= 0 && await certo(f.ps.findIndex((x) => x[2].startsWith(q))) && !(await p.getByRole('toolbar', { name: /escolhida/ }).count()), `${q}: ${n}`)
    await p.getByLabel('Achar na fala').fill('')
    // aparada: o que não toca some do texto, e o clique continua certo
    await p.evaluate(async (x) => { const { apiDestaq: a } = await import('/src/api/destaq.ts'); await a.ops('exemplo', { uid: 'n2', rev_base: 0, por: 'mao', grupo: null, ops: [{ op: 'midia.mudar', id: x, linha: 23, comeco: 3, dur: 5 }] }); window.dispatchEvent(new Event('focus')) }, id); await espera(p, 700)
    const vivas = f.ps.filter((x) => x[0] >= 3 && x[0] < 8), k0 = f.ps.indexOf(vivas[0]); t.conferir('aparada: só as palavras que tocam', await painel.locator('.dc-palavra').first().textContent() === vivas[0][2], vivas.map((x) => x[2]).join(' '))
    await palavraK(1).click(); await espera(p); t.conferir('aparada: o clique segue certo', await certo(k0 + 1, 23, 3), `${(await agulha()).toFixed(2)}`)
    // tocando: anda pela narração
    await solta(p); await palavraK(0).click(); await solta(p); await p.keyboard.press('k'); await p.waitForTimeout(500); const v1 = Number(await p.locator('[data-agora]').getAttribute('data-k')); await p.waitForTimeout(1100); const v2 = Number(await p.locator('[data-agora]').getAttribute('data-k')); await p.keyboard.press('k')
    t.conferir('tocando: a palavra da vez anda na narração', v2 > v1 && v2 < vivas.length && await p.locator('[data-agora]').count() === 1, `${v1} -> ${v2}`)
    // fora dela, a vez é da câmera, que continua podendo riscar
    await p.keyboard.press('Home'); for (let k = 0; k < 4; k++) await p.keyboard.press('Shift+ArrowRight'); await espera(p); t.conferir('fora da narração a vez é da câmera', Number(await p.locator('[data-agora]').getAttribute('data-k')) >= vivas.length)
    await palavraK(vivas.length + 1).click(); await espera(p, 200); await p.getByRole('toolbar', { name: /escolhida/ }).getByRole('button', { name: 'Tirar palavra' }).click(); await espera(p); e = await estado(p); t.conferir('a fala da câmera risca como antes', e.riscos.length === 1 && e.riscos[0].video === 'V1', JSON.stringify(e.riscos))
  } else { const v = await vazando(p); t.conferir('celular: nada vaza com a narração', !v.length, v.join()) }
  await p.context().close(); void n0
}
for (const [w, h] of [[1093, 534], [390, 844], [360, 640]]) blocos[`som${w}`] = async () => {
  const p = await t.editor({ largura: w, altura: h, dedo: w < 500 }); if (w < 500) { await p.getByRole('button', { name: 'Abrir a linha do tempo' }).tap(); await espera(p) }
  await p.getByRole('button', { name: 'Colocar', exact: true }).click(); await espera(p); const cabe = () => p.evaluate(() => { const d = document.querySelector('[role="dialog"]').getBoundingClientRect(); return [...document.querySelectorAll('[role="dialog"] button')].filter((b) => b.offsetHeight).every((b) => { const r = b.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth }) && d.top >= 0 && d.bottom <= innerHeight + 1 })
  t.conferir(`${w}: Colocar cabe`, await cabe()); await t.foto(p, `som-menu-${w}`); await p.getByRole('menuitem', { name: /^Som/ }).click(); await espera(p); t.conferir(`${w}: Som cabe`, await cabe()); await t.foto(p, `som-${w}`); await p.getByRole('button', { name: 'Voltar' }).click(); await espera(p); await p.getByRole('menuitem', { name: /^Narração/ }).click(); await espera(p); t.conferir(`${w}: Narração cabe`, await cabe()); await t.foto(p, `som-narracao-${w}`)
  if (w < 500) { const b = await p.getByRole('button', { name: /Escolher a narração/ }).boundingBox(); t.conferir(`${w}: botão do PC com 44 px`, b.height >= 44, b.height) }
  await p.context().close()
}
blocos.noFim = async () => {      // parado no fim (onde o vídeo para): o que entra recua e aparece inteiro
  const p = await t.editor({ rota: '/destaq-cut/exemplo?guardar=1' }), painel = p.locator('.dc-painel'), perto = (a, b) => Math.abs(a - b) < 0.06
  const abrir = async (n) => { await solta(p); await p.keyboard.press('End'); await espera(p, 200); await p.getByRole('button', { name: 'Colocar', exact: true }).click(); await espera(p, 200); await p.getByRole('menuitem', { name: new RegExp(`^${n}`) }).click(); await espera(p, 300) }
  const ultimo = async () => (await estado(p)).itens.at(-1), V3 = (await estado(p)).videos.at(-1).dur
  await abrir('Texto'); await espera(p, 500); let x = await ultimo()
  t.conferir('no fim: texto com o tempo normal, até o fim', perto(x.fim - x.inicio, 2.5) && perto(x.fim, V3), JSON.stringify(x))
  t.conferir('no fim: a prévia vai até ele', await painel.getByText('2:49,5 a 2:52,0').isVisible() && await p.locator('.dc-video').getByText('Seu texto').first().isVisible()); await t.foto(p, 'no-fim-texto')
  const campo = painel.getByLabel('O que aparece na tela'); await campo.fill('Seu texto FIM'); await p.reload(); await p.waitForSelector('.dc-grade'); for (let k = 0; k < 15 && (await ultimo()).texto !== 'Seu texto FIM'; k++) await espera(p, 200)      // a fila guardada sai depois de abrir
  t.conferir('recarregar logo depois de digitar não perde o texto', (await ultimo()).texto === 'Seu texto FIM', (await ultimo()).texto)
  await abrir('Efeito'); await p.getByRole('menuitem', { name: /^Zoom/ }).click(); await espera(p, 500); x = await ultimo(); t.conferir('no fim: zoom inteiro', x.tipo === 'zoom' && perto(x.fim - x.inicio, 1.7) && perto(x.fim, V3), JSON.stringify(x))
  await abrir('Meme'); await p.getByRole('dialog').getByRole('button', { name: /^Pôr / }).first().click(); await espera(p, 500); x = await ultimo(); t.conferir('no fim: meme inteiro', x.tipo === 'midia' && x.fim - x.inicio > 0.9 && perto(x.fim, V3), JSON.stringify(x))
  await p.evaluate(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'); apiDestaq.escolherVideos = async () => ({ arquivos: [{ caminho: 'D:\\voz.m4a', nome: 'voz.m4a', tamanho: 1 }] }); apiDestaq.arquivo = async () => ({ origem: 'arquivo', ref: 'voz.m4a', nome: 'voz', midia: 'som', dur: 12 }) })
  await abrir('Narração'); await p.getByRole('button', { name: /Escolher a narração/ }).click(); await espera(p, 500); x = await ultimo(); t.conferir('no fim: narração cabe inteira', x.papel === 'narracao' && perto(x.linha, 160), JSON.stringify(x))
  await abrir('Música'); await p.getByRole('button', { name: /^Pôr / }).first().click(); await espera(p, 500); let e = await estado(p); t.conferir('no fim: a música vale para o vídeo todo', e.musicas.length === 1 && e.musicas[0].inteiro === true, JSON.stringify(e.musicas))
  // copiar a música: no vídeo todo não há o que copiar; no resto, nunca por cima da outra
  const copiar = p.getByRole('toolbar', { name: 'Linha do tempo' }).getByRole('button', { name: 'Copiar' })
  t.conferir('música no vídeo todo: Copiar desligado, com o motivo', await copiar.isDisabled() && await copiar.getAttribute('title') === 'Já toca no vídeo todo', await copiar.getAttribute('title'))
  await painel.getByRole('switch', { name: /No vídeo todo/ }).click(); await espera(p, 400); await copiar.click(); await espera(p, 400); e = await estado(p); t.conferir('sem espaço: não copia e explica', e.musicas.length === 1 && await p.getByText(/Não há espaço para a cópia/).first().isVisible())
  await painel.getByLabel('Dura, em segundos').fill('20'); await p.keyboard.press('Enter'); await espera(p, 400); await copiar.click(); await espera(p, 400); e = await estado(p); t.conferir('a cópia da música diz onde entrou', e.musicas.length === 2 && e.musicas[1].video === 'V3' && Math.abs(e.musicas[1].inicio - 18) < 0.1 && e.musicas[1].fim === V3 && await p.getByText(/^A cópia entrou em 2:32/).first().isVisible(), JSON.stringify(e.musicas[1]))
  await p.context().close()
}
blocos.colocarNoCelular = async () => {      // o "Colocar" à vista em toda aba, sem abrir a linha do tempo
  for (const [w, h] of [[390, 664], [360, 640]]) {
    const p = await t.editor({ largura: w, altura: h, dedo: true }), botao = p.getByRole('button', { name: 'Colocar', exact: true })
    for (const n of ['pedidos', 'fala', 'ajustar', 'chat']) { await aba(p, n); const b = await botao.boundingBox(); t.conferir(`${w}: Colocar à vista em ${n}`, !!b && b.x >= 0 && b.x + b.width <= w && b.y + b.height <= h && b.height >= 44, JSON.stringify(b)) }
    const v = await vazando(p); t.conferir(`${w}: nada vaza`, !v.length, v.join())
    await botao.tap(); await espera(p, 200); await p.getByRole('menuitem', { name: /^Efeito/ }).tap(); await espera(p, 200); await p.getByRole('menuitem', { name: /^Tremor/ }).tap(); await espera(p, 400)
    t.conferir(`${w}: pôr sem abrir a linha mostra os ajustes`, (await estado(p)).itens.at(-1).tipo === 'tremor' && !(await p.locator('[data-linha]').count()) && await p.locator('#dc-painel-ajustar').getByText('Força').isVisible()); await t.foto(p, `colocar-cel-${w}`)
    await aba(p, 'ajustar'); await p.getByRole('button', { name: 'Soltar (Esc)' }).tap(); await espera(p, 200); await aba(p, 'ajustar')
    const d = await p.getByRole('switch', { name: 'Legenda do vídeo todo' }).evaluate((s) => { const m = (r) => (r.top + r.bottom) / 2, l = document.getElementById(s.getAttribute('aria-labelledby')); return Math.abs(m(s.getBoundingClientRect()) - m(l.getBoundingClientRect())) })
    t.conferir(`${w}: rótulo e chave na mesma altura`, d < 1.5, d)
    await aba(p, 'fala'); await palavra(p, 'meta').tap(); await espera(p, 200); const tb = p.getByRole('toolbar', { name: /escolhida/ }), topos = await tb.getByRole('button').evaluateAll((l) => l.map((x) => { const r = x.getBoundingClientRect(); return [Math.round(r.top), r.right <= innerWidth, r.height >= 44] }))
    t.conferir(`${w}: barra da palavra numa linha só`, topos.length === 4 && topos.every((x) => x[0] === topos[0][0] && x[1] && x[2]), JSON.stringify(topos)); await t.foto(p, `fala-barra-${w}`)
    const linha = p.getByRole('button', { name: 'Abrir a linha do tempo' }); await linha.tap(); await espera(p, 400); await p.locator('[data-chave="trecho:t2"]').tap(); await espera(p, 200)
    const nomes = await p.getByRole('toolbar', { name: 'Linha do tempo' }).getByRole('button').allInnerTexts(); t.conferir(`${w}: os botões da linha têm nome escrito`, ['Colocar', 'Dividir', 'Tirar', 'Copiar'].every((n) => nomes.includes(n)), nomes.join()); await t.foto(p, `linha-cel-${w}`)
    await p.context().close()
  }
}
const mexer = (p, ops) => p.evaluate(async (x) => { const { apiDestaq } = await import('/src/api/destaq.ts'); await apiDestaq.ops('exemplo', { uid: 't' + Math.random(), rev_base: 0, por: 'mao', grupo: null, ops: x }); window.dispatchEvent(new Event('focus')) }, ops)
for (const [w, h, tema] of [[1366, 688, 'faixa'], [1093, 534, 'painel'], [390, 844, 'brasa'], [360, 640, 'grafite'], [844, 390, 'brasa']]) blocos[`falhou${w}`] = async () => {      // meme que não baixou: a mesma frase e os dois botões em Ajustar, na linha e em Gerar
  const dedo = w < 900, p = await t.editor({ largura: w, altura: h, tema, dedo, rota: '/destaq-cut/exemplo?cenario=destaq-limpo' }), toca = (l) => (dedo ? l.tap() : l.click())
  const linhaDoTempo = async () => { if (dedo) { await p.getByRole('button', { name: 'Editar: abrir a linha do tempo' }).tap(); await espera(p) } }
  const frase = 'Não consegui baixar "Moeda". O vídeo sai sem ele.', dois = async (onde) => await onde.getByText(frase).isVisible() && await onde.getByRole('button', { name: 'Tentar de novo' }).isVisible() && await onde.getByRole('button', { name: 'Trocar', exact: true }).isVisible()
  await p.evaluate(async () => { await import('/src/api/destaqMock.ts'); window.__destaq.falharBaixar = true })
  await mexer(p, [{ op: 'midia.inserir', video: 'V1', inicio: 3, fim: 6, origem: 'pronto', ref: 'moeda', midia: 'som', nome: 'Moeda', estado: 'esperando' }])
  await linhaDoTempo(); const peca = p.locator('[data-chave^="item:"][aria-label*="não baixou"]'); await peca.waitFor({ timeout: 9000 }); await toca(peca); await espera(p)
  if (dedo) t.conferir(`${w}: a linha conta e oferece os dois botões`, await dois(p.locator('[data-nao-baixou]')) && await peca.isVisible()); else t.conferir(`${w}: a dica da peça diz a frase`, await peca.getAttribute('title') === frase)
  { const v = await vazando(p); t.conferir(`${w}: aviso na linha não vaza`, !v.length, v.join()) } await t.foto(p, `falhou-linha-${w}`)
  await aba(p, 'ajustar'); t.conferir(`${w}: Ajustar conta e oferece os dois botões`, await dois(p.getByRole('tabpanel').filter({ visible: true }).first())); await t.foto(p, `falhou-ajustar-${w}`)
  await toca(p.locator('[data-gerar] > button')); const g = p.getByRole('dialog', { name: 'Gerar vídeo' }); await g.getByText('O que não vai entrar').waitFor(); t.conferir(`${w}: Gerar conta e oferece os dois botões`, await dois(g)); await t.foto(p, `falhou-gerar-${w}`)
  if (dedo) { const l = await g.getByRole('button').evaluateAll((x) => x.filter((b) => b.offsetHeight < 44).map((b) => b.textContent)); t.conferir(`${w}: 44 px`, !l.length, l.join()) }
  // de Gerar: fecha o painel e abre a lista de troca
  await toca(g.getByRole('button', { name: 'Trocar', exact: true })); const lista = p.getByRole('dialog').filter({ has: p.getByRole('heading', { name: 'Trocar por outro som' }) }); await lista.waitFor(); await lista.getByRole('button', { name: 'Usar Ding' }).waitFor(); t.conferir(`${w}: Trocar abre a lista por cima, com o Gerar fechado`, !(await g.count())); await t.foto(p, `falhou-trocar-${w}`)
  await p.keyboard.press('Escape'); await lista.waitFor({ state: 'detached' })
  if (dedo) { await linhaDoTempo(); await p.locator('[data-nao-baixou]').getByRole('button', { name: 'Trocar', exact: true }).tap(); await lista.waitFor(); t.conferir(`${w}: Trocar pela linha também`, true) }
  else await p.locator('.dc-grade').getByRole('button', { name: 'Trocar', exact: true }).click()
  await p.evaluate(() => { window.__destaq.falharBaixar = false }); await toca(lista.getByRole('button', { name: 'Usar Ding' })); await espera(p, 500); const e = await estado(p)
  t.conferir(`${w}: trocou, e o aviso some`, e.itens[0].ref === 'ding' && e.itens[0].estado === 'pronto' && !(await p.getByText(frase).count()), JSON.stringify(e.itens[0])); await p.context().close()
}
blocos.borrao = async () => {      // o borrão posto à mão: começo, duração e apagar; e o botão que chama a marcação
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo' }), painel = p.locator('.dc-painel')
  await p.evaluate(() => { window.__marcar = 0; window.addEventListener('destaq:marcar-area', () => window.__marcar++) })
  await p.getByRole('button', { name: 'Colocar', exact: true }).click(); await p.getByRole('menuitem', { name: /^Efeito/ }).click(); await p.getByRole('menuitem', { name: /^Borrar uma parte/ }).click(); await espera(p, 200)
  t.conferir('Borrar uma parte fecha o menu e chama a marcação uma vez', await p.evaluate(() => window.__marcar) === 1 && !(await p.getByRole('dialog', { name: 'Colocar no vídeo' }).count())); await p.keyboard.press('Escape')
  await mexer(p, [{ op: 'desfoque.inserir', video: 'V1', inicio: 6, fim: 12, motivo: 'rosto', area_no_quadro: { x: 0.3, y: 0.3, w: 0.3, h: 0.2 } }])
  await p.locator('[data-chave^="desfoque:"]').click(); await painel.getByText('Borrão no rosto').waitFor(); await t.foto(p, 'borrao-ajustar')
  const comeca = painel.getByLabel('Começa, em minutos e segundos'), dura = painel.getByLabel('Dura, em segundos'), n0 = (await estado(p)).pedidos.length
  t.conferir('mostra começo e duração', await comeca.inputValue() === '0:06,0' && await dura.inputValue() === '6,0 s', `${await comeca.inputValue()} ${await dura.inputValue()}`)
  await comeca.fill('0:20'); await p.keyboard.press('Enter'); await espera(p, 600); let e = await estado(p), d = e.desfoques[0]
  t.conferir('começo digitado leva o borrão, com a mesma área e a mesma duração', e.desfoques.length === 1 && Math.abs(d.inicio - 20) < 0.01 && Math.abs(d.fim - 26) < 0.01 && d.x === 0.3 && d.h === 0.2 && d.motivo === 'rosto', JSON.stringify(e.desfoques))
  t.conferir('continua escolhido, num pedido só', await painel.getByText('Borrão no rosto').isVisible() && e.pedidos.length === n0 + 1, e.pedidos.length - n0)
  { const b = await painel.getByRole('button', { name: 'Dura: mais' }).boundingBox(); await p.mouse.move(b.x + 10, b.y + 10); await p.mouse.down(); await p.waitForTimeout(1300); await p.mouse.up(); await espera(p, 900) }
  e = await estado(p); d = e.desfoques[0]; t.conferir('segurar o + anda e junta num pedido só', e.desfoques.length === 1 && d.fim - d.inicio > 6.4 && Math.abs(parseFloat((await dura.inputValue()).replace(',', '.')) - (d.fim - d.inicio)) < 0.06 && e.pedidos.length <= n0 + 2, `${await dura.inputValue()} ${JSON.stringify(d)} ${e.pedidos.length - n0} pedidos`)
  await painel.getByRole('button', { name: 'Apagar', exact: true }).click(); await espera(p); e = await estado(p); t.conferir('apagar tira o borrão e solta', !e.desfoques.length && !(await p.locator('[data-chave^="desfoque:"]').count()) && !(await painel.getByText('Borrão no rosto').count()))
  await solta(p); await p.keyboard.press('Control+z'); await espera(p, 400); t.conferir('desfazer devolve', (await estado(p)).desfoques.length === 1); await p.context().close()
}
blocos.liberados = async () => {      // "não é placa" e "não é dado": quantos foram, e como voltar atrás
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo' }), P = (i) => ({ op: 'placa.ignorar', video: 'V1', inicio: i, fim: i + 1, x: 0.1, y: 0.1, w: 0.1, h: 0.1 })
  await aba(p, 'ajustar'); t.conferir('sem nada liberado, nenhuma linha', !(await p.locator('[data-liberados]').count()))
  await mexer(p, [P(3)]); await mexer(p, [P(8)]); await mexer(p, [{ op: 'dado.ignorar', video: 'V1', inicio: 5, fim: 6 }]); await mexer(p, [{ op: 'texto.inserir', video: 'V1', inicio: 20, fim: 22, texto: 'FICA' }])
  const l = p.locator('[data-liberados]'); await l.getByText('Você liberou 2 borrões').waitFor(); await l.getByText('Você liberou 1 bipe').waitFor(); t.conferir('conta borrões e bipes', true); await t.foto(p, 'liberados')
  await l.getByRole('button', { name: 'Voltar a borrar' }).click(); await espera(p, 700); let e = await estado(p); t.conferir('Voltar a borrar desfaz só esses pedidos', !e.placas_ignoradas.length && e.dados_ignorados.length === 1 && e.itens.length === 1 && !(await l.getByText(/borr/).count()), JSON.stringify([e.placas_ignoradas, e.itens.length]))
  await l.getByRole('button', { name: 'Voltar o bipe' }).click(); await espera(p, 600); e = await estado(p); t.conferir('Voltar o bipe também, e a linha some', !e.dados_ignorados.length && !(await l.count())); await p.context().close()
}
for (const [w, h] of [[844, 390], [667, 375], [600, 340]]) blocos[`deitado${w}`] = async () => {      // celular deitado: Colocar na barra do vídeo
  const p = await t.editor({ largura: w, altura: h, dedo: true }), barra = p.locator('[data-barra-previa]'), botao = barra.getByRole('button', { name: 'Colocar', exact: true })
  for (const n of ['pedidos', 'fala', 'ajustar', 'chat']) { await aba(p, n); const b = await botao.boundingBox(); t.conferir(`${w} deitado: Colocar à vista em ${n}`, !!b && b.x >= 0 && b.x + b.width <= w && b.y + b.height <= h && b.height >= 44 && b.width >= 44, JSON.stringify(b)) }
  const bs = await barra.getByRole('button').filter({ visible: true }).evaluateAll((l) => { const c = l[0].closest('[data-barra-previa]').getBoundingClientRect(); return l.map((x) => { const r = x.getBoundingClientRect(); return [x.ariaLabel || x.textContent, r.width >= 44 && r.height >= 44 && r.left >= c.left && r.right <= c.right + 0.5] }) }), v = await vazando(p); t.conferir(`${w} deitado: a barra cabe, com 44 px`, bs.every((x) => x[1]) && !v.length, JSON.stringify(bs)); await t.foto(p, `deitado-${w}`)
  await barra.getByRole('button', { name: 'Mais opções da prévia' }).tap(); await espera(p, 200); t.conferir(`${w} deitado: Conferir em um lugar só`, await p.getByRole('button', { name: 'Conferir este momento' }).filter({ visible: true }).count() === 1); await p.keyboard.press('Escape'); await espera(p, 150)
  await p.evaluate(() => window.dispatchEvent(new CustomEvent('destaq:colocar', { detail: 'musica' }))); await espera(p, 300); t.conferir(`${w} deitado: o chat abre uma lista só`, await p.getByRole('dialog', { name: 'Colocar no vídeo' }).count() === 1); await p.keyboard.press('Escape'); await p.keyboard.press('Escape'); await espera(p, 200)
  await botao.tap(); await espera(p, 200); { const l = await p.getByRole('menuitem').evaluateAll((x) => x.map((e) => { const r = e.getBoundingClientRect(); return [Math.round(r.top), Math.round(r.bottom)] })); t.conferir(`${w} deitado: as 7 opções de Colocar cabem`, l.length === 7 && l.every(([a, b]) => a >= 0 && b <= h), JSON.stringify(l)) }
  await p.getByRole('menuitem', { name: /^Efeito/ }).tap(); await espera(p, 200); await p.getByRole('menuitem', { name: /^Tremor/ }).tap(); await espera(p, 400)
  t.conferir(`${w} deitado: põe sem abrir a linha do tempo e mostra os ajustes`, (await estado(p)).itens.at(-1).tipo === 'tremor' && !(await p.locator('[data-linha]').count()) && await p.locator('#dc-painel-ajustar').getByText('Força').isVisible()); await t.foto(p, `deitado-pos-${w}`); await p.context().close()
}
blocos.narracaoPergunta = async () => {      // §9.3: a fala da narração não é perguntada de tempos em tempos
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo' }); await aba(p, 'fala')
  await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), f = a.fala, e = a.estado; window.__n = { fala: 0, estado: 0 }; a.fala = (...x) => { window.__n.fala++; return f(...x) }; a.estado = (...x) => { window.__n.estado++; return e(...x) }
    const x = await a.arquivo('exemplo', { caminho: 'D:\\minha voz.wav' }); await a.ops('exemplo', { uid: 'n1', rev_base: 0, por: 'mao', grupo: null, ops: [{ op: 'midia.inserir', video: 'V1', inicio: 0, fim: 12, origem: x.origem, ref: x.ref, nome: x.nome, midia: 'som', papel: 'narracao', linha: 20 }] }); window.dispatchEvent(new Event('focus')) })
  await p.locator('.dc-fala [data-narracao]').getByText('Só para ler').waitFor({ timeout: 9000 }); await espera(p, 1500); const a = await p.evaluate(() => ({ ...window.__n })); await espera(p, 4000); const b = await p.evaluate(() => ({ ...window.__n }))
  t.conferir('ouvida a narração, nada mais é perguntado', a.fala <= 3 && a.estado <= 6 && b.fala === a.fala && b.estado === a.estado, JSON.stringify([a, b])); await p.context().close()
}
const TELAS_PAINEL = [[1366, 688], [1093, 534], [390, 844], [360, 640], [844, 390]]
/** abre Colocar › Música onde o botão estiver */
async function abrirMusica(p, dedo) {
  if (dedo) await p.evaluate(() => window.dispatchEvent(new CustomEvent('destaq:colocar', { detail: 'musica' })))
  else { await p.getByRole('button', { name: 'Colocar', exact: true }).click(); await p.getByRole('menuitem', { name: /^Música/ }).click() }
  const d = p.getByRole('dialog', { name: 'Colocar no vídeo' }); await d.getByLabel('Nome da música ou do artista').waitFor(); return d
}
const agulhaEm = async (p, s) => { await solta(p); await p.keyboard.press('Home'); for (let k = 0; k < s; k++) await p.keyboard.press('Shift+ArrowRight'); await espera(p, 150) }
blocos.musicaBusca = async () => {      // buscar sem sair do editor: aviso de risco, andamento, e entra onde a pessoa escolheu
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo' }); await agulhaEm(p, 12); let d = await abrirMusica(p)
  await d.getByLabel('Nome da música ou do artista').fill('piano'); await espera(p, 150); t.conferir('escrever já filtra as que estão no PC', await d.getByRole('list', { name: 'Músicas neste PC' }).locator('li').count() === 1)
  await d.getByLabel('Nome da música ou do artista').fill('beat'); await p.keyboard.press('Enter'); await d.getByRole('list', { name: 'Músicas no YouTube' }).locator('li').first().waitFor()
  t.conferir('o aviso de risco vem antes de baixar, igual ao da tela Música', await d.getByText('Antes de usar música do YouTube').isVisible() && await d.getByText(/pode dar strike ou bloqueio/).isVisible() && await d.getByRole('button', { name: /^Baixar e pôr Beat de funk/ }).isDisabled()); await t.foto(p, 'busca-aviso')
  await d.getByRole('button', { name: /^Entendi/ }).click(); await d.getByText('Antes de usar música do YouTube').waitFor({ state: 'detached' }); await t.foto(p, 'busca-lista')
  t.conferir('o que passa de 20 min não baixa, e diz por quê', await d.getByText(/Passa de 20 min/).isVisible() && await d.getByRole('button', { name: /^Baixar e pôr Lofi/ }).isDisabled())
  await d.getByRole('button', { name: /^Ouvir 20 segundos de Beat de funk/ }).click(); await d.getByText('preparando 20 segundos…').waitFor(); await d.getByRole('button', { name: /^Parar 20 segundos/ }).waitFor({ timeout: 6000 }); t.conferir('ouve um trecho antes', true)
  await d.getByRole('button', { name: /^Baixar e pôr Beat de funk/ }).click(); await d.locator('[data-vindo="baixando"]').waitFor(); await espera(p, 2200)
  t.conferir('andamento no painel', /[1-9]\d?%/.test(await d.locator('[data-vindo]').textContent()) && !(await estado(p)).musicas.length, await d.locator('[data-vindo]').textContent()); await t.foto(p, 'busca-baixando')
  await d.waitFor({ state: 'detached', timeout: 12000 }); await espera(p, 400); let e = await estado(p), m = e.musicas[0]
  t.conferir('chegou com o painel aberto: entra sozinha, no ponto da escolha, e fica escolhida', e.musicas.length === 1 && m.faixa === 'yt_aS9dF8gH7jK' && Math.abs(m.inicio - 12) < 0.06 && await p.locator('.dc-painel').getByText('Beat de funk para vídeo curto').first().isVisible(), JSON.stringify(m)); await t.foto(p, 'busca-entrou')
  // fecha o painel antes de chegar
  await solta(p); await p.keyboard.press('Control+z'); await espera(p, 400); await agulhaEm(p, 5); d = await abrirMusica(p); await d.getByLabel('Nome da música ou do artista').fill('trap'); await p.keyboard.press('Enter')
  await d.getByRole('button', { name: /^Baixar e pôr Trap/ }).click(); await d.locator('[data-vindo="baixando"]').waitFor(); await p.keyboard.press('Escape'); await p.keyboard.press('Escape'); await agulhaEm(p, 30)
  const c = p.locator('[data-musica-chegou]'); await c.waitFor({ timeout: 12000 }); t.conferir('painel fechado: avisa que chegou e não mexe no vídeo', /“Trap instrumental pesado” chegou\./.test(await c.textContent()) && !(await estado(p)).musicas.length, await c.textContent()); await t.foto(p, 'busca-chegou')
  await c.getByRole('button', { name: 'Pôr no vídeo' }).click(); await espera(p, 500); e = await estado(p); t.conferir('[Pôr no vídeo] usa o ponto de quando escolheu', e.musicas.length === 1 && Math.abs(e.musicas[0].inicio - 5) < 0.06 && !(await c.count()), JSON.stringify(e.musicas))
  // a que já foi baixada entra na hora; trocar a música também busca
  await p.locator('.dc-painel').getByRole('button', { name: 'Trocar a música' }).click(); const j = p.getByRole('dialog'); await j.getByLabel('Nome da música ou do artista').fill('beat'); await p.keyboard.press('Enter')
  await j.getByRole('list', { name: 'Músicas no YouTube' }).getByRole('button', { name: /^Usar Beat de funk/ }).click(); await espera(p, 400); e = await estado(p); t.conferir('já baixada: troca na hora, sem baixar de novo', e.musicas.length === 1 && e.musicas[0].faixa === 'yt_aS9dF8gH7jK' && Math.abs(e.musicas[0].inicio - 5) < 0.06); await p.context().close()
}
blocos.musicaRecarrega = async () => {      // recarregar no meio do download não perde o pedido
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo&guardar=1' }), c = p.locator('[data-musica-chegou]')
  const pedir = async () => { await agulhaEm(p, 7); const d = await abrirMusica(p); await d.getByLabel('Nome da música ou do artista').fill('trap'); await p.keyboard.press('Enter'); await d.getByRole('list', { name: 'Músicas no YouTube' }).waitFor(); await d.getByRole('button', { name: /^Entendi/ }).click(); await d.getByRole('button', { name: /^Baixar e pôr Trap/ }).click(); await d.locator('[data-vindo]').waitFor(); await p.reload(); await p.waitForSelector('.dc-grade') }
  await pedir()
  await p.evaluate(async () => { const { apiMusica: a } = await import('/src/api/musica.ts'), f = a.biblioteca; a.biblioteca = async (x) => { const b = await f(x); return { ...b, faixas: [{ ...b.faixas[0], id: 'yt_lK2jH3gF4dS', titulo: 'Trap instrumental pesado', estado: 'pronto' }, ...b.faixas] } } })
  await c.waitFor({ timeout: 9000 }).catch(() => {}); t.conferir('recarregou no meio: avisa que a música chegou', await c.count() === 1); await c.getByRole('button', { name: 'Pôr no vídeo' }).click(); await espera(p, 600)
  let e = await estado(p); t.conferir('e entra no ponto de quando escolheu', e.musicas.length === 1 && Math.abs(e.musicas[0].inicio - 7) < 0.06, JSON.stringify(e.musicas))
  // o app não tem mais o download: diz, em vez de esquecer calado
  await p.keyboard.press('Control+z'); await espera(p, 400); await p.reload(); await p.waitForSelector('.dc-grade'); await pedir()
  const erro = p.getByText(/Não consegui baixar “Trap instrumental pesado”/).first(); await erro.waitFor({ timeout: 14000 }).catch(() => {}); t.conferir('download que se perdeu: avisa', await erro.count() === 1)
  await p.reload(); await p.waitForSelector('.dc-grade'); await espera(p, 1500); t.conferir('e não avisa de novo a cada vez que abre', !(await erro.count()) && !(await c.count())); await p.context().close()
}
for (const [w, h] of [[1366, 688], [390, 844]]) blocos[`cliqueDuplo${w}`] = async () => {      // quem clica duas vezes em tudo: o segundo clique não cai no que acabou de abrir
  const dedo = w < 500, p = await t.editor({ largura: w, altura: h, dedo, rota: '/destaq-cut/exemplo?cenario=destaq-limpo' }), antes = await estado(p), botao = p.getByRole('button', { name: 'Colocar', exact: true }).first()
  const duas = async (l) => { const b = await l.boundingBox(), x = b.x + b.width / 2, y = b.y + b.height / 2; for (let k = 0; k < 2; k++) { if (dedo) await p.touchscreen.tap(x, y); else await p.mouse.click(x, y, { clickCount: k + 1 }); await espera(p, 110) } await espera(p) }
  const ruins = []
  for (const n of ['Efeito', 'Meme', 'Som', 'Narração', 'Música']) {
    await duas(botao); const l = p.getByRole('menuitem', { name: new RegExp(`^${n}`) }); if (!(await l.count())) { ruins.push(`${n}: o menu não ficou aberto`); continue }
    await espera(p, 500); await duas(l); const e = await estado(p)
    if (e.itens.length !== antes.itens.length || e.musicas.length !== antes.musicas.length || !(await p.getByRole('dialog').getByRole('heading', { name: n }).count())) ruins.push(`${n}: ${JSON.stringify(e.itens.at(-1) ?? e.musicas)}`)
    await p.keyboard.press('Escape'); await p.keyboard.press('Escape'); await espera(p, 500)
  }
  t.conferir(`${w}: clique duplo em cada linha de Colocar só abre a lista`, !ruins.length, ruins.join(' · '))
  await botao.click(); await espera(p); await p.getByRole('menuitem', { name: /^Efeito/ }).click(); await espera(p, 600); await p.getByRole('menuitem', { name: /^Zoom/ }).click(); await espera(p, 400); t.conferir(`${w}: um clique de cada vez continua pondo`, (await estado(p)).itens.at(-1)?.tipo === 'zoom'); await p.context().close()
}
blocos.musicaDuasJanelas = async () => {      // o mesmo projeto em duas janelas: a música que uma já pôs não entra de novo pela outra
  const rota = '/destaq-cut/exemplo?cenario=destaq-limpo&guardar=1', a = await t.editor({ rota }), d = await abrirMusica(a)
  await d.getByLabel('Nome da música ou do artista').fill('trap'); await a.keyboard.press('Enter'); await d.getByRole('button', { name: /^Entendi/ }).click(); await d.getByRole('button', { name: /^Baixar e pôr Trap/ }).click(); await d.locator('[data-vindo]').waitFor()
  // o download do exemplo leva 6 s: nesta janela ele fica no meio até a segunda abrir, por mais que ela demore
  await a.evaluate(async () => { const { apiMusica: x } = await import('/src/api/musica.ts'), f = x.biblioteca; x.biblioteca = async (c) => { const r = await f(c); return { ...r, faixas: r.faixas.map((y) => (y.id === 'yt_lK2jH3gF4dS' ? { ...y, estado: 'baixando', progresso: 0.5 } : y)) } } })
  const b = await t.editor({ rota, contexto: a.context() }), pronta = (p) => p.evaluate(async () => { const { apiMusica: x } = await import('/src/api/musica.ts'), f = x.biblioteca; x.biblioteca = async (c) => { const r = await f(c); return { ...r, faixas: [{ ...r.faixas[0], id: 'yt_lK2jH3gF4dS', titulo: 'Trap instrumental pesado', estado: 'pronto' }, ...r.faixas] } } })
  await b.locator('[data-baixando]').waitFor({ timeout: 5000 }).catch(() => {}); t.conferir('a segunda janela acompanha o mesmo download', await b.locator('[data-baixando]').count() === 1)
  // o aviso da segunda pode durar um instante: assim que ela diz "chegou", a primeira (painel aberto) põe a música e ele some
  await b.evaluate(() => { new MutationObserver(() => { if (document.querySelector('[data-musica-chegou]')) window.__avisou = true }).observe(document.body, { childList: true, subtree: true }) })
  await pronta(b); const c = b.locator('[data-musica-chegou]'); await b.waitForFunction(() => window.__avisou, null, { timeout: 9000 }); await pronta(a); await d.waitFor({ state: 'detached', timeout: 9000 }); await espera(a, 500)
  t.conferir('entra pela janela com o painel aberto', (await estado(a)).musicas.length === 1); t.conferir('e a outra para de oferecer', !(await c.count()) && !(await b.locator('[data-baixando]').count()))
  // o aviso ainda na tela no instante do clique: o pedido já não existe, e nada entra
  const r = await b.evaluate(async () => { const m = await import('/src/pages/destaq/paineis/chegando.ts'); const x = { id: 'yt_z', projeto: 'exemplo', canal: '', musica: { titulo: 'z' }, op: { op: 'musica.inserir' } }; m.chegando.por(x); localStorage.removeItem('estudio:destaq-musicas:exemplo'); return [m.chegando.tirar(x), (m.chegando.por(x), m.chegando.tirar(x))] })
  t.conferir('tirar diz se o pedido ainda era desta janela', r[0] === false && r[1] === true, r.join()); await a.context().close()
}
for (const [w, h] of [[1366, 688], [1093, 534], [390, 844], [360, 640], [844, 390]]) blocos[`musicaVindo${w}`] = async () => {      // painel fechado: a tela conta que a música está vindo
  const dedo = w < 1000, p = await t.editor({ largura: w, altura: h, dedo, rota: '/destaq-cut/exemplo?cenario=destaq-limpo' }), d = await abrirMusica(p, dedo)
  await d.getByLabel('Nome da música ou do artista').fill('trap'); await p.keyboard.press('Enter'); const nota = d.locator('[data-risco]'); await nota.waitFor()
  if (w === 1366 || w === 390) {
    t.conferir(`${w}: o aviso de risco não manda para uma aba que não existe aqui`, !/aba “Músicas livres”/.test(await nota.textContent())); await nota.getByRole('button', { name: 'Ver só as sem risco' }).scrollIntoViewIfNeeded(); await espera(p, 200); await t.foto(p, `risco-${w}`)
    await nota.getByRole('button', { name: 'Ver só as sem risco' }).click(); await espera(p, 200); const l = d.getByRole('list', { name: 'Músicas neste PC' }).getByRole('listitem'); t.conferir(`${w}: e mostra as sem risco ali mesmo`, await l.count() === 3 && !(await l.getByText('Risco').count()) && !(await nota.count()), await l.count()); await t.foto(p, `sem-risco-${w}`)
    await d.getByRole('button', { name: 'Só sem risco' }).click()
  }
  await d.getByRole('button', { name: /^Entendi/ }).click(); await d.getByRole('button', { name: /^Baixar e pôr Trap/ }).click(); await d.locator('[data-vindo]').waitFor(); await p.keyboard.press('Escape'); await p.keyboard.press('Escape'); await espera(p, 1500)
  const s = p.locator('[data-baixando]:visible'), v = await vazando(p); t.conferir(`${w}: painel fechado, o sinal com a porcentagem fica à vista`, await s.count() === 1 && /\d+%/.test(await s.textContent()) && !v.length, `${await s.allTextContents()} ${v}`)
  t.conferir(`${w}: o sinal aparece inteiro`, await s.evaluate((e) => { const r = e.getBoundingClientRect(); return [[r.left + 6, r.top + 2], [r.right - 6, r.bottom - 2]].every(([x, y]) => { e.style.pointerEvents = 'auto'; const q = document.elementFromPoint(x, y); e.style.pointerEvents = ''; return e.contains(q) }) && !(e.parentElement.querySelector('button > svg')?.getBoundingClientRect().top < r.bottom - 1 && e.tagName === 'SPAN') })); await t.foto(p, `vindo-${w}`)
  if (dedo) { await p.getByRole('button', { name: /^Colocar\. Baixando “Trap/ }).tap(); await espera(p); const m = p.getByRole('menuitem', { name: /^Música/ }); t.conferir(`${w}: e o menu diz qual é`, /Baixando “Trap instrumental pesado” \d+%/.test(await m.textContent())); await t.foto(p, `vindo-menu-${w}`); await m.tap() } else await s.click()
  await p.getByRole('dialog').locator('[data-vindo]').waitFor({ timeout: 3000 }).catch(() => {}); t.conferir(`${w}: tocar leva ao painel da música`, await p.getByRole('dialog').locator('[data-vindo]').count() === 1)
  await p.keyboard.press('Escape'); await p.keyboard.press('Escape'); await p.locator('[data-musica-chegou]').waitFor({ timeout: 9000 }); t.conferir(`${w}: chegou, o sinal some`, !(await p.locator('[data-baixando]').count())); await p.context().close()
}
blocos.musicaLivres = async () => {
  const p = await t.editor({ largura: 390, altura: 844, dedo: true, rota: '/destaq-cut/exemplo?cenario=destaq-limpo' }), d = await abrirMusica(p, true), lista = d.getByRole('list', { name: 'Músicas neste PC' }).getByRole('listitem')
  await lista.first().waitFor(); const n = await lista.count(), b = d.getByRole('button', { name: 'Só sem risco' }); await b.tap(); await espera(p, 200)
  t.conferir('Só sem risco filtra ali mesmo', await lista.count() === n - 1 && !(await lista.getByText('Risco').count()) && await d.getByLabel('Nome da música ou do artista').isVisible(), `${n} -> ${await lista.count()}`)
  await b.tap(); await espera(p, 200); t.conferir('e volta a mostrar todas', await lista.count() === n)
  const l = await d.getByRole('link', { name: /músicas livres/ }).boundingBox(); t.conferir('os dois com 44 px', l.height >= 44 && (await b.boundingBox()).height >= 44, l.height); await p.context().close()
}
blocos.musicaSemInternet = async () => {
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo' })
  await p.evaluate(async () => { const { apiMusica: a } = await import('/src/api/musica.ts'), { ErroApi } = await import('/src/api/client.ts'), f = a.buscar; window.__volta = () => { a.buscar = f }; a.buscar = () => Promise.reject(new ErroApi(503, 'Não consegui buscar no YouTube agora. Confira a internet e tente de novo.')) })
  const d = await abrirMusica(p); await d.getByLabel('Nome da música ou do artista').fill('samba'); await p.keyboard.press('Enter'); await d.getByText('Sem internet. Aqui estão os que já estão neste PC.').waitFor()
  t.conferir('sem internet: diz e mostra as do PC', await d.getByRole('list', { name: 'Músicas neste PC' }).locator('li').count() >= 3); await t.foto(p, 'busca-sem-internet')
  await p.evaluate(() => window.__volta()); await d.getByRole('button', { name: 'Tentar de novo' }).click(); await d.getByRole('list', { name: 'Músicas no YouTube' }).waitFor(); t.conferir('tentar de novo busca', !(await d.getByText('Sem internet').count()))
  // download que falha
  await p.evaluate(async () => { const { apiMusica: a } = await import('/src/api/musica.ts'), f = a.biblioteca; await a.aceitarAviso('danilo'); a.biblioteca = async (c) => { const b = await f(c); return { ...b, faixas: b.faixas.map((x) => (x.estado === 'baixando' ? { ...x, estado: 'erro', erro: 'O YouTube recusou.' } : x)) } } })
  await d.getByRole('button', { name: /^Entendi/ }).click(); await d.getByRole('button', { name: /^Baixar e pôr Trap/ }).click(); await d.locator('[data-vindo="erro"]').waitFor({ timeout: 6000 }); t.conferir('não baixou: diz o motivo e deixa tentar', /Não baixou\. O YouTube recusou\./.test(await d.locator('[data-vindo]').textContent()) && await d.locator('[data-vindo]').getByRole('button', { name: 'Tentar de novo' }).isVisible()); await t.foto(p, 'busca-erro'); await p.context().close()
}
for (const [w, h] of TELAS_PAINEL) blocos[`musicaTam${w}`] = async () => {
  const dedo = w < 900, p = await t.editor({ largura: w, altura: h, dedo, rota: '/destaq-cut/exemplo?cenario=destaq-limpo' }), d = await abrirMusica(p, dedo)
  await d.getByLabel('Nome da música ou do artista').fill('beat'); await p.keyboard.press('Enter'); await d.getByRole('list', { name: 'Músicas no YouTube' }).locator('li').first().waitFor(); await t.foto(p, `busca-${w}-aviso`)
  await d.getByLabel('Nome da música ou do artista').fill('lofi'); await p.keyboard.press('Enter'); const porque = d.getByText(/Passa de 20 min/); await porque.waitFor(); await porque.scrollIntoViewIfNeeded(); await t.foto(p, `busca-${w}-longa`)
  t.conferir(`${w}: o motivo da música longa aparece inteiro`, await porque.evaluate((e) => e.scrollWidth <= e.clientWidth && getComputedStyle(e).textOverflow !== 'ellipsis' && /não uma coletânea\.$/.test(e.textContent)))
  await d.getByLabel('Nome da música ou do artista').fill('beat'); await p.keyboard.press('Enter'); await d.getByRole('button', { name: /^Baixar e pôr Trap/ }).waitFor()
  const cabe = () => d.evaluate((el) => { const r = el.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth + 0.5 && r.bottom <= innerHeight + 0.5 && [...el.querySelectorAll('button, input')].every((b) => { const q = b.getBoundingClientRect(); return !q.width || (q.left >= r.left - 0.5 && q.right <= r.right + 0.5) }) })
  t.conferir(`${w}: a busca cabe`, await cabe()); await d.getByRole('button', { name: /^Entendi/ }).click(); await espera(p, 400); await d.getByRole('button', { name: /^Baixar e pôr Trap/ }).click(); await d.locator('[data-vindo]').waitFor(); await espera(p, 700); t.conferir(`${w}: baixando cabe`, await cabe()); await t.foto(p, `busca-${w}`)
  if (dedo) { const l = await d.evaluate((el) => [...el.querySelectorAll('button')].filter((b) => b.offsetHeight && b.offsetHeight < 43.5).map((b) => `${b.ariaLabel || b.textContent} ${b.offsetHeight}`)); t.conferir(`${w}: 44 px`, !l.length, l.join(' · ')) }
  await p.keyboard.press('Escape'); await p.keyboard.press('Escape'); const c = p.locator('[data-musica-chegou]'); await c.waitFor({ timeout: 12000 }); await espera(p, 300); const r = await c.boundingBox(); t.conferir(`${w}: o aviso de que chegou cabe`, r.x >= 0 && r.x + r.width <= w && r.y >= 0 && r.y + r.height <= h, JSON.stringify(r)); await t.foto(p, `busca-chegou-${w}`); await p.context().close()
}
blocos.naPrevia = async () => {      // os botões que chamam a prévia: mover a imagem do pedaço e o ponto do zoom
  const p = await t.editor(), painel = p.locator('.dc-painel')
  await p.evaluate(() => { window.__veio = []; for (const n of ['destaq:mover-imagem', 'destaq:mirar-zoom']) window.addEventListener(n, (e) => { window.__veio.push([n, e.detail]); e.stopImmediatePropagation() }, true) })
  await p.locator('.dc-linha').getByRole('button', { name: /GH010584/ }).first().click(); await painel.getByRole('button', { name: 'Mover a imagem' }).click(); await espera(p, 200); await t.foto(p, 'mover-botao')
  let v = await p.evaluate(() => window.__veio); t.conferir('Mover a imagem pede o pedaço escolhido', v.length === 1 && v[0][0] === 'destaq:mover-imagem' && v[0][1].tipo === 'trecho' && v[0][1].id === 't1', JSON.stringify(v))
  await mexer(p, [{ op: 'enquadramento.definir', video: 'V1', inicio: 0, fim: 10, modo: 'livre', x_pct: 40, y_pct: 50, escala: 1.5 }]); await painel.getByText('Você moveu a imagem deste pedaço.').waitFor(); await t.foto(p, 'mover-na-mao')
  await painel.getByRole('button', { name: 'Voltar ao automático' }).click(); await espera(p, 500); let e = await estado(p); t.conferir('Voltar ao automático vale só naquele pedaço', !(e.enquadramento.V1?.partes ?? []).some((x) => x.modo === 'livre') && !(await painel.getByText('Você moveu a imagem').count()), JSON.stringify(e.enquadramento))
  await mexer(p, [{ op: 'efeito.inserir', tipo: 'zoom', video: 'V1', inicio: 4, fim: 6, intensidade: 'media' }]); e = await estado(p); const z = e.itens.filter((i) => i.tipo === 'zoom').at(-1)
  await p.locator(`[data-chave="item:${z.id}"]`).click(); await solta(p); await p.keyboard.press('Home'); await painel.getByRole('button', { name: 'Escolher o ponto' }).click(); await espera(p, 200)
  v = await p.evaluate(() => window.__veio); t.conferir('Escolher o ponto pede o zoom escolhido', v.at(-1)[0] === 'destaq:mirar-zoom' && v.at(-1)[1].tipo === 'item' && v.at(-1)[1].id === z.id, JSON.stringify(v.at(-1)))
  await mexer(p, [{ op: 'efeito.mudar', id: z.id, x_pct: 70, y_pct: 30 }]); await painel.getByText('No ponto que você tocou.').waitFor(); await t.foto(p, 'mirar-na-mao'); await painel.getByRole('button', { name: 'Voltar ao meio' }).click(); await painel.getByText('No meio da imagem.').waitFor(); t.conferir('Voltar ao meio', true); await p.context().close()
}
blocos.borraoSegue = async () => {      // o borrão que anda: seguindo, perdeu, e marcar de novo dali
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-borrao' }), painel = p.locator('.dc-painel'); await p.evaluate(() => { window.__marcar = []; window.addEventListener('destaq:marcar-area', (e) => { window.__marcar.push(e.detail); e.stopImmediatePropagation() }, true) })
  if (!(await estado(p)).desfoques.length) await mexer(p, [{ op: 'desfoque.inserir', video: 'V1', s: 6, segue: true, motivo: 'placa', area_no_quadro: { x: 0.3, y: 0.3, w: 0.3, h: 0.2 } }])
  const peca = p.locator('[data-chave^="desfoque:"]').first(); await peca.waitFor(); await peca.click(); await painel.locator('[data-borrao="seguindo"], [data-borrao="perdeu"]').first().waitFor({ timeout: 9000 })
  if (await painel.locator('[data-borrao="seguindo"]').count()) { t.conferir('seguindo: diz no painel e na linha', await painel.getByText('Seguindo a placa…').isVisible() && /seguindo a placa/.test(await peca.getAttribute('aria-label')), await peca.getAttribute('aria-label')); await t.foto(p, 'borrao-seguindo') } else t.conferir('seguindo: diz no painel e na linha', false, 'já chegou perdido')
  await painel.locator('[data-borrao="perdeu"]').waitFor({ timeout: 15000 }); t.conferir('perdeu: frase do contrato e a linha avisa', await painel.getByText('Perdi a placa aqui. Marque de novo.').isVisible() && /perdeu a placa/.test(await peca.getAttribute('aria-label'))); await t.foto(p, 'borrao-perdeu')
  const d = (await estado(p)).desfoques[0]; await painel.getByRole('button', { name: 'Marcar de novo', exact: true }).click(); await espera(p, 300)
  const m = await p.evaluate(() => window.__marcar), ag = await p.evaluate(() => document.querySelector('[data-barra-previa]')?.textContent ?? ''); t.conferir('Marcar leva até onde ele sumiu e abre a marcação do mesmo borrão', m.length === 1 && m[0].id === d.id && m[0].area?.w > 0, `${JSON.stringify(m)} fim ${d.fim} ${ag}`); await p.context().close()
}
for (const [w, h] of [[1366, 688], [390, 844]]) blocos[`falaErro${w}`] = async () => {      // o app não conseguiu ouvir: diz qual vídeo, e [Ouvir de novo] resolve
  const p = await t.editor({ largura: w, altura: h, dedo: w < 500, rota: '/destaq-cut/exemplo?cenario=destaq-fala-erro' }); await aba(p, 'fala'); const f = p.locator('.dc-fala')
  await f.getByText('Não consegui ouvir o GH010584.MP4. Dá para editar parando no ponto.').waitFor(); const b = f.getByRole('button', { name: 'Ouvir de novo' }); await espera(p, 200); await t.foto(p, `fala-erro-${w}`); t.conferir(`${w}: a frase do erro está à vista`, await f.evaluate((el) => { const m = [...el.querySelectorAll('[role="alert"]')][0].getBoundingClientRect(), c = el.getBoundingClientRect(); return m.top >= c.top && m.bottom <= c.bottom }))
  if (w < 500) t.conferir('Ouvir de novo com 44 px', (await b.boundingBox()).height >= 43.5)
  t.conferir(`${w}: a fala dos outros vídeos continua`, await p.locator('.dc-palavra').count() > 5); await b.click(); await b.waitFor({ state: 'detached', timeout: 9000 }); await f.getByText('Não consegui ouvir').waitFor({ state: 'detached', timeout: 9000 })
  await p.waitForFunction(() => [...document.querySelectorAll('.dc-palavra')].some((x) => x.textContent === 'bora'), null, { timeout: 12000 }); t.conferir(`${w}: Ouvir de novo traz a fala`, true); await p.context().close()
}
for (const [w, h] of [[1366, 688], [390, 844], [360, 640]]) blocos[`falaBusca${w}`] = async () => {      // escrever na busca já mostra a primeira achada, sem mexer no vídeo nem tirar o foco do campo
  const dedo = w < 900, p = await t.editor({ largura: w, altura: h, dedo, rota: '/destaq-cut/exemplo?cenario=destaq-longo' }); await aba(p, 'fala'); await p.locator('.dc-palavra').first().waitFor()
  const campo = p.getByLabel('Achar na fala'), alvo = 'café'
  const topo = () => p.locator('.dc-fala').evaluate((e) => e.scrollTop), aVista = () => p.evaluate((q) => { const c = document.querySelector('.dc-fala').getBoundingClientRect(); return [...document.querySelectorAll('.dc-palavra')].some((e) => { const r = e.getBoundingClientRect(); return e.textContent.toLowerCase().includes(q) && r.top >= c.top && r.bottom <= c.bottom }) }, alvo)
  const relogio = () => p.evaluate(() => document.querySelector('.dc-fala [data-agora]')?.getAttribute('data-k') ?? null)
  const antes = await aVista(), r0 = await relogio(); await campo.click(); await p.keyboard.type(alvo, { delay: 40 }); await espera(p, 700)
  t.conferir(`${w}: a busca mostra a primeira achada`, !antes && await aVista() && await topo() > 0, `${alvo} ${antes} ${await topo()}`)
  t.conferir(`${w}: o vídeo não anda e o foco fica no campo`, await relogio() === r0 && await campo.evaluate((e) => e === document.activeElement)); await t.foto(p, `fala-busca-${w}`)
  // com a busca aberta, quem rolou para outro lugar fica lá; e o Enter rápido não é puxado de volta para a primeira
  await p.evaluate(() => { document.querySelector('.dc-fala').scrollTop = 0 }); await mexer(p, [{ op: 'texto.inserir', video: 'V1', inicio: 1, fim: 3, texto: 'OI' }]); await espera(p, 600); t.conferir(`${w}: mudar o projeto não puxa a lista`, await topo() === 0, await topo())
  await campo.fill(''); await campo.fill('caf'); await campo.press('Enter'); await campo.press('Enter'); await espera(p, 100); const y = await topo(); await espera(p, 600); t.conferir(`${w}: Enter rápido fica na segunda`, await topo() === y && await p.getByText(/^2 de/).count() === 1, `${y} ${await topo()}`)
  await campo.fill(''); await p.evaluate(async (q) => (await import('/src/pages/destaq/paineis/FalaTopo.tsx')).acharNaFala(q), alvo); await espera(p, 800); t.conferir(`${w}: o chat abre a busca pronta`, await campo.inputValue() === alvo && await aVista()); await p.context().close()
}
blocos.falaLonge = async () => {      // abrir a aba Fala com o vídeo parado longe: a lista desenha o pedaço de lá na hora, sem o React reclamar
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-longo' }), avisos = []; p.on('console', (m) => { if (/flushSync|lifecycle/.test(m.text())) avisos.push(m.text().slice(0, 200)) }); await p.locator('.dc-palavra').first().waitFor()
  for (const s of [900, 1500, 305]) {
    await aba(p, 'pedidos'); await p.locator('.dc-fala').waitFor({ state: 'detached' }); await p.evaluate((s) => window.__previa.ir(s), s); await espera(p, 150); await aba(p, 'fala')
    const ok = await p.waitForFunction(() => { const f = document.querySelector('.dc-fala'), w = f?.querySelector('[data-agora]'); if (!w) return false; const r = w.getBoundingClientRect(), c = f.getBoundingClientRect(); return f.scrollTop > 500 && r.top >= c.top && r.bottom <= c.bottom }, null, { timeout: 6000 }).then(() => true, () => false)
    t.conferir(`fala: aberta com o vídeo em ${s} s, já mostra a palavra de lá`, ok)
  }
  t.conferir('fala: nenhum aviso de desenho dentro de desenho', !avisos.length, avisos[0]); await p.context().close()
}
// texto novo no mesmo momento de outro: entra logo abaixo, e os dois se leem
for (const [w, h] of [[1366, 688], [390, 844], [844, 390]]) blocos[`emcima${w}`] = async () => {
  for (const cena of ['limpo', 'horizontal']) {
    const dedo = w < 900, p = await t.editor({ largura: w, altura: h, dedo, rota: `/destaq-cut/exemplo?cenario=destaq-${cena}` }), textos = async () => (await estado(p)).itens.filter((i) => i.tipo === 'texto').map((i) => [i.pos?.modo, i.pos?.y_pct])
    await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), l = (await a.abrir('exemplo')).projeto.itens; if (l.length) await a.ops('exemplo', { uid: 'limpa', rev_base: 0, por: 'mao', grupo: null, ops: l.map((i) => ({ op: 'item.apagar', id: i.id })) }); window.dispatchEvent(new Event('focus')) }); await espera(p, 600)
    const antes = (await textos()).length, por = async () => { await solta(p); await p.getByRole('button', { name: 'Colocar', exact: true }).filter({ visible: true }).first().click(); await espera(p, 200); await p.getByRole('menuitem', { name: /^Texto/ }).click(); await espera(p, 500) }
    await por(); const um = (await textos()).slice(antes); await p.getByLabel('O que aparece na tela').fill('BOM DIA'); await espera(p, 600); await por(); await p.getByLabel('O que aparece na tela').fill('VAMOS LA'); await espera(p, 600); const l = (await textos()).slice(antes); await t.foto(p, `emcima-${cena}-${w}`)
    t.conferir(`${w} ${cena}: o primeiro texto fica no alto e o segundo, logo abaixo`, um[0][0] === 'alta' && l[0][0] === 'alta' && l[1][0] === 'livre' && l[1][1] > 27 && l[1][1] <= 45, JSON.stringify(l))
    for (let k = 0; k < 4; k++) await por()
    const todos = (await textos()).slice(antes), avisou = await p.getByText(/Já há textos em todos os lugares/).count(); t.conferir(`${w} ${cena}: nenhum passa por cima da legenda; sem lugar, avisa`, todos.length === 6 && todos.every(([m, y]) => m === 'alta' || y <= 62) && avisou > 0, JSON.stringify([todos, avisou])); await p.context().close()
  }
  // em outro momento do vídeo, o lugar continua o de sempre
  const p = await t.editor({ largura: w, altura: h, dedo: w < 900, rota: '/destaq-cut/exemplo?cenario=destaq-limpo' }); await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'); await a.ops('exemplo', { uid: 'longe', rev_base: 0, por: 'mao', grupo: null, ops: [{ op: 'texto.inserir', video: 'V1', inicio: 20, texto: 'LONGE' }] }); window.dispatchEvent(new Event('focus')) }); await espera(p, 600)
  await p.getByRole('button', { name: 'Colocar', exact: true }).filter({ visible: true }).first().click(); await espera(p, 200); await p.getByRole('menuitem', { name: /^Texto/ }).click(); await espera(p, 500); t.conferir(`${w}: texto em outro momento não empurra`, (await estado(p)).itens.at(-1).pos.modo === 'alta'); await p.context().close()
}
// o quadro da música que está baixando fica na mesma coluna do campo de busca
for (const [w, h] of [[390, 844], [360, 640], [1366, 688]]) blocos[`coluna${w}`] = async () => {
  const p = await t.editor({ largura: w, altura: h, dedo: w < 900 }); await p.getByRole('button', { name: 'Colocar', exact: true }).filter({ visible: true }).first().click(); await espera(p, 200); await p.getByRole('menuitem', { name: /^Música/ }).click(); const d = p.getByRole('dialog', { name: 'Colocar no vídeo' })
  await d.getByLabel('Nome da música ou do artista').fill('lofi'); await d.getByRole('button', { name: 'Buscar' }).click(); await d.getByRole('button', { name: /^Entendi/ }).click(); await d.getByRole('button', { name: /^Baixar e pôr/ }).first().click(); await d.locator('[data-vindo]').waitFor()
  const m = await d.evaluate((x) => { const r = (e) => { const q = e.getBoundingClientRect(); return [Math.round(q.left), Math.round(q.right)] }; return { quadro: r(x.querySelector('[data-vindo]')), coluna: r(x.querySelector('form')) .map((v, k) => v + (k ? -12 : 12)) } }); await t.foto(p, `coluna-${w}`)
  t.conferir(`${w}: música baixando alinhada com a busca`, m.quadro.every((v, k) => Math.abs(v - m.coluna[k]) <= 1), JSON.stringify(m)); await p.context().close()
}
const { longo, ...resto } = blocos
if (!so || so.split(',').includes('longo')) await longo()
await emParalelo(Object.entries(resto).filter(([n]) => !so || so.split(',').includes(n)).map(([n, f]) => async () => { try { await f() } catch (e) { t.conferir(`bloco ${n}`, false, String(e.message).slice(0, 400)) } }), 3)
await t.fim()

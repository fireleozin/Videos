// Projetos e estados do Destaq Cut: lista (apagar, busca, vazia), projeto novo (ordem, envio, sem criar dois), avisos do
// editor, proteções, gerar e atalhos. Uso: node testes/destaq/lista.mjs
import { emParalelo, fecharJanelas, iniciar, vazando } from './comum.mjs'
const t = await iniciar('lista')
const tirarFoto = t.foto
t.foto = async (p, n) => { if (process.env.PASTA) { await p.waitForTimeout(300); await tirarFoto(p, n) } }      // espera a animação
const TELAS = [[1366, 688], [1920, 1000], [1093, 534], [390, 844]]
const TODAS = [[1366, 688], [1093, 534], [390, 844], [360, 640], [844, 390]]
const lista = async (o = {}) => { const p = await t.pagina({ rota: '/destaq-cut', ...o }); await fecharJanelas(p); return p }
const api = async (p, fora) => { await p.evaluate(async (x) => { await import('/src/api/destaqMock.ts'); Object.assign(window.__destaq, x) }, fora) }
const semVazar = async (p, nome) => { const v = await vazando(p); t.conferir(`${nome}: nada vaza`, !v.length, v.slice(0, 3).join(' · ')) }
const gerar = (p) => p.locator('[data-gerar] > button')
const painel = (p) => p.getByRole('dialog', { name: 'Gerar vídeo' })

const blocos = [
  ...TELAS.map(([largura, altura], k) => async () => {
    const o = { largura, altura, dedo: largura < 500, tema: ['brasa', 'painel', 'grafite', 'faixa'][k] }
    let p = await lista({ ...o, rota: '/destaq-cut?cenario=destaq-muitos' })
    await p.getByRole('list', { name: 'Projetos' }).waitFor()
    await semVazar(p, `lista ${largura}`); await t.foto(p, `muitos-${largura}`); await p.context().close()
    p = await lista({ ...o, rota: '/destaq-cut?cenario=destaq-vazio' })
    await p.getByText('Fale o que quer e o vídeo muda').waitFor()
    await semVazar(p, `vazia ${largura}`); await t.foto(p, `vazia-${largura}`)
    await p.getByRole('button', { name: 'Começar um projeto' }).click()
    await p.getByText('Quais vídeos entram?').waitFor()
    await semVazar(p, `novo ${largura}`); await t.foto(p, `novo-${largura}`)
    await p.getByRole('button', { name: 'Escolher vídeos' }).click()
    await p.getByRole('list', { name: 'Ordem dos vídeos' }).waitFor()
    await semVazar(p, `novo com vídeos ${largura}`); await t.foto(p, `novo-videos-${largura}`)
    const b = await p.getByRole('button', { name: 'Começar', exact: true }).filter({ visible: true }).boundingBox()
    t.conferir(`Começar à vista ${largura}`, b.y + b.height <= altura, Math.round(b.y + b.height))
    if (largura < 500) {
      const menores = await p.evaluate(() => [...document.querySelectorAll('main button')].map((x) => [x, x.getBoundingClientRect()]).filter(([, r]) => r.width && r.height < 43.5).map(([x, r]) => `${x.textContent || x.ariaLabel} ${Math.round(r.height)}`))
      t.conferir('dedo: botões de 44 px', !menores.length, menores.join(' · '))
    }
    await p.context().close()
  }),
  async () => {      // apagar e desfazer, abrir
    const p = await lista({ rota: '/destaq-cut?cenario=destaq-muitos' })
    const n = () => p.locator('ul[aria-label="Projetos"] > li').count()
    await p.waitForSelector('ul[aria-label="Projetos"]'); const antes = await n()
    t.conferir('16 projetos com busca', antes === 16, antes)
    const card = p.locator('ul[aria-label="Projetos"] > li').nth(1)
    await card.getByRole('button', { name: /^Mais opções/ }).click(); await t.foto(p, 'menu')
    await p.getByRole('menuitem', { name: /Apagar projeto/ }).click()
    t.conferir('avisa dos originais', await p.getByRole('dialog').getByText('Os vídeos originais não são apagados').isVisible()); await t.foto(p, 'apagar')
    await p.getByRole('button', { name: 'Apagar projeto' }).click(); await p.getByText('foi para a lixeira').waitFor()
    t.conferir('sumiu da lista', await n() === antes - 1); await t.foto(p, 'desfazer')
    await p.getByRole('button', { name: 'Desfazer' }).click(); await p.waitForTimeout(500)
    t.conferir('Desfazer devolve', await n() === antes)
    await p.getByLabel('Procurar projeto').fill('cafe'); await p.waitForTimeout(150)
    t.conferir('busca sem acento', await n() === 4, await n())
    await p.getByLabel('Procurar projeto').fill('zzz'); t.conferir('busca vazia explica', await p.getByText('Nenhum projeto com').isVisible())
    await p.getByRole('button', { name: 'Limpar a busca' }).last().click()
    const b = await p.locator('ul[aria-label="Projetos"] > li').first().boundingBox()
    await p.mouse.click(b.x + 20, b.y + 30); await p.waitForURL(/destaq-cut\/[^?]+/)
    t.conferir('clique em qualquer lugar abre', true, p.url().split('/').pop()); await p.context().close()
  },
  async () => {      // projeto novo: ordem, envio, sem criar dois
    const p = await lista({ rota: '/destaq-cut?novo=1' })
    t.conferir('sem vídeo não começa', await p.getByRole('button', { name: 'Começar', exact: true }).first().isDisabled())
    await p.getByRole('button', { name: 'Escolher vídeos' }).click()
    const nomes = () => p.locator('ul[aria-label="Ordem dos vídeos"] > li').evaluateAll((l) => l.map((x) => x.querySelector('.truncate').textContent))
    await p.waitForSelector('ul[aria-label="Ordem dos vídeos"]')
    t.conferir('ordem da gravação', JSON.stringify(await nomes()) === JSON.stringify(['20261220_0803.mp4', 'GH010584.MP4', '20261220_1830.mp4']), await nomes())
    t.conferir('em pé pela maioria', await p.getByRole('radio', { name: 'Em pé' }).getAttribute('aria-checked') === 'true')
    await p.getByRole('button', { name: 'Descer 20261220_0803.mp4' }).click(); await p.waitForTimeout(80)
    t.conferir('seta muda a ordem', (await nomes())[1] === '20261220_0803.mp4')
    t.conferir('foco fica no botão', await p.evaluate(() => document.activeElement?.getAttribute('aria-label')) === 'Descer 20261220_0803.mp4')
    const pega = p.locator('[title="Arraste para mudar a ordem"]')
    const a = await pega.nth(2).boundingBox(), c = await pega.nth(0).boundingBox()
    await p.mouse.move(a.x + 8, a.y + 20); await p.mouse.down(); await p.mouse.move(c.x + 8, c.y - 4, { steps: 6 }); await t.foto(p, 'arrastando'); await p.mouse.up()
    t.conferir('arrastar muda a ordem', (await nomes())[0] === '20261220_1830.mp4', await nomes())
    await p.getByRole('button', { name: 'Ordem da gravação' }).click(); t.conferir('volta à ordem da gravação', (await nomes())[0] === '20261220_0803.mp4')
    await p.getByRole('button', { name: 'Colar um link' }).click(); await p.getByLabel('Link do vídeo').fill('youtube.com/x'); await p.keyboard.press('Enter')
    t.conferir('link ruim avisa', await p.getByText('O link precisa começar com https://').isVisible())
    await p.getByLabel('Link do vídeo').fill('https://youtu.be/abc123'); await p.keyboard.press('Enter'); t.conferir('link entra no fim', (await nomes())[3] === 'youtu.be/abc123'); await t.foto(p, 'novo-link')
    await p.getByRole('button', { name: 'Trazer do celular' }).click(); await t.foto(p, 'novo-celular')
    // solta dois arquivos na tela: um não é vídeo
    await p.evaluate(() => { const d = new DataTransfer(); d.items.add(new File(['x'], 'foto.jpg', { type: 'image/jpeg' })); d.items.add(new File(['x'], 'solto.mp4', { type: 'video/mp4', lastModified: Date.parse('2026-12-20T09:00:00') }))
      window.dispatchEvent(new DragEvent('drop', { dataTransfer: d, bubbles: true, cancelable: true })) })
    await p.getByText('não é um vídeo e ficou de fora').waitFor(); await t.foto(p, 'novo-enviando')
    t.conferir('espera copiar', await p.getByRole('button', { name: /^Copiando 1 vídeo/ }).first().isDisabled())
    await p.getByRole('button', { name: 'Começar', exact: true }).first().waitFor()
    t.conferir('solto entra pela hora', (await nomes())[1] === 'solto.mp4', await nomes())
    await p.goto(t.base + '/destaq-cut?novo=1'); await p.waitForTimeout(1500); await fecharJanelas(p)
    await p.getByRole('button', { name: 'Escolher vídeos' }).click(); await p.waitForSelector('ul[aria-label="Ordem dos vídeos"]'); await api(p, { atraso: 500 })
    const com = p.getByRole('button', { name: 'Começar', exact: true }).first()
    await com.waitFor(); await com.evaluate((x) => { x.click(); x.click(); x.click() }); await p.waitForURL(/destaq-cut\/novo-/); await p.waitForSelector('.dc-grade'); await api(p, { atraso: 60 })
    t.conferir('faixa preparando com porcentagem', /Preparando a prévia: \d+%/.test(await p.locator('[data-faixa="preparando"]').textContent()), await p.locator('[data-faixa="preparando"]').textContent()); await t.foto(p, 'preparando')
    await p.getByRole('button', { name: 'Projetos', exact: true }).click(); await p.waitForSelector('ul[aria-label="Projetos"]')
    const q = await p.locator('ul[aria-label="Projetos"] > li').count(); t.conferir('três cliques criam um projeto só', q === 2, q); await t.foto(p, 'lista-poucos'); await p.context().close()
  },
  async () => {      // app sem a janela do Windows: usa o seletor do navegador
    const p = await lista({ rota: '/destaq-cut?novo=1' }); await api(p, { semJanela: true })
    const [ch] = await Promise.all([p.waitForEvent('filechooser'), p.getByRole('button', { name: 'Escolher vídeos' }).click()])
    await ch.setFiles([{ name: 'a.mp4', mimeType: 'video/mp4', buffer: Buffer.from('x') }]); await p.getByText('a.mp4').first().waitFor()
    t.conferir('sem a janela do app, escolhe pelo navegador', true); await p.context().close()
  },
  async () => {      // app fechado: lista e editor
    const p = await t.editor(); await api(p, { offline: true })
    await p.locator('.dc-quadro').click(); await p.keyboard.press('ArrowRight'); await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('s')
    await p.locator('[data-faixa="fechado"]').waitFor(); t.conferir('app fechado na faixa', (await p.locator('[data-faixa="fechado"]').textContent()).includes('1 mudança guardada. Entra quando o app abrir.')); await t.foto(p, 'fechado')
    await gerar(p).click(); t.conferir('fechado não gera', await painel(p).getByRole('button', { name: 'Gerar agora' }).isDisabled()); await p.keyboard.press('Escape')
    await p.getByRole('button', { name: 'Projetos', exact: true }).click(); await p.getByText('O app está fechado.').first().waitFor(); await t.foto(p, 'lista-fechado')
    await api(p, { offline: false }); await fecharJanelas(p); await p.getByRole('button', { name: 'Tentar de novo' }).last().click(); await p.waitForSelector('ul[aria-label="Projetos"]'); t.conferir('lista volta', true); await p.context().close()
  },
  ...[[1366, 688], [390, 844], [360, 640], [844, 390]].map(([largura, altura]) => async () => {      // app ocupado: diz, guarda e a mudança entra sozinha
    const dedo = largura < 900, p = await t.editor({ largura, altura, dedo })
    await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), { ErroApi } = await import('/src/api/client.ts'), f = a.ops; let n = 0; a.ops = (...x) => (n++ < 4 ? Promise.reject(new ErroApi(503, 'O projeto está ocupado agora. Tente de novo em alguns segundos.')) : f(...x)) })
    await p.evaluate(() => document.activeElement?.blur()); await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('s')
    const f = p.locator('[data-faixa="ocupado"]'); await f.waitFor(); t.conferir(`ocupado ${largura}: a faixa conta`, (await f.textContent()).includes('O app está ocupado. Suas mudanças estão guardadas.')); await semVazar(p, `ocupado ${largura}`); await t.foto(p, `ocupado-${largura}`)
    await f.waitFor({ state: 'detached', timeout: 15000 }); await p.waitForTimeout(400); const n = await p.evaluate(() => import('/src/api/destaq.ts').then((m) => m.apiDestaq.abrir('exemplo')).then((r) => r.projeto.trechos.length)); t.conferir(`ocupado ${largura}: entrou sozinha`, n === 5, n); await p.context().close()
  }),
  async () => {      // vídeo sumido, erro na prévia, projeto que não existe
    let p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-sumiu', altura: 534, largura: 1093 })
    await p.locator('[data-faixa="sumiu"]').waitFor(); await semVazar(p, 'sumiu 1093'); await t.foto(p, 'sumiu')
    await gerar(p).click(); t.conferir('painel diz o que não entra', await painel(p).getByText('O que não vai entrar').isVisible()); await t.foto(p, 'gerar-sumiu-1093'); await p.keyboard.press('Escape')
    await p.locator('[data-faixa="sumiu"] button').click(); await p.locator('[data-faixa="sumiu"]').waitFor({ state: 'detached' }); t.conferir('mostrar onde está religa', true); await p.context().close()
    p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-erro', largura: 390, altura: 844, dedo: true, tema: 'painel' })
    await p.locator('[data-faixa="erro"]').waitFor(); await semVazar(p, 'erro 390'); await t.foto(p, 'erro-390')
    await gerar(p).click(); await painel(p).waitFor(); await semVazar(p, 'gerar 390'); await t.foto(p, 'gerar-390'); await p.keyboard.press('Escape')
    await p.getByRole('button', { name: 'Tentar de novo' }).click(); await p.locator('[data-faixa="erro"]').waitFor({ state: 'detached' }); t.conferir('tentar de novo a prévia', true); await p.context().close()
    p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-sumiu', largura: 390, altura: 844, dedo: true }); await p.locator('[data-faixa="sumiu"]').waitFor(); await semVazar(p, 'sumiu 390'); await t.foto(p, 'sumiu-390'); await p.context().close()
    p = await t.pagina({ rota: '/destaq-cut/nao-existe' }); await p.getByText('Este projeto não existe mais').waitFor(); await fecharJanelas(p); await t.foto(p, 'naoexiste')
    await p.getByRole('button', { name: 'Ver meus projetos' }).click(); await p.waitForURL(/destaq-cut(\?|$)/); t.conferir('volta para a lista', true); await p.context().close()
  },
  async () => {      // antes de gerar diz quanto leva; o aviso do fim conta o que ficou de fora; assistir não tira do editor
    const p = await t.editor()
    await gerar(p).click(); const tempo = painel(p).getByRole('list', { name: 'Quanto tempo leva' }); await tempo.getByText(/leva .*min neste PC/).waitFor()
    t.conferir('diz a fila e o que é "à noite"', /vídeos? na frente: começa/.test(await tempo.textContent()) && /À noite: começa hoje à 01:00/.test(await tempo.textContent()), await tempo.textContent())
    await painel(p).getByRole('button', { name: 'Gerar agora' }).click(); await painel(p).getByText('Pode continuar mexendo').waitFor(); await p.keyboard.press('Escape')
    await p.getByRole('textbox', { name: 'Diga o que quer' }).fill('legenda amarela'); await p.keyboard.press('Enter')
    const fim = p.getByText('Vídeo pronto, sem o que você mudou depois.'); await fim.waitFor({ timeout: 25000 }); t.conferir('mudou enquanto gerava: o aviso conta', true); await t.foto(p, 'aviso-mudou'); t.conferir('o aviso do fim não gera de novo sozinho', !(await p.getByRole('status').filter({ has: fim }).getByRole('button', { name: 'Gerar de novo' }).count()))
    await p.getByRole('status').filter({ has: fim }).getByRole('button', { name: 'Ver', exact: true }).click(); await painel(p).waitFor(); await p.waitForTimeout(150); t.conferir('o Ver do aviso abre o painel, com o vídeo pronto e o Gerar de novo', await painel(p).getByRole('button', { name: 'Gerar de novo' }).count() === 1); t.conferir('abrir o painel fecha o aviso', !(await fim.count()))
    await painel(p).getByRole('button', { name: 'Ver', exact: true }).click(); const jan = p.getByRole('dialog', { name: undefined }).filter({ has: p.getByRole('button', { name: 'Mandar para o celular' }) }); await jan.waitFor(); await t.foto(p, 'assistir')
    t.conferir('assiste sem sair do editor', /destaq-cut\/exemplo/.test(p.url()) && await jan.getByRole('button', { name: 'Publicar' }).isVisible()); await p.keyboard.press('Escape'); await jan.waitFor({ state: 'detached' }); await p.context().close()
  },
  async () => {      // quanto leva e os avisos vêm do app; "borra" vira pedido
    const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo' }), tempo = painel(p).getByRole('list', { name: 'Quanto tempo leva' })
    await p.evaluate(async () => { const m = await import('/src/api/destaqMock.ts'); void m; window.__pedidos = []; const { apiDestaq: a } = await import('/src/api/destaq.ts'), f = a.previsaoDeGerar; a.previsaoDeGerar = (id) => { window.__pedidos.push(id); return f(id) } })
    await api(p, { previsao: { previsao_s: null, aprendido: false, avisos: [] } }); await gerar(p).click(); await tempo.waitFor(); await p.waitForTimeout(500)
    t.conferir('sem previsão: nenhum número', !/leva|min neste PC/.test(await tempo.textContent()) && !(await painel(p).getByText('Antes de gerar').count()), await tempo.textContent()); await t.foto(p, 'gerar-sem-previsao'); await p.keyboard.press('Escape')
    await api(p, { previsao: { previsao_s: 240, aprendido: true, avisos: ['1 meme ainda está baixando: sai sem ele.', 'A narração ainda está sendo ouvida.'] } }); await gerar(p).click(); await painel(p).getByText('1 meme ainda está baixando: sai sem ele.').waitFor()
    t.conferir('previsão e avisos do app, sem ficar perguntando (o modo de teste do React pergunta em dobro)', /Agora: leva uns 4 min neste PC\./.test(await tempo.textContent()) && await painel(p).locator('[data-aviso]').count() === 2 && await p.evaluate(() => window.__pedidos.length) <= 4, `${await tempo.textContent()} ${await p.evaluate(() => window.__pedidos.join())}`); await t.foto(p, 'gerar-avisos'); await p.keyboard.press('Escape')
    await api(p, { previsao: undefined }); const ver = () => p.evaluate(() => import('/src/api/destaq.ts').then((m) => m.apiDestaq.abrir('exemplo')).then((r) => r.projeto))
    await p.getByRole('textbox', { name: 'Diga o que quer' }).fill('borra o rosto do passageiro'); await p.keyboard.press('Enter'); await p.getByText(/Borrei esta parte/).first().waitFor(); let e = await ver()
    t.conferir('"borra" vira um pedido', e.desfoques.length === 1 && e.desfoques[0].motivo === 'rosto' && e.pedidos.at(-1).estado === 'aplicado', JSON.stringify(e.desfoques))
    await p.evaluate(() => document.activeElement?.blur()); await p.keyboard.press('Control+z'); await p.waitForTimeout(400); e = await ver(); t.conferir('e dá para desfazer', e.desfoques.length === 0 && e.pedidos.at(-1).estado === 'desfeito'); await p.context().close()
  },
  async () => {      // dedo: todo botão do topo, da prévia, dos avisos e do Gerar tem 44 px
    const baixos = (p) => p.evaluate(() => [...document.querySelectorAll('.dc-topo button, .dc-video button, [role="dialog"] button')].filter((b) => { return b.offsetHeight && (b.offsetHeight < 44 || b.offsetWidth < 36) }).map((b) => `${b.getAttribute('aria-label') || b.textContent} ${b.offsetWidth}x${b.offsetHeight}`))
    for (const c of ['limpo', 'erro', 'sumiu']) {
      const p = await t.editor({ rota: `/destaq-cut/exemplo?cenario=destaq-${c}`, largura: 390, altura: 844, dedo: true }); await gerar(p).tap(); await painel(p).waitFor()
      const l = await baixos(p); t.conferir(`${c}: alvo de 44 px`, !l.length, l.join(' · ')); await p.context().close()
    }
  },
  async () => {      // gerar: painel, mudar enquanto gera, pronto, de novo, erro; proteções; atalhos
    const p = await t.editor({ tema: 'faixa' })
    await p.evaluate(() => window.dispatchEvent(new Event('destaq:gerar'))); await painel(p).waitFor(); t.conferir('o chat abre o painel de gerar', true)
    await t.foto(p, 'gerar'); await painel(p).getByRole('button', { name: 'Gerar agora' }).click()
    await painel(p).getByText('Pode continuar mexendo').waitFor(); await p.keyboard.press('Escape'); t.conferir('Esc fecha o painel', !(await painel(p).count()))
    await p.locator('.dc-quadro').click(); await p.keyboard.press('ArrowRight'); await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('s'); await p.waitForTimeout(600)
    await gerar(p).click(); await painel(p).getByText('Você mudou coisas depois de mandar gerar').waitFor(); t.conferir('avisa que mudou depois', /Gerando \d+%/.test(await gerar(p).textContent()), await gerar(p).textContent()); await t.foto(p, 'gerando')
    await p.locator('[data-gerar="antigo"]').waitFor({ timeout: 25000 }); t.conferir('pronto e antigo: gerar de novo', await painel(p).getByText('de antes das últimas mudanças').isVisible()); await t.foto(p, 'antigo')
    await painel(p).getByRole('button', { name: 'Gerar de novo' }).click(); await p.locator('[data-gerar="pronto"]').waitFor({ timeout: 25000 }); await t.foto(p, 'pronto')
    await painel(p).getByRole('button', { name: 'Ver o vídeo' }).click(); await p.waitForURL(/\/lotes\/exemplo$/); t.conferir('Ver o vídeo leva ao vídeo pronto', true); await p.goBack(); await p.waitForSelector('[data-gerar="pronto"]'); await p.waitForTimeout(500); await gerar(p).click()
    await painel(p).getByRole('button', { name: 'Publicar' }).click(); await p.waitForURL(/publicar\?lote=exemplo&item=E1/); t.conferir('leva a Publicar', true); await p.context().close()
  },
  async () => {
    const p = await t.editor({ largura: 1366, altura: 688, tema: 'painel' }); await api(p, { falharGerar: true })
    await p.locator('[data-protecoes] button').first().click(); await p.getByText('Para mudar: Configurações, Canal, Privacidade.').waitFor(); await t.foto(p, 'protecoes')
    t.conferir('proteções dizem o que está ligado', await p.getByText('Placa borrada').isVisible() && await p.getByText('Dados pessoais escondidos').isVisible()); await p.keyboard.press('Escape')
    await gerar(p).click(); await painel(p).getByRole('button', { name: 'Gerar à noite' }).click(); await painel(p).getByText('Na fila para gerar').waitFor(); await t.foto(p, 'noite')
    await painel(p).getByRole('button', { name: 'Tirar da fila' }).click(); await p.getByRole('button', { name: 'Tirar da fila' }).last().click(); await p.locator('[data-gerar="nada"]').waitFor(); t.conferir('tira da fila', true)
    if (!(await painel(p).count())) await gerar(p).click()
    await painel(p).getByRole('button', { name: 'Gerar agora' }).click(); await painel(p).getByRole('button', { name: 'Parar' }).click(); await p.getByText('Parar de gerar?').waitFor(); await t.foto(p, 'parar'); await p.getByRole('button', { name: 'Parar', exact: true }).last().click()
    await p.locator('[data-gerar="nada"]').waitFor(); t.conferir('Parar pergunta e para', true); if (!(await painel(p).count())) await gerar(p).click()
    await painel(p).getByRole('button', { name: 'Gerar agora' }).click(); await p.locator('[data-gerar="erro"]').waitFor({ timeout: 15000 }); await t.foto(p, 'gerar-erro'); t.conferir('erro ao gerar explica', await painel(p).getByText('O disco encheu no meio').isVisible()); await p.keyboard.press('Escape')
    await p.locator('.dc-quadro').click(); await p.keyboard.press('?'); await p.getByRole('dialog').getByText('Atalhos do teclado').waitFor(); await t.foto(p, 'atalhos'); await p.keyboard.press('Escape'); t.conferir('? abre e Esc fecha os atalhos', !(await p.getByRole('dialog').count())); await p.context().close()
  },
  async () => {      // trazer do celular: código, andamento, entrada na lista, erro por arquivo, vencer, gerar outro, fechar
    const p = await lista({ rota: '/destaq-cut?novo=1' })
    await p.evaluate(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'); const w = window.__cel = { abertos: 0, fechados: [], vistos: 0, estado: { estado: 'esperando', arquivos: [] }, expira: 900 }
      apiDestaq.celular = { abrir: async () => ({ id: `c${++w.abertos}`, url: `http://192.168.0.12:8765/c/k7m${w.abertos}`, qr: `data:image/svg+xml,${encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><path d="M1 1h3v3H1zM5 1h3v3H5zM1 5h3v3H1zM6 6h1v1H6z"/></svg>')}`, expira_em: w.expira }), ver: async () => { w.vistos++; return structuredClone(w.estado) }, fechar: async (id) => { w.fechados.push(id) } } })
    const cel = (x) => p.evaluate((y) => Object.assign(window.__cel, y), x), ler = () => p.evaluate(() => window.__cel)
    const abre = () => p.getByRole('button', { name: 'Trazer do celular' }).click(), area = p.locator('[data-celular]')
    await abre(); await area.getByText('192.168.0.12:8765/c/k7m1').waitFor(); { const q = await area.getByRole('img', { name: /Código/ }).boundingBox(); t.conferir('o código abre à vista', q.y > 0 && q.y + q.height < 688, Math.round(q.y + q.height)) } await t.foto(p, 'celular-codigo')
    t.conferir('código com endereço, Firewall, mesma rede e validade', await area.getByRole('img', { name: /Código para apontar/ }).isVisible() && await area.getByText('Redes privadas').isVisible() && await area.getByText(/mesma rede Wi-Fi/).isVisible() && /vale por mais 15 min/.test(await area.textContent()))
    const V = (nome, recebido, caminho = null, erro = null) => ({ nome, tamanho: 1000, recebido, caminho, erro })
    await cel({ estado: { estado: 'recebendo', arquivos: [V('a.mp4', 1000, 'D:\\r\\a.mp4'), V('b.mp4', 420), V('c.mp4', 10, null, 'a conexão caiu no meio.')] } })
    const itens = p.locator('ul[aria-label="Ordem dos vídeos"] > li'); await itens.first().waitFor({ timeout: 6000 }); await t.foto(p, 'celular-chegando')
    t.conferir('o que chegou entra na lista e o recebimento continua', await itens.count() === 1 && await area.isVisible() && (await ler()).fechados.length === 0 && (await ler()).abertos === 1)
    t.conferir('andamento e erro por arquivo', await area.getByText('42%').isVisible() && await area.getByText('Não chegou: a conexão caiu no meio.').isVisible() && await area.getByText('Chegou', { exact: true }).isVisible())
    t.conferir('não começa com vídeo no meio do caminho', await p.getByRole('button', { name: 'Recebendo do celular: 42%' }).first().isDisabled())
    await abre(); await p.getByRole('dialog').getByText('Parar de receber do celular?').waitFor(); await t.foto(p, 'celular-parar'); await p.getByRole('button', { name: 'Continuar recebendo' }).click(); t.conferir('fechar no meio pergunta', await area.isVisible() && !(await ler()).fechados.length)
    await cel({ estado: { estado: 'recebendo', arquivos: [V('a.mp4', 1000, 'D:\\r\\a.mp4'), V('b.mp4', 1000, 'D:\\r\\b.mp4')] } }); await itens.nth(1).waitFor({ timeout: 6000 }); await p.waitForTimeout(2200); t.conferir('cada vídeo entra uma vez só', await itens.count() === 2)
    await cel({ estado: { estado: 'parado', arquivos: [] } }); await area.getByText('Este código venceu').waitFor({ timeout: 6000 }); await t.foto(p, 'celular-venceu'); const v0 = (await ler()).vistos; await p.waitForTimeout(2500); t.conferir('vencido para de perguntar', (await ler()).vistos === v0)
    await cel({ estado: { estado: 'esperando', arquivos: [] } }); await area.getByRole('button', { name: 'Gerar outro código' }).click(); await area.getByText('192.168.0.12:8765/c/k7m2').waitFor(); t.conferir('gerar outro fecha o antigo', (await ler()).fechados.join() === 'c1')
    await abre(); await p.waitForTimeout(200); const v1 = (await ler()).vistos; await p.waitForTimeout(2500); t.conferir('fechar encerra e para de perguntar', (await ler()).fechados.join() === 'c1,c2' && (await ler()).vistos === v1 && await itens.count() === 2, JSON.stringify((await ler()).fechados))
    await abre(); await area.getByText('k7m3').waitFor(); await p.getByRole('button', { name: 'Cancelar' }).click(); await p.waitForTimeout(300); t.conferir('sair da tela encerra', (await ler()).fechados.at(-1) === 'c3')
    await p.context().close()
  },
  async () => {      // celular: a ordem é a da gravação, o som fica fora da lista de vídeos, e cair da rede não é código vencido
    const p = await lista({ rota: '/destaq-cut?novo=1' }), area = p.locator('[data-celular]'), itens = p.locator('ul[aria-label="Ordem dos vídeos"] > li')
    await p.evaluate(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'); const w = window.__cel = { estado: { estado: 'esperando', arquivos: [], conectado: false } }; apiDestaq.celular = { abrir: async () => ({ id: 'c1', url: 'http://192.168.0.12:8765/c/k7m1', qr: 'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg"/%3E', expira_em: 900 }), ver: async () => structuredClone(w.estado), fechar: async () => {} } })
    const cel = (estado, conectado, arquivos) => p.evaluate((y) => { window.__cel.estado = y }, { estado, conectado, arquivos: arquivos.map(([nome, gravado_em, pronto = true]) => ({ nome, tamanho: 1000, recebido: pronto ? 1000 : 300, caminho: pronto ? `D:\\r\\${nome}` : null, erro: null, gravado_em })) })
    await p.getByRole('button', { name: 'Trazer do celular' }).click(); await area.getByText('Esperando o celular.').waitFor(); await p.waitForTimeout(2300); t.conferir('ninguém entrou ainda: não diz "voltar"', await area.getByText('Esperando o celular.').isVisible() && !(await area.getByText('Esperando o celular voltar').count()))
    await cel('esperando', true, []); await area.getByText('Celular ligado', { exact: true }).waitFor({ timeout: 6000 }); await t.foto(p, 'celular-ligado')
    await cel('recebendo', true, [['tarde.mp4', '2026-12-22T17:00:00'], ['manha.mp4', '2026-12-22T08:00:00'], ['VOZ.M4A', null], ['noite.mp4', '2026-12-22T21:00:00', false]]); await itens.nth(1).waitFor({ timeout: 6000 })
    const l = await itens.allTextContents(); t.conferir('ordem da gravação, com a hora', l.length === 2 && /manha\.mp4/.test(l[0]) && /08:00/.test(l[0]) && /tarde\.mp4/.test(l[1]), l.join(' | ')); const som = p.locator('[data-sons-esperando]'); t.conferir('o som não entra na lista de vídeos, e a tela diz o que acontece com ele', await som.getByText('VOZ.M4A').isVisible() && await som.getByText('É um som, e está guardado. Quando o projeto abrir, você escolhe se ele entra como som ou como narração.').isVisible())
    await cel('recebendo', false, [['tarde.mp4', '2026-12-22T17:00:00'], ['manha.mp4', '2026-12-22T08:00:00'], ['VOZ.M4A', null], ['noite.mp4', '2026-12-22T21:00:00', false]]); await area.getByText('Esperando o celular voltar', { exact: true }).waitFor({ timeout: 6000 }); t.conferir('caiu da rede: o código continua valendo', !(await area.getByText('Este código venceu').count()) && await area.getByText('Abra de novo a página no celular: o envio continua de onde parou.').isVisible()); await t.foto(p, 'celular-voltar')
    await cel('parado', false, [['tarde.mp4', '2026-12-22T17:00:00'], ['manha.mp4', '2026-12-22T08:00:00'], ['VOZ.M4A', null]]); await area.getByText('Este código venceu').waitFor({ timeout: 6000 }); t.conferir('parado: só o código venceu', !(await area.getByText('Esperando o celular voltar').count()))
    await p.getByRole('button', { name: 'Começar', exact: true }).first().click(); await p.waitForSelector('.dc-grade'); const c = p.locator('[data-som-celular]'); await c.waitFor(); t.conferir('o projeto abriu: pergunta do som que estava guardado', /VOZ\.M4A chegou do celular/.test(await c.textContent()), await c.textContent())
    await p.waitForTimeout(400); await t.foto(p, 'som-pergunta-1366'); await c.getByRole('button', { name: 'Pôr como narração' }).click(); await c.waitFor({ state: 'detached' }); await p.waitForTimeout(500)
    const i = await p.evaluate(async () => { const id = decodeURIComponent(location.pathname.split('/').pop()); return (await (await import('/src/api/destaq.ts')).apiDestaq.abrir(id)).projeto.itens }); t.conferir('entrou como narração, dos arquivos do projeto', i.length === 1 && i[0].papel === 'narracao' && i[0].origem === 'arquivo' && /VOZ\.M4A$/.test(i[0].ref), JSON.stringify(i)); await p.context().close()
  },
  ...[[1366, 688], [390, 844], [360, 640]].map(([largura, altura]) => async () => {      // som do celular com o projeto aberto: pergunta, "agora não" e Colocar
    const dedo = largura < 500, p = await t.editor({ largura, altura, dedo, rota: '/destaq-cut/exemplo?cenario=destaq-celular-som' }), nome = `som do celular ${largura}`, caixa = p.locator('[data-som-celular]'), itens = () => p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.itens)
    await p.evaluate(() => window.dispatchEvent(new Event('destaq:adicionar-video'))); const j = p.getByRole('dialog'); await j.getByRole('button', { name: 'Trazer do celular' }).click(); await j.locator('[data-som-celular]').waitFor({ timeout: 12000 }); await caixa.scrollIntoViewIfNeeded(); await t.foto(p, `som-janela-${largura}`)
    t.conferir(`${nome}: nunca vira vídeo`, !(await j.locator('ul[aria-label="Ordem dos vídeos"]').getByText('narracao.m4a').count())); await p.waitForTimeout(5500)
    await j.getByRole('button', { name: 'Fechar', exact: true }).click(); const sim = p.getByRole('button', { name: 'Parar', exact: true }); if (await sim.count()) await sim.click(); await j.waitFor({ state: 'detached' }); await caixa.waitFor(); await p.waitForTimeout(400); await semVazar(p, nome); await t.foto(p, `som-solto-${largura}`)
    const q = await caixa.evaluate((e) => { const r = e.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight && [...e.querySelectorAll('button')].every((b) => b.scrollWidth <= b.clientWidth + 1) }); t.conferir(`${nome}: a pergunta cabe`, q); if (dedo) t.conferir(`${nome}: 44 px`, await caixa.getByRole('button').evaluateAll((l) => l.every((b) => b.offsetHeight >= 43.5)))
    const n0 = (await itens()).length; await caixa.getByRole('button', { name: 'Agora não' }).click(); await p.reload(); await p.waitForSelector('.dc-grade'); await p.waitForTimeout(500); t.conferir(`${nome}: "agora não" não pergunta de novo`, !(await caixa.count()))
    await p.getByRole('button', { name: 'Colocar', exact: true }).first().click(); const f = p.getByRole('dialog', { name: 'Colocar no vídeo' }); await f.getByRole('menuitem', { name: /^Som/ }).click(); await f.getByRole('button', { name: 'Do celular: narracao.m4a' }).waitFor(); await t.foto(p, `som-colocar-${largura}`); await f.getByRole('button', { name: 'Do celular: narracao.m4a' }).click(); await f.waitFor({ state: 'detached' }); await p.waitForTimeout(500)
    const l = await itens(); t.conferir(`${nome}: e continua em Colocar, Som`, l.length === n0 + 1 && l.at(-1).origem === 'arquivo' && l.at(-1).midia === 'som' && l.at(-1).papel !== 'narracao', JSON.stringify(l.at(-1))); await p.context().close()
  }),
  ...[[1366, 688], [1093, 534], [390, 844], [360, 640]].map(([largura, altura]) => async () => {      // celular e "mais vídeos" em todas as telas, com o exemplo do app
    const dedo = largura < 500, pequenos = (p, onde) => p.evaluate((s) => [...document.querySelectorAll(s)].filter((b) => b.offsetHeight && b.offsetHeight < 43.5).map((b) => `${b.ariaLabel || b.textContent} ${b.offsetHeight}`), onde)
    let p = await lista({ largura, altura, dedo, rota: '/destaq-cut?novo=1' }); await p.getByRole('button', { name: 'Trazer do celular' }).click(); await p.locator('[data-celular] img').waitFor(); await p.locator('[data-celular]').scrollIntoViewIfNeeded()
    await semVazar(p, `celular ${largura}`); await t.foto(p, `celular-${largura}`); if (dedo) { const l = await pequenos(p, 'main button'); t.conferir(`celular ${largura}: 44 px`, !l.length, l.join(' · ')) }
    await p.locator('ul[aria-label="Ordem dos vídeos"] > li').first().waitFor({ timeout: 40000 }); await t.foto(p, `celular-chegou-${largura}`); t.conferir(`vídeo do celular entra na lista ${largura}`, true); await p.context().close()
    p = await t.editor({ largura, altura, dedo }); await p.evaluate(() => window.dispatchEvent(new Event('destaq:adicionar-video'))); const j = p.getByRole('dialog'); await j.getByText('Mais vídeos no projeto').waitFor(); await t.foto(p, `mais-vazio-${largura}`)
    const cabe = () => p.evaluate(() => { const d = document.querySelector('[role="dialog"]'), r = d.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight && [...d.querySelectorAll('button, input')].filter((b) => b.offsetHeight).every((b) => { const q = b.getBoundingClientRect(); return q.left >= r.left - 1 && q.right <= r.right + 1 }) })
    t.conferir(`mais vídeos ${largura}: cabe`, await cabe()); await j.getByRole('button', { name: 'Trazer do celular' }).click(); await j.locator('[data-celular] img').waitFor(); t.conferir(`mais vídeos ${largura}: celular cabe`, await cabe()); await t.foto(p, `mais-celular-${largura}`)
    await j.getByRole('button', { name: 'Trazer do celular' }).click(); await j.getByRole('button', { name: 'Escolher vídeos' }).click(); await j.getByRole('button', { name: /^Pôr 3 vídeos/ }).waitFor(); t.conferir(`mais vídeos ${largura}: lista cabe`, await cabe()); await t.foto(p, `mais-lista-${largura}`)
    if (dedo) { const l = await pequenos(p, '[role="dialog"] button'); t.conferir(`mais vídeos ${largura}: 44 px`, !l.length, l.join(' · ')) }
    await p.context().close()
  }),
  async () => {      // mais vídeos num projeto aberto
    const p = await t.editor(), j = p.getByRole('dialog'), ver = () => p.evaluate(() => import('/src/api/destaq.ts').then((m) => m.apiDestaq.abrir('exemplo')).then((r) => r.projeto)), a = await ver()
    await p.getByRole('button', { name: 'Ver tudo' }).click(); await p.getByRole('button', { name: 'Mais vídeos no fim' }).click(); await j.getByText('Mais vídeos no projeto').waitFor()
    await j.getByRole('button', { name: 'Escolher vídeos' }).click(); await j.getByRole('button', { name: 'Colar um link' }).click(); await j.getByLabel('Link do vídeo').fill('https://youtu.be/abc123'); await p.keyboard.press('Enter')
    await j.getByRole('button', { name: 'Pôr 4 vídeos no projeto' }).click(); await j.waitFor({ state: 'detached' }); await p.waitForTimeout(400); const b = await ver()
    t.conferir('entram no fim, na ordem', b.videos.length === a.videos.length + 4 && b.trechos.slice(0, a.trechos.length).every((x, k) => x.id === a.trechos[k].id) && b.trechos.length === a.trechos.length + 4, b.videos.map((v) => v.nome).join())
    t.conferir('a linha do tempo mostra e a agulha vai até eles', (await p.locator('.dc-linha [role="group"][aria-label^="Vídeo"]').getAttribute('aria-label')) === `Vídeo, ${b.trechos.length} pedaços`); await t.foto(p, 'mais-entrou')
    t.conferir('acrescentar vira um pedido na lista', b.pedidos.at(-1).resumo === 'Trouxe 4 vídeos' && b.pedidos.length === a.pedidos.length + 1, JSON.stringify(b.pedidos.at(-1)))
    await p.evaluate(() => document.activeElement?.blur()); await p.keyboard.press('Control+z'); await p.waitForTimeout(500); let c = await ver(); t.conferir('desfazer tira os vídeos da linha do tempo', JSON.stringify(c.trechos) === JSON.stringify(a.trechos))
    await p.keyboard.press('Control+y'); await p.waitForTimeout(500); c = await ver(); t.conferir('refazer põe de volta', c.videos.length === b.videos.length && c.trechos.length === b.trechos.length)
    { // desfeito pela lista, com um texto posto depois
      const r = await p.evaluate(async (n) => { const { apiDestaq: x } = await import('/src/api/destaq.ts'); await x.ops('exemplo', { uid: 'z1', rev_base: 0, por: 'mao', grupo: null, ops: [{ op: 'texto.inserir', video: 'V1', inicio: 2, texto: 'FICA' }, { op: 'texto.inserir', video: 'V5', inicio: 2, texto: 'SAI' }] })
        const d = (await x.desfazer('exemplo', n, 'z2')).projeto, v = (await x.refazer('exemplo', n, 'z3')).projeto; const seus = (q) => q.trechos.filter((t) => Number(t.video.slice(1)) > 3).length; return [seus(d), d.itens.map((i) => i.texto).filter(Boolean), seus(v)] }, b.pedidos.at(-1).n)
      // como no núcleo: o vídeo e o que foi posto nele continuam guardados, só não aparecem
      t.conferir('desfazer fora de ordem: só os pedaços dos vídeos saem', r[0] === 0 && r[1].includes('FICA') && r[2] === 4, JSON.stringify(r)) }
    // recusa do app: fica na janela, com a escolha
    await p.getByRole('button', { name: 'Colocar', exact: true }).click(); await p.getByRole('menuitem', { name: /^Mais vídeos/ }).click(); await p.evaluate(async () => { const { apiDestaq } = await import('/src/api/destaq.ts'), { ErroApi } = await import('/src/api/client.ts'); apiDestaq.acrescentarVideos = () => Promise.reject(new ErroApi(400, 'Este arquivo não é um vídeo.')) })
    await j.getByRole('button', { name: 'Escolher vídeos' }).click(); await j.getByRole('button', { name: /^Pôr 3/ }).click(); await j.getByText('Este arquivo não é um vídeo.').waitFor(); t.conferir('erro aparece na janela e a escolha fica', await j.getByRole('button', { name: /^Pôr 3/ }).isEnabled()); await t.foto(p, 'mais-erro')
    await p.keyboard.press('Escape'); await j.waitFor({ state: 'detached' }); await p.context().close()
  },
  async () => {      // vídeo pronto na lista: assistir e mandar para o celular ali mesmo
    const p = await lista({ rota: '/destaq-cut?cenario=destaq-muitos' }); await p.waitForSelector('ul[aria-label="Projetos"]')
    t.conferir('Assistir só no que está pronto', await p.getByRole('button', { name: /^Assistir/ }).count() === 1); await p.getByRole('button', { name: /^Assistir/ }).click()
    const j = p.getByRole('dialog'); await j.getByRole('button', { name: 'Mandar para o celular' }).waitFor(); t.conferir('assistir: abre o vídeo sem sair da lista', /\/destaq-cut$/.test(new URL(p.url()).pathname) && await j.getByRole('button', { name: 'Publicar' }).isVisible()); await t.foto(p, 'lista-assistir'); await p.context().close()
  },
  async () => {      // app fechado ao abrir: diz o que está guardado e volta sozinho; projeto apagado: restaura dali mesmo
    const p = await t.editor({ rota: '/destaq-cut/exemplo?guardar=1' })
    await p.addInitScript(() => { let v; Object.defineProperty(window, '__destaq', { get: () => v, set: (x) => { v = x; if (sessionStorage.getItem('fechado')) x.offline = true } }) })
    await p.evaluate(() => { sessionStorage.setItem('fechado', '1'); window.__destaq.offline = true }); const c = p.getByRole('textbox', { name: 'Diga o que quer' }); await c.fill('escreve GUARDADO aqui'); await c.press('Enter'); await p.waitForTimeout(400); await p.reload()
    await p.getByText('Não consegui abrir este projeto').waitFor(); t.conferir('app fechado: conta a mudança guardada e deixa sair', await p.getByText('A mudança que você fez está guardada e entra sozinha.').isVisible() && await p.getByRole('button', { name: 'Ver meus projetos' }).isVisible()); await t.foto(p, 'nao-abriu')
    await p.evaluate(() => { sessionStorage.clear(); sessionStorage.setItem('destaq-guardar', '1'); window.__destaq.offline = false }); await p.waitForSelector('.dc-grade', { timeout: 15000 }); await p.getByText('Coloquei "GUARDADO"').waitFor({ timeout: 9000 }); t.conferir('app voltou: abre sozinho com a mudança', true)
    await p.evaluate(async () => (await import('/src/api/destaq.ts')).apiDestaq.apagar('exemplo')); await p.reload(); await p.getByText('Este projeto não existe mais').waitFor(); await t.foto(p, 'sumiu')
    await p.getByRole('button', { name: 'Restaurar o projeto' }).click(); await p.waitForSelector('.dc-grade'); t.conferir('restaura o projeto apagado', true); await p.context().close()
    const q = await t.pagina({ rota: '/destaq-cut/nunca-existiu' }); await q.getByRole('button', { name: 'Restaurar o projeto' }).click(); await q.getByText('Ele também não está mais na lixeira.').waitFor(); t.conferir('fora da lixeira: diz', !(await q.getByRole('button', { name: 'Restaurar o projeto' }).count())); await q.context().close()
  },
  async () => {      // soltar da pasta em cima do editor
    const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo' })
    const solta = (em, ...fs) => p.evaluate(({ em, fs }) => { const d = new DataTransfer(); fs.forEach(([n, type]) => d.items.add(new File(['x'], n, { type }))); return ['dragenter', 'dragover', 'drop'].map((n) => { const e = new DragEvent(n, { dataTransfer: d, bubbles: true, cancelable: true }); document.querySelector(em).dispatchEvent(e); return e.defaultPrevented }).slice(1).every(Boolean) }, { em, fs })
    t.conferir('texto solto: segura o arquivo e avisa', await solta('[data-campo-chat] textarea', ['nota.txt', 'text/plain'])); await p.getByText('só entra vídeo, imagem ou som').waitFor()
    t.conferir('foto solta: segura', await solta('.dc-video', ['foto.png', 'image/png'])); await p.getByRole('region', { name: 'Linha do tempo' }).locator('[data-chave^="item:"]').first().waitFor({ timeout: 9000 }); t.conferir('foto solta entra no vídeo', true)
    t.conferir('vídeo solto: segura', await solta('.dc-linha', ['solto.mp4', 'video/mp4'])); const j = p.getByRole('dialog'); await j.getByRole('list', { name: 'Ordem dos vídeos' }).getByText('solto.mp4').waitFor(); t.conferir('vídeo solto abre Mais vídeos com ele', await j.getByRole('list', { name: 'Ordem dos vídeos' }).locator('li').count() === 1); await t.foto(p, 'soltou')
    await solta('[role=dialog]', ['outro.mp4', 'video/mp4']); await j.getByText('outro.mp4').waitFor(); t.conferir('com a janela aberta, só ela recebe', await j.getByRole('list', { name: 'Ordem dos vídeos' }).locator('li').count() === 2); await p.context().close()
  },
  ...[[390, 844], [360, 640]].map(([largura, altura]) => async () => {      // celular: aviso dentro da tela e fora do vídeo; nomes inteiros; o código é para outro celular
    const p = await t.editor({ largura, altura, dedo: true })
    for (let k = 0; k < 3; k++) { await p.getByRole('button', { name: /^Desfazer \(/ }).tap(); await p.waitForTimeout(260) }
    const m = await p.evaluate(() => { const l = /* o do Desfazer mora na barra de cima, ao lado do botão */ [...document.querySelectorAll('[data-avisos] > *, .dc-topo [data-aviso-de]')].map((e) => e.getBoundingClientRect()).filter((r) => r.height), v = document.querySelector('.dc-video').getBoundingClientRect(); return { n: l.length, de: Math.round(l[0].left), ate: Math.round(l[0].right), fora: l[0].top >= v.bottom || l[0].bottom <= v.top } })
    t.conferir(`${largura}: um aviso por vez, dentro da tela e fora do vídeo`, m.n === 1 && m.de >= 0 && m.ate <= largura && m.fora, JSON.stringify(m))
    await p.evaluate(() => window.dispatchEvent(new Event('destaq:adicionar-video'))); const j = p.getByRole('dialog'); await j.getByRole('button', { name: 'Escolher vídeos' }).tap(); await j.getByRole('list', { name: 'Ordem dos vídeos' }).waitFor()
    const cortado = await j.locator('li .truncate').evaluateAll((l) => l.filter((e) => e.scrollWidth > e.clientWidth + 1).map((e) => e.textContent)); t.conferir(`${largura}: nome e hora dos vídeos inteiros`, !cortado.length, cortado.join(' · '))
    await j.getByRole('button', { name: 'Trazer do celular' }).tap(); await j.getByText('O código é para trazer de outro celular.').waitFor(); t.conferir(`${largura}: diz que o código é para outro celular`, true); await p.context().close()
  }),
  ...TODAS.map(([largura, altura]) => async () => {      // apagados: no fim da lista, com os dias que faltam e a volta
    const dedo = largura < 900, p = await lista({ largura, altura, dedo, rota: '/destaq-cut?cenario=destaq-apagados' }), b = p.getByRole('button', { name: /^Apagados \(2\)/ }); await b.waitFor(); await b.click()
    const l = p.getByRole('list', { name: 'Apagados' }); await l.waitFor(); await l.scrollIntoViewIfNeeded(); await semVazar(p, `apagados ${largura}`); await t.foto(p, `apagados-${largura}`)
    t.conferir(`apagados ${largura}: nome e dias que faltam`, /Passeio de madrugada.*some em 28 dias/.test(await l.textContent()) && /Teste da GoPro.*some amanhã/.test(await l.textContent()), await l.textContent())
    if (dedo) t.conferir(`apagados ${largura}: 44 px`, (await l.getByRole('button').first().boundingBox()).height >= 43.5 && (await b.boundingBox()).height >= 43.5)
    await l.getByRole('button', { name: 'Trazer de volta Passeio de madrugada' }).click(); await p.getByRole('list', { name: 'Projetos' }).getByRole('link', { name: 'Passeio de madrugada' }).waitFor(); await p.getByRole('button', { name: /^Apagados \(1\)/ }).waitFor(); t.conferir(`apagados ${largura}: volta para a lista, e a conta desce`, true); await p.context().close()
  }),
  async () => {      // apagados: apagar soma na conta; lista vazia ainda mostra
    const p = await lista(); await p.getByRole('button', { name: /^Mais opções/ }).first().click(); t.conferir('sem apagados, nada aparece', !(await p.getByRole('button', { name: /^Apagados/ }).count())); await p.getByRole('menuitem', { name: /Apagar projeto/ }).click(); await p.getByRole('button', { name: 'Apagar projeto' }).click()
    await p.getByText('Fale o que quer e o vídeo muda').waitFor(); t.conferir('apagou o único: a lista vazia mostra Apagados (1) e de onde se edita', await p.getByRole('button', { name: /^Apagados \(1\)/ }).isVisible() && await p.getByText('Edite aqui no PC. Do celular, por enquanto, você manda os vídeos.').isVisible()); await t.foto(p, 'vazia-apagados'); await p.context().close()
  },
  ...TODAS.map(([largura, altura]) => async () => {      // começar igual ao último
    const dedo = largura < 900, p = await lista({ largura, altura, dedo }); await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'); await a.ops('exemplo', { uid: 'i1', rev_base: 0, por: 'mao', grupo: null, ops: [{ op: 'regra.definir', chave: 'legenda.cor', valor: '#FFD84D' }, { op: 'pausas.definir', jeito: 'acelerar', velocidade: 4 }] }); const f = a.criar; a.criar = (n) => { window.__criou = n; return f(n) } })
    await p.getByRole('button', { name: 'Projeto novo', exact: true }).last().click(); await p.getByRole('button', { name: 'Escolher vídeos' }).click(); const g = p.locator('[data-igual]'); await g.waitFor(); await g.scrollIntoViewIfNeeded(); const chave = g.getByRole('switch', { name: /Começar igual ao último/ })
    t.conferir(`igual ${largura}: diz de qual projeto, e nasce desligado`, /Vídeo de sexta/.test(await g.textContent()) && await chave.getAttribute('aria-checked') === 'false', await g.textContent()); await chave.click(); await semVazar(p, `igual ${largura}`); await t.foto(p, `igual-${largura}`)
    await p.getByRole('button', { name: 'Começar', exact: true }).filter({ visible: true }).click(); await p.waitForURL(/destaq-cut\/novo-/); const r = await p.evaluate(async () => [window.__criou.como, (await (await import('/src/api/destaq.ts')).apiDestaq.abrir(location.pathname.split('/').pop())).projeto])
    t.conferir(`igual ${largura}: o projeto novo nasce com as regras e as pausas, sem os cortes`, r[0] === 'exemplo' && r[1].regras.some((x) => x.chave === 'legenda.cor' && x.valor === '#FFD84D') && r[1].pausas.velocidade === 4 && !r[1].itens.length, JSON.stringify([r[0], r[1].regras, r[1].pausas])); await p.context().close()
  }),
  async () => {      // gerar deu erro: modo seguro; a frase do que entra; o que vai no vídeo
    const p = await t.editor(); await api(p, { falharGerar: true }); await gerar(p).click(); await painel(p).getByText('Entra tudo o que você mudar até o vídeo começar a ser montado.').waitFor()
    const v = painel(p).getByRole('region', { name: 'O que vai no vídeo' }); t.conferir('o que vai no vídeo: textos, cortes e legenda', /“R\$ 300 NO BOLSO”/.test(await v.textContent()) && /Saiu.*1 pedaço, 12 s/.test(await v.textContent()) && /Legenda.*ligada/.test(await v.textContent()), await v.textContent()); await t.foto(p, 'gerar-oque')
    await painel(p).getByRole('button', { name: 'Gerar agora' }).click(); await p.locator('[data-gerar="erro"]').waitFor({ timeout: 15000 }); t.conferir('erro: motivo, tentar de novo e modo seguro', await painel(p).getByText('O disco encheu no meio').isVisible() && await painel(p).getByRole('button', { name: 'Tentar de novo' }).isVisible() && await painel(p).getByText('usa só o processador e demora mais. Tudo o que você pôs continua no vídeo.').isVisible()); await t.foto(p, 'gerar-seguro')
    await painel(p).getByRole('button', { name: 'Gerar no modo seguro' }).click(); await p.locator('[data-gerar="gerando"]').waitFor(); t.conferir('modo seguro vai no pedido', await p.evaluate(() => window.__destaq.seguro) === true); await p.locator('[data-gerar="pronto"]').waitFor({ timeout: 25000 }); t.conferir('e o vídeo sai', true)
    await p.keyboard.press('Escape'); await p.evaluate(() => window.dispatchEvent(new CustomEvent('destaq:gerar'))); await p.context().close()
  },
  async () => {      // tocar numa linha do resumo leva ao lugar
    const p = await t.editor(); await gerar(p).click(); await painel(p).getByRole('button', { name: /R\$ 300 NO BOLSO/ }).click(); await p.waitForTimeout(300); const s = await p.locator('[data-barra-previa]').textContent(); t.conferir('leva ao texto e fecha o painel', /^0:0[2-4],/.test(s) && !(await painel(p).count()), s); await p.context().close()
  },
  ...[[1366, 688], [390, 844], [360, 640], [844, 390]].map(([largura, altura]) => async () => {      // o que vai no video: curto, com tudo, e Gerar agora sempre a vista
    const dedo = largura < 900, nome = `resumo ${largura}x${altura}`, p = await t.editor({ largura, altura, dedo })
    await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), T = (s, texto) => ({ op: 'texto.inserir', video: 'V1', inicio: s, fim: s + 1.5, texto }), op = (ops) => a.ops('exemplo', { uid: `r${Math.random()}`, rev_base: 0, por: 'mao', grupo: null, ops })
      await op([T(50, 'SUMIU'), ...Array.from({ length: 9 }, (_, k) => T(20 + k * 3, `TEXTO ${k + 1}`))]); await op([{ op: 'trecho.cortar', video: 'V1', inicio: 49, fim: 54 }]); await op([{ op: 'musica.inserir', faixa: 'f1', nome: 'Estrada boa', video: 'V1', inicio: 5, fim: 40 }]); await a.chat('exemplo', { uid: 'c1', frase: 'corta de 0:10 a 0:40', agulha: { video: 'V1', s: 1 }, selecionado: null }) })
    await p.evaluate(() => window.dispatchEvent(new Event('focus'))); await p.waitForTimeout(500); await gerar(p).click(); const j = painel(p), v = j.getByRole('region', { name: 'O que vai no vídeo' }), agora = j.getByRole('button', { name: 'Gerar agora' }); await v.waitFor(); await p.waitForTimeout(300)
    const cabe = () => agora.evaluate((b) => { const r = b.getBoundingClientRect(), x = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return r.top >= 0 && r.bottom <= innerHeight && b.contains(x) }), linhas = v.locator('li')
    t.conferir(`${nome}: Gerar agora à vista ao abrir`, await cabe()); t.conferir(`${nome}: até 6 linhas, com um pouco de cada`, await linhas.count() === 6 && /Legenda.*ligada/.test(await v.textContent()) && /Saiu/.test(await v.textContent()) && /Risada/.test(await v.textContent()) && /Estrada boa/.test(await v.textContent()) && /Efeito1\szoom0:14/.test(await v.textContent()), await v.textContent()); await t.foto(p, `resumo-${largura}`)
    t.conferir(`${nome}: diz o que não vai e o que espera resposta`, /Texto “SUMIU” estava num pedaço que você tirou/.test(await j.textContent()) && /1 pedido espera a sua resposta/.test(await j.textContent()) && !/SUMIU/.test(await v.textContent()), await j.textContent())
    await v.getByRole('button', { name: /^Ver mais \d/ }).click(); await p.waitForTimeout(150); t.conferir(`${nome}: Ver mais mostra todos, e Gerar continua à vista`, await linhas.count() === 15 && await cabe(), await linhas.count()); await t.foto(p, `resumo-mais-${largura}`)
    if (dedo) { const l = await j.evaluate((d) => [...d.querySelectorAll('button')].filter((b) => b.offsetHeight && b.offsetHeight < 43.5).map((b) => b.textContent)); t.conferir(`${nome}: 44 px`, !l.length, l.join(' · ')) }
    t.conferir(`${nome}: nada vaza para o lado`, await j.evaluate((d) => d.scrollWidth <= d.clientWidth + 1 && d.getBoundingClientRect().right <= innerWidth))
    await v.getByRole('button', { name: /Risada/ }).click(); await p.waitForTimeout(300); const s = await p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.itens.find((i) => i.nome === 'Risada').inicio), b = (await p.locator('[data-barra-previa]').textContent()).match(/(\d+):(\d+),(\d)/).slice(1).map(Number)
    t.conferir(`${nome}: tocar no som fecha e para dentro dele`, !(await j.count()) && Math.abs(b[0] * 60 + b[1] + b[2] / 10 - s - 0.3) < 0.15, `${b} de ${s}`)
    await gerar(p).click(); await j.getByRole('button', { name: 'Ver no chat' }).click(); await p.waitForTimeout(400); t.conferir(`${nome}: a pergunta aparece no chat`, !(await j.count()) && await p.getByRole('log', { name: 'Conversa' }).isVisible()); await p.context().close()
  }),
  async () => {      // gerou de novo um vídeo que já tinha sido postado
    const p = await t.editor(); await gerar(p).click(); await painel(p).getByRole('button', { name: 'Gerar agora' }).click(); await p.locator('[data-gerar="pronto"]').waitFor({ timeout: 25000 }); t.conferir('primeira vez: "Vídeo pronto" e Publicar', await painel(p).getByRole('button', { name: 'Publicar', exact: true }).isVisible()); await p.keyboard.press('Escape')
    await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), f = a.pronto; a.pronto = async (id) => ({ ...(await f(id)), postado_em: { tiktok: true }, postado_quando: '2026-12-20T18:00:00' }) })
    await p.locator('.dc-quadro').click(); await p.keyboard.press('ArrowRight'); await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('s'); await p.locator('[data-gerar="antigo"]').waitFor(); await gerar(p).click(); await painel(p).getByRole('button', { name: 'Gerar de novo' }).click(); await p.locator('[data-gerar="pronto"]').waitFor({ timeout: 25000 })
    t.conferir('versão nova: diz que a de antes já foi postada, e quando', await painel(p).getByText('Versão nova pronta').isVisible() && await painel(p).getByText(/A de antes já foi postada em 20\/12\./).isVisible() && await painel(p).getByRole('button', { name: 'Publicar de novo' }).isVisible()); await t.foto(p, 'versao-nova'); await p.context().close()
  },
  ...TODAS.map(([largura, altura]) => async () => {      // disco cheio: quantas mudanças, liberar espaço e tentar de novo
    const dedo = largura < 900, p = await t.editor({ largura, altura, dedo, rota: '/destaq-cut/exemplo?cenario=destaq-disco' }); await p.evaluate(() => document.activeElement?.blur()); for (const _ of [1, 2]) { await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('s') }
    const f = p.locator('[data-faixa="disco"]'); await f.waitFor(); await p.waitForTimeout(200); t.conferir(`disco ${largura}: diz o disco e quantas mudanças`, /O disco D: encheu\. Suas últimas 2 mudanças ainda não foram salvas\./.test(await f.textContent()), await f.textContent()); await semVazar(p, `disco ${largura}`); await t.foto(p, `disco-${largura}`)
    const c = await f.evaluate((e) => { const q = e.querySelector('p'); return [q.scrollHeight - q.clientHeight, ...[...e.querySelectorAll('button')].map((b) => b.offsetHeight)] }); t.conferir(`disco ${largura}: a frase inteira${dedo ? ' e 44 px' : ''}`, c[0] <= 1 && (!dedo || c.slice(1).every((h) => h >= 44)), JSON.stringify(c))
    await f.getByRole('button', { name: 'Liberar espaço' }).click(); const j = p.getByRole('dialog'); await j.getByText(/^Liberar /).first().waitFor(); await p.evaluate(() => { window.__destaq.discoCheio = false }); await j.getByRole('button', { name: 'Liberar espaço' }).click(); await f.waitFor({ state: 'detached', timeout: 9000 }); await p.waitForTimeout(400)
    const n = await p.evaluate(() => import('/src/api/destaq.ts').then((m) => m.apiDestaq.abrir('exemplo')).then((r) => r.projeto.trechos.length)); t.conferir(`disco ${largura}: liberou, e as mudanças entram sozinhas`, n === 6, n); await p.context().close()
  }),
  async () => {      // mais vídeos: aqui (divide e entra ali) ou no fim
    const p = await t.editor(), j = p.getByRole('dialog'), ver = () => p.evaluate(() => import('/src/api/destaq.ts').then((m) => m.apiDestaq.abrir('exemplo')).then((r) => r.projeto)), a = await ver()
    await p.evaluate(() => document.activeElement?.blur()); await p.keyboard.press('Home'); for (let k = 0; k < 15; k++) await p.keyboard.press('Shift+ArrowRight')
    await p.getByRole('button', { name: 'Colocar', exact: true }).click(); await p.getByRole('menuitem', { name: /^Mais vídeos/ }).click(); await j.getByRole('radio', { name: 'Aqui, em 0:15' }).waitFor(); t.conferir('pelo Colocar já vem em "Aqui"', await j.getByRole('radio', { name: 'Aqui, em 0:15' }).getAttribute('aria-checked') === 'true')
    await j.getByRole('button', { name: 'Escolher vídeos' }).click(); await j.getByRole('button', { name: /^Pôr 3/ }).waitFor(); await t.foto(p, 'mais-aqui'); await j.getByRole('button', { name: /^Pôr 3/ }).click(); await j.waitFor({ state: 'detached' }); await p.waitForTimeout(500); const b = await ver(), T = b.trechos
    t.conferir('aqui: divide o pedaço e os três entram ali, na ordem', T.length === a.trechos.length + 4 && T[0].video === 'V1' && Math.abs(T[0].fim - 15) < 0.05 && T.slice(1, 4).map((x) => x.video).join() === 'V4,V5,V6' && T[4].video === 'V1' && Math.abs(T[4].inicio - 15) < 0.05, JSON.stringify(T.map((x) => [x.video, x.inicio, x.fim])))
    t.conferir('diz onde entraram', await p.getByText('3 vídeos entraram em 0:15.').isVisible())
    // numa emenda não divide de novo; no fim do vídeo não há "aqui"
    await p.evaluate(() => document.activeElement?.blur()); await p.keyboard.press('Home'); await p.getByRole('button', { name: 'Colocar', exact: true }).click(); await p.getByRole('menuitem', { name: /^Mais vídeos/ }).click(); await j.getByRole('button', { name: 'Escolher vídeos' }).click(); await j.getByRole('button', { name: /^Pôr 3/ }).click(); await j.waitFor({ state: 'detached' }); await p.waitForTimeout(500); const c = await ver(); t.conferir('no começo: entra antes de tudo, sem dividir', c.trechos.length === T.length + 3 && c.trechos[0].video === 'V7', c.trechos.map((x) => x.video).join())
    await p.evaluate(() => document.activeElement?.blur()); await p.keyboard.press('End'); await p.getByRole('button', { name: 'Colocar', exact: true }).click(); await p.getByRole('menuitem', { name: /^Mais vídeos/ }).click(); await j.getByText('Mais vídeos no projeto').waitFor(); t.conferir('parado no fim: nem pergunta', !(await j.getByRole('radio', { name: /^Aqui/ }).count())); await p.context().close()
  },
  ...TODAS.map(([largura, altura]) => async () => {      // arquivo grande solto na janela: pergunta antes de copiar, com andamento e cancelar
    const dedo = largura < 900, p = await t.editor({ largura, altura, dedo }), j = p.getByRole('dialog')
    const solta = (onde, nome, bytes) => p.evaluate(({ onde, nome, bytes }) => { const f = new File(['x'], nome, { type: 'video/mp4' }); Object.defineProperty(f, 'size', { value: bytes }); const e = new DragEvent('drop', { bubbles: true, cancelable: true }); Object.defineProperty(e, 'dataTransfer', { value: { types: ['Files'], files: [f] } }); document.querySelector(onde).dispatchEvent(e) }, { onde, nome, bytes })
    await p.evaluate(async () => { const { api } = await import('/src/api/client.ts'); window.__copias = []; api.enviarVideo = (f, ver) => { const c = { nome: f.name, ver, cancelou: false }; window.__copias.push(c); return { promessa: new Promise((ok, nao) => { c.ok = () => ok({ caminho: `D:\\copias\\${f.name}`, nome: f.name, tamanho: f.size }); c.nao = nao }), cancelar: () => { c.cancelou = true; c.nao(new Error('Envio cancelado.')) } } } })
    await solta('.dc-video', 'passeio.mp4', 3.8 * 1024 ** 3); const q = j.locator('[data-copia="pergunta"]'); await q.waitFor(); await p.waitForTimeout(250)
    t.conferir(`copiar ${largura}: diz o tamanho, o tempo e o espaço antes de copiar`, /^Vou copiar 3,8 GB para o app \(uns 2 min; há [\d,]+ GB livres\)\./.test(await q.textContent()) && await p.evaluate(() => window.__copias.length) === 0, await q.textContent())
    t.conferir(`copiar ${largura}: cabe`, await j.evaluate((d) => { const r = d.getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight && [...d.querySelectorAll('button')].every((b) => { const x = b.getBoundingClientRect(); return !x.width || (x.left >= r.left && x.right <= r.right) }) })); await t.foto(p, `copiar-${largura}`)
    if (dedo) { const l = await j.evaluate((d) => [...d.querySelectorAll('button')].filter((b) => b.offsetHeight && b.offsetHeight < 43.5).map((b) => b.ariaLabel || b.textContent)); t.conferir(`copiar ${largura}: 44 px`, !l.length, l.join()) }
    await q.getByRole('button', { name: 'Copiar', exact: true }).click(); await p.waitForFunction(() => window.__copias.length === 1); await p.evaluate(() => window.__copias[0].ver(0.42)); const an = j.locator('[data-copia="andando"]'); await an.getByText('Copiando 1 vídeo: 42%').waitFor(); await t.foto(p, `copiando-${largura}`)
    await an.getByRole('button', { name: 'Cancelar a cópia' }).click(); await an.waitFor({ state: 'detached' }); t.conferir(`copiar ${largura}: cancelar para e tira da lista`, await p.evaluate(() => window.__copias[0].cancelou) && !(await j.getByText('passeio.mp4').count()))
    await solta('[role=dialog]', 'passeio.mp4', 3.8 * 1024 ** 3); await q.getByRole('button', { name: 'Escolher no PC, sem copiar' }).click(); await j.getByRole('button', { name: /^Pôr 3/ }).waitFor(); t.conferir(`copiar ${largura}: escolher no PC não copia nada`, await p.evaluate(() => window.__copias.length) === 1 && !(await q.count()))
    await solta('[role=dialog]', 'enorme.mp4', 900 * 1024 ** 3); await q.getByText(/^Não cabe uma cópia de 900 GB/).waitFor(); t.conferir(`copiar ${largura}: sem espaço, só escolher no PC`, !(await q.getByRole('button', { name: 'Copiar', exact: true }).count())); await t.foto(p, `nao-cabe-${largura}`); await p.context().close()
  }),
  async () => {      // achado: efeitos na lista do que vai: iguais demais juntos, borrão que deu certo, e o que ficou num pedaço tirado
    const p = await t.editor(); await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), op = (ops) => a.ops('exemplo', { uid: `r${Math.random()}`, rev_base: 0, por: 'mao', grupo: null, ops }), E = (tipo, inicio, video = 'V1') => ({ op: 'efeito.inserir', tipo, video, inicio })
      await op([E('zoom', 25), E('zoom', 32), E('velocidade', 40), E('tremor', 50)]); await op([{ op: 'desfoque.inserir', video: 'V1', s: 4, x: 0.3, y: 0.5, w: 0.3, h: 0.1, motivo: 'rosto' }]); await op([{ op: 'trecho.cortar', video: 'V1', inicio: 49, fim: 54 }]) })
    await p.evaluate(() => window.dispatchEvent(new Event('focus'))); await p.waitForTimeout(500); await gerar(p).click(); const j = painel(p), v = j.getByRole('region', { name: 'O que vai no vídeo' }); await v.waitFor(); if (await v.getByRole('button', { name: /^Ver mais/ }).count()) await v.getByRole('button', { name: /^Ver mais/ }).click()
    const x = await v.textContent(); t.conferir('efeitos: os três zooms e a câmera lenta numa linha só, com a hora do primeiro, e o borrão na dele', /Efeitos3\szooms, 1\scâmera lenta0:14/.test(x) && (x.match(/Efeito/g) ?? []).length === 1 && /ProteçãoBorrão no rosto/.test(x), x); t.conferir('efeitos: o do pedaço tirado está no que não entra', /Efeito Tremor estava num pedaço que você tirou/.test(await j.textContent()) && !/Tremor/.test(x), await j.textContent()); await t.foto(p, 'gerar-efeitos'); await p.context().close()
  },
  ...[[1366, 688], [390, 844], [844, 390]].map(([largura, altura]) => async () => {      // efeitos-contados: singular e plural, inteiros, e tocar leva ao primeiro
    const dedo = largura < 900, p = await t.editor({ largura, altura, dedo, rota: '/destaq-cut/exemplo?cenario=destaq-limpo' }); await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), E = (tipo, inicio, x) => ({ op: 'efeito.inserir', tipo, video: 'V1', inicio, ...x })
      await a.ops('exemplo', { uid: 'c1', rev_base: 0, por: 'mao', grupo: null, ops: [E('zoom', 40), E('zoom', 20), E('velocidade', 12, { velocidade: 0.5 }), E('velocidade', 50, { velocidade: 0.4 }), E('velocidade', 60, { velocidade: 3 }), E('tremor', 25), E('tremor', 30), E('congelar', 35)] }); window.dispatchEvent(new Event('focus')) })
    await p.waitForTimeout(500); await gerar(p).click(); const v = painel(p).getByRole('region', { name: 'O que vai no vídeo' }), l = v.getByRole('button', { name: /Efeitos/ }); await l.waitFor(); const x = (await l.textContent()).replace(/\u00a0/g, ' '); t.conferir(`efeitos-contados ${largura}: uma linha, contas certas`, x === 'Efeitos2 câmeras lentas, 2 zooms, 2 tremores, 1 imagem congelada, 1 trecho acelerado0:12', x)
    t.conferir(`efeitos-contados ${largura}: nada cortado`, await l.evaluate((b) => [...b.querySelectorAll('span')].every((s) => s.scrollWidth <= s.clientWidth + 1 || getComputedStyle(s).display === 'inline'))); await l.scrollIntoViewIfNeeded(); await t.foto(p, `efeitos-contados-${largura}`)
    await l.click(); await p.waitForTimeout(400); const h = (await p.locator('[data-barra-previa]').textContent()).match(/(\d+):(\d+),(\d)/).slice(1).map(Number); t.conferir(`efeitos-contados ${largura}: tocar fecha e leva ao primeiro`, !(await painel(p).count()) && Math.abs(h[0] * 60 + h[1] + h[2] / 10 - 12.3) < 0.5, h.join()); await p.context().close()
  }),
  ...TODAS.map(([largura, altura]) => async () => {      // achado: desfez a única mudança com o disco cheio: nada mais espera para salvar
    const dedo = largura < 900, p = await t.editor({ largura, altura, dedo, rota: '/destaq-cut/exemplo?cenario=destaq-disco' }), f = p.locator('[data-faixa="disco"]'); await p.evaluate(() => document.activeElement?.blur()); await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('s'); await f.waitFor(); await p.keyboard.press('Control+z'); await p.waitForTimeout(400)
    t.conferir(`disco ${largura}: sem mudança esperando, só pede espaço`, /encheu\. Libere espaço para continuar mudando o vídeo\./.test(await f.textContent()) && !/salva/.test(await f.textContent()), await f.textContent()); await semVazar(p, `disco vazio ${largura}`); await p.context().close()
  }),
  ...[[844, 390], [360, 640], [390, 844]].map(([largura, altura]) => async () => {      // achado: no celular, Escolher vídeos na primeira vista; Começar só com vídeo; e nada de "aqui no PC"
    const p = await lista({ largura, altura, dedo: true, rota: '/destaq-cut?cenario=destaq-vazio' }); await p.getByText('Fale o que quer e o vídeo muda').waitFor(); t.conferir(`${largura}: a tela vazia não diz que é o PC`, !(await p.getByText('Edite aqui no PC').isVisible()))
    await p.getByRole('button', { name: 'Começar um projeto' }).click(); const b = p.getByRole('button', { name: 'Escolher vídeos' }), c = p.getByRole('button', { name: 'Começar', exact: true }).filter({ visible: true }); await b.waitFor(); await p.evaluate(() => scrollTo(0, 0)); await p.waitForTimeout(200); const r = await b.boundingBox()
    t.conferir(`${largura}: Escolher vídeos inteiro na primeira vista, sem Começar apagado`, r.y + r.height <= altura && !(await c.count()), JSON.stringify(r)); await b.click(); await p.getByRole('list', { name: 'Ordem dos vídeos' }).waitFor(); const d = await c.boundingBox(); t.conferir(`${largura}: escolheu, o Começar aparece à mão`, d.y + d.height <= altura && await c.isEnabled()); await p.context().close()
  }),
  ...[[390, 844], [360, 640], [844, 390]].map(([largura, altura]) => async () => {      // celular-pronto: baixar é o principal, Publicar vem depois com "melhor no PC", e nada de QR
    const p = await t.editor({ largura, altura, dedo: true, rota: '/destaq-cut/exemplo?cenario=destaq-limpo&midia=/teste-midia/' }), nome = `celular-pronto ${largura}`
    await p.evaluate(() => { window.__baixou = []; document.addEventListener('click', (e) => { const a = e.target.closest?.('a[download]'); if (a) { e.preventDefault(); window.__baixou.push([a.getAttribute('href'), a.download]) } }, true) })
    await gerar(p).tap(); await painel(p).getByRole('button', { name: 'Gerar agora' }).tap(); await p.locator('[data-gerar="pronto"]').waitFor({ timeout: 25000 })
    const cor = (x) => x.evaluate((b) => b.className.includes('bg-primario')), caixas = async (d) => { const l = []; for (const n of [/^Baixar o vídeo/, /^Publicar/]) { const b = d.getByRole('button', { name: n }); l.push({ ...(await b.boundingBox()), cor: await cor(b) }) } return l }
    const certo = ([a, b]) => a.cor && !b.cor && a.height >= 44 && b.height >= 44 && (a.y < b.y || a.x < b.x) && [a, b].every((x) => x.x >= 0 && x.x + x.width <= largura && x.y + x.height <= altura)
    await painel(p).getByRole('button', { name: 'Baixar o vídeo' }).waitFor(); await p.waitForTimeout(300); const c1 = await caixas(painel(p)); t.conferir(`${nome}: no painel, Baixar é o principal e Publicar vem depois`, certo(c1) && /melhor no PC/.test(await painel(p).getByRole('button', { name: /^Publicar/ }).textContent()), JSON.stringify(c1)); await t.foto(p, `celular-pronto-painel-${largura}`)
    await painel(p).getByRole('button', { name: 'Assistir' }).tap(); const j = p.locator('[role=dialog][aria-modal=true]'); await j.waitFor(); await p.waitForTimeout(400); const c2 = await caixas(j)
    t.conferir(`${nome}: na janela também, sem o QR`, certo(c2) && !(await p.getByRole('button', { name: 'Mandar para o celular' }).count()) && /melhor no PC/.test(await j.textContent()), JSON.stringify(c2)); await t.foto(p, `celular-pronto-${largura}`); await semVazar(p, nome)
    await j.getByRole('button', { name: 'Baixar o vídeo' }).tap(); await p.waitForTimeout(200); const b = await p.evaluate(() => window.__baixou), nomeArq = b[0]?.[1] ?? ''
    t.conferir(`${nome}: baixa do endereço do vídeo pronto, com o nome do projeto`, b.length === 1 && b[0][0] === '/teste-midia/V1.mp4' && /\.mp4$/.test(nomeArq) && nomeArq.length > 5 && !/[\\/:*?"<>|]/.test(nomeArq), JSON.stringify(b)); await p.context().close()
  }),
  async () => {      // celular-pronto: na lista também; e a janela do QR, em tela estreita de PC, põe os passos embaixo e o endereço vira link
    let p = await lista({ largura: 390, altura: 844, dedo: true, rota: '/destaq-cut?cenario=destaq-muitos' }); await p.getByRole('button', { name: /^Assistir/ }).tap(); await p.getByRole('dialog').getByRole('button', { name: 'Baixar o vídeo' }).tap(); t.conferir('celular-pronto lista: Baixar; no exemplo, diz que não há arquivo', await p.getByText('Exemplo: o vídeo seria baixado agora.').waitFor({ timeout: 3000 }).then(() => true, () => false)); await p.context().close()
    p = await lista({ largura: 390, altura: 844, rota: '/destaq-cut?cenario=destaq-muitos' }); await p.getByRole('button', { name: /^Assistir/ }).click(); await p.getByRole('button', { name: 'Mandar para o celular' }).click(); const a = p.getByRole('link', { name: /^http/ }); await a.waitFor()
    const m = await p.evaluate(() => { const q = document.querySelector('img[alt^="QR code"]').getBoundingClientRect(), o = [...document.querySelectorAll('[role=dialog] ol')].at(-1).getBoundingClientRect(); return { qr: q.bottom, passos: o.top, larg: o.width } }); t.conferir('QR em janela estreita: passos embaixo, largos', m.passos >= m.qr && m.larg > 260 && /^http/.test(await a.getAttribute('href')), JSON.stringify(m)); await t.foto(p, 'qr-estreito'); await p.context().close()
  },
  ...[[390, 844], [360, 640], [844, 390]].map(([largura, altura]) => async () => {      // apagar-dedo: na lista, a confirmação tem o tamanho da do editor e fica embaixo
    const p = await lista({ largura, altura, dedo: true, rota: '/destaq-cut?cenario=destaq-muitos' }); await p.getByRole('button', { name: /^Mais opções/ }).first().tap(); await p.getByRole('menuitem', { name: /Apagar projeto/ }).tap(); await p.locator('[data-confirmar]').waitFor(); await p.waitForTimeout(300)
    const m = await p.evaluate(() => { const l = [...document.querySelectorAll('[data-confirmar] > button')].map((b) => b.getBoundingClientRect()); return { h: l.map((r) => r.height), y: l.map((r) => r.top), sobra: innerHeight - document.querySelector('[data-confirmar]').closest('[role=dialog]').getBoundingClientRect().bottom } }); await t.foto(p, `apagar-dedo-${largura}`)
    t.conferir(`apagar-dedo ${largura}: botões de 48 px lado a lado, com a janela embaixo`, m.h.every((h) => h >= 47.5) && m.y[0] === m.y[1] && m.sobra <= 16 && m.sobra >= 0, JSON.stringify(m)); await p.context().close()
  }),
  ...[[360, 640], [390, 844], [844, 390], [1366, 688]].map(([largura, altura]) => async () => {      // nome-inteiro: a extensão não se parte; no PC o nome aparece todo
    const p = await lista({ largura, altura, dedo: largura < 900, rota: '/destaq-cut?novo=1' }); await p.getByRole('button', { name: 'Escolher vídeos' }).click(); const l = p.getByRole('list', { name: 'Ordem dos vídeos' }); await l.waitFor()
    const v = await l.locator('.truncate:first-child').evaluateAll((x) => x.filter((e) => e.title).map((e) => ({ dito: e.innerText, altura: e.offsetHeight, cabe: e.scrollWidth <= e.clientWidth + 1 }))); await t.foto(p, `nome-inteiro-${largura}`)
    t.conferir(`nome-inteiro ${largura}: numa linha, sem extensão partida`, v.length === 3 && v.every((x) => x.altura <= 22 && x.cabe && (largura < 700 ? !/\.m/i.test(x.dito) : /\.mp4$/i.test(x.dito))), JSON.stringify(v)); await p.context().close()
  }),
]
// SO='apagados:,disco cheio': só os blocos com um desses textos dentro
const so = process.env.SO?.split(',')
await emParalelo(blocos.filter((f) => !so || so.some((x) => f.toString().includes(x))).map((f) => () => f().catch((e) => t.conferir('bloco até o fim', false, String(e.message).slice(0, 900)))), 4)
await t.fim()

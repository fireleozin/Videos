// Projetos e estados do Destaq Cut: lista (apagar, busca, vazia), projeto novo (ordem, envio, sem criar dois), avisos do
// editor, proteções, gerar e atalhos. Uso: node testes/destaq/lista.mjs
import { emParalelo, fecharJanelas, iniciar, vazando } from './comum.mjs'
const t = await iniciar('lista')
const tirarFoto = t.foto
t.foto = async (p, n) => { if (process.env.PASTA) { await p.waitForTimeout(300); await tirarFoto(p, n) } }      // espera a animação
const TELAS = [[1366, 688], [1920, 1000], [1093, 534], [390, 844]]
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
    await p.getByRole('button', { name: 'Estão no celular' }).click(); await t.foto(p, 'novo-celular')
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
  async () => {      // gerar: painel, mudar enquanto gera, pronto, de novo, erro; proteções; atalhos
    const p = await t.editor({ tema: 'faixa' })
    await p.evaluate(() => window.dispatchEvent(new Event('destaq:gerar'))); await painel(p).waitFor(); t.conferir('o chat abre o painel de gerar', true)
    await t.foto(p, 'gerar'); await painel(p).getByRole('button', { name: 'Gerar agora' }).click()
    await painel(p).getByText('Pode continuar mexendo').waitFor(); await p.keyboard.press('Escape'); t.conferir('Esc fecha o painel', !(await painel(p).count()))
    await p.locator('.dc-quadro').click(); await p.keyboard.press('ArrowRight'); await p.keyboard.press('Shift+ArrowRight'); await p.keyboard.press('s'); await p.waitForTimeout(600)
    await gerar(p).click(); await painel(p).getByText('Você mudou coisas depois de mandar gerar').waitFor(); t.conferir('avisa que mudou depois', /Gerando \d+%/.test(await gerar(p).textContent()), await gerar(p).textContent()); await t.foto(p, 'gerando')
    await p.locator('[data-gerar="antigo"]').waitFor({ timeout: 25000 }); t.conferir('pronto e antigo: gerar de novo', await painel(p).getByText('de antes das últimas mudanças').isVisible()); await t.foto(p, 'antigo')
    await painel(p).getByRole('button', { name: 'Gerar de novo' }).click(); await p.locator('[data-gerar="pronto"]').waitFor({ timeout: 25000 }); await t.foto(p, 'pronto')
    await painel(p).getByRole('button', { name: 'Publicar' }).click(); await p.waitForURL(/publicar\?lote=exemplo/); t.conferir('leva a Publicar', true); await p.context().close()
  },
  async () => {
    const p = await t.editor({ largura: 1366, altura: 688, tema: 'painel' }); await api(p, { falharGerar: true })
    await p.locator('[data-protecoes] button').first().click(); await p.getByText('Para mudar: Configurações, Canal, Privacidade.').waitFor(); await t.foto(p, 'protecoes')
    t.conferir('proteções dizem o que está ligado', await p.getByText('Placa borrada').isVisible() && !(await p.getByText('Dados pessoais escondidos').count())); await p.keyboard.press('Escape')
    await gerar(p).click(); await painel(p).getByRole('button', { name: 'Gerar à noite' }).click(); await painel(p).getByText('Na fila para gerar').waitFor(); await t.foto(p, 'noite')
    await painel(p).getByRole('button', { name: 'Gerar agora' }).click(); await p.locator('[data-gerar="erro"]').waitFor({ timeout: 15000 }); await t.foto(p, 'gerar-erro'); t.conferir('erro ao gerar explica', await painel(p).getByText('O disco encheu no meio').isVisible()); await p.keyboard.press('Escape')
    await p.locator('.dc-quadro').click(); await p.keyboard.press('?'); await p.getByRole('dialog').getByText('Atalhos do teclado').waitFor(); await t.foto(p, 'atalhos'); await p.keyboard.press('Escape'); t.conferir('? abre e Esc fecha os atalhos', !(await p.getByRole('dialog').count())); await p.context().close()
  },
]
await emParalelo(blocos.map((f) => () => f().catch((e) => t.conferir('bloco até o fim', false, String(e.message).slice(0, 300)))), 4)
await t.fim()

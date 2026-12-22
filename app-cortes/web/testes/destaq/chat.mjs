// Chat e "O que eu pedi": cada tipo de resposta, clique duplo, desfazer em cadeia, rascunho, microfone, IA, app fechado.
// Uso: node testes/destaq/chat.mjs   (PASTA=/caminho guarda as fotos)
import { emParalelo, iniciar, vazando } from './comum.mjs'
const t = await iniciar('chat')
const LIMPO = '/destaq-cut/exemplo?cenario=destaq-limpo'
const campo = (p) => p.getByRole('textbox', { name: 'Diga o que quer' })
const conversa = (p) => p.getByRole('log', { name: 'Conversa' })
const botao = (p, nome, exact = true) => conversa(p).getByRole('button', { name: nome, exact })
const pedir = async (p, frase) => { await campo(p).fill(frase); await campo(p).press('Enter'); await p.waitForTimeout(420) }
const ver = async (oque, loc) => { try { await loc.first().waitFor({ timeout: 4000 }); t.conferir(oque, true) } catch { t.conferir(oque, false) } }
const n = (p) => p.evaluate(() => Number(document.querySelector('#dc-aba-pedidos .num')?.textContent) || 0)
const falso = () => {        // microfone de mentira: um apito
  navigator.mediaDevices.getUserMedia = async () => { const a = new AudioContext(), o = a.createOscillator(), d = a.createMediaStreamDestination(); o.connect(d); o.start(); return d.stream }
}
const ditou = (texto) => { window.__destaq.ditado = { texto, aviso: null } }
/** a próxima resposta do app é esta */
const responde = async (p, r, frase = 'um pedido qualquer') => { await p.evaluate((x) => { window.__destaq.resposta = x }, r); await pedir(p, frase) }
const cartoes = (p) => p.evaluate(() => document.querySelectorAll('[role=log] [id^="dc-msg-"]').length)
const pequenos = (p) => p.evaluate(() => [...document.querySelectorAll('.dc-chat button')].filter((b) => { const r = b.getBoundingClientRect(); return r.height && (r.height < 43.5 || r.width < 43.5) && !b.closest('[data-campo-chat]') }).map((b) => (b.getAttribute('aria-label') || b.textContent).slice(0, 30)))
const LINHAS = { tipo: 'confirmar', resumo: 'Entendi assim:', linhas: ['Texto "META BATIDA" em 1:23', 'Zoom em 1:23', 'Risada quando você fala do posto', 'Corto de 2:10 a 2:18', 'Legenda maior no vídeo todo', 'Música do começo ao fim'], avisos: ['Não achei a fala "bora lá" no vídeo.', 'A música abaixa sozinha quando você fala.'], pergunta: 'Quer que eu faça tudo isso?', ops: [{ op: 'regra.definir', chave: 'legenda.tamanho', valor: 120 }] }

await emParalelo([
async () => {        // vazio, exemplos, tipos simples
  const p = await t.editor({ rota: LIMPO })
  await ver('vazio: convite', conversa(p).getByRole('heading', { name: 'Diga o que quer' }))
  const ex = conversa(p).locator('button:has-text("quando eu falar")').first()
  await ver('vazio: exemplo tirado da fala', ex)
  await t.foto(p, 'vazio-1366')
  await ex.click(); await p.waitForTimeout(150)
  t.conferir('exemplo vai para o campo', (await campo(p).inputValue()).startsWith('quando eu falar'), await campo(p).inputValue())
  await campo(p).press('Control+z')
  t.conferir('Ctrl+Z no campo é do texto', (await campo(p).inputValue()) === '')
  await pedir(p, 'escreve DIA 12 aqui'); await ver('aplicado', conversa(p).getByText('Coloquei "DIA 12"')); await ver('aplicado: Desfazer', botao(p, 'Desfazer'))
  const antes = await n(p)
  await botao(p, 'Desfazer').click(); await ver('vira Desfeito com Refazer', botao(p, 'Refazer')); await botao(p, 'Refazer').click(); await ver('Refazer volta', botao(p, 'Desfazer'))
  t.conferir('contagem dos pedidos volta', antes === await n(p), await n(p))
  await botao(p, 'Ver').click(); await p.waitForTimeout(200)
  await pedir(p, 'tira o borrão da placa'); await ver('protegido', conversa(p).getByText('A placa fica borrada')); await botao(p, 'Não é placa').click(); await ver('protegido: ensina a apontar', conversa(p).getByText('Vá até o momento em que o borrão aparece'))
  await pedir(p, 'o que você faz'); await ver('info', conversa(p).getByText('Eu ponho texto, zoom'))
  await pedir(p, 'tira o fundo'); await ver('não dá', conversa(p).getByText('Isso ainda não dá'))
  await pedir(p, 'quando eu falar mercedes bota um zoom'); await ver('não achei', conversa(p).getByText('Não achei "mercedes"'))
  await pedir(p, 'desfaz'); await conversa(p).getByRole('button', { name: 'Desfazer' }).last().click(); await ver('controle: desfazer', conversa(p).getByText('Desfeito.', { exact: true }))
  await p.evaluate(() => { window.__g = 0; window.addEventListener('destaq:gerar', () => window.__g++) })
  await pedir(p, 'gera o vídeo'); await botao(p, 'Gerar vídeo').click(); t.conferir('controle: gerar avisa a barra', await p.evaluate(() => window.__g === 1))
  await t.foto(p, 'tipos-1366')
  await p.context().close()
},
async () => {        // escolher, confirmar, completar, baixar, vários, regra
  const p = await t.editor({ rota: LIMPO, largura: 1920, altura: 1000, tema: 'grafite' })
  await pedir(p, 'quando eu falar bora coloca BORA'); await ver('escolher', conversa(p).getByText('Você fala "bora"'))
  await ver('escolher: achado em destaque', conversa(p).locator('strong', { hasText: 'bora' }))
  await conversa(p).getByRole('button', { name: /^Ver no vídeo/ }).first().click(); await ver('fala toca no vídeo', conversa(p).getByRole('button', { name: 'Parar' })); await p.waitForTimeout(300)
  await t.foto(p, 'escolher-1920'); await p.getByRole('button', { name: 'Escolher no chat' }).click(); t.conferir('Pedidos leva ao cartão no chat', await p.evaluate(() => document.activeElement.id.startsWith('dc-msg-')))
  const antes = await n(p)
  await botao(p, 'Em todas').dblclick(); await ver('em todas', conversa(p).getByText(/Coloquei em \d+ lugares/)); await p.waitForTimeout(500)
  t.conferir('clique duplo aplica uma vez', await conversa(p).getByText(/Coloquei em \d+ lugares/).count() === 1 && await n(p) === antes, `${antes} -> ${await n(p)}`)
  await pedir(p, 'corta de 0:10 a 0:40'); await ver('confirmar', botao(p, 'Aplicar')); await ver('pendente à vista em Pedidos', p.getByText('1 pedido espera você'))
  await t.foto(p, 'confirmar-1920')
  await botao(p, 'Aplicar').dblclick(); await ver('confirmado', conversa(p).getByText('Cortei de 0:10 a 0:40')); await p.waitForTimeout(400)
  t.conferir('clique duplo não corta duas vezes', await conversa(p).getByText('Cortei de 0:10 a 0:40').count() === 1)
  await pedir(p, 'corta isso'); await botao(p, 'Não era isso').click(); await ver('não era isso', conversa(p).getByText('não mexi em nada'))
  await pedir(p, 'quando eu falar'); await ver('completar', conversa(p).getByText('Quando você falar o quê?')); await pedir(p, 'café coloca CAFÉ')
  await ver('a frase seguinte completa', conversa(p).getByText('Você fala "cafe" 4 vezes')); t.conferir('a resposta aparece como minha', await conversa(p).getByText('café coloca CAFÉ', { exact: true }).count() === 1)
  await pedir(p, 'bota um som de moeda'); await botao(p, 'Baixar e pôr').click(); await ver('baixar', conversa(p).getByText('Baixando. Entra no vídeo')); await ver('baixando à vista', p.getByText('Baixando', { exact: true }))
  await p.waitForTimeout(4200); t.conferir('baixou: o aviso some sozinho', !(await p.getByText('Baixando', { exact: true }).count()))
  await pedir(p, 'bota uma risada e treme'); await ver('vários: treme feito', conversa(p).getByText('Coloquei Tremor')); await ver('vários: risada pergunta', conversa(p).getByText('Qual destas?'))
  await conversa(p).getByRole('button', { name: 'Ouvir Risada', exact: true }).click(); await p.waitForTimeout(200)
  await t.foto(p, 'varios-1920')
  await conversa(p).getByRole('button', { name: 'Escolher: Risada de plateia' }).click(); await ver('vários: parte respondida', conversa(p).getByText('Pronto: Risada de plateia'))
  await ver('vários: a parte fica marcada', conversa(p).getByText('Risada de plateia', { exact: true }))
  await pedir(p, 'os valores sempre em verde com R$'); await ver('regra pergunta dos cortes', conversa(p).getByText('Quer que valha também nos cortes automáticos?'))
  await botao(p, 'Sim').click(); await ver('regra: guarda a resposta', conversa(p).getByText('Vale também nos cortes automáticos.', { exact: true })); await p.waitForTimeout(400)
  await ver('regra na lista', p.getByRole('region', { name: 'Vale para o vídeo todo' }).getByText('Dinheiro verde, com R$'))
  await t.foto(p, 'regra-1920')
  await p.context().close()
},
async () => {        // IA paga
  const p = await t.editor({ rota: LIMPO, largura: 1093, altura: 534, tema: 'painel' })
  await p.locator('#dc-aba-chat').click()
  await pedir(p, 'xablau do nada'); await ver('não sei', conversa(p).getByText('Não entendi sozinho'))
  await botao(p, 'Pedir à IA').click(); await ver('IA: preço antes', conversa(p).getByText('Custa menos de 1 centavo.')); await botao(p, 'Ver o que vai').click(); await ver('IA: mostra o que vai', conversa(p).getByText('Nenhuma imagem'))
  await t.foto(p, 'ia-1093')
  await botao(p, 'Pedir').click(); await ver('IA: lendo', conversa(p).getByText('A IA está lendo o seu pedido.')); await botao(p, 'Cancelar').click(); await ver('IA: cancela', conversa(p).getByText('Cancelado. Nada mudou no vídeo.'))
  await pedir(p, 'outra coisa xablau'); await conversa(p).getByRole('button', { name: 'Pedir à IA' }).last().click(); await botao(p, 'Pedir').click()
  await conversa(p).getByText('Entendi assim: um zoom').waitFor({ timeout: 8000 }).catch(() => {}); await ver('IA: volta como confirmar', botao(p, 'Aplicar')); await botao(p, 'Aplicar').click(); await p.waitForTimeout(500)
  t.conferir('IA: aplicou', await conversa(p).getByRole('button', { name: 'Desfazer', exact: true }).count() >= 1); t.conferir('1093: nada vaza', !(await vazando(p)).length, (await vazando(p)).join(' · '))
  await t.foto(p, 'ia-fim-1093')
  await p.context().close()
  const q = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-sem-ia' })
  await pedir(q, 'xablau do nada'); await ver('sem IA: exemplos', conversa(q).getByText('Tente assim:')); t.conferir('sem IA: nunca oferece', !(await q.getByRole('button', { name: /IA/ }).count()))
  await q.context().close()
},
async () => {        // rascunho, limite, app fechado, microfone, isto
  const p = await t.editor()
  await campo(p).fill('um pedido que ainda não mandei')
  await p.evaluate(() => { window.__fica = 1 }); await p.getByRole('button', { name: 'Projetos' }).click(); await p.waitForTimeout(400); await p.goBack(); await p.waitForSelector('.dc-grade')
  t.conferir('rascunho sobrevive a sair e voltar', await campo(p).inputValue() === 'um pedido que ainda não mandei')
  await campo(p).fill('linha 1'); await campo(p).press('Shift+Enter'); await campo(p).pressSequentially('linha 2'); t.conferir('Shift+Enter quebra', (await campo(p).inputValue()).includes('\n'))
  await campo(p).fill('a'.repeat(1520)); await ver('passou de 1.500: avisa', p.getByText('Passou 20 letras')); t.conferir('e não deixa mandar', await p.getByRole('button', { name: 'Mandar', exact: true }).isDisabled())
  await campo(p).fill('')
  await p.evaluate(falso); await p.evaluate(ditou, 'escreve META BATIDA aqui')
  await p.getByRole('button', { name: 'Falar', exact: true }).click(); await ver('microfone: ouvindo', p.getByRole('button', { name: 'Pronto, parar de gravar' })); await p.waitForTimeout(1300); await t.foto(p, 'microfone-1366')
  await p.getByRole('button', { name: 'Pronto, parar de gravar' }).click(); await p.waitForFunction(() => document.querySelector('textarea').value.includes('META BATIDA'), null, { timeout: 5000 }).catch(() => {})
  t.conferir('o que ouviu cai no campo', (await campo(p).inputValue()) === 'escreve META BATIDA aqui', await campo(p).inputValue()); await ver('ponto guardado, com x', p.getByRole('button', { name: 'Usar o ponto em que o vídeo está agora' }))
  await p.getByRole('switch', { name: 'Mandar assim que eu falar' }).click(); await campo(p).fill(''); await p.waitForTimeout(150); t.conferir('a chave do microfone só aparece depois de falar', !(await p.getByRole('switch', { name: 'Mandar assim que eu falar' }).count())); await p.getByRole('button', { name: 'Falar', exact: true }).click(); await p.waitForTimeout(1300); await p.getByRole('button', { name: 'Pronto, parar de gravar' }).click()
  await ver('manda assim que eu falar', conversa(p).getByText('Coloquei "META BATIDA"'))
  await p.evaluate(() => { window.__destaq.offline = true }); await campo(p).fill('dá um zoom aqui'); await campo(p).press('Enter')
  await ver('app fechado: guardado', conversa(p).getByText('Guardado. Entra quando o app abrir.')); await t.foto(p, 'offline-1366')
  await p.evaluate(() => { window.__destaq.offline = false }); await conversa(p).getByText('Coloquei Zoom').waitFor({ timeout: 9000 }).catch(() => {}); await ver('app voltou: entra sozinho', conversa(p).getByText('Coloquei Zoom'))
  await conversa(p).evaluate((e) => { e.scrollTop = 0 }); await p.waitForTimeout(150); await p.getByRole('button', { name: 'Sugerir pra mim' }).click(); await ver('subiu: Novas respostas', p.getByRole('button', { name: 'Novas respostas' })); await t.foto(p, 'novas-1366')
  await p.getByRole('button', { name: 'Novas respostas' }).click(); await ver('sugestões: Ver a lista', botao(p, 'Ver a lista'))
  await p.context().close()
},
async () => {        // O que eu pedi
  const p = await t.editor({ altura: 768 })
  const lista = p.getByRole('list', { name: /O que eu pedi/ })
  t.conferir('mais novo em cima', /Cortei/.test(await lista.locator('li').first().textContent()))
  await t.foto(p, 'pedidos-1366')
  const risada = lista.locator('li', { hasText: 'Risada' })
  const hora = () => risada.getByRole('button', { name: /^Ir para/ }).textContent()
  const h = await hora(); await risada.getByRole('button', { name: 'Meio segundo depois' }).click(); await risada.last().getByRole('button', { name: 'Meio segundo depois' }).click(); await p.waitForTimeout(700)
  t.conferir('meio segundo depois', await risada.last().getByRole('button', { name: /^Ir para/ }).textContent() !== h, h)
  await risada.last().getByRole('switch').click(); await p.waitForTimeout(400); t.conferir('desliga', await risada.last().getByRole('switch').getAttribute('aria-checked') === 'false')
  t.conferir('mexer várias vezes não enche a lista', await risada.count() <= 2, await risada.count())
  for (let k = 0; k < 12; k++) { const u = p.getByRole('button', { name: 'Desfazer (Ctrl+Z)' }); if (await u.isDisabled()) break; await u.click(); await p.waitForTimeout(260) }
  t.conferir('desfazer em cadeia chega ao começo', await n(p) === 0, await n(p)); await ver('desfeitos com Refazer', lista.getByRole('button', { name: /^Refazer/ }).first()); await t.foto(p, 'desfeitos-1366')
  await p.context().close()
  const q = await t.editor({ rota: LIMPO }); await ver('pedidos vazio', q.getByText('Nada pedido ainda')); await q.getByRole('button', { name: 'Sugerir pra mim' }).click(); await ver('sugestões na lista', q.getByRole('list', { name: /O que eu pedi/ }).getByText(/sugestão/)); await q.waitForTimeout(400); await t.foto(q, 'sugestoes-1366'); await q.context().close()
},
async () => {        // a fala ainda não terminou; item escolhido é "isto"
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-preparando' })
  await pedir(p, 'quando eu falar mercedes bota um zoom'); await ver('esperando a fala', conversa(p).getByText('Anotei. Ainda estou ouvindo')); await ver('esperando à vista em Pedidos', p.getByRole('heading', { name: '1 espera a fala' }))
  await t.foto(p, 'esperando-1366'); await botao(p, 'Desistir').click(); await ver('esperando: dá para desistir', conversa(p).getByText('Deixei de lado')); await p.context().close()
  const q = await t.editor()
  await q.getByRole('region', { name: 'Linha do tempo' }).getByRole('button', { name: /^Texto.*R\$ 300/ }).first().click(); await ver('isto = item escolhido', q.locator('[data-campo-chat]').getByText('Texto "R$ 300 NO BOLSO"'))
  await t.foto(q, 'isto-1366'); await q.locator('[data-campo-chat]').getByRole('button', { name: 'Soltar o que está escolhido' }).click(); t.conferir('x solta o item', !(await q.locator('[data-campo-chat]').getByText('Escolhido:').count())); await q.context().close()
},
async () => {        // celular
  const p = await t.editor({ rota: LIMPO, largura: 390, altura: 844, dedo: true })
  await t.foto(p, 'vazio-390')
  await pedir(p, 'quando eu falar bora coloca BORA'); await t.foto(p, 'escolher-390')
  const v = await vazando(p); t.conferir('390: nada vaza', !v.length, v.join(' · '))
  const baixos = await p.evaluate(() => [...document.querySelectorAll('.dc-chat button')].filter((b) => { const r = b.getBoundingClientRect(); return r.height && r.height < 43.5 }).map((b) => `${b.getAttribute('aria-label') || b.textContent} ${Math.round(b.getBoundingClientRect().height)}`))
  t.conferir('390: alvo de 44 px', !baixos.length, baixos.slice(0, 5).join(' · '))
  await p.getByRole('button', { name: /^Escolher:/ }).first().click(); await p.waitForTimeout(500); await p.locator('#dc-aba-pedidos').click(); await p.waitForTimeout(200); await t.foto(p, 'pedidos-390')
  const b2 = await p.evaluate(() => [...document.querySelectorAll('.dc-chat button')].filter((b) => { const r = b.getBoundingClientRect(); return r.height && r.height < 43.5 }).length); t.conferir('390: pedidos com alvo de 44 px', b2 === 0, b2)
  await p.context().close()
},
...[[360, 640, 160], [390, 664, 160], [390, 844, 240]].map(([largura, altura, minimo]) => async () => {        // a conversa cabe na tela baixa
  const p = await t.editor({ largura, altura, dedo: true })
  await pedir(p, 'quando eu falar bora coloca BORA'); await ver(`${largura}x${altura}: pergunta à vista`, conversa(p).getByText('Você fala "bora"'))
  const m = await p.evaluate(() => { const l = document.querySelector('[role=log]').getBoundingClientRect(), q = [...document.querySelectorAll('[role=log] p')].pop().getBoundingClientRect(); return { alt: Math.round(l.height), dentro: q.top >= l.top - 1 && q.bottom <= l.bottom + 1 } })
  t.conferir(`${largura}x${altura}: conversa com pelo menos ${minimo} px`, m.alt >= minimo, m.alt); t.conferir(`${largura}x${altura}: a pergunta não fica escondida`, m.dentro)
  await t.foto(p, `conversa-${largura}x${altura}`)
  await p.evaluate(falso); await p.evaluate(ditou, 'escreve META BATIDA aqui'); await p.getByRole('button', { name: 'Falar', exact: true }).tap(); await ver(`${largura}x${altura}: microfone grava`, p.getByRole('button', { name: 'Pronto, parar de gravar' })); await p.waitForTimeout(1200)
  await p.getByRole('button', { name: 'Pronto, parar de gravar' }).tap(); await p.waitForFunction(() => document.querySelector('textarea').value.includes('META'), null, { timeout: 5000 }).catch(() => {})
  t.conferir(`${largura}x${altura}: o campo volta com a frase`, await campo(p).isVisible() && (await campo(p).inputValue()) === 'escreve META BATIDA aqui'); t.conferir(`${largura}x${altura}: nada vaza`, !(await vazando(p)).length, (await vazando(p)).join(' · '))
  await p.context().close()
}),
async () => {        // a fala terminou: quem esperava uma palavra tem resposta
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-preparando' })
  await pedir(p, 'quando eu falar bora coloca BORA'); await pedir(p, 'quando eu falar jabuticaba escreve OI'); await ver('os dois esperam', p.getByRole('heading', { name: '2 esperam a fala' }))
  await conversa(p).getByText('Ouvi tudo e não achei "jabuticaba".').waitFor({ timeout: 45000 }).catch(() => {})
  await ver('não achou: avisa', conversa(p).getByText('Ouvi tudo e não achei "jabuticaba".')); await ver('achou várias: pergunta', conversa(p).getByText(/Você fala "bora" \d+ vezes/)); await ver('Pedidos: agora é a pessoa que responde', p.getByRole('heading', { name: '2 pedidos esperam você' }))
  await t.foto(p, 'nao-achei-1366')
  await botao(p, 'Pôr no ponto atual').click(); await ver('põe no ponto atual', conversa(p).getByText('Coloquei "OI" em 0:00')); await ver('uma só espera', p.getByRole('heading', { name: '1 pedido espera você' }))
  await p.context().close()
},
async () => {        // a resposta se perdeu e a tela manda o mesmo pedido de novo: o app não faz duas vezes
  const p = await t.editor({ rota: LIMPO })
  const r = await p.evaluate(async () => {
    const { apiDestaq: a } = await import('/src/api/destaq.ts'), id = 'exemplo'
    const chat = (uid, frase) => a.chat(id, { uid, frase, agulha: null, selecionado: null }), n = (x) => x.projeto.pedidos.filter((y) => y.estado === 'aplicado').length
    await chat('c1', 'escreve UM aqui'); await chat('c2', 'escreve DOIS aqui'); const c = await chat('c2', 'escreve DOIS aqui')
    await a.desfazer(id, null, 'd1'); const d = await a.desfazer(id, null, 'd1'); await a.refazer(id, null, 'r1'); const f = await a.refazer(id, null, 'r1')
    const s1 = await a.sugerir(id, 's1'), s2 = await a.sugerir(id, 's1')
    const q = await chat('c3', 'corta de 0:10 a 0:40'); await a.responder(id, q.pendencia, 'aplicar', '', 'a1'); const x = await a.responder(id, q.pendencia, 'aplicar', '', 'a1')
    return { chat: n(c), desfazer: n(d), refazer: n(f), sugerir: s1.projeto.itens.length === s2.projeto.itens.length && !!s2.pedido, responder: x.resposta.tipo }
  })
  t.conferir('pedido repetido não conta duas vezes', r.chat === 2 && r.desfazer === 1 && r.refazer === 2 && r.sugerir && r.responder === 'aplicado', JSON.stringify(r)); await p.context().close()
},
async () => {        // a mesma pergunta muda enquanto espera: mesmo cartão
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-preparando' })
  await pedir(p, 'quando eu falar trovoada escreve OI'); await ver('esperando', conversa(p).getByText('Anotei. Ainda estou ouvindo'))
  const antes = await cartoes(p)
  await p.evaluate(() => { window.__destaq.resposta = { tipo: 'aplicado', resumo: 'Coloquei "OI" em 0:12.', ops: [{ op: 'texto.inserir', video: 'V1', inicio: 12, texto: 'OI' }] } })
  await conversa(p).getByText('Achei e já coloquei.').waitFor({ timeout: 45000 }).catch(() => {})
  await ver('a fala chegou: o cartão vira aplicado', conversa(p).getByText('Achei e já coloquei.')); t.conferir('sem cartão a mais', await cartoes(p) === antes, `${antes} -> ${await cartoes(p)}`)
  await botao(p, 'Desfazer').click(); await ver('aplicado pelo mesmo número: Desfazer funciona', botao(p, 'Refazer')); await p.context().close()
  const q = await t.editor({ rota: LIMPO })
  await pedir(q, 'quando eu falar'); await ver('pergunta', conversa(q).getByText('Quando você falar o quê?')); const n0 = await cartoes(q), id = await q.evaluate(() => [...document.querySelectorAll('[id^="dc-msg-"]')].pop().id)
  await pedir(q, 'café coloca CAFÉ'); await ver('a pergunta nova', conversa(q).getByText('Você fala "cafe" 4 vezes'))
  t.conferir('a pergunta nova fica no mesmo cartão', await cartoes(q) === n0 && await q.evaluate((x) => { const l = [...document.querySelectorAll('[id^="dc-msg-"]')].pop(); return l.id === x && l.textContent.includes('cafe') }, id))
  await conversa(q).getByRole('button', { name: /^Escolher:/ }).first().click(); await ver('e ainda aceita resposta', conversa(q).getByText(/^Pronto, em/)); await q.context().close()
},
async () => {        // vários pedidos numa frase, opção com cor
  const p = await t.editor({ rota: LIMPO, largura: 1093, altura: 534 })
  await p.locator('#dc-aba-chat').click()
  await responde(p, { tipo: 'varios', resumo: '', partes: [
    { tipo: 'aplicado', resumo: 'Coloquei Zoom em 0:00.', ops: [{ op: 'efeito.inserir', tipo: 'zoom', video: 'V1', inicio: 1 }] },
    { tipo: 'escolher', resumo: '', pergunta: 'Qual cor?', opcoes: [['Amarelo', '#FFD84D'], ['Verde', '#3EE58A'], ['Azul', '#5EADF7']].map(([rotulo, cor], k) => ({ id: `o${k + 1}`, rotulo, cor, ops: [{ op: 'regra.definir', chave: 'legenda.cor', valor: cor }] })) },
    { tipo: 'completar', resumo: '', pergunta: 'Escrever o quê?' }] })
  await ver('vários: parte feita com Desfazer', botao(p, 'Desfazer')); t.conferir('opção com a cor à vista', await conversa(p).locator('[data-cor="#3EE58A"]').count() === 1 && await conversa(p).locator('[data-cor]').count() === 3)
  await conversa(p).getByText('Qual cor?').scrollIntoViewIfNeeded(); await t.foto(p, 'cores-1093')
  await botao(p, 'Escolher: Verde').click(); await ver('vários: a parte da cor respondida', conversa(p).getByText('Pronto: Verde')); await ver('vários: a outra parte ainda pergunta', p.locator('[data-campo-chat]').getByText('Escrever o quê?'))
  t.conferir('1093: nada vaza', !(await vazando(p)).length, (await vazando(p)).join(' · ')); await p.context().close()
},
async () => {        // botões que o app manda: cada um faz o seu, o desconhecido não aparece
  const p = await t.editor({ rota: LIMPO }), info = (...botoes) => ({ tipo: 'nao_da', resumo: 'Isso ainda não dá. Dá para fazer assim:', botoes })
  const b = (id, rotulo) => ({ id, rotulo }), ouvidos = await p.evaluate(() => { window.__e = []; for (const x of ['destaq:adicionar-video', 'destaq:apontar-placa']) window.addEventListener(x, () => window.__e.push(x)); return 1 })
  t.conferir('ouvindo os eventos', ouvidos === 1)
  await responde(p, info(b('xpto', 'Botão novo'), b('duplicar', 'Duplicar o projeto'), b('aqui', 'Pôr aqui'), b('limpar_pedidos', 'Apagar os pedidos'), b('musica', 'Escolher música'), b('pausas', 'Ver as pausas'), b('exemplo', 'dá um zoom aqui'), b('exemplo', 'bota uma risada aqui')))
  for (const x of ['Botão novo', 'Duplicar o projeto', 'Pôr aqui', 'Apagar os pedidos']) t.conferir(`"${x}" sem ação não aparece`, !(await botao(p, x).count()))
  await t.foto(p, 'botoes-1366')
  await conversa(p).getByRole('button', { name: '"bota uma risada aqui"' }).click(); await p.waitForTimeout(120); t.conferir('exemplo: a frase é o rótulo', await campo(p).inputValue() === 'bota uma risada aqui'); await campo(p).fill('')
  await botao(p, 'Ver as pausas').click(); await ver('pausas: abre a Fala', p.locator('#dc-painel-fala'))
  await botao(p, 'Escolher música').click(); await ver('música: abre a lista certa', p.getByRole('dialog', { name: 'Colocar no vídeo' }).getByRole('heading', { name: 'Música' })); await t.foto(p, 'colocar-musica-1366'); await p.keyboard.press('Escape'); await p.keyboard.press('Escape')
  await responde(p, info(b('texto', 'Pôr um texto'), b('zoom', 'Pôr um zoom'), b('voz_alta', 'Aumentar a voz'), b('palavra', 'Tocar na palavra'), b('riscar', 'Riscar na fala'), b('adicionar_video', 'Pôr outro vídeo'), b('nao_e_dado', 'Não é dado pessoal'), b('enviar', 'Usar o meu arquivo')))
  const itens = () => p.evaluate(() => document.querySelectorAll('[aria-label="Linha do tempo"] [data-chave^="item:"]').length)
  const i0 = await itens(); await botao(p, 'Pôr um zoom').click(); await p.waitForTimeout(400); await botao(p, 'Pôr um texto').click(); await p.waitForTimeout(400); t.conferir('texto e zoom entram onde o vídeo está', await itens() >= i0 + 2, `${i0} -> ${await itens()}`)
  await botao(p, 'Riscar na fala').click(); await ver('riscar: abre a Fala', p.locator('#dc-painel-fala')); await botao(p, 'Pôr outro vídeo').click(); t.conferir('adicionar vídeo avisa a tela', await p.evaluate(() => window.__e.includes('destaq:adicionar-video'))); await p.waitForTimeout(250); await p.keyboard.press('Escape'); await p.waitForTimeout(250)
  await botao(p, 'Aumentar a voz').click(); await ver('voz alta', conversa(p).getByText('Aumentei o som da fala.')); await ver('voz alta: com Desfazer', botao(p, 'Desfazer'))
  await responde(p, { tipo: 'info', resumo: 'Os pedidos ou o projeto?', botoes: [b('limpar_pedidos', 'Os pedidos'), b('apagar_projeto', 'O projeto')] })
  await botao(p, 'Os pedidos').click(); await p.getByRole('button', { name: 'Desfazer tudo' }).click(); await p.waitForTimeout(1500); t.conferir('limpar os pedidos desfaz todos', await n(p) === 0, await n(p))
  await responde(p, { tipo: 'protegido', resumo: 'A placa fica borrada.', botoes: [b('nao_e_placa', 'Não é placa')] }); await botao(p, 'Não é placa').click(); t.conferir('não é placa: aponta no vídeo', await p.evaluate(() => window.__e.includes('destaq:apontar-placa')))
  await botao(p, 'O projeto').click(); await p.getByRole('button', { name: 'Apagar projeto' }).click(); await p.waitForURL(/\/destaq-cut$/); await ver('apagou: volta à lista com Desfazer', p.getByText('foi para a lixeira')); await t.foto(p, 'apagado-1366')
  await p.getByRole('button', { name: 'Desfazer', exact: true }).click(); await p.context().close()
},
async () => {        // o que a IA entendeu aparece inteiro antes de Aplicar; custo vencido mostra o custo de novo; microfone com recado
  const p = await t.editor({ rota: LIMPO })
  await pedir(p, 'xablau do nada'); await botao(p, 'Pedir à IA').click(); await ver('custo antes', conversa(p).getByText('Custa menos de 1 centavo.'))
  await p.waitForTimeout(600)      // no desenvolvimento o React monta duas vezes: o 2º cálculo do custo tem de chegar antes de o relógio andar
  await p.evaluate(() => { const d = Date.now; window.__antes = d; Date.now = () => d() + 700000 }); await botao(p, 'Pedir').click()
  await ver('custo vencido: mostra de novo, sem pedir', conversa(p).getByText('Confira o custo de agora antes de pedir.')); t.conferir('custo vencido: a IA não foi chamada', !(await conversa(p).getByText('A IA está lendo').count()) && await botao(p, 'Pedir').count() === 1)
  await p.evaluate(() => { Date.now = window.__antes })
  await responde(p, LINHAS); await ver('IA: as linhas', conversa(p).getByText('Música do começo ao fim'))
  const certo = await conversa(p).evaluate((l, x) => { const b = [...l.querySelectorAll('button')].filter((y) => y.textContent === 'Aplicar').pop().getBoundingClientRect(), c = [...l.querySelectorAll('[id^="dc-msg-"]')].pop(); return [...x.linhas, ...x.avisos, x.pergunta].filter((f) => { const e = [...c.querySelectorAll('li, p')].find((y) => y.textContent === f); return !e || e.getBoundingClientRect().bottom > b.top + 1 || e.scrollHeight > e.clientHeight + 2 }) }, LINHAS)
  t.conferir('IA: todas as linhas, avisos e a pergunta antes de Aplicar', !certo.length, certo.join(' · ')); await t.foto(p, 'linhas-1366')
  await p.evaluate(falso); await p.evaluate(() => { window.__destaq.ditado = { texto: 'dá um zoom', aviso: 'A gravação passou de 1 minuto: ouvi só o começo.' } })
  await p.getByRole('button', { name: 'Falar', exact: true }).click(); await p.waitForTimeout(1300); await p.getByRole('button', { name: 'Pronto, parar de gravar' }).click()
  await ver('microfone: mostra o recado', p.locator('[data-campo-chat]').getByText('ouvi só o começo')); t.conferir('microfone: usa o que o app ouviu', await campo(p).inputValue() === 'dá um zoom'); await t.foto(p, 'recado-1366'); await p.context().close()
},
...[[390, 844], [360, 640]].map(([largura, altura]) => async () => {
  const p = await t.editor({ rota: LIMPO, largura, altura, dedo: true })
  await responde(p, LINHAS); await conversa(p).getByText('Quer que eu faça tudo isso?').scrollIntoViewIfNeeded(); await t.foto(p, `linhas-${largura}`)
  await responde(p, { tipo: 'nao_da', resumo: 'Isso ainda não dá. Dá para fazer assim:', botoes: [{ id: 'musica', rotulo: 'Escolher uma música da biblioteca' }, { id: 'adicionar_video', rotulo: 'Adicionar vídeo' }, { id: 'texto', rotulo: 'Pôr um texto' }, { id: 'exemplo', rotulo: 'dá um zoom aqui' }] }); await t.foto(p, `botoes-${largura}`)
  const v = await vazando(p), b = await pequenos(p); t.conferir(`${largura}: botões novos sem vazar`, !v.length, v.join(' · ')); t.conferir(`${largura}: botões novos com 44 px`, !b.length, b.join(' · '))
  await conversa(p).getByRole('button', { name: 'Escolher uma música da biblioteca' }).tap(); await ver(`${largura}: música abre no celular`, p.getByRole('dialog', { name: 'Colocar no vídeo' }).getByRole('heading', { name: 'Música' })); await t.foto(p, `musica-${largura}`); await p.context().close()
}),
async () => {        // sair do projeto enquanto a IA lê não perde a resposta paga
  const p = await t.editor({ rota: LIMPO }), espera = conversa(p).getByRole('group', { name: 'Pedido à IA' })
  const sairEVoltar = async () => { await p.getByRole('button', { name: 'Projetos' }).click(); await p.waitForTimeout(300); await p.goBack(); await p.waitForSelector('.dc-grade') }
  const pedirIA = async (f) => { await pedir(p, f); await botao(p, 'Pedir à IA').last().click(); await botao(p, 'Pedir').click(); await conversa(p).getByText('A IA está lendo o seu pedido.').waitFor(); await p.waitForTimeout(400) }
  await pedirIA('xablau do nada'); t.conferir('IA lendo: uma espera só', await conversa(p).getByText('A IA está lendo o seu pedido.').count() === 1)
  await sairEVoltar(); await ver('IA: voltou e a espera continua', espera.getByText('xablau do nada'))
  await botao(p, 'Aplicar').waitFor({ timeout: 9000 }).catch(() => {}); t.conferir('IA: a resposta entra na conversa, com a frase', await botao(p, 'Aplicar').count() === 1 && await conversa(p).getByText('xablau do nada', { exact: true }).count() === 1 && !(await espera.count()))
  t.conferir('IA: nada fica guardado no navegador', !(await p.evaluate(() => Object.keys(localStorage).some((k) => k.includes('destaq-ia:')))))
  await botao(p, 'Não era isso').click(); await pedirIA('outro xablau'); await sairEVoltar(); await espera.getByRole('button', { name: 'Cancelar' }).click(); await p.waitForTimeout(3500)
  t.conferir('IA: dá para cancelar depois de voltar', !(await espera.count()) && !(await botao(p, 'Aplicar').count())); await p.context().close()
},
async () => {        // refazer (como no núcleo), o "aqui" no fim, um pedido uma vez só na tela, a foto da pessoa
  const p = await t.editor({ rota: LIMPO })
  const r = await p.evaluate(async () => {
    const { apiDestaq: a } = await import('/src/api/destaq.ts'), id = 'exemplo', chat = (frase, agulha = null) => a.chat(id, { uid: frase, frase, agulha, selecionado: null })
    await chat('escreve UM aqui'); const d = await a.desfazer(id); await chat('escreve DOIS aqui'); const depois = await a.abrir(id), r = await a.refazer(id, 1), u = await a.desfazer(id, 2)
    const fim = depois.projeto.trechos.at(-1), no = { video: fim.video, s: fim.fim }, dur = (x) => { const i = x.projeto.itens.at(-1); return +(i.fim - i.inicio).toFixed(1) }
    const texto = dur(await chat('escreve FIM aqui', no)), zoom = dur(await chat('dá um zoom aqui', no)), q = await chat('bota uma risada aqui', no)
    return { pode: d.projeto.refazer, naoPode: depois.projeto.refazer, linha: r.projeto.itens.map((i) => i.texto).sort(), sobra: u.projeto.itens.map((i) => i.texto), texto, zoom, risada: +(q.resposta.opcoes[0].ops[0].fim - q.resposta.opcoes[0].ops[0].inicio).toFixed(1), dentro: q.resposta.opcoes[0].ops[0].fim <= fim.fim + 0.01 }
  })
  t.conferir('refazer: só enquanto há o que refazer', r.pode.join() === '1' && !r.naoPode.length, JSON.stringify(r)); t.conferir('refazer pela linha do pedido ainda vale, e desfazer o outro não leva este', r.linha.join() === 'DOIS,UM' && r.sobra.join() === 'UM')
  t.conferir('"aqui" no fim do vídeo: entra inteiro', r.texto === 2.5 && r.zoom === 1.7 && r.risada === 1.6 && r.dentro); await p.context().close()
  const q = await t.editor({ rota: LIMPO }); await responde(q, LINHAS); await ver('Pedidos: resumo do que está no chat', q.locator('#dc-painel-pedidos').getByText('Entendi 6 coisas.'))
  t.conferir('um Aplicar só na tela', await q.getByRole('button', { name: 'Aplicar', exact: true }).count() === 1); await q.getByRole('button', { name: 'Ver no chat' }).click(); t.conferir('Ver no chat leva ao cartão', await q.evaluate(() => document.activeElement.id.startsWith('dc-msg-')))
  await pedir(q, 'coloca uma foto minha'); await botao(q, 'Escolher do computador').click(); await ver('foto minha: abre o arquivo e já põe', q.getByRole('region', { name: 'Linha do tempo' }).getByRole('button', { name: /logo do canal/ })); t.conferir('sem passar pela lista de memes', !(await q.getByRole('dialog').count())); await q.context().close()
},
async () => {        // perguntas: os meios de responder vêm no cartão, mesmo sem botão do app
  const p = await t.editor({ rota: LIMPO }), zoom = (s) => ({ tipo: 'aplicado', resumo: 'Pronto.', ops: [{ op: 'efeito.inserir', tipo: 'zoom', video: 'V1', inicio: s }] })
  const pergunta = async (texto, frase) => { await responde(p, { tipo: 'completar', resumo: '', pergunta: texto }, frase) }
  const fila = async (r) => p.evaluate((x) => { window.__destaq.resposta = x }, r)
  await pergunta('Até onde? Diga o tempo ou uma fala.', 'tira do começo'); await ver('momento: Aqui', botao(p, 'Aqui, onde o vídeo está parado')); await ver('momento: Desistir', botao(p, 'Desistir'))
  await ver('o campo diz qual pergunta ele responde', p.locator('[data-campo-chat]').getByText('Sua resposta para:'))
  await botao(p, 'Digitar o momento').click(); const s = p.getByRole('textbox', { name: 'Segundos' }), m = p.getByRole('textbox', { name: 'Minutos' })
  await m.fill('9'); await ver('momento: depois do fim avisa', conversa(p).getByText('O vídeo tem só 3:04.')); await m.fill('0'); await s.fill('50'); await t.foto(p, 'momento-1366')
  await fila(zoom(50)); await s.press('Enter'); await ver('momento digitado responde', conversa(p).getByText('Em 0:50', { exact: true })); await ver('"Pronto." mostra o que entrou e onde', conversa(p).getByRole('list', { name: 'O que entrou' }).getByText('Zoom em 0:50')); await ver('e tem Desfazer', botao(p, 'Desfazer'))
  await pergunta('Cortar de onde até onde?', 'corta um pedaço'); await botao(p, 'Digitar os tempos').click()
  for (const [k, v] of [['Começo: segundos', '20'], ['Fim: segundos', '10']]) await p.getByRole('textbox', { name: k }).fill(v)
  await ver('faixa ao contrário avisa', conversa(p).getByText('O fim precisa vir depois do começo.')); await p.getByRole('textbox', { name: 'Fim: segundos' }).fill('32'); await botao(p, 'De 0:20 até 0:32').click(); await ver('faixa vai como frase', conversa(p).getByText('de 0:20 até 0:32', { exact: true }).last()); await p.waitForTimeout(500)
  await pergunta('Qual cor?', 'muda a cor disso'); t.conferir('cor: sem "Aqui"', !(await botao(p, 'Aqui, onde o vídeo está parado').count())); await fila({ tipo: 'aplicado', resumo: 'Legenda verde.', ops: [{ op: 'regra.definir', chave: 'legenda.cor', valor: '#3EE58A' }] }); await botao(p, 'Verde').click()
  await ver('cor: vai como resposta', conversa(p).getByText('verde', { exact: true })); await ver('regra: diz que vale no vídeo todo', conversa(p).getByText('Vale no vídeo todo')); await t.foto(p, 'cor-1366')
  // duas perguntas abertas: escreve para a que a pessoa tocou
  await responde(p, { tipo: 'varios', resumo: '', partes: [{ tipo: 'completar', resumo: '', pergunta: 'Qual é o título?' }, { tipo: 'completar', resumo: '', pergunta: 'O que eu escrevo?' }] })
  await botao(p, 'Escrever a resposta').last().click(); await ver('responde à pergunta tocada', p.locator('[data-campo-chat]').getByText('O que eu escrevo?'))
  await pedir(p, 'escreve OI aqui'); await ver('e a outra segue esperando', p.locator('[data-campo-chat]').getByText('Qual é o título?'))
  await responde(p, { tipo: 'nao_achei', resumo: 'Não achei "xis" na fala.' }, 'quando eu falar xis bota zoom'); await botao(p, 'Corrigir a frase').click(); await p.waitForTimeout(120); t.conferir('sem como responder: devolve a frase', await campo(p).inputValue() === 'quando eu falar xis bota zoom'); await p.context().close()
},
async () => {        // "Não era isso" devolve a frase, com o ponto em que ela foi dita
  const p = await t.editor({ rota: LIMPO }), corte = { tipo: 'confirmar', resumo: 'Cortar de 0:10 a 0:40 (30 s).', ops: [{ op: 'trecho.cortar', video: 'V1', inicio: 10, fim: 40 }] }
  await responde(p, corte, 'corta essa parte chata'); await ver('confirmar: diz o que entendeu', conversa(p).getByText('Entendi: cortar de 0:10 a 0:40 (30 s).')); await ver('confirmar: pergunta', conversa(p).getByText('Faço assim?'))
  await botao(p, 'Ver o pedaço').click(); await p.waitForTimeout(300); await p.keyboard.press('Escape'); await botao(p, 'Não era isso').click(); await p.waitForTimeout(500)
  t.conferir('a frase volta ao campo', await campo(p).inputValue() === 'corta essa parte chata', await campo(p).inputValue()); await ver('com o ponto de antes', p.locator('[data-campo-chat]').getByRole('button', { name: 'Usar o ponto em que o vídeo está agora' })); await t.foto(p, 'devolve-1366')
  await responde(p, corte, 'corta de novo'); await campo(p).fill('outra coisa'); await botao(p, 'Não era isso').click(); await p.waitForTimeout(400); t.conferir('não passa por cima do que já foi escrito', await campo(p).inputValue() === 'outra coisa'); await p.context().close()
},
async () => {        // botões da lista fechada que faltavam: desfazer n e quantos, exemplos, borrar, não é dado, os do varios
  const p = await t.editor({ rota: LIMPO }), info = (...botoes) => ({ tipo: 'controle', resumo: 'Escolha:', botoes }), feitos = () => p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.itens.length)
  for (const x of ['UM', 'DOIS', 'TRES', 'QUATRO']) await pedir(p, `escreve ${x} aqui`)
  await p.waitForTimeout(400); const i0 = await feitos(); await pedir(p, 'desfaz os últimos 3'); await botao(p, 'Desfazer os 3').click(); await p.waitForTimeout(1300); t.conferir('Desfazer os 3 desfaz 3', i0 - await feitos() === 3 && await n(p) === 1, `${i0} -> ${await feitos()}, ${await n(p)}`); await ver('e diz quantos', conversa(p).getByText('Desfiz os 3.'))
  await responde(p, info({ id: 'refazer', rotulo: 'Refazer os 2', quantos: 2 })); await botao(p, 'Refazer os 2').click(); await p.waitForTimeout(1000); t.conferir('Refazer os 2 refaz 2', await n(p) === 3, await n(p))
  await responde(p, info({ id: 'desfazer', rotulo: 'Desfazer o primeiro', n: 1 })); await botao(p, 'Desfazer o primeiro').click(); await p.waitForTimeout(700); t.conferir('com n: desfaz aquele', await p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.pedidos.find((x) => x.n === 1).estado) === 'desfeito')
  await responde(p, { tipo: 'confirmar', resumo: 'Isso desfaz 2 pedidos. Posso desfazer?', botoes: [{ id: 'desfazer', rotulo: 'Desfazer os 2', quantos: 2 }] }); t.conferir('confirmar que desfaz: um botão só, com o nome do que faz', await botao(p, 'Desfazer os 2').count() === 1 && !(await botao(p, 'Aplicar').count())); await botao(p, 'Desfazer os 2').click(); await p.waitForTimeout(700); t.conferir('e desfaz os 2', await n(p) === 0, await n(p))
  await responde(p, info({ id: 'exemplos', rotulo: 'Mostrar exemplos' })); await botao(p, 'Mostrar exemplos').click(); await conversa(p).getByRole('button', { name: '"dá um zoom aqui"' }).click(); await p.waitForTimeout(120); t.conferir('exemplos: a frase vai para o campo', await campo(p).inputValue() === 'dá um zoom aqui')
  await responde(p, { tipo: 'nao_da', resumo: 'Tente:', botoes: [{ id: 'exemplo', rotulo: '"treme aqui"' }] }); await conversa(p).getByRole('button', { name: '"treme aqui"' }).click(); await p.waitForTimeout(120); t.conferir('exemplo com aspas do app: sem aspas no campo', await campo(p).inputValue() === 'treme aqui')
  await p.evaluate(() => { window.__m = 0; window.addEventListener('destaq:marcar-area', () => window.__m++) })
  await responde(p, { tipo: 'completar', resumo: '', pergunta: 'Toque no vídeo em cima do que é para borrar.', botoes: [{ id: 'borrar', rotulo: 'Tocar no vídeo' }] }, 'borra isso'); await botao(p, 'Tocar no vídeo').click(); await p.waitForTimeout(200); t.conferir('borrar: chama a marcação na prévia', await p.evaluate(() => window.__m === 1))
  await p.getByRole('button', { name: 'Borrar aqui' }).click(); await ver('borrar: a pergunta acaba quando a parte foi marcada', conversa(p).getByText('Marquei no vídeo')); await p.waitForTimeout(700)
  const fim = await p.evaluate(async () => { const x = (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto; return [x.desfoques.length, x.pendencias.length] }); t.conferir('borrar: um borrão no projeto e nada esperando', fim.join() === '1,0', fim.join())
  await responde(p, { tipo: 'varios', resumo: '', partes: [{ tipo: 'info', resumo: 'Só isto.' }], botoes: [{ id: 'gerar', rotulo: 'Gerar agora' }] }); await ver('vários: botões da resposta inteira aparecem', botao(p, 'Gerar agora')); await p.context().close()
},
async () => {        // não é dado pessoal: pergunta, solta só a fala da agulha e dá para desfazer
  const p = await t.editor({ rota: LIMPO }), soltos = () => p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.dados_ignorados ?? [])
  await responde(p, { tipo: 'protegido', resumo: 'Dado pessoal fica escondido.', botoes: [{ id: 'nao_e_dado', rotulo: 'Não é dado pessoal' }] })
  const quando = await p.evaluate(async () => { const f = await (await import('/src/api/destaq.ts')).apiDestaq.fala('exemplo'), v = f.V1; return { palavra: v.frases[2].palavras[1], protegidas: v.protegidas ?? null } })
  if (quando.protegidas) { await botao(p, 'Não é dado pessoal').click(); await conversa(p).getByRole('button', { name: /^Ir para o bipe/ }).first().click() } else { await p.locator('body').press('Home'); for (let k = 0; k < Math.floor(quando.palavra[0]); k++) await p.keyboard.press('Shift+ArrowRight') }
  await p.waitForTimeout(200); await botao(p, 'Não é dado pessoal').click(); const d = p.getByRole('dialog'); await ver('não é dado: pergunta antes', d.getByText('Isso não é dado pessoal?')); t.conferir('sem confirmar, nada muda', !(await soltos()).length); await t.foto(p, 'dado-1366')
  await d.getByRole('button', { name: 'Não é dado pessoal' }).click(); await ver('não é dado: diz o que soltou', conversa(p).getByText(/^Tirei o bipe de/)); await p.waitForTimeout(500); const l = await soltos(); t.conferir('solta só aquela fala', l.length === 1 && l[0].fim - l[0].inicio < 15, JSON.stringify(l))
  await botao(p, 'Desfazer').click(); await p.waitForTimeout(600); t.conferir('e o Desfazer devolve o bipe', !(await soltos()).length); await p.context().close()
},
async () => {        // "sempre": pergunta uma vez, aparece na lista, tirar pergunta de onde
  const p = await t.editor({ rota: LIMPO }), regras = p.getByRole('region', { name: 'Vale para o vídeo todo' })
  await pedir(p, 'os valores sempre em verde com R$'); await ver('sempre: diz que guardou', conversa(p).getByText('Guardei: vale em todo vídeo novo do Destaq Cut. Quer que valha também nos cortes automáticos?')); await botao(p, 'Só no Destaq Cut').click(); await ver('sempre: só no Destaq Cut', conversa(p).getByText('Vale só no Destaq Cut'))
  await ver('sempre: na lista', regras.getByText('Em todo vídeo novo')); await regras.getByRole('button', { name: /^Tirar: Dinheiro/ }).click(); await ver('tirar pergunta de onde', regras.getByRole('group', { name: 'Tirar de onde?' })); await t.foto(p, 'sempre-1366')
  await regras.getByRole('button', { name: 'De todos os novos' }).click(); await p.waitForTimeout(500); t.conferir('dos novos: continua neste vídeo, sem o aviso', await regras.getByText('Dinheiro verde, com R$').count() === 1 && !(await regras.getByText('Em todo vídeo novo').count()))
  await regras.getByRole('button', { name: /^Tirar: Dinheiro/ }).click(); await p.waitForTimeout(500); t.conferir('agora tira direto deste', !(await regras.getByText('Dinheiro verde').count()))
  await responde(p, { tipo: 'aplicado', resumo: 'Legenda em maiúscula.', ops: [{ op: 'regra.definir', chave: 'legenda.caixa_alta', valor: true }], regra: { chave: 'legenda.caixa_alta', pergunta_cortes: true } }); await ver('o que os cortes não fazem: guarda sem perguntar', conversa(p).getByText('Guardei: vale em todo vídeo novo do Destaq Cut.', { exact: true })); await p.context().close()
},
...[[1366, 688], [1093, 534], [390, 844], [360, 640], [844, 390]].map(([largura, altura]) => async () => {        // primeira vez e o cartão "Faço assim?" em cada tela
  const dedo = largura < 1000, nome = `${largura}x${altura}`, p = await t.editor({ rota: LIMPO, largura, altura, dedo })
  if (largura === 1093) await p.locator('#dc-aba-chat').click()
  await p.waitForTimeout(300); await t.foto(p, `primeira-${largura}`)
  const dentro = (l) => l.evaluate((e) => { const r = e.getBoundingClientRect(), c = e.closest('[role=log]')?.getBoundingClientRect() ?? { top: 0, bottom: innerHeight }; return r.top >= c.top - 1 && r.bottom <= c.bottom + 1 })
  const falar = p.getByRole('button', { name: 'Falar', exact: true }), ex = conversa(p).getByRole('group', { name: 'Exemplos' }).getByRole('button')
  const maior = await p.evaluate(() => { const a = (b) => { const r = b.getBoundingClientRect(); return r.width * r.height }, bs = [...document.querySelectorAll('.dc-chat button, .dc-topo button')], f = bs.find((b) => b.textContent.trim() === 'Falar'); return bs.every((b) => b === f || a(b) < a(f)) })
  t.conferir(`${nome}: o microfone é o maior botão, na tela`, maior && await dentro(falar)); t.conferir(`${nome}: três exemplos à vista`, await ex.count() === 3 && (await Promise.all([0, 1, 2].map((k) => dentro(ex.nth(k))))).every(Boolean))
  t.conferir(`${nome}: nada vaza na primeira vez`, !(await vazando(p)).length, (await vazando(p)).join(' · '))
  await ex.first().click(); await p.waitForTimeout(250); t.conferir(`${nome}: tocou no exemplo, a frase vai para o campo`, await campo(p).inputValue() === 'bota uma risada aqui'); await campo(p).fill('')
  await responde(p, LINHAS); await p.waitForTimeout(300); t.conferir(`${nome}: usou, o convite some`, !(await conversa(p).getByRole('heading', { name: 'Diga o que quer' }).count()) && await falar.evaluate((b) => b.getBoundingClientRect().height) < 50)
  const bs = ['Aplicar', 'Não era isso'].map((x) => botao(p, x)); t.conferir(`${nome}: os dois botões à vista sem rolar`, (await Promise.all(bs.map(dentro))).every(Boolean)); await t.foto(p, `assim-${largura}`)
  if (dedo) { const c = await Promise.all(bs.map((b) => b.boundingBox())); t.conferir(`${nome}: largos, lado a lado`, c.every((x) => x.height >= 44 && x.width >= 130) && Math.abs(c[0].y - c[1].y) < 1, JSON.stringify(c.map((x) => Math.round(x.width)))) }
  await responde(p, { tipo: 'completar', resumo: '', pergunta: 'Até onde? Diga o tempo ou uma fala.' }); await p.waitForTimeout(200); t.conferir(`${nome}: "Aqui" à vista`, await dentro(botao(p, 'Aqui, onde o vídeo está parado'))); await t.foto(p, `pergunta-${largura}`)
  await botao(p, 'Digitar o momento').click(); await p.waitForTimeout(150); const v = await vazando(p), b = dedo ? await pequenos(p) : []; t.conferir(`${nome}: responder sem vazar, com 44 px`, !v.length && !b.length, [...v, ...b].join(' · ')); await p.context().close()
}),
async () => {        // projeto novo de verdade: grava direto no botão grande e o pedido entra
  const p = await t.editor({ largura: 390, altura: 844, dedo: true })
  await p.evaluate(async () => { const { id } = await (await import('/src/api/destaq.ts')).apiDestaq.criar({ arquivos: ['D:\\Videos\\festa.mp4'], links: [], nome: 'Festa', formato: 'vertical', canal: '' }); window.history.pushState({}, '', `/destaq-cut/${id}`); window.dispatchEvent(new PopStateEvent('popstate')) })
  await ver('projeto novo: convite', conversa(p).getByRole('heading', { name: 'Diga o que quer' })); await p.waitForTimeout(400); await t.foto(p, 'projeto-novo-390')
  await p.evaluate(falso); await p.evaluate(ditou, 'escreve FESTA aqui'); await p.getByRole('button', { name: 'Falar', exact: true }).tap(); await ver('projeto novo: grava', p.getByRole('button', { name: 'Pronto, parar de gravar' })); await p.waitForTimeout(1200); await t.foto(p, 'gravando-390'); await p.getByRole('button', { name: 'Pronto, parar de gravar' }).tap()
  await p.waitForFunction(() => document.querySelector('textarea').value.includes('FESTA'), null, { timeout: 5000 }).catch(() => {}); await p.getByRole('button', { name: 'Mandar', exact: true }).tap(); await ver('projeto novo: entrou', conversa(p).getByText('Coloquei "FESTA"')); await ver('projeto novo: com Desfazer', botao(p, 'Desfazer')); await p.context().close()
},
async () => {        // custo da IA: o recado do app sobre o custo aparece antes de Pedir
  const p = await t.editor({ rota: LIMPO }); await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), antes = a.iaEstimar; a.iaEstimar = async (...x) => ({ ...(await antes(...x)), aviso: 'Faltam 5 centavos para o limite do mês.' }) })
  await pedir(p, 'xablau do nada'); await botao(p, 'Pedir à IA').click(); await ver('IA: o recado do custo', conversa(p).getByText('Faltam 5 centavos para o limite do mês.')); await ver('IA: e o Pedir', botao(p, 'Pedir')); await p.context().close()
},
], 6)
await t.fim()

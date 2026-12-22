// Chat e "O que eu pedi": cada tipo de resposta, clique duplo, desfazer em cadeia, rascunho, microfone, IA, app fechado.
// Uso: node testes/destaq/chat.mjs   (PASTA=/caminho guarda as fotos; SO=desfaz,microfone roda só os blocos que têm a palavra;
// PARTE=1/4 roda um quarto deles)
import { emParalelo, iniciar, vazando } from './comum.mjs'
const t = await iniciar('chat')
// no PC o painel da esquerda abre em Fala; aqui o assunto é a aba Pedidos
const abrirEditor = t.editor
t.editor = async (o = {}) => { const p = await abrirEditor(o); if ((o.largura ?? 1366) >= 1280) await p.locator('#dc-aba-pedidos').click(); return p }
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

// a IA paga, do pedido ao preço ao "Pedir"; `tropeca`: os próximos n GET do pedido dão 503 e 500; `cai`: o app recebe, e a resposta se perde (n vezes; 0 = nunca chega)
const pedirIA = async (p, lendo = true) => { await pedir(p, 'faz uma coisa mirabolante'); await botao(p, 'Pedir à IA').click(); await botao(p, 'Pedir').click(); if (lendo) { await conversa(p).getByText(/A IA está lendo|Continuo buscando/).waitFor(); await p.waitForTimeout(300) } }
const esperaIA = (p) => conversa(p).getByRole('group', { name: 'Pedido à IA' })
const recarrega = async (p) => { await p.reload(); await p.waitForSelector('.dc-grade') }
const saiEVolta = async (p) => { await p.getByRole('button', { name: 'Projetos' }).click(); await p.waitForTimeout(1500); await p.goBack(); await p.waitForSelector('.dc-grade') }
const tropeca = (p, n) => p.evaluate(async (n) => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), { ErroApi } = await import('/src/api/client.ts'), certo = a.iaVer; let k = 0; a.iaVer = async (x) => { if (k++ < n) throw new ErroApi(k % 2 ? 503 : 500, 'Erro interno'); return certo(x) } }, n)
const cai = (p, n, codigo = 0) => p.evaluate(async ([n, codigo]) => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), { ErroApi } = await import('/src/api/client.ts'), pede = a.iaPedir; let k = 0; a.iaPedir = async (...x) => { const r = await pede(...x); if (!n) return new Promise(() => {}); if (k++ < n) throw new ErroApi(codigo, 'caiu'); return r } }, [n, codigo])

const so = process.env.SO?.split(','), [parte, de] = (process.env.PARTE ?? '1/1').split('/').map(Number)
const BLOCOS = [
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
  await pedir(p, 'não gostei disso'); await conversa(p).getByRole('button', { name: 'Desfazer' }).last().click(); await ver('controle: desfazer', conversa(p).getByText('Desfeito.', { exact: true }))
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
  await t.foto(p, 'esperando-1366'); await botao(p, 'Deixa pra lá').click(); await ver('esperando: dá para desistir', conversa(p).getByText('Deixei de lado')); await p.context().close()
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
  await p.evaluate(() => { const d = Date.now, ja = performance.now(); Date.now = () => d() - ja })      // máquina ocupada abre devagar: o app de exemplo recomeça a ouvir agora
  await pedir(p, 'quando eu falar bora coloca BORA'); await pedir(p, 'quando eu falar jabuticaba escreve OI'); await ver('os dois esperam', p.getByRole('heading', { name: '2 esperam a fala' }))
  await conversa(p).getByText('Ouvi tudo e não achei "jabuticaba".').waitFor({ timeout: 45000 }).catch(() => {})
  await ver('não achou: avisa', conversa(p).getByText('Ouvi tudo e não achei "jabuticaba".')); await ver('achou várias: pergunta', conversa(p).getByText(/Você fala "bora" \d+ vezes/)); await ver('Pedidos: agora é a pessoa que responde', p.getByRole('heading', { name: '2 pedidos esperam você' }))
  await t.foto(p, 'nao-achei-1366')
  await botao(p, 'Usar onde o vídeo está parado').click(); await ver('põe no ponto atual', conversa(p).getByText('Coloquei "OI" em 0:00')); await ver('uma só espera', p.getByRole('heading', { name: '1 pedido espera você' }))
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
  t.conferir('riscar e tocar na palavra viram um botão só', !(await botao(p, 'Riscar na fala').count()) && !(await botao(p, 'Tocar na palavra').count())); await botao(p, 'Abrir a fala').click(); await ver('riscar: abre a Fala', p.locator('#dc-painel-fala')); await botao(p, 'Pôr outro vídeo').click(); t.conferir('adicionar vídeo avisa a tela', await p.evaluate(() => window.__e.includes('destaq:adicionar-video'))); await p.waitForTimeout(250); await p.keyboard.press('Escape'); await p.waitForTimeout(250)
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
  await pergunta('Até onde? Diga o tempo ou uma fala.', 'tira do começo'); await ver('momento: Aqui', botao(p, 'Usar onde o vídeo está parado')); await ver('momento: Desistir', botao(p, 'Deixa pra lá'))
  await ver('o campo diz qual pergunta ele responde', p.locator('[data-campo-chat]').getByText('Sua resposta para:'))
  await botao(p, 'Digitar o momento').click(); const s = p.getByRole('textbox', { name: 'Segundos' }), m = p.getByRole('textbox', { name: 'Minutos' })
  await m.fill('9'); await ver('momento: depois do fim avisa', conversa(p).getByText('O vídeo tem só 3:04.')); await m.fill('0'); await s.fill('50'); await t.foto(p, 'momento-1366')
  await fila(zoom(50)); await s.press('Enter'); await ver('momento digitado responde', conversa(p).getByText('Em 0:50', { exact: true })); await ver('"Pronto." mostra o que entrou e onde', conversa(p).getByRole('list', { name: 'O que entrou' }).getByText('Zoom em 0:50')); await ver('e tem Desfazer', botao(p, 'Desfazer'))
  await pergunta('Cortar de onde até onde?', 'corta um pedaço'); await botao(p, 'Digitar os tempos').click()
  for (const [k, v] of [['Começo: segundos', '20'], ['Fim: segundos', '10']]) await p.getByRole('textbox', { name: k }).fill(v)
  await ver('faixa ao contrário avisa', conversa(p).getByText('O fim precisa vir depois do começo.')); await p.getByRole('textbox', { name: 'Fim: segundos' }).fill('32'); await botao(p, 'De 0:20 até 0:32').click(); await ver('faixa vai como frase', conversa(p).getByText('de 0:20 até 0:32', { exact: true }).last()); await p.waitForTimeout(500)
  await pergunta('Qual cor?', 'muda a cor disso'); t.conferir('cor: sem "Aqui"', !(await botao(p, 'Usar onde o vídeo está parado').count())); await fila({ tipo: 'aplicado', resumo: 'Legenda verde.', ops: [{ op: 'regra.definir', chave: 'legenda.cor', valor: '#3EE58A' }] }); await botao(p, 'Verde').click()
  await ver('cor: vai como resposta', conversa(p).getByText('verde', { exact: true })); await ver('regra: diz que vale no vídeo todo', conversa(p).getByText('Vale no vídeo todo')); await t.foto(p, 'cor-1366')
  // duas perguntas abertas: escreve para a que a pessoa tocou
  await responde(p, { tipo: 'varios', resumo: '', partes: [{ tipo: 'completar', resumo: '', pergunta: 'Qual é o título?' }, { tipo: 'completar', resumo: '', pergunta: 'O que eu escrevo?' }] })
  await botao(p, 'Escrever a resposta').last().click(); await ver('responde à pergunta tocada', p.locator('[data-campo-chat]').getByText('O que eu escrevo?'))
  await pedir(p, 'escreve OI aqui'); await ver('e a outra segue esperando', p.locator('[data-campo-chat]').getByText('Qual é o título?'))
  await responde(p, { tipo: 'nao_achei', resumo: 'Não achei "xis" na fala.' }, 'quando eu falar xis bota zoom'); await botao(p, 'Escrever de outro jeito').click(); await p.waitForTimeout(120); t.conferir('sem como responder: devolve a frase', await campo(p).inputValue() === 'quando eu falar xis bota zoom'); await p.context().close()
},
async () => {        // "Não era isso": outras leituras no mesmo cartão, e de lá a frase volta com o ponto em que foi dita
  const p = await t.editor({ rota: LIMPO }), corte = { tipo: 'confirmar', resumo: 'Cortar de 0:10 a 0:40 (30 s).', ops: [{ op: 'trecho.cortar', video: 'V1', inicio: 10, fim: 40 }] }
  await responde(p, corte, 'corta essa parte chata'); await ver('confirmar: diz o que entendeu', conversa(p).getByText('Entendi: cortar de 0:10 a 0:40 (30 s).')); await ver('confirmar: pergunta', conversa(p).getByText('Faço assim?'))
  await botao(p, 'Ver o pedaço').click(); await p.waitForTimeout(300); await p.keyboard.press('Escape'); await botao(p, 'Não era isso').click(); await p.waitForTimeout(500)
  t.conferir('outras leituras no mesmo cartão: o Aplicar sai', await cartoes(p) === 1 && await conversa(p).getByRole('button', { name: /^Fazer: / }).count() === 3 && !(await botao(p, 'Aplicar').count()) && await campo(p).inputValue() === '', await cartoes(p)); await botao(p, 'Escrever de outro jeito').click(); await p.waitForTimeout(400)
  t.conferir('a frase volta ao campo', await campo(p).inputValue() === 'corta essa parte chata', await campo(p).inputValue()); await ver('com o ponto de antes', p.locator('[data-campo-chat]').getByRole('button', { name: 'Usar o ponto em que o vídeo está agora' })); await t.foto(p, 'devolve-1366')
  await responde(p, corte, 'corta de novo'); await campo(p).fill('outra coisa'); await botao(p, 'Não era isso').click(); await botao(p, 'Escrever de outro jeito').click(); await p.waitForTimeout(400); t.conferir('não passa por cima do que já foi escrito', await campo(p).inputValue() === 'outra coisa'); await p.context().close()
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
  await pedir(p, 'os valores sempre em verde com R$'); await ver('sempre: diz que guardou', conversa(p).getByText('Guardei: vale em todo vídeo novo do Destaq Cut.', { exact: true })); await ver('sempre: e pergunta dos cortes', conversa(p).getByText('Quer que valha também nos cortes automáticos?')); await botao(p, 'Só no Destaq Cut').click(); await ver('sempre: só no Destaq Cut', conversa(p).getByText('Vale só no Destaq Cut'))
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
  await responde(p, { tipo: 'completar', resumo: '', pergunta: 'Até onde? Diga o tempo ou uma fala.' }); await p.waitForTimeout(200); t.conferir(`${nome}: "Aqui" à vista`, await dentro(botao(p, 'Usar onde o vídeo está parado'))); await t.foto(p, `pergunta-${largura}`)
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
async () => {        // 1.1: "desfaz" acontece na hora, sem botão, com Refazer; confirmar nunca mostra o desfazer
  const p = await t.editor({ rota: LIMPO }), valem = () => p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.itens.length)
  await pedir(p, 'escreve UM aqui'); await pedir(p, 'dá um zoom aqui'); await p.waitForTimeout(300)
  await pedir(p, 'desfaz'); await ver('desfaz: diz o que desfez', conversa(p).getByText(/^Desfiz: Zoom em/)); t.conferir('desfaz: já saiu do vídeo', await valem() === 1, await valem())
  const ultimo = conversa(p).locator('[id^="dc-msg-"]').last(); t.conferir('desfaz: só o botão Refazer', (await ultimo.getByRole('button').allTextContents()).join() === 'Refazer', (await ultimo.getByRole('button').allTextContents()).join()); await t.foto(p, 'desfaz-1366')
  await ultimo.getByRole('button', { name: 'Refazer' }).click(); await p.waitForTimeout(600); t.conferir('Refazer traz de volta', await valem() === 2, await valem())
  for (const f of ['volta', 'cancela isso']) await pedir(p, f); await p.waitForTimeout(300); t.conferir('"volta" e "cancela isso" também fazem na hora', await valem() === 0, await valem())
  await pedir(p, 'refaz'); await ver('refaz na hora', conversa(p).getByText(/^Refiz: /)); t.conferir('refaz: voltou', await valem() === 1, await valem())
  await pedir(p, 'escreve DOIS aqui'); await pedir(p, 'desfaz o dois'); await p.waitForTimeout(300); await ver('desfaz aquele', conversa(p).getByText(/^Desfiz: .*DOIS/))
  await responde(p, { tipo: 'aplicado', resumo: 'Desfiz: Zoom em 0:14.', pedido: 1, botoes: [{ id: 'desfazer', n: 1, agora: true }, { id: 'refazer', rotulo: 'Refazer', n: 1 }] }); t.conferir('com o número do pedido junto: sem riscar e sem repetir', !(await ultimo.locator('.line-through').count()) && !(await ultimo.getByText('Desfeito').count()))
  await responde(p, { tipo: 'confirmar', resumo: 'Cortar 30 s.', ops: [{ op: 'trecho.cortar', video: 'V1', inicio: 5, fim: 35 }], botoes: [{ id: 'desfazer', rotulo: 'Desfazer' }] }); t.conferir('confirmar: sem o botão desfazer', !(await ultimo.getByRole('button', { name: /Desfazer/ }).count()) && await ultimo.getByRole('button', { name: 'Aplicar' }).count() === 1)
  await p.evaluate(() => { window.__destaq.alternativas = [{ id: 'o1', rotulo: 'Cortar 10 s', ops: [{ op: 'trecho.cortar', video: 'V1', inicio: 5, fim: 15 }] }, { id: 'o2', rotulo: 'Cortar 20 s', ops: [{ op: 'trecho.cortar', video: 'V1', inicio: 5, fim: 25 }] }] })
  await ultimo.getByRole('button', { name: 'Não era isso' }).click(); await ver('não era isso: outras leituras no mesmo cartão', ultimo.getByRole('button', { name: /Cortar 10 s/ })); t.conferir('e a frase não volta ao campo', await campo(p).inputValue() === '')
  await ultimo.getByRole('button', { name: /Cortar 10 s/ }).click(); await ver('a outra leitura entra, no mesmo pedido', ultimo.getByRole('button', { name: 'Desfazer' })); await p.context().close()
},
async () => {        // 1.1: mirar, mover a imagem, narração, contador
  const p = await t.editor({ rota: LIMPO }); await p.evaluate(() => { window.__x = []; for (const e of ['destaq:mirar-zoom', 'destaq:mover-imagem']) window.addEventListener(e, (x) => window.__x.push([e, x.detail?.id])) })
  const ouvidos = () => p.evaluate(() => window.__x.splice(0).map((x) => x.join()).join(' '))
  await pedir(p, 'dá um zoom no painel'); const id = await p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.itens[0].id)
  await botao(p, 'Escolher o ponto').click(); await p.waitForTimeout(250); let x = await ouvidos(); t.conferir('mirar: avisa a prévia com o zoom deste cartão', x === `destaq:mirar-zoom,${id}`, x); await t.foto(p, 'mirar-1366'); await p.keyboard.press('Escape')
  await pedir(p, 'mexe na imagem'); await botao(p, 'Mover a imagem').click(); await p.waitForTimeout(250); x = await ouvidos(); t.conferir('mover a imagem: no pedaço da agulha', x === 'destaq:mover-imagem,t1', x); await t.foto(p, 'mover-1366'); await p.keyboard.press('Escape')
  await pedir(p, 'quero narrar'); await botao(p, 'Pôr narração').click(); await ver('narração: abre a parte certa', p.getByRole('dialog', { name: 'Colocar no vídeo' }).getByRole('heading', { name: 'Narração' })); await t.foto(p, 'narracao-1366'); await p.keyboard.press('Escape'); await p.keyboard.press('Escape')
  await pedir(p, 'coloca um contador até 420'); await ver('contador: o app faz', conversa(p).getByText('Coloquei o contador até R$ 420'))
  await responde(p, { tipo: 'info', resumo: 'Nada para mirar.', botoes: [{ id: 'ouvir_de_novo', rotulo: 'Ouvir de novo' }] }); t.conferir('ouvir de novo só quando a fala deu erro', !(await botao(p, 'Ouvir de novo').count())); await p.context().close()
},
async () => {        // 1.1: microfone aquecido, preparando, 15 s, bloqueado, não achou, não ouviu
  const p = await t.editor({ rota: LIMPO }), barra = p.locator('[data-campo-chat]'), falar = p.getByRole('button', { name: 'Falar', exact: true }), parar = async () => { await p.waitForTimeout(1300); await p.getByRole('button', { name: 'Pronto, parar de gravar' }).click() }
  t.conferir('microfone: aquecido uma vez ao abrir', await p.evaluate(() => window.__destaq.aquecido) === 1, await p.evaluate(() => window.__destaq.aquecido))
  const nega = async (nome) => { await p.evaluate((n) => { navigator.mediaDevices.getUserMedia = async () => { throw new DOMException('x', n) } }, nome); await falar.click() }
  await nega('NotAllowedError'); await ver('microfone bloqueado', barra.getByText('O microfone está bloqueado. Clique no cadeado ao lado do endereço e permita.')); await t.foto(p, 'mic-bloqueado-1366')
  await nega('NotFoundError'); await ver('sem microfone', barra.getByText('Não achei um microfone neste PC.')); await nega('NotReadableError'); await ver('microfone ocupado', barra.getByText('Outro programa está usando o microfone.'))
  await p.evaluate(falso); await p.evaluate(ditou, ''); await falar.click(); await parar(); await ver('não ouviu nada', barra.getByText('Não ouvi nada. Fale mais perto e tente de novo.'))
  await p.evaluate(() => { window.__destaq.demoraDitado = 26000; window.__destaq.ditado = { texto: 'texto atrasado', aviso: null } })
  await falar.click(); await parar(); await ver('escrevendo', barra.getByText('Escrevendo…')); await p.waitForTimeout(13000); t.conferir('antes de 15 s, não reclama', !(await barra.getByText('Está demorando.').count()))
  await barra.getByText('Está demorando.').waitFor({ timeout: 5000 }).catch(() => {}); await ver('15 s: Esperar', barra.getByRole('button', { name: 'Esperar' })); await t.foto(p, 'mic-demora-1366')
  await barra.getByRole('button', { name: 'Esperar' }).click(); t.conferir('Esperar some e continua ouvindo', !(await barra.getByText('Está demorando.').count()) && await barra.getByText('Escrevendo…').count() === 1)
  await p.waitForFunction(() => document.querySelector('textarea').value === 'texto atrasado', null, { timeout: 15000 }).catch(() => {}); t.conferir('esperou: o texto chega', await campo(p).inputValue() === 'texto atrasado'); await campo(p).fill('')
  await p.evaluate(() => { window.__destaq.demoraDitado = 18000 }); await falar.click(); await parar(); await barra.getByRole('button', { name: 'Escrever' }).waitFor({ timeout: 18000 }).catch(() => {}); await barra.getByRole('button', { name: 'Escrever' }).click(); await campo(p).fill('escrevi eu')
  await p.waitForTimeout(5000); t.conferir('Escrever: o texto atrasado não entra por cima', await campo(p).inputValue() === 'escrevi eu', await campo(p).inputValue()); await ver('e dá para falar de novo', falar); await p.context().close()
},
async () => {        // 1.1: a primeira fala carrega o que o app usa para ouvir
  const p = await t.editor({ rota: LIMPO, largura: 360, altura: 640, dedo: true }), barra = p.locator('[data-campo-chat]'); await p.evaluate(falso); await p.evaluate(() => { window.__destaq.demoraDitado = 17000 })
  await p.getByRole('button', { name: 'Falar', exact: true }).tap(); await p.waitForTimeout(1300); await p.getByRole('button', { name: 'Pronto, parar de gravar' }).tap(); await ver('primeira vez: Preparando o microfone', barra.getByText('Preparando o microfone…')); await t.foto(p, 'mic-preparando-360')
  await barra.getByText('Está demorando.').waitFor({ timeout: 16000 }).catch(() => {}); const v = await vazando(p); t.conferir('360: demora sem vazar', await barra.getByText('Está demorando.').count() === 1 && !v.length, v.join(' · ')); await t.foto(p, 'mic-demora-360')
  const alvos = await barra.getByRole('button').evaluateAll((l) => l.filter((b) => { const r = b.getBoundingClientRect(); return r.height && r.height < 43.5 }).map((b) => b.textContent)); t.conferir('360: Esperar e Escrever com 44 px', !alvos.length, alvos.join()); await p.context().close()
},
async () => {        // 1.1: fala com erro nunca é "não achei"
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-fala-erro' }), nome = 'GH010584.MP4'
  await ver('convite: diz que não ouviu', conversa(p).getByText(`Não consegui ouvir o ${nome}. Dá para editar parando no ponto.`)); await t.foto(p, 'fala-erro-1366')
  await pedir(p, 'quando eu falar trovoada escreve OI'); await ver('pedido: não ouviu, com os meios', botao(p, 'Usar onde o vídeo está parado')); t.conferir('nunca "ouvi tudo"', !(await conversa(p).getByText(/[Oo]uvi (o vídeo )?tudo|vídeo todo/).count()))
  await p.evaluate(() => { window.__fica = { tipo: 'esperando', resumo: 'Anotei. Ainda estou ouvindo o vídeo.', guardado: { frase: 'quando eu falar abacate escreve OI', agulha: null, selecionado: null, ultimo: null } }; Object.defineProperty(window.__destaq, 'resposta', { get: () => window.__fica, set: () => {}, configurable: true }) })      // o app fica sem dizer nada
  await pedir(p, 'quando eu falar abacate escreve OI')
  await p.waitForTimeout(3600); await ver('esperava a fala: diz que não ouviu', conversa(p).getByText(`Não consegui ouvir o ${nome}. Dá para editar parando no ponto.`)); t.conferir('nunca "não achei"', !(await conversa(p).getByText(/Ouvi o vídeo todo/).count())); await t.foto(p, 'fala-erro-cartao-1366')
  await p.evaluate(() => { delete window.__destaq.resposta }); await botao(p, 'Ouvir de novo').first().click(); await ver('ouvindo de novo', conversa(p).getByText(/Ouvindo de novo…/)); await conversa(p).getByText('Agora ouvi.').first().waitFor({ timeout: 9000 }).catch(() => {}); await ver('ouviu: procurar outra vez', botao(p, 'Procurar a fala de novo'))
  await p.context().close()
},
async () => {        // 1.1: sem bipe de dado pessoal, sem o botão; regra do canal; tirar todas as ideias
  const p = await t.editor({ rota: LIMPO }), regras = p.getByRole('region', { name: 'Vale para o vídeo todo' }), fora = (f) => p.evaluate(f)
  await pedir(p, 'os valores sempre em verde com R$'); await botao(p, 'Sim').click(); await p.waitForTimeout(500); await ver('regra: também nos cortes', regras.getByText('Em todo vídeo novo e nos cortes automáticos')); await t.foto(p, 'regra-cortes-1366')
  await fora(() => { window.__p = []; const f = window.__destaq; void f; return import('/src/api/destaq.ts').then(({ apiDestaq: a }) => { for (const k of ['tirarSempre', 'abrir']) { const x = a[k]; a[k] = (...y) => { window.__p.push([k, ...y].join()); return x(...y) } } }) })
  await regras.getByRole('button', { name: /^Tirar dos cortes automáticos/ }).click(); await p.waitForTimeout(500); let c = await fora(() => window.__p.splice(0).join(' ')); t.conferir('tirar dos cortes: só dos cortes, e abre de novo', c === 'tirarSempre,legenda.dinheiro,,true abrir,exemplo', c)
  t.conferir('continua nos novos', await regras.getByText('Em todo vídeo novo', { exact: true }).count() === 1 && !(await regras.getByRole('button', { name: /^Tirar dos cortes/ }).count()))
  await regras.getByRole('button', { name: /^Tirar: Dinheiro/ }).click(); await regras.getByRole('button', { name: 'De todos os novos' }).click(); await p.waitForTimeout(500); c = await fora(() => window.__p.splice(0).join(' ')); t.conferir('dos novos: abre o projeto de novo', c === 'tirarSempre,legenda.dinheiro,,false abrir,exemplo', c); t.conferir('e o aviso some', !(await regras.getByText('Em todo vídeo novo').count()))
  const antes = await n(p); await p.getByRole('button', { name: 'Sugerir pra mim' }).click(); const tirar = p.getByRole('button', { name: 'Tirar todas as ideias' }); await ver('ideias: tirar todas', tirar); await t.foto(p, 'ideias-1366')
  t.conferir('acima da primeira ideia', await tirar.evaluate((b) => b.closest('li').nextElementSibling.textContent.includes('sugestão') && !b.closest('li').previousElementSibling?.textContent.includes('sugestão')))
  await tirar.click(); const volta = p.getByRole('button', { name: 'Pôr de volta' }); await ver('tirou todas', volta); await p.waitForTimeout(800); t.conferir('sobra só o que eu pedi', await n(p) === antes, `${antes} -> ${await n(p)}`); await t.foto(p, 'ideias-fora-1366'); await volta.click(); await ver('e voltam', tirar); await p.context().close()
  const q = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-fala-erro' }); await pedir(q, 'mostra o telefone'); await ver('dado pessoal: responde', conversa(q).getByText('Dado pessoal fica escondido.')); t.conferir('sem bipe: não oferece "Não é dado pessoal"', !(await botao(q, 'Não é dado pessoal').count())); await q.context().close()
},
async () => {        // 1.1: sem internet e disco cheio dentro da conversa
  const p = await t.editor({ rota: LIMPO }), rede = (on) => p.evaluate((x) => { Object.defineProperty(navigator, 'onLine', { value: x, configurable: true }); window.dispatchEvent(new Event(x ? 'online' : 'offline')) }, on)
  await rede(false); await pedir(p, 'bota uma risada aqui'); await ver('sem internet: os que estão no PC', conversa(p).getByText('Sem internet. Aqui estão os que já estão neste PC.')); await t.foto(p, 'sem-internet-1366'); await botao(p, 'Deixa pra lá').click(); await p.waitForTimeout(300)
  await pedir(p, 'bota um som de moeda'); await ver('sem internet: baixar avisa', conversa(p).getByText(/^Sem internet agora\./)); await botao(p, 'Deixa pra lá').click(); await p.waitForTimeout(300)
  await pedir(p, 'xablau do nada'); await botao(p, 'Pedir à IA').click(); await ver('sem internet: IA espera', conversa(p).getByText(/^Sem internet: a IA/)); t.conferir('e não deixa pedir', await botao(p, 'Pedir').isDisabled()); await rede(true); await p.waitForTimeout(700); t.conferir('voltou: dá para pedir', await botao(p, 'Pedir').isEnabled())
  await p.evaluate(() => { window.__destaq.falharBaixar = true }); await pedir(p, 'bota um som de moeda'); await botao(p, 'Baixar e pôr').click(); await conversa(p).getByText('Não consegui baixar "Moeda caindo". O vídeo sai sem ele.').waitFor({ timeout: 7000 }).catch(() => {}); await ver('não baixou: tentar de novo e trocar', botao(p, 'Trocar')); await ver('não baixou: tentar', botao(p, 'Tentar de novo')); await t.foto(p, 'nao-baixou-1366')
  await p.evaluate(() => { window.__destaq.discoCheio = true }); await pedir(p, 'treme aqui'); await ver('disco cheio: diz a verdade', conversa(p).getByText('Ainda não foi: o disco encheu. Seu pedido entra quando houver espaço.')); await t.foto(p, 'disco-1366'); await p.context().close()
},
...[[1366, 688], [1093, 534], [390, 844], [360, 640], [844, 390]].map(([largura, altura]) => async () => {        // 1.1: os cartões novos em cada tela
  const dedo = largura < 1000, nome = `${largura}x${altura}`, p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-fala-erro', largura, altura, dedo }), aba = async (x) => { if (largura < 1280) await p.locator(`#dc-aba-${x}`).click() }
  const olhar = async (oque) => { await p.waitForTimeout(250); const v = await vazando(p), b = dedo ? await pequenos(p) : []; t.conferir(`${nome}: ${oque} sem vazar, com 44 px`, !v.length && !b.length, [...v, ...b].join(' · ')); await t.foto(p, `novo-${oque}-${largura}`) }
  await aba('chat'); await olhar('convite'); await pedir(p, 'dá um zoom no painel'); await pedir(p, 'desfaz'); await olhar('desfaz'); await pedir(p, 'quando eu falar trovoada escreve OI'); await olhar('nao-ouvi')
  await pedir(p, 'os valores sempre em verde com R$'); await botao(p, 'Sim').click(); await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'); await a.sugerir('exemplo', 's') }); await p.evaluate(() => window.dispatchEvent(new Event('focus'))); await p.waitForTimeout(400)
  await aba('pedidos'); await olhar('pedidos'); await p.getByRole('button', { name: 'Tirar todas as ideias' }).scrollIntoViewIfNeeded(); await olhar('ideias'); await p.context().close()
}),
async () => {        // depois de um "Pronto", a agulha vai ate la (iragulha): parado vai, tocando ou mexido nao, e nunca ao reabrir
  const p = await t.editor({ rota: LIMPO }), agora = async () => { const [m, s, d] = (await p.locator('[data-barra-previa]').textContent()).match(/(\d+):(\d+),(\d)/).slice(1).map(Number); return m * 60 + s + d / 10 }
  const texto = (s, x) => ({ tipo: 'aplicado', resumo: `Coloquei "${x}".`, ops: [{ op: 'texto.inserir', video: 'V1', inicio: s, fim: s + 2, texto: x }], ir_para: { video: 'V1', s } }), perto = (a, b) => Math.abs(a - b) < 0.12
  await responde(p, texto(80, 'UM')); await p.waitForTimeout(200); t.conferir('parado: vai 0,3 s para dentro do que entrou', perto(await agora(), 80.3), await agora())
  const naLinha = () => p.evaluate(() => { const l = document.querySelector('.dc-linha'), a = l.getBoundingClientRect(), b = l.querySelector('[data-chave^="item:"]')?.getBoundingClientRect(); return !!b && b.right > a.left && b.left < a.right })
  t.conferir('a linha do tempo rola até ele', await naLinha()); t.conferir('foi: sem repetir o momento no cartão', !(await conversa(p).getByRole('button', { name: /^Ir para/ }).count())); await t.foto(p, 'foi-1366')
  await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), f = a.chat; a.chat = (id, c) => { window.__foi = c; return f(id, c) } })
  await pedir(p, 'treme aqui'); let a = await p.evaluate(() => window.__foi.agulha); t.conferir('"aqui" logo depois é o começo do que entrou, sem ir andando', a.s === 80, JSON.stringify(a))
  await p.evaluate(() => { window.__destaq.atraso = 700 }); await p.evaluate(() => document.activeElement?.blur()); await p.evaluate((x) => { window.__destaq.resposta = x }, texto(20, 'DOIS')); await campo(p).fill('outro'); await campo(p).press('Enter'); await p.evaluate(() => document.activeElement?.blur()); await p.keyboard.press('Shift+ArrowRight'); const antes = await agora()
  await conversa(p).getByText('Coloquei "DOIS".').waitFor(); await p.waitForTimeout(300); t.conferir('mexeu no vídeo depois de pedir: a agulha é dela', await agora() === antes, `${antes} -> ${await agora()}`)
  await botao(p, 'Ir para 0:20').click(); await p.waitForTimeout(150); t.conferir('o momento no cartão leva até lá', perto(await agora(), 20.3), await agora()); await t.foto(p, 'momento-toque-1366')
  await p.evaluate(() => { window.__destaq.atraso = 0; document.activeElement?.blur() }); await p.keyboard.press('Home'); await p.keyboard.press('k'); await responde(p, texto(50, 'TRES')); t.conferir('tocando: não anda, e continua tocando', await agora() < 8 && await botao(p, 'Ir para 0:50').count() === 1, await agora()); const x = await agora(); await p.waitForTimeout(400); t.conferir('tocando: segue', await agora() > x)
  await p.evaluate(() => document.activeElement?.blur()); await p.keyboard.press('k'); await responde(p, { tipo: 'varios', resumo: 'São 2 pedidos.', partes: [texto(30, 'QUATRO'), texto(70, 'CINCO')] }); t.conferir('dois pedidos: vai ao primeiro, e os dois têm o momento', perto(await agora(), 30.3) && await botao(p, 'Ir para 0:30').count() === 1 && await botao(p, 'Ir para 1:10').count() === 1, await agora())
  await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), f = a.abrir; a.abrir = async (id) => { const r = await f(id); window.__pedidos = r.projeto.pedidos.length; return r } })
  await p.getByRole('button', { name: 'Projetos' }).click(); await p.waitForTimeout(400); await p.goBack(); await p.waitForSelector('.dc-grade'); await conversa(p).getByText('Coloquei "UM"').waitFor(); await p.waitForTimeout(400); t.conferir('reabriu: a conversa volta e a agulha fica no começo', await agora() === 0, await agora()); await p.context().close()
},
async () => {        // o vídeo vai ao lugar também quando o cartão pergunta (irpergunta): confirmar, e escolher com uma opção só
  const p = await t.editor({ rota: LIMPO }), agora = async () => { const [m, s, d] = (await p.locator('[data-barra-previa]').textContent()).match(/(\d+):(\d+),(\d)/).slice(1).map(Number); return m * 60 + s + d / 10 }, perto = (a, b) => Math.abs(a - b) < 0.12
  const corte = (s) => ({ tipo: 'confirmar', resumo: `Cortar 5 s em ${s}.`, ops: [{ op: 'trecho.cortar', video: 'V1', inicio: s, fim: s + 5 }], ir_para: { video: 'V1', s } }), uma = (s, n = 1) => ({ tipo: 'escolher', resumo: '', pergunta: 'É aqui?', opcoes: Array.from({ length: n }, (_, k) => ({ id: `o${k + 1}`, rotulo: `Zoom ${k + 1}`, video: 'V1', inicio: s + k, ops: [{ op: 'efeito.inserir', tipo: 'zoom', video: 'V1', inicio: s + k }] })) })
  await responde(p, corte(40)); await p.waitForTimeout(200); t.conferir('confirmar, parado: o vídeo vai lá', perto(await agora(), 40), await agora()); t.conferir('foi: o cartão não repete o momento', !(await conversa(p).getByRole('button', { name: /^Ir para/ }).count())); await t.foto(p, 'ir-confirmar-1366')
  await responde(p, uma(55)); await p.waitForTimeout(200); t.conferir('escolher com uma opção só: vai lá', perto(await agora(), 55), await agora())
  await responde(p, uma(20, 2)); await p.waitForTimeout(200); t.conferir('escolher com duas: fica onde está', perto(await agora(), 55), await agora())
  await p.evaluate(() => { window.__destaq.atraso = 700 }); await p.evaluate((x) => { window.__destaq.resposta = x }, corte(10)); await campo(p).fill('outro'); await campo(p).press('Enter'); await p.evaluate(() => document.activeElement?.blur()); await p.keyboard.press('Shift+ArrowRight'); const antes = await agora()
  await conversa(p).getByText('Entendi: cortar 5 s em 10.').waitFor(); await p.waitForTimeout(300); t.conferir('mexeu depois de pedir: a agulha é dela', await agora() === antes, `${antes} -> ${await agora()}`); await botao(p, 'Ir para 0:10').click(); await p.waitForTimeout(150); t.conferir('e o cartão leva até lá', perto(await agora(), 10), await agora())
  await p.evaluate(() => { window.__destaq.atraso = 0; document.activeElement?.blur() }); await p.keyboard.press('Home'); await p.keyboard.press('k'); await responde(p, corte(62)); t.conferir('tocando: não anda, e mostra o momento', await agora() < 8 && await botao(p, 'Ir para 1:02').count() === 1, await agora()); await p.evaluate(() => document.activeElement?.blur()); await p.keyboard.press('k')
  await p.keyboard.press('Home'); for (let k = 0; k < 7; k++) await p.keyboard.press('Shift+ArrowRight'); await pedir(p, 'xablau do nada'); const ultimo = () => conversa(p).locator('[id^="dc-msg-"]').last(); await ultimo().getByRole('button', { name: 'Pedir à IA' }).click(); await ultimo().getByRole('button', { name: 'Pedir', exact: true }).click(); await conversa(p).getByText('A IA está lendo o seu pedido.').waitFor()
  await p.evaluate(() => { document.activeElement?.blur() }); await conversa(p).getByText(/OLHA ISSO/).first().waitFor({ timeout: 9000 }); await p.waitForTimeout(200); t.conferir('a proposta da IA também leva', perto(await agora(), 7), await agora())
  await p.getByRole('button', { name: 'Projetos' }).click(); await p.waitForTimeout(400); await p.goBack(); await p.waitForSelector('.dc-grade'); await botao(p, 'Aplicar').first().waitFor(); await p.waitForTimeout(400); t.conferir('reabriu com perguntas à espera: a agulha fica no começo', await agora() === 0, await agora()); await p.context().close()
},
async () => {        // cartão superado: o "não entendi" de antes não fica com botões abertos; o que ainda espera resposta, fica
  const p = await t.editor({ rota: LIMPO }), cartao = (k) => conversa(p).locator('[id^="dc-msg-"]').nth(k), nomes = (k) => cartao(k).getByRole('button').allTextContents()
  await pedir(p, 'xablau do nada'); t.conferir('novo: com os botões', (await nomes(0)).length > 3); await pedir(p, 'quando eu falar trezelhos dá um zoom'); const l = await nomes(0); t.conferir('superado: sem a pergunta, só o Tentar de novo', l.join() === 'Tentar de novo' && await cartao(0).getByText('Não entendi este pedido.', { exact: true }).isVisible() && !(await cartao(0).getByText('Quer que a IA leia?').count()), l.join()); await t.foto(p, 'superado-1366')
  await cartao(0).getByRole('button', { name: 'Tentar de novo' }).click(); await p.waitForTimeout(120); t.conferir('superado: Tentar de novo traz a frase', await campo(p).inputValue() === 'xablau do nada', await campo(p).inputValue()); await campo(p).fill('')
  await pedir(p, 'xablau de novo'); t.conferir('o que ainda espera resposta continua aberto', (await nomes(1)).includes('Escrever de outro jeito') && (await nomes(2)).includes('Escrever de outro jeito'), (await nomes(1)).join()); await cartao(1).getByRole('button', { name: 'Deixa pra lá' }).click(); await p.waitForTimeout(300)
  await cartao(2).getByRole('button', { name: 'Pedir à IA' }).click(); await cartao(2).getByRole('button', { name: 'Pedir', exact: true }).waitFor(); await pedir(p, 'treme aqui'); const l2 = await nomes(2); t.conferir('só viu o preço e pediu outra coisa: o quadro se recolhe', l2.join() === 'Tentar de novo', l2.join()); await p.context().close()
},
...[[1366, 688], [390, 844], [360, 640]].map(([largura, altura]) => async () => {        // "Não era isso": o mesmo cartão vira três caminhos, com a IA; e os dois botões nunca saem de vista
  const dedo = largura < 1000, nome = `${largura}x${altura}`, p = await t.editor({ rota: LIMPO, largura, altura, dedo }), ultimo = conversa(p).locator('[id^="dc-msg-"]').last(), ler = () => p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto)
  const longa = { ...LINHAS, linhas: Array.from({ length: 24 }, (_, k) => `Texto "PARTE ${k + 1}" em 0:${String(10 + k)}`) }; await responde(p, longa, 'arruma o vídeo todo pra mim'); await p.waitForTimeout(300)
  const dentro = (l) => l.evaluate((e) => { const r = e.getBoundingClientRect(), c = e.closest('[role=log]').getBoundingClientRect(); return r.top >= c.top - 1 && r.bottom <= c.bottom + 1 }), bs = ['Aplicar', 'Não era isso'].map((x) => botao(p, x))
  t.conferir(`${nome}: proposta comprida, os dois botões à vista`, (await Promise.all(bs.map(dentro))).every(Boolean)); await t.foto(p, `longa-${largura}`)
  const pend = (await ler()).pendencias[0].id; await bs[1].click(); await p.waitForTimeout(500); const x = (await ler()).pendencias, l = await ultimo.getByRole('button').evaluateAll((y) => y.map((b) => b.getAttribute('aria-label') || b.textContent))
  t.conferir(`${nome}: é o mesmo pedido, com a frase guardada`, x.length === 1 && x[0].id === pend && x[0].resposta.guardado.frase === 'arruma o vídeo todo pra mim' && await cartoes(p) === 1, JSON.stringify(x).slice(0, 300))
  t.conferir(`${nome}: até 3 caminhos, a IA e escrever de outro jeito`, l.filter((y) => /^Fazer: /.test(y)).length === 3 && l.includes('Pedir à IA') && l.includes('Deixa pra lá') && l.at(-1) === 'Escrever de outro jeito', l.join(' · '))
  const v = await vazando(p), b = dedo ? await pequenos(p) : []; t.conferir(`${nome}: sem vazar, com 44 px`, !v.length && !b.length, [...v, ...b].join(' · ')); await t.foto(p, `nao-era-${largura}`)
  await ultimo.getByRole('button', { name: 'Pedir à IA' }).click(); await ultimo.getByRole('button', { name: 'Pedir', exact: true }).click(); await botao(p, 'Aplicar').waitFor({ timeout: 9000 }); await p.waitForTimeout(400); const y = await ler()
  t.conferir(`${nome}: a IA leu a mesma frase, e a pergunta de antes se fecha`, y.pendencias.length === 1 && y.pendencias[0].id !== pend && y.pedidos.at(-1).frase === 'arruma o vídeo todo pra mim' && await conversa(p).getByText('A IA leu', { exact: true }).count() === 1, JSON.stringify(y.pendencias.map((q) => q.id))); await p.context().close()
}),
async () => {        // caminhos prontos: "nao entendi" e "nao achei" nunca sao beco sem saida
  const p = await t.editor({ rota: LIMPO }), ultimo = conversa(p).locator('[id^="dc-msg-"]').last(), ler = () => p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto), nomes = () => ultimo.getByRole('button').evaluateAll((l) => l.map((b) => b.getAttribute('aria-label') || b.textContent))
  await pedir(p, 'xablau do nada'); let l = await nomes(); t.conferir('não entendi: 3 caminhos no alto e "Escrever de outro jeito" por último', l.slice(0, 3).every((x) => /^Fazer: /.test(x)) && l.at(-1) === 'Escrever de outro jeito' && l.includes('Pedir à IA'), l.join(' · ')); await t.foto(p, 'caminhos-1366')
  await ultimo.getByRole('button', { name: 'Fazer: Zoom aqui' }).dblclick(); await ver('caminho: diz o que fez, com Desfazer', ultimo.getByRole('button', { name: 'Desfazer' })); let j = await ler(); t.conferir('caminho: entra uma vez só, como pedido do chat', j.itens.length === 1 && j.itens[0].tipo === 'zoom' && j.pedidos.at(-1).por === 'chat', JSON.stringify(j.pedidos.map((x) => [x.por, x.resumo]))); await t.foto(p, 'caminho-feito-1366')
  await ultimo.getByRole('button', { name: 'Desfazer' }).click(); await ver('caminho: Desfazer vale', ultimo.getByRole('button', { name: 'Refazer' }))
  await pedir(p, 'xablau de novo'); await ultimo.getByRole('button', { name: 'Escrever de outro jeito' }).click(); await p.waitForTimeout(200); t.conferir('escrever de outro jeito: a frase volta ao campo, com o foco', await campo(p).inputValue() === 'xablau de novo' && await campo(p).evaluate((e) => e === document.activeElement), await campo(p).inputValue()); await campo(p).fill('')
  await responde(p, { tipo: 'nao_sei', resumo: 'Não entendi.', opcoes: [1, 2, 3, 4].map((k) => ({ id: `o${k}`, rotulo: `Caminho ${k}`, ops: [{ op: 'item.apagar', id: 'nao-existe' }] })), botoes: [{ id: 'borrar', rotulo: 'Marcar no vídeo' }] }); l = await nomes(); t.conferir('nunca mais de três, e o botão do painel aparece', l.join() === 'Fazer: Caminho 1,Fazer: Caminho 2,Fazer: Caminho 3,Marcar no vídeo,Deixa pra lá,Escrever de outro jeito', l.join())
  await ultimo.getByRole('button', { name: 'Fazer: Caminho 1' }).click(); await p.waitForTimeout(400); t.conferir('não coube: os caminhos continuam', (await nomes()).length === 6, (await nomes()).join())
  await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), f = a.responder; a.responder = (...x) => { window.__op = x[2]; return f(...x) } })
  await pedir(p, 'quando eu falar trezelhos dá um zoom'); l = await nomes(); t.conferir('não achei: caminhos, onde pôr e, por último, escrever', /^Fazer: /.test(l[0]) && l.includes('Digitar o momento') && l.includes('Deixa pra lá') && l.at(-1) === 'Escrever de outro jeito', l.join(' · ')); await t.foto(p, 'nao-achei-1366')
  await ultimo.getByRole('button', { name: /^Fazer: / }).first().click(); await ver('não achei: o mesmo pedido entra', conversa(p).getByText(/^Pronto, em/)); t.conferir('não achei: responde com o id da opção', await p.evaluate(() => window.__op) === 'o1'); j = await ler(); t.conferir('não achei: nada fica esperando', !j.pendencias.length && j.itens.length === 1)
  await pedir(p, 'quando eu falar trezelhos treme'); await ultimo.getByRole('button', { name: 'Escrever de outro jeito' }).click(); await p.waitForTimeout(500); t.conferir('não achei: escrever fecha a pergunta e devolve a frase', !(await ler()).pendencias.length && await campo(p).inputValue() === 'quando eu falar trezelhos treme', await campo(p).inputValue())
  await campo(p).fill(''); await p.getByRole('button', { name: 'Projetos' }).click(); await p.waitForTimeout(400); await p.goBack(); await p.waitForSelector('.dc-grade'); await p.waitForTimeout(300); t.conferir('reabriu: sem balão vazio meu', !(await conversa(p).locator('p').evaluateAll((l) => l.filter((x) => !x.textContent.trim()).length))); await p.context().close()
},
...[[1366, 688], [390, 844], [360, 640], [844, 390]].map(([largura, altura]) => async () => {        // caminhos prontos em cada tela
  const dedo = largura < 1000, nome = `${largura}x${altura}`, p = await t.editor({ rota: LIMPO, largura, altura, dedo })
  for (const [frase, oque] of [['quero deixar isso aqui com uma cara muito mais divertida', 'nao-sei'], ['quando eu falar trezelhos dá um zoom', 'nao-achei']]) {
    await pedir(p, frase); await p.waitForTimeout(250); const v = await vazando(p), b = dedo ? await pequenos(p) : []; t.conferir(`${nome}: ${oque} sem vazar, com 44 px`, !v.length && !b.length, [...v, ...b].join(' · ')); await t.foto(p, `${oque}-${largura}`)
    const u = conversa(p).locator('[id^="dc-msg-"]').last(); t.conferir(`${nome}: ${oque}: o que o app faria aparece inteiro`, await u.getByRole('button', { name: /^Fazer: / }).evaluateAll((l) => l.length > 0 && l.every((x) => { const s = x.querySelector('span:last-child'); return s.scrollHeight <= s.clientHeight + 1 && s.scrollWidth <= s.clientWidth + 1 })))
    const fim = u.getByRole('button', { name: 'Escrever de outro jeito' }); await fim.scrollIntoViewIfNeeded(); await t.foto(p, `${oque}-fim-${largura}`)
  }
  await p.context().close()
}),
async () => {        // achado: o app ocupado (503) ou com erro (500) não encerra a espera da IA, que já foi paga
  const p = await t.editor({ rota: LIMPO }); await pedir(p, 'faz uma coisa mirabolante com o universo')
  await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), { ErroApi } = await import('/src/api/client.ts'), certo = a.iaVer, pede = a.iaPedir; window.__pediu = 0; let k = 0; const E = [503, 500, 500, 500, 502]
    a.iaPedir = (...x) => { window.__pediu++; return pede(...x) }; a.iaVer = async (x) => { if (k < E.length) throw new ErroApi(E[k++], 'Erro interno'); return certo(x) } })
  await botao(p, 'Pedir à IA').click(); await botao(p, 'Pedir').click(); await conversa(p).getByText('Continuo buscando a resposta da IA').waitFor({ timeout: 9000 }).catch(() => {}); t.conferir('IA com 503 e 500: diz que insiste, sem "Tentar de novo"', await conversa(p).getByText('Continuo buscando a resposta da IA').count() === 1 && !(await botao(p, 'Tentar de novo').count())); await t.foto(p, 'ia-insiste-1366')
  await botao(p, 'Aplicar').waitFor({ timeout: 9000 }).catch(() => {}); t.conferir('IA com 503 e 500: a proposta chega, cobrada uma vez só', await botao(p, 'Aplicar').count() === 1 && await p.evaluate(() => window.__pediu) === 1); await p.context().close()
},
async () => {        // achado: a resposta do "Pedir" se perdeu no caminho; pedir de novo é o mesmo pedido, sem cobrar duas vezes
  const p = await t.editor({ rota: LIMPO }); await pedir(p, 'faz uma coisa mirabolante com o universo')
  await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), { ErroApi } = await import('/src/api/client.ts'), pede = a.iaPedir; window.__uids = []; a.iaPedir = async (id, c) => { window.__uids.push(c.uid); const r = await pede(id, c); if (window.__uids.length === 1) throw new ErroApi(0, 'caiu'); return r } })
  await botao(p, 'Pedir à IA').click(); await botao(p, 'Pedir').click(); await botao(p, 'Tentar de novo').click(); await botao(p, 'Pedir').click(); await botao(p, 'Aplicar').waitFor({ timeout: 9000 }).catch(() => {})
  const u = await p.evaluate(() => window.__uids); t.conferir('IA: a resposta se perdeu, e o segundo Pedir é o mesmo pedido', u.length === 2 && u[0] === u[1] && await botao(p, 'Aplicar').count() === 1, u.join()); await p.context().close()
},
async () => {        // achado: "Desfazer os 3" com o app fechado desfaz os 3, e só diz que desfez depois
  const p = await t.editor(), ver3 = () => p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.pedidos.filter((x) => x.estado === 'desfeito').length)
  await pedir(p, 'desfaz as últimas 3 coisas'); await p.evaluate(() => { window.__destaq.offline = true }); await p.keyboard.press('Escape'); await botao(p, 'Desfazer os 3').click(); await p.waitForTimeout(600)
  t.conferir('fechado: "Guardado", e não "Desfiz"', await conversa(p).getByText('Guardado. Vou desfazer os 3').count() === 1 && !(await conversa(p).getByText('Desfiz os 3.').count())); await t.foto(p, 'desfazer3-guardado-1366')
  await p.evaluate(() => { window.__destaq.offline = false }); await conversa(p).getByText('Desfiz os 3.').waitFor({ timeout: 9000 }).catch(() => {}); t.conferir('abriu: desfez os 3, e aí diz', await conversa(p).getByText('Desfiz os 3.').count() === 1 && await ver3() === 3, await ver3()); await p.context().close()
},
...[[1366, 688], [360, 640], [844, 390]].map(([largura, altura]) => async () => {        // achado: proposta que não cabe diz quantas linhas faltam, e o que ficou de fora vem antes
  const dedo = largura < 1000, nome = `${largura}x${altura}`, p = await t.editor({ rota: LIMPO, largura, altura, dedo }), q = dedo ? 7 : 24
  await responde(p, { tipo: 'confirmar', resumo: `Entendi ${q} coisas.`, linhas: Array.from({ length: q }, (_, k) => `Corto o pedaço ${k + 1}`), avisos: ['Não achei "bolo" na fala.'], ops: [{ op: 'trecho.cortar', video: 'V1', inicio: 10, fim: 18 }] }); await p.waitForTimeout(400)
  const mais = conversa(p).getByRole('button', { name: /^Ver mais \d+$/ }), falta = () => p.evaluate(() => { const y = document.querySelector('[data-decidir]').getBoundingClientRect().top; return [...document.querySelectorAll('[role=log] [data-coisa]')].filter((x) => x.getBoundingClientRect().bottom > y + 3).length })
  t.conferir(`${nome}: os três botões cabem na barra`, await p.evaluate(() => { const d = document.querySelector('[data-decidir]'), r = d.getBoundingClientRect(); return [...d.querySelectorAll('button')].every((b) => b.getBoundingClientRect().right <= r.right) }))
  const n0 = await falta(), dito = Number((await mais.textContent().catch(() => '')).match(/\d+/)?.[0]); t.conferir(`${nome}: diz quantas linhas faltam`, n0 > 0 && dito === n0, `${dito} de ${n0}`)
  if (dedo) t.conferir(`${nome}: o que não achei está à vista`, await p.evaluate(() => { const a = [...document.querySelectorAll('[role=log] p')].find((x) => x.textContent.includes('bolo')).getBoundingClientRect(), y = document.querySelector('[data-decidir]').getBoundingClientRect().top; return a.bottom <= y && a.top >= document.querySelector('[role=log]').getBoundingClientRect().top }))
  if (dedo) { const b = await pequenos(p); t.conferir(`${nome}: proposta com 44 px`, !b.length, b.join(' · ')) } await t.foto(p, `proposta-longa-${largura}`)
  for (let k = 0; k < 6 && await mais.count(); k++) { await mais.click(); await p.waitForTimeout(600) } t.conferir(`${nome}: rola até a última, e o botão sai`, !(await mais.count()) && await falta() === 0 && await botao(p, 'Aplicar').isVisible(), await falta()); await p.context().close()
}),
async () => {        // achado: no celular o Falar continua com nome e à direita; o Mandar só vem com texto
  const p = await t.editor({ largura: 390, altura: 844, dedo: true }), falar = p.getByRole('button', { name: 'Falar', exact: true }), mandar = p.getByRole('button', { name: 'Mandar', exact: true }), b = await falar.boundingBox()
  t.conferir('390: Falar com nome, à direita', await falar.textContent() === 'Falar' && b.width >= 88 && b.height >= 44 && b.x + b.width > 370 && !(await mandar.count()), JSON.stringify(b)); await t.foto(p, 'falar-390')
  await campo(p).fill('dá um zoom'); const m = await mandar.boundingBox(); t.conferir('390: com texto, o Mandar toma o lugar', m.x + m.width > 370 && (await falar.boundingBox()).x < 60, JSON.stringify(m)); await p.context().close()
},
async () => {        // achado: item sem `tipo` no projeto não derruba a conversa
  const p = await t.editor({ rota: '/destaq-cut/exemplo?guardar=1' }); await pedir(p, 'escreve UM aqui'); await p.waitForTimeout(500)
  await p.evaluate(() => { localStorage['destaq-mock'] = localStorage['destaq-mock'].replace(/"tipo":"(zoom|texto|midia)",?/g, '') }); await p.reload(); await p.waitForTimeout(1500)
  t.conferir('item sem tipo: o projeto abre', await p.locator('.dc-grade').count() === 1 && !(await p.getByText('Esta tela teve um problema').count())); await p.context().close()
},
// ---- dinheiro-ia: o pedido pago não se perde nem é cobrado de novo. Com guardar=1 o app de exemplo lembra dos pedidos depois de recarregar
...[
  ['503 e 500 sem parar', async (p) => { await pedirIA(p); await tropeca(p, 9); await p.waitForTimeout(6000); t.conferir('dinheiro-ia 503/500: insiste e não oferece pagar de novo', await conversa(p).getByText('Continuo buscando a resposta da IA').count() === 1 && !(await botao(p, 'Tentar de novo').count()) && !(await botao(p, 'Pedir').count())) }],
  ['503 e 500, e recarregou', async (p) => { await tropeca(p, 1e6); await pedirIA(p); await p.waitForTimeout(3500); await recarrega(p); await tropeca(p, 4); await ver('dinheiro-ia recarregou no erro: a espera volta com a frase', esperaIA(p).getByText('faz uma coisa mirabolante')) }],
  ['recarregou', async (p) => { await pedirIA(p); await recarrega(p); await ver('dinheiro-ia recarregou: a espera volta com a frase', esperaIA(p).getByText('faz uma coisa mirabolante')) }],
  ['resposta que a tela não entende', async (p) => { await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), certo = a.iaVer; let k = 0; const E = [null, {}, { estado: 'fila' }, 401]; a.iaVer = async (x) => { if (k >= E.length) return certo(x); const e = E[k++]; if (e === 401) { const { ErroApi } = await import('/src/api/client.ts'); throw new ErroApi(401, 'x') } return e } }); await pedirIA(p) }],
  ['saiu e voltou ao projeto', async (p) => { await pedirIA(p); await saiEVolta(p); await ver('dinheiro-ia saiu e voltou: a espera volta com a frase', esperaIA(p).getByText('faz uma coisa mirabolante')) }],
  ['a resposta do Pedir caiu, e recarregou', async (p) => { await cai(p, 1); await pedirIA(p, false); await ver('dinheiro-ia caiu: diz que tentar de novo não cobra outra vez', conversa(p).getByText('tentar de novo não cobra outra vez')); await t.foto(p, 'ia-caiu-1366'); await recarrega(p) }],
  ['a resposta do Pedir caiu, e saiu e voltou', async (p) => { await cai(p, 1); await pedirIA(p, false); await botao(p, 'Tentar de novo').waitFor(); await saiEVolta(p) }],
  ['recarregou antes de o Pedir responder', async (p) => { await cai(p, 0); await pedirIA(p); await recarrega(p) }],
  ['503 três vezes no Pedir, depois de sair', async (p) => { await cai(p, 3, 503); await pedirIA(p, false); await botao(p, 'Tentar de novo').waitFor(); await saiEVolta(p) }],
  ['caiu, e tentou de novo no cartão', async (p) => { await cai(p, 1); await pedirIA(p, false); await botao(p, 'Tentar de novo').click(); await botao(p, 'Pedir').click() }],
].map(([nome, f]) => async () => {
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo&guardar=1' }); await f(p); await botao(p, 'Aplicar').waitFor({ timeout: 14000 }).catch(() => {}); await p.waitForTimeout(1300)
  const x = await p.evaluate(() => ({ cobrados: JSON.parse(localStorage['destaq-mock-ia'])[0].length, guardado: Object.keys(localStorage).filter((k) => k.includes('destaq-ia:')).length }))
  t.conferir(`dinheiro-ia (${nome}): a resposta chega uma vez, e foi cobrada uma vez`, await botao(p, 'Aplicar').count() === 1 && x.cobrados === 1 && !x.guardado, JSON.stringify([await botao(p, 'Aplicar').count(), x])); await p.context().close()
}),
async () => {        // dinheiro-ia: o que encerra (erro, 404), e cancelar enquanto o Pedir ainda vai
  for (const [nome, fim, frase] of [['erro', { estado: 'erro', mensagem: 'A IA demorou demais.' }, 'A IA demorou demais.'], ['404', 404, 'O app fechou antes de a IA responder. O pedido pode ter sido cobrado. Se ainda quiser, peça de novo.'], ['cancelado', { estado: 'cancelado' }, 'Cancelado. Nada mudou no vídeo.']]) {
    const p = await t.editor({ rota: LIMPO }); await p.evaluate(async (fim) => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), { ErroApi } = await import('/src/api/client.ts'); a.iaVer = async () => { if (fim === 404) throw new ErroApi(404, 'x'); return fim } }, fim)
    await pedirIA(p, false); await ver(`dinheiro-ia ${nome}: encerra e diz`, conversa(p).getByText(frase)); await p.waitForTimeout(1200); t.conferir(`dinheiro-ia ${nome}: nada fica esperando`, !(await p.evaluate(() => Object.keys(localStorage).some((k) => k.includes('destaq-ia:'))))); await p.context().close()
  }
  const p = await t.editor({ rota: LIMPO }); await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), pede = a.iaPedir, canc = a.iaCancelar; window.__canc = []; a.iaCancelar = (x) => { window.__canc.push(x); return canc(x) }; a.iaPedir = async (...x) => { const r = await pede(...x); await new Promise((ok) => setTimeout(ok, 1500)); return r } })
  await pedirIA(p); await botao(p, 'Cancelar').click(); await p.waitForTimeout(5000); t.conferir('dinheiro-ia: cancelou antes de o app responder, e o pedido é cancelado lá', (await p.evaluate(() => window.__canc.join())) === 'ia1' && !(await botao(p, 'Aplicar').count())); await p.context().close()
},
async () => {        // dinheiro-ia: duas janelas do mesmo projeto, cada uma com o seu pedido: uma não apaga o da outra
  const p = await t.editor({ rota: LIMPO }), r = await p.evaluate(async () => {
    const { apiDestaq: a } = await import('/src/api/destaq.ts'), { mandarPedido } = await import('/src/pages/destaq/chat/esperaIA.ts'); let k = 0; a.iaPedir = async () => ({ pedido: `z${++k}` }); a.iaVer = async () => ({ estado: 'fazendo' })
    const m = { controle: null }, x = (uid) => ({ uid, frase: uid, agulha: null, selecionado: null }); await mandarPedido('exemplo', x('a'), true, m)
    localStorage['estudio:destaq-ia:exemplo'] = JSON.stringify([...JSON.parse(localStorage['estudio:destaq-ia:exemplo']), { pedido: 'outra', frase: 'da outra janela', agulha: null, selecionado: null }])
    await mandarPedido('exemplo', x('b'), true, m); return JSON.parse(localStorage['estudio:destaq-ia:exemplo']).map((y) => y.pedido).join()
  }); t.conferir('dinheiro-ia: o pedido da outra janela continua guardado', r === 'z1,outra,z2', r); await p.context().close()
},
// ---- deixa-pra-la: toda pergunta aberta tem [Deixa pra lá] à vista, sem rolar, e ele manda "nao"
...[[1366, 688], [390, 844], [844, 390], [360, 640]].map(([largura, altura]) => async () => {
  const dedo = largura < 1000, tela = `${largura}x${altura}`, p = await t.editor({ rota: LIMPO, largura, altura, dedo }), g = { frase: 'x', agulha: null, selecionado: null }, ops = [{ op: 'efeito.inserir', tipo: 'zoom', video: 'V1', inicio: 5 }]
  const opcoes = (n) => Array.from({ length: n }, (_, k) => ({ id: `o${k + 1}`, rotulo: `Opção número ${k + 1}`, ops })), pend = () => p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.pendencias.length)
  await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), f = a.responder; window.__r = []; a.responder = (...x) => { window.__r.push(x[2]); return f(...x) } })
  const avista = (b) => b.evaluate((e) => { const r = e.getBoundingClientRect(), c = e.closest('[role=log]').getBoundingClientRect(), x = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return r.top >= c.top - 1 && r.bottom <= c.bottom + 1 && r.left >= 0 && r.right <= innerWidth && e.contains(x) })
  const T = {
    completar: { tipo: 'completar', resumo: '', pergunta: 'Onde eu ponho?', guardado: g }, 'completar cor': { tipo: 'completar', resumo: '', pergunta: 'Qual cor?', guardado: g }, escolher: { tipo: 'escolher', resumo: '', pergunta: 'Qual destas?', opcoes: opcoes(12), todas: true }, 'escolher uma': { tipo: 'escolher', resumo: '', pergunta: 'É esta?', opcoes: opcoes(1) },
    confirmar: { ...LINHAS, linhas: [...LINHAS.linhas, ...LINHAS.linhas] }, 'confirmar curto': { tipo: 'confirmar', resumo: 'Zoom em 0:05.', ops }, nao_sei: { tipo: 'nao_sei', resumo: 'Não entendi.', opcoes: opcoes(3), botoes: [{ id: 'ia', rotulo: 'Pedir à IA' }, { id: 'exemplo', rotulo: 'dá um zoom aqui' }] },
    nao_achei: { tipo: 'nao_achei', resumo: 'Não achei "xis" na fala.', guardado: g, opcoes: opcoes(3), botoes: [{ id: 'aqui', rotulo: 'Usar onde o vídeo está parado' }] }, baixar: { tipo: 'baixar', resumo: 'Ainda não está neste PC.', opcoes: opcoes(1), ops }, 'baixar vários': { tipo: 'baixar', resumo: 'Ainda não está neste PC.', opcoes: opcoes(5), ops }, esperando: { tipo: 'esperando', resumo: 'Anotei. Ainda estou ouvindo o vídeo.', guardado: g },
  }
  const semPend = new Set(['nao_sei'])
  for (const [nome, r] of Object.entries(T)) {
    if (nome === 'esperando') continue
    await p.evaluate(() => { window.__r = [] }); await responde(p, r, `pedido ${nome}`); await p.waitForTimeout(250)
    const c = conversa(p).locator('[id^="dc-msg-"]').last(), b = c.getByRole('button', { name: 'Deixa pra lá', exact: true }), um = await b.count() === 1
    t.conferir(`deixa-pra-la ${tela} ${nome}: à vista sem rolar${dedo ? ', com 44 px' : ''}`, um && await avista(b) && (!dedo || !(await pequenos(p)).length) && !(await vazando(p)).length, [await b.count(), ...(await pequenos(p)), ...(await vazando(p))].join(' · ')); await t.foto(p, `deixa-${nome.replace(/ /g, '-')}-${largura}`)
    if (!um) continue
    if (nome === 'completar') { await c.getByRole('button', { name: 'Digitar o momento' }).click(); t.conferir(`deixa-pra-la ${tela}: digitando o momento, continua à vista`, await avista(b)) }
    const antes = await cartoes(p); await b.click(); await p.waitForTimeout(600); const mandou = (await p.evaluate(() => window.__r)).join()
    if (semPend.has(nome)) t.conferir(`deixa-pra-la ${tela} ${nome}: sem pergunta no app, só fecha o cartão`, mandou === '' && await cartoes(p) === antes && await c.getByText('Deixei de lado').count() === 1 && !(await c.getByRole('button').count()), mandou)
    else t.conferir(`deixa-pra-la ${tela} ${nome}: manda "nao" e nada fica esperando`, /^nao(,nao)?$/.test(mandou) && (mandou === 'nao' || nome.startsWith('confirmar')) && await pend() === 0 && await conversa(p).getByText('Deixei como estava.').last().isVisible() && !(await conversa(p).getByRole('button', { name: /^(Aplicar|Deixa pra lá|Fazer: .*)$/ }).count()), `${mandou} ${await pend()}`)
  }
  // várias perguntas numa frase só: cada parte tem o seu
  const partes = ['completar', 'escolher uma', 'confirmar curto', 'nao_achei', 'baixar', 'nao_sei']; await responde(p, { tipo: 'varios', resumo: 'São 6 pedidos.', partes: partes.map((k) => T[k]) }, 'seis coisas'); await p.waitForTimeout(250)
  const v = conversa(p).locator('[id^="dc-msg-"]').first().locator('xpath=..').locator('[role=group][aria-label="6 pedidos"]'), cs = v.locator('> div'), n0 = await cs.count(); t.conferir(`deixa-pra-la ${tela} vários: um por parte`, n0 === 6 && await v.getByRole('button', { name: 'Deixa pra lá', exact: true }).count() === 6, n0)
  for (let k = 0; k < n0; k++) { const c = cs.nth(k), b = c.getByRole('button', { name: 'Deixa pra lá', exact: true }); await c.evaluate((e) => e.scrollIntoView({ block: 'end' })); await p.waitForTimeout(80); const ok = await avista(b); if (k === 1) await t.foto(p, `deixa-varios-${largura}`); await b.click(); await p.waitForTimeout(500); t.conferir(`deixa-pra-la ${tela} vários, ${partes[k]}: fecha só essa parte`, ok && await v.getByRole('button', { name: 'Deixa pra lá', exact: true }).count() === n0 - k - 1 && await c.getByText('Deixei de lado').count() === 1, ok) }
  t.conferir(`deixa-pra-la ${tela} vários: nada fica esperando`, await pend() === 0, await pend()); await p.context().close()
  const q = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-preparando', largura, altura, dedo }); await responde(q, T.esperando, 'quando eu falar xis'); await q.waitForTimeout(200); const e = conversa(q).getByRole('button', { name: 'Deixa pra lá', exact: true }); t.conferir(`deixa-pra-la ${tela} esperando: à vista sem rolar`, await e.count() === 1 && await avista(e)); await t.foto(q, `deixa-esperando-${largura}`); await e.click(); await ver(`deixa-pra-la ${tela} esperando: fecha`, conversa(q).getByText('Deixei como estava.')); await q.context().close()
}),
async () => {        // responder-de-novo: "Deixei como estava." reabre a mesma pergunta, no cartão dela
  const p = await t.editor({ rota: LIMPO }), abertas = () => p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.pendencias.length)
  await responde(p, { tipo: 'completar', resumo: '', pergunta: 'Onde eu ponho o café?', guardado: { frase: 'x', agulha: { video: 'V1', s: 7 }, selecionado: null } }, 'põe um café'); const c0 = await cartoes(p); await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), f = a.chat; window.__c = []; a.chat = (...x) => { window.__c.push(x[1]); return f(...x) } })
  await botao(p, 'Deixa pra lá').click(); await ver('responder-de-novo: o recado traz o botão', botao(p, 'Responder de novo')); await t.foto(p, 'responder-de-novo-1366'); await botao(p, 'Responder de novo').dblclick().catch(() => {}); await botao(p, 'Usar onde o vídeo está parado').waitFor({ timeout: 4000 }).catch(() => {}); await p.waitForTimeout(400)
  const c = await p.evaluate(() => window.__c); t.conferir('responder-de-novo: a mesma pergunta, num cartão só, sem repetir a frase', await cartoes(p) === c0 && await conversa(p).getByText('Onde eu ponho o café?').count() === 1 && await conversa(p).getByText('põe um café', { exact: true }).count() === 1 && !(await conversa(p).getByText(/Deixei (de lado|como estava)/).count()) && await abertas() === 1, `${c0} -> ${await cartoes(p)}`)
  t.conferir('responder-de-novo: vai uma vez, com a frase e o ponto de antes', c.length === 1 && c[0].frase === 'põe um café' && c[0].agulha?.s === 7, JSON.stringify(c)); await t.foto(p, 'reaberta-1366')
  await p.evaluate(() => { window.__destaq.resposta = { tipo: 'aplicado', resumo: 'Pronto.', ops: [{ op: 'efeito.inserir', tipo: 'zoom', video: 'V1', inicio: 5 }] } }); await botao(p, 'Usar onde o vídeo está parado').click(); await ver('responder-de-novo: e a resposta vale', botao(p, 'Desfazer')); t.conferir('responder-de-novo: nada fica esperando', await abertas() === 0)
  // numa parte, com outra conversa no meio: só ela volta, e o que já entrou não entra de novo
  await pedir(p, 'bota uma risada e treme'); await botao(p, 'Deixa pra lá').click(); await botao(p, 'Responder de novo').click(); await ver('responder-de-novo: a parte reabre no lugar dela', conversa(p).getByRole('group', { name: '2 pedidos' }).getByText('Qual destas?')); await ver('responder-de-novo: com as opções', conversa(p).getByRole('button', { name: 'Escolher: Risada de plateia' }))
  const tremor = await p.evaluate(async () => (await (await import('/src/api/destaq.ts')).apiDestaq.abrir('exemplo')).projeto.itens.filter((i) => i.tipo === 'tremor').length); t.conferir('responder-de-novo: a outra parte não entra duas vezes', tremor === 1, tremor)
  await botao(p, 'Deixa pra lá').click(); await botao(p, 'Responder de novo').waitFor(); await pedir(p, 'escreve UM aqui'); await botao(p, 'Responder de novo').click(); await ver('responder-de-novo: com outro pedido no meio também', conversa(p).getByRole('button', { name: 'Escolher: Risada de plateia' })); await botao(p, 'Deixa pra lá').click(); await botao(p, 'Responder de novo').waitFor()
  // o app não respondeu: o botão volta
  await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), { ErroApi } = await import('/src/api/client.ts'); a.chat = async () => { throw new ErroApi(400, 'Não deu.') } }); await botao(p, 'Responder de novo').click(); await p.waitForTimeout(700); t.conferir('responder-de-novo: não deu, e dá para tentar outra vez', await botao(p, 'Responder de novo').count() === 1); await p.context().close()
},
// ---- pe-do-cartao: o botão que fecha o passo de agora fica no pé e recebe o toque; "Mais N" não tapa texto; largar larga a IA
...[[1366, 688], [390, 844], [360, 640], [844, 390]].map(([largura, altura]) => async () => {
  const dedo = largura < 1000, nome = `pe-do-cartao ${largura}x${altura}`, p = await t.editor({ rota: LIMPO, largura, altura, dedo }), ultimo = conversa(p).locator('[id^="dc-msg-"]').last(), b = (x) => ultimo.getByRole('button', { name: x, exact: true })
  const recebe = async (l) => { await l.waitFor({ timeout: 4000 }).catch(() => {}); await p.waitForTimeout(250); return await l.count() === 1 && l.evaluate((e) => { const r = e.getBoundingClientRect(), c = e.closest('[role=log]').getBoundingClientRect(); return r.top >= c.top - 1 && r.bottom <= c.bottom + 1 && [0.1, 0.5, 0.9].every((k) => e.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height * k))) }) }
  const propos = () => conversa(p).getByRole('button', { name: 'Aplicar', exact: true }).count(), canc = () => p.evaluate(() => window.__canc.length)
  await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), f = a.iaCancelar; window.__canc = []; a.iaCancelar = (x) => { window.__canc.push(x); return f(x) } })
  await pedir(p, 'xablau do nada'); t.conferir(`${nome}: "Quer que a IA leia?", e Pedir à IA à vista`, await recebe(b('Pedir à IA'))); await t.foto(p, `pe-ia-${largura}`)
  await b('Pedir à IA').click(); t.conferir(`${nome}: Pedir recebe o toque`, await recebe(b('Pedir'))); t.conferir(`${nome}: com o preço à vista`, await ultimo.getByText('Custa menos de 1 centavo.').evaluate((e) => { const r = e.getBoundingClientRect(), c = e.closest('[role=log]').getBoundingClientRect(), d = e.closest('[data-cartao]').querySelector('[data-largar]').getBoundingClientRect(); return r.top >= c.top - 1 && r.bottom <= d.top + 1 })); await t.foto(p, `pe-preco-${largura}`)
  await b('Pedir').click(); t.conferir(`${nome}: lendo, um botão só para desistir`, await recebe(b('Cancelar')) && !(await b('Deixa pra lá').count())); if (dedo) { const l = await pequenos(p); t.conferir(`${nome}: lendo, 44 px`, !l.length, l.join(' · ')) } await t.foto(p, `pe-lendo-${largura}`)
  await b('Fazer: Zoom aqui').click(); await p.waitForTimeout(4500); t.conferir(`${nome}: escolheu outro caminho, a IA para e não propõe`, await canc() === 1 && !(await propos()) && !(await conversa(p).getByText('A IA está lendo').count()), await canc())
  // com a pergunta guardada no app também
  await responde(p, { tipo: 'nao_achei', resumo: 'Não achei "xis" na fala.', guardado: { frase: 'x', agulha: null, selecionado: null }, opcoes: [{ id: 'o1', rotulo: 'Zoom', ops: [] }], botoes: [{ id: 'ia', rotulo: 'Pedir à IA' }, { id: 'aqui', rotulo: 'Usar onde o vídeo está parado' }] })
  await b('Digitar o momento').click(); await ultimo.getByRole('textbox', { name: 'Segundos' }).fill('8'); t.conferir(`${nome}: "Usar 0:08" recebe o toque`, await recebe(b('Usar 0:08'))); t.conferir(`${nome}: digitando, nada vaza`, !(await vazando(p)).length, (await vazando(p)).join()); await t.foto(p, `pe-momento-${largura}`)
  await b('Pedir à IA').click(); await b('Pedir').click(); await conversa(p).getByText('A IA está lendo').waitFor(); await ultimo.getByRole('textbox', { name: 'Segundos' }).press('Enter'); await p.waitForTimeout(4500); t.conferir(`${nome}: respondeu a pergunta, a IA para`, await canc() === 2 && !(await conversa(p).getByText('A IA está lendo').count()), await canc())
  if (dedo) {
    await pedir(p, 'quando eu falar bora coloca BORA'); await p.waitForTimeout(200); const falta = () => p.evaluate(() => { const c = [...document.querySelectorAll('[role=log] [data-cartao]')].pop(), y = c.querySelector('[data-largar]').getBoundingClientRect().top; return [...c.querySelectorAll('[data-coisa]')].filter((x) => x.getBoundingClientRect().bottom > y + 3).length }), mais = ultimo.locator('[data-mais]')
    const n0 = await falta(), dito = Number((await mais.textContent().catch(() => '')).match(/\d+/)?.[0]); t.conferir(`${nome}: a pergunta diz quantas opções faltam`, n0 > 0 && dito === n0, `${dito} de ${n0}`); await t.foto(p, `pe-opcoes-${largura}`)
    for (let k = 0; k < 8 && await mais.count(); k++) { await mais.tap(); await p.waitForTimeout(450) } t.conferir(`${nome}: Mais leva até a última opção`, await falta() === 0 && !(await mais.count()) && await recebe(ultimo.getByRole('button', { name: /^Escolher:/ }).last())); await b('Deixa pra lá').click(); await p.waitForTimeout(400)
    await responde(p, { tipo: 'confirmar', resumo: 'Entendi 6 coisas.', linhas: Array.from({ length: 6 }, (_, k) => `Corto o pedaço ${k + 1}`), avisos: ['Não achei "bolo" na fala. Deixei essa parte de fora.'], ops: [{ op: 'trecho.cortar', video: 'V1', inicio: 10, fim: 18 }] }); await p.waitForTimeout(300)
    const tapado = await ultimo.evaluate((c) => { const no = [...c.querySelectorAll('p[data-coisa] span')].pop().firstChild, ruim = []; for (let k = 0; k < no.length; k++) { const g = document.createRange(); g.setStart(no, k); g.setEnd(no, k + 1); const r = g.getBoundingClientRect(); const x = r.left + r.width / 2, y = r.top + r.height / 2, pe = c.querySelector('[data-decidir]').getBoundingClientRect(), acima = document.elementsFromPoint(x, y), eu = acima.findIndex((e) => e.closest('p[data-coisa]')); /* o toque do "Mais" passa da faixa para cima, sem cor nenhuma */ if (r.width && (y > pe.top || eu < 0 || acima.slice(0, eu).some((e) => !e.matches('[data-mais=faixa]') && !c.contains(e)))) ruim.push(no.data[k]) } return ruim.join('') }); t.conferir(`${nome}: nenhuma letra do aviso fica tapada`, !tapado, tapado); await t.foto(p, `pe-aviso-${largura}`)
  }
  await p.context().close()
}),
async () => {        // desfeito-icone: "Desfeito" não leva o certo verde
  const p = await t.editor({ rota: LIMPO }); await pedir(p, 'escreve UM aqui'); await ver('desfeito-icone: feito, certo verde', conversa(p).locator('[data-cartao] > svg.text-sucesso')); await botao(p, 'Desfazer').click(); await ver('desfeito-icone: desfeito, a seta cinza', conversa(p).locator('[data-cartao] > svg[class*="undo"].text-texto3')); t.conferir('desfeito-icone: sem certo verde', !(await conversa(p).locator('[data-cartao] > svg.text-sucesso').count()))
  await p.waitForTimeout(600); await botao(p, 'Refazer').click(); await ver('desfeito-icone: refeito, o certo volta', conversa(p).locator('[data-cartao] > svg.text-sucesso')); await p.context().close()
},
async () => {        // teclado-desce: no celular, mandar tira o foco do campo; no PC, o foco fica
  const p = await t.editor({ rota: LIMPO, largura: 390, altura: 844, dedo: true }); await campo(p).tap(); await p.setViewportSize({ width: 390, height: 500 }); await p.waitForTimeout(250); await campo(p).fill('corta de 0:10 a 0:40'); await campo(p).press('Enter'); t.conferir('teclado-desce: o campo solta o foco', await campo(p).evaluate((e) => e !== document.activeElement)); await p.waitForTimeout(500)
  t.conferir('teclado-desce: mesmo antes de o teclado sair, há conversa para ler', await conversa(p).evaluate((e) => e.clientHeight) >= 150, await conversa(p).evaluate((e) => e.clientHeight)); t.conferir('teclado-desce: e o Aplicar inteiro', await conversa(p).getByRole('button', { name: 'Aplicar' }).evaluate((e) => { const r = e.getBoundingClientRect(), c = e.closest('[role=log]').getBoundingClientRect(); return r.top >= c.top && r.bottom <= c.bottom })); await t.foto(p, 'teclado-390x500'); await p.context().close()
  const q = await t.editor({ rota: LIMPO }); await pedir(q, 'escreve UM aqui'); t.conferir('teclado-desce: no PC o foco fica no campo', await campo(q).evaluate((e) => e === document.activeElement)); await q.context().close()
  // o recado do microfone fala do aparelho certo
  const d = await t.editor({ rota: LIMPO, largura: 390, altura: 844, dedo: true }), barra = d.locator('[data-campo-chat]'), nega = async (n) => { await d.evaluate((n) => { navigator.mediaDevices.getUserMedia = async () => { throw new DOMException('x', n) } }, n); await d.getByRole('button', { name: 'Falar', exact: true }).tap() }
  await nega('NotFoundError'); await ver('microfone no celular: não achou', barra.getByText('Não achei o microfone deste celular. Dá para escrever o pedido aqui.')); await nega('NotAllowedError'); await ver('microfone no celular: bloqueado', barra.getByText('O microfone está bloqueado. Libere nas permissões do navegador.')); await d.context().close()
},
...[[844, 390], [1366, 688]].map(([largura, altura]) => async () => {        // gerar-tem-mais: a lista que não cabe diz que continua, e leva ao fim
  const dedo = largura < 1000, p = await t.editor({ largura, altura, dedo }); await p.locator('[data-gerar] button').first().click(); const j = p.getByRole('dialog', { name: 'Gerar vídeo' }), mais = j.locator('[data-mais]'), sobra = () => j.evaluate((e) => e.scrollHeight - e.scrollTop - e.clientHeight); await p.waitForTimeout(700)
  t.conferir(`gerar-tem-mais ${largura}: avisa só quando há mais`, (await sobra() > 8) === (await mais.count() === 1) && (!dedo || await mais.count() === 1), await sobra()); await t.foto(p, `gerar-mais-${largura}`)
  for (let k = 0; k < 8 && await mais.count(); k++) { await mais.click(); await p.waitForTimeout(450) } t.conferir(`gerar-tem-mais ${largura}: chega ao fim e some`, await sobra() <= 8 && !(await mais.count())); await p.context().close()
}),
...[[360, 640], [390, 844], [844, 390], [768, 1024], [1024, 768], [1366, 688]].map(([largura, altura]) => async () => {        // toque-duplo: o segundo toque nunca cai no botão que nasceu debaixo do dedo
  const dedo = largura < 1000, p = await t.editor({ rota: LIMPO, largura, altura, dedo }), nome = `toque-duplo ${largura}x${altura}`, ultimo = conversa(p).locator('[data-cartao]').last(), b = (x) => ultimo.getByRole('button', { name: x, exact: true })
  const duplo = async (loc, ms) => { const r = await loc.boundingBox(), x = r.x + r.width / 2, y = r.y + r.height / 2, ir = () => (dedo ? p.touchscreen.tap(x, y) : p.mouse.click(x, y)); await ir(); await p.waitForTimeout(ms); await ir() }
  await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'), f = a.iaPedir; window.__pagos = 0; a.iaPedir = (...x) => { window.__pagos++; return f(...x) } })
  for (const ms of [80, 200, 350, 480]) { await pedir(p, 'xablau do nada'); await duplo(b('Pedir à IA'), ms); await p.waitForTimeout(250); t.conferir(`${nome}, ${ms} ms: a IA não foi paga, e o preço está à vista`, await p.evaluate(() => window.__pagos) === 0 && await ultimo.getByText('Custa menos de 1 centavo.').count() === 1); await b('Deixa pra lá').click(); await p.waitForTimeout(150) }
  await pedir(p, 'xablau do nada'); await b('Pedir à IA').click(); await b('Pedir').click(); await p.waitForTimeout(200); t.conferir(`${nome}: um toque depois de ler o preço pede`, await p.evaluate(() => window.__pagos) === 1); await b('Cancelar').click()
  if (largura === 390 || largura === 1366) for (const ms of [130, 250, 400]) { await pedir(p, 'corta de 0:10 a 0:40'); await duplo(b('Não era isso'), ms); await p.waitForTimeout(500); t.conferir(`${nome}, ${ms} ms: "Não era isso" deixa ver as outras leituras`, await ultimo.getByText('Era uma destas?').count() === 1 && !(await ultimo.getByText('Deixei de lado').count())); await b('Deixa pra lá').click(); await p.waitForTimeout(200) }
  await p.context().close()
}),
async () => {        // ia-cancelada: volta ao começo, e dá para pedir outra vez
  const p = await t.editor({ rota: LIMPO, largura: 390, altura: 844, dedo: true }); await pedir(p, 'xablau do nada'); await botao(p, 'Pedir à IA').tap(); await botao(p, 'Pedir').tap(); await botao(p, 'Cancelar').tap(); await p.waitForTimeout(500)
  t.conferir('ia-cancelada: o recado, e os botões de antes', await conversa(p).getByText('Cancelado. Nada mudou no vídeo.').count() === 1 && await botao(p, 'Escrever de outro jeito').isVisible()); await t.foto(p, 'ia-cancelada-390'); await botao(p, 'Pedir à IA').tap(); await botao(p, 'Pedir').tap(); await botao(p, 'Aplicar').waitFor({ timeout: 9000 }); t.conferir('ia-cancelada: pedir de novo vale', true); await p.context().close()
},
async () => {        // pe-baixo: no celular baixo, a pergunta mostra o começo do que vai mudar, e o Mais conta tudo o que ficou atrás do pé
  const p = await t.editor({ rota: LIMPO, largura: 360, altura: 640, dedo: true }), ultimo = conversa(p).locator('[data-cartao]').last()
  const atras = () => ultimo.evaluate((c) => { const y = c.querySelector('[data-decidir], [data-largar], [data-regra]').getBoundingClientRect().top; return { y, linhas: [...c.querySelectorAll('ul[aria-label="O que vai mudar"] li')].filter((x) => x.getBoundingClientRect().bottom <= y + 1).length, coisas: [...c.querySelectorAll('button')].filter((x) => !x.closest('[data-decidir], [data-largar], [data-regra]') && x.getBoundingClientRect().bottom > y + 3).length, mais: Number(c.querySelector('[data-mais]')?.textContent.match(/\d+/)?.[0] ?? 0) } })
  await responde(p, { tipo: 'confirmar', resumo: 'Entendi assim:', linhas: ['Texto "OLÁ" em 0:10', 'Zoom em 0:12', 'Corto de 0:20 a 0:25'], avisos: ['Não achei "bolo" na fala. Deixei essa parte de fora.'], ops: [{ op: 'trecho.cortar', video: 'V1', inicio: 20, fim: 25 }] }); await p.waitForTimeout(300)
  let a = await atras(); t.conferir('pe-baixo: a proposta com aviso mostra ao menos uma mudança', a.linhas >= 1, JSON.stringify(a)); await t.foto(p, 'pe-baixo-confirmar'); await ultimo.getByRole('button', { name: 'Deixa pra lá' }).tap(); await p.waitForTimeout(300)
  await pedir(p, 'quando eu falar grana bota zoom'); await p.waitForTimeout(300); a = await atras(); t.conferir('pe-baixo: não achei: o Mais conta os botões escondidos', a.mais === a.coisas, JSON.stringify(a)); await t.foto(p, 'pe-baixo-nao-achei'); await ultimo.getByRole('button', { name: 'Deixa pra lá' }).tap(); await p.waitForTimeout(300)
  await responde(p, { tipo: 'nao_achei', resumo: 'Não achei "quando eu falar mercedes" na fala do vídeo. Pode ser que eu tenha ouvido de outro jeito.', guardado: { frase: 'x', agulha: null, selecionado: null }, opcoes: [{ id: 'o1', rotulo: 'Quando fala "quase"', ops: [] }], botoes: [{ id: 'aqui', rotulo: 'Pôr no ponto atual' }] }); await p.waitForTimeout(300); a = await atras(); t.conferir('pe-baixo: com opção e botões, conta todos', a.coisas >= 2 && a.mais === a.coisas, JSON.stringify(a)); await t.foto(p, 'pe-baixo-opcao'); await p.context().close()
},
...[[360, 640], [844, 390], [390, 844]].map(([largura, altura]) => async () => {        // regra-pe: a pergunta dos cortes automáticos fica à vista
  const p = await t.editor({ rota: LIMPO, largura, altura, dedo: true }); await pedir(p, 'os valores sempre em verde com R$'); await p.waitForTimeout(350)
  const v = await conversa(p).locator('[data-regra]').evaluate((e) => { const c = e.closest('[role=log]').getBoundingClientRect(); return [e.querySelector('p'), ...[...e.querySelectorAll('button')].filter((x) => !x.matches('[data-mais]'))].every((x) => { const r = x.getBoundingClientRect(); return r.top >= c.top && r.bottom <= c.bottom }) }); t.conferir(`regra-pe ${largura}x${altura}: pergunta, Sim e Só no Destaq Cut inteiros`, v); await t.foto(p, `regra-pe-${largura}`)
  await botao(p, 'Só no Destaq Cut').tap(); await ver(`regra-pe ${largura}: responde`, conversa(p).getByText('Vale só no Destaq Cut')); await p.context().close()
}),
async () => {        // momento-deitado: deitado e com o teclado aberto, cabem a pergunta, as caixas e o botão
  const p = await t.editor({ rota: LIMPO, largura: 844, altura: 390, dedo: true }); await pedir(p, 'quando eu falar grana bota zoom'); await botao(p, 'Digitar o momento').tap(); await p.setViewportSize({ width: 844, height: 200 }); await p.waitForTimeout(500)
  const v = await conversa(p).locator('[data-cartao]').last().evaluate((c) => { const y = c.querySelector('[data-largar]').getBoundingClientRect().top; return [...c.querySelectorAll('input')].concat(c.querySelector('p')).map((x) => { const r = x.getBoundingClientRect(); return [Math.round(r.top), Math.round(r.bottom), r.top >= 0 && r.bottom <= y + 1] }) }); t.conferir('momento-deitado: pergunta e caixas inteiras acima do pé', v.every((x) => x[2]), JSON.stringify(v)); await t.foto(p, 'momento-deitado')
  await p.getByRole('textbox', { name: 'Segundos' }).fill('9'); await botao(p, 'Usar 0:09').tap(); await ver('momento-deitado: usa o tempo', botao(p, 'Desfazer')); await p.setViewportSize({ width: 844, height: 390 }); t.conferir('momento-deitado: o campo da conversa volta', await campo(p).isVisible()); await p.context().close()
},
async () => {        // disco-nuvem: o ícone do recado de duas linhas não encolhe
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-disco', largura: 390, altura: 844, dedo: true }); await pedir(p, 'escreve OI aqui'); const s = conversa(p).getByRole('status').filter({ hasText: 'o disco encheu' }); await s.waitFor(); const r = await s.locator('svg').evaluate((e) => { const r = e.getBoundingClientRect(); return [r.width, r.height] }); t.conferir('disco-nuvem: 14 x 14', r.every((x) => Math.abs(x - 14) < 0.5), r.join()); await t.foto(p, 'disco-nuvem'); await p.context().close()
},
...[[390, 844], [1366, 688]].map(([largura, altura]) => async () => {        // palavra-na-fala: "tira a palavra café" abre a Fala já na palavra
  const p = await t.editor({ rota: LIMPO, largura, altura, dedo: largura < 1000 }), busca = p.getByRole('textbox', { name: 'Achar na fala' }); await pedir(p, 'tira a palavra café do vídeo'); t.conferir(`palavra-na-fala ${largura}: um botão só`, await conversa(p).locator('[data-cartao]').last().getByRole('button').count() === 1); await t.foto(p, `palavra-cartao-${largura}`); await botao(p, 'Abrir a fala').click(); await busca.waitFor(); await p.waitForTimeout(900)
  t.conferir(`palavra-na-fala ${largura}: já procurada`, await busca.inputValue() === 'café', await busca.inputValue()); const vista = await p.locator('.dc-fala').evaluate((c) => { const a = c.getBoundingClientRect(); return [...c.querySelectorAll('[data-k]')].some((x) => { const r = x.getBoundingClientRect(); return /caf/i.test(x.textContent) && r.top >= a.top && r.bottom <= a.bottom }) }); t.conferir(`palavra-na-fala ${largura}: e à vista`, vista); await t.foto(p, `palavra-fala-${largura}`); await p.context().close()
}),
...[[360, 640], [390, 844], [844, 390], [1093, 534]].map(([largura, altura]) => async () => {        // desce-ate-a-resposta: depois do quadro da IA, a conversa vai até o cartão novo
  const tela = `desce-ate-a-resposta ${largura}x${altura}`, abrir = async () => { const p = await t.editor({ rota: LIMPO, largura, altura, dedo: true }); if (largura > 1000) await p.locator('#dc-aba-chat').click(); return p }
  const onde = (p) => conversa(p).evaluate((c) => { const r = c.getBoundingClientRect(), k = [...c.querySelectorAll('[data-cartao]')].pop().getBoundingClientRect(); return { topo: Math.round(k.top - r.top), passa: Math.round(k.bottom - r.bottom) } })
  const certo = (x) => x.topo >= 0 && (x.topo <= 8 || x.passa <= 0)
  const p = await abrir(); await pedir(p, 'xablau do nada'); await botao(p, 'Pedir à IA').click(); await botao(p, 'Pedir').click(); await botao(p, 'Aplicar').waitFor({ timeout: 9000 }); await p.waitForTimeout(600)
  let x = await onde(p); t.conferir(`${tela}: a resposta da IA à vista`, certo(x), JSON.stringify(x)); await t.foto(p, `desce-ia-${largura}`); await p.context().close()
  const q = await abrir(); await pedir(q, 'xablau do nada'); await botao(q, 'Pedir à IA').click(); await botao(q, 'Pedir').waitFor(); await q.waitForTimeout(300); await pedir(q, 'os valores sempre em verde com R$'); await q.waitForTimeout(600)
  x = await onde(q); t.conferir(`${tela}: com o preço aberto antes, o cartão novo à vista`, certo(x), JSON.stringify(x)); await t.foto(q, `desce-preco-${largura}`)
  // quem subiu a conversa para ler continua onde está
  for (const f of ['escreve UM aqui', 'escreve DOIS aqui', 'escreve TRÊS aqui']) await pedir(q, f)
  await conversa(q).evaluate((e) => { e.scrollTop = 0 }); await q.waitForTimeout(150); await q.evaluate(async () => { window.__destaq.offline = false; const b = [...document.querySelectorAll('button')].find((y) => /Sugerir pra mim/.test(y.textContent)); b.click() }); await ver(`${tela}: quem subiu recebe "Novas respostas"`, q.getByRole('button', { name: 'Novas respostas' })); t.conferir(`${tela}: e não é levado`, await conversa(q).evaluate((e) => e.scrollTop) === 0); await q.context().close()
}),
async () => {        // preco-superado: só viu o preço e pediu outra coisa; o que já está sendo lido continua aberto
  const p = await t.editor({ rota: LIMPO, largura: 390, altura: 844, dedo: true }); await pedir(p, 'xablau do nada'); await botao(p, 'Pedir à IA').click(); await botao(p, 'Pedir').waitFor(); await pedir(p, 'corta de 0:10 a 0:40'); await botao(p, 'Aplicar').waitFor()
  t.conferir('preco-superado: o quadro se recolhe', !(await botao(p, 'Pedir').count()) && await conversa(p).getByText('Não entendi este pedido.', { exact: true }).count() === 1 && await botao(p, 'Tentar de novo').count() === 1); await t.foto(p, 'preco-superado'); await p.context().close()
  const q = await t.editor({ rota: LIMPO }); await pedirIA(q); await pedir(q, 'corta de 0:10 a 0:40'); t.conferir('preco-superado: a IA que já lê continua, com Cancelar', await conversa(q).getByText('A IA está lendo o seu pedido.').count() === 1 && await botao(q, 'Cancelar').count() === 1); await conversa(q).getByText(/um zoom e o texto/).waitFor({ timeout: 9000 }).catch(() => {}); t.conferir('preco-superado: e a resposta dela chega', await conversa(q).getByText(/um zoom e o texto/).count() === 1); await q.context().close()
},
...[[1366, 688], [390, 844], [360, 640], [844, 390]].map(([largura, altura]) => async () => {        // desfazer-duplo: o segundo clique cai no Refazer e não vale
  const p = await t.editor({ rota: LIMPO, largura, altura, dedo: largura < 1000 }), tela = `desfazer-duplo ${largura}`
  await p.evaluate(async () => { const { apiDestaq: a } = await import('/src/api/destaq.ts'); window.__v = []; for (const k of ['desfazer', 'refazer']) { const f = a[k]; a[k] = (...x) => { window.__v.push(k); return f(...x) } } })
  const chamou = async () => { await p.waitForTimeout(700); return p.evaluate(() => window.__v.splice(0).join()) }
  const duplo = async (b, ms) => { await p.waitForTimeout(550); await b.scrollIntoViewIfNeeded(); const r = await b.boundingBox(), x = r.x + r.width / 2, y = r.y + r.height / 2; await p.mouse.click(x, y); await p.waitForTimeout(ms); await p.mouse.click(x, y); return chamou() }
  await pedir(p, 'escreve OI aqui'); const l = []
  for (const ms of [80, 200, 400]) { l.push(await duplo(botao(p, 'Desfazer'), ms), await duplo(botao(p, 'Refazer'), ms)) }
  t.conferir(`${tela}: no cartão, cada clique duplo vale um`, l.join(' ') === 'desfazer refazer desfazer refazer desfazer refazer', l.join(' '))
  if (largura < 1280) await p.locator('#dc-aba-pedidos').click(); const lista = p.getByRole('list', { name: /O que eu pedi/ }); l.length = 0
  for (const ms of [80, 200, 400]) { l.push(await duplo(lista.getByRole('button', { name: /^Desfazer: / }).first(), ms), await duplo(lista.getByRole('button', { name: /^Refazer: / }).first(), ms)) }
  t.conferir(`${tela}: em Pedidos, cada clique duplo vale um`, l.join(' ') === 'desfazer refazer desfazer refazer desfazer refazer', l.join(' '))
  const b = lista.getByRole('button', { name: /^Desfazer: / }).first(); await b.focus(); await p.keyboard.press('Enter'); await p.waitForTimeout(400); await p.keyboard.press('Enter'); const teclado = await chamou(); t.conferir(`${tela}: pelo teclado, os dois valem`, teclado === 'desfazer,refazer', teclado); await p.context().close()
}),
async () => {        // frase-apagada: Ctrl+Z no campo vazio traz de volta o que a pessoa apagou; sem nada para trazer, vale o projeto
  const p = await t.editor({ rota: LIMPO }), frase = 'quando eu falar cafe bota uma risada', v = () => campo(p).inputValue(), z = async (k = 'Control+z') => { await campo(p).press(k); await p.waitForTimeout(120) }
  const um = () => p.getByRole('list', { name: /O que eu pedi/ }).getByRole('button', { name: /^Desfazer: / }).count()
  await pedir(p, 'escreve UM aqui'); await p.waitForTimeout(300)
  for (const apaga of ['Delete', 'Control+x']) { await campo(p).pressSequentially(frase); await campo(p).press('Control+a'); await campo(p).press(apaga); t.conferir(`frase-apagada (${apaga}): ficou vazio`, await v() === ''); await z(); t.conferir(`frase-apagada (${apaga}): volta inteira, e o vídeo não muda`, await v() === frase && await um() === 1, `${await v()} ${await um()}`); await z('Control+y'); t.conferir(`frase-apagada (${apaga}): Ctrl+Y apaga de novo, só o texto`, await v() === '' && await um() === 1); await z(); await campo(p).press('Control+a'); await campo(p).press('Delete') }
  await pedir(p, 'escreve DOIS aqui'); await p.waitForTimeout(300); const antes = await um(); await campo(p).focus(); await z(); await p.waitForTimeout(300); t.conferir('frase-apagada: mandou, e o Ctrl+Z é do projeto', antes === 2 && await um() === 1, `${antes} -> ${await um()}`); await z('Control+y'); await p.waitForTimeout(300); t.conferir('frase-apagada: e o Ctrl+Y também', await um() === 2, await um())
  await campo(p).pressSequentially('ab'); for (let k = 0; k < 4 && await v(); k++) await z(); t.conferir('frase-apagada: desfez a digitação até o vazio', await v() === '' && await um() === 2, await v()); await z(); await p.waitForTimeout(300); t.conferir('frase-apagada: sem mais texto, o Ctrl+Z é do projeto', await um() === 1, await um()); await p.context().close()
},
async () => {        // ideias-duplo: clique duplo em "Tirar todas as ideias" não põe tudo de volta
  const p = await t.editor({ rota: LIMPO }); await p.getByRole('button', { name: 'Sugerir pra mim' }).click(); const tirar = p.getByRole('button', { name: 'Tirar todas as ideias' }); await tirar.waitFor(); await p.waitForTimeout(600); const r = await tirar.boundingBox(), x = r.x + r.width / 2, y = r.y + r.height / 2
  await p.mouse.click(x, y); await p.waitForTimeout(200); await p.mouse.click(x, y); await p.waitForTimeout(2500); t.conferir('ideias-duplo: continuam fora', await p.getByRole('button', { name: 'Pôr de volta' }).count() === 1 && !(await tirar.count())); await p.context().close()
},
...[[1366, 688], [390, 844]].map(([largura, altura]) => async () => {        // campo-ocupado: "Tentar de novo" não passa por cima do rascunho, e diz por quê
  const p = await t.editor({ rota: LIMPO, largura, altura, dedo: largura < 1000 }), recado = p.getByText('Mande ou apague o que está escrito e toque de novo.'); await pedir(p, 'xablau do nada'); await pedir(p, 'escreve OI aqui'); await campo(p).fill('rascunho meu'); await botao(p, 'Tentar de novo').click(); await ver(`campo-ocupado ${largura}: explica`, recado); t.conferir(`campo-ocupado ${largura}: o rascunho fica`, await campo(p).inputValue() === 'rascunho meu'); await t.foto(p, `campo-ocupado-${largura}`)
  await campo(p).fill(''); await p.waitForTimeout(100); t.conferir(`campo-ocupado ${largura}: apagou, o recado sai`, !(await recado.count())); await botao(p, 'Tentar de novo').click(); await p.waitForTimeout(150); t.conferir(`campo-ocupado ${largura}: e a frase volta`, await campo(p).inputValue() === 'xablau do nada'); await p.context().close()
}),
// ---- fechou-na-ia: o app fechou enquanto a IA lia. A mensagem inteira, nada guardado, e pedir de novo é outro pedido, com o preço antes
...[
  ['no cartão', 'cai', async (p) => { await botao(p, 'Tentar de novo').click(); await botao(p, 'Pedir').click() }], ['já com o número', '', async () => {}], ['recarregou', 'cai', recarrega], ['saiu e voltou', 'cai', async (p) => { await saiEVolta(p) }],
  // o aviso que entrou sozinho na conversa tem o botão "Pedir à IA": o pedido que sai dele também passa por tudo isso
  ['do botão da conversa, e recarregou outra vez', 'cai', async (p, FIM) => { await recarrega(p); await conversa(p).getByText(FIM).waitFor({ timeout: 9000 }); await cai(p, 1); await p.evaluate(() => { window.__destaq.fecharNaIA = true }); await botao(p, 'Pedir à IA').click(); await botao(p, 'Pedir').click(); await botao(p, 'Tentar de novo').waitFor(); await recarrega(p) }, 2],
].map(([nome, perde, f, perdidos = 1]) => async () => {
  const FIM = 'O app fechou enquanto a IA lia este pedido, e a resposta se perdeu. Ele pode ter sido cobrado. Se ainda quiser, peça de novo.', NAO = 'não cobra outra vez'
  const p = await t.editor({ rota: '/destaq-cut/exemplo?cenario=destaq-limpo&guardar=1' }), la = () => p.evaluate(() => ({ uids: JSON.parse(localStorage['destaq-mock-ia'] ?? '[[]]')[0].map(([, x]) => x.uid), guardado: Object.keys(localStorage).filter((k) => k.includes('destaq-ia:')).length }))
  if (perde) await cai(p, 1); await p.evaluate(() => { window.__destaq.fecharNaIA = true }); await pedirIA(p, false); if (perde) await conversa(p).getByText(NAO).waitFor(); await f(p, FIM)
  await conversa(p).getByText(FIM).waitFor({ timeout: 9000 }).catch(() => {}); await p.waitForTimeout(1300); let x = await la(); await t.foto(p, `fechou-na-ia-${nome.slice(0, 9).replace(/ /g, '-')}`)
  t.conferir(`fechou-na-ia (${nome}): a mensagem inteira, uma vez, sem prometer que não cobra`, await conversa(p).getByText(FIM).count() === 1 && await conversa(p).getByText(FIM).isVisible() && !(await conversa(p).getByText(NAO).count()) && !(await esperaIA(p).getByText('A IA está lendo').count()))
  t.conferir(`fechou-na-ia (${nome}): nada fica guardado, e nada foi cobrado de novo`, !x.guardado && x.uids.length === perdidos, JSON.stringify(x))
  await conversa(p).getByRole('button', { name: /^(Tentar de novo|Pedir à IA)$/ }).last().click(); await ver(`fechou-na-ia (${nome}): o preço vem antes`, conversa(p).getByText('Custa menos de 1 centavo.')); t.conferir(`fechou-na-ia (${nome}): ver o preço não pede`, (await la()).uids.length === perdidos)
  await botao(p, 'Pedir').click(); await botao(p, 'Aplicar').waitFor({ timeout: 9000 }).catch(() => {}); x = await la(); t.conferir(`fechou-na-ia (${nome}): pedir de novo é outro pedido, e a resposta chega`, x.uids.length === perdidos + 1 && new Set(x.uids).size === x.uids.length && await botao(p, 'Aplicar').count() === 1, JSON.stringify(x)); await p.context().close()
}),
]
await emParalelo(BLOCOS.filter((f, k) => (!so || so.some((x) => f.toString().includes(x))) && k % de === parte - 1), 6)
await t.fim()

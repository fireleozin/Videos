// O modo de exemplo responde como o contrato manda (rotas, pendências, IA, celular, base em partes). As telas são testadas
// em cima dele: se ele sair do combinado, elas também saem. Uso: node testes/destaq/exemplo.mjs
import { emParalelo, iniciar } from './comum.mjs'
const t = await iniciar('exemplo')
const pagina = async (cenario) => {
  const p = await t.pagina({ rota: `/destaq-cut?${cenario}` })
  await p.evaluate(async () => { window.A = (await import('/src/api/destaq.ts')).apiDestaq; await A.listar(); window.__destaq.atraso = 5; window.uid = () => 'u' + Math.random(); window.op = (ops) => A.ops('exemplo', { uid: uid(), rev_base: 0, por: 'mao', grupo: null, ops }); window.chat = (frase, agulha = { video: 'V1', s: 5 }) => A.chat('exemplo', { uid: uid(), frase, agulha, selecionado: null }) })
  return p
}
const J = JSON.stringify
await emParalelo([
async () => {
  const p = await pagina('cenario=destaq-limpo')
  let r = await p.evaluate(async () => {
    const a = await chat('quando eu falar'), b = await op([{ op: 'texto.inserir', video: 'V1', inicio: 3, texto: 'DEPOIS' }]), q = await A.responder('exemplo', a.pendencia, 'texto', 'trezentos conto coloca R$ 300', uid()), c = await A.responder('exemplo', q.pendencia, 'o1', '', uid())
    const d = await A.desfazer('exemplo', null, uid())
    return { mesma: q.pendencia === a.pendencia && q.resposta.tipo === 'escolher', n: a.projeto.pedidos.at(-1).n, pend: a.pendencia, g: a.resposta.guardado, c: c.resposta, cp: c.pendencia, feito: c.projeto.pedidos.map((x) => [x.n, x.estado]), b: b.pedido.n, desfez: d.pedido.n, vez: 'vez' in d.projeto.pedidos[0], textos: d.projeto.itens.map((i) => i.texto) }
  })
  t.conferir('resposta da pendência entra com o mesmo número', r.mesma && r.c.tipo === 'aplicado' && r.c.pedido === r.n && r.cp === null && J(r.feito) === J([[r.n, 'aplicado'], [r.b, 'aplicado']]), J(r))
  t.conferir('guardado no formato do contrato', r.g.frase === 'quando eu falar' && r.g.agulha.s === 5 && r.g.selecionado === null, J(r.g))
  t.conferir('Ctrl+Z desfaz o que entrou por último, não o de número maior', r.desfez === r.n && !r.vez && J(r.textos) === J(['DEPOIS']), J(r))
  r = await p.evaluate(async () => { const x = await chat('dá um zoom aqui e bota uma risada aqui'); return { partes: x.resposta.partes, pend: x.projeto.pendencias.map((y) => y.id), peds: x.projeto.pedidos.map((y) => y.n) } })
  t.conferir('varios: cada parte com o seu pedido ou a sua pendência', r.peds.includes(r.partes[0].pedido) && r.pend.includes(r.partes[1].pendencia), J(r.partes.map((x) => [x.tipo, x.pedido, x.pendencia])))
  r = await p.evaluate(async () => { const x = await chat('muda a cor da legenda'); return x.resposta.opcoes })
  t.conferir('opções de cor', r.every((x) => /^#[0-9A-F]{6}$/.test(x.cor)), J(r.map((x) => x.cor)))
  r = await p.evaluate(async () => {
    const c = { frase: 'faz algo bonito', agulha: { video: 'V1', s: 5 }, selecionado: null }
    let falta = null
    try { await A.iaPedir('exemplo', { ...c, uid: 'x1' }) } catch (e) { falta = { status: e.status, usd: e.estimativa?.usd, nome: e.constructor.name } }
    await A.iaEstimar('exemplo', c)
    const a = await A.iaPedir('exemplo', { ...c, uid: 'x1' }), b = await A.iaPedir('exemplo', { ...c, uid: 'x1' })
    await new Promise((ok) => setTimeout(ok, 2700))
    return { falta, a, b, r: await A.iaVer(a.pedido) }
  })
  t.conferir('IA sem ter visto o custo: 428 com a estimativa', r.falta?.status === 428 && r.falta.usd > 0, J(r.falta))
  t.conferir('IA: mesmo uid, mesmo pedido; resposta com linhas e avisos', r.a.pedido === r.b.pedido && r.r.resposta.linhas.length === 2 && r.r.resposta.avisos.length === 1 && !!r.r.pendencia, J(r.r).slice(0, 300))
  await p.context().close()
},
async () => {
  const p = await pagina('cenario=destaq-limpo')
  let r = await p.evaluate(async () => {
    const antes = (await A.abrir('exemplo')).projeto, x = await A.acrescentarVideos('exemplo', { arquivos: ['D:\\a\\novo.mp4'], links: [], antes_de: 't2' }), e = await A.estado('exemplo', 0)
    const y = await op([{ op: 'texto.inserir', video: 'V4', inicio: 1, texto: 'NOVO' }])
    return { rev: x.rev - antes.rev, trechos: x.projeto.trechos.map((t) => [t.id, t.video]), prep: e.preparo.V4.base.estado, rec: y.recusadas.length, arq: await A.arquivo('exemplo', { caminho: 'D:\\Memes\\buzina.mp3' }), midia: (await A.escolherVideos(false, 'midia')).arquivos.map((q) => q.nome), dit: await A.ditado(new Blob(['x'])) }
  })
  t.conferir('mais um vídeo entra antes do pedaço e começa a preparar', r.rev === 1 && J(r.trechos) === J([['t1', 'V1'], ['t4', 'V4'], ['t2', 'V2'], ['t3', 'V3']]) && r.prep !== 'ok' && r.rec === 0, J(r.trechos) + r.prep)
  t.conferir('arquivo da pessoa, janela de mídia e ditado', r.arq.origem === 'arquivo' && r.arq.midia === 'som' && r.midia.includes('buzina.mp3') && !!r.dit.texto && r.dit.aviso === null, J(r.arq).slice(0, 120))
  r = await p.evaluate(async () => {
    const c = await A.celular.abrir(), v = []
    for (const ms of [0, 3000, 3600]) { await new Promise((ok) => setTimeout(ok, ms)); v.push(await A.celular.ver(c.id)) }
    await A.celular.fechar(c.id)
    return { c, v, fim: await A.celular.ver(c.id) }
  })
  t.conferir('celular: QR, espera, recebe, chegou, fecha', r.c.qr.startsWith('data:image/') && r.c.expira_em === 900 && r.v[0].estado === 'esperando' && !r.v[0].arquivos.length && r.v[1].estado === 'recebendo' && r.v[1].arquivos.some((x) => x.caminho === null) && r.v[2].arquivos.length === 2 && r.v[2].arquivos.every((x) => x.caminho && x.recebido === x.tamanho) && r.fim.estado === 'parado', J(r.v.map((x) => [x.estado, x.arquivos.map((y) => !!y.caminho)])))
  await p.context().close()
},
async () => {        // a fala chega: mesmo cartão, mesmo número
  const p = await pagina('cenario=destaq-preparando')
  const a = await p.evaluate(async () => { const x = await chat('quando eu falar trezentos dá um zoom'); return { t: x.resposta.tipo, pend: x.pendencia, ped: x.projeto.pedidos.at(-1) } })
  t.conferir('sem a fala: espera', a.t === 'esperando' && a.ped.estado === 'esperando' && a.ped.ligado === false, J(a))
  await p.evaluate(async () => { for (let k = 0; k < 60; k++) { if ((await A.estado('exemplo', 0)).projeto.pendencias[0]?.resposta.tipo !== 'esperando') return; await new Promise((ok) => setTimeout(ok, 1000)) } })
  const b = await p.evaluate(async () => { const x = (await A.estado('exemplo', 0)).projeto; return { pend: x.pendencias.map((y) => [y.id, y.n, y.resposta.tipo]), ped: x.pedidos.map((y) => [y.n, y.estado]) } })
  t.conferir('a fala chegou: outra pergunta na mesma pendência', J(b.pend) === J([[a.pend, a.ped.n, 'escolher']]) && J(b.ped) === J([[a.ped.n, 'pendente']]), J(b))
  await p.context().close()
},
async () => {        // base como no app: só partes
  let p = await pagina('midia=/teste-midia/&cenario=destaq-limpo')
  let r = await p.evaluate(async () => { const a = (await A.estado('exemplo', 0)).preparo.V1; await op([{ op: 'placa.ignorar', video: 'V1', s: 70, ponto_no_quadro: { x: 0.5, y: 0.5 } }]); return { a, b: (await A.estado('exemplo', 0)).preparo.V1 } })
  t.conferir('base em partes de 60 s, sem url, com a voz à parte', r.a.base.url === null && J(r.a.base.partes.map((x) => [x.de, x.ate])) === J([[0, 60], [60, 82]]) && r.a.som.url.endsWith('V1.m4a'), J(r.a.base))
  t.conferir('"Não é placa" troca o endereço só daquela parte', r.a.base.partes[0].url === r.b.base.partes[0].url && r.a.base.partes[1].url !== r.b.base.partes[1].url, r.b.base.partes[1].url)
  await p.context().close()
  p = await pagina('midia=/teste-midia/&base=inteira&cenario=destaq-limpo')
  r = await p.evaluate(async () => (await A.estado('exemplo', 0)).preparo.V1.base)
  t.conferir('?base=inteira mantém o arquivo só', r.url.endsWith('V1-base.mp4') && !r.partes.length, J(r)); await p.context().close()
  p = await pagina('cenario=destaq-longo'); r = await p.evaluate(async () => (await A.estado('exemplo', 0)).preparo.V1.tira)
  t.conferir('tira de vídeo comprido em várias linhas', r.colunas === 40 && r.n === 150, J([r.colunas, r.n])); await p.context().close()
},
], 4)
await t.fim()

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
    return { rev: x.rev - antes.rev, trechos: x.projeto.trechos.map((t) => [t.id, t.video]), prep: e.preparo.V4.base.estado, rec: y.recusadas.length, ped: x.pedido?.resumo, sem: (await A.desfazer('exemplo', x.pedido.n, uid())).projeto.trechos.some((t) => t.video === 'V4'), arq: await A.arquivo('exemplo', { caminho: 'D:\\Memes\\buzina.mp3' }), midia: (await A.escolherVideos(false, 'midia')).arquivos.map((q) => q.nome), dit: await A.ditado(new Blob(['x'])) }
  })
  t.conferir('mais um vídeo entra antes do pedaço e começa a preparar', r.rev === 1 && J(r.trechos) === J([['t1', 'V1'], ['t4', 'V4'], ['t2', 'V2'], ['t3', 'V3']]) && r.prep !== 'ok' && r.rec === 0 && /Trouxe/.test(r.ped) && !r.sem, J(r.trechos) + r.prep)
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
async () => {        // o que a 1.0 acrescentou às respostas
  const p = await pagina('cenario=destaq-limpo')
  let r = await p.evaluate(async () => {
    const { montarEdl } = await import('/src/lib/destaq/edl.ts'), fala = await A.fala('exemplo'), a = await A.abrir('exemplo')
    const x = await op([{ op: 'fala.riscar', video: 'V1', inicio: 10, fim: 10.6, texto: 'x' }, { op: 'midia.inserir', video: 'V1', inicio: 20, origem: 'pronto', ref: 'fumaca', midia: 'imagem', nome: 'Fumaça' }])
    await new Promise((ok) => setTimeout(ok, x.voltar_em_s * 1000))
    const y = await A.estado('exemplo', x.projeto.rev), c = await chat('muda a cor da legenda'), z = await A.estado('exemplo', y.rev + 99), { pausas, ...daTela } = montarEdl(y.projeto, { fala })
    return { fps: a.projeto.fps, tempo: [a, x, y, c, z].map((q) => q.tempo?.total_final), igual: JSON.stringify(daTela) === JSON.stringify(y.tempo), vazio: (await A.estado('exemplo', z.rev)).tempo, volta: x.voltar_em_s, antes: x.projeto.riscos[0].emenda ?? null, depois: y.projeto.riscos[0].emenda, item: y.projeto.itens[0] }
  })
  t.conferir('tempo ao lado do projeto, igual à conta da tela', r.fps === 30 && r.tempo.every((x) => x > 0) && r.igual && r.vazio === undefined, J([r.tempo, r.igual]))
  t.conferir('voltar_em_s: a emenda e o lugar do meme chegam depois', r.volta > 0 && r.antes === null && r.depois.length === 2 && r.item.pos.modo === 'auto' && r.item.pos.x_pct > 0 && r.item.pos.larg_pct > 0, J([r.volta, r.depois, r.item.pos]))
  t.conferir('modo e tela cheia do efeito pronto', r.item.modo === 'screen' && r.item.tela_cheia === true)
  r = await p.evaluate(async () => {
    const q = { x: 0.1, y: 0.2, w: 0.3, h: 0.1 }, a = await op([{ op: 'desfoque.inserir', video: 'V1', inicio: 1, fim: 3, motivo: 'tela', area_no_quadro: q }, { op: 'dado.ignorar', video: 'V1', inicio: 5, fim: 6 }])
    const antes = a.projeto.pedidos.filter((x) => x.estado === 'aplicado').length, d = await chat('desfaz os 2'), e = d.resposta.botoes[0]
    window.__destaq.ocupado = 2
    const cod = []
    for (let k = 0; k < 3; k++) cod.push(await A.abrir('exemplo').then(() => 200, (x) => [x.status, x.message]))
    return { d: a.projeto.desfoques[0], b: a.projeto.dados_ignorados, antes, e, cod }
  })
  t.conferir('borrão desenhado na prévia e "não é dado"', J(r.d.quadro) === J({ x: 0.1, y: 0.2, w: 0.3, h: 0.1 }) && r.d.w > 0 && r.b.length === 1, J([r.d, r.b]))
  t.conferir('Desfazer os 2 traz `quantos`', r.e.id === 'desfazer' && r.e.quantos === 2, J(r.e))
  t.conferir('ocupado: 503 com frase, n vezes', r.cod[0][0] === 503 && /ocupado/.test(r.cod[0][1]) && r.cod[1][0] === 503 && r.cod[2] === 200, J(r.cod))
  r = await p.evaluate(async () => {
    for (let k = 0; k < 4; k++) await op([{ op: 'texto.inserir', video: 'V1', inicio: 30 + k * 3, texto: 'T' + k }])
    const c = await chat('desfaz os 4'), a = await A.responder('exemplo', c.pendencia, 'aplicar', '', uid())
    return { t: c.resposta.tipo, ops: c.resposta.ops, textos: a.projeto.itens.filter((i) => i.tipo === 'texto').length }
  })
  t.conferir('mais de 3: pergunta, e "aplicar" desfaz', r.t === 'confirmar' && r.ops === undefined && r.textos === 0, J(r))
  await p.context().close()
},
async () => {        // a fala chega: mesmo cartão, mesmo número
  const p = await pagina('cenario=destaq-preparando')
  const a = await p.evaluate(async () => { const x = await chat('quando eu falar duzentos dá um zoom'); return { t: x.resposta.tipo, pend: x.pendencia, ped: x.projeto.pedidos.at(-1) } })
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

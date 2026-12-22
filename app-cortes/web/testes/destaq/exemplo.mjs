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
  t.conferir('celular: QR, espera, recebe, chegou, fecha', r.c.qr.startsWith('data:image/') && r.c.expira_em === 900 && r.v[0].estado === 'esperando' && !r.v[0].arquivos.length && r.v[1].estado === 'recebendo' && r.v[1].arquivos.some((x) => x.caminho === null) && r.v[2].arquivos.length === 2 && r.v[2].arquivos.every((x) => x.caminho && x.recebido === x.tamanho && /^2026-12-22T\d\d:\d\d:00$/.test(x.gravado_em)) && r.v[2].conectado === true && r.fim.estado === 'parado', J(r.v.map((x) => [x.estado, x.arquivos.map((y) => !!y.caminho)])))
  await p.context().close()
},
async () => {        // gesto de vários passos: um pedido só, que desfaz e refaz inteiro, como no núcleo
  const p = await pagina('cenario=destaq-limpo')
  const r = await p.evaluate(async () => {
    const id = (await op([{ op: 'texto.inserir', video: 'V1', inicio: 0, texto: 'OI' }])).projeto.itens[0].id, por = 'mao'
    const mover = (inicio, grupo = 'g') => A.ops('exemplo', { uid: uid(), rev_base: 0, por, grupo, ops: [{ op: 'item.mover', id, video: 'V1', inicio, fim: inicio + 2 }] }), onde = (x) => x.projeto.itens[0].inicio
    const a = [await mover(1), await mover(2), await mover(5)], n = a[2].pedido.n, d = await A.desfazer('exemplo', n, uid()), f = await A.refazer('exemplo', n, uid())
    await A.desfazer('exemplo', n, uid()); const novo = await mover(7), outro = await A.desfazer('exemplo', null, uid())
    return { juntos: new Set(a.map((x) => x.pedido.n)).size, d: onde(d), f: onde(f), separado: novo.pedido.n !== n, outro: onde(outro) }
  })
  t.conferir('gesto de três passos: um pedido, desfaz e refaz inteiro', J(r) === J({ juntos: 1, d: 0, f: 5, separado: true, outro: 0 }), J(r)); await p.context().close()
},
async () => {        // duas janelas esperando a mesma leitura da IA: uma pergunta só, e aplicar nas duas põe uma vez
  const a = await pagina('cenario=destaq-limpo&guardar=1')
  const pedido = await a.evaluate(async () => { const c = { frase: 'xablau do nada', agulha: { video: 'V1', s: 0 }, selecionado: null }; await A.iaEstimar('exemplo', c); return (await A.iaPedir('exemplo', { ...c, uid: 'j1' })).pedido })
  const b = await t.pagina({ rota: '/destaq-cut?cenario=destaq-limpo&guardar=1', contexto: a.context() }); await b.evaluate(async () => { window.A = (await import('/src/api/destaq.ts')).apiDestaq; await A.listar() }); await b.waitForTimeout(2700)
  const ver = (p) => p.evaluate((x) => A.iaVer(x).then((y) => y.pendencia), pedido), [x, y] = await Promise.all([ver(a), ver(b)])
  const aplicar = (p, k) => p.evaluate(([pend, k]) => A.responder('exemplo', pend, 'aplicar', '', 'ap' + k).then((z) => z.resposta.tipo, (e) => e.status), [k ? y : x, k]), feitas = await Promise.all([aplicar(a, 0), aplicar(b, 1)])
  const proj = await a.evaluate(async () => (await A.abrir('exemplo')).projeto); t.conferir('IA em duas janelas: a mesma pergunta, aplicada uma vez', !!x && x === y && proj.itens.length === 2 && !proj.pendencias.length, J([x, y, feitas, proj.itens.length, proj.pendencias.length]))
  // e o que a segunda janela pede não apaga o que a primeira pediu
  const novos = await Promise.all([a, b].map((p, k) => p.evaluate(async (k) => { const c = { frase: 'outra ' + k, agulha: null, selecionado: null }; await A.iaEstimar('exemplo', c); return (await A.iaPedir('exemplo', { ...c, uid: 'k' + k })).pedido }, k)))
  t.conferir('IA em duas janelas: cada pedido com o seu número', new Set([pedido, ...novos]).size === 3, J(novos)); await a.context().close()
},
async () => {        // o que a 1.0 acrescentou às respostas
  const p = await pagina('cenario=destaq-limpo')
  let r = await p.evaluate(async () => {
    const { montarEdl } = await import('/src/lib/destaq/edl.ts'), fala = await A.fala('exemplo'), a = await A.abrir('exemplo')
    const x = await op([{ op: 'fala.riscar', video: 'V1', inicio: 10, fim: 10.6, texto: 'x' }, { op: 'midia.inserir', video: 'V1', inicio: 20, origem: 'pronto', ref: 'fumaca', midia: 'imagem', nome: 'Fumaça' }])
    await new Promise((ok) => setTimeout(ok, x.voltar_em_s * 1000))
    const y = await A.estado('exemplo', x.projeto.rev), c = await chat('muda a cor da legenda'), z = await A.estado('exemplo', y.rev + 99), { pausas, ...daTela } = montarEdl(y.projeto, { fala })
    return { fps: a.projeto.fps, tempo: [a, x, y, c, z].map((q) => q.tempo?.total_final), igual: JSON.stringify(daTela) === JSON.stringify({ ...y.tempo, marca: undefined }), vazio: (await A.estado('exemplo', z.rev)).tempo, volta: x.voltar_em_s, antes: x.projeto.riscos[0].emenda ?? null, depois: y.projeto.riscos[0].emenda, item: y.projeto.itens[0] }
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
  t.conferir('borrão desenhado na prévia e "não é dado"', J(r.d.quadros) === J([[1, 0.1, 0.2, 0.3, 0.1], [3, 0.1, 0.2, 0.3, 0.1]]) && !r.d.estado && r.d.w > 0 && r.b.length === 1, J([r.d, r.b]))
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
async () => {        // o que a 1.1 acrescentou
  let p = await pagina('cenario=destaq-limpo')
  let r = await p.evaluate(async () => {
    const marcar = () => op([{ op: 'desfoque.inserir', video: 'V1', s: 20, motivo: 'placa', segue: true, area_no_quadro: { x: 0.1, y: 0.2, w: 0.2, h: 0.1 } }]), voltas = []
    const ate = async (x) => { let s = x.voltar_em_s, y; while (s) { voltas.push(s); await new Promise((ok) => setTimeout(ok, s * 1000)); y = await A.estado('exemplo', 0); s = y.voltar_em_s } return y.projeto.desfoques.at(-1) }
    const a = await op([{ op: 'fala.riscar', video: 'V1', inicio: 10, fim: 10.6, texto: 'x' }]).then(marcar), nasceu = a.projeto.desfoques[0], achou = await ate(a)
    window.__destaq.perderAlvo = true
    const perdeu = await ate(await marcar()), g = await A.previsaoDeGerar('exemplo')
    window.__destaq.parada = 'saiu'
    const saiu = await ate(await marcar()), g2 = await A.previsaoDeGerar('exemplo')
    return { nasceu, achou, perdeu, saiu, voltas, avisos: g.avisos, avisos2: g2.avisos }
  })
  t.conferir('borrão que anda: nasce seguindo, com a caixa parada por 3 s', r.nasceu.estado === 'seguindo' && r.nasceu.inicio === 20 && r.nasceu.fim === 23 && r.nasceu.quadros.length === 2, J(r.nasceu))
  t.conferir('e depois estica, com o caminho', r.achou.estado === 'pronto' && r.achou.inicio < 20 && r.achou.fim > 23 && r.achou.quadros.length > 10 && r.achou.quadros.every((q) => q.length === 5), J(r.achou).slice(0, 200))
  t.conferir('ou perde o alvo, e o Gerar avisa', r.perdeu.estado === 'perdeu' && r.avisos.some((x) => /perdeu o alvo/.test(x)), J([r.perdeu.estado, r.avisos]))
  t.conferir('paradas: o ponto e o motivo', J(r.achou.paradas) === '[]' && J(r.perdeu.paradas) === J([{ s: r.perdeu.fim, motivo: 'perdeu' }]) && r.saiu.estado === 'pronto' && J(r.saiu.paradas) === J([{ s: r.saiu.fim, motivo: 'saiu' }]) && r.avisos2.some((x) => /saiu da imagem/.test(x)), J([r.perdeu.paradas, r.saiu.paradas, r.avisos2]))
  t.conferir('voltar_em_s vem no /estado até acabar', r.voltas.length >= 3 && r.voltas.every((x) => x > 0), J(r.voltas))
  r = await p.evaluate(async () => {
    const id = (await A.abrir('exemplo')).projeto.desfoques[0].id, m = (x) => op([{ op: 'desfoque.mudar', id, ...x }]).then((y) => y.projeto.desfoques[0])
    const curto = await m({ fim: 24 }), longo = await m({ fim: 30 }), outro = await op([{ op: 'desfoque.mudar', id, s: 22, area_no_quadro: { x: 0.5, y: 0.5, w: 0.1, h: 0.1 } }])
    await op([{ op: 'placa.ignorar', video: 'V1', inicio: 1, fim: 2, x: 0.1, y: 0.1, w: 0.1, h: 0.1 }, { op: 'dado.ignorar', video: 'V1', inicio: 5, fim: 6 }]); const a = (await A.abrir('exemplo')).projeto
    const v = await op([{ op: 'placa.voltar', id: a.placas_ignoradas[0].id }, { op: 'dado.voltar', id: a.dados_ignorados[0].id }]), volta = await A.desfazer('exemplo', outro.pedido.n, uid())
    const s = await chat('blablabla'), n = await chat('quando eu falar trezelhos dá um zoom'), f = await A.responder('exemplo', n.pendencia, 'o1', '', uid()), leg = await chat('legenda maior')
    return { curto, longo, outro: outro.projeto.desfoques[0], v: [v.recusadas.length, v.projeto.placas_ignoradas.length, v.projeto.dados_ignorados.length], volta: volta.projeto.desfoques.find((x) => x.id === id), s: [s.resposta.tipo, s.pendencia, s.resposta.opcoes], n: [n.resposta.tipo, n.resposta.opcoes], ir: [f.resposta, leg.resposta].map((x) => [x.tipo, x.ir_para]) }
  })
  t.conferir('mudar o borrão: encurta, estica e marca de novo pela rota', r.curto.estado === 'pronto' && r.curto.quadros.length > 10 && r.longo.estado === 'seguindo' && r.longo.quadros.length > 10 && r.outro.x === 0.5 && r.outro.s === 22 && r.outro.quadros.length === 2, J([r.curto, r.longo, r.outro]).slice(0, 300))
  t.conferir('voltar a proteger; desfazer fora de ordem devolve o borrão de antes', J(r.v) === J([0, 0, 0]) && r.volta?.x === 0.1 && r.volta.fim === 30, J([r.v, r.volta]).slice(0, 300))
  t.conferir('não entendi e não achei trazem até 3 caminhos', r.s[0] === 'nao_sei' && r.s[1] === null && r.s[2].length === 3 && r.n[0] === 'nao_achei' && r.n[1].length > 0 && r.n[1].length <= 3 && [...r.s[2], ...r.n[1]].every((o) => o.ops.length), J([r.s, r.n]))
  t.conferir('todo "aplicado" diz para onde ir', r.ir.every(([x, y]) => x === 'aplicado' && !!y?.video && y.s >= 0), J(r.ir))
  r = await p.evaluate(async () => {
    const cod = (x) => x.then(() => 200, (e) => [e.status, e.message]), texto = { uid: 'cheio', rev_base: 0, por: 'mao', grupo: null, ops: [{ op: 'texto.inserir', video: 'V1', inicio: 3, texto: 'UMA VEZ' }] }
    window.__destaq.discoCheio = true
    const a = await cod(A.ops('exemplo', texto)), b = await cod(chat('dá um zoom aqui')), ler = await cod(A.estado('exemplo', 0))
    window.__destaq.discoCheio = false
    await A.ops('exemplo', texto); const x = await A.ops('exemplo', texto)
    return { a, b, ler, n: x.projeto.itens.filter((i) => i.texto === 'UMA VEZ').length }
  })
  t.conferir('disco cheio: 507 nas mudanças, ler continua; depois entra uma vez só', r.a[0] === 507 && /disco está cheio/.test(r.a[1]) && r.b[0] === 507 && r.ler === 200 && r.n === 1, J(r))
  r = await p.evaluate(async () => {
    const a = await chat('cancela isso'), b = await chat('dá um zoom no painel')
    const c = await op([{ op: 'enquadramento.definir', video: 'V1', modo: 'livre', x_pct: 30, y_pct: 50, escala: 2, inicio: 2, fim: 8 }]), antes = c.projeto.enquadramento
    await op([{ op: 'texto.inserir', video: 'V1', inicio: 9, texto: 'Z' }]); const d = await A.desfazer('exemplo', c.pedido.n, uid())
    return { a: a.resposta, b: b.resposta.botoes, antes, resumo: c.pedido.resumo, depois: d.projeto.enquadramento, textos: d.projeto.itens.filter((i) => i.texto === 'Z').length }
  })
  t.conferir('"cancela isso": o app já desfez, com Refazer', r.a.tipo === 'aplicado' && /^Desfiz: /.test(r.a.resumo) && r.a.botoes[0].agora === true && r.a.botoes[1].id === 'refazer' && r.a.botoes[1].n > 0, J(r.a))
  t.conferir('zoom num lugar da imagem traz `mirar`', r.b?.[0].id === 'mirar', J(r.b))
  t.conferir('mover a imagem num pedaço, e desfazer fora de ordem', r.antes.V1.partes.length === 1 && /^Moveu a imagem/.test(r.resumo) && !r.depois.V1 && r.textos === 1, J([r.antes, r.depois, r.resumo]))
  r = await p.evaluate(async () => {
    await op([{ op: 'regra.definir', chave: 'legenda.cor', valor: '#FFD84D' }, { op: 'pausas.definir', jeito: 'acelerar', velocidade: 4 }, { op: 'pausa.mudar', video: 'V1', inicio: 1, fim: 2, jeito: 'manter' }, { op: 'musica.inserir', faixa: 'a.mp3', inteiro: true }, { op: 'musica.inserir', faixa: 'b.mp3', video: 'V1', inicio: 1, fim: 5 }, ...['V1', 'V2', 'V3'].map((video) => ({ op: 'enquadramento.definir', video, modo: 'rosto' }))])
    const { id } = await A.criar({ arquivos: ['D:\\a.mp4', 'D:\\b.mp4'], links: [], nome: 'Igual', formato: 'vertical', canal: '', como: 'exemplo' }), n = (await A.abrir(id)).projeto
    await A.apagar(id); const l = await A.listar(), x = await A.apagados(); await A.restaurar(id); const l2 = await A.listar()
    window.__destaq.falharGerar = true
    const gerar = async (seguro) => { await A.gerar('exemplo', false, null, seguro); for (;;) { const y = (await A.estado('exemplo', 0)).render; if (y.estado !== 'gerando') return y.estado } }
    return { n, l: [l.apagados, l.projetos.some((y) => y.id === id)], x: x.projetos, l2: [l2.apagados, l2.projetos.some((y) => y.id === id)], g: [await gerar(false), await gerar(true)], aq: await A.aquecerDitado() }
  })
  t.conferir('começar igual ao último', r.n.rev === 0 && r.n.regras.some((x) => x.valor === '#FFD84D') && r.n.pausas.jeito === 'acelerar' && !r.n.pausas.excecoes.length && J(r.n.musicas.map((m) => m.faixa)) === J(['a.mp3']) && r.n.enquadramento.V2.modo === 'rosto' && !r.n.pedidos.length, J([r.n.rev, r.n.regras, r.n.pausas, r.n.musicas, r.n.enquadramento]))
  t.conferir('apagados: conta, lista com 30 dias e volta', J([r.l, r.l2]) === J([[1, false], [0, true]]) && r.x[0].dias === 30 && r.x[0].nome === 'Igual' && !!r.x[0].apagado_em, J([r.l, r.x, r.l2]))
  t.conferir('modo seguro termina o que travava; aquecer o ditado', J(r.g) === J(['erro', 'pronto']) && r.aq.ok, J(r.g)); await p.context().close()
  p = await pagina('cenario=destaq-fala-erro')
  r = await p.evaluate(async () => {
    const a = await chat('quando eu falar xablau dá um zoom'), f = (await A.fala('exemplo')).V1, pr = (await A.estado('exemplo', 0)).preparo.V1.fala
    await A.prepararDeNovo('exemplo', 'V1'); const ouvindo = (await A.fala('exemplo')).V1.estado
    await new Promise((ok) => setTimeout(ok, 3200)); const d = (await A.fala('exemplo')).V1, b = await A.responder('exemplo', a.pendencia, 'aqui:V1:5', '', uid())
    return { a: a.resposta, pend: a.pendencia, f, pr, ouvindo, d: [d.estado, d.frases.length > 0], b: b.resposta.tipo }
  })
  t.conferir('fala com erro: diz qual vídeo, e os dois botões funcionam', r.a.tipo === 'nao_achei' && /Não consegui ouvir o GH/.test(r.a.resumo) && J(r.a.botoes.map((x) => x.id)) === J(['aqui', 'ouvir_de_novo']) && !!r.pend && r.f.estado === 'erro' && r.pr.estado === 'erro' && r.ouvindo === 'ouvindo' && J(r.d) === J(['ok', true]) && r.b === 'aplicado', J(r).slice(0, 500)); await p.context().close()
  p = await pagina('cenario=destaq-preparando')
  r = await p.evaluate(async () => { const a = (await A.estado('exemplo', 0, { video: 'V3', s: 3.21 })).preparo; await new Promise((ok) => setTimeout(ok, 3500)); const b = (await A.estado('exemplo', 0)).preparo; return { em: window.__destaq.em, a: [a.V1.falta_s, a.V2.falta_s], b: ['V1', 'V2', 'V3'].map((v) => b[v].falta_s) } })
  t.conferir('preparo: falta_s, e quem está na frente da pessoa passa antes', (r.a[0] === null || r.a[0] > 0) && r.b[0] > 0 && r.b[2] < r.b[1], J(r)); await p.context().close()
  p = await pagina('cenario=destaq-apagados'); r = await p.evaluate(() => A.apagados()); t.conferir('cenário com apagados', J(r.projetos.map((x) => x.dias)) === J([28, 1]), J(r.projetos)); await p.context().close()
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

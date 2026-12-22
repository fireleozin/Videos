// As contas do tempo da tela (src/lib/destaq/edl.ts) contra os casos do Python (tests/dados/destaq/tempo.json) e contra
// casos próprios. Uso: node testes/destaq/tempo.mjs  (Node 22.18 ou mais novo lê TypeScript direto)
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { finalParaMontado, janelaDaMusica, janelaDaNarracao, janelaDoItem, meioPar, palavraDaNarracao, montarEdl, naGrade, paraFinal, paraMontado, paraOrigem, pedacosFinais, cortados } from '../../src/lib/destaq/edl.ts'
import { aplicar, aplicarNaTela, casarIds, comTmp, trocarIds } from '../../src/lib/destaq/ops.ts'

let falhas = 0
const conferir = (nome, certo, detalhe = '') => { if (!certo) falhas++; console.log(`${certo ? 'ok   ' : 'FALHA'} ${nome}${detalhe !== '' ? ' | ' + detalhe : ''}`) }
const perto = (a, b, tol = 1e-4) => (a === null || b === null || a === undefined ? a === b : Math.abs(a - b) <= tol)
const igual = (a, b) => JSON.stringify(a) === JSON.stringify(b)
export const projeto = (x = {}) => ({
  versao: 1, rev: 1, id: 'p', nome: 'x', canal: '', formato: 'vertical', prox: { i: 1, t: 3, r: 1, m: 1, n: 1 },
  videos: [{ id: 'V1', nome: 'a', dur: 20, fps: 30, w: 1080, h: 1920, tem_audio: true }, { id: 'V2', nome: 'b', dur: 10, fps: 30, w: 1080, h: 1920, tem_audio: true }],
  trechos: [{ id: 't1', video: 'V1', inicio: 0, fim: 20 }, { id: 't2', video: 'V2', inicio: 0, fim: 10 }], itens: [], riscos: [],
  pausas: { jeito: 'manter', velocidade: 3, minimo_s: 0.7, excecoes: [] }, volumes: [], musicas: [], legenda: { trocas: [], esconder: [] }, desfoques: [], placas_ignoradas: [], enquadramento: {}, regras: [], pedidos: [], pendencias: [], rev_gerada: null, ...x,
})

conferir('meio para o par', igual([0.5, 1.5, 2.5, 3.5, 2.4, 2.6].map(meioPar), [0, 2, 2, 4, 2, 3]))
conferir('grade de 30 quadros', perto(naGrade(1.016, 30), 1) && perto(naGrade(0.05, 30), 2 / 30))   // 0.05*30 = 1.5 -> 2

let e = montarEdl(projeto())
conferir('limpo', e.total_final === 30 && e.montagem.length === 2 && paraFinal(e, 'V2', 3) === 23)
e = montarEdl(projeto({ riscos: [{ id: 'r1', video: 'V1', inicio: 3, fim: 3.8, texto: 'x', ligado: true }] }))
conferir('riscar tira 0,8 s', perto(e.total_final, 29.2) && paraMontado(e, 'V1', 3.4) === null && perto(paraFinal(e, 'V1', 5), 4.2), e.total_final)
conferir('risco desligado não conta', montarEdl(projeto({ riscos: [{ id: 'r1', video: 'V1', inicio: 3, fim: 3.8, texto: 'x', ligado: false }] })).total_final === 30)
{ const r = (vezes) => montarEdl(projeto({ itens: [{ id: 'i1', faixa: 'efeito', tipo: 'replay', video: 'V1', inicio: 4, fim: 6, velocidade: 1, vezes, ligado: true, por: 'mao' }] })).total_final; conferir('replay 3 vezes soma 3 voltas', perto(r(undefined), 32) && perto(r(3), 36), `${r(undefined)} ${r(3)}`) }
const vel = (o) => ({ id: 'i1', faixa: 'efeito', tipo: 'velocidade', video: 'V1', inicio: 4, fim: 8, velocidade: 2, ligado: true, por: 'mao', ...o })
e = montarEdl(projeto({ itens: [vel()] }))
conferir('2x em 4 s tira 2 s', e.total_final === 28 && perto(paraFinal(e, 'V1', 6), 5) && perto(paraFinal(e, 'V1', 10), 8) && perto(paraOrigem(e, 5).s, 6))
e = montarEdl(projeto({ itens: [vel({ velocidade: 0.5 })] }))
conferir('câmera lenta dobra', e.total_final === 34)
e = montarEdl(projeto({ itens: [vel({ tipo: 'replay', velocidade: 0.5 })] }))
conferir('replay volta e repete', e.total_final === 38 && e.passadas.length === 3 && e.passadas[1].de === 4 && perto(paraOrigem(e, 8.1).s, 4.05) && perto(paraFinal(e, 'V1', 6), 6), JSON.stringify(e.passadas))
conferir('depois do replay', perto(paraFinal(e, 'V1', 9), 17) && perto(finalParaMontado(e, 17), 9))
e = montarEdl(projeto({ itens: [vel({ tipo: 'congelar', inicio: 5, fim: 6.5, acrescenta: true })] }))
conferir('congelar que acrescenta', e.total_final === 31.5 && e.montagem.length === 4 && e.montagem[1].parado === 1.5 && perto(paraFinal(e, 'V1', 7), 8.5), JSON.stringify(e.montagem))
conferir('final → origem: quadro parado, fim e fora do vídeo', perto(paraOrigem(e, 5.7).s, 5) && paraOrigem(e, 31.5).video === 'V2' && perto(paraOrigem(e, 31.5).s, 10) && paraOrigem(e, 31.6) === null && paraOrigem(e, -0.1) === null && paraOrigem(montarEdl(projeto({ trechos: [] })), 0) === null)
const fala = { V1: { estado: 'ok', ate_s: 20, pausas: [], frases: [{ ini: 1, fim: 8, palavras: [[1, 1.4, 'oi', 1], [4, 4.4, 'bora', 1], [4.6, 5, 'mano', 1]] }] } }
e = montarEdl(projeto({ pausas: { jeito: 'cortar', velocidade: 3, minimo_s: 0.7, excecoes: [] } }), { fala })
// saem 0 a 0,8 (antes da fala), 1,55 a 3,8 e 5,15 a 20 (depois dela): o silêncio das pontas também conta
conferir('cortar pausa deixa as folgas', perto(e.total_final, 30 - 0.8 - (3.8 - 1.55) - (20 - 5.15), 0.07) && paraMontado(e, 'V1', 2.5) === null && paraMontado(e, 'V1', 15) === null, e.total_final)
e = montarEdl(projeto({ pausas: { jeito: 'acelerar', velocidade: 3, minimo_s: 0.7, excecoes: [] } }), { fala })
conferir('acelerar pausa', e.passadas.some((p) => p.vel === 3) && e.total_final < 29, e.total_final)
e = montarEdl(projeto({ pausas: { jeito: 'cortar', velocidade: 3, minimo_s: 0.7, excecoes: [{ video: 'V1', inicio: 1.5, fim: 3.8, jeito: 'manter' }] } }), { fala })
conferir('pausa com exceção fica', paraMontado(e, 'V1', 2.5) !== null && paraMontado(e, 'V1', 15) === null, e.total_final)
conferir('pedaços do player somam o total', perto(pedacosFinais(montarEdl(projeto({ itens: [vel(), vel({ id: 'i2', tipo: 'replay', inicio: 12, fim: 14 })] }))).reduce((s, x) => s + x.dur, 0), montarEdl(projeto({ itens: [vel(), vel({ id: 'i2', tipo: 'replay', inicio: 12, fim: 14 })] })).total_final, 0.04))

// mudanças
let r = aplicar(projeto(), [{ op: 'trecho.cortar', video: 'V1', inicio: 5, fim: 9 }], 'mao')
conferir('cortar no meio parte em dois', igual(r.projeto.trechos.map((t) => [t.id, t.inicio, t.fim]), [['t1', 0, 5], ['t3', 9, 20], ['t2', 0, 10]]))
conferir('mostra o cortado', igual(cortados(r.projeto, montarEdl(r.projeto)).map((c) => [c.video, c.inicio, c.fim]), [['V1', 5, 9]]))
let v = aplicar(r.projeto, [{ op: 'trecho.devolver', video: 'V1', inicio: 5, fim: 9 }], 'mao')
conferir('devolver junta de novo', igual(v.projeto.trechos, projeto().trechos), JSON.stringify(v.projeto.trechos))
v = aplicar(projeto(), [{ op: 'trecho.cortar', video: 'V2', inicio: 0, fim: 10 }], 'mao').projeto
conferir('vídeo inteiro cortado volta no lugar', igual(aplicar(v, [{ op: 'trecho.devolver', video: 'V2', inicio: 0, fim: 10 }], 'mao').projeto.trechos.map((t) => t.video), ['V1', 'V2']))
conferir('não deixa cortar tudo', aplicar(v, [{ op: 'trecho.cortar', video: 'V1', inicio: 0, fim: 20 }], 'mao').recusadas.length === 1)
r = aplicar(projeto(), [{ op: 'texto.mudar', id: 'nada', texto: 'x' }, { op: 'texto.inserir', video: 'V1', inicio: 2, texto: 'OI' }], 'mao')
conferir('uma recusada não derruba a outra', r.recusadas.length === 1 && r.projeto.itens.length === 1 && r.projeto.itens[0].id === 'i1')
const tela = aplicar(projeto(), [{ op: 'texto.inserir', video: 'V1', inicio: 2, texto: 'OI' }], 'mao', { provisorio: true }).projeto
conferir('id provisório vira o de verdade', igual(casarIds(projeto(), tela, r.projeto), { [tela.itens[0].id]: 'i1' }))

// id provisório, avisos e projeto como o servidor manda (sem `prox`)
const { prox: _prox, ...semProx } = projeto()
const criar = comTmp([{ op: 'texto.inserir', video: 'V1', inicio: 2, texto: 'OI' }, { op: 'fala.riscar', video: 'V1', inicio: 6, fim: 7 }], 'm-1')
const t1 = aplicar(semProx, criar, 'mao', { provisorio: true, semente: 'm-1' }).projeto
conferir('sem prox: o id da tela é o tmp mandado', t1.itens[0].id === criar[0].tmp && t1.riscos[0].id.startsWith('tmp-') && criar[1].tmp === undefined, t1.itens[0].id)
conferir('refeita sobre outra base, os mesmos ids', igual(aplicar({ ...semProx, nome: 'y' }, criar, 'mao', { provisorio: true, semente: 'm-1' }).projeto.riscos, t1.riscos))
conferir('mudar pelo tmp na tela', aplicarNaTela(t1, [{ op: 'item.mover', id: criar[0].tmp, inicio: 9 }]).projeto.itens[0].inicio === 9)
const s1 = aplicar(projeto(), criar, 'mao')
conferir('mudar pelo tmp depois que virou i1', aplicar(s1.projeto, [{ op: 'item.mover', id: criar[0].tmp, inicio: 9 }], 'mao').projeto.itens[0].inicio === 9)
const outra = aplicar(s1.projeto, [{ op: 'texto.inserir', video: 'V1', inicio: 12, texto: 'DE OUTRA JANELA' }], 'mao').projeto
conferir('casar ids com outra janela no meio', igual(casarIds(semProx, t1, outra, s1.alvos), { [criar[0].tmp]: 'i1', [t1.riscos[0].id]: 'r1' }))
conferir('trocar ids não mexe no tmp', igual(trocarIds([{ op: 'item.copiar', id: 'tmp-a', tmp: 'tmp-a' }], { 'tmp-a': 'i1' }), [{ op: 'item.copiar', id: 'i1', tmp: 'tmp-a' }]))
r = aplicar(projeto(), [{ op: 'efeito.inserir', tipo: 'tremor', video: 'V1', inicio: 2, fim: 12 }], 'mao')
conferir('passou do máximo: fica nele e avisa', r.projeto.itens[0].fim === 5 && igual(r.avisos, [{ i: 0, texto: 'Tremor vai até 3 segundos.' }]))
{ const p = projeto(), q = aplicarNaTela(p, [{ op: 'texto.inserir', video: 'V1', inicio: 2, texto: 'A' }]).projeto; conferir('o que não mudou continua o mesmo objeto', q.trechos === p.trechos && q.musicas === p.musicas && q.legenda === p.legenda && q.pausas === p.pausas && !p.itens.length) }

{ const p = projeto(), q = aplicarNaTela(p, [{ op: 'placa.ignorar', video: 'V1', s: 3, ponto_no_quadro: { x: 0.4, y: 0.6 } }]); conferir('placa apontada na imagem: a tela não muda nem recusa', !q.recusadas.length && !q.alvos.length && q.projeto.placas_ignoradas === p.placas_ignoradas) }
{ const p = projeto(), q = aplicarNaTela(p, [{ op: 'desfoque.inserir', video: 'V1', s: 3, segue: true, motivo: 'placa', area_no_quadro: { x: 0.4, y: 0.6, w: 0.1, h: 0.1 } }]); conferir('borrão marcado na imagem: a tela não muda nem recusa', !q.recusadas.length && !q.alvos.length && q.projeto.desfoques === p.desfoques) }
{ // mudar um borrão na tela: `quadros` é do lugar de antes, e a área apontada no quadro só o servidor resolve
  const d = { id: 'd1', video: 'V1', inicio: 2, fim: 8, x: 0.1, y: 0.1, w: 0.2, h: 0.2, motivo: 'placa', s: 4, segue: true, estado: 'pronto', quadros: [[2, 0.1, 0.1, 0.2, 0.2]] }, p = projeto({ desfoques: [d] })
  const m = (x) => aplicarNaTela(p, [{ op: 'desfoque.mudar', id: 'd1', ...x }]).projeto.desfoques[0]
  conferir('mudar o borrão: encurtar guarda, esticar segue, outra área esquece o caminho', m({ fim: 6 }).estado === 'pronto' && m({ fim: 6 }).quadros === d.quadros && m({ fim: 9 }).estado === 'seguindo' && !!m({ fim: 9 }).quadros && m({ x: 0.3 }).estado === 'seguindo' && !m({ x: 0.3 }).quadros && !('s' in m({ segue: false })) && d.fim === 8)
  const q = aplicarNaTela(p, [{ op: 'desfoque.mudar', id: 'd1', s: 5, area_no_quadro: { x: 0.4, y: 0.6, w: 0.1, h: 0.1 } }]); conferir('borrão marcado de novo na imagem: a tela não muda nem recusa', !q.recusadas.length && q.projeto.desfoques === p.desfoques)
}
{ // pedaços de enquadramento: o projeto de entrada fica como era, e só o vídeo mexido muda de objeto
  const mover = (inicio, fim) => ({ op: 'enquadramento.definir', video: 'V1', modo: 'livre', x_pct: 30, y_pct: 50, escala: 2, inicio, fim })
  const p = projeto({ enquadramento: { V2: { modo: 'rosto' } } }), a = aplicarNaTela(p, [mover(2, 9)]).projeto, antes = JSON.stringify(a), b = aplicarNaTela(a, [mover(4, 6)]).projeto
  conferir('mover a imagem: o novo apara o de antes, sem mexer na entrada', igual(b.enquadramento.V1.partes.map((x) => [x.inicio, x.fim]), [[2, 4], [6, 9], [4, 6]]) && JSON.stringify(a) === antes && !p.enquadramento.V1 && b.enquadramento.V2 === p.enquadramento.V2, JSON.stringify(b.enquadramento.V1.partes))
  const doServidor = aplicar(p, [mover(2, 9)], 'mao').projeto
  conferir('mover a imagem: casa o id', igual(casarIds(p, a, doServidor), { [a.enquadramento.V1.partes[0].id]: 'q1' }))
}

// onde cada coisa aparece
e = montarEdl(projeto({ trechos: [{ id: 't1', video: 'V1', inicio: 0, fim: 20 }, { id: 't2', video: 'V2', inicio: 2, fim: 10 }, { id: 't3', video: 'V1', inicio: 0, fim: 5, copia: 1 }] }))
const jan = (a, b) => (a === null || b === null ? a === b : perto(a[0], b[0], 0.01) && perto(a[1], b[1], 0.01))
const musica = { id: 'm1', faixa: 'x', nome: '', comeco: 0, volume: 'medio', ajuste: 0, ligado: true }
conferir('inteiro: do começo ao fim', jan(janelaDaMusica(e, { ...musica, inteiro: true }), [0, 33]) && jan(janelaDoItem(e, { ...vel({ tipo: 'texto' }), inteiro: true }), [0, 33]))
conferir('pedaço do item cortado não aparece', janelaDoItem(e, vel({ tipo: 'texto', trecho: '-' })) === null)
conferir('item na cópia', jan(janelaDoItem(e, vel({ tipo: 'texto', inicio: 1, fim: 3, trecho: 't3' })), [29, 31]))
conferir('música que passa para outro vídeo', jan(janelaDaMusica(e, { ...musica, video: 'V1', inicio: 15, video_fim: 'V2', fim: 6 }), [15, 24]))
{ const x = montarEdl(projeto({ itens: [vel({ tipo: 'continua', inicio: 5, fim: 8 })] })); conferir('"to be continued" põe 3 s e a janela dele é o quadro parado', x.total_final === 33 && jan(janelaDoItem(x, vel({ tipo: 'continua', inicio: 5, fim: 8 })), [5, 8]) && perto(paraFinal(x, 'V1', 6), 9)) }
conferir('música sem lugar não quebra', janelaDaMusica(e, musica) === null)
conferir('narração sem nada acelerado', jan(janelaDaNarracao(e, { linha: 18, dur: 4 }), [18, 22]) && jan(janelaDoItem(e, vel({ tipo: 'midia', linha: 31, dur: 9 })), [31, 33]))

{ // a narração toca sempre em velocidade normal
  const nar = (o) => vel({ id: 'n1', faixa: 'midia', tipo: 'midia', midia: 'som', papel: 'narracao', inicio: 0, fim: 6, dur: 6, comeco: 0, ...o })
  const fala = { V1: { estado: 'ok', ate_s: 20, pausas: [], frases: [{ ini: 1, fim: 12, palavras: [[1, 1.4, 'oi', 1], [11, 11.4, 'bora', 1], [11.5, 12, 'lá', 1]] }] } }
  let x = montarEdl(projeto({ pausas: { jeito: 'acelerar', velocidade: 3, minimo_s: 0.7, excecoes: [] } }), { fala })
  // a pausa vai de ~1,55 a 10,8 no montado, a 3x
  const ini = 0.8 / 3 + (46 / 30 - 0.8) + (4 - 46 / 30) / 3        // 1,55 s cai no quadro 46; o silêncio do começo (0 a 0,8) também acelera
  conferir('narração sobre pausa acelerada: começa no ponto e dura a gravação', jan(janelaDoItem(x, nar({ linha: 4 })), [ini, ini + 6]) && jan(janelaDaNarracao(x, nar({ linha: 4 })), [ini, ini + 6]), JSON.stringify(janelaDoItem(x, nar({ linha: 4 }))))
  conferir('palavra da narração, com o começo pulado', perto(palavraDaNarracao(x, nar({ linha: 4, comeco: 1 }), 3), ini + 2, 0.02) && palavraDaNarracao(x, nar({ linha: 4, comeco: 1 }), 0.5) === null && palavraDaNarracao(x, nar({ linha: 4 }), 6.5) === null)
  x = montarEdl(projeto({ itens: [vel({ tipo: 'replay', velocidade: 0.5 })] }))      // 4 a 8 passa de novo, a 0,5x: 8 s a mais
  conferir('narração sobre replay: não repete nem estica', jan(janelaDoItem(x, nar({ linha: 6 })), [6, 12]) && jan(janelaDoItem(x, nar({ linha: 9 })), [17, 23]) && jan(janelaDoItem(x, nar({ linha: 29 })), [37, 38]), JSON.stringify([6, 9, 29].map((linha) => janelaDoItem(x, nar({ linha })))))
}

// os mesmos casos do Python
// DADOS=/pasta confere com os casos de outra branch
const dados = process.env.DADOS || path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../../tests/dados/destaq')
const ler = (n) => (fs.existsSync(path.join(dados, n)) ? JSON.parse(fs.readFileSync(path.join(dados, n), 'utf8')) : null)
const casos = ler('tempo.json')
if (casos && !casos.some((c) => c.volta)) console.log('--    tempo.json ainda sem `volta`: a volta fica conferida só nos casos daqui')
if (!casos) console.log('--    tempo.json ainda não chegou (equipe motor)')
for (const c of casos ?? []) {
  const k = c.corte
  const p = projeto({ videos: Object.entries(c.infos).map(([id, i]) => ({ id, nome: id, tem_audio: true, ...i })), trechos: k.trechos.map((t, i) => ({ id: `t${i + 1}`, ...t })), itens: (k.edicoes ?? []).map((x, i) => ({ id: `i${i}`, ligado: true, ...x })), riscos: (k.riscos ?? []).map((x) => ({ ligado: true, ...x })), pausas: { jeito: 'manter', velocidade: 3, minimo_s: 0.7, excecoes: [], ...(k.pausas_regra ?? {}) } })
  const f = Object.fromEntries(Object.entries(c.falas ?? {}).map(([id, ps]) => [id, { estado: c.infos[id]?.ouvido === undefined ? 'ok' : 'ouvindo', ate_s: c.infos[id]?.ouvido ?? 1e9, pausas: [], frases: ps.length ? [{ ini: ps[0][0], fim: ps[ps.length - 1][1], palavras: ps }] : [] }]))
  const m = montarEdl({ ...p, fps: c.fps }, { fala: f })
  const w = c.esperado
  const lista = (a, b, cs) => a.length === b.length && a.every((x, i) => cs.every((q) => (typeof b[i][q] === 'number' ? perto(x[q], b[i][q], 1e-6) : (x[q] ?? null) === (b[i][q] ?? null))))
  conferir(`tempo: ${c.nome}`, lista(m.montagem, w.montagem, ['trecho', 'video', 'ini', 'fim', 'em', 'parado']) && lista(m.passadas, w.passadas, ['de', 'ate', 'vel', 'em']) && perto(m.total_montado, w.total_montado, 1e-6) && perto(m.total_final, w.total_final, 1e-6)
    && (c.pontos ?? []).every((x) => perto(paraMontado(m, x.video, x.s, x.trecho), x.montado, 1e-6) && (x.montado === null || perto(paraFinal(m, x.video, x.s, x.trecho), x.final, 1e-6)))
    && (c.volta ?? []).every((x) => { const o = paraOrigem(m, x.final); return x.video ? !!o && o.video === x.video && perto(o.s, x.s, 1e-3) && (!x.trecho || o.trecho === x.trecho) : o === null }), process.env.DETALHE ? JSON.stringify({ tem: { montagem: m.montagem, passadas: m.passadas, f: m.total_final }, quer: w }) : '')
}
const deOps = ler('ops.json')
if (!deOps) console.log('--    ops.json ainda não chegou (núcleo)')
// chave por chave, na ordem das listas; some só o que é nulo. O que o caso não diz que mudou tem de estar como antes.
const semNulos = (x) => (Array.isArray(x) ? x.map(semNulos) : x && typeof x === 'object' ? Object.fromEntries(Object.entries(x).filter(([, y]) => y !== null && y !== undefined).map(([k, y]) => [k, semNulos(y)])) : x)
const INTERNOS = new Set(['prox', 'tmps', 'rev', 'pedidos'])
let certos = 0
for (const c of deOps ?? []) {
  const antes = JSON.stringify(c.antes)
  const s = aplicar(c.antes, c.ops, 'mao')
  const dif = [...new Set([...Object.keys(c.antes), ...Object.keys(c.depois), ...Object.keys(s.projeto)])].filter((q) => !INTERNOS.has(q))
    .filter((q) => !igual(ordenar(semNulos(s.projeto[q])), ordenar(semNulos(q in c.depois ? c.depois[q] : c.antes[q]))))
  const rec = igual(s.recusadas.map((x) => x.i), c.recusadas), intacto = JSON.stringify(c.antes) === antes
  if (!dif.length && rec && intacto) certos++
  conferir(`mudança: ${c.nome}`, !dif.length && rec && intacto, `${rec ? '' : `recusadas ${JSON.stringify(s.recusadas)} / ${JSON.stringify(c.recusadas)} `}${intacto ? '' : 'mexeu no projeto de entrada '}`
    + dif.map((q) => `${q}: ${JSON.stringify(s.projeto[q])} / ${JSON.stringify(c.depois[q] ?? c.antes[q])}`).join(' ').slice(0, 400))
}
if (deOps) console.log(`--    mudanças iguais às do Python: ${certos} de ${deOps.length}`)
function ordenar(x) { return Array.isArray(x) ? x.map(ordenar) : x && typeof x === 'object' ? Object.fromEntries(Object.entries(x).sort(([a], [b]) => (a < b ? -1 : 1)).map(([k, y]) => [k, ordenar(y)])) : x }
{ // peso: uma mudança num projeto de 200 itens
  const cheio = aplicar(projeto(), Array.from({ length: 200 }, (_, k) => ({ op: 'texto.inserir', video: 'V1', inicio: (k % 170) / 10, texto: `T${k}` })), 'mao').projeto
  const ts = Array.from({ length: 200 }, () => { const a = performance.now(); aplicarNaTela(cheio, [{ op: 'item.mover', id: 'i50', inicio: 3 }]); return performance.now() - a }).sort((a, b) => a - b)
  conferir('200 itens: uma mudança em menos de 5 ms', cheio.itens.length === 200 && ts[100] < 5, `${ts[100].toFixed(2)} ms`)
}
console.log(falhas ? `${falhas} falha(s)` : 'tudo certo')
process.exit(falhas ? 1 : 0)

// As contas do tempo da tela (src/lib/destaq/edl.ts) contra os casos do Python (tests/dados/destaq/tempo.json) e contra
// casos próprios. Uso: node testes/destaq/tempo.mjs  (Node 22.18 ou mais novo lê TypeScript direto)
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { finalParaMontado, janelaFinal, meioPar, montarEdl, naGrade, paraFinal, paraMontado, paraOrigem, pedacosFinais, cortados } from '../../src/lib/destaq/edl.ts'
import { aplicar, casarIds } from '../../src/lib/destaq/ops.ts'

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
const fala = { V1: { estado: 'ok', ate_s: 20, pausas: [], frases: [{ ini: 1, fim: 8, palavras: [[1, 1.4, 'oi', 1], [4, 4.4, 'bora', 1], [4.6, 5, 'mano', 1]] }] } }
e = montarEdl(projeto({ pausas: { jeito: 'cortar', velocidade: 3, minimo_s: 0.7, excecoes: [] } }), { fala })
conferir('cortar pausa deixa as folgas', perto(e.total_final, 30 - (3.8 - 1.55), 0.07) && paraMontado(e, 'V1', 2.5) === null, e.total_final)
e = montarEdl(projeto({ pausas: { jeito: 'acelerar', velocidade: 3, minimo_s: 0.7, excecoes: [] } }), { fala })
conferir('acelerar pausa', e.passadas.some((p) => p.vel === 3) && e.total_final < 29, e.total_final)
e = montarEdl(projeto({ pausas: { jeito: 'cortar', velocidade: 3, minimo_s: 0.7, excecoes: [{ video: 'V1', inicio: 1.5, fim: 3.8, jeito: 'manter' }] } }), { fala })
conferir('pausa com exceção fica', e.total_final === 30)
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

// os mesmos casos do Python
const dados = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../../tests/dados/destaq')
const ler = (n) => (fs.existsSync(path.join(dados, n)) ? JSON.parse(fs.readFileSync(path.join(dados, n), 'utf8')) : null)
const casos = ler('tempo.json')
if (!casos) console.log('--    tempo.json ainda não chegou (equipe motor)')
for (const c of casos ?? []) {
  const k = c.corte
  const p = projeto({ videos: Object.entries(c.infos).map(([id, i]) => ({ id, nome: id, tem_audio: true, ...i })), trechos: k.trechos.map((t, i) => ({ id: `t${i + 1}`, ...t })), itens: (k.edicoes ?? []).map((x, i) => ({ id: `i${i}`, ligado: true, ...x })), riscos: (k.riscos ?? []).map((x) => ({ ligado: true, ...x })), pausas: { jeito: 'manter', velocidade: 3, minimo_s: 0.7, excecoes: [], ...(k.pausas_regra ?? {}) } })
  const f = Object.fromEntries(Object.entries(c.falas ?? {}).map(([id, ps]) => [id, { estado: 'ok', ate_s: 1e9, pausas: [], frases: ps.length ? [{ ini: ps[0][0], fim: ps[ps.length - 1][1], palavras: ps }] : [] }]))
  const m = montarEdl(p, { fala: f, fps: c.fps })
  const w = c.esperado
  const lista = (a, b, cs) => a.length === b.length && a.every((x, i) => cs.every((q) => (typeof b[i][q] === 'number' ? perto(x[q], b[i][q], 0.002) : (x[q] ?? null) === (b[i][q] ?? null))))
  conferir(`tempo: ${c.nome}`, lista(m.montagem, w.montagem, ['trecho', 'video', 'ini', 'fim', 'em', 'parado']) && lista(m.passadas, w.passadas, ['de', 'ate', 'vel', 'em']) && perto(m.total_montado, w.total_montado, 0.002) && perto(m.total_final, w.total_final, 0.002)
    && (c.pontos ?? []).every((x) => perto(paraMontado(m, x.video, x.s), x.montado, 0.002) && (x.montado === null || perto(paraFinal(m, x.video, x.s), x.final, 0.002))), process.env.DETALHE ? JSON.stringify({ tem: { montagem: m.montagem, passadas: m.passadas, f: m.total_final }, quer: w }) : '')
}
const deOps = ler('ops.json')
if (!deOps) console.log('--    ops.json ainda não chegou (núcleo)')
for (const c of deOps ?? []) {
  const s = aplicar(projeto(c.antes), c.ops, c.por ?? 'mao').projeto
  const limpo = (x) => JSON.parse(JSON.stringify(x, (q, y) => (['pedido', 'grupo', 'por', 'pedidos', 'rev', 'prox', 'inversas'].includes(q) || y === null ? undefined : y)))
  const a = limpo(s), b = limpo(c.depois)
  const dif = Object.keys(b).filter((q) => !igual(ordenar(a[q]), ordenar(b[q])))
  conferir(`mudança: ${c.nome}`, !dif.length, dif.map((q) => `${q}: ${JSON.stringify(a[q])} / ${JSON.stringify(b[q])}`).join(' ').slice(0, 400))
}
function ordenar(x) { return Array.isArray(x) ? x.map(ordenar) : x && typeof x === 'object' ? Object.fromEntries(Object.entries(x).sort(([a], [b]) => (a < b ? -1 : 1)).map(([k, y]) => [k, ordenar(y)])) : x }
void janelaFinal
console.log(falhas ? `${falhas} falha(s)` : 'tudo certo')
process.exit(falhas ? 1 : 0)

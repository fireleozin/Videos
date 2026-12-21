// As mudanças do projeto aplicadas na tela, na hora, enquanto o servidor não responde (e no modo de exemplo, onde ele não
// existe). A verdade continua sendo a do servidor (cortes_app/destaq/ops.py): a resposta dele substitui o que saiu daqui.
// As duas são conferidas pelos mesmos casos em tests/dados/destaq/ops.json.
import type { Item, Op, Projeto, QuemFez, RegraPausas, Trecho } from '../../api/tiposDestaq.ts'

export interface OpcoesAplicar {
  /** ids provisórios ("tmp-…") até a resposta chegar; sem isto, ids de verdade a partir de `prox` */
  provisorio?: boolean
  pedido?: number | null
  grupo?: string | null
}
export interface ResultadoAplicar { projeto: Projeto; recusadas: { i: number; motivo: string }[]; alvos: string[] }

const MIN = 0.1
const MIN_TRECHO = 0.05
let seqTmp = 0
const r3 = (v: number) => Math.round(v * 1000) / 1000
const num = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null)
const CAMPOS_FIXOS = new Set(['op', 'id', 'faixa', 'por', 'pedido'])
const extras = (op: Op) => Object.fromEntries(Object.entries(op).filter(([k, v]) => !CAMPOS_FIXOS.has(k) && v !== undefined))

class Recusa extends Error {}
const recusar = (m: string): never => { throw new Recusa(m) }

export const PADRAO_PAUSAS: RegraPausas = { jeito: 'manter', velocidade: 3, minimo_s: 0.7, excecoes: [] }
export const DUR_PADRAO: Record<string, number> = {
  texto: 2.5, zoom: 1.7, tremor: 0.6, congelar: 1, velocidade: 3, replay: 2, transicao: 0.5, raiva: 1.5, continua: 3, midia: 2,
}

export function aplicar(antes: Projeto, ops: Op[], por: QuemFez, o: OpcoesAplicar = {}): ResultadoAplicar {
  const p: Projeto = structuredClone(antes)
  const recusadas: ResultadoAplicar['recusadas'] = []
  const alvos: string[] = []
  const novoId = (letra: string) => {
    if (o.provisorio) return `tmp-${letra}${++seqTmp}`
    const n = p.prox[letra] ?? 1
    p.prox[letra] = n + 1
    return `${letra}${n}`
  }
  const alvo = (id: string) => { if (!alvos.includes(id)) alvos.push(id) }
  const video = (id: unknown) => p.videos.find((v) => v.id === id) ?? recusar('Não achei esse vídeo no projeto.')
  const item = (id: unknown) => p.itens.find((i) => i.id === id) ?? recusar('Isso já tinha sido apagado.')
  const trecho = (id: unknown) => { const k = p.trechos.findIndex((t) => t.id === id); return k >= 0 ? k : recusar('Esse pedaço já não existe.') }
  /** [início, fim] dentro do vídeo */
  const faixa = (op: Op, padrao = 0): [number, number] => {
    const v = video(op.video)
    const ini = num(op.inicio)
    if (ini === null) recusar('Faltou dizer quando começa.')
    const fim = num(op.fim) ?? ini! + padrao
    const a = Math.max(0, Math.min(ini!, v.dur)), b = Math.max(0, Math.min(fim, v.dur))
    if (b - a < 0.01) recusar('Esse pedaço está vazio.')
    return [r3(a), r3(b)]
  }
  const encaixar = (i: Item) => {
    const v = p.videos.find((x) => x.id === i.video)
    if (!v) return
    const dur = Math.max(i.fim - i.inicio, i.tipo === 'transicao' ? 0 : MIN)
    i.inicio = r3(Math.min(Math.max(0, i.inicio), Math.max(0, v.dur - MIN)))
    i.fim = r3(Math.min(i.inicio + dur, v.dur))
  }
  const inserir = (op: Op, base: Pick<Item, 'faixa' | 'tipo'>) => {
    const [inicio, fim] = faixa(op, DUR_PADRAO[base.tipo] ?? 2)
    const novo: Item = { ...(extras(op) as Partial<Item>), ...base, id: novoId('i'), video: String(op.video), inicio, fim, ligado: true, por, pedido: o.pedido ?? null, grupo: o.grupo ?? null }
    if (base.tipo === 'texto') Object.assign(novo, { estilo: novo.estilo ?? 'contorno', pos: novo.pos ?? { modo: 'alta' }, tamanho: novo.tamanho ?? 100, cor: novo.cor ?? null, animacao: novo.animacao ?? 'pop' })
    if (base.tipo === 'midia') Object.assign(novo, { comeco: novo.comeco ?? 0, pos: novo.pos ?? { modo: 'auto' }, volume_db: novo.volume_db ?? 0, mudo: novo.mudo ?? false, estado: novo.estado ?? 'pronto' })
    p.itens.push(novo)
    alvo(novo.id)
  }

  const um = (op: Op) => {
    switch (op.op) {
      case 'texto.inserir':
        if (!String(op.texto ?? '').trim()) recusar('Faltou o texto.')
        return inserir(op, { faixa: 'texto', tipo: 'texto' })
      case 'efeito.inserir': return inserir(op, { faixa: 'efeito', tipo: op.tipo as Item['tipo'] })
      case 'midia.inserir': return inserir(op, { faixa: 'midia', tipo: 'midia' })
      case 'texto.mudar': case 'efeito.mudar': case 'midia.mudar': case 'item.mover': {
        const i = item(op.id)
        const dur = i.fim - i.inicio
        const mudou = extras(op)
        Object.assign(i, mudou)
        if (num(op.inicio) !== null && num(op.fim) === null) i.fim = i.inicio + dur
        encaixar(i)
        // posto num ponto à mão: não volta sozinho para a fala
        if (op.op === 'item.mover') delete i.trecho
        if (typeof op.trecho === 'string') i.trecho = op.trecho
        return alvo(i.id)
      }
      case 'item.ligar': {
        const x = [...p.itens, ...p.musicas, ...p.riscos].find((i) => i.id === op.id) ?? recusar('Isso já tinha sido apagado.')
        x.ligado = !!op.ligado
        return alvo(x.id)
      }
      case 'item.apagar': item(op.id); p.itens = p.itens.filter((i) => i.id !== op.id); return alvo(String(op.id))
      case 'item.copiar': {
        const i = item(op.id), dur = i.fim - i.inicio
        const novo: Item = { ...structuredClone(i), id: novoId('i'), video: String(op.video ?? i.video), inicio: num(op.inicio) ?? i.fim, fim: 0, por, pedido: o.pedido ?? null }
        delete novo.ancora; delete novo.trecho
        novo.fim = novo.inicio + dur
        encaixar(novo)
        p.itens.push(novo)
        return alvo(novo.id)
      }
      case 'trecho.cortar': {
        const [a, b] = faixa(op)
        let mexeu = false
        p.trechos = p.trechos.flatMap((t): Trecho[] => {
          if (t.video !== op.video || t.fim <= a + 1e-6 || t.inicio >= b - 1e-6) return [t]
          mexeu = true
          const partes: Trecho[] = []
          if (a - t.inicio > MIN_TRECHO) partes.push({ ...t, fim: a })
          if (t.fim - b > MIN_TRECHO) partes.push({ ...t, id: partes.length ? novoId('t') : t.id, inicio: b })
          partes.forEach((x) => alvo(x.id))
          return partes
        })
        if (!mexeu) recusar('Esse pedaço já estava cortado.')
        if (!p.trechos.length) recusar('Não dá para cortar o vídeo inteiro.')
        return
      }
      case 'trecho.devolver': {
        const [a, b] = faixa(op)
        // só o que está mesmo de fora
        let faltam: [number, number][] = [[a, b]]
        for (const t of p.trechos) {
          if (t.video !== op.video) continue
          faltam = faltam.flatMap(([x, y]) => ([[x, Math.min(y, t.inicio)], [Math.max(x, t.fim), y]] as [number, number][]).filter(([m, n]) => n - m > 0.001))
        }
        if (!faltam.length) recusar('Esse pedaço já está no vídeo.')
        for (const [x, y] of faltam) {
          const antesK = p.trechos.findIndex((t) => t.video === op.video && Math.abs(t.fim - x) < 0.002)
          const depoisK = p.trechos.findIndex((t) => t.video === op.video && Math.abs(t.inicio - y) < 0.002)
          if (antesK >= 0 && depoisK === antesK + 1) {
            p.trechos[antesK].fim = p.trechos[depoisK].fim
            p.trechos.splice(depoisK, 1)
            alvo(p.trechos[antesK].id)
          } else if (antesK >= 0) { p.trechos[antesK].fim = y; alvo(p.trechos[antesK].id) }
          else if (depoisK >= 0) { p.trechos[depoisK].inicio = x; alvo(p.trechos[depoisK].id) }
          else {
            const novo = { id: novoId('t'), video: String(op.video), inicio: x, fim: y }
            const k = lugarNaOrdem(p, novo)
            p.trechos.splice(k, 0, novo)
            alvo(novo.id)
          }
        }
        return
      }
      case 'trecho.dividir': {
        const k = trecho(op.trecho), t = p.trechos[k], em = num(op.em)
        if (em === null || em - t.inicio < MIN_TRECHO || t.fim - em < MIN_TRECHO) recusar('Perto demais da ponta para dividir.')
        const novo = { ...t, id: novoId('t'), inicio: r3(em!) }
        t.fim = r3(em!)
        p.trechos.splice(k + 1, 0, novo)
        alvo(t.id)
        return alvo(novo.id)
      }
      case 'trecho.aparar': {
        const t = p.trechos[trecho(op.trecho)], v = video(t.video)
        const a = Math.max(0, num(op.inicio) ?? t.inicio), b = Math.min(v.dur, num(op.fim) ?? t.fim)
        if (b - a < MIN_TRECHO) recusar('O pedaço ficaria curto demais.')
        t.inicio = r3(a); t.fim = r3(b)
        return alvo(t.id)
      }
      case 'trecho.mover': {
        const k = trecho(op.trecho), [t] = p.trechos.splice(k, 1)
        p.trechos.splice(op.antes_de ? trecho(op.antes_de) : p.trechos.length, 0, t)
        return alvo(t.id)
      }
      case 'trecho.copiar': {
        const de = op.trecho ? p.trechos[trecho(op.trecho)] : null
        const [inicio, fim] = de ? [de.inicio, de.fim] : faixa(op)
        const novo = { id: novoId('t'), video: de?.video ?? String(op.video), inicio, fim }
        p.trechos.splice(op.antes_de ? trecho(op.antes_de) : p.trechos.length, 0, novo)
        return alvo(novo.id)
      }
      case 'fala.riscar': {
        const [inicio, fim] = faixa(op)
        const ja = p.riscos.find((r) => r.video === op.video && Math.abs(r.inicio - inicio) < 0.01 && Math.abs(r.fim - fim) < 0.01)
        if (ja) { ja.ligado = true; return alvo(ja.id) }
        const novo = { id: novoId('r'), video: String(op.video), inicio, fim, texto: String(op.texto ?? ''), ligado: true }
        p.riscos.push(novo)
        return alvo(novo.id)
      }
      case 'fala.devolver':
        if (!p.riscos.some((r) => r.id === op.id)) recusar('Essa palavra já tinha voltado.')
        p.riscos = p.riscos.filter((r) => r.id !== op.id)
        return alvo(String(op.id))
      case 'pausas.definir': {
        p.pausas = { ...p.pausas, jeito: op.jeito as RegraPausas['jeito'], velocidade: num(op.velocidade) ?? p.pausas.velocidade, minimo_s: num(op.minimo_s) ?? p.pausas.minimo_s, excecoes: [] }
        return alvo('pausas')
      }
      case 'pausa.mudar': {
        const [inicio, fim] = faixa(op)
        p.pausas.excecoes = p.pausas.excecoes.filter((e) => e.video !== op.video || Math.min(e.fim, fim) - Math.max(e.inicio, inicio) <= 0)
        if (op.jeito !== p.pausas.jeito) p.pausas.excecoes.push({ video: String(op.video), inicio, fim, jeito: op.jeito as RegraPausas['jeito'] })
        return alvo('pausas')
      }
      case 'volume.definir': {
        const [inicio, fim] = faixa(op)
        const g = Math.min(Math.max(num(op.ganho_db) ?? 0, -60), 12)
        p.volumes = p.volumes.filter((v) => v.video !== op.video || Math.min(v.fim, fim) - Math.max(v.inicio, inicio) <= 0.01)
        if (Math.abs(g) < 0.05) return alvo('volumes')
        const novo = { id: novoId('v'), video: String(op.video), inicio, fim, ganho_db: g }
        p.volumes.push(novo)
        return alvo(novo.id)
      }
      case 'musica.inserir': {
        const [inicio, fim] = faixa(op, 30)
        const novo = { comeco: 0, volume: 'medio', ajuste: 0, nome: 'Música', ...extras(op), id: novoId('m'), video: String(op.video), inicio, fim, ligado: true } as unknown as Projeto['musicas'][number]
        p.musicas.push(novo)
        return alvo(novo.id)
      }
      case 'musica.mudar': {
        const m = p.musicas.find((x) => x.id === op.id) ?? recusar('Essa música já tinha sido tirada.')
        const dur = m.fim - m.inicio
        Object.assign(m, extras(op))
        if (num(op.inicio) !== null && num(op.fim) === null) m.fim = r3(m.inicio + dur)
        return alvo(m.id)
      }
      case 'musica.apagar':
        if (!p.musicas.some((x) => x.id === op.id)) recusar('Essa música já tinha sido tirada.')
        p.musicas = p.musicas.filter((x) => x.id !== op.id)
        return alvo(String(op.id))
      case 'legenda.trocar': {
        const novo = { id: novoId('c'), de: String(op.de ?? ''), para: String(op.para ?? ''), todas: !!op.todas, ...(op.todas ? {} : { video: String(op.video), inicio: num(op.inicio)!, fim: num(op.fim)! }) }
        p.legenda.trocas = p.legenda.trocas.filter((t) => (novo.todas ? !(t.todas && t.de.toLowerCase() === novo.de.toLowerCase()) : !(t.video === novo.video && t.inicio === novo.inicio)))
        p.legenda.trocas.push(novo)
        return alvo(novo.id)
      }
      case 'legenda.esconder': {
        const [inicio, fim] = faixa(op)
        p.legenda.esconder = p.legenda.esconder.filter((e) => e.video !== op.video || Math.min(e.fim, fim) - Math.max(e.inicio, inicio) <= 0.01)
        if (op.ligado !== false) p.legenda.esconder.push({ video: String(op.video), inicio, fim })
        return alvo('legenda')
      }
      case 'regra.definir': {
        const ja = p.regras.find((r) => r.chave === op.chave)
        if (ja) { ja.valor = op.valor; if (op.frase) ja.frase = String(op.frase); return alvo(ja.id) }
        const novo = { id: novoId('g'), chave: String(op.chave), valor: op.valor, frase: op.frase ? String(op.frase) : undefined, nos_cortes: null }
        p.regras.push(novo)
        return alvo(novo.id)
      }
      case 'regra.apagar': p.regras = p.regras.filter((r) => r.chave !== op.chave); return alvo(String(op.chave))
      case 'desfoque.inserir': {
        const [inicio, fim] = faixa(op, 5)
        const novo = { x: 40, y: 40, w: 20, h: 20, motivo: 'outro', ...extras(op), id: novoId('d'), video: String(op.video), inicio, fim } as Projeto['desfoques'][number]
        p.desfoques.push(novo)
        return alvo(novo.id)
      }
      case 'desfoque.apagar': p.desfoques = p.desfoques.filter((d) => d.id !== op.id); return alvo(String(op.id))
      case 'placa.ignorar': p.placas_ignoradas.push(extras(op)); return alvo('placas')
      case 'enquadramento.definir': video(op.video); p.enquadramento[String(op.video)] = { modo: op.modo as 'auto' }; return alvo('enquadramento')
      case 'formato.definir': p.formato = op.formato as Projeto['formato']; return alvo('formato')
      case 'projeto.renomear': p.nome = String(op.nome ?? '').trim().slice(0, 80) || p.nome; return alvo('nome')
      default: recusar('Não conheço essa mudança.')
    }
  }
  ops.forEach((op, i) => {
    // cada mudança é inteira ou nada: a que não couber não deixa o projeto pela metade
    const copia = structuredClone(p)
    try { um(op) } catch (e) {
      if (!(e instanceof Recusa)) throw e
      Object.assign(p, copia)
      recusadas.push({ i, motivo: e.message })
    }
  })
  return { projeto: p, recusadas, alvos }
}

/** Onde um pedaço devolvido entra: junto dos vizinhos do mesmo vídeo; sem vizinho, na ordem dos vídeos. */
function lugarNaOrdem(p: Projeto, novo: Trecho): number {
  let k = -1
  p.trechos.forEach((t, i) => { if (t.video === novo.video && t.fim <= novo.inicio + 0.002) k = i })
  if (k >= 0) return k + 1
  const prox = p.trechos.findIndex((t) => t.video === novo.video)
  if (prox >= 0) return prox
  const ordem = (v: string) => p.videos.findIndex((x) => x.id === v)
  const j = p.trechos.findIndex((t) => ordem(t.video) > ordem(novo.video))
  return j < 0 ? p.trechos.length : j
}

/** Mudanças da tela por cima do que o servidor confirmou. */
export const aplicarNaTela = (p: Projeto, ops: Op[], por: QuemFez = 'mao') => aplicar(p, ops, por, { provisorio: true })

// ------------------------------------------------------------------ ids provisórios → ids de verdade
const LISTAS = ['itens', 'trechos', 'riscos', 'volumes', 'musicas', 'desfoques', 'regras'] as const
const idsDe = (p: Projeto) => new Map<string, string[]>([
  ...LISTAS.map((c) => [c, (p[c] as { id: string }[]).map((x) => x.id)] as [string, string[]]),
  ['trocas', p.legenda.trocas.map((x) => x.id)],
])
const ordemId = (id: string) => Number(id.replace(/\D/g, '')) || 0
/** Compara o que nasceu na tela com o que nasceu no servidor pela mesma mudança: tmp-i3 → i12. */
export function casarIds(antes: Projeto, naTela: Projeto, doServidor: Projeto): Record<string, string> {
  const a = idsDe(antes), t = idsDe(naTela), s = idsDe(doServidor)
  const out: Record<string, string> = {}
  for (const [c, ids] of t) {
    const tinha = new Set(a.get(c))
    const novosTela = ids.filter((x) => x.startsWith('tmp-') && !tinha.has(x)).sort((x, y) => ordemId(x) - ordemId(y))
    const novosServidor = (s.get(c) ?? []).filter((x) => !tinha.has(x)).sort((x, y) => ordemId(x) - ordemId(y))
    if (novosTela.length === novosServidor.length) novosTela.forEach((x, k) => { out[x] = novosServidor[k] })
  }
  return out
}
export function trocarIds(ops: Op[], mapa: Record<string, string>): Op[] {
  if (!Object.keys(mapa).length) return ops
  return ops.map((op) => Object.fromEntries(Object.entries(op).map(([k, v]) => [k, typeof v === 'string' && mapa[v] ? mapa[v] : v])) as Op)
}

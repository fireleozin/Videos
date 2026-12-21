// O projeto aberto, fora do React: guarda o que o servidor confirmou, a fila do que ainda não chegou lá e mostra a soma dos
// dois. Um pedido por vez. App fechado: a fila fica guardada (também no navegador) e entra quando ele abrir.
import type {
  AbrirProjeto, EstadoJanela, EstadoRender, Fala, Op, Preparo, Projeto, Protecao, QuemFez, RespostaChat, RespostaOps, RespostaPedido,
} from '../../api/tiposDestaq'
import type { CorpoChat, CorpoOps } from '../../api/destaq'
import { ErroApi } from '../../api/client'
import { aplicar, casarIds, comTmp, trocarIds } from './ops'

type EstadoSalvar = 'salvo' | 'salvando' | 'esperando_app' | 'erro'
export interface Mensagem {
  id: string; de: 'eu' | 'app'; texto: string; resposta?: RespostaChat; pendencia?: string | null
  /** cartão já respondido: não aceita outro clique */
  respondida?: string | null
  estado?: 'mandando' | 'erro'
  /** `n` dos pedidos que esta resposta criou */
  pedidos?: number[]
  /** respostas das partes de uma frase com dois ou mais pedidos (posição da parte → opção) */
  partesRespondidas?: Record<number, string>
  /** onde a agulha estava e o que estava escolhido quando a pessoa pediu (para tentar de novo e para a IA) */
  agulha?: CorpoChat['agulha']; selecionado?: string | null
}
export interface Retrato {
  carregando: boolean; erro: string | null; erroCodigo: number | null
  projeto: Projeto | null; preparo: Preparo; protecoes: Protecao[]; ia: { pode: boolean; modelo?: string }; previaOriginal: boolean
  render: EstadoRender | null; janela: EstadoJanela | null; fala: Fala | null
  salvar: EstadoSalvar; pendentes: number; conversa: Mensagem[]
  podeDesfazer: boolean; podeRefazer: boolean
}
export interface ApiProjeto {
  abrir(id: string): Promise<AbrirProjeto>
  estado(id: string, rev: number): Promise<{ rev: number; projeto: Projeto | null; preparo: Preparo; render: EstadoRender | null; janela: EstadoJanela | null }>
  ops(id: string, c: CorpoOps): Promise<RespostaOps>
  desfazer(id: string, n: number | null): Promise<RespostaOps>
  refazer(id: string, n: number | null): Promise<RespostaOps>
  chat(id: string, c: CorpoChat): Promise<RespostaPedido>
  responder(id: string, pendencia: string, opcao: string, texto?: string): Promise<RespostaPedido>
  sugerir(id: string): Promise<RespostaOps>
  fala(id: string): Promise<Fala>
}
type Tarefa =
  | { tipo: 'ops'; uid: string; ops: Op[]; por: QuemFez; grupo: string | null }
  | { tipo: 'pedido'; chamar: () => Promise<RespostaOps | RespostaPedido>; pronto: (r: RespostaOps & RespostaPedido) => void; falhou: (e: unknown) => void }

export const novoUid = (): string => {
  try { return `m-${crypto.randomUUID().slice(0, 13)}` } catch { return `m-${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}` }
}
const ESPERAS = [500, 1000, 2000, 5000]
const MAX_CONVERSA = 200
const semRede = (e: unknown) => e instanceof ErroApi && e.status === 0

/** Algo ainda trabalha (preparo, geração ou "Ver este momento")? Só aí vale perguntar de 1 em 1 s. */
export function trabalhando(preparo: Preparo, render: EstadoRender | null, janela: EstadoJanela | null, pendente = false): boolean {
  const anda = (x?: { estado: string } | null) => x?.estado === 'fazendo' || x?.estado === 'fila'
  return pendente || render?.estado === 'gerando' || render?.estado === 'fila' || janela?.estado === 'fazendo'
    || Object.values(preparo).some((v) => v.arquivo === 'fazendo' || v.onda === 'fazendo' || anda(v.fala) || anda(v.placas) || anda(v.base))
}

export class ControleProjeto {
  private confirmado: Projeto | null = null
  private fila: Tarefa[] = []
  private andando = false
  private tentativa = 0
  private vivo = true
  private ouvintes = new Set<() => void>()
  private ouvintesIds = new Set<(mapa: Record<string, string>) => void>()
  private avisos = new Set<(texto: string, tipo: 'info' | 'erro') => void>()
  private relogio: ReturnType<typeof setTimeout> | undefined
  private volta: ReturnType<typeof setTimeout> | undefined
  private canal: BroadcastChannel | null = null
  private falaAte = ''
  private geracao = 0
  retrato: Retrato = {
    carregando: true, erro: null, erroCodigo: null, projeto: null, preparo: {}, protecoes: [], ia: { pode: false }, previaOriginal: true, render: null, janela: null,
    fala: null, salvar: 'salvo', pendentes: 0, conversa: [], podeDesfazer: false, podeRefazer: false,
  }

  constructor(readonly id: string, private readonly api: ApiProjeto) {}

  // ---------------------------------------------------------------- ligar e desligar
  iniciar(): () => void {
    this.vivo = true
    this.geracao++
    try {
      this.canal = new BroadcastChannel(`destaq:${this.id}`)
      this.canal.onmessage = (e) => { if (Number(e.data) !== this.confirmado?.rev) void this.consultar() }
    } catch { /* sem o canal, a outra janela só descobre ao voltar o foco */ }
    const foco = () => { if (!document.hidden && this.confirmado) { void this.consultar(); void this.andar() } }
    document.addEventListener('visibilitychange', foco)
    window.addEventListener('focus', foco)
    const saindo = () => this.guardar()
    window.addEventListener('pagehide', saindo)
    void this.abrir()
    return () => {
      this.guardar()
      this.vivo = false
      this.geracao++
      this.andando = false
      clearTimeout(this.relogio); clearTimeout(this.volta)
      this.canal?.close()
      this.canal = null
      document.removeEventListener('visibilitychange', foco)
      window.removeEventListener('focus', foco)
      window.removeEventListener('pagehide', saindo)
    }
  }
  assinar = (f: () => void) => { this.ouvintes.add(f); return () => { this.ouvintes.delete(f) } }
  ler = () => this.retrato
  /** um item criado na tela ganhou o id de verdade */
  aoTrocarIds(f: (mapa: Record<string, string>) => void) { this.ouvintesIds.add(f); return () => { this.ouvintesIds.delete(f) } }
  aoAvisar(f: (texto: string, tipo: 'info' | 'erro') => void) { this.avisos.add(f); return () => { this.avisos.delete(f) } }

  async abrir() {
    const g = this.geracao
    this.mudar({ carregando: !this.confirmado, erro: null, erroCodigo: null })
    try {
      const r = await this.api.abrir(this.id)
      if (g !== this.geracao) return
      this.confirmado = r.projeto
      this.recuperar()
      this.mudar({ carregando: false, preparo: r.preparo, protecoes: r.protecoes, ia: r.ia, previaOriginal: r.previa_original !== false, conversa: this.retrato.conversa.length ? this.retrato.conversa : conversaDe(r.projeto) })
      this.refazerTela()
      void this.buscarFala()
      void this.andar()
      this.agendar()
    } catch (e) {
      if (g !== this.geracao) return
      this.mudar({ carregando: false, erro: e instanceof Error ? e.message : String(e), erroCodigo: e instanceof ErroApi ? e.status : null })
    }
  }

  // ---------------------------------------------------------------- mudanças
  /** Muda o projeto já na tela e manda para o app. `grupo` igual em mudanças seguidas = um desfazer só. */
  mandar(ops: Op[], o: { grupo?: string | null; por?: QuemFez } = {}) {
    if (!this.retrato.projeto || !ops.length) return
    // o id provisório vai junto: o servidor aceita "tmp-…" nas mudanças seguintes mesmo antes de a tela saber o de verdade
    const uid = novoUid()
    ops = comTmp(ops, uid)
    const teste = aplicar(this.retrato.projeto, ops, o.por ?? 'mao', { provisorio: true, semente: uid })
    if (teste.recusadas.length === ops.length) { this.avisar(teste.recusadas[0].motivo, 'erro'); return }
    const ult = this.fila[this.fila.length - 1]
    // setas seguidas: junta com a que ainda não saiu (só mover e mudar o mesmo item)
    if (o.grupo && ult?.tipo === 'ops' && ult.grupo === o.grupo && !(this.andando && this.fila.length === 1) && ops.length === 1 && ult.ops.length === 1
      && ops[0].op === ult.ops[0].op && ops[0].id !== undefined && ops[0].id === ult.ops[0].id) {
      ult.ops = [{ ...ult.ops[0], ...ops[0] }]
    } else this.fila.push({ tipo: 'ops', uid, ops, por: o.por ?? 'mao', grupo: o.grupo ?? null })
    this.refazerTela()
    this.guardar()
    void this.andar()
  }
  desfazer(n: number | null = null) { this.pedirLista(() => this.api.desfazer(this.id, n), n === null ? 'Desfeito' : null) }
  refazer(n: number | null = null) { this.pedirLista(() => this.api.refazer(this.id, n), n === null ? 'Refeito' : null) }
  sugerir(): Promise<RespostaOps> {
    return new Promise((ok, falha) => {
      this.enfileirar(() => this.api.sugerir(this.id), (r) => {
        const n = r.pedido?.alvos.length ?? 0
        this.falar({
          tipo: 'aplicado', pedido: r.pedido?.n ?? null,
          resumo: r.pedido?.resumo || (n ? `Coloquei ${n} ${n === 1 ? 'ideia' : 'ideias'} na lista, cada uma com Desfazer. As de cortar esperam você confirmar.` : 'Não achei nada para sugerir neste vídeo agora.'),
        }, null)
        ok(r)
      }, falha)
    })
  }
  private pedirLista(f: () => Promise<RespostaOps>, titulo: string | null) {
    this.enfileirar(f, (r) => { if (titulo) this.avisar(r.pedido?.resumo ? `${titulo}: ${r.pedido.resumo}` : `Nada para ${titulo === 'Desfeito' ? 'desfazer' : 'refazer'}.`, 'info') }, (e) => this.avisar(texto(e), 'erro'))
  }

  // ---------------------------------------------------------------- chat
  pedir(frase: string, agulha: CorpoChat['agulha'], selecionado: string | null): Promise<RespostaPedido | null> {
    const eu: Mensagem = { id: novoUid(), de: 'eu', texto: frase, estado: 'mandando', agulha, selecionado }
    this.mudar({ conversa: [...this.retrato.conversa, eu].slice(-MAX_CONVERSA) })
    const uid = novoUid()
    return new Promise((ok) => {
      this.enfileirar(() => this.api.chat(this.id, { uid, frase, agulha, selecionado }), (r) => {
        this.marcar(eu.id, { estado: undefined })
        this.falar(r.resposta, r.pendencia)
        ok(r)
      }, (e) => { this.marcar(eu.id, { estado: 'erro' }); this.avisar(texto(e), 'erro'); ok(null) })
    })
  }
  /** clique num cartão: `opcao` = id da opção, "todas", "aplicar" ou "nao" */
  responder(mensagem: string, pendencia: string, opcao: string, txt = '', parte?: number): Promise<RespostaPedido | null> {
    const m = this.retrato.conversa.find((x) => x.id === mensagem)
    if (parte === undefined ? m?.respondida : m?.partesRespondidas?.[parte]) return Promise.resolve(null)
    const marcar = (v: string | null) => {
      if (parte === undefined) return this.marcar(mensagem, { respondida: v })
      const { [parte]: _antes, ...resto } = this.retrato.conversa.find((x) => x.id === mensagem)?.partesRespondidas ?? {}
      this.marcar(mensagem, { partesRespondidas: v ? { ...resto, [parte]: v } : resto })
    }
    marcar(opcao)
    const eu: Mensagem | null = txt ? { id: novoUid(), de: 'eu', texto: txt, estado: 'mandando' } : null
    if (eu) this.mudar({ conversa: [...this.retrato.conversa, eu].slice(-MAX_CONVERSA) })
    return new Promise((ok) => {
      this.enfileirar(() => this.api.responder(this.id, pendencia, opcao, txt), (r) => { if (eu) this.marcar(eu.id, { estado: undefined }); this.falar(r.resposta, r.pendencia); ok(r) },
        (e) => { marcar(null); if (eu) this.marcar(eu.id, { estado: 'erro' }); this.avisar(texto(e), 'erro'); ok(null) })
    })
  }
  /** o app fala no chat (resposta de um pedido, da IA ou aviso da própria tela) */
  falar(resposta: RespostaChat, pendencia: string | null = null) {
    const m: Mensagem = { id: novoUid(), de: 'app', texto: resposta.resumo, resposta, pendencia }
    this.mudar({ conversa: [...this.retrato.conversa, m].slice(-MAX_CONVERSA) })
  }
  marcar(id: string, m: Partial<Mensagem>) { this.mudar({ conversa: this.retrato.conversa.map((x) => (x.id === id ? { ...x, ...m } : x)) }) }

  // ---------------------------------------------------------------- fila
  /** Um pedido que não dá para adiantar na tela (chat, desfazer, sugerir), na mesma ordem das mudanças. */
  private enfileirar(chamar: () => Promise<RespostaOps | RespostaPedido>, pronto: (r: RespostaOps & RespostaPedido) => void, falhou: (e: unknown) => void) {
    this.fila.push({ tipo: 'pedido', chamar, pronto, falhou })
    this.refazerTela()
    void this.andar()
  }
  private async andar() {
    if (this.andando || !this.confirmado || !this.vivo) return
    clearTimeout(this.volta)
    const g = this.geracao
    this.andando = true
    try {
      while (this.fila.length && g === this.geracao) {
        const t = this.fila[0]
        this.mudar({ salvar: this.tentativa ? 'esperando_app' : 'salvando' })
        try {
          const r = t.tipo === 'ops'
            ? await this.api.ops(this.id, { uid: t.uid, rev_base: this.confirmado.rev, por: t.por, grupo: t.grupo, ops: t.ops })
            : await t.chamar()
          if (g !== this.geracao) return
          this.tentativa = 0
          this.fila.shift()
          const antes = this.confirmado
          if (t.tipo === 'ops') this.casar(antes, t, r as RespostaOps)
          this.confirmar(r.projeto)
          if (t.tipo === 'ops') {
            const { recusadas, avisos } = r as RespostaOps
            this.contarRecusadas(recusadas, antes.rev)
            for (const x of new Set((avisos ?? []).map((a) => a.texto))) this.avisar(x, 'info')
          } else t.pronto(r as RespostaOps & RespostaPedido)
          this.guardar()
          try { this.canal?.postMessage(this.confirmado.rev) } catch { /* canal fechado */ }
        } catch (e) {
          if (g !== this.geracao) return
          if (semRede(e)) {
            const espera = ESPERAS[Math.min(this.tentativa++, ESPERAS.length - 1)]
            this.volta = setTimeout(() => void this.andar(), espera)
            this.mudar({ salvar: 'esperando_app' })
            this.guardar()
            return
          }
          this.tentativa = 0
          this.fila.shift()
          if (t.tipo === 'ops') this.avisar(texto(e), 'erro')
          else t.falhou(e)
          this.refazerTela()
          this.guardar()
        }
      }
      if (g === this.geracao) this.mudar({ salvar: 'salvo' })
    } finally {
      if (g === this.geracao) { this.andando = false; this.agendar() }
    }
  }
  /** Os itens que nasceram na tela ganham o id do servidor, também nas mudanças que ainda estão na fila (é o que mantém a
   *  seleção). Se não der para casar, a fila segue valendo: o servidor conhece o `tmp` de cada um. */
  private casar(antes: Projeto, t: Extract<Tarefa, { tipo: 'ops' }>, r: RespostaOps) {
    const mapa = casarIds(antes, this.naTela(antes, t), r.projeto, r.pedido?.alvos)
    if (!Object.keys(mapa).length) return
    for (const x of this.fila) if (x.tipo === 'ops') x.ops = trocarIds(x.ops, mapa)
    this.feitas.delete(t.uid)
    this.ouvintesIds.forEach((f) => f(mapa))
  }
  private confirmar(p: Projeto) {
    if (!this.confirmado || p.rev >= this.confirmado.rev) this.confirmado = p
    this.refazerTela()
  }
  private contarRecusadas(rs: { motivo: string }[], revAntes: number) {
    if (!rs.length) return
    const outra = (this.confirmado?.rev ?? 0) > revAntes + 1
    const n = rs.length
    this.avisar(`${outra ? 'O projeto mudou em outra janela. ' : ''}${n} ${n === 1 ? 'mudança sua não coube' : 'mudanças suas não couberam'}: ${rs[0].motivo.charAt(0).toLowerCase()}${rs[0].motivo.slice(1)}`, 'erro')
  }

  // enquanto espera na fila, a mudança é refeita sobre cada base nova; o uid como semente mantém os mesmos ids provisórios
  private feitas = new Map<string, { base: Projeto; ops: Op[]; saida: Projeto }>()
  private naTela(base: Projeto, t: Extract<Tarefa, { tipo: 'ops' }>): Projeto {
    const ja = this.feitas.get(t.uid)
    if (ja && ja.base === base && ja.ops === t.ops) return ja.saida
    const saida = aplicar(base, t.ops, t.por, { provisorio: true, semente: t.uid }).projeto
    this.feitas.set(t.uid, { base, ops: t.ops, saida })
    return saida
  }
  private refazerTela() {
    if (!this.confirmado) return
    let p = this.confirmado
    const vivos = new Set<string>()
    for (const t of this.fila) if (t.tipo === 'ops') { p = this.naTela(p, t); vivos.add(t.uid) }
    for (const k of [...this.feitas.keys()]) if (!vivos.has(k)) this.feitas.delete(k)
    const ps = this.confirmado.pedidos
    this.mudar({
      projeto: p, pendentes: this.fila.filter((t) => t.tipo === 'ops').length,
      podeDesfazer: ps.some((x) => x.estado === 'aplicado') || this.fila.some((t) => t.tipo === 'ops'),
      podeRefazer: ps.some((x) => x.estado === 'desfeito'),
    })
  }

  // ---------------------------------------------------------------- perguntar ao app
  private agendar() {
    clearTimeout(this.relogio)
    const r = this.retrato
    if (this.vivo && this.confirmado && trabalhando(r.preparo, r.render, r.janela, this.confirmado.itens.some((i) => i.estado === 'esperando'))) this.relogio = setTimeout(() => void this.consultar(), 1000)
  }
  /** Busca o que mudou agora (também depois de "Gerar" e "Ver este momento"). */
  async consultar() {
    if (!this.confirmado || !this.vivo) return
    clearTimeout(this.relogio)
    const g = this.geracao
    try {
      const r = await this.api.estado(this.id, this.confirmado.rev)
      if (g !== this.geracao) return
      this.mudar({ preparo: r.preparo, render: r.render, janela: r.janela })
      if (r.projeto && r.projeto.rev > this.confirmado.rev && !this.andando) this.confirmar(r.projeto)
      const ate = JSON.stringify(Object.entries(r.preparo).map(([k, v]) => [k, v.fala.estado, v.fala.ate_s]))
      if (ate !== this.falaAte) void this.buscarFala(ate)
      this.agendar()
    } catch {
      if (g === this.geracao) this.relogio = setTimeout(() => void this.consultar(), 3000)      // a faixa "app fechado" já avisa
    }
  }
  private async buscarFala(ate?: string) {
    const g = this.geracao
    this.falaAte = ate ?? JSON.stringify(Object.entries(this.retrato.preparo).map(([k, v]) => [k, v.fala.estado, v.fala.ate_s]))
    try { const fala = await this.api.fala(this.id); if (g === this.geracao) this.mudar({ fala }) } catch { this.falaAte = '' }
  }

  // ---------------------------------------------------------------- guardar o que não foi (app fechado, janela fechada)
  private get chave() { return `destaq-fila:${this.id}` }
  private guardar() {
    try {
      const ops = this.fila.filter((t) => t.tipo === 'ops')
      if (ops.length) localStorage.setItem(this.chave, JSON.stringify(ops))
      else localStorage.removeItem(this.chave)
    } catch { /* sem armazenamento: vale enquanto a janela estiver aberta */ }
  }
  private recuperar() {
    if (this.fila.length) return
    try {
      const l = JSON.parse(localStorage.getItem(this.chave) ?? '[]') as Tarefa[]
      // o mesmo uid vai de novo: se já tinha chegado lá, o app não aplica duas vezes
      this.fila = l.filter((t) => t.tipo === 'ops' && Array.isArray(t.ops))
    } catch { /* guardado estragado: ignora */ }
  }
  private avisar(t: string, tipo: 'info' | 'erro') { this.avisos.forEach((f) => f(t, tipo)) }
  private mudar(m: Partial<Retrato>) { this.retrato = { ...this.retrato, ...m }; this.ouvintes.forEach((f) => f()) }
}

const texto = (e: unknown) => (e instanceof Error ? e.message : String(e))

/** Ao abrir, a conversa mostra os últimos pedidos feitos no chat. */
function conversaDe(p: Projeto): Mensagem[] {
  const out: Mensagem[] = []
  for (const x of p.pedidos.filter((q) => q.por === 'chat' || q.por === 'ia').slice(-12)) {
    out.push({ id: `h${x.n}-eu`, de: 'eu', texto: x.frase })
    const pend = p.pendencias.find((q) => q.n === x.n)
    out.push(pend
      ? { id: `h${x.n}`, de: 'app', texto: pend.resposta?.resumo ?? x.resumo, resposta: pend.resposta?.tipo ? pend.resposta : { tipo: 'info', resumo: x.resumo }, pendencia: pend.id }
      : { id: `h${x.n}`, de: 'app', texto: x.resumo, resposta: { tipo: x.estado === 'esperando' ? 'esperando' : 'aplicado', resumo: x.resumo, pedido: x.n } })
  }
  return out
}

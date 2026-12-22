// O projeto aberto, fora do React: guarda o que o servidor confirmou, a fila do que ainda não chegou lá e mostra a soma dos
// dois. Um pedido por vez. App fechado: a fila fica guardada (também no navegador) e entra quando ele abrir.
import type {
  AbrirProjeto, ComVolta, EstadoJanela, EstadoProjeto, EstadoRender, Fala, Op, Preparo, PreparoVideo, Projeto, Protecao, QuemFez, RespostaChat, RespostaOps, RespostaPedido, Tempo,
} from '../../api/tiposDestaq'
import type { CorpoChat, CorpoOps } from '../../api/destaq'
import { ErroApi } from '../../api/client'
import { aplicar, casarIds, comTmp, trocarIds } from './ops'

/** `esperando_app`: o app está fechado, ou ocupado (`ocupado` tem a frase), e a fila se repete sozinha. `erro`: a primeira
 *  mudança da fila não entrou nem repetindo; continua guardada até a pessoa tentar de novo ou desistir dela. */
type EstadoSalvar = 'salvo' | 'salvando' | 'esperando_app' | 'erro'
export interface Mensagem {
  id: string; de: 'eu' | 'app'; texto: string; resposta?: RespostaChat; pendencia?: string | null
  /** cartão já respondido: não aceita outro clique */
  respondida?: string | null
  estado?: 'mandando' | 'erro'
  /** o vídeo não foi sozinho até o que entrou (estava tocando, ou a pessoa mexeu nele): o cartão mostra o momento para tocar */
  naoFoi?: boolean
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
  /** a fala não abriu: a tela oferece tentar de novo (`buscarFala`); ele também tenta sozinho */
  falaErro: boolean
  salvar: EstadoSalvar
  /** o app respondeu que está ocupado ou sem espaço: a frase para a tela (null = não é isso) */
  ocupado: string | null
  /** o disco encheu (507): só tenta sozinho de minuto em minuto; a tela pede para liberar espaço. A letra do disco, se veio */
  discoCheio: string | null
  /** a conta do tempo feita pelo app para este `projeto`; null enquanto há mudança na fila (vale a da tela) */
  tempo: Tempo | null
  /** quantas coisas (mudanças e pedidos) ainda não chegaram ao app */
  pendentes: number; conversa: Mensagem[]
  podeDesfazer: boolean; podeRefazer: boolean
}
export interface ApiProjeto {
  abrir(id: string): Promise<AbrirProjeto>
  estado(id: string, rev: number, em?: CorpoChat['agulha'], marca?: string | null): Promise<EstadoProjeto>
  ops(id: string, c: CorpoOps): Promise<RespostaOps>
  desfazer(id: string, n: number | null, uid: string): Promise<RespostaOps>
  refazer(id: string, n: number | null, uid: string): Promise<RespostaOps>
  chat(id: string, c: CorpoChat): Promise<RespostaPedido>
  responder(id: string, pendencia: string, opcao: string, texto: string, uid: string): Promise<RespostaPedido>
  sugerir(id: string, uid: string): Promise<RespostaOps>
  acrescentarVideos(id: string, c: MaisVideos & { uid: string }): Promise<RespostaOps>
  fala(id: string): Promise<Fala>
}
/** vídeos que entram num projeto aberto; `antes_de` null = no fim */
export interface MaisVideos { arquivos: string[]; links: string[]; antes_de: string | null }
type Acao =
  | { acao: 'chat'; frase: string; agulha: CorpoChat['agulha']; selecionado: string | null; eu: string }
  | { acao: 'responder'; mensagem: string; pendencia: string; opcao: string; texto: string; parte?: number; eu?: string }
  /** `da`: a mudança que ainda está na fila e que este desfazer tira (ou este refazer devolve); a tela mostra na hora */
  | { acao: 'desfazer' | 'refazer'; n: number | null; da?: string }
  | { acao: 'sugerir' }
  | ({ acao: 'acrescentar' } & MaisVideos)
/** Tudo aqui é dado simples: a fila inteira cabe no navegador e continua depois de recarregar. O `uid` vai junto em todo
 *  pedido: se a resposta se perdeu no caminho, o app reconhece a repetição e não faz de novo. */
type Comum = { uid: string; /** quantas vezes o app deu erro nela */ falhas?: number }
type TarefaOps = Comum & { tipo: 'ops'; ops: Op[]; por: QuemFez; grupo: string | null; /** já saiu uma vez: não junta mais nada nela */ enviada?: boolean }
type TarefaPedido = Comum & { tipo: 'pedido' } & Acao
type Tarefa = TarefaOps | TarefaPedido
type Resposta = RespostaOps & RespostaPedido & ComVolta

export const novoUid = (): string => {
  try { return `m-${crypto.randomUUID().slice(0, 13)}` } catch { return `m-${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}` }
}
const ESPERAS = [500, 1000, 2000, 5000]
const ESPERAS_OCUPADO = [500, 1000, 2000, 4000, 8000, 15000]
/** disco cheio não passa sozinho: insistir só atrapalha quem está liberando espaço */
const ESPERA_DISCO = 60000
/** erro inesperado do app (500): vai e repete uma vez; depois disso, avisa */
const TENTATIVAS = 2
const MAX_CONVERSA = 200
const semRede = (e: unknown) => e instanceof ErroApi && e.status === 0
/** ocupado, disco cheio ou reiniciando: a mudança continua boa, só não é a hora dela */
const semVez = (e: unknown) => e instanceof ErroApi && [408, 429, 502, 503, 504, 507].includes(e.status)
const semEspaco = (e: unknown) => e instanceof ErroApi && e.status === 507
/** o app tropeçou (ou a resposta veio quebrada): não é culpa do pedido. Só o 4xx de verdade diz que ele não serve */
const tropecou = (e: unknown) => !(e instanceof ErroApi) || e.status >= 500
export const OCUPADO = 'O app está ocupado. Suas mudanças estão guardadas.'
/** A frase do app só entra se diz algo que a pessoa pode resolver (disco cheio): "tente de novo" não serve, já é sozinho. */
function fraseOcupado(e: unknown): string {
  const f = e instanceof ErroApi && e.status === 503 ? e.message.trim() : ''
  if (!/disco|espa[çc]o|cheio/i.test(f)) return OCUPADO
  const dita = f.split(/(?<=[.!?])\s+/).filter((x) => !/tente de novo|tente outra vez/i.test(x)).join(' ')
  return /guardad/i.test(dita) ? dita : `${dita.replace(/[.!\s]+$/, '')}. Suas mudanças estão guardadas.`
}

const LISTAS = ['videos', 'trechos', 'itens', 'riscos', 'volumes', 'musicas', 'desfoques', 'placas_ignoradas', 'regras', 'pedidos', 'pendencias', 'refazer'] as const
/** Projeto antigo ou incompleto: o que falta entra vazio, num lugar só, e nenhuma parte da tela precisa desconfiar. */
export function completo(p: Projeto): Projeto {
  const x = { ...p, enquadramento: p.enquadramento ?? {} } as Record<string, unknown>
  for (const k of LISTAS) x[k] ??= []
  x.pausas = { jeito: 'manter', velocidade: 3, minimo_s: 0.7, ...(p.pausas as Partial<Projeto['pausas']> | undefined), excecoes: p.pausas?.excecoes ?? [] }
  x.legenda = { ...p.legenda, trocas: p.legenda?.trocas ?? [], esconder: p.legenda?.esconder ?? [] }
  // um registro estragado não pode impedir o projeto inteiro de abrir
  x.pedidos = (x.pedidos as Projeto['pedidos']).filter(Boolean).map((q) => ({ ...q, frase: q.frase ?? '', resumo: q.resumo ?? '', alvos: q.alvos ?? [] }))
  x.pendencias = (x.pendencias as Projeto['pendencias']).filter((q) => q?.resposta?.tipo).map((q) => ({ ...q, resposta: { ...q.resposta, resumo: q.resposta.resumo ?? '' } }))
  return x as unknown as Projeto
}
const preparoCompleto = (p?: Preparo): Preparo => Object.fromEntries(Object.entries(p ?? {}).map(([id, v]): [string, PreparoVideo] =>
  [id, { ...v, arquivo: v?.arquivo ?? 'ok', fala: v?.fala ?? { estado: 'ok' }, base: v?.base ?? { estado: 'ok', url: null } }]))

/** Duas janelas dividiram o mesmo pedaço: a segunda divisão vale no pedaço que tem aquele ponto agora. */
function reapontar(p: Projeto, ops: Op[]): Op[] {
  return ops.map((op) => {
    if (op.op !== 'trecho.dividir') return op
    const em = Number(op.em), tem = (x: Projeto['trechos'][number]) => em > x.inicio && em < x.fim, era = p.trechos.find((x) => x.id === op.trecho)
    const agora = era && !tem(era) ? p.trechos.find((x) => x.video === era.video && (x.copia ?? 0) === (era.copia ?? 0) && tem(x)) : undefined
    return agora ? { ...op, trecho: agora.id } : op
  })
}

/** Algo ainda trabalha (preparo, geração ou "Ver este momento")? Só aí vale perguntar de 1 em 1 s. */
export function trabalhando(preparo: Preparo, render: EstadoRender | null, janela: EstadoJanela | null, pendente = false): boolean {
  const anda = (x?: { estado: string } | null) => x?.estado === 'fazendo' || x?.estado === 'fila'
  return pendente || render?.estado === 'gerando' || render?.estado === 'fila' || janela?.estado === 'fazendo'
    || Object.values(preparo).some((v) => v.arquivo === 'fazendo' || v.onda === 'fazendo' || anda(v.fala) || anda(v.placas) || anda(v.base))
}

/** as mudanças da fila que um Desfazer (também na fila) já tirou */
function escondidas(fila: Tarefa[]): Set<string> {
  const s = new Set<string>()
  for (const t of fila) if (t.tipo === 'pedido' && (t.acao === 'desfazer' || t.acao === 'refazer') && t.da) { if (t.acao === 'desfazer') s.add(t.da); else s.delete(t.da) }
  return s
}
/** quantas coisas ainda vão mudar o vídeo: a que já foi desfeita na fila não conta, nem o Desfazer dela */
function contar(fila: Tarefa[]): number {
  const fora = escondidas(fila)
  return fila.filter((t) => (t.tipo === 'ops' ? !fora.has(t.uid) : !('da' in t && t.da))).length
}

export class ControleProjeto {
  private confirmado: Projeto | null = null
  private fila: Tarefa[] = []
  private andando = false
  private tentativa = 0
  /** o tempo que veio com o projeto confirmado */
  private tempo: Tempo | null = null
  /** a marca da última conta que o app mandou: vai no /estado, e volta conta nova se ela mudou sem o projeto mudar */
  private marca: string | null = null
  /** onde a agulha está: o preparo começa por ali (quem sabe é a tela) */
  onde: (() => CorpoChat['agulha']) | null = null
  /** quantas vezes a pessoa mexeu no vídeo (quem sabe é a tela) */
  gestos: (() => number) | null = null
  /** só desta janela aberta: um pedido que ficou guardado de antes não leva a agulha de ninguém */
  private gestosNoPedido = new Map<string, number>()
  private ouvintesResposta = new Set<(r: RespostaChat, mensagem: string | null, gestos: number) => void>()
  private relogioVolta: ReturnType<typeof setTimeout> | undefined
  private voltaEm = 0
  private vezAbrir = 0
  private vivo = true
  private ouvintes = new Set<() => void>()
  private ouvintesIds = new Set<(mapa: Record<string, string>) => void>()
  private avisos = new Set<(texto: string, tipo: 'info' | 'erro') => void>()
  private relogio: ReturnType<typeof setTimeout> | undefined
  private volta: ReturnType<typeof setTimeout> | undefined
  private canal: BroadcastChannel | null = null
  private falaAte = ''
  private falaVez = 0
  private relogioFala: ReturnType<typeof setTimeout> | undefined
  /** quem espera a resposta de um pedido feito nesta tela */
  private esperando = new Map<string, { ok: (r: Resposta) => void; falhou: (e: unknown) => void }>()
  private geracao = 0
  retrato: Retrato = {
    carregando: true, erro: null, erroCodigo: null, projeto: null, preparo: {}, protecoes: [], ia: { pode: false }, previaOriginal: true, render: null, janela: null,
    fala: null, falaErro: false, salvar: 'salvo', ocupado: null, discoCheio: null, tempo: null, pendentes: 0, conversa: [], podeDesfazer: false, podeRefazer: false,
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
      clearTimeout(this.relogio); clearTimeout(this.volta); clearTimeout(this.relogioFala); clearTimeout(this.relogioVolta)
      this.voltaEm = 0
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
  /** chegou a resposta de algo pedido agora no chat; `gestos` = a conta de quando a pessoa pediu */
  aoChegarResposta(f: (r: RespostaChat, mensagem: string | null, gestos: number) => void) { this.ouvintesResposta.add(f); return () => { this.ouvintesResposta.delete(f) } }
  aoAvisar(f: (texto: string, tipo: 'info' | 'erro') => void) { this.avisos.add(f); return () => { this.avisos.delete(f) } }

  /** `sozinho`: é o app ocupado sendo chamado outra vez, sem a pessoa pedir (a tela não pisca) */
  async abrir(sozinho = false) {
    const g = this.geracao
    clearTimeout(this.volta)
    if (!sozinho) this.vezAbrir = 0
    if (!sozinho || !this.retrato.erro) this.mudar({ carregando: !this.confirmado, erro: null, erroCodigo: null })
    try {
      const r = await this.api.abrir(this.id)
      if (g !== this.geracao) return
      this.confirmado = completo(r.projeto)
      this.guardarTempo(r.tempo)
      this.mudar({ carregando: false, erro: null, erroCodigo: null, preparo: preparoCompleto(r.preparo), protecoes: r.protecoes ?? [], ia: r.ia ?? { pode: false }, previaOriginal: r.previa_original !== false, conversa: this.retrato.conversa.length ? this.retrato.conversa : conversaDe(this.confirmado) })
      this.recuperar()
      this.refazerTela()
      void this.buscarFala()
      void this.andar()
      this.agendar()
    } catch (e) {
      if (g !== this.geracao) return
      if (semVez(e)) {
        // ocupado por um instante: continua "abrindo". Demorou, diz, e segue tentando
        this.volta = setTimeout(() => void this.abrir(true), ESPERAS_OCUPADO[Math.min(this.vezAbrir++, ESPERAS_OCUPADO.length - 1)])
        if (this.vezAbrir < 3) return
        this.mudar({ carregando: false, erro: 'O app está ocupado. O projeto abre sozinho assim que der.', erroCodigo: (e as ErroApi).status })
        return
      }
      this.mudar({ carregando: false, erro: e instanceof Error ? e.message : String(e), erroCodigo: e instanceof ErroApi ? e.status : null })
    }
  }

  /** Uma regra do canal saiu: o projeto é lido de novo, porque o `rev` não sobe. Se não der, a tela fica como está. */
  async reler() {
    const g = this.geracao, r = await this.api.abrir(this.id)
    if (g === this.geracao && this.confirmado) this.confirmar(completo(r.projeto), r.tempo)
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
    // setas seguidas: junta com a que nunca saiu (só mover e mudar o mesmo item)
    if (o.grupo && ult?.tipo === 'ops' && ult.grupo === o.grupo && !ult.enviada && ops.length === 1 && ult.ops.length === 1
      && ops[0].op === ult.ops[0].op && ops[0].id !== undefined && ops[0].id === ult.ops[0].id) {
      ult.ops = [{ ...ult.ops[0], ...ops[0] }]
    } else this.fila.push({ tipo: 'ops', uid, ops, por: o.por ?? 'mao', grupo: o.grupo ?? null })
    this.refazerTela()
    this.guardar()
    void this.andar()
  }
  desfazer(n: number | null = null) { this.voltar('desfazer', n) }
  refazer(n: number | null = null) { this.voltar('refazer', n) }
  /** Se a última mudança ainda está na fila, some (ou volta) já na tela, e o app faz as duas quando puder. O que já estava no
   *  app só ele sabe desfazer: com ele fechado, espera um de cada vez, para não sumir mais do que a pessoa quis. */
  private voltar(acao: 'desfazer' | 'refazer', n: number | null) {
    const pilha = this.naFila()[acao === 'desfazer' ? 'valem' : 'tiradas'], da = n === null ? pilha[pilha.length - 1] : undefined
    if (n === null && !this.fila.length && !this.retrato[acao === 'desfazer' ? 'podeDesfazer' : 'podeRefazer']) { this.avisar(`Nada para ${acao}.`, 'info'); return }
    if (!da && this.tentativa) {
      this.avisar(guardado(acao, !!this.retrato.ocupado), 'info')
      if (this.fila.some((t) => t.tipo === 'pedido' && t.acao === acao && !t.da && t.n === n)) return
    }
    this.enfileirar({ acao, n, ...(da ? { da } : {}) })
  }
  /** as mudanças da fila que valem e as que um Desfazer (também na fila) já tirou, na ordem; um pedido do chat corta a conta */
  private naFila(): { valem: string[]; tiradas: string[] } {
    let valem: string[] = [], tiradas: string[] = []
    for (const t of this.fila) {
      if (t.tipo === 'ops') { valem.push(t.uid); tiradas = [] }
      else if ((t.acao === 'desfazer' || t.acao === 'refazer') && t.da) {
        const da = t.da
        if (t.acao === 'desfazer') { valem = valem.filter((x) => x !== da); tiradas.push(da) } else { tiradas = tiradas.filter((x) => x !== da); valem.push(da) }
      } else { valem = []; tiradas = [] }
    }
    return { valem, tiradas }
  }
  sugerir(): Promise<RespostaOps> { return new Promise((ok, falhou) => this.enfileirar({ acao: 'sugerir' }, { ok, falhou })) }
  /** Mais vídeos no projeto. Entra na mesma fila das mudanças; quem pediu mostra o erro. */
  acrescentarVideos(v: MaisVideos): Promise<RespostaOps> { return new Promise((ok, falhou) => this.enfileirar({ acao: 'acrescentar', ...v }, { ok, falhou })) }

  // ---------------------------------------------------------------- chat
  pedir(frase: string, agulha: CorpoChat['agulha'], selecionado: string | null): Promise<RespostaPedido | null> {
    const eu = this.eu(frase, { agulha, selecionado })
    return new Promise((ok) => this.enfileirar({ acao: 'chat', frase, agulha, selecionado, eu }, { ok, falhou: () => ok(null) }))
  }
  /** a frase da pessoa entra na conversa; devolve o id da mensagem */
  private eu(texto: string, m: Partial<Mensagem> = {}): string {
    const id = m.id ?? novoUid()
    this.mudar({ conversa: [...this.retrato.conversa, { de: 'eu' as const, texto, estado: 'mandando' as const, ...m, id }].slice(-MAX_CONVERSA) })
    return id
  }
  /** clique num cartão: `opcao` = id da opção, "todas", "aplicar" ou "nao" */
  responder(mensagem: string, pendencia: string, opcao: string, txt = '', parte?: number): Promise<RespostaPedido | null> {
    const m = this.retrato.conversa.find((x) => x.id === mensagem)
    if (parte === undefined ? m?.respondida : m?.partesRespondidas?.[parte]) return Promise.resolve(null)
    this.marcarCartao(mensagem, opcao, parte)
    const eu = txt ? this.eu(txt) : undefined
    return new Promise((ok) => this.enfileirar({ acao: 'responder', mensagem, pendencia, opcao, texto: txt, parte, eu }, { ok, falhou: () => ok(null) }))
  }
  private marcarCartao(mensagem: string, v: string | null, parte?: number) {
    if (parte === undefined) return this.marcar(mensagem, { respondida: v })
    const { [parte]: _antes, ...resto } = this.retrato.conversa.find((x) => x.id === mensagem)?.partesRespondidas ?? {}
    this.marcar(mensagem, { partesRespondidas: v ? { ...resto, [parte]: v } : resto })
  }
  /** o app fala no chat (resposta de um pedido, da IA ou aviso da própria tela). `pergunta`: a frase ainda não está na conversa */
  /** `gestos`: a conta de quando a pessoa pediu (só quando a resposta é de um pedido feito nesta tela) */
  falar(resposta: RespostaChat, pendencia: string | null = null, pergunta?: { frase: string; agulha: CorpoChat['agulha']; selecionado: string | null }, gestos?: number) {
    if (pergunta && pendencia && this.retrato.conversa.some((x) => x.pendencia === pendencia)) return      // já veio com o projeto
    if (pergunta) this.eu(pergunta.frase, { agulha: pergunta.agulha, selecionado: pergunta.selecionado, estado: undefined })
    const m: Mensagem = { id: novoUid(), de: 'app', texto: resposta.resumo, resposta, pendencia }
    this.mudar({ conversa: [...this.retrato.conversa, m].slice(-MAX_CONVERSA) })
    if (gestos !== undefined) this.ouvintesResposta.forEach((f) => f(resposta, m.id, gestos))
  }
  /** A pergunta continua viva com outra resposta: ela aparece no mesmo cartão. Quem respondeu escrevendo vê o cartão descer
   *  para baixo do que escreveu. false = o cartão não está na conversa. */
  private mesmoCartao(t: { mensagem: string; parte?: number; eu?: string }, resposta: RespostaChat): boolean {
    const m = this.retrato.conversa.find((x) => x.id === t.mensagem)
    if (!m) return false
    if (t.parte !== undefined) {
      this.marcar(m.id, { resposta: { ...m.resposta!, partes: (m.resposta?.partes ?? []).map((p, k) => (k === t.parte ? { ...resposta, pendencia: p.pendencia } : p)) } })
      this.marcarCartao(m.id, null, t.parte)
      return true
    }
    const novo = { ...m, texto: resposta.resumo, resposta, respondida: null, naoFoi: undefined }
    this.mudar({ conversa: t.eu ? [...this.retrato.conversa.filter((x) => x.id !== m.id), novo] : this.retrato.conversa.map((x) => (x.id === m.id ? novo : x)) })
    return true
  }
  marcar(id: string, m: Partial<Mensagem>) { this.mudar({ conversa: this.retrato.conversa.map((x) => (x.id === id ? { ...x, ...m } : x)) }) }

  // ---------------------------------------------------------------- fila
  /** Um pedido que não dá para adiantar na tela (chat, desfazer, sugerir), na mesma ordem das mudanças. */
  private enfileirar(a: Acao, quem?: { ok: (r: Resposta) => void; falhou: (e: unknown) => void }) {
    const uid = novoUid()
    if (quem) this.esperando.set(uid, quem)
    if (this.gestos && (a.acao === 'chat' || a.acao === 'responder')) this.gestosNoPedido.set(uid, this.gestos())
    this.fila.push({ tipo: 'pedido', uid, ...a })
    this.refazerTela()
    this.guardar()
    void this.andar()
  }
  private chamar(t: Tarefa, rev: number): Promise<RespostaOps | RespostaPedido> {
    if (t.tipo === 'ops') { t.enviada = true; return this.api.ops(this.id, { uid: t.uid, rev_base: rev, por: t.por, grupo: t.grupo, ops: t.ops }) }
    switch (t.acao) {
      case 'chat': return this.api.chat(this.id, { uid: t.uid, frase: t.frase, agulha: t.agulha, selecionado: t.selecionado })
      case 'responder': return this.api.responder(this.id, t.pendencia, t.opcao, t.texto, t.uid)
      case 'sugerir': return this.api.sugerir(this.id, t.uid)
      case 'acrescentar': return this.api.acrescentarVideos(this.id, { uid: t.uid, arquivos: t.arquivos, links: t.links, antes_de: t.antes_de })
      default: return this.api[t.acao](this.id, t.n, t.uid)
    }
  }
  private pronto(t: TarefaPedido, r: Resposta) {
    if (t.acao === 'chat' || t.acao === 'responder') {
      if (t.eu) this.marcar(t.eu, { estado: undefined })
      if (t.acao !== 'responder' || !r.pendencia || r.pendencia !== t.pendencia || !this.mesmoCartao(t, r.resposta)) this.falar(r.resposta, r.pendencia)
      const gestos = this.gestosNoPedido.get(t.uid), dela = this.retrato.conversa.find((x) => x.resposta === r.resposta)
      this.gestosNoPedido.delete(t.uid)
      if (gestos !== undefined) this.ouvintesResposta.forEach((f) => f(r.resposta, dela?.id ?? null, gestos))
    } else if (t.acao === 'sugerir') {
      const n = r.pedido?.alvos.length ?? 0
      this.falar({
        tipo: 'aplicado', pedido: r.pedido?.n ?? null,
        resumo: r.pedido?.resumo || (n ? `Coloquei ${n} ${n === 1 ? 'ideia' : 'ideias'} na lista, cada uma com Desfazer. As de cortar esperam você confirmar.` : 'Não achei nada para sugerir neste vídeo agora.'),
      }, null)
    } else if (t.acao === 'acrescentar') {
      // o vídeo novo ainda vai ser preparado: volta a perguntar como está
      setTimeout(() => void this.consultar(), 0)
    } else if (t.n === null || t.da) {
      const [feito, fazer] = t.acao === 'desfazer' ? ['Desfeito', 'desfazer'] : ['Refeito', 'refazer']
      this.avisar(r.pedido?.resumo ? `${feito}: ${r.pedido.resumo}` : `Nada para ${fazer}.`, 'info')
    }
    this.esperando.get(t.uid)?.ok(r)
    this.esperando.delete(t.uid)
  }
  private falhou(t: TarefaPedido, e: unknown) {
    this.gestosNoPedido.delete(t.uid)
    if (t.acao === 'responder') this.marcarCartao(t.mensagem, null, t.parte)
    if ((t.acao === 'chat' || t.acao === 'responder') && t.eu) this.marcar(t.eu, { estado: 'erro' })
    const quem = this.esperando.get(t.uid)
    // quem pediu "Sugerir" ou pôs mais vídeos mostra o próprio erro
    if ((t.acao !== 'sugerir' && t.acao !== 'acrescentar') || !quem) this.avisar(texto(e), 'erro')
    quem?.falhou(e)
    this.esperando.delete(t.uid)
  }
  private async andar() {
    if (this.andando || !this.confirmado || !this.vivo) return
    clearTimeout(this.volta)
    const g = this.geracao
    this.andando = true
    try {
      while (this.fila.length && g === this.geracao) {
        const t = this.fila[0]
        if (!this.tentativa) this.mudar({ salvar: 'salvando', ocupado: null, discoCheio: null })
        try {
          const r = await this.chamar(t, this.confirmado.rev)
          if (g !== this.geracao) return
          r.projeto = completo(r.projeto)
          this.tentativa = 0
          this.fila.shift()
          const antes = this.confirmado
          if (t.tipo === 'ops') { this.casar(antes, t, r as RespostaOps); this.ligarAoPedido(t.uid, (r as RespostaOps).pedido?.n) }
          this.confirmar(r.projeto, r.tempo)
          this.voltarEm(r.voltar_em_s)
          if (t.tipo === 'ops') this.contarRecusadas((r as RespostaOps).recusadas ?? [], antes.rev)
          else this.pronto(t, r as Resposta)
          for (const x of new Set(((r as RespostaOps).avisos ?? []).map((a) => a.texto))) this.avisar(x, 'info')
          this.guardar()
          try { this.canal?.postMessage(this.confirmado.rev) } catch { /* canal fechado */ }
        } catch (e) {
          if (g !== this.geracao) return
          // já tinha entrado: o defeito foi desta tela, e a próxima da fila não tem culpa
          if (this.fila[0] !== t) { this.guardar(); continue }
          // apagado em outra janela: a mudança fica na fila, para o caso de a pessoa restaurar
          if (e instanceof ErroApi && e.status === 404 && await this.sumiu(g)) return
          if (g !== this.geracao) return
          const rede = semRede(e), erro = !rede && !semVez(e) && tropecou(e)
          if (erro) t.falhas = (t.falhas ?? 0) + 1
          if (rede || semVez(e) || (erro && t.falhas! % TENTATIVAS)) { this.esperar(e, rede); return }
          this.tentativa = 0
          if (erro && t.tipo === 'ops') {      // não some: a pessoa tenta de novo ou desiste dela
            this.mudar({ salvar: 'erro', ocupado: null, discoCheio: null })
            this.guardar()
            return
          }
          this.fila.shift()
          if (t.tipo === 'ops') { this.ligarAoPedido(t.uid, undefined); this.avisar(texto(e), 'erro') }
          else this.falhou(t, e)
          this.refazerTela()
          this.guardar()
        }
      }
      if (g === this.geracao) this.mudar({ salvar: 'salvo', ocupado: null, discoCheio: null })
    } finally {
      if (g === this.geracao) { this.andando = false; this.agendar() }
    }
  }
  /** Não entrou agora, e não é culpa da mudança: ela fica na fila (guardada) e vai de novo, cada vez com mais calma. */
  private esperar(e: unknown, rede: boolean) {
    const ocupado = rede ? null : fraseOcupado(e), l = rede ? ESPERAS : ESPERAS_OCUPADO
    if (rede && (!this.tentativa || this.retrato.ocupado)) for (const x of this.fila) if (x.tipo === 'pedido' && (x.acao === 'desfazer' || x.acao === 'refazer') && !x.da) this.avisar(guardado(x.acao), 'info')
    const cheio = semEspaco(e)
    this.volta = setTimeout(() => void this.andar(), cheio ? ESPERA_DISCO : l[Math.min(this.tentativa, l.length - 1)])
    this.tentativa++
    // ocupado uma vez só, por meio segundo: não vale um aviso que pisca
    if (rede || cheio || this.tentativa > 1) this.mudar({ salvar: 'esperando_app', ocupado, discoCheio: cheio ? /\b([A-Z]:)/.exec((e as ErroApi).message)?.[1] ?? '' : null })
    this.guardar()
  }
  /** "Tentar de novo" depois de um erro do app. */
  tentarDeNovo() { this.tentativa = 0; this.mudar({ discoCheio: null }); void this.andar() }
  /** Desiste da mudança que o app não conseguiu fazer; as outras seguem. */
  desistirDaPrimeira() {
    const t = this.fila[0]
    if (this.andando || t?.tipo !== 'ops') return
    this.fila.shift()
    this.ligarAoPedido(t.uid, undefined)
    this.refazerTela()
    this.guardar()
    this.mudar({ salvar: 'salvo' })
    void this.andar()
  }
  /** O app ainda vai terminar algo sozinho (emenda, volume, lugar do meme): pergunta depois disso, e de novo enquanto ele
   *  disser que ainda falta. */
  private voltarEm(s?: number | null) {
    const quando = Date.now() + Number(s) * 1000
    if (!s || !(quando > this.voltaEm)) return
    this.voltaEm = quando
    clearTimeout(this.relogioVolta)
    this.relogioVolta = setTimeout(() => { this.voltaEm = 0; void this.consultar() }, Number(s) * 1000)
  }
  /** Os itens que nasceram na tela ganham o id do servidor, também nas mudanças que ainda estão na fila (é o que mantém a
   *  seleção). Se não der para casar, a fila segue valendo: o servidor conhece o `tmp` de cada um. */
  private casar(antes: Projeto, t: TarefaOps, r: RespostaOps) {
    const mapa = casarIds(antes, this.naTela(antes, t), r.projeto, r.pedido?.alvos)
    if (!Object.keys(mapa).length) return
    for (const x of this.fila) if (x.tipo === 'ops') x.ops = trocarIds(x.ops, mapa)
    this.feitas.delete(t.uid)
    this.ouvintesIds.forEach((f) => f(mapa))
  }
  /** A mudança chegou: o Desfazer dela, que ainda espera, passa a valer para o pedido certo. Se ela não coube, sai da fila. */
  private ligarAoPedido(uid: string, n: number | undefined) {
    this.fila = this.fila.filter((x) => x.tipo !== 'pedido' || (x.acao !== 'desfazer' && x.acao !== 'refazer') || x.da !== uid || (n !== undefined && ((x.n = n), true)))
  }
  /** O app disse 404: foi o projeto que sumiu? Aí a tela troca para "não existe mais" (e pode restaurar). */
  private async sumiu(g: number): Promise<boolean> {
    try { await this.api.estado(this.id, this.confirmado?.rev ?? 0); return false } catch (e) { if (!(e instanceof ErroApi && e.status === 404)) return false }
    if (g !== this.geracao) return true
    clearTimeout(this.relogio)
    this.guardar()
    this.confirmado = null
    this.mudar({ projeto: null, erro: 'Este projeto não existe mais.', erroCodigo: 404 })
    return true
  }
  private guardarTempo(t?: Tempo | null) { this.tempo = t ?? null; this.marca = t?.marca ?? null }
  private confirmar(p: Projeto, tempo?: Tempo | null) {
    if (!this.confirmado || p.rev >= this.confirmado.rev) { this.confirmado = p; this.guardarTempo(tempo) }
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
  private naTela(base: Projeto, t: TarefaOps): Projeto {
    const ja = this.feitas.get(t.uid)
    if (ja && ja.base === base && ja.ops === t.ops) return ja.saida
    const saida = aplicar(base, t.ops, t.por, { provisorio: true, semente: t.uid }).projeto
    this.feitas.set(t.uid, { base, ops: t.ops, saida })
    return saida
  }
  private refazerTela() {
    if (!this.confirmado) return
    let p = this.confirmado
    const vivos = new Set<string>(), fora = escondidas(this.fila), { valem, tiradas } = this.naFila()
    for (const t of this.fila) if (t.tipo === 'ops' && !fora.has(t.uid)) { p = this.naTela(p, t); vivos.add(t.uid) }
    for (const k of [...this.feitas.keys()]) if (!vivos.has(k)) this.feitas.delete(k)
    const ps = this.confirmado.pedidos
    this.mudar({
      projeto: p, pendentes: contar(this.fila),
      // com mudança ainda na fila, só a conta da tela sabe dela
      tempo: vivos.size ? null : this.tempo,
      podeDesfazer: ps.some((x) => x.estado === 'aplicado') || valem.length > 0,
      // mudou alguma coisa depois de desfazer: não há mais o que refazer
      podeRefazer: tiradas.length > 0 || (!valem.length && !!this.confirmado.refazer?.length),
    })
  }

  // ---------------------------------------------------------------- perguntar ao app
  private agendar() {
    clearTimeout(this.relogio)
    const r = this.retrato
    if (this.vivo && this.confirmado && trabalhando(r.preparo, r.render, r.janela, this.confirmado.itens.some((i) => i.estado === 'esperando') || this.confirmado.desfoques.some((d) => d.estado === 'seguindo') || this.confirmado.pendencias.some((p) => p.resposta?.tipo === 'esperando'))) this.relogio = setTimeout(() => void this.consultar(), 1000)
  }
  /** Busca o que mudou agora (também depois de "Gerar" e "Ver este momento"). */
  async consultar() {
    if (!this.confirmado || !this.vivo) return
    clearTimeout(this.relogio)
    const g = this.geracao
    try {
      const r = await this.api.estado(this.id, this.confirmado.rev, this.onde?.() ?? null, this.marca)
      if (g !== this.geracao) return
      this.mudar({ preparo: preparoCompleto(r.preparo), render: r.render, janela: r.janela })
      this.voltarEm(r.voltar_em_s)
      if (r.projeto && r.projeto.rev > this.confirmado.rev && !this.andando) this.confirmar(completo(r.projeto), r.tempo)
      // a conta mudou com o mesmo projeto: a fala cresceu. A legenda vem junto com a fala (useLegenda)
      const soTempo = !r.projeto && !!r.tempo && r.rev === this.confirmado.rev && (!r.tempo.marca || r.tempo.marca !== this.marca)
      if (soTempo) { this.guardarTempo(r.tempo); this.refazerTela() }
      const ate = ateOnde(this.retrato.preparo)
      if ((soTempo && this.marca) || ate !== this.falaAte) void this.buscarFala(ate)
      this.agendar()
    } catch (e) {
      if (e instanceof ErroApi && e.status === 404 && g === this.geracao && this.confirmado && await this.sumiu(g)) return
      if (g === this.geracao) this.relogio = setTimeout(() => void this.consultar(), 3000)      // a faixa "app fechado" já avisa
    }
  }
  /** Também é o "Tentar de novo" da aba Fala. */
  async buscarFala(ate?: string) {
    const g = this.geracao
    clearTimeout(this.relogioFala)
    this.falaAte = ate ?? ateOnde(this.retrato.preparo)
    try {
      const fala = await this.api.fala(this.id)
      if (g !== this.geracao) return
      this.falaVez = 0
      // ouviu mais um pedaço depois da conta do app: as pausas novas só entram na conta da tela
      const antes = this.retrato.fala, sabe = (f: Fala) => JSON.stringify(Object.entries(f).map(([k, v]) => [k, v.estado, v.ate_s]))
      // (com a marca, quem avisa que a conta mudou é o app)
      if (antes && this.tempo && !this.marca && sabe(antes) !== sabe(fala)) this.tempo = null
      this.mudar({ fala, falaErro: false, ...(this.tempo ? {} : { tempo: null }) })
    } catch {
      if (g !== this.geracao) return
      this.falaAte = ''
      this.mudar({ falaErro: true })
      this.relogioFala = setTimeout(() => void this.buscarFala(), Math.min(30000, 1500 * 2 ** this.falaVez++))
    }
  }

  // ---------------------------------------------------------------- guardar o que não foi (app fechado, janela fechada)
  // Cada tela aberta guarda a sua fila numa chave própria: uma janela nunca apaga o que a outra deixou.
  /** quantas mudanças esperam no navegador (de todas as janelas), para a tela que não conseguiu abrir o projeto */
  guardadas(): number {
    try {
      return Object.keys(localStorage).filter((k) => k.startsWith(this.prefixo)).reduce((n, k) => n + contar(JSON.parse(localStorage.getItem(k) ?? '[]') as Tarefa[]), 0)
    } catch { return this.fila.length }
  }
  private get prefixo() { return `destaq-fila:${this.id}:` }
  private readonly aba = `${Date.now().toString(36)}-${novoUid()}`      // na ordem em que as janelas abriram
  private guardar() {
    try {
      const k = this.prefixo + this.aba
      if (this.fila.length) localStorage.setItem(k, JSON.stringify(this.fila))
      else localStorage.removeItem(k)
    } catch { /* sem armazenamento: vale enquanto a janela estiver aberta */ }
  }
  /** Só depois que o projeto abriu: junta o que ficou guardado de todas as janelas. O mesmo uid vai de novo; se já tinha
   *  chegado lá (ou se a outra janela também mandar), o app não aplica duas vezes. */
  private recuperar() {
    try {
      const tem = new Set(this.fila.map((t) => t.uid))
      let p = this.confirmado!
      for (const t of this.fila) if (t.tipo === 'ops') p = this.naTela(p, t)
      const chaves = Object.keys(localStorage).filter((k) => k.startsWith(this.prefixo) && k !== this.prefixo + this.aba).sort()
      for (const k of chaves) {
        let l: Tarefa[] = []
        try { l = JSON.parse(localStorage.getItem(k) ?? '[]') as Tarefa[] } catch { /* guardado estragado: ignora */ }
        for (const t of Array.isArray(l) ? l : []) {
          if (!t?.uid || tem.has(t.uid) || (t.tipo === 'ops' ? !Array.isArray(t.ops) : t.tipo !== 'pedido')) continue
          tem.add(t.uid)
          delete t.falhas
          if (t.tipo === 'ops') { t.ops = reapontar(p, t.ops); p = this.naTela(p, t) }
          this.fila.push(t)
          if (t.tipo === 'pedido') this.reporNaConversa(t)
        }
      }
      this.guardar()
      for (const k of chaves) localStorage.removeItem(k)
    } catch { /* sem armazenamento */ }
  }
  /** O pedido que ficou guardado volta a aparecer na conversa, esperando. */
  private reporNaConversa(t: TarefaPedido) {
    if (t.acao === 'responder') {
      // a conversa foi remontada do projeto: o cartão é o que tem a mesma pergunta
      const m = this.retrato.conversa.find((x) => x.id === t.mensagem) ?? this.retrato.conversa.find((x) => x.pendencia === t.pendencia)
      if (m) { t.mensagem = m.id; this.marcarCartao(m.id, t.opcao, t.parte) }
      if (t.eu) this.eu(t.texto, { id: t.eu })
    } else if (t.acao === 'chat') this.eu(t.frase, { id: t.eu, agulha: t.agulha, selecionado: t.selecionado })
  }
  private avisar(t: string, tipo: 'info' | 'erro') { this.avisos.forEach((f) => f(t, tipo)) }
  private mudar(m: Partial<Retrato>) { this.retrato = { ...this.retrato, ...m }; this.ouvintes.forEach((f) => f()) }
}

const guardado = (acao: 'desfazer' | 'refazer', ocupado = false) => `${acao === 'desfazer' ? 'Desfazer' : 'Refazer'} guardado. Vale quando o app ${ocupado ? 'desocupar' : 'abrir'}.`
/** até onde a fala de cada vídeo já foi ouvida */
const ateOnde = (p: Preparo) => JSON.stringify(Object.entries(p).map(([k, v]) => [k, v.fala.estado, v.fala.ate_s]))
const texto = (e: unknown) => (e instanceof Error ? e.message : String(e))

/** Ao abrir, a conversa mostra os últimos pedidos feitos no chat. */
function conversaDe(p: Projeto): Mensagem[] {
  const out: Mensagem[] = []
  for (const x of p.pedidos.filter((q) => q.por === 'chat' || q.por === 'ia').slice(-12)) {
    // caminho escolhido num cartão "não entendi": não há frase dela
    if (x.frase) out.push({ id: `h${x.n}-eu`, de: 'eu', texto: x.frase })
    const pend = p.pendencias.find((q) => q.n === x.n)
    out.push(pend
      ? { id: `h${x.n}`, de: 'app', texto: pend.resposta?.resumo ?? x.resumo, resposta: pend.resposta?.tipo ? pend.resposta : { tipo: 'info', resumo: x.resumo }, pendencia: pend.id }
      : { id: `h${x.n}`, de: 'app', texto: x.resumo, resposta: { tipo: x.estado === 'esperando' ? 'esperando' : 'aplicado', resumo: x.resumo, pedido: x.n } })
  }
  return out
}

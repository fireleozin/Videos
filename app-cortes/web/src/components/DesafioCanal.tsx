import { forwardRef, useEffect, useId, useImperativeHandle, useLayoutEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { History, RotateCcw } from 'lucide-react'
import { api } from '../api/client'
import type { Desafio, DesafioUI, TipoCanal, TipoDesafio } from '../api/types'
import type { Modelo } from '../lib/desafio'
import { cx, diaISO } from '../lib/formato'
import { useDados } from '../lib/hooks'
import {
  LIMITE_SELO, MARCAS, PADRAO, TEXTOS_PADRAO, caber, comUnidade, dataCurta, doCampo, estado, fmtNum, modelosDo, paraTela, textoCru, textoPadrao,
} from '../lib/desafio'
import { CampoDinheiro, lerDinheiro } from './CampoDinheiro'
import { useToast } from './Toast'
import { Aviso, Botao, Esqueleto, Interruptor, Modal, Segmentado, useConfirmar } from './ui'
import type { ControleSalvar } from './HashtagsCanal'

/** Amostra do selo nos cartões de modelo: a pílula do vídeo (preta a 60%, Inter Bold, branca). A linha fina só existe
 * na tela, para a pílula não sumir no fundo escuro do cartão. */
export function AmostraSelo({ texto, className }: { texto: string; className?: string }) {
  return (
    <span title={texto} className={cx('num inline-flex h-6 max-w-full items-center truncate whitespace-nowrap rounded-full bg-black/60 px-2.5 font-sans text-[11px] font-bold text-white ring-1 ring-inset ring-white/10', className)}>
      {texto}
    </span>
  )
}

/** Medidas do motor (cortes_app/legendas.py: SELO_X, SELO_Y, SELO_TAM, SELO_RAIO e _pilula) num vídeo em pé de 1080 px
 * de largura. Na tela, 1080 px = 100cqw do quadrinho: a pílula sai no mesmo tamanho e lugar do vídeo. */
const SELO = { x: 60, y: 270, tam: 46, raio: 18 }
const ALTURA_QUADRO = 760          // o quadrinho mostra só o topo do vídeo (0 a 760 px de 1920)
const cqw = (px: number) => `${(px / 1080) * 100}cqw`

/** A pílula como o motor desenha: alinhada à esquerda em x=60, centro em y=270, altura 1,5× a letra, folga 0,6× de
 * cada lado. Se não couber na largura do vídeo, encolhe para caber (nunca corta o texto). */
function PilulaVideo({ texto, vazio }: { texto: string; vazio?: boolean }) {
  const ref = useRef<HTMLSpanElement>(null)
  const [escala, setEscala] = useState(1)
  useLayoutEffect(() => {
    const el = ref.current
    const pai = el?.parentElement
    if (!el || !pai) return
    const medir = () => {
      const max = pai.clientWidth * (1 - (2 * SELO.x) / 1080)
      const w = el.scrollWidth
      setEscala(w > max && w > 0 ? max / w : 1)
    }
    medir()
    const ro = new ResizeObserver(medir)
    ro.observe(pai)
    document.fonts?.ready.then(medir).catch(() => {})
    return () => ro.disconnect()
  }, [texto])
  const alt = 1.5 * SELO.tam
  return (
    <span ref={ref} className={cx('absolute flex items-center whitespace-nowrap bg-black/60 font-sans font-bold leading-none text-white', vazio && 'opacity-45')}
      style={{ left: cqw(SELO.x), top: cqw(SELO.y - alt / 2), height: cqw(alt), paddingInline: cqw(0.6 * SELO.tam), borderRadius: cqw(SELO.raio),
        fontSize: cqw(SELO.tam / 1.21) /* 46 = Fontsize do libass (1,21 em) */, transform: escala < 1 ? `scale(${escala})` : undefined, transformOrigin: 'left center' }}>
      {texto}
    </span>
  )
}

function Quadrinho({ tempo, nome, children }: { tempo: string; nome: string; children?: ReactNode }) {
  return (
    <figure className="min-w-0">
      <div className="relative overflow-hidden rounded-[10px] border border-white/10 bg-[linear-gradient(175deg,#46525e_0%,#2b333c_60%,#1b2026_100%)]"
        style={{ containerType: 'inline-size', aspectRatio: `1080 / ${ALTURA_QUADRO}` }}>
        {children}
      </div>
      <figcaption className="mt-1.5 text-[12px] leading-4 text-texto3"><span className="num font-semibold text-texto2">{tempo}</span>: {nome}</figcaption>
    </figure>
  )
}

/** O começo do vídeo em dois quadrinhos: o gancho (0–3 s) e, depois que ele some, o selo do desafio no lugar dele. */
export function CelularSelo({ texto, ligado, exemplo }: { texto: string; ligado: boolean; exemplo?: string }) {
  const vazio = !texto
  return (
    <div className="space-y-3" role="group" aria-label="Prévia do selo no começo do vídeo">
      <Quadrinho tempo="0–3 s" nome="gancho">
        <span className="absolute inset-x-0 flex justify-center" style={{ top: cqw(250) }}>
          <span className="bg-[#FFE14D] text-center font-titulo font-extrabold leading-none text-[#111]" style={{ fontSize: cqw(58), padding: `${cqw(14)} ${cqw(22)}`, borderRadius: cqw(10) }}>O GANCHO DO VÍDEO</span>
        </span>
      </Quadrinho>
      <Quadrinho tempo="depois" nome={ligado ? 'selo por 3 s' : 'sem selo'}>
        {ligado && <PilulaVideo texto={vazio ? (exemplo || 'SEU TEXTO') : texto} vazio={vazio} />}
      </Quadrinho>
      <p className="text-[12px] leading-[18px] text-texto3">
        {!ligado ? 'Desligado: nada aparece no vídeo.' : vazio ? 'Escreva o texto do selo ao lado.' : 'Mesmo tamanho e lugar do vídeo em pé: no topo, à esquerda.'}
      </p>
    </div>
  )
}

const UNIDADES = ['R$', 'kg', 'seguidores', 'km', 'livros', 'horas']
const NOME_TIPO: Record<TipoDesafio, string> = { dias: 'Dias seguidos', episodio: 'Episódio', meta: 'Meta com número', texto: 'Texto fixo' }

/** Número com separador de milhar ("10.000", "92,5"): aceita vírgula ou ponto e formata ao sair do campo. */
function CampoNumero({ id, valor, mudar, unidade, lado, casas = 0, placeholder, descrito }: { id: string; valor: number | null; mudar: (v: number | null) => void; unidade?: string; lado?: 'antes' | 'depois'; casas?: number; placeholder?: string; descrito?: string }) {
  const fmt = (v: number | null) => (v == null ? '' : fmtNum(v, casas))
  const [texto, setTexto] = useState(() => fmt(valor))
  const [focado, setFocado] = useState(false)
  useEffect(() => { if (!focado) setTexto(fmt(valor)) }, [valor, focado, casas]) // eslint-disable-line react-hooks/exhaustive-deps
  if (unidade === 'R$') return <CampoDinheiro id={id} valor={valor} mudar={mudar} placeholder={placeholder} descrito={descrito} />
  const invalido = texto.trim() !== '' && lerDinheiro(texto) === null
  return (
    <div className="flex items-center gap-2">
      {unidade && lado === 'antes' && <span className="text-[13px] text-texto2">{unidade}</span>}
      <input id={id} inputMode="decimal" autoComplete="off" className={cx('campo num min-w-0 flex-1', invalido && '!border-erro')} value={texto} placeholder={placeholder}
        aria-describedby={descrito} aria-invalid={invalido || undefined}
        onFocus={() => setFocado(true)}
        onChange={(e) => { setTexto(e.target.value); mudar(lerDinheiro(e.target.value)) }}
        onBlur={() => { setFocado(false); const n = lerDinheiro(texto); setTexto(n === null ? (texto.trim() ? texto : '') : fmt(n)) }} />
      {unidade && lado !== 'antes' && <span className="text-[13px] text-texto2">{unidade}</span>}
    </div>
  )
}

const EXEMPLOS_TEXTO = ['100 DIAS DE TREINO', 'SÉRIE: VIAGEM', 'TEMPORADA 2']
const DICA_TIPO: Record<TipoDesafio, string> = {
  meta: 'A tela Hoje mostra o andamento e pergunta o valor do dia.',
  dias: 'A tela Hoje mostra o dia e quanto falta.',
  episodio: 'O número do episódio entra no selo de cada lote.',
  texto: 'O mesmo texto em todos os vídeos.',
}

/** Abre "Começar novo ciclo" sozinho quando o link do Hoje ou da revisão pede (?novo_ciclo=1). Lê uma vez só. */
function pedidoNovoCiclo(): boolean {
  try {
    const q = new URLSearchParams(window.location.search)
    if (q.get('novo_ciclo') !== '1') return false
    q.delete('novo_ciclo')
    history.replaceState(history.state, '', `${window.location.pathname}?${q.toString()}${window.location.hash}`)
    return true
  } catch {
    return false
  }
}

/** Configurações › Canal › Desafio do canal. Salva junto com a página (como a série antiga). */
export const DesafioCanal = forwardRef<ControleSalvar, { canal: string; nomeCanal: string; aoMudar: (mudou: boolean) => void; tipoCanal?: TipoCanal }>(function DesafioCanal({ canal, nomeCanal, aoMudar, tipoCanal }, ref) {
  const toast = useToast()
  const confirmar = useConfirmar()
  const id = useId()
  const hoje = diaISO()
  const { dados, setDados, carregando } = useDados(() => api.desafio(canal), [canal])
  const [f, setF] = useState<Desafio | null>(null)
  const [ciclo, setCiclo] = useState<null | { comeco: string; prazo: string; alvo: number | null; nome: string }>(null)
  const [fechando, setFechando] = useState(false)
  const [verModelos, setVerModelos] = useState(false)
  const campoTexto = useRef<HTMLInputElement>(null)
  const chegou = useRef(false)
  useEffect(() => { setF(null) }, [canal])
  useEffect(() => { if (dados && !f) setF({ ...PADRAO, ...dados }) }, [dados, f])
  // veio de um link (#serie): a seção só tem a altura certa agora; rola de novo e abre o novo ciclo se pedido
  const pronto = !!f
  useEffect(() => {
    if (!pronto || !dados || chegou.current) return
    chegou.current = true
    const abrir = pedidoNovoCiclo()
    if (window.location.hash === '#serie' || abrir) setTimeout(() => document.getElementById('serie')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 120)
    if (abrir && dados.estado.terminou) abrirCiclo()
  }, [pronto]) // eslint-disable-line react-hooks/exhaustive-deps
  const campos = (x: Desafio) => JSON.stringify([x.ligado, x.tipo, x.nome, x.texto, x.vale_para, x.comeco, x.total_dias, x.n, x.avancar, x.alvo, x.inicial, x.unidade, x.unidade_lado, x.casas, x.registro, x.sentido, x.prazo, x.pergunta, x.pedir_na_revisao, x.ouvir_no_video, x.feito])
  const mudou = !!f && !!dados && campos(f) !== campos({ ...PADRAO, ...dados })
  useEffect(() => { aoMudar(mudou) }, [mudou]) // eslint-disable-line react-hooks/exhaustive-deps
  useImperativeHandle(ref, () => ({ salvar, desfazer: () => { if (dados) setF({ ...PADRAO, ...dados }) } }))
  async function salvar() {
    if (!f || !mudou) return true
    try {
      const { dias: _d, dias_em: _e, ciclos_anteriores: _c, ...resto } = f
      const r = await api.salvarDesafio(canal, resto)
      setDados(r)
      setF({ ...PADRAO, ...r })
      toast.ok(f.ligado ? `Desafio de ${nomeCanal} salvo. O selo entra nos próximos vídeos.` : `Desafio de ${nomeCanal} salvo (desligado: nada aparece).`)
      return true
    } catch (e) {
      toast.erro(e)
      return false
    }
  }
  function abrirCiclo() {
    const base = dados
    if (!base) return
    const s = base.sugestao_novo_ciclo
    setCiclo({ comeco: s?.comeco ?? hoje, prazo: s?.prazo ?? '', alvo: s?.alvo ?? base.alvo, nome: s?.nome ?? base.nome })
  }
  async function confirmarCiclo() {
    if (!ciclo) return
    setFechando(true)
    try {
      const r = await api.novoCicloDesafio(canal, { comeco: ciclo.comeco, prazo: ciclo.prazo, alvo: ciclo.alvo ?? undefined, nome: ciclo.nome })
      setDados(r)
      setF({ ...PADRAO, ...r })
      setCiclo(null)
      toast.ok('Novo ciclo começado. O resultado do anterior ficou guardado.')
    } catch (e) {
      toast.erro(e)
    } finally {
      setFechando(false)
    }
  }
  if (!f) return carregando ? <Esqueleto className="h-48" /> : <p className="text-[13px] text-texto3">Não consegui ler o desafio deste canal.</p>

  /** Meta com unidade ou jeito de anotar diferente do salvo: o "Já feito" não vale para a meta nova (8.400 R$ não
   * vira 8.400 seguidores). Volta para o valor no começo (valor atual) ou 0 (soma). Igual ao salvo: o salvo. */
  function ajustarFeito(x: Desafio): Desafio {
    if (x.tipo !== 'meta' || !dados) return x
    if (dados.tipo === 'meta' && x.unidade === dados.unidade && x.registro === dados.registro) return { ...x, feito: dados.feito }
    return { ...x, feito: x.registro === 'valor_atual' ? x.inicial : 0 }
  }
  const set = (p: Partial<Desafio>) => setF((x) => (x ? { ...x, ...p } : x))
  const setAjustando = (p: Partial<Desafio>) => setF((x) => (x ? ajustarFeito({ ...x, ...p }) : x))
  const motorista = tipoCanal === 'motorista'
  const podcast = tipoCanal === 'podcast'
  const salvoMeta = !!dados && dados.tipo === 'meta'
  const trocouMedida = salvoMeta && f.tipo === 'meta' && (f.unidade !== dados!.unidade || f.registro !== dados!.registro)
  // trocar a unidade ou o jeito de anotar começa do zero ao salvar (o anotado vai para "Ciclos anteriores")
  const recomeca = trocouMedida && Object.keys(dados!.dias ?? {}).length > 0
  const fp: Desafio = recomeca ? { ...f, dias: {} } : f
  const e = estado(fp, hoje)
  const cru = textoCru(fp, hoje)
  const selo = caber(cru).toUpperCase()
  const longo = cru.length > LIMITE_SELO
  const modelos = modelosDo(tipoCanal)
  const lado = f.unidade_lado
  const jaTem = !!dados?.ligado
  const terminouSalvo = !!dados?.ligado && (dados.tipo === 'dias' || dados.tipo === 'meta') && dados.estado.terminou
  const salvoAnt = dados ? comUnidade({ unidade: dados.unidade, unidade_lado: dados.unidade_lado, casas: dados.casas }, dados.estado.atual) : ''

  async function aplicarModelo(m: Modelo) {
    if (jaTem && !(await confirmar({
      titulo: `Trocar por “${m.titulo}”?`,
      texto: `O desafio de agora${dados?.nome ? ` (${dados.nome})` : ''} é trocado pelo modelo. Nada muda até você clicar em Salvar.${salvoMeta && Object.keys(dados!.dias ?? {}).length ? ` Se a unidade ou o jeito de anotar mudar, o que já foi anotado (${salvoAnt}) fica guardado em “Ciclos anteriores”.` : ''}`,
      confirmar: 'Trocar',
    }))) return
    setF((x) => (x ? ajustarFeito(m.aplicar(x, hoje)) : x))
    setVerModelos(false)
  }
  function trocarTipo(t: TipoDesafio) {
    const padraoAntes = TEXTOS_PADRAO.has(f!.texto) || f!.texto === 'DIA {n}/{de}'
    // Texto fixo não usa marcas: sai o texto com marcas e fica vazio para a pessoa escrever
    const temMarca = /\{[a-z_]+\}/.test(f!.texto)
    setAjustando({ tipo: t, ...(padraoAntes || (t === 'texto' && temMarca) ? { texto: textoPadrao(t, f!.unidade_lado) } : {}) })
  }
  function trocarUnidade(u: string) {
    const novoLado = u === 'R$' ? 'antes' : 'depois'
    const padraoAntes = TEXTOS_PADRAO.has(f!.texto)
    setAjustando({ unidade: u, unidade_lado: novoLado, casas: u === 'kg' ? 1 : 0, ...(padraoAntes ? { texto: textoPadrao('meta', novoLado) } : {}) })
  }
  function inserir(nome: string) {
    const el = campoTexto.current
    const t = paraTela(f!.texto, f!.tipo)
    const a = el?.selectionStart ?? t.length
    const b = el?.selectionEnd ?? t.length
    const marca = `[${nome}]`
    set({ texto: doCampo(`${t.slice(0, a)}${marca}${t.slice(b)}`) })
    setTimeout(() => { el?.focus(); el?.setSelectionRange(a + marca.length, a + marca.length) }, 0)
  }
  const unidadeOutra = !UNIDADES.includes(f.unidade)
  const perguntaHoje = f.registro === 'somar' ? f.pergunta : `Quanto está hoje (${f.unidade})?`
  // terminou: o selo mostra o resultado até o prazo; o que foi anotado depois entra no próximo ciclo
  const depoisDoPrazo = f.tipo === 'meta' && e.terminou && Math.abs(f.feito - e.atual) > 0.004
  const fichaClasse = 'inline-flex h-7 items-center rounded-full border border-dashed border-linha2 px-2.5 text-[12px] text-texto2 hover:border-primario-borda hover:bg-primario-fundo hover:text-texto'

  const gradeModelos = (
    <div className="grid grid-cols-2 gap-2" role="group" aria-labelledby={`${id}-mod`}>
      {modelos.map((m, i) => (
        <button key={m.id} type="button" onClick={() => void aplicarModelo(m)}
          className="group flex min-h-[72px] min-w-0 flex-col items-start gap-2 rounded-xl border border-linha bg-painel2 p-3 text-left transition-[border-color,background-color,transform] duration-150 hover:border-primario-borda hover:bg-primario-fundo active:scale-[.98]">
          <span className="flex w-full items-center justify-between gap-1 text-[13px] font-semibold text-texto">{m.titulo}{i === 0 && <span className="rounded bg-primario-fundo px-1.5 text-[10px] font-semibold uppercase tracking-wide text-primario-claro">sugerido</span>}</span>
          <AmostraSelo texto={m.exemplo} />
        </button>
      ))}
    </div>
  )

  return (
    <div className="grid gap-6 md:grid-cols-[minmax(0,1fr)_216px]">
      <div className="min-w-0 space-y-5">
        {terminouSalvo && (
          <Aviso tipo="alerta" titulo={`${dados!.nome || 'O desafio'} terminou em ${dataCurta(dados!.estado.fim)}`}
            acao={<Botao tam="sm" icone={RotateCcw} disabled={mudou} title={mudou ? 'Salve as mudanças antes' : undefined} onClick={abrirCiclo}>Começar novo ciclo</Botao>}>
            {dados!.tipo === 'meta'
              ? <>Resultado: <span className="num font-semibold text-texto">{salvoAnt}</span>{dados!.alvo ? <> de <span className="num">{comUnidade(dados!, dados!.alvo)}</span></> : ''}{dados!.estado.batida ? ' · meta batida!' : ''}. </>
              : <>Foram <span className="num font-semibold text-texto">{dados!.estado.n} dias</span>. </>}
            O selo parou de contar e mostra o último dia. Nada muda até você começar um novo ciclo; o resultado fica guardado.
          </Aviso>
        )}
        <p className="text-[13px] leading-5 text-texto2">
          Um selo no começo dos vídeos para quem faz série ou desafio, como {modelos.slice(0, 3).map((m, i) => <span key={m.id}>{i ? (i === 2 ? ' ou ' : ', ') : ''}“{m.exemplo}”</span>)}.
          {' '}<span className="text-texto">Opcional: desligado, nada aparece.</span>
        </p>
        {jaTem && !verModelos ? (
          <button type="button" onClick={() => setVerModelos(true)} className="text-[13px] font-medium text-primario-claro hover:underline">Trocar por um modelo…</button>
        ) : (
          <div>
            <div className="mb-1.5 flex items-center justify-between gap-2">
              <div className="rotulo !mb-0" id={`${id}-mod`}>{jaTem ? 'Trocar por um modelo' : 'Comece por um modelo'}</div>
              {jaTem && <button type="button" onClick={() => setVerModelos(false)} className="text-[12px] text-texto3 hover:text-texto">Fechar</button>}
            </div>
            {jaTem && <p className="mb-2 text-[12px] leading-[18px] text-texto3">O app pergunta antes de trocar o desafio de agora.</p>}
            {gradeModelos}
          </div>
        )}

        <Interruptor ligado={f.ligado} mudar={(v) => set({ ligado: v })} rotulo="Mostrar o selo do desafio nos vídeos"
          descricao="Uma pílula no topo por 3 segundos, logo depois do gancho." />

        {f.ligado && (
          <div className="space-y-5 border-t border-linha pt-4">
            <div>
              <div className="rotulo">Tipo</div>
              <Segmentado tam="sm" valor={f.tipo} mudar={trocarTipo} opcoes={(['meta', 'dias', 'episodio', 'texto'] as TipoDesafio[]).map((t) => ({ valor: t, rotulo: NOME_TIPO[t] }))} />
              <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">{DICA_TIPO[f.tipo]}</p>
            </div>
            {(f.tipo === 'meta' || f.tipo === 'dias') && (
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="rotulo" htmlFor={`${id}-nome`}>Nome (título na tela Hoje)</label>
                  <input id={`${id}-nome`} className="campo" value={f.nome} maxLength={60} placeholder={f.tipo === 'meta' ? (motorista ? 'Meta do ano' : 'Ex.: Meta de seguidores') : 'Ex.: 100 dias de treino'} onChange={(ev) => set({ nome: ev.target.value })} />
                </div>
              </div>
            )}

            {f.tipo === 'dias' && (
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="rotulo" htmlFor={`${id}-comeco`}>Começou em</label>
                  <input id={`${id}-comeco`} type="date" className="campo num [color-scheme:dark]" value={f.comeco} max={hoje} onChange={(ev) => set({ comeco: ev.target.value })} />
                  <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">{!f.comeco ? 'Esse dia é o “DIA 1”.' : e.terminou ? `Terminou no dia ${e.n}.` : `Hoje é o dia ${e.n}: é o número que sai no selo.`} Conta todos os dias, com ou sem vídeo.</p>
                </div>
                <div>
                  <label className="rotulo" htmlFor={`${id}-total`}>Quantos dias no total (opcional)</label>
                  <input id={`${id}-total`} type="number" min={0} className="campo num" value={f.total_dias || ''} placeholder="Ex.: 100"
                    onChange={(ev) => set({ total_dias: Math.max(0, Math.round(Number(ev.target.value) || 0)) })} />
                  <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">Com total, use [De] no texto: “DIA 12/100”.</p>
                </div>
              </div>
            )}

            {f.tipo === 'episodio' && (
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="rotulo" htmlFor={`${id}-ep`}>{f.avancar === 'por_lote' ? 'Número do próximo episódio' : 'Número do episódio'}</label>
                  <input id={`${id}-ep`} type="number" min={1} className="campo num" value={f.n || 1} onChange={(ev) => set({ n: Math.max(1, Math.round(Number(ev.target.value) || 1)) })} />
                </div>
                <div className="pt-1">
                  <Interruptor compacto ligado={f.avancar === 'por_lote'} mudar={(v) => set({ avancar: v ? 'por_lote' : 'manual' })} rotulo="Avançar sozinho"
                    descricao={f.avancar === 'por_lote'
                      ? 'Conta os seus lotes: passa para o próximo quando um lote é gerado pela 1ª vez. Lote apagado antes de gerar não gasta número.'
                      : podcast ? 'Desligado: o número fica o do EP do podcast original. Troque aqui ou na revisão de cada lote.' : 'Desligado: o número fica fixo até você trocar (aqui ou na revisão).'} />
                </div>
              </div>
            )}

            {f.tipo === 'meta' && (
              <div className="space-y-4">
                <div>
                  <div className="rotulo" id={`${id}-un`}>Unidade</div>
                  <div className="flex flex-wrap items-center gap-1.5" role="radiogroup" aria-labelledby={`${id}-un`}>
                    {UNIDADES.map((u) => (
                      <button key={u} type="button" role="radio" aria-checked={f.unidade === u} onClick={() => trocarUnidade(u)}
                        className={cx('h-8 rounded-full border px-3 text-[13px] transition-colors', f.unidade === u ? 'border-primario-borda bg-primario-fundo text-texto' : 'border-linha text-texto2 hover:text-texto')}>{u}</button>
                    ))}
                    <input aria-label="Outra unidade" className={cx('campo h-8 w-[130px] text-[13px]', unidadeOutra && 'border-primario-borda')} placeholder="Outra…" value={unidadeOutra ? f.unidade : ''} maxLength={16}
                      onChange={(ev) => trocarUnidade(ev.target.value)} />
                  </div>
                </div>
                {recomeca
                  ? <p className="-mt-2 text-[12px] leading-[18px] text-atencao">Ao salvar, o que já foi anotado ({salvoAnt}) fica guardado em “Ciclos anteriores” e a meta nova começa do zero.</p>
                  : trocouMedida && (dados!.feito || 0) > 0 && <p className="-mt-2 text-[12px] leading-[18px] text-atencao">A unidade ou o jeito de anotar mudou: o “{dados!.registro === 'somar' ? 'Já feito' : 'Valor atual'}” de antes ({comUnidade(dados!, dados!.feito)}) não vale para esta meta e começa do zero.</p>}
                <div>
                  <div className="rotulo">Como anota</div>
                  <Segmentado tam="sm" valor={f.registro} mudar={(v) => setAjustando({ registro: v })} opcoes={[
                    { valor: 'somar', rotulo: 'Somo o que fiz no dia' }, { valor: 'valor_atual', rotulo: 'Anoto o valor atual' }]} />
                  <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">{f.registro === 'somar' ? (motorista ? 'Ex.: faturamento, km rodados, livros lidos. Cada dia soma.' : 'Ex.: livros lidos, treinos, vendas. Cada dia soma.') : 'Ex.: peso, seguidores. Vale o último número anotado.'}</p>
                </div>
                {f.registro === 'valor_atual' && (
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <div className="rotulo">A meta é</div>
                      <Segmentado tam="sm" valor={f.sentido} mudar={(v) => set({ sentido: v })} opcoes={[{ valor: 'subir', rotulo: 'Subir' }, { valor: 'descer', rotulo: 'Descer' }]} />
                    </div>
                    <div>
                      <label className="rotulo" htmlFor={`${id}-ini`}>Valor no começo</label>
                      <CampoNumero id={`${id}-ini`} valor={f.inicial} mudar={(v) => setF((x) => (x ? { ...x, inicial: v ?? 0, feito: (trocouMedida || !salvoMeta) && x.feito === x.inicial ? v ?? 0 : x.feito } : x))} unidade={f.unidade} lado={lado} casas={f.casas} placeholder={f.sentido === 'descer' ? 'Ex.: 92' : 'Ex.: 1.000'} />
                    </div>
                  </div>
                )}
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="rotulo" htmlFor={`${id}-alvo`}>Meta</label>
                    <CampoNumero id={`${id}-alvo`} valor={f.alvo || null} mudar={(v) => set({ alvo: v ?? 0 })} unidade={f.unidade} lado={lado} casas={f.casas} placeholder={f.unidade === 'R$' ? '30.000' : '10.000'} />
                  </div>
                  <div>
                    <label className="rotulo" htmlFor={`${id}-feito`}>{f.registro === 'somar' ? (motorista && f.unidade === 'R$' ? 'Já faturou' : 'Já feito') : 'Valor atual'}</label>
                    <CampoNumero id={`${id}-feito`} valor={f.feito || null} mudar={(v) => set({ feito: v ?? 0 })} unidade={f.unidade} lado={lado} casas={f.casas} descrito={`${id}-feito-ajuda`} />
                    <p id={`${id}-feito-ajuda`} className="mt-1.5 text-[12px] leading-[18px] text-texto3">
                      {depoisDoPrazo
                        ? <>No fim do prazo ({dataCurta(e.fim).slice(0, 5)}) estava em <span className="num text-texto2">{comUnidade(f, e.atual)}</span>: é o que o selo mostra. O que foi anotado depois entra no novo ciclo.</>
                        : <>Muda sozinho com o “{perguntaHoje}” da tela Hoje.</>}
                    </p>
                  </div>
                </div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="rotulo" htmlFor={`${id}-mcomeco`}>Começou em</label>
                    <input id={`${id}-mcomeco`} type="date" className="campo num [color-scheme:dark]" value={f.comeco} max={hoje} onChange={(ev) => set({ comeco: ev.target.value })} />
                    <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">{!f.comeco ? 'Esse dia é o “DIA 1” do selo.' : e.terminou ? `Terminou no dia ${e.n}.` : `Hoje é o dia ${e.n}: é o número que sai no selo.`}</p>
                  </div>
                  <div>
                    <label className="rotulo" htmlFor={`${id}-prazo`}>Prazo (opcional)</label>
                    <div className="flex gap-2">
                      <input id={`${id}-prazo`} type="date" className="campo num min-w-0 flex-1 [color-scheme:dark]" value={f.prazo} onChange={(ev) => set({ prazo: ev.target.value })} />
                      {f.prazo ? <Botao tam="sm" variante="fantasma" onClick={() => set({ prazo: '' })}>Sem prazo</Botao> : <Botao tam="sm" variante="fantasma" onClick={() => set({ prazo: `${hoje.slice(0, 4)}-12-31` })}>Até 31/12</Botao>}
                    </div>
                    <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">{f.prazo ? 'No fim do prazo o selo para de contar e o app pergunta se você quer começar um novo ciclo.' : 'Sem prazo, o desafio continua contando até você mudar.'}</p>
                  </div>
                </div>
                {f.registro === 'somar' && (
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <label className="rotulo" htmlFor={`${id}-perg`}>Pergunta do dia</label>
                      <input id={`${id}-perg`} className="campo" value={f.pergunta} maxLength={80} placeholder="Quanto avançou hoje?" onChange={(ev) => set({ pergunta: ev.target.value })} />
                    </div>
                    <div className="pt-1">
                      <Interruptor compacto ligado={f.pedir_na_revisao} mudar={(v) => set({ pedir_na_revisao: v })} rotulo="Perguntar na revisão do lote"
                        descricao="Pede o valor do dia gravado antes de fixar o selo." />
                    </div>
                  </div>
                )}
              </div>
            )}

            {f.tipo !== 'texto' && (
              <div>
                <div className="rotulo">Vale para</div>
                <Segmentado tam="sm" valor={f.vale_para} mudar={(v) => set({ vale_para: v })} opcoes={[
                  { valor: 'os_dois', rotulo: 'Cortes e edição completa' }, { valor: 'cortes', rotulo: 'Só cortes' }, { valor: 'edicao', rotulo: 'Só edição completa' }]} />
              </div>
            )}

            <div>
              <label className="rotulo" htmlFor={`${id}-texto`}>Texto do selo</label>
              <input ref={campoTexto} id={`${id}-texto`} className={cx('campo num', longo && 'border-atencao/60')} value={paraTela(f.texto, f.tipo)} maxLength={80} spellCheck={false}
                placeholder={f.tipo === 'texto' ? `Ex.: ${EXEMPLOS_TEXTO[0]}` : paraTela(textoPadrao(f.tipo, lado), f.tipo)} onChange={(ev) => set({ texto: doCampo(ev.target.value) })}
                aria-describedby={`${id}-texto-ajuda`} />
              <div className="mt-2 flex flex-wrap items-center gap-1.5">
                {f.tipo === 'texto'
                  ? <><span className="text-[12px] text-texto3">Exemplos:</span>{EXEMPLOS_TEXTO.map((t) => (
                      <button key={t} type="button" onClick={() => set({ texto: t })} className={fichaClasse}>{t}</button>))}</>
                  : MARCAS.filter((m) => m.tipos.includes(f.tipo) && (m.chave !== 'de' || f.total_dias > 0)).map((m) => (
                      <button key={m.nome} type="button" onClick={() => inserir(m.nome)} title={`[${m.nome}]: ${m.ajuda}`} className={fichaClasse}>+ {m.nome}</button>
                    ))}
              </div>
              <p id={`${id}-texto-ajuda`} className={cx('mt-1.5 text-[12px] leading-[18px]', longo ? 'text-atencao' : 'text-texto3')}>
                {longo ? `Passou de ${LIMITE_SELO} caracteres (${cru.length}): no vídeo sai “${selo}”. Encurte o texto.`
                  : f.tipo === 'texto' ? 'Sai igual em todos os vídeos, em letra maiúscula.' : 'O que está entre colchetes vira o número de verdade no vídeo.'}
              </p>
            </div>
          </div>
        )}

        {f.ciclos_anteriores.length > 0 && (
          <div>
            <div className="rotulo flex items-center gap-1.5"><History className="h-3.5 w-3.5" aria-hidden />Ciclos anteriores</div>
            <ul className="divide-y divide-linha rounded-xl border border-linha">
              {[...f.ciclos_anteriores].reverse().map((c) => (
                <li key={`${c.comeco}-${c.fim}`} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2 text-[13px]">
                  <span className="font-medium text-texto">{c.nome || NOME_TIPO[c.tipo]}</span>
                  <span className="num text-texto3">{dataCurta(c.comeco) || '…'} – {dataCurta(c.fim)}</span>
                  <span className="num ml-auto text-texto2">{c.tipo === 'meta' ? `${comUnidade(c, c.feito)}${c.alvo ? ` de ${comUnidade(c, c.alvo)}` : ''}` : `${c.dias_total} dias`}{c.batida && <span className="ml-1.5 text-sucesso">· meta batida</span>}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      <div className="md:sticky md:top-[120px] md:self-start">
        <CelularSelo texto={selo} ligado={f.ligado} exemplo={f.tipo === 'texto' ? EXEMPLOS_TEXTO[0] : undefined} />
      </div>

      <Modal aberto={!!ciclo} fechar={() => setCiclo(null)} titulo="Começar novo ciclo"
        rodape={<><Botao variante="fantasma" onClick={() => setCiclo(null)}>Cancelar</Botao><Botao variante="primario" carregando={fechando} onClick={confirmarCiclo}>Começar</Botao></>}>
        {ciclo && (
          <div className="space-y-4">
            <p className="text-[13px] leading-5 text-texto2">O ciclo que terminou fica guardado em “Ciclos anteriores”. O novo começa no “DIA 1”{f.tipo === 'meta' ? ` com ${f.registro === 'somar' ? 'o feito zerado' : 'o valor atual como valor no começo'}` : ''}.</p>
            {f.tipo === 'meta' && (
              <div>
                <label className="rotulo" htmlFor={`${id}-cnome`}>Nome</label>
                <input id={`${id}-cnome`} className="campo" value={ciclo.nome} maxLength={60} onChange={(ev) => setCiclo({ ...ciclo, nome: ev.target.value })} />
              </div>
            )}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="rotulo" htmlFor={`${id}-ccomeco`}>Começa em</label>
                <input id={`${id}-ccomeco`} type="date" className="campo num [color-scheme:dark]" value={ciclo.comeco} onChange={(ev) => setCiclo({ ...ciclo, comeco: ev.target.value })} />
              </div>
              <div>
                <label className="rotulo" htmlFor={`${id}-cprazo`}>Prazo</label>
                <input id={`${id}-cprazo`} type="date" className="campo num [color-scheme:dark]" value={ciclo.prazo} onChange={(ev) => setCiclo({ ...ciclo, prazo: ev.target.value })} />
              </div>
            </div>
            {f.tipo === 'meta' && (
              <div>
                <label className="rotulo" htmlFor={`${id}-calvo`}>Nova meta</label>
                <CampoNumero id={`${id}-calvo`} valor={ciclo.alvo} mudar={(v) => setCiclo({ ...ciclo, alvo: v })} unidade={f.unidade} lado={lado} casas={f.casas} />
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  )
})

export type { DesafioUI }

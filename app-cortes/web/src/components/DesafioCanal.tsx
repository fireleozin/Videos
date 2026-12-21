import { forwardRef, useEffect, useId, useImperativeHandle, useRef, useState } from 'react'
import type { CSSProperties } from 'react'
import { History, RotateCcw } from 'lucide-react'
import { api } from '../api/client'
import type { Desafio, DesafioUI, TipoCanal, TipoDesafio } from '../api/types'
import { cx, diaISO } from '../lib/formato'
import { useDados } from '../lib/hooks'
import {
  LIMITE_SELO, MARCAS, PADRAO, TEXTOS_PADRAO, caber, comUnidade, dataCurta, doCampo, estado, modelosDo, paraTela, textoCru, textoPadrao,
} from '../lib/desafio'
import { CampoDinheiro } from './CampoDinheiro'
import { useToast } from './Toast'
import { Aviso, Botao, Esqueleto, Interruptor, Modal, Segmentado } from './ui'
import type { ControleSalvar } from './HashtagsCanal'

/** Pílula do selo como aparece no topo do vídeo (preto com borda amarela: é a cor do VÍDEO, não da interface). */
export function AmostraSelo({ texto, className, pequena, estilo }: { texto: string; className?: string; pequena?: boolean; estilo?: CSSProperties }) {
  return (
    <span style={estilo} className={cx('num inline-flex max-w-full items-center truncate rounded-full bg-[#111] font-titulo font-bold tracking-[0.01em] text-white shadow-[inset_0_0_0_2px_#FFC72C]',
      pequena ? 'h-6 px-2.5 text-[11px]' : 'h-8 px-3.5 text-[15px]', className)}>
      {texto || 'SEM TEXTO'}
    </span>
  )
}

/** Celular com o começo do vídeo: o gancho e, 3 s depois, o selo do desafio logo abaixo. */
export function CelularSelo({ texto, ligado }: { texto: string; ligado: boolean }) {
  return (
    <figure className="mx-auto w-[184px] shrink-0" aria-label="Prévia do selo no vídeo">
      <div className="relative aspect-[9/16] overflow-hidden rounded-[22px] border-[5px] border-[#1d1f24] bg-[linear-gradient(170deg,#3b4652_0%,#27303a_45%,#15191e_100%)] shadow-[0_10px_30px_rgba(0,0,0,.35)]">
        <div className="absolute inset-x-0 top-[13%] flex flex-col items-center gap-1.5 px-2.5">
          <span className="rounded-[4px] bg-[#FFE14D] px-1.5 py-0.5 text-center font-titulo text-[10px] font-extrabold leading-[13px] text-[#111]">O GANCHO DO VÍDEO</span>
          {ligado ? <AmostraSelo texto={texto} pequena className="!h-5 !px-2" estilo={{ fontSize: `${Math.max(6.5, Math.min(10, 172 / (Math.max(texto.length, 1) * 0.64)))}px` }} /> : <span className="text-[10px] text-white/50">sem selo</span>}
        </div>
        <div className="absolute inset-x-0 bottom-[22%] text-center font-titulo text-[11px] font-extrabold text-white [text-shadow:0_1px_2px_#000]">LEGENDA AQUI</div>
      </div>
      <figcaption className="mt-2 text-center text-[11px] leading-4 text-texto3">{ligado ? 'Aparece 3 s logo depois do gancho' : 'Desligado: nada aparece'}</figcaption>
    </figure>
  )
}

const UNIDADES = ['R$', 'kg', 'seguidores', 'km', 'livros', 'horas']
const NOME_TIPO: Record<TipoDesafio, string> = { dias: 'Dias seguidos', episodio: 'Episódio', meta: 'Meta com número', texto: 'Texto fixo' }

function CampoNumero({ id, valor, mudar, unidade, lado, casas = 0, placeholder, descrito }: { id: string; valor: number | null; mudar: (v: number | null) => void; unidade?: string; lado?: 'antes' | 'depois'; casas?: number; placeholder?: string; descrito?: string }) {
  if (unidade === 'R$') return <CampoDinheiro id={id} valor={valor} mudar={mudar} placeholder={placeholder} descrito={descrito} />
  return (
    <div className="flex items-center gap-2">
      {unidade && lado === 'antes' && <span className="text-[13px] text-texto2">{unidade}</span>}
      <input id={id} type="number" inputMode="decimal" step={casas ? 0.1 : 1} className="campo num min-w-0 flex-1" value={valor ?? ''} placeholder={placeholder} aria-describedby={descrito}
        onChange={(e) => mudar(e.target.value === '' ? null : Number(e.target.value))} />
      {unidade && lado !== 'antes' && <span className="text-[13px] text-texto2">{unidade}</span>}
    </div>
  )
}

/** Configurações › Canal › Desafio do canal. Salva junto com a página (como a série antiga). */
export const DesafioCanal = forwardRef<ControleSalvar, { canal: string; nomeCanal: string; aoMudar: (mudou: boolean) => void; tipoCanal?: TipoCanal }>(function DesafioCanal({ canal, nomeCanal, aoMudar, tipoCanal }, ref) {
  const toast = useToast()
  const id = useId()
  const hoje = diaISO()
  const { dados, setDados, carregando } = useDados(() => api.desafio(canal), [canal])
  const [f, setF] = useState<Desafio | null>(null)
  const [ciclo, setCiclo] = useState<null | { comeco: string; prazo: string; alvo: number | null; nome: string }>(null)
  const [fechando, setFechando] = useState(false)
  const campoTexto = useRef<HTMLInputElement>(null)
  useEffect(() => { setF(null) }, [canal])
  useEffect(() => { if (dados && !f) setF({ ...PADRAO, ...dados }) }, [dados, f])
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
  const set = (p: Partial<Desafio>) => setF((x) => (x ? { ...x, ...p } : x))
  const motorista = tipoCanal === 'motorista'
  // trocar a unidade ou o jeito de anotar começa do zero ao salvar (o anotado vai para "Ciclos anteriores")
  const recomeca = !!dados && f.tipo === 'meta' && Object.keys(dados.dias ?? {}).length > 0 && (f.unidade !== dados.unidade || f.registro !== dados.registro)
  const fp: Desafio = recomeca ? { ...f, dias: {} } : f
  const e = estado(fp, hoje)
  const cru = textoCru(fp, hoje)
  const selo = caber(cru).toUpperCase()
  const longo = cru.length > LIMITE_SELO
  const modelos = modelosDo(tipoCanal)
  const lado = f.unidade_lado
  const temCiclo = f.tipo === 'dias' || f.tipo === 'meta'

  function trocarTipo(t: TipoDesafio) {
    const padraoAntes = TEXTOS_PADRAO.has(f!.texto) || f!.texto === 'DIA {n}/{de}'
    set({ tipo: t, ...(padraoAntes ? { texto: textoPadrao(t, f!.unidade_lado) } : {}) })
  }
  function trocarUnidade(u: string) {
    const novoLado = u === 'R$' ? 'antes' : 'depois'
    const padraoAntes = TEXTOS_PADRAO.has(f!.texto)
    set({ unidade: u, unidade_lado: novoLado, casas: u === 'kg' ? 1 : 0, ...(padraoAntes ? { texto: textoPadrao('meta', novoLado) } : {}) })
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

  return (
    <div className="grid gap-6 md:grid-cols-[minmax(0,1fr)_184px]">
      <div className="min-w-0 space-y-5">
        <p className="text-[13px] leading-5 text-texto2">
          Um selo no começo dos vídeos para quem faz série ou desafio, como “DIA 12”, “EP 5” ou “META 10K: 4.200 SEGUIDORES”.
          Com o selo ligado, a tela Hoje mostra o andamento. <span className="text-texto">Opcional: desligado, nada aparece.</span>
        </p>
        <div>
          <div className="rotulo" id={`${id}-mod`}>Comece por um modelo</div>
          <div className="grid grid-cols-2 gap-2" role="group" aria-labelledby={`${id}-mod`}>
            {modelos.map((m, i) => (
              <button key={m.id} type="button" onClick={() => setF((x) => (x ? m.aplicar(x, hoje) : x))}
                className="group flex min-h-[72px] flex-col items-start gap-2 rounded-xl border border-linha bg-painel2 p-3 text-left transition-[border-color,background-color,transform] duration-150 hover:border-primario-borda hover:bg-primario-fundo active:scale-[.98]">
                <span className="flex w-full items-center justify-between gap-1 text-[13px] font-semibold text-texto">{m.titulo}{i === 0 && <span className="rounded bg-primario-fundo px-1.5 text-[10px] font-semibold uppercase tracking-wide text-primario-claro">sugerido</span>}</span>
                <AmostraSelo texto={m.exemplo} pequena />
              </button>
            ))}
          </div>
        </div>

        <Interruptor ligado={f.ligado} mudar={(v) => set({ ligado: v })} rotulo="Mostrar o selo do desafio nos vídeos"
          descricao="Uma pílula no topo por 3 segundos, logo depois do gancho." />

        {f.ligado && (
          <div className="space-y-5 border-t border-linha pt-4">
            <div>
              <div className="rotulo">Tipo</div>
              <Segmentado tam="sm" valor={f.tipo} mudar={trocarTipo} opcoes={(['meta', 'dias', 'episodio', 'texto'] as TipoDesafio[]).map((t) => ({ valor: t, rotulo: NOME_TIPO[t] }))} />
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              {f.tipo !== 'texto' && f.tipo !== 'episodio' && (
                <div>
                  <label className="rotulo" htmlFor={`${id}-nome`}>Nome (título na tela Hoje)</label>
                  <input id={`${id}-nome`} className="campo" value={f.nome} maxLength={60} placeholder={f.tipo === 'meta' ? (motorista ? 'Meta do ano' : 'Ex.: Meta de seguidores') : 'Ex.: 100 dias de treino'} onChange={(ev) => set({ nome: ev.target.value })} />
                </div>
              )}
            </div>

            {f.tipo === 'dias' && (
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="rotulo" htmlFor={`${id}-comeco`}>Começou em</label>
                  <input id={`${id}-comeco`} type="date" className="campo num [color-scheme:dark]" value={f.comeco} max={hoje} onChange={(ev) => set({ comeco: ev.target.value })} />
                  <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">{f.comeco ? `Hoje é o dia ${e.n}.` : 'Esse dia é o “DIA 1”.'} Conta todos os dias, com ou sem vídeo.</p>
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
                  <label className="rotulo" htmlFor={`${id}-ep`}>Número do próximo episódio</label>
                  <input id={`${id}-ep`} type="number" min={1} className="campo num" value={f.n || 1} onChange={(ev) => set({ n: Math.max(1, Math.round(Number(ev.target.value) || 1)) })} />
                </div>
                <div className="pt-1">
                  <Interruptor compacto ligado={f.avancar === 'por_lote'} mudar={(v) => set({ avancar: v ? 'por_lote' : 'manual' })} rotulo="Avançar sozinho"
                    descricao="O número passa para o próximo quando um lote é gerado pela 1ª vez. Lote apagado antes de gerar não gasta número; na revisão dá para trocar." />
                </div>
                <p className="text-[12px] leading-[18px] text-texto3 sm:col-span-2">Conta os seus lotes. Para citar o episódio do podcast original, escreva no gancho ou na descrição.</p>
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
                {recomeca && <p className="-mt-2 text-[12px] leading-[18px] text-atencao">Ao salvar, o que já foi anotado ({comUnidade({ unidade: dados!.unidade, unidade_lado: dados!.unidade_lado, casas: dados!.casas }, dados!.estado.atual)}) fica guardado em “Ciclos anteriores” e a meta nova começa do zero.</p>}
                <div>
                  <div className="rotulo">Como anota</div>
                  <Segmentado tam="sm" valor={f.registro} mudar={(v) => set({ registro: v, ...(v === 'valor_atual' && f.registro !== 'valor_atual' ? { feito: f.inicial } : {}) })} opcoes={[
                    { valor: 'somar', rotulo: 'Somo o que fiz no dia' }, { valor: 'valor_atual', rotulo: 'Anoto o valor atual' }]} />
                  <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">{f.registro === 'somar' ? 'Ex.: faturamento, km rodados, livros lidos. Cada dia soma.' : 'Ex.: peso, seguidores. Vale o último número anotado.'}</p>
                </div>
                {f.registro === 'valor_atual' && (
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <div className="rotulo">A meta é</div>
                      <Segmentado tam="sm" valor={f.sentido} mudar={(v) => set({ sentido: v })} opcoes={[{ valor: 'subir', rotulo: 'Subir' }, { valor: 'descer', rotulo: 'Descer' }]} />
                    </div>
                    <div>
                      <label className="rotulo" htmlFor={`${id}-ini`}>Valor no começo</label>
                      <CampoNumero id={`${id}-ini`} valor={f.inicial} mudar={(v) => set({ inicial: v ?? 0 })} unidade={f.unidade} lado={lado} casas={f.casas} placeholder={f.sentido === 'descer' ? 'Ex.: 92' : 'Ex.: 1.000'} />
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
                    <p id={`${id}-feito-ajuda`} className="mt-1.5 text-[12px] leading-[18px] text-texto3">Muda sozinho com o “{f.pergunta}” da tela Hoje.</p>
                  </div>
                </div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="rotulo" htmlFor={`${id}-mcomeco`}>Começou em</label>
                    <input id={`${id}-mcomeco`} type="date" className="campo num [color-scheme:dark]" value={f.comeco} max={hoje} onChange={(ev) => set({ comeco: ev.target.value })} />
                    <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">{f.comeco ? `Hoje é o dia ${e.n} (o [Dia] do selo).` : 'Esse dia é o “DIA 1” do selo.'}</p>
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
                placeholder={f.tipo === 'texto' ? 'Ex.: 100 DIAS DE TREINO' : paraTela(textoPadrao(f.tipo, lado), f.tipo)} onChange={(ev) => set({ texto: doCampo(ev.target.value) })}
                aria-describedby={`${id}-texto-ajuda`} />
              <div className="mt-2 flex flex-wrap gap-1.5">
                {MARCAS.filter((m) => m.tipos.includes(f.tipo) && (m.chave !== 'de' || f.total_dias > 0)).map((m) => (
                  <button key={m.nome} type="button" onClick={() => inserir(m.nome)} title={`[${m.nome}]: ${m.ajuda}`}
                    className="inline-flex h-7 items-center rounded-full border border-dashed border-linha2 px-2.5 text-[12px] text-texto2 hover:border-primario-borda hover:bg-primario-fundo hover:text-texto">+ {m.nome}</button>
                ))}
              </div>
              <p id={`${id}-texto-ajuda`} className={cx('mt-1.5 text-[12px] leading-[18px]', longo ? 'text-atencao' : 'text-texto3')}>
                {longo ? `Passou de ${LIMITE_SELO} caracteres (${cru.length}): no vídeo sai “${selo}”. Encurte o texto.` : 'O que está entre colchetes vira o número de verdade no vídeo.'}
              </p>
            </div>
          </div>
        )}

        {temCiclo && f.ligado && e.terminou && (
          <Aviso tipo="alerta" titulo={`${f.nome || 'O desafio'} terminou em ${dataCurta(e.fim)}`}
            acao={<Botao tam="sm" icone={RotateCcw} disabled={mudou} title={mudou ? 'Salve as mudanças antes' : undefined}
              onClick={() => { const s = dados?.sugestao_novo_ciclo; setCiclo({ comeco: s?.comeco ?? hoje, prazo: s?.prazo ?? '', alvo: s?.alvo ?? f.alvo, nome: s?.nome ?? f.nome }) }}>Começar novo ciclo</Botao>}>
            O selo parou de contar e mostra o último dia{f.tipo === 'meta' ? ` (${comUnidade(f, e.atual)}${f.alvo ? ` de ${comUnidade(f, f.alvo)}` : ''})` : ''}. Nada muda até você começar um novo ciclo; o resultado fica guardado.
          </Aviso>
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
        <CelularSelo texto={selo} ligado={f.ligado} />
      </div>

      <Modal aberto={!!ciclo} fechar={() => setCiclo(null)} titulo="Começar novo ciclo"
        rodape={<><Botao variante="fantasma" onClick={() => setCiclo(null)}>Cancelar</Botao><Botao carregando={fechando} onClick={confirmarCiclo}>Começar</Botao></>}>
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

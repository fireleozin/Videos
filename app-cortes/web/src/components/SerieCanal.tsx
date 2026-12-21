import { forwardRef, useEffect, useId, useImperativeHandle, useRef, useState } from 'react'
import { api } from '../api/client'
import type { SeloSerie } from '../api/types'
import { cx, diaISO } from '../lib/formato'
import { useDados } from '../lib/hooks'
import { CampoDinheiro } from './CampoDinheiro'
import { useToast } from './Toast'
import { Esqueleto, Interruptor, Segmentado } from './ui'
import type { ControleSalvar } from './HashtagsCanal'

type Tipo = NonNullable<SeloSerie['tipo']>
export const TEXTO_PADRAO: Record<Tipo, string> = { dia: 'DIA {n} · META {total_curto}: R$ {acumulado}', episodio: 'EP {n}', livre: '' }

/** 1.7.2: "Faturado" só no canal Motorista de app; nos outros, "Já feito" (a série serve para qualquer meta). */
const nomeAcumulado = (motorista: boolean) => (motorista ? 'Faturado' : 'Já feito')
function fichas(tipo: Tipo, motorista: boolean): [string, string][] {
  if (tipo === 'dia') return [['Dia', '{n}'], ['Meta', '{total_curto}'], [nomeAcumulado(motorista), '{acumulado}'], ['%', '{pct}']]
  return tipo === 'episodio' ? [['Episódio', '{n}']] : []
}

/** O campo mostra "[Dia]" em vez de "{n}" (o motor guarda as marcas entre chaves). */
function paraTela(texto: string, tipo: Tipo, motorista = false): string {
  const nomes: Record<string, string> = { n: tipo === 'episodio' ? 'Episódio' : 'Dia', total_curto: 'Meta', acumulado: nomeAcumulado(motorista), pct: '%' }
  return texto.replace(/\{(n|total_curto|acumulado|pct)\}/g, (_, k: string) => `[${nomes[k]}]`)
}
function doCampo(texto: string): string {
  const marcas: Record<string, string> = { dia: '{n}', 'episódio': '{n}', episodio: '{n}', meta: '{total_curto}', faturado: '{acumulado}', 'já feito': '{acumulado}', 'ja feito': '{acumulado}', '%': '{pct}' }
  return texto.replace(/\[(dia|episódio|episodio|meta|faturado|já feito|ja feito|%)\]/gi, (m, k: string) => marcas[k.toLowerCase()] ?? m)
}

const fmtNum = (v: number) => (Number.isFinite(v) ? Math.round(Math.abs(v)).toLocaleString('pt-BR') : '')
function fmtCurto(v: number) {
  if (v >= 1e6) return `${(v / 1e6).toFixed(1).replace(/\.0$/, '').replace('.', ',')}M`
  if (v >= 1000) return `${(v / 1000).toFixed(1).replace(/\.0$/, '').replace('.', ',')}K`
  return fmtNum(v)
}

/** Dia da série hoje ("Dia N": o dia do começo é o 1). */
export function diaDaSerie(s: Pick<SeloSerie, 'comeco' | 'n'>): number {
  if (!s.comeco || !/^\d{4}-\d{2}-\d{2}$/.test(s.comeco)) return s.n || 1
  const [a, m, d] = s.comeco.split('-').map(Number)
  const hoje = new Date(); hoje.setHours(0, 0, 0, 0)
  return Math.max(1, Math.round((hoje.getTime() - new Date(a, m - 1, d).getTime()) / 86400000) + 1)
}

/** O texto como vai sair no vídeo (mesmas regras do motor: renderizar.texto_serie). */
export function textoDoSelo(s: SeloSerie): string {
  const n = s.tipo === 'dia' || !s.tipo ? diaDaSerie(s) : s.n
  const total = Number(s.valor_total) || 0
  const acc = Number(s.acumulado) || 0
  const v: Record<string, string> = {
    n: fmtNum(n), dia_n: fmtNum(n), acumulado: fmtNum(acc), total: fmtNum(total), valor_total: fmtNum(total),
    total_curto: fmtCurto(total), falta: fmtNum(Math.max(total - acc, 0)), pct: total > 0 ? `${Math.round(Math.min(Math.max(acc / total * 100, 0), 999))}%` : '',
  }
  return (s.texto || '').replace(/\{(\w+)\}/g, (m, k) => v[k] ?? m).toUpperCase().slice(0, 40).trim()
}

/** Pílula do selo como aparece no topo do vídeo. */
export function AmostraSelo({ texto, className }: { texto: string; className?: string }) {
  return (
    <span className={cx('num inline-flex h-8 max-w-full items-center truncate rounded-full bg-[#111] px-3.5 font-titulo text-[15px] font-bold tracking-[0.01em] text-white shadow-[inset_0_0_0_2px_#FFC72C]', className)}>
      {texto || 'SEM TEXTO'}
    </span>
  )
}

const BASE: SeloSerie = { ligado: false, tipo: 'dia', texto: TEXTO_PADRAO.dia, n: 1, acumulado: 0, valor_total: 0, comeco: '' }

/** O que a tela mostra ao abrir. 1.7.2: série nunca configurada num canal Podcast/entrevista começa em "Episódio N". */
function inicial(d: SeloSerie, podcast: boolean): SeloSerie {
  const nunca = !d.tipo && !d.ligado && (!d.texto || d.texto === 'DIA {n}' || d.texto === TEXTO_PADRAO.dia)
  if (podcast && nunca) return { ...BASE, ...d, tipo: 'episodio', texto: TEXTO_PADRAO.episodio }
  return { ...BASE, ...d, tipo: d.tipo ?? 'dia' }
}

/** Configurações › Canal › Série do canal: o selo "DIA 12 · META 30K" (desligado por padrão). Salva junto com a página. */
export const SerieCanal = forwardRef<ControleSalvar, { canal: string; nomeCanal: string; aoMudar: (mudou: boolean) => void; motorista?: boolean; podcast?: boolean }>(function SerieCanal({ canal, nomeCanal, aoMudar, motorista = false, podcast = false }, ref) {
  const toast = useToast()
  const id = useId()
  const { dados, setDados, carregando } = useDados(() => api.serie(canal), [canal])
  const [f, setF] = useState<SeloSerie | null>(null)
  const campoTexto = useRef<HTMLInputElement>(null)
  useEffect(() => { setF(null) }, [canal])
  useEffect(() => { if (dados && !f) setF(inicial(dados, podcast)) }, [dados, f]) // eslint-disable-line react-hooks/exhaustive-deps
  const original = dados ? inicial(dados, podcast) : null
  const campos = (x: SeloSerie) => JSON.stringify([x.ligado, x.tipo, x.texto, x.n, x.comeco, x.valor_total, x.acumulado])
  const mudou = !!f && !!original && campos(f) !== campos(original)
  useEffect(() => { aoMudar(mudou) }, [mudou]) // eslint-disable-line react-hooks/exhaustive-deps
  useImperativeHandle(ref, () => ({ salvar, desfazer: () => { if (original) setF(original) } }))
  async function salvar() {
    if (!f || !mudou) return true
    const t = f.tipo ?? 'dia'
    try {
      const r = await api.salvarSerie(canal, { ligado: f.ligado, tipo: t, texto: f.texto, n: f.n, comeco: f.comeco, valor_total: f.valor_total, acumulado: f.acumulado })
      setDados(r)
      setF({ ...BASE, ...r, tipo: r.tipo ?? t })
      toast.ok(f.ligado ? `Série de ${nomeCanal} salva. O selo entra nos próximos vídeos.` : `Série de ${nomeCanal} salva (selo desligado).`)
      return true
    } catch (e) {
      toast.erro(e)
      return false
    }
  }
  if (!f) return carregando ? <Esqueleto className="h-40" /> : <p className="text-[13px] text-texto3">Não consegui ler a série deste canal.</p>
  const tipo: Tipo = f.tipo ?? 'dia'
  const set = (p: Partial<SeloSerie>) => setF((x) => (x ? { ...x, ...p } : x))

  function trocarTipo(t: Tipo) {
    // texto ainda é o padrão de outro tipo: troca junto
    const ehPadrao = Object.values(TEXTO_PADRAO).includes(f!.texto) || !f!.texto
    set({ tipo: t, ...(ehPadrao ? { texto: TEXTO_PADRAO[t] } : {}) })
  }
  function inserir(nome: string) {
    const el = campoTexto.current
    const t = paraTela(f!.texto, tipo, motorista)
    const a = el?.selectionStart ?? t.length
    const b = el?.selectionEnd ?? t.length
    const marca = `[${nome}]`
    set({ texto: doCampo(`${t.slice(0, a)}${marca}${t.slice(b)}`) })
    setTimeout(() => { el?.focus(); el?.setSelectionRange(a + marca.length, a + marca.length) }, 0)
  }
  const exemplo = textoDoSelo({ ...f, tipo })

  return (
    <div>
      <Interruptor ligado={f.ligado} mudar={(v) => set({ ligado: v })} rotulo="Mostrar o selo da série nos vídeos"
        descricao="Uma pílula no topo do vídeo por 3 segundos, logo depois do gancho. Desligado, nada aparece." />
      <div className={cx('mt-3 space-y-4 border-t border-linha pt-4', !f.ligado && 'opacity-70')}>
        <div>
          <div className="rotulo">Tipo de série</div>
          <Segmentado valor={tipo} mudar={trocarTipo} opcoes={[
            { valor: 'dia', rotulo: motorista ? 'Dia N da meta' : 'Dia N' }, { valor: 'episodio', rotulo: 'Episódio N' }, { valor: 'livre', rotulo: 'Texto livre' },
          ]} />
        </div>
        {tipo === 'dia' && (
          <div className="grid grid-cols-3 gap-4">
            <div>
              <label className="rotulo" htmlFor={`${id}-comeco`}>Começou em</label>
              <input id={`${id}-comeco`} type="date" className="campo num [color-scheme:dark]" value={f.comeco || ''} max={diaISO()}
                onChange={(e) => set({ comeco: e.target.value })} aria-describedby={`${id}-comeco-ajuda`} />
              <p id={`${id}-comeco-ajuda`} className="mt-1.5 text-[12px] leading-[18px] text-texto3">{f.comeco ? `Hoje é o dia ${diaDaSerie(f)}.` : 'Esse dia é o “Dia 1”.'}</p>
            </div>
            <div>
              <label className="rotulo" htmlFor={`${id}-meta`}>{motorista ? 'Meta do ano' : 'Meta'}</label>
              <CampoDinheiro id={`${id}-meta`} valor={f.valor_total || null} mudar={(v) => set({ valor_total: v ?? 0 })} placeholder={motorista ? '30.000' : '10.000'} />
            </div>
            <div>
              <label className="rotulo" htmlFor={`${id}-acc`}>{motorista ? 'Já faturou' : 'Já feito'}</label>
              <CampoDinheiro id={`${id}-acc`} valor={f.acumulado || null} mudar={(v) => set({ acumulado: v ?? 0 })} descrito={`${id}-acc-ajuda`} />
              <p id={`${id}-acc-ajuda`} className="mt-1.5 text-[12px] leading-[18px] text-texto3">Soma sozinha com o “{motorista ? 'Quanto você fez hoje?' : 'Quanto avançou hoje?'}” da tela Hoje.</p>
            </div>
          </div>
        )}
        {tipo === 'episodio' && (
          <div className="max-w-[220px]">
            <label className="rotulo" htmlFor={`${id}-ep`}>Número do próximo episódio</label>
            <input id={`${id}-ep`} type="number" min={1} className="campo num" value={f.n || 1}
              onChange={(e) => set({ n: Math.max(1, Math.round(Number(e.target.value) || 1)) })} />
          </div>
        )}
        <div>
          <label className="rotulo" htmlFor={`${id}-texto`}>Texto do selo</label>
          <div className="flex flex-wrap items-center gap-2">
            <input ref={campoTexto} id={`${id}-texto`} className="campo num max-w-md flex-1" value={paraTela(f.texto, tipo, motorista)} maxLength={60} spellCheck={false}
              placeholder={tipo === 'livre' ? (motorista ? 'Ex.: RUMO AOS 30 MIL' : 'Ex.: TEMPORADA 2') : paraTela(TEXTO_PADRAO[tipo], tipo, motorista)} onChange={(e) => set({ texto: doCampo(e.target.value) })}
              aria-describedby={`${id}-texto-ajuda`} />
            {fichas(tipo, motorista).map(([nome, marca]) => (
              <button key={marca} type="button" onClick={() => inserir(nome)} title={`Põe [${nome}] no texto: no vídeo vira o número de verdade`}
                className="inline-flex h-8 items-center rounded-full border border-dashed border-linha2 px-3 text-[13px] text-texto2 hover:border-primario-borda hover:bg-primario-fundo hover:text-texto">
                + {nome}
              </button>
            ))}
          </div>
          {fichas(tipo, motorista).length > 0 && <p id={`${id}-texto-ajuda`} className="mt-1.5 text-[12px] leading-[18px] text-texto3">O que está entre colchetes vira o número de verdade no vídeo.</p>}
        </div>
        <div className="flex flex-wrap items-center gap-3 rounded-xl border border-linha bg-[#0b0c12] px-4 py-3">
          <span className="text-[12px] text-[#9aa0ad]">Exemplo de hoje:</span>
          <AmostraSelo texto={exemplo} />
        </div>
      </div>
    </div>
  )
})

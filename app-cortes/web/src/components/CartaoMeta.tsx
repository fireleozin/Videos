import { useEffect, useId, useState } from 'react'
import { Link } from 'react-router-dom'
import { CalendarDays, Check, Ear, Flag, Target } from 'lucide-react'
import { api } from '../api/client'
import { apiDia } from '../api/diaADia'
import type { OuvidoFechamento } from '../api/diaADia'
import type { DesafioUI } from '../api/types'
import { comUnidade, dataCurta, textoDoSelo } from '../lib/desafio'
import { diaISO } from '../lib/formato'
import { CampoDinheiro, dinheiro } from './CampoDinheiro'
import { useToast } from './Toast'
import { Barra, Botao, Cartao } from './ui'

/** Tela Hoje: o Desafio do canal (só com o selo ligado, tipo "dias" ou "meta"). 1.7.3: vale para qualquer canal; no
 * canal Motorista os textos continuam os de antes ("Meta do ano", "Quanto você fez hoje?", R$). */
export function CartaoMeta({ desafio: d, aoMudar, varios = false }: { desafio: DesafioUI; aoMudar: (d: DesafioUI) => void; varios?: boolean }) {
  const toast = useToast()
  const idT = useId()
  const hoje = diaISO()
  const canal = d.canal ?? ''
  const e = d.estado
  const jaSalvo = d.dias?.[hoje]
  const [valor, setValor] = useState<number | null>(jaSalvo ?? null)
  const [salvando, setSalvando] = useState(false)
  const [corrigindo, setCorrigindo] = useState(false)
  useEffect(() => { setValor(d.dias?.[hoje] ?? null) }, [d.dias, hoje])
  const reais = d.unidade === 'R$'
  // P3 (1.4.1): o valor que ele disse no fechamento do dia (só com R$)
  const [ouvido, setOuvido] = useState<OuvidoFechamento | null>(null)
  useEffect(() => {
    if (!reais || !d.ouvir_no_video || d.tipo !== 'meta') return
    let vivo = true
    apiDia.valorOuvido(canal, hoje).then((r) => vivo && setOuvido(r.ouvido)).catch(() => {})
    return () => { vivo = false }
  }, [canal, hoje, reais, d.ouvir_no_video, d.tipo])
  const sugerir = ouvido && ouvido.valor > 0 && ouvido.valor !== jaSalvo && !e.terminou
  const igual = jaSalvo != null && valor === jaSalvo
  const fmt = (v: number) => comUnidade(d, v)
  const titulo = d.nome || (d.tipo === 'meta' ? 'Meta' : 'Desafio')
  const config = `/configuracoes?aba=canal&canal=${encodeURIComponent(canal)}`

  async function salvar(v: number | null = valor) {
    if (v == null) return
    setSalvando(true)
    try {
      const r = await api.salvarFaturamento(canal, v, hoje)
      if (r.desafio) aoMudar({ ...r.desafio, canal, nome_canal: d.nome_canal, tipo_canal: d.tipo_canal })
      setCorrigindo(false)
      toast.ok(jaSalvo != null ? `Corrigido: ${fmt(v)} hoje.` : d.registro === 'somar' ? `${fmt(v)} somados.` : `${fmt(v)} anotados.`)
    } catch (err) {
      toast.erro(err)
    } finally {
      setSalvando(false)
    }
  }

  const pct = e.pct == null ? 0 : Math.min(1, e.pct / 100)
  const falta = d.sentido === 'descer' && d.registro === 'valor_atual' ? `faltam ${fmt(e.falta)} para descer` : `faltam ${fmt(e.falta)}`
  return (
    <Cartao className="p-5" aria-labelledby={idT}>
      <div className="flex items-center justify-between gap-2">
        <h2 id={idT} className="flex min-w-0 items-center gap-2 text-[14px] font-semibold">
          {d.tipo === 'dias' ? <CalendarDays className="h-4 w-4 shrink-0 text-texto2" aria-hidden /> : <Target className="h-4 w-4 shrink-0 text-texto2" aria-hidden />}
          <span className="truncate">{titulo}</span>
          {varios && d.nome_canal && <span className="truncate text-[12px] font-normal text-texto3">· {d.nome_canal}</span>}
        </h2>
        <span className="flex shrink-0 items-center gap-2">
          <span className="num rounded-md bg-painel3 px-1.5 text-[12px] font-semibold leading-[22px] text-texto2">Dia {e.n}{d.tipo === 'dias' && d.total_dias ? `/${d.total_dias}` : ''}</span>
          <Link to={`${config}#serie`} className="rounded px-1 text-[12px] font-medium text-texto3 hover:text-texto" aria-label={`Editar ${titulo}`}>Editar</Link>
        </span>
      </div>

      {e.terminou ? (
        <div className="mt-3 rounded-lg border border-atencao/30 bg-atencao/[0.07] px-3 py-2.5">
          <p className="flex items-center gap-1.5 text-[13px] font-semibold text-atencao"><Flag className="h-3.5 w-3.5" aria-hidden />Terminou em {dataCurta(e.fim)}</p>
          <p className="num mt-1 text-[13px] leading-5 text-texto2">
            {d.tipo === 'meta' ? <>Resultado: <span className="font-semibold text-texto">{fmt(e.atual)}</span>{d.alvo ? ` de ${fmt(d.alvo)}` : ''}{e.batida ? ' · meta batida!' : ''}.</> : <>Foram {e.n} dias.</>} O selo parou de contar.
          </p>
          <Link to={`${config}&novo_ciclo=1#serie`} className="mt-2 inline-flex h-8 items-center rounded-lg bg-primario px-3 text-[13px] font-semibold text-primario-texto shadow-fio hover:bg-primario-hover">Começar novo ciclo</Link>
        </div>
      ) : d.tipo === 'dias' ? (
        <>
          <p className="num mt-2 font-titulo text-[32px] font-extrabold leading-none tracking-[-0.045em] text-texto">DIA {e.n}</p>
          {d.total_dias > 0 && <Barra valor={Math.min(1, e.n / d.total_dias)} className="mt-3 h-2" cor="bg-sucesso" />}
          <p className="num mt-1.5 text-[12px] text-texto2">{e.dias_restantes != null ? (e.dias_restantes === 0 ? 'último dia!' : `faltam ${e.dias_restantes} ${e.dias_restantes === 1 ? 'dia' : 'dias'}`) : 'sem data para acabar'}</p>
        </>
      ) : (
        <>
          <div className="mt-2 flex items-baseline gap-1.5">
            <span className="num font-titulo text-[32px] font-extrabold leading-none tracking-[-0.045em] text-texto">{fmt(e.atual)}</span>
            {d.alvo > 0 && <span className="num text-[13px] text-texto2">de {fmt(d.alvo)}</span>}
          </div>
          {d.alvo > 0 ? (
            <>
              <Barra valor={pct} className="mt-3 h-2" cor="bg-sucesso" />
              <p className="num mt-1.5 text-[12px] text-texto2">{Math.round(e.pct ?? 0)}% · {e.batida ? 'meta batida!' : falta}{e.dias_restantes != null ? ` · até ${dataCurta(e.fim).slice(0, 5)}` : ''}</p>
            </>
          ) : (
            <p className="mt-2 text-[12px] text-texto3">Sem valor da meta. <Link to={`${config}#serie`} className="text-primario-claro hover:underline">Definir</Link></p>
          )}
        </>
      )}

      {d.tipo === 'meta' && !e.terminou && (
        <div className="mt-4 border-t border-linha pt-3.5">
          {jaSalvo != null && !corrigindo ? (
            <div className="flex items-center gap-2">
              <Check className="h-4 w-4 shrink-0 text-sucesso" aria-hidden />
              <span className="min-w-0 flex-1 text-[14px] text-texto2">Hoje: <span className="num font-semibold text-texto">{fmt(jaSalvo)}</span> anotados</span>
              <Botao tam="sm" variante="fantasma" onClick={() => setCorrigindo(true)}>Corrigir</Botao>
            </div>
          ) : (
            <>
              <label className="rotulo" htmlFor={`${idT}-v`}>{d.registro === 'somar' ? d.pergunta : `Quanto está hoje (${d.unidade})?`}</label>
              <div className="flex gap-2">
                {reais
                  ? <CampoDinheiro id={`${idT}-v`} className="min-w-0 flex-1" valor={valor} mudar={setValor} aoEnter={() => salvar()} placeholder="0,00" />
                  : <input id={`${idT}-v`} type="number" inputMode="decimal" step={d.casas ? 0.1 : 1} className="campo num min-w-0 flex-1" value={valor ?? ''} placeholder="0"
                      onChange={(ev) => setValor(ev.target.value === '' ? null : Number(ev.target.value))} onKeyDown={(ev) => { if (ev.key === 'Enter') void salvar() }} />}
                <Botao icone={igual ? Check : undefined} disabled={valor == null || igual} carregando={salvando} onClick={() => salvar()}>{igual ? 'Salvo' : jaSalvo != null ? 'Corrigir' : 'Salvar'}</Botao>
              </div>
            </>
          )}
          {sugerir && (
            <div className="mt-2 flex items-center gap-2 rounded-lg bg-painel2 px-2.5 py-2 text-[12px] leading-4 text-texto2" title={ouvido.frase ? `“${ouvido.frase}”` : undefined}>
              <Ear className="h-3.5 w-3.5 shrink-0 text-texto3" aria-hidden />
              <span className="min-w-0 flex-1">O app ouviu <span className="num font-semibold text-texto">R$ {dinheiro(ouvido.valor)}</span> no fechamento. Usar?</span>
              <Botao tam="sm" variante="suave" carregando={salvando} onClick={() => { setValor(ouvido.valor); void salvar(ouvido.valor) }}>Usar</Botao>
            </div>
          )}
        </div>
      )}
      <p className="mt-2 truncate text-[12px] text-texto3" title={textoDoSelo(d)}>No selo dos vídeos: <span className="num font-medium text-texto2">{textoDoSelo(d)}</span></p>
    </Cartao>
  )
}

import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Check, Ear, Target } from 'lucide-react'
import { api } from '../api/client'
import { apiDia } from '../api/diaADia'
import type { OuvidoFechamento } from '../api/diaADia'
import type { SeloSerie } from '../api/types'
import { diaISO } from '../lib/formato'
import { CampoDinheiro, dinheiro } from './CampoDinheiro'
import { diaDaSerie, textoDoSelo } from './SerieCanal'
import { useToast } from './Toast'
import { Barra, Botao, Cartao } from './ui'

/** Tela Hoje: a meta do ano (só com a série "Dia N" ligada) e "Quanto você fez hoje?". */
export function CartaoMeta({ canal, serie, aoMudar, motorista = false }: { canal: string; serie: SeloSerie; aoMudar: (s: SeloSerie) => void; motorista?: boolean }) {
  const toast = useToast()
  const hoje = diaISO()
  const jaSalvo = serie.dias?.[hoje]
  const [valor, setValor] = useState<number | null>(jaSalvo ?? null)
  const [salvando, setSalvando] = useState(false)
  const [corrigindo, setCorrigindo] = useState(false)
  useEffect(() => { setValor(serie.dias?.[hoje] ?? null) }, [serie.dias, hoje])
  const total = Number(serie.valor_total) || 0
  const feito = Number(serie.acumulado) || 0
  const pct = total > 0 ? Math.min(1, Math.max(0, feito / total)) : 0
  const igual = jaSalvo != null && valor === jaSalvo
  // P3 (1.4.1): o valor que ele disse no fechamento do dia (lote gravado hoje)
  const [ouvido, setOuvido] = useState<OuvidoFechamento | null>(null)
  useEffect(() => {
    let vivo = true
    apiDia.valorOuvido(canal, hoje).then((r) => vivo && setOuvido(r.ouvido)).catch(() => {})
    return () => { vivo = false }
  }, [canal, hoje])
  const sugerir = ouvido && ouvido.valor > 0 && ouvido.valor !== jaSalvo

  async function salvar(v: number | null = valor) {
    if (v == null) return
    const valor = v
    setSalvando(true)
    try {
      const r = await api.salvarFaturamento(canal, valor, hoje)
      aoMudar(r)
      setCorrigindo(false)
      toast.ok(jaSalvo != null ? `Corrigido: R$ ${dinheiro(valor)} hoje.` : `R$ ${dinheiro(valor)} somados à meta.`)
    } catch (e) {
      toast.erro(e)
    } finally {
      setSalvando(false)
    }
  }

  return (
    <Cartao className="p-5" aria-labelledby="meta-ano">
      <div className="flex items-center justify-between gap-2">
        <h2 id="meta-ano" className="flex items-center gap-2 text-[14px] font-semibold"><Target className="h-4 w-4 text-texto2" aria-hidden />{motorista ? 'Meta do ano' : 'Meta'}</h2>
        <span className="num rounded-md bg-painel3 px-1.5 text-[12px] font-semibold leading-[22px] text-texto2">Dia {diaDaSerie(serie)}</span>
      </div>
      <div className="mt-2 flex items-baseline gap-1.5">
        <span className="num font-titulo text-[32px] font-extrabold leading-none tracking-[-0.045em] text-texto">R$ {dinheiro(feito)}</span>
        {total > 0 && <span className="num text-[13px] text-texto2">de R$ {dinheiro(total)}</span>}
      </div>
      {total > 0 ? (
        <>
          <Barra valor={pct} className="mt-3 h-2" cor="bg-sucesso" />
          <p className="num mt-1.5 text-[12px] text-texto2">{Math.round(pct * 100)}% · {feito >= total ? 'meta batida!' : `faltam R$ ${dinheiro(total - feito)}`}</p>
        </>
      ) : (
        <p className="mt-2 text-[12px] text-texto3">Sem valor da meta. <Link to="/configuracoes?aba=canal#serie" className="text-primario-claro hover:underline">Definir</Link></p>
      )}
      <div className="mt-4 border-t border-linha pt-3.5">
        {/* já respondeu hoje: mostra o valor (com "Corrigir"), sem perguntar de novo */}
        {jaSalvo != null && !corrigindo ? (
          <div className="flex items-center gap-2">
            <Check className="h-4 w-4 shrink-0 text-sucesso" aria-hidden />
            <span className="min-w-0 flex-1 text-[14px] text-texto2">Hoje: <span className="num font-semibold text-texto">R$ {dinheiro(jaSalvo)}</span> anotados</span>
            <Botao tam="sm" variante="fantasma" onClick={() => setCorrigindo(true)}>Corrigir</Botao>
          </div>
        ) : (
          <>
            <label className="rotulo" htmlFor="fez-hoje">{motorista ? 'Quanto você fez hoje?' : 'Quanto avançou hoje?'}</label>
            <div className="flex gap-2">
              <CampoDinheiro id="fez-hoje" className="min-w-0 flex-1" valor={valor} mudar={setValor} aoEnter={() => salvar()} placeholder="0,00" />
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
        <p className="mt-1.5 truncate text-[12px] text-texto3" title={textoDoSelo(serie)}>No selo dos vídeos: <span className="num font-medium text-texto2">{textoDoSelo(serie)}</span></p>
      </div>
    </Cartao>
  )
}

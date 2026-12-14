import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Check, Target } from 'lucide-react'
import { api } from '../api/client'
import type { SeloSerie } from '../api/types'
import { diaISO } from '../lib/formato'
import { CampoDinheiro, dinheiro } from './CampoDinheiro'
import { diaDaSerie, textoDoSelo } from './SerieCanal'
import { useToast } from './Toast'
import { Barra, Botao, Cartao } from './ui'

/** Tela Hoje: a meta do ano (só com a série "Dia N" ligada) e "Quanto você fez hoje?". */
export function CartaoMeta({ canal, serie, aoMudar }: { canal: string; serie: SeloSerie; aoMudar: (s: SeloSerie) => void }) {
  const toast = useToast()
  const hoje = diaISO()
  const jaSalvo = serie.dias?.[hoje]
  const [valor, setValor] = useState<number | null>(jaSalvo ?? null)
  const [salvando, setSalvando] = useState(false)
  useEffect(() => { setValor(serie.dias?.[hoje] ?? null) }, [serie.dias, hoje])
  const total = Number(serie.valor_total) || 0
  const feito = Number(serie.acumulado) || 0
  const pct = total > 0 ? Math.min(1, Math.max(0, feito / total)) : 0
  const igual = jaSalvo != null && valor === jaSalvo

  async function salvar() {
    if (valor == null) return
    setSalvando(true)
    try {
      const r = await api.salvarFaturamento(canal, valor, hoje)
      aoMudar(r)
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
        <h2 id="meta-ano" className="flex items-center gap-2 text-[14px] font-semibold"><Target className="h-4 w-4 text-texto2" aria-hidden />Meta do ano</h2>
        <span className="num rounded-md bg-painel3 px-1.5 text-[12px] font-semibold leading-[22px] text-texto2">Dia {diaDaSerie(serie)}</span>
      </div>
      <div className="mt-2 flex items-baseline gap-1.5">
        <span className="num font-placa text-[34px] font-semibold leading-none text-texto">R$ {dinheiro(feito)}</span>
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
        <label className="rotulo" htmlFor="fez-hoje">Quanto você fez hoje?</label>
        <div className="flex gap-2">
          <CampoDinheiro id="fez-hoje" className="min-w-0 flex-1" valor={valor} mudar={setValor} aoEnter={salvar} placeholder="0,00" />
          <Botao icone={igual ? Check : undefined} disabled={valor == null || igual} carregando={salvando} onClick={salvar}>{igual ? 'Salvo' : jaSalvo != null ? 'Corrigir' : 'Salvar'}</Botao>
        </div>
        <p className="mt-1.5 truncate text-[12px] text-texto3" title={textoDoSelo(serie)}>No selo dos vídeos: <span className="num font-medium text-texto2">{textoDoSelo(serie)}</span></p>
      </div>
    </Cartao>
  )
}

import { Check } from 'lucide-react'
import type { AcessoClaude, CustoIA, UsoIA } from '../api/types'
import { cx } from '../lib/formato'
import { Barra, Esqueleto } from './ui'

/** Câmbio aproximado só para dar noção do valor em reais. */
export const REAIS_POR_DOLAR = 5.5

// 1.7.2: zero (ou quase) sai "US$ 0,00", nunca "US$ 0,000"
const usd = (v: number) => `US$ ${v > 0.0005 && v < 0.1 ? v.toFixed(3) : v.toFixed(2)}`.replace('.', ',')
const brl = (v: number) => `R$ ${(v * REAIS_POR_DOLAR).toFixed(2)}`.replace('.', ',')
export const textoCusto = (v: number) => `${usd(v)} (≈ ${brl(v)}, aprox.)`

/** Rótulo curto do modelo: "Opus 5.5 (melhor)" → { nome: "Opus 5.5", selo: "melhor" } */
export function partesModelo(nome: string) {
  const m = nome.match(/^(.*?)\s*\((.+)\)\s*$/)
  return m ? { nome: m[1], selo: m[2] } : { nome, selo: '' }
}

/** Três cartões: Opus (melhor) · Sonnet (equilíbrio) · Haiku (econômico), com o custo estimado por lote. */
export function SeletorModelo({ custo, valor, mudar, acesso, desativado }: {
  custo?: CustoIA
  valor: string
  mudar: (modelo: string) => void
  acesso: AcessoClaude
  desativado?: boolean
}) {
  if (!custo) return <div className="grid grid-cols-3 gap-3">{[0, 1, 2].map((i) => <Esqueleto key={i} className="h-[112px]" />)}</div>
  return (
    <div>
      <div className="grid grid-cols-3 gap-3" role="radiogroup" aria-label="Modelo do Claude">
        {custo.modelos.map((m) => {
          const ativo = m.modelo === valor
          const { nome, selo } = partesModelo(m.nome)
          return (
            <button key={m.modelo} type="button" role="radio" aria-checked={ativo} disabled={desativado} onClick={() => mudar(m.modelo)}
              className={cx('relative rounded-xl border p-3.5 text-left transition-colors disabled:opacity-60',
                ativo ? 'border-primario-borda bg-primario-fundo' : 'border-linha bg-painel2/50 hover:border-linha2')}>
              {ativo && <span className="absolute right-3 top-3 flex h-5 w-5 items-center justify-center rounded-full bg-primario"><Check className="h-3 w-3 text-primario-texto" strokeWidth={3} /></span>}
              <span className="block pr-6 text-[14px] font-medium">{nome}</span>
              {selo && <span className="mt-0.5 block text-[12px] text-texto3">{selo}</span>}
              {acesso === 'api' ? (
                <>
                  <span className="num mt-2.5 block text-[13px] text-texto">{usd(m.usd)} <span className="text-texto3">≈ {brl(m.usd)}</span></span>
                  <span className="num mt-0.5 block text-[12px] text-texto2">com US$ 10 ≈ {m.lotes_com_10_usd} lotes</span>
                </>
              ) : (
                <span className="mt-2.5 block text-[13px] text-texto2">{pesoNoLimite(m.usd, custo.modelos.map((x) => x.usd))}</span>
              )}
            </button>
          )
        })}
      </div>
      <p className="mt-2 text-[12px] leading-[18px] text-texto3">
        {acesso === 'api'
          ? <>Estimativa por lote de {Math.round(custo.minutos)} min de vídeo, em dólar (R$ aprox., com US$ 1 ≈ R$ {REAIS_POR_DOLAR.toFixed(2).replace('.', ',')}). Na chave da API o valor é cobrado de verdade pela Anthropic.</>
          : 'Na assinatura não há cobrança extra: cada lote gasta um pouco do limite do plano, e o modelo mais leve gasta menos.'}
      </p>
    </div>
  )
}

/** Na assinatura não há preço: diz quanto o modelo pesa no limite do plano, comparado aos outros. */
function pesoNoLimite(v: number, todos: number[]) {
  const max = Math.max(...todos)
  const min = Math.min(...todos)
  if (v >= max) return 'Gasta mais do limite do plano'
  if (v <= min) return 'Gasta menos do limite'
  return 'Gasto médio do limite'
}

/** "Gasto com IA este mês": barra até o teto (se houver). */
export function MedidorUso({ uso, acesso }: { uso?: UsoIA; acesso: AcessoClaude }) {
  if (!uso) return <Esqueleto className="h-14" />
  const gasto = acesso === 'api' ? uso.usd_api : uso.usd_assinatura_equivalente
  const teto = uso.limite_usd
  const fracao = teto > 0 ? Math.min(1, gasto / teto) : 0
  return (
    <div className="rounded-xl border border-linha bg-painel2/40 p-3.5">
      <div className="flex items-baseline justify-between gap-3 text-[13px]">
        <span className="font-medium">Gasto com IA este mês</span>
        <span className="num text-texto2">
          {usd(gasto)}{teto > 0 ? ` de ${usd(teto)}` : ''}
          <span className="text-texto3"> · {uso.chamadas} {uso.chamadas === 1 ? 'chamada' : 'chamadas'}</span>
        </span>
      </div>
      {teto > 0 && (gasto > 0.0005
        ? <Barra valor={fracao} className="mt-2 h-1.5" cor={fracao >= 1 ? 'bg-erro' : fracao >= 0.8 ? 'bg-atencao' : 'bg-primario'} />
        : <div className="mt-2 h-1.5 rounded-full bg-painel3" role="progressbar" aria-valuenow={0} aria-valuemin={0} aria-valuemax={100} />)}
      {acesso === 'assinatura' && <p className="mt-1.5 text-[12px] text-texto3">Valor equivalente: na assinatura nada é cobrado à parte.</p>}
    </div>
  )
}

import { Link } from 'react-router-dom'
import { ArrowRight, Check } from 'lucide-react'
import { cx } from '../lib/formato'
import { useGuardado } from '../lib/guardado'
import { BotaoFecharAjuda } from './Dica'
import { LinkComoGravar } from './AjudaTelas'
import { Barra, Cartao } from './ui'

export interface PassoInicial {
  id: string
  titulo: string
  feito: boolean
  para: string
  acao: string
}

/** Primeiros passos na tela Hoje: some sozinho quando tudo estiver feito (ou com o X). */
export function ChecklistPrimeirosPassos({ passos }: { passos: PassoInicial[] }) {
  const [escondido, setEscondido] = useGuardado('primeiros-passos-escondido', false)
  const feitos = passos.filter((p) => p.feito).length
  if (escondido || !passos.length || feitos === passos.length) return null
  const proximo = passos.find((p) => !p.feito)
  return (
    <Cartao className="p-5" aria-labelledby="primeiros-passos">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 id="primeiros-passos" className="text-[16px] font-semibold">Primeiros passos</h2>
          <p className="mt-0.5 text-[13px] text-texto2"><span className="num">{feitos} de {passos.length}</span> feitos · este quadro some quando terminar</p>
        </div>
        <BotaoFecharAjuda fechar={() => setEscondido(true)} rotulo="Esconder os primeiros passos" />
      </div>
      <Barra valor={feitos / passos.length} className="mt-3" cor="bg-sucesso" />
      {/* só o que falta, em ordem; o que já foi feito fica numa linha */}
      <ol className="mt-3 divide-y divide-linha">
        {passos.map((p, i) => !p.feito && (
          <li key={p.id} className="flex min-h-[44px] items-center gap-3 py-1.5">
            <span aria-hidden className={cx('num flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[12px] font-semibold',
              p === proximo ? 'bg-primario text-primario-texto' : 'border border-linha2 text-texto3')}>{i + 1}</span>
            <span className="min-w-0 flex-1 text-[14px] text-texto">{p.titulo}</span>
            <Link to={p.para} className={cx('inline-flex h-8 shrink-0 items-center gap-1 rounded-lg px-2.5 text-[13px] font-medium',
              p === proximo ? 'bg-primario-fundo text-primario-claro hover:bg-primario-fundo' : 'text-texto2 hover:bg-painel2 hover:text-texto')}>
              {p.acao}<ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </li>
        ))}
      </ol>
      <div className="-ml-2 mt-1"><LinkComoGravar /></div>
      {feitos > 0 && (
        <p className="mt-1 flex items-start gap-1.5 border-t border-linha pt-2.5 text-[12px] leading-[18px] text-texto3">
          <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sucesso" strokeWidth={3} aria-hidden />
          <span>Feito: {passos.filter((p) => p.feito).map((p) => p.titulo.toLowerCase()).join(' · ')}</span>
        </p>
      )}
    </Cartao>
  )
}

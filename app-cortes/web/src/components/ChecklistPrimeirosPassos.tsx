import { Link } from 'react-router-dom'
import { ArrowRight, Check, CircleDashed, SkipForward } from 'lucide-react'
import { cx } from '../lib/formato'
import { gravarGuardado, useGuardado } from '../lib/guardado'
import { BotaoFecharAjuda } from './Dica'
import { Barra, Cartao } from './ui'

export interface PassoInicial {
  id: string
  titulo: string
  feito: boolean
  /** link do botão; ou aoClicar (ex.: abrir o "Como gravar", instalar o componente) */
  para?: string
  aoClicar?: () => void
  acao: string
  /** 1.6.2: dá para pular (conta como feito) */
  pulavel?: boolean
  /** linha curta embaixo do título */
  dica?: string
  /** 1.7.4: passo já feito, mas com algo opcional em falta (ex.: "o @ e a foto do canal") */
  opcional?: string
}

// 1.6.2: chave nova (o quadro mudou). Quem fechou o antigo só deixa de ver se já gerou vídeos (experiente).
const CHAVE_ESCONDIDO = 'primeiros-passos-escondido-162'
const CHAVE_ESCONDIDO_ANTIGA = 'primeiros-passos-escondido'
const CHAVE_PULADOS = 'primeiros-passos-pulados'

/** 1.6.2: Configurações › Sistema › "Ver os primeiros passos de novo". */
export function reabrirPrimeirosPassos() {
  gravarGuardado(CHAVE_ESCONDIDO, false)
  gravarGuardado(CHAVE_ESCONDIDO_ANTIGA, false)
  gravarGuardado(CHAVE_PULADOS, [])
  gravarGuardado('primeiros-passos-privacidade', false)
  gravarGuardado('primeiros-passos-contas', false)
}

/** Primeiros passos na tela Hoje: some sozinho quando tudo estiver feito (ou com o X). 1.6.2: cada passo tem o
 *  botão direto; os opcionais têm "Pular"; reabre em Configurações › Sistema › Ajuda. */
export function ChecklistPrimeirosPassos({ passos: todos, experiente = false }: { passos: PassoInicial[]; experiente?: boolean }) {
  const [escondidoNovo, setEscondido] = useGuardado(CHAVE_ESCONDIDO, false)
  const [escondidoAntigo] = useGuardado(CHAVE_ESCONDIDO_ANTIGA, false)
  const escondido = escondidoNovo || (escondidoAntigo && experiente)
  const [pulados, setPulados] = useGuardado<string[]>(CHAVE_PULADOS, [])
  const passos = todos.map((p) => (pulados.includes(p.id) ? { ...p, feito: true } : p))
  const feitos = passos.filter((p) => p.feito).length
  if (escondido || !passos.length || feitos === passos.length) return null
  const proximo = passos.find((p) => !p.feito)
  // 1.7.2: só a primeira letra vira minúscula ("Configurar a IA" → "configurar a IA", sem estragar siglas)
  const minusc = (t: string) => t.charAt(0).toLocaleLowerCase('pt-BR') + t.slice(1)
  return (
    <Cartao className="p-5" aria-labelledby="primeiros-passos">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 id="primeiros-passos" className="text-[16px] font-semibold">Primeiros passos</h2>
          <p className="mt-0.5 text-[13px] text-texto2"><span className="num">{feitos} de {passos.length}</span> feitos · este quadro some quando terminar (e volta em Configurações › Sistema)</p>
        </div>
        <BotaoFecharAjuda fechar={() => setEscondido(true)} rotulo="Esconder os primeiros passos" />
      </div>
      <Barra valor={feitos / passos.length} className="mt-3" cor="bg-sucesso" />
      {/* só o que falta, em ordem; o que já foi feito fica numa linha */}
      <ol className="mt-3 divide-y divide-linha">
        {passos.filter((p) => !p.feito).map((p, i) => (
          <li key={p.id} className="flex min-h-[44px] items-center gap-3 py-1.5">
            <span aria-hidden className={cx('num flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[12px] font-semibold',
              p === proximo ? 'bg-primario text-primario-texto' : 'border border-linha2 text-texto3')}>{i + 1}</span>
            <span className="min-w-0 flex-1">
              <span className="block text-[14px] text-texto">{p.titulo}</span>
              {p.dica && <span className="block text-[12px] leading-4 text-texto3">{p.dica}</span>}
            </span>
            {p.pulavel && (
              <button type="button" onClick={() => setPulados([...pulados, p.id])} aria-label={'Pular: ' + p.titulo}
                className="inline-flex h-8 shrink-0 items-center rounded-lg px-2 text-[13px] text-texto3 hover:bg-painel2 hover:text-texto">Pular</button>
            )}
            {p.aoClicar ? (
              <button type="button" onClick={p.aoClicar} className={cx('inline-flex h-8 shrink-0 items-center gap-1 rounded-lg px-2.5 text-[13px] font-medium',
                p === proximo ? 'bg-primario-fundo text-primario-claro hover:bg-primario-fundo' : 'text-texto2 hover:bg-painel2 hover:text-texto')}>
                {p.acao}<ArrowRight className="h-3.5 w-3.5" />
              </button>
            ) : (
              <Link to={p.para ?? '/'} className={cx('inline-flex h-8 shrink-0 items-center gap-1 rounded-lg px-2.5 text-[13px] font-medium',
                p === proximo ? 'bg-primario-fundo text-primario-claro hover:bg-primario-fundo' : 'text-texto2 hover:bg-painel2 hover:text-texto')}>
                {p.acao}<ArrowRight className="h-3.5 w-3.5" />
              </Link>
            )}
          </li>
        ))}
      </ol>
      {/* "Como gravar para o app" fica fixo em "O que postar hoje" (não repete aqui) */}
      {feitos > 0 && (() => {
        const feitosDeVerdade = todos.filter((p) => p.feito)
        const soPulados = todos.filter((p) => !p.feito && pulados.includes(p.id))
        return (
          <div className="mt-1 space-y-1 border-t border-linha pt-2.5 text-[12px] leading-[18px] text-texto3">
            {feitosDeVerdade.length > 0 && (
              <p className="flex items-start gap-1.5">
                <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sucesso" strokeWidth={3} aria-hidden />
                <span>Feito: {feitosDeVerdade.map((p) => minusc(p.titulo)).join(' · ')}</span>
              </p>
            )}
            {feitosDeVerdade.filter((p) => p.opcional && p.para).map((p) => (
              <p key={p.id} className="flex items-start gap-1.5">
                <CircleDashed className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
                <span>Falta {p.opcional} (opcional). <Link to={p.para!} className="text-primario-claro hover:underline">Completar</Link></span>
              </p>
            ))}
            {soPulados.length > 0 && (
              <p className="flex items-start gap-1.5">
                <SkipForward className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
                <span>Pulado: {soPulados.map((p) => minusc(p.titulo)).join(' · ')}</span>
              </p>
            )}
          </div>
        )
      })()}
    </Cartao>
  )
}

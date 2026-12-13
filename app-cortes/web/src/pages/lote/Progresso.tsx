import { AlertOctagon, Check, Clapperboard, Loader2, RotateCcw } from 'lucide-react'
import type { Etapa, Lote } from '../../api/types'
import { Barra, Botao, Cartao } from '../../components/ui'
import { cx } from '../../lib/formato'

const ETAPAS: { id: Etapa; nome: string; texto: string }[] = [
  { id: 'baixando', nome: 'Baixando', texto: 'Trazendo os vídeos dos links para o PC' },
  { id: 'transcrevendo', nome: 'Transcrevendo', texto: 'Ouvindo tudo o que foi falado' },
  { id: 'escolhendo', nome: 'Escolhendo momentos', texto: 'Procurando as melhores histórias' },
  { id: 'criticando', nome: 'Crítico revisando', texto: 'Segunda opinião sobre cada sugestão' },
  { id: 'previas', nome: 'Gerando prévias', texto: 'Montando uma prévia de cada corte' },
]

function cauda(msg: string, n = 6) {
  return msg.split('\n').filter(Boolean).slice(-n)
}

export function PainelProgresso({ lote }: { lote: Lote }) {
  const pct = Math.round(lote.progresso * 100)
  if (lote.etapa === 'renderizando') {
    return (
      <Cartao className="mx-auto max-w-2xl p-8 text-center">
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-violeta/15 text-violeta-claro"><Clapperboard className="h-7 w-7" /></div>
        <h2 className="text-[18px] font-semibold">Renderizando os vídeos</h2>
        <p className="mt-1 text-[14px] text-texto2">{cauda(lote.mensagem, 1)[0] || 'Preparando…'}</p>
        <div className="mx-auto mt-6 flex max-w-md items-center gap-3">
          <Barra valor={lote.progresso} className="h-2 flex-1" />
          <span className="num w-10 text-right text-[14px] font-medium">{pct}%</span>
        </div>
        <p className="mt-6 text-[13px] text-texto3">Pode fechar esta janela ou usar o PC: o trabalho continua. A placa de vídeo faz a maior parte.</p>
      </Cartao>
    )
  }
  const idx = ETAPAS.findIndex((e) => e.id === lote.etapa)
  return (
    <Cartao className="mx-auto grid max-w-4xl grid-cols-[1fr_1.1fr] gap-0 overflow-hidden">
      <div className="border-r border-linha p-7">
        <h2 className="text-[18px] font-semibold">{lote.etapa === 'na_fila' ? 'Na fila' : 'Analisando os vídeos'}</h2>
        <p className="mt-1 text-[14px] text-texto2">
          {lote.etapa === 'na_fila' ? 'Começa assim que o trabalho anterior terminar.' : 'Leva alguns minutos. Pode fechar esta janela: o trabalho continua no PC.'}
        </p>
        <ol className="mt-6 space-y-1">
          {ETAPAS.map((e, i) => {
            const feito = idx > i
            const agora = idx === i
            return (
              <li key={e.id} className={cx('flex items-start gap-3 rounded-lg px-2 py-2', agora && 'bg-violeta/[0.07]')}>
                <span className={cx('mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full',
                  feito ? 'bg-verde/15 text-verde' : agora ? 'bg-violeta text-white' : 'border border-linha2 text-texto3')}>
                  {feito ? <Check className="h-3.5 w-3.5" strokeWidth={3} /> : agora ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <span className="num text-[11px]">{i + 1}</span>}
                </span>
                <span>
                  <span className={cx('block text-[14px]', feito || agora ? 'text-texto' : 'text-texto3', agora && 'font-medium')}>{e.nome}</span>
                  <span className={cx('block text-[12px]', agora ? 'text-texto2' : 'text-texto3')}>{e.texto}</span>
                </span>
              </li>
            )
          })}
        </ol>
      </div>
      <div className="flex flex-col bg-painel2/30 p-7">
        <div className="flex items-baseline justify-between">
          <span className="text-[13px] font-medium text-texto2">Progresso geral</span>
          <span className="num text-[28px] font-semibold tracking-tight">{pct}%</span>
        </div>
        <Barra valor={lote.progresso} className="mt-2 h-2" />
        <div className="mt-6 text-[13px] font-medium text-texto2">O que está acontecendo</div>
        <div className="mt-2 flex-1 rounded-xl border border-linha bg-fundo/60 p-3.5 font-mono text-[12px] leading-5 text-texto2">
          {cauda(lote.mensagem).map((l, i, a) => <div key={i} className={cx('truncate', i === a.length - 1 && 'text-texto')}>{l}</div>)}
          {!lote.mensagem && <div className="text-texto3">Esperando…</div>}
        </div>
      </div>
    </Cartao>
  )
}

export function PainelErro({ lote, tentar, tentando }: { lote: Lote; tentar: () => void; tentando: boolean }) {
  return (
    <Cartao className="mx-auto max-w-2xl border-vermelho/30 p-7">
      <div className="flex gap-4">
        <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-vermelho/10 text-vermelho"><AlertOctagon className="h-6 w-6" /></div>
        <div className="min-w-0 flex-1">
          <h2 className="text-[17px] font-semibold">{lote.mensagem || 'Algo deu errado'}</h2>
          {lote.erro && <p className="mt-1.5 text-[14px] leading-6 text-texto2">{lote.erro}</p>}
          <div className="mt-5 flex gap-2">
            <Botao variante="primario" icone={RotateCcw} carregando={tentando} onClick={tentar}>Tentar de novo</Botao>
          </div>
          {lote.log_final && (
            <details className="mt-5">
              <summary className="cursor-pointer text-[13px] text-texto3 hover:text-texto2">Detalhes técnicos (para quem for ajudar)</summary>
              <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap rounded-lg border border-linha bg-fundo p-3 font-mono text-[12px] leading-5 text-texto2">{lote.log_final}</pre>
            </details>
          )}
        </div>
      </div>
    </Cartao>
  )
}

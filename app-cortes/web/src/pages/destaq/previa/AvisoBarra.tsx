// O aviso que mora na barra de tocar: o preparo e, com o vídeo deitado, também o resto. Tocar nele explica.
import { useRef, useState } from 'react'
import { AlertTriangle, CheckCircle2, EyeOff, Loader2 } from 'lucide-react'
import { Barra, Botao } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { Balao } from '../Balao'
import { useEditor } from '../editor'
import type { Aviso } from './avisos'

const ICONE = { perdeu: AlertTriangle, saiu: AlertTriangle, preparando: Loader2, fonte: EyeOff, seguindo: Loader2, pronta: CheckCircle2 }

/** é de borrão que falhou: o aviso que não pode passar por um recado qualquer */
export const deAlerta = (a: Pick<Aviso, 'chave'>) => a.chave === 'perdeu' || a.chave === 'saiu'
/** O texto do aviso, com a hora que leva ao ponto. */
export function TextoAviso({ a, foi }: { a: Pick<Aviso, 'texto' | 'hora'>; foi?: () => void }) {
  const { largura } = useEditor()
  if (!a.hora) return <>{a.texto}</>
  const [antes, depois] = a.texto.split(a.hora.em)
  return <>{antes}<button type="button" title="Ir para este ponto" aria-label={`Ir para ${a.hora.em}`} onMouseDown={(e) => e.preventDefault()} onClick={() => { a.hora!.ir(); foi?.() }}
    className={cx('num rounded font-semibold text-texto underline decoration-texto3 underline-offset-[3px] hover:decoration-texto', largura === 'celular' && '-mx-2 -my-3 px-2 py-3')}>{a.hora.em}</button>{depois}</>
}

export function AvisoBarra({ a }: { a: Aviso }) {
  const { largura } = useEditor()
  const celular = largura === 'celular', Icone = ICONE[a.chave], gira = Icone === Loader2
  const [aberto, setAberto] = useState(false)
  const ancora = useRef<HTMLSpanElement>(null)
  return (
    <span ref={ancora} data-faixa={a.chave} className={cx('min-w-0', celular && 'shrink-0')}>
      <button type="button" aria-expanded={aberto} aria-haspopup="dialog" title={a.texto} onMouseDown={(e) => e.preventDefault()} onClick={() => setAberto(!aberto)}
        className={cx('relative flex items-center rounded-lg text-left text-texto2 transition-colors hover:bg-painel2 hover:text-texto', celular ? 'h-11 min-w-11 flex-col justify-center gap-0.5 px-1 text-[11px] leading-3' : 'h-10 w-full gap-1.5 px-1.5 text-[12px] leading-[15px]')}>
        <Icone className={cx('h-4 w-4 shrink-0', gira && 'motion-safe:animate-spin', deAlerta(a) ? 'text-atencao' : a.chave === 'pronta' ? 'text-sucesso' : 'text-texto2')} aria-hidden />
        {celular ? <><span className="num whitespace-nowrap" aria-hidden>{a.barra !== undefined ? a.curto : null}</span><span className="sr-only">{a.texto}</span></>
          : <span className="num line-clamp-2 min-w-0">{a.naBarra ?? a.texto}</span>}
      </button>
      {aberto && (
        <Balao ancora={ancora} fechar={() => setAberto(false)} rotulo={a.curto} largura={300}>
          <p className="num text-[13px] font-medium leading-5 text-texto"><TextoAviso a={a} foi={() => setAberto(false)} /></p>
          {a.barra !== undefined && <Barra valor={a.barra} className="mt-2.5" />}
          {a.mais && <p className="mt-2 text-[13px] leading-5 text-texto2">{a.mais}</p>}
          {a.acao && <Botao variante="primario" className={cx('mt-3 w-full', celular && '!h-11')} onClick={() => { setAberto(false); a.acao!.fazer() }}>{a.acao.rotulo}</Botao>}
          {a.acao2 && <Botao className={cx('mt-2 w-full', celular && '!h-11')} onClick={() => { setAberto(false); a.acao2!.fazer() }}>{a.acao2.rotulo}</Botao>}
        </Balao>
      )}
    </span>
  )
}

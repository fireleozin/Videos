import { useState } from 'react'
import { AlertCircle, Copy, X } from 'lucide-react'
import { copiar, cx } from '../lib/formato'
import { useFora } from '../lib/hooks'
import { useErrosGuardados, useToast } from './Toast'
import { Botao } from './ui'

/** O "!" ao lado do sino: só aparece quando deu erro, e as mensagens ficam nele até a pessoa tirar (fechar o app também limpa). */
export function ErrosGuardados() {
  const { erros, verTodos, tirar } = useErrosGuardados()
  const toast = useToast()
  const [aberto, setAberto] = useState(false)
  const caixa = useFora<HTMLDivElement>(aberto, () => setAberto(false))
  if (!erros.length) return null
  const novos = erros.filter((e) => !e.visto).length
  const rotulo = `${erros.length === 1 ? '1 erro' : `${erros.length} erros`} para ver`
  return (
    <div ref={caixa} className="relative">
      <button type="button" aria-expanded={aberto} aria-haspopup="dialog" aria-label={rotulo} title={rotulo}
        onClick={() => { setAberto(!aberto); verTodos() }}
        className={cx('relative flex h-8 w-8 items-center justify-center rounded-full border transition-colors',
          novos ? 'border-erro/60 bg-erro/10 text-erro' : 'border-linha bg-painel text-erro hover:border-linha2')}>
        <AlertCircle className="h-[17px] w-[17px]" />
        {novos > 1 && <span className="num absolute -right-1 -top-1 min-w-[18px] rounded-full border border-erro/60 bg-painel px-1 text-center text-[11px] font-semibold leading-4 text-erro">{novos > 9 ? '9+' : novos}</span>}
      </button>
      {aberto && (
        <div role="dialog" aria-label="Erros" className="absolute right-0 top-10 z-50 w-[360px] animate-entra overflow-hidden rounded-2xl border border-linha2 bg-painel shadow-flutua">
          <div className="flex items-center justify-between border-b border-linha py-2 pl-4 pr-2">
            <span className="text-[14px] font-semibold">Erros</span>
            <Botao tam="sm" variante="fantasma" onClick={() => { tirar(); setAberto(false) }}>Limpar tudo</Botao>
          </div>
          <ul className="max-h-[420px] divide-y divide-linha overflow-y-auto">
            {erros.map((e) => (
              <li key={e.texto} className="px-4 py-3">
                <p className="select-text whitespace-pre-line break-words text-[13px] leading-5 text-texto">{e.texto}</p>
                <div className="mt-1.5 flex items-center gap-1 text-[12px] text-texto3">
                  <span className="num flex-1">{new Date(e.quando).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}{e.vezes > 1 && ` · ${e.vezes} vezes`}</span>
                  <button type="button" className="inline-flex h-7 items-center gap-1 rounded-md px-2 text-texto2 hover:bg-painel2 hover:text-texto"
                    onClick={async () => { if (await copiar(e.texto)) toast.ok('Mensagem copiada.') }}><Copy className="h-3.5 w-3.5" />Copiar</button>
                  <button type="button" className="inline-flex h-7 items-center gap-1 rounded-md px-2 text-texto2 hover:bg-painel2 hover:text-texto"
                    onClick={() => tirar(e.texto)}><X className="h-3.5 w-3.5" />Tirar</button>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

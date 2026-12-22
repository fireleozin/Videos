// Os meios de responder uma pergunta: aqui (onde o vídeo está), digitar o momento, escolher a cor ou escrever. Deixar pra lá fica no pé do cartão.
import { useRef, useState } from 'react'
import { Clock, MapPin, MessageCircle } from 'lucide-react'
import type { RespostaChat } from '../../../api/tiposDestaq'
import { useToast } from '../../../components/Toast'
import { Botao } from '../../../components/ui'
import { paraOrigem } from '../../../lib/destaq/edl.ts'
import { useEditor } from '../editor'
import { mmssCurto } from '../nomes'
import { AMOSTRAS } from '../paineis/comum'
import { NoPe, useAparecer } from './pe'
import { oQueEspera, responderEscrevendo } from './perguntas'

const semFoco = (e: React.MouseEvent) => e.preventDefault()
export const AQUI = 'Usar onde o vídeo está parado'

export function Meios({ resposta: r, pendencia, responder }: { resposta: RespostaChat; pendencia: string; responder: (opcao: string, texto?: string) => void }) {
  const { agulha, edl, relogio, escreverNoChat } = useEditor()
  const toast = useToast()
  const [digitando, setDigitando] = useState(false)
  const espera = oQueEspera(r), mandouAqui = r.botoes?.find((b) => b.id === 'aqui')
  const pedeAqui = (espera === 'momento' || !!mandouAqui) && edl.total_final > 0
  const aqui = () => { relogio.pausar(); const a = agulha(); if (a) responder(`aqui:${a.video}:${a.s.toFixed(3)}`); else toast.erro('Não há vídeo neste ponto.') }
  const digitado = (de: number, ate?: number) => {
    if (ate !== undefined) { responder('texto', `de ${mmssCurto(de)} até ${mmssCurto(ate)}`); return }
    // o ponto exato, em vez de uma frase que o app teria de entender
    const o = paraOrigem(edl, de)
    if (o) responder(`aqui:${o.video}:${o.s.toFixed(3)}`); else responder('texto', `em ${mmssCurto(de)}`)
  }
  return (
    <div className="mt-2" role="group" aria-label="Responder">
      {espera === 'cor' && !r.opcoes?.length && (
        <div className="mb-1.5 flex flex-wrap gap-1.5">
          {AMOSTRAS.map((c) => (
            <Botao key={c.cor} data-coisa tam="sm" onMouseDown={semFoco} onClick={() => responder('texto', c.nome.toLowerCase())}>
              <span className="h-4 w-4 shrink-0 rounded-full border border-contorno" style={{ backgroundColor: c.cor }} aria-hidden />{c.nome}</Botao>
          ))}
        </div>
      )}
      {digitando ? <Momento faixa={espera === 'faixa'} total={edl.total_final} pronto={digitado} cancelar={() => setDigitando(false)} /> : (
        <div className="flex flex-wrap gap-1.5">
          {pedeAqui && <Botao data-coisa tam="sm" icone={MapPin} onMouseDown={semFoco} onClick={aqui}>{mandouAqui?.rotulo || AQUI}</Botao>}
          {(pedeAqui || espera === 'faixa') && <Botao data-coisa tam="sm" icone={Clock} onMouseDown={semFoco} onClick={() => setDigitando(true)}>{espera === 'faixa' ? 'Digitar os tempos' : 'Digitar o momento'}</Botao>}
          {(espera === 'texto' || espera === 'cor') && <Botao data-coisa tam="sm" icone={MessageCircle} onMouseDown={semFoco} onClick={() => { responderEscrevendo(pendencia); escreverNoChat('') }}>Escrever a resposta</Botao>}
        </div>
      )}
    </div>
  )
}

/** Minuto e segundo em caixas separadas: no teclado de números do celular não há dois-pontos. */
function Momento({ faixa, total, pronto, cancelar }: { faixa: boolean; total: number; pronto: (de: number, ate?: number) => void; cancelar: () => void }) {
  const [v, setV] = useState(['', '', '', ''])
  const conta = (k: number) => (v[k] || v[k + 1] ? Number(v[k] || 0) * 60 + Number(v[k + 1] || 0) : null)
  const de = conta(0), ate = faixa ? conta(2) : null
  const fora = Math.max(de ?? 0, ate ?? 0) > total + 0.5
  const trocados = faixa && de !== null && ate !== null && ate <= de
  const pode = de !== null && (!faixa || ate !== null) && !fora && !trocados
  const mandar = () => { if (pode) pronto(Math.min(de!, total), faixa ? Math.min(ate!, total) : undefined) }
  const caixa = (k: number, nome: string, un: string) => (
    <label key={k} className="flex items-center gap-1 text-[13px] text-texto2">
      <input inputMode="numeric" maxLength={3} value={v[k]} autoFocus={k === 0} aria-label={nome} placeholder="0" aria-invalid={fora || trocados || undefined}
        onChange={(e) => { const x = e.target.value.replace(/\D/g, ''); setV((l) => l.map((y, j) => (j === k ? x : y))) }}
        onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); mandar() } if (e.key === 'Escape') { e.stopPropagation(); cancelar() } }}
        className="campo num h-11 w-[52px] px-1 py-0 text-center text-[15px]" />{un}
    </label>
  )
  const voltar = <Botao tam="sm" variante="fantasma" onMouseDown={semFoco} onClick={cancelar}>Voltar</Botao>
  const ref = useRef<HTMLDivElement>(null)
  useAparecer(ref)
  return (
    <div ref={ref} className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1.5">
        {faixa && <span className="w-7 text-[13px] text-texto2">De</span>}{caixa(0, faixa ? 'Começo: minutos' : 'Minutos', 'min')}{caixa(1, faixa ? 'Começo: segundos' : 'Segundos', 's')}{!faixa && voltar}
      </div>
      {faixa && <div className="flex flex-wrap items-center gap-x-2 gap-y-1.5"><span className="w-7 text-[13px] text-texto2">Até</span>{caixa(2, 'Fim: minutos', 'min')}{caixa(3, 'Fim: segundos', 's')}{voltar}</div>}
      {fora && <p role="status" className="text-[13px] leading-5 text-atencao">O vídeo tem só {mmssCurto(total)}.</p>}
      {!fora && trocados && <p role="status" className="text-[13px] leading-5 text-atencao">O fim precisa vir depois do começo.</p>}
      <NoPe><Botao tam="sm" disabled={!pode} onMouseDown={semFoco} onClick={mandar}>{pode ? (faixa ? `De ${mmssCurto(de!)} até ${mmssCurto(ate!)}` : `Usar ${mmssCurto(de!)}`) : 'Usar este tempo'}</Botao></NoPe>
    </div>
  )
}

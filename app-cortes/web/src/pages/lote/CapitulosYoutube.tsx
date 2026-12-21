// 1.6.2 (R2): capítulos automáticos do vídeo longo do YouTube. O app monta a lista (regras do YouTube: 0:00 primeiro,
// 3 ou mais, 10 s cada); aqui a pessoa renomeia, tira, desliga ou copia. Nunca na versão curta.
import { useEffect, useRef, useState } from 'react'
import { Copy, ListOrdered, Pencil, RotateCcw, Trash2 } from 'lucide-react'
import { apiCapitulos } from '../../api/capitulos'
import type { EstadoCapitulos, MudancaCapitulos } from '../../api/capitulos'
import { Aviso, Botao, BotaoIcone, Cartao, Interruptor } from '../../components/ui'
import { useToast } from '../../components/Toast'
import { copiar, cx } from '../../lib/formato'

/** mesmo formato do YouTube (e da descrição): segundos inteiros, sem arredondar para cima */
function tempoYT(s: number): string {
  const t = Math.max(0, Math.floor(s))
  const h = Math.floor(t / 3600)
  const m = Math.floor((t % 3600) / 60)
  const ss = String(t % 60).padStart(2, '0')
  return h ? `${h}:${String(m).padStart(2, '0')}:${ss}` : `${m}:${ss}`
}

export function CapitulosYoutube({ loteId, chave, bloqueado, className }:
  { loteId: string; /** muda quando as cenas, o destino ou o vídeo pronto mudam (refaz a lista) */ chave: string; bloqueado?: boolean; className?: string }) {
  const toast = useToast()
  const [est, setEst] = useState<EstadoCapitulos | null>(null)
  const [ocupado, setOcupado] = useState<string | null>(null)
  const [nomes, setNomes] = useState<Record<string, string>>({})
  const ativo = useRef(true)

  useEffect(() => {
    ativo.current = true
    const id = setTimeout(() => {
      apiCapitulos.ver(loteId).then((r) => { if (ativo.current) { setEst(r); setNomes({}) } }).catch(() => { /* sem edição: não mostra */ })
    }, 700)                      // as cenas são salvas sozinhas: espera o salvamento antes de recalcular
    return () => { ativo.current = false; clearTimeout(id) }
  }, [loteId, chave])

  async function mudar(m: MudancaCapitulos, k: string) {
    setOcupado(k)
    try {
      const r = await apiCapitulos.mudar(loteId, m)
      setEst(r)
    } catch (err) {
      toast.erro(err)
    } finally {
      setOcupado(null)
    }
  }

  if (!est) return null
  if (est.sem_capitulos_no_destino) return null
  const mexido = est.lista.some((c) => c.removido || c.titulo !== c.auto)
  const fora = !!est.aviso && est.lista.length > 0

  async function copiarCapitulos() {
    if (await copiar(est!.texto)) toast.ok('Capítulos copiados. Eles também entram sozinhos no fim da descrição.')
    else toast.erro(new Error('Não consegui copiar. Selecione o texto da descrição e copie com Ctrl+C.'))
  }

  return (
    <Cartao className={cx('p-5', className)}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="flex items-center gap-2 text-[15px] font-semibold"><ListOrdered className="h-4 w-4 text-texto2" aria-hidden />Capítulos do YouTube</h3>
          <p className="mt-0.5 text-[13px] text-texto2">Entram sozinhos no fim da descrição do vídeo longo. {est.regras}</p>
        </div>
        <div className="w-[260px] shrink-0">
          <Interruptor compacto ligado={est.ligado} desativado={bloqueado || !!ocupado} mudar={(v) => void mudar({ ligado: v }, 'ligado')} rotulo="Pôr capítulos na descrição" />
        </div>
      </div>

      {est.ligado && (
        <>
          {fora && <Aviso tipo="alerta" className="mt-3">{est.aviso}</Aviso>}
          {est.lista.length > 0 && (
            <ul className="mt-3 divide-y divide-linha rounded-xl border border-linha">
              {est.lista.map((c, i) => {
                const valor = nomes[c.chave] ?? c.titulo
                const salvar = () => {
                  const v = valor.trim()
                  if (v === c.titulo) return
                  void mudar({ renomear: { chave: c.chave, titulo: v } }, c.chave)
                }
                return (
                  <li key={c.chave} className={cx('flex items-center gap-3 px-3.5 py-2', c.removido && 'opacity-60')}>
                    <span className="w-[56px] shrink-0 font-mono text-[12px] tabular-nums text-texto2" title={est.real ? 'Tempo no vídeo pronto' : 'Tempo aproximado (fica exato depois de gerar)'}>
                      {c.removido ? '—' : tempoYT(i === 0 || est.lista.slice(0, i).every((x) => x.removido) ? 0 : c.t)}
                    </span>
                    <input aria-label={`Nome do capítulo ${i + 1}`} value={valor} maxLength={40} disabled={c.removido || bloqueado}
                      onChange={(ev) => { const v = ev.target.value; setNomes((n) => ({ ...n, [c.chave]: v })) }}
                      onBlur={salvar} onKeyDown={(ev) => { if (ev.key === 'Enter') (ev.target as HTMLInputElement).blur() }}
                      className={cx('peer h-8 min-w-0 flex-1 rounded-md border border-contorno-leve bg-transparent px-2 text-[14px] outline-none hover:border-contorno-fino focus:border-primario-borda focus:bg-campo', c.removido && 'line-through border-transparent')} />
                    {!c.removido && <Pencil className="-ml-1.5 h-3.5 w-3.5 shrink-0 text-texto3" aria-hidden />}
                    {c.removido
                      ? <Botao tam="sm" variante="secundario" disabled={bloqueado || !!ocupado} carregando={ocupado === c.chave} onClick={() => mudar({ devolver: c.chave }, c.chave)}>Devolver</Botao>
                      : <BotaoIcone icone={Trash2} rotulo={`Tirar o capítulo “${c.titulo}”`} disabled={bloqueado || !!ocupado} onClick={() => mudar({ remover: c.chave }, c.chave)} />}
                  </li>
                )
              })}
            </ul>
          )}
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
            <p className="text-[12px] text-texto3">Clique no nome para mudar. {est.real ? 'Tempos do vídeo pronto.' : 'Tempos aproximados: depois de gerar, ficam os tempos exatos.'} Tirar um capítulo junta ele ao anterior.</p>
            <div className="flex items-center gap-2">
              {mexido && <Botao tam="sm" variante="fantasma" icone={RotateCcw} disabled={bloqueado || !!ocupado} carregando={ocupado === 'restaurar'} onClick={() => mudar({ restaurar: true }, 'restaurar')}>Voltar ao automático</Botao>}
              <Botao tam="sm" variante="secundario" icone={Copy} disabled={!est.texto} onClick={copiarCapitulos}>Copiar capítulos</Botao>
            </div>
          </div>
        </>
      )}
    </Cartao>
  )
}

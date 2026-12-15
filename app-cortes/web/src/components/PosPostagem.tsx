import { useEffect, useState } from 'react'
import { BarChart3, MessageSquarePlus, Pencil, RotateCcw } from 'lucide-react'
import { apiDia } from '../api/diaADia'
import type { ResultadoPost } from '../api/types'
import { useToast } from './Toast'
import { Botao, BotaoCopiar } from './ui'

/** H1: comentário para fixar (sugerido junto com o título e as hashtags; dá para editar). */
export function ComentarioFixar({ lote, item, texto, editado, aoMudar }:
  { lote: string; item: string; texto?: string; editado?: boolean; aoMudar?: (t: string, editado: boolean) => void }) {
  const toast = useToast()
  const [valor, setValor] = useState(texto ?? '')
  const [editando, setEditando] = useState(false)
  const [salvando, setSalvando] = useState(false)
  useEffect(() => { setValor(texto ?? ''); setEditando(false) }, [texto, lote, item])
  if (!texto && !editando) return null

  async function salvar(novo: string) {
    setSalvando(true)
    try {
      const r = await apiDia.salvarComentario(lote, item, novo)
      setValor(r.comentario_fixar)
      aoMudar?.(r.comentario_fixar, r.comentario_editado)
      setEditando(false)
    } catch (e) { toast.erro(e) } finally { setSalvando(false) }
  }

  return (
    <div className="rounded-xl border border-linha bg-painel2 px-3.5 py-3">
      <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
        <span className="flex items-center gap-1.5 text-[13px] font-medium text-texto"><MessageSquarePlus className="h-4 w-4 text-texto2" aria-hidden />Comentário para fixar</span>
        {!editando && (
          <span className="flex items-center gap-1">
            {editado && <button type="button" onClick={() => salvar('')} disabled={salvando} title="Voltar para a sugestão do app"
              className="inline-flex h-8 items-center gap-1 rounded-lg px-2 text-[12px] text-texto2 hover:bg-painel3 hover:text-texto"><RotateCcw className="h-3.5 w-3.5" />Sugestão</button>}
            <button type="button" onClick={() => setEditando(true)} className="inline-flex h-8 items-center gap-1 rounded-lg px-2 text-[12px] text-texto2 hover:bg-painel3 hover:text-texto"><Pencil className="h-3.5 w-3.5" />Editar</button>
            <BotaoCopiar texto={valor} rotulo="Copiar" variante="fantasma" />
          </span>
        )}
      </div>
      {editando ? (
        <div className="mt-2">
          <textarea className="campo min-h-[64px] py-2 leading-5" maxLength={500} value={valor} onChange={(e) => setValor(e.target.value)} autoFocus aria-label="Comentário para fixar" />
          <div className="mt-2 flex justify-end gap-2">
            <Botao tam="sm" variante="fantasma" onClick={() => { setValor(texto ?? ''); setEditando(false) }}>Cancelar</Botao>
            <Botao tam="sm" variante="primario" carregando={salvando} disabled={!valor.trim()} onClick={() => salvar(valor)}>Salvar</Botao>
          </div>
        </div>
      ) : (
        <p className="mt-1 text-[14px] leading-5 text-texto">{valor}</p>
      )}
      <p className="mt-1.5 text-[12px] leading-4 text-texto3">Depois de postar, comente isto no próprio vídeo e fixe (segure o comentário › Fixar). Puxa conversa nas primeiras horas.</p>
    </div>
  )
}

const CAMPOS: { k: 'views' | 'curtidas' | 'comentarios'; rotulo: string }[] = [
  { k: 'views', rotulo: 'Visualizações' }, { k: 'curtidas', rotulo: 'Curtidas' }, { k: 'comentarios', rotulo: 'Comentários' },
]
const fmt = (n: number | null | undefined) => (n == null ? '–' : n.toLocaleString('pt-BR'))

/** H2: resultado do post (~2 dias depois). Soma de todas as redes; números só. */
export function ResultadoDoPost({ lote, item, resultado, aoSalvar, compacto }:
  { lote: string; item: string; resultado?: ResultadoPost | null; aoSalvar?: (r: ResultadoPost) => void; compacto?: boolean }) {
  const toast = useToast()
  const [v, setV] = useState<Record<string, string>>({})
  const [editando, setEditando] = useState(!resultado)
  const [salvando, setSalvando] = useState(false)
  useEffect(() => {
    setV(Object.fromEntries(CAMPOS.map(({ k }) => [k, resultado?.[k] != null ? String(resultado[k]) : ''])))
    setEditando(!resultado)
  }, [resultado, lote, item])

  async function salvar() {
    setSalvando(true)
    try {
      const r = await apiDia.salvarResultado(lote, item, Object.fromEntries(Object.entries(v).filter(([, x]) => x.trim() !== '')))
      aoSalvar?.(r.resultado_post)
      setEditando(false)
      toast.ok('Resultado anotado.')
    } catch (e) { toast.erro(e) } finally { setSalvando(false) }
  }

  if (!editando && resultado) {
    return (
      <div className="flex items-center gap-3 rounded-xl border border-linha bg-painel2 px-3.5 py-2.5 text-[13px]">
        <BarChart3 className="h-4 w-4 shrink-0 text-texto2" aria-hidden />
        <span className="num flex-1 text-texto2">
          <span className="font-semibold text-texto">{fmt(resultado.views)}</span> views · {fmt(resultado.curtidas)} curtidas · {fmt(resultado.comentarios)} coment. <span className="text-texto3">(soma das redes)</span>
        </span>
        <button type="button" onClick={() => setEditando(true)} className="inline-flex h-8 items-center gap-1 rounded-lg px-2 text-[12px] text-texto2 hover:bg-painel3 hover:text-texto"><Pencil className="h-3.5 w-3.5" />Corrigir</button>
      </div>
    )
  }
  return (
    <div className={compacto ? '' : 'rounded-xl border border-linha bg-painel2 px-3.5 py-3'}>
      {!compacto && <div className="flex items-center gap-1.5 text-[13px] font-medium text-texto"><BarChart3 className="h-4 w-4 text-texto2" aria-hidden />Como foi o post?</div>}
      {!compacto && <p className="mt-0.5 text-[12px] leading-4 text-texto3">Uns 2 dias depois de postar, anote a soma de todas as redes (TikTok + Reels + Shorts…). O app aprende com isso qual horário e qual tipo de corte rende mais.</p>}
      {compacto && <p className="text-[12px] leading-4 text-texto3">Some os números de todas as redes onde postou.</p>}
      <div className="mt-2 grid grid-cols-3 gap-2">
        {CAMPOS.map(({ k, rotulo }) => (
          <label key={k} className="min-w-0">
            <span className="mb-1 block text-[12px] text-texto2">{rotulo}</span>
            <input className="campo num h-9" inputMode="numeric" value={v[k] ?? ''} placeholder="0"
              onChange={(e) => setV({ ...v, [k]: e.target.value.replace(/[^\d.]/g, '') })}
              onKeyDown={(e) => { if (e.key === 'Enter' && v.views?.trim()) void salvar() }} />
          </label>
        ))}
      </div>
      <div className="mt-2 flex justify-end gap-2">
        {resultado && <Botao tam="sm" variante="fantasma" onClick={() => setEditando(false)}>Cancelar</Botao>}
        <Botao tam="sm" variante="primario" carregando={salvando} disabled={!v.views?.trim()} onClick={salvar}>Anotar</Botao>
      </div>
    </div>
  )
}

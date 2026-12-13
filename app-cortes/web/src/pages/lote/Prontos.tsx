import { useState } from 'react'
import { AlertTriangle, CheckCircle2, Clock, Download, Send } from 'lucide-react'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import type { Lote, Pronto } from '../../api/types'
import { BotaoCopiar, Cartao, Interruptor, Selo, corNota } from '../../components/ui'
import { Video } from '../../components/Midia'
import { useToast } from '../../components/Toast'
import { cx, mmss } from '../../lib/formato'

const DICA: [string, string][] = [
  ['Tela preta', 'Confira o trecho; se for transição da câmera, encurte o fim.'],
  ['Silêncio longo', 'Ligue “Tirar pausas” nos ajustes do corte e renderize de novo.'],
  ['Duração', 'Confira se o corte não ficou curto demais.'],
  ['Rosto cortado', 'Troque o enquadramento para “Vídeo inteiro com fundo desfocado”.'],
]
const dicaDe = (p: string) => DICA.find(([k]) => p.startsWith(k))?.[1]

function CartaoPronto({ lote, p, horizontal, aoMudar }: { lote: Lote; p: Pronto; horizontal: boolean; aoMudar: (p: Pronto) => void }) {
  const toast = useToast()
  const avisos = [...(p.qualidade.tecnico ?? []), ...(p.qualidade.visual?.problemas ?? [])]
  const nota = p.qualidade.visual?.nota
  const [salvando, setSalvando] = useState(false)

  async function postado(v: boolean) {
    setSalvando(true)
    aoMudar({ ...p, postado: v })
    try {
      await api.editarCorte(lote.id, p.item_id, { postado: v })
    } catch (e) {
      aoMudar({ ...p, postado: !v })
      toast.erro(e)
    } finally {
      setSalvando(false)
    }
  }

  return (
    <Cartao className={cx('flex flex-col overflow-hidden', horizontal && 'md:flex-row')}>
      <div className={cx('relative bg-black', horizontal ? 'md:w-[58%]' : '')}>
        <Video src={p.url} poster={p.miniatura_url} controls className={cx('w-full', horizontal ? 'aspect-video' : 'aspect-[9/16]')} textoSem="Vídeo pronto" />
        {p.postado && <span className="absolute left-2.5 top-2.5"><Selo cor="verde" icone={CheckCircle2} className="bg-[#0d1f18]">Postado</Selo></span>}
      </div>
      <div className="flex flex-1 flex-col p-4">
        <div className="flex items-center gap-2 text-[12px] text-texto2">
          {p.horario && <span className="flex items-center gap-1 font-medium text-texto"><Clock className="h-3.5 w-3.5 text-violeta-claro" />{p.horario}</span>}
          <span className="num">{mmss(p.duracao)}</span>
          {nota != null && <span className="num ml-auto flex items-center gap-1 whitespace-nowrap" title={`Qualidade visual ${nota}/100 (o crítico confere os quadros do vídeo final)`}>
            <span className="h-2 w-2 rounded-full" style={{ background: corNota(nota) }} />{nota}</span>}
        </div>
        <h3 className="mt-1.5 text-[14px] font-semibold leading-5">{p.titulo}</h3>
        {avisos.length > 0 && (
          <ul className="mt-2.5 space-y-1.5">
            {avisos.map((a) => (
              <li key={a} className="rounded-lg border border-faixa/25 bg-faixa/[0.06] px-2.5 py-1.5 text-[12px] leading-[18px]">
                <span className="flex gap-1.5 text-faixa"><AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" />{a}</span>
                {dicaDe(a) && <span className="mt-0.5 block pl-[18px] text-texto2">{dicaDe(a)}</span>}
              </li>
            ))}
          </ul>
        )}
        <div className="mt-auto pt-3">
          <div className="flex flex-wrap gap-1.5">
            <BotaoCopiar texto={p.titulo} rotulo="Título" />
            <BotaoCopiar texto={p.descricao} rotulo="Descrição" />
            <BotaoCopiar texto={p.legenda_completa} rotulo="Legenda completa" variante="suave" />
          </div>
          <div className="mt-3 flex items-center justify-between border-t border-linha pt-3">
            <label className="flex cursor-pointer items-center gap-2 text-[13px]">
              <Interruptor ligado={p.postado} mudar={postado} desativado={salvando} />Já postei
            </label>
            <div className="flex items-center gap-1">
              <Link to={`/publicar?lote=${encodeURIComponent(lote.id)}&item=${encodeURIComponent(p.item_id)}`} title="Publicar"
                className="flex h-8 items-center gap-1.5 rounded-lg px-2 text-[13px] text-texto2 hover:bg-painel2 hover:text-texto"><Send className="h-4 w-4" />Publicar</Link>
              {p.url ? (
                <a href={p.url} download={p.arquivo} title="Baixar o arquivo" className="flex h-8 w-8 items-center justify-center rounded-lg text-texto2 hover:bg-painel2 hover:text-texto"><Download className="h-4 w-4" /></a>
              ) : <span className="flex h-8 w-8 items-center justify-center text-texto3 opacity-40"><Download className="h-4 w-4" /></span>}
            </div>
          </div>
        </div>
      </div>
    </Cartao>
  )
}

export function Prontos({ lote, aoMudar }: { lote: Lote; aoMudar: (lista: Pronto[]) => void }) {
  const lista = [...lote.prontos].sort((a, b) => (a.horario || '99').localeCompare(b.horario || '99'))
  const edicao = lote.modo === 'edicao'
  return (
    <div className={cx('grid gap-4', edicao ? 'grid-cols-1' : 'grid-cols-4 xl:grid-cols-5 2xl:grid-cols-6')}>
      {lista.map((p) => (
        <CartaoPronto key={p.item_id} lote={lote} p={p} horizontal={edicao && lote.formato === 'horizontal'}
          aoMudar={(novo) => aoMudar(lote.prontos.map((x) => (x.item_id === novo.item_id ? novo : x)))} />
      ))}
    </div>
  )
}

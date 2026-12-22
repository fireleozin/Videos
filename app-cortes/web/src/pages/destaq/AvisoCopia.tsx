// Vídeo grande arrastado para a janela: o app só recebe copiando ele inteiro. Antes, diz o tamanho e oferece escolher no PC,
// que não copia nada; copiando, mostra o andamento e deixa cancelar.
import { useEffect, useRef, useState } from 'react'
import { Copy, FolderOpen, X } from 'lucide-react'
import { Aviso, Barra, Botao, BotaoIcone } from '../../components/ui'
import { useApp } from '../../lib/contexto'
import { bytes, cx, gb, plural } from '../../lib/formato'
import type { VideosEscolhidos } from './EscolhaVideos'
import { escolherCopia } from './escolherVideos'

/** bytes por segundo: um palpite baixo até a primeira cópia dizer quanto este PC faz */
let ritmo = 32 * 1024 * 1024
const FOLGA = 1024 ** 3
const tam = (n: number) => (n >= FOLGA ? gb(n / FOLGA) : bytes(n))
const tempo = (s: number) => (s < 50 ? 'menos de 1 min' : `uns ${Math.max(1, Math.round(s / 60))} min`)

/** Espaço livre no disco onde o app guarda tudo. null = ainda não sei. */
function useLivre(): number | null {
  const { sistema } = useApp()
  const d = sistema?.armazenamento.find((x) => x.nome.toUpperCase() === (sistema.disco_app ?? 'D:').toUpperCase())
  return d ? d.livre_gb * 1024 ** 3 : null
}

export function AvisoCopia({ v, className }: { v: VideosEscolhidos; className?: string }) {
  const livre = useLivre()
  const total = v.paraCopiar.reduce((s, f) => s + f.size, 0), n = v.paraCopiar.length
  if (!n) return <Copiando v={v} className={className} />
  const semLugar = livre !== null && total > livre - FOLGA, noPc = !escolherCopia()
  return (
    <Aviso tipo={semLugar ? 'alerta' : 'info'} icone={Copy} className={cx('text-left', className)} acao={<BotaoIcone icone={X} rotulo="Desistir de copiar" className="max-[999px]:!h-11 max-[999px]:!w-11" onClick={v.naoCopiar} />}>
      <div data-copia="pergunta" role="alert" className="text-[13px] leading-5 text-texto2">
        {semLugar ? <><span className="font-medium text-texto">Não cabe uma cópia de {tam(total)}: há {tam(livre!)} livres.</span>{noPc ? ' Escolha no PC: nada é copiado.' : ' Libere espaço e tente de novo.'}</>
          : <><span className="font-medium text-texto">Vou copiar {tam(total)} para o app</span> ({tempo(total / ritmo)}{livre !== null && `; há ${tam(livre)} livres`}).</>}
        <span className="mt-2 flex flex-wrap gap-2">
          {!semLugar && <Botao tam="sm" className="max-[999px]:!h-11" onClick={v.copiar}>Copiar</Botao>}
          {noPc && <Botao tam="sm" icone={FolderOpen} className="max-[999px]:!h-11" carregando={v.abrindo} onClick={() => { v.naoCopiar(); void v.abrirJanela() }}>Escolher no PC, sem copiar</Botao>}
        </span>
      </div>
    </Aviso>
  )
}

function Copiando({ v, className }: { v: VideosEscolhidos; className?: string }) {
  const l = v.videos.filter((x) => x.estado === 'enviando'), total = l.reduce((s, x) => s + (x.tamanho ?? 0), 0), foi = l.reduce((s, x) => s + (x.tamanho ?? 0) * (x.progresso ?? 0), 0)
  const copiando = l.length > 0
  const inicio = useRef<{ t: number; foi: number } | null>(null), ultimo = useRef(0)
  const [, tique] = useState(0)
  useEffect(() => {
    if (!copiando) { inicio.current = null; return }
    const t = setInterval(() => tique((x) => x + 1), 2000)
    return () => clearInterval(t)
  }, [copiando])
  if (!copiando) return null
  const agora = Date.now() / 1000
  // um vídeo terminou e saiu da conta, ou entrou outro: começa a medir de novo
  if (!inicio.current || foi < ultimo.current) inicio.current = { t: agora, foi }
  ultimo.current = foi
  const passou = agora - inicio.current.t, andou = foi - inicio.current.foi
  if (passou > 5 && andou > 0) ritmo = andou / passou
  const pct = total ? Math.floor((foi / total) * 100) : Math.floor((l.reduce((s, x) => s + (x.progresso ?? 0), 0) / l.length) * 100)
  return (
    <div data-copia="andando" className={cx('flex items-center gap-3 rounded-xl border border-linha bg-painel2/60 px-3.5 py-2.5 text-left', className)}>
      <div className="min-w-0 flex-1">
        <p className="num text-[13px] leading-5 text-texto2"><span className="font-medium text-texto">Copiando {plural(l.length, 'vídeo', 'vídeos')}: {pct}%</span>{passou > 5 && andou > 0 && `, ${tempo((total - foi) / ritmo) === 'menos de 1 min' ? 'falta menos de 1 min' : `faltam ${tempo((total - foi) / ritmo)}`}`}</p>
        <Barra valor={pct / 100} className="mt-1.5" />
      </div>
      <Botao tam="sm" className="max-[999px]:!h-11" onClick={() => l.forEach(v.tirar)}>Cancelar a cópia</Botao>
    </div>
  )
}

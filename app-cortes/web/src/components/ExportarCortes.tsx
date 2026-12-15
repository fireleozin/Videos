import { useEffect, useState } from 'react'
import { CheckCircle2, FolderOpen, FolderSearch, HardDriveDownload, Usb, XCircle } from 'lucide-react'
import { apiDia } from '../api/diaADia'
import type { EstadoExportar } from '../api/diaADia'
import { bytes, faltam, plural } from '../lib/formato'
import { useToast } from './Toast'
import { Aviso, Barra, Botao, Modal } from './ui'

const lembrar = 'ultimo_destino_exportar'
const lerLocal = () => { try { return localStorage.getItem(lembrar) || '' } catch { return '' } }

/** G3: copiar os vídeos escolhidos para uma pasta ou pen drive, com progresso. */
export function ModalExportar({ itens, aberto, fechar, aoTerminar }:
  { itens: { lote: string; item: string }[]; aberto: boolean; fechar: () => void; aoTerminar?: () => void }) {
  const toast = useToast()
  const [destino, setDestino] = useState(lerLocal)
  const [legenda, setLegenda] = useState(true)
  const [escolhendo, setEscolhendo] = useState(false)
  const [comecando, setComecando] = useState(false)
  const [estado, setEstado] = useState<EstadoExportar | null>(null)
  const [erro, setErro] = useState<string | null>(null)

  useEffect(() => { if (aberto) { setEstado(null); setErro(null) } }, [aberto])
  useEffect(() => {
    if (!estado || estado.estado !== 'copiando') return
    const t = setTimeout(async () => {
      try {
        const e = await apiDia.estadoExportar(estado.id)
        setEstado(e)
        if (e.estado === 'pronto') { toast.ok(`${plural(e.total, 'vídeo copiado', 'vídeos copiados')}.`); aoTerminar?.() }
      } catch (x) { setErro(String((x as Error)?.message ?? x)) }
    }, 500)
    return () => clearTimeout(t)
  }, [estado]) // eslint-disable-line react-hooks/exhaustive-deps

  async function escolher() {
    setEscolhendo(true)
    try {
      const r = await apiDia.escolherDestino()
      if (r.caminho) setDestino(r.caminho)
    } catch (e) { toast.erro(e) } finally { setEscolhendo(false) }
  }
  async function comecar() {
    setComecando(true)
    setErro(null)
    try {
      const e = await apiDia.exportar(itens, destino.trim(), legenda)
      try { localStorage.setItem(lembrar, destino.trim()) } catch { /* sem armazenamento */ }
      setEstado(e)
    } catch (e) { setErro(String((e as Error)?.message ?? e)) } finally { setComecando(false) }
  }

  const copiando = estado?.estado === 'copiando'
  return (
    <Modal aberto={aberto} fechar={copiando ? () => {} : fechar} titulo={`Exportar ${plural(itens.length, 'vídeo', 'vídeos')}`} largura="max-w-lg">
      {!estado && (
        <>
          <p className="-mt-1 text-[13px] leading-5 text-texto2">Copia os vídeos prontos para uma pasta ou um pen drive (para levar ao PC do Danilo ou guardar). Os originais continuam no app.</p>
          <label className="rotulo mt-4" htmlFor="destino-exp">Para onde copiar</label>
          <div className="flex gap-2">
            <input id="destino-exp" className="campo min-w-0 flex-1 font-mono text-[13px]" value={destino} onChange={(e) => setDestino(e.target.value)}
              placeholder="E:\Cortes do Danilo" spellCheck={false} onKeyDown={(e) => { if (e.key === 'Enter' && destino.trim()) void comecar() }} />
            <Botao icone={FolderSearch} carregando={escolhendo} onClick={escolher}>Escolher…</Botao>
          </div>
          <p className="mt-1.5 flex items-center gap-1.5 text-[12px] leading-4 text-texto3"><Usb className="h-3.5 w-3.5 shrink-0" aria-hidden />Pen drive: conecte antes e escolha a letra dele (ex.: E:). O disco C: não é usado.</p>
          <label className="mt-4 flex cursor-pointer items-start gap-2.5 text-[13px] leading-5 text-texto2">
            <input type="checkbox" className="mt-0.5 h-4 w-4 accent-[rgb(var(--primario))]" checked={legenda} onChange={(e) => setLegenda(e.target.checked)} />
            <span>Junto de cada vídeo, um arquivo <span className="font-mono text-[12px]">.txt</span> com o título, a descrição e as hashtags (para colar no celular).</span>
          </label>
          {erro && <Aviso tipo="erro" className="mt-4">{erro}</Aviso>}
          <div className="mt-5 flex justify-end gap-2">
            <Botao variante="fantasma" onClick={fechar}>Cancelar</Botao>
            <Botao variante="primario" icone={HardDriveDownload} carregando={comecando} disabled={!destino.trim()} onClick={comecar}>Copiar {plural(itens.length, 'vídeo', 'vídeos')}</Botao>
          </div>
        </>
      )}
      {estado && (
        <div aria-live="polite">
          <div className="flex items-center gap-2 text-[14px] font-medium">
            {estado.estado === 'pronto' ? <CheckCircle2 className="h-5 w-5 text-sucesso" /> : estado.estado === 'copiando' ? null : <XCircle className="h-5 w-5 text-erro" />}
            {estado.estado === 'pronto' ? 'Pronto!' : estado.estado === 'copiando' ? `Copiando ${Math.min(estado.feitos + 1, estado.total)} de ${estado.total}…` : estado.estado === 'cancelado' ? 'Cópia cancelada' : 'A cópia parou'}
          </div>
          <Barra valor={estado.progresso} className="mt-3 h-2" cor={estado.estado === 'pronto' ? 'bg-sucesso' : 'bg-primario'} />
          <div className="num mt-1.5 flex justify-between gap-3 text-[12px] text-texto3">
            <span className="truncate">{estado.atual || estado.destino}</span>
            <span className="shrink-0">{bytes(estado.bytes_feitos)} de {bytes(estado.bytes_total)}{faltam(estado.eta_s) ? ` · ${faltam(estado.eta_s)}` : ''}</span>
          </div>
          {estado.pulados > 0 && <p className="mt-2 text-[12px] text-texto2">{plural(estado.pulados, 'vídeo já estava lá', 'vídeos já estavam lá')} (mesmo nome e tamanho): não foi copiado de novo.</p>}
          {(estado.erro || erro) && <Aviso tipo="erro" className="mt-3">{estado.erro || erro}</Aviso>}
          <div className="mt-5 flex justify-end gap-2">
            {copiando && <Botao variante="fantasma" onClick={async () => { try { setEstado(await apiDia.cancelarExportar(estado.id)) } catch (e) { toast.erro(e) } }}>Cancelar a cópia</Botao>}
            {estado.estado === 'pronto' && <Botao icone={FolderOpen} onClick={async () => { try { await apiDia.abrirDestino(estado.id) } catch (e) { toast.erro(e) } }}>Abrir a pasta</Botao>}
            {!copiando && <Botao variante="primario" onClick={fechar}>Fechar</Botao>}
          </div>
        </div>
      )}
    </Modal>
  )
}

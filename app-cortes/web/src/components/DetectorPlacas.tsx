import { useEffect, useState } from 'react'
import { Car, Download, Scale, Trash2 } from 'lucide-react'
import { apiEditor } from '../api/editorApi'
import type { EstadoPlacasIA } from '../api/tiposEditor'
import { Barra, Botao, Interruptor, Segmentado, useConfirmar } from './ui'
import { useToast } from './Toast'
import { mmss } from '../lib/formato'

/** Configurações: "Detector de placas melhor (opcional)". Modelo AGPL-3.0, baixado só depois do aviso, na pasta do
 *  app (D:). Sem ele, o app usa o detector simples (OpenCV). `soSeInstalado`: canal que não é de motorista (1.7.4) não
 *  oferece o download; o quadro só aparece se o modelo já está neste PC. */
export function DetectorPlacas({ soSeInstalado = false }: { soSeInstalado?: boolean }) {
  const toast = useToast()
  const confirmar = useConfirmar()
  const [e, setE] = useState<EstadoPlacasIA | null>(null)
  const [variante, setVariante] = useState<'n' | 's'>('s')
  const carregar = () => apiEditor.placasIA().then((d) => { setE(d); if (!d.instalado) setVariante(d.padrao) }).catch(() => setE(null))
  useEffect(() => { void carregar() }, [])
  // acompanha o download
  useEffect(() => {
    if (!e?.baixando) return
    const t = setInterval(() => {
      apiEditor.placasIA().then((d) => {
        setE(d)
        if (!d.baixando) {
          if (d.instalado) toast.ok('Detector de placas melhor baixado e conferido.')
          else if (d.erro) toast.erro(d.erro)
        }
      }).catch(() => {})
    }, 800)
    return () => clearInterval(t)
  }, [e?.baixando, toast])

  if (!e || (soSeInstalado && !e.instalado && !e.baixando)) return null
  async function baixar() {
    if (!e) return
    if (!(await confirmar({ titulo: 'Baixar o detector de placas melhor?', texto: e.aviso, confirmar: 'Baixar mesmo assim', focoCancelar: true }))) return
    try { setE(await apiEditor.baixarPlacasIA(variante)) } catch (x) { toast.erro(x) }
  }
  async function apagar() {
    if (!(await confirmar({ titulo: 'Apagar o detector de placas melhor?', texto: 'O app volta a usar o detector simples. Dá para baixar de novo depois.', confirmar: 'Apagar', perigo: true }))) return
    try { setE(await apiEditor.apagarPlacasIA()) } catch (x) { toast.erro(x) }
  }
  const porMin = e.segundos_por_minuto

  return (
    <div className="py-3">
      <div className="flex items-start gap-3">
        <Car className="mt-0.5 h-4 w-4 shrink-0 text-primario-claro" aria-hidden />
        <div className="min-w-0 flex-1">
          <span className="flex flex-wrap items-center gap-2 text-[14px] text-texto">Detector de placas melhor (opcional)
            <span className="rounded-full bg-primario-fundo px-2 py-0.5 text-[12px] font-medium text-primario-claro">Recomendado para vlogs</span></span>
          <span className="mt-0.5 block text-[12px] leading-[18px] text-texto3">
            Acha placas pequenas e de longe (estacionamento, trânsito) que o detector simples perde. Roda no processador
            e é baixado à parte para a pasta do app.
          </span>
          <span className="mt-1 flex items-center gap-1.5 text-[12px] text-texto2"><Scale className="h-3.5 w-3.5" aria-hidden />Licença {e.licenca}: uso próprio sem problema; se o app for vendido, exige abrir o código.</span>
        </div>
      </div>
      <div className="mt-2.5 pl-7">
        {e.instalado ? (
          <div className="space-y-1.5">
            <Interruptor compacto ligado={e.ligado} mudar={async (v) => { try { setE(await apiEditor.ligarPlacasIA(v)) } catch (x) { toast.erro(x) } }}
              rotulo="Usar o detector melhor"
              descricao={`Instalado: ${e.variantes.find((x) => x.id === e.instalado)?.nome ?? e.instalado}.${porMin ? ` Uns ${mmss(porMin)} por minuto de vídeo neste PC (só na primeira vez; depois fica guardado).` : ''}`} />
            <Botao tam="sm" variante="fantasma" icone={Trash2} onClick={apagar}>Apagar o detector</Botao>
          </div>
        ) : e.baixando ? (
          <div className="max-w-sm">
            <span className="text-[12px] text-texto2">Baixando e conferindo… {Math.round(e.progresso * 100)}%</span>
            <Barra valor={e.progresso} className="mt-1" />
          </div>
        ) : (
          <div className="flex flex-wrap items-center gap-2">
            <Segmentado tam="sm" valor={variante} mudar={setVariante}
              opcoes={e.variantes.map((v) => ({ valor: v.id, rotulo: `${v.nome}${v.id === e.padrao ? ' · recomendado' : ''}` }))} />
            <Botao tam="sm" icone={Download} onClick={baixar}>Baixar</Botao>
            {e.erro && <span className="w-full text-[12px] text-erro">{e.erro}</span>}
          </div>
        )}
      </div>
    </div>
  )
}

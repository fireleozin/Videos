import { useRef, useState } from 'react'
import { ImagePlus, Loader2, Trash2 } from 'lucide-react'
import { apiEfeitos, LOGO_PADRAO } from '../api/efeitosProntos'
import type { InfoLogo, LogoAparencia } from '../api/efeitosProntos'
import { useToast } from './Toast'
import { Aviso, Botao, Deslizante, Interruptor, Segmentado, useConfirmar } from './ui'
import { usePalco } from '../lib/tema'

/** Logo própria em PNG (G2): enviar, ligar, tamanho (até 18% da largura), canto e opacidade. Desligada por padrão. */
export function LogoCanal({ valor, mudar, info, setInfo }:
  { valor: LogoAparencia | undefined; mudar: (l: LogoAparencia) => void; info: InfoLogo | undefined; setInfo: (i: InfoLogo) => void }) {
  const toast = useToast()
  const confirmar = useConfirmar()
  const palco = usePalco()
  const lg = { ...LOGO_PADRAO, ...(valor ?? {}) }
  const [enviando, setEnviando] = useState(false)
  const [semFundo, setSemFundo] = useState<boolean | null>(null)
  const input = useRef<HTMLInputElement>(null)
  const tem = !!info?.url
  const set = (p: Partial<LogoAparencia>) => mudar({ ...lg, ...p })

  async function enviar(f: File) {
    setEnviando(true)
    try {
      const r = await apiEfeitos.enviarLogo(f).promessa
      setInfo(r)
      setSemFundo(r.transparente ?? null)
      if (!lg.mostrar) set({ mostrar: true })
      toast.ok('Logo enviada. Confira na prévia e salve o estilo.')
    } catch (e) { toast.erro(e) } finally { setEnviando(false) }
  }

  async function apagar() {
    if (!(await confirmar({ titulo: 'Tirar a logo?', texto: 'A imagem sai deste PC e os próximos vídeos saem sem logo. Os já feitos não mudam.', confirmar: 'Tirar', perigo: true }))) return
    try { setInfo(await apiEfeitos.apagarLogo()); set({ mostrar: false }) } catch (e) { toast.erro(e) }
  }

  return (
    <div className="rounded-xl border border-linha p-4">
      <div className="flex items-start gap-4">
        <div {...palco} className="flex h-16 w-16 shrink-0 items-center justify-center overflow-hidden rounded-lg border border-linha2 bg-[repeating-conic-gradient(#2a2d36_0_25%,#1d2027_0_50%)] bg-[length:12px_12px] text-texto">
          {enviando ? <Loader2 className="h-5 w-5 animate-spin" /> : tem ? <img src={info!.url!} alt="Logo do canal" className="max-h-full max-w-full object-contain" />
            : <ImagePlus className="h-5 w-5 text-texto3" />}
        </div>
        <div className="min-w-0 flex-1">
          <div className="text-[14px] font-medium">Logo própria (opcional)</div>
          <p className="mt-0.5 text-[12px] leading-[17px] text-texto3">PNG com fundo transparente, no canto de cima. Aparece depois que o gancho sai, pequena e um pouco transparente, para não brigar com o rosto. Desligada por padrão.</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <Botao tam="sm" icone={ImagePlus} carregando={enviando} onClick={() => input.current?.click()}>{tem ? 'Trocar imagem' : 'Enviar logo'}</Botao>
            {tem && <Botao tam="sm" variante="fantasma" icone={Trash2} onClick={apagar}>Tirar</Botao>}
          </div>
          <input ref={input} type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) enviar(f); e.target.value = '' }} />
        </div>
      </div>
      {semFundo === false && (
        <Aviso tipo="alerta" className="mt-3 py-2">Essa imagem não tem fundo transparente: vai aparecer um retângulo em volta. Se tiver, use a versão em PNG sem fundo.</Aviso>
      )}
      {tem && (
        <div className="mt-3 divide-y divide-linha border-t border-linha">
          <Interruptor compacto ligado={lg.mostrar} mudar={(v) => set({ mostrar: v })} rotulo="Mostrar a logo nos vídeos" />
          <div className="grid grid-cols-1 gap-x-6 gap-y-2 pt-3 sm:grid-cols-2">
            <div>
              <div className="rotulo">Canto</div>
              <Segmentado tam="sm" className="w-full" valor={lg.posicao} mudar={(v) => set({ posicao: v })}
                opcoes={[{ valor: 'sup_esq', rotulo: 'Em cima, à esquerda' }, { valor: 'sup_dir', rotulo: 'Em cima, à direita' }]} />
              <p className="mt-1 text-[12px] leading-[17px] text-texto3">Embaixo ficam a legenda e os botões das redes.</p>
            </div>
            <div className="space-y-1">
              <Deslizante rotulo="Tamanho (% da largura)" valor={lg.largura_pct} min={6} max={18} mudar={(v) => set({ largura_pct: v })} />
              <Deslizante rotulo="Opacidade" valor={lg.opacidade_pct} min={70} max={85} mudar={(v) => set({ opacidade_pct: v })} />
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

import { useRef, useState } from 'react'
import { Download, PackageOpen, ShieldCheck, Upload } from 'lucide-react'
import { api, MOCK } from '../api/client'
import { apiDia } from '../api/diaADia'
import type { ResumoPacote } from '../api/diaADia'
import { plural } from '../lib/formato'
import { useDados } from '../lib/hooks'
import { useToast } from './Toast'
import { Aviso, Botao, Modal } from './ui'

/** H6 (+P13): levar o canal para outro PC e trazer de volta, com a série e a meta juntas. */
export function PacoteCanal({ canal, nomeCanal, aoImportar }: { canal: string; nomeCanal: string; aoImportar?: () => void }) {
  const toast = useToast()
  const entrada = useRef<HTMLInputElement>(null)
  const [arquivo, setArquivo] = useState<File | null>(null)
  const [resumo, setResumo] = useState<ResumoPacote | null>(null)
  const [conferindo, setConferindo] = useState(false)
  const [importando, setImportando] = useState(false)
  const [trocarLogo, setTrocarLogo] = useState(false)
  const [tornarPadrao, setTornarPadrao] = useState(false)
  // 1.7.2: só fala da série quando o canal tem uma ligada
  const serie = !!useDados(() => api.serie(canal), [canal]).dados?.ligado

  async function escolher(f: File | undefined) {
    if (!f) return
    setConferindo(true)
    try {
      setArquivo(f)
      const r = await apiDia.conferirPacote(f)
      setTornarPadrao(!!(r.sugerir_padrao || r.substitui_meu_canal))
      setResumo(r)
    } catch (e) { toast.erro(e); setArquivo(null) } finally {
      setConferindo(false)
      if (entrada.current) entrada.current.value = ''
    }
  }
  async function importar() {
    if (!arquivo) return
    setImportando(true)
    try {
      const r = await apiDia.importarPacote(arquivo, trocarLogo, tornarPadrao && !resumo?.padrao_atual)
      toast.ok(`Canal ${resumo?.nome ?? r.canal} ${r.criado ? 'criado' : 'atualizado'}${r.padrao ? ' e agora é o padrão' : ''}${r.dias_atualizados ? ` · ${plural(r.dias_atualizados, 'dia da meta juntado', 'dias da meta juntados')}` : ''}.`)
      setResumo(null)
      setArquivo(null)
      aoImportar?.()
    } catch (e) { toast.erro(e) } finally { setImportando(false) }
  }

  return (
    <div>
      <div className="grid grid-cols-2 gap-3">
        <a href={MOCK ? undefined : apiDia.urlPacote(canal)} download onClick={MOCK ? () => toast.info('Exemplo: o pacote seria baixado agora.') : undefined}
          className="flex items-start gap-3 rounded-xl border border-linha bg-painel2 px-4 py-3 text-left hover:border-linha2 hover:bg-painel3">
          <Download className="mt-0.5 h-5 w-5 shrink-0 text-texto2" />
          <span className="text-[13px] leading-5"><span className="block font-medium text-texto">Exportar {nomeCanal}</span>
            <span className="text-texto2">Baixa um .zip para levar no pen drive, no WhatsApp ou no Drive.</span></span>
        </a>
        <button type="button" onClick={() => entrada.current?.click()} disabled={conferindo}
          className="flex items-start gap-3 rounded-xl border border-linha bg-painel2 px-4 py-3 text-left hover:border-linha2 hover:bg-painel3 disabled:opacity-60">
          <Upload className="mt-0.5 h-5 w-5 shrink-0 text-texto2" />
          <span className="text-[13px] leading-5"><span className="block font-medium text-texto">{conferindo ? 'Conferindo o pacote…' : 'Importar um pacote'}</span>
            <span className="text-texto2">Traz o canal do outro PC. Antes de gravar, o app mostra o que vai mudar.</span></span>
        </button>
        <input ref={entrada} type="file" accept=".zip,application/zip" className="hidden" onChange={(e) => escolher(e.target.files?.[0])} />
      </div>
      <p className="mt-2.5 flex items-start gap-1.5 text-[12px] leading-4 text-texto2">
        <ShieldCheck className="mt-px h-3.5 w-3.5 shrink-0 text-sucesso" aria-hidden />
        Vai junto: regras, referências, nomes, hashtags, estilo dos vídeos{serie ? ', foto e o desafio com a meta' : ' e foto'}. Nunca vão senhas, chaves da API, lotes nem vídeos.
      </p>

      <Modal aberto={!!resumo} fechar={() => setResumo(null)} titulo="Importar o pacote do canal" largura="max-w-md">
        {resumo && (
          <>
            <div className="-mt-1 flex items-center gap-2 text-[14px]"><PackageOpen className="h-4 w-4 text-texto2" /><span className="font-medium">{resumo.nome}</span>
              <span className="text-texto3">· {resumo.existe ? 'já existe neste PC: vai ser atualizado' : 'canal novo neste PC'}</span></div>
            <ul className="mt-3 space-y-1.5 text-[13px] leading-5 text-texto2">
              {resumo.regras && <li>Regras do canal: <span className="text-texto">trocadas pelas do pacote</span></li>}
              {resumo.referencias > 0 && <li>{plural(resumo.referencias, 'referência', 'referências')} com o guia de estilo</li>}
              {resumo.estilo && <li>Estilo dos vídeos deste canal</li>}
              {resumo.dias_serie > 0 && <li>Série e meta: {plural(resumo.dias_serie, 'dia anotado', 'dias anotados')}{resumo.dias_novos ? ` (${resumo.dias_novos} novos aqui)` : ''}</li>}
            </ul>
            {resumo.dias_diferentes.length > 0 && (
              <Aviso tipo="alerta" className="mt-3" titulo="Dias com valor diferente">
                {resumo.dias_diferentes.map((d) => `${d.slice(8, 10)}/${d.slice(5, 7)}`).join(', ')}: vale o do pacote (o mais novo). A meta é corrigida só pela diferença.
              </Aviso>
            )}
            {resumo.substitui_meu_canal ? (
              <Aviso tipo="info" className="mt-3" titulo="Este passa a ser o canal do app">
                O “Meu canal” que veio com o app ainda está vazio: ele sai e {resumo.nome} vira o canal padrão.
              </Aviso>
            ) : !resumo.padrao_atual && (
              <label className="mt-3 flex cursor-pointer items-start gap-2.5 text-[13px] leading-5 text-texto2">
                <input type="checkbox" className="mt-0.5 h-4 w-4 accent-[rgb(var(--primario))]" checked={tornarPadrao} onChange={(e) => setTornarPadrao(e.target.checked)} />
                <span>Usar como canal padrão (o Estúdio abre nele)</span>
              </label>
            )}
            {resumo.logo && (
              <label className="mt-3 flex cursor-pointer items-start gap-2.5 text-[13px] leading-5 text-texto2">
                <input type="checkbox" className="mt-0.5 h-4 w-4 accent-[rgb(var(--primario))]" checked={trocarLogo} onChange={(e) => setTrocarLogo(e.target.checked)} />
                <span>Trocar também a foto do canal deste PC pela do pacote</span>
              </label>
            )}
            <div className="mt-5 flex justify-end gap-2">
              <Botao variante="fantasma" onClick={() => setResumo(null)}>Cancelar</Botao>
              <Botao variante="primario" carregando={importando} onClick={importar}>Importar</Botao>
            </div>
          </>
        )}
      </Modal>
    </div>
  )
}

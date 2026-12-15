import { useState } from 'react'
import { Bug, ClipboardCopy, FolderOpen, ShieldCheck } from 'lucide-react'
import { apiDia } from '../api/diaADia'
import { api } from '../api/client'
import { copiar } from '../lib/formato'
import { useToast } from './Toast'
import { Botao, Modal } from './ui'

/** G6: "Copiar diagnóstico" e "Relatar problema" no rodapé da barra lateral. */
export function AjudaRodape() {
  const toast = useToast()
  const [copiando, setCopiando] = useState(false)
  const [aberto, setAberto] = useState(false)
  const classe = 'inline-flex h-8 min-w-0 items-center gap-1.5 rounded-lg px-2 text-[12px] text-texto2 transition-colors hover:bg-painel2 hover:text-texto disabled:opacity-60'
  return (
    <div className="flex shrink-0 items-center gap-0.5" role="group" aria-label="Ajuda">
      <button type="button" className={classe} disabled={copiando}
        title="Copia um resumo técnico (versão, placa de vídeo, disco, últimos erros) para colar num pedido de ajuda. Sem chaves, e-mails nem nomes."
        onClick={async () => {
          setCopiando(true)
          try {
            const d = await apiDia.diagnostico()
            if (await copiar(d.texto)) toast.ok('Diagnóstico copiado. Cole na conversa de ajuda (Ctrl+V).')
            else toast.erro('Não consegui copiar. Use "Relatar problema" e o botão Copiar de lá.')
          } catch (e) { toast.erro(e) } finally { setCopiando(false) }
        }}>
        <ClipboardCopy className="h-3.5 w-3.5 shrink-0" /><span className="truncate">{copiando ? 'Copiando…' : 'Copiar diagnóstico'}</span>
      </button>
      <button type="button" className={classe} onClick={() => setAberto(true)} title="Conte o que aconteceu: o app junta o diagnóstico e guarda um arquivo para enviar">
        <Bug className="h-3.5 w-3.5 shrink-0" /><span className="truncate">Relatar problema</span>
      </button>
      <ModalRelatar aberto={aberto} fechar={() => setAberto(false)} />
    </div>
  )
}

function ModalRelatar({ aberto, fechar }: { aberto: boolean; fechar: () => void }) {
  const toast = useToast()
  const [texto, setTexto] = useState('')
  const [diag, setDiag] = useState<string | null>(null)
  const [salvando, setSalvando] = useState(false)
  const [salvo, setSalvo] = useState<string | null>(null)

  async function verDiag() {
    if (diag) return
    try { setDiag((await apiDia.diagnostico()).texto) } catch (e) { toast.erro(e) }
  }
  async function salvarECopiar() {
    setSalvando(true)
    try {
      const r = await apiDia.relatar(texto)
      setSalvo(r.nome)
      const ok = await copiar(r.texto)
      toast.ok(ok ? 'Relato salvo e copiado. Cole na conversa de ajuda ou envie o arquivo.' : 'Relato salvo na pasta do app.')
    } catch (e) { toast.erro(e) } finally { setSalvando(false) }
  }
  const sair = () => { fechar(); setTimeout(() => { setSalvo(null); setDiag(null) }, 200) }

  return (
    <Modal aberto={aberto} fechar={sair} titulo="Relatar problema" largura="max-w-lg">
      <label className="rotulo" htmlFor="relato">O que aconteceu?</label>
      <textarea id="relato" className="campo min-h-[110px] py-2 leading-5" maxLength={4000} value={texto} onChange={(e) => setTexto(e.target.value)}
        placeholder="Ex.: cliquei em Gerar no lote de sexta e parou em 40% com a mensagem “AMF recusou o vídeo”." />
      <p className="mt-1.5 text-[12px] leading-4 text-texto3">Diga o que você fez, o que esperava e o que apareceu na tela. Um print ajuda (envie junto).</p>

      <details className="mt-4 rounded-xl border border-linha bg-painel2" onToggle={(e) => (e.target as HTMLDetailsElement).open && verDiag()}>
        <summary className="cursor-pointer select-none px-3.5 py-2.5 text-[13px] font-medium text-texto">Ver o diagnóstico que vai junto</summary>
        <pre className="max-h-[220px] overflow-auto whitespace-pre-wrap border-t border-linha px-3.5 py-2.5 font-mono text-[12px] leading-[18px] text-texto2">{diag ?? 'Carregando…'}</pre>
      </details>
      <p className="mt-2.5 flex items-start gap-1.5 text-[12px] leading-4 text-texto2">
        <ShieldCheck className="mt-px h-3.5 w-3.5 shrink-0 text-sucesso" aria-hidden />
        O app tira antes chaves de API, senhas, e-mails, telefones, nomes e o nome do usuário do Windows.
      </p>

      {salvo && (
        <div className="mt-4 rounded-xl border border-sucesso/25 bg-sucesso/[0.07] px-3.5 py-2.5 text-[13px] leading-5 text-texto2">
          <span className="font-medium text-texto">Salvo como {salvo}</span> na pasta <span className="font-mono text-[12px]">dados\relatos</span> do app, e o texto foi copiado.
          <button type="button" className="ml-1 inline-flex items-center gap-1 font-medium text-primario-claro hover:underline"
            onClick={async () => { try { await api.abrirPasta('dados') } catch (e) { toast.erro(e) } }}>
            <FolderOpen className="h-3.5 w-3.5" />Abrir a pasta
          </button>
        </div>
      )}
      <div className="mt-5 flex justify-end gap-2">
        <Botao variante="fantasma" onClick={sair}>{salvo ? 'Fechar' : 'Cancelar'}</Botao>
        <Botao variante="primario" icone={ClipboardCopy} carregando={salvando} onClick={salvarECopiar}>Salvar e copiar o relato</Botao>
      </div>
    </Modal>
  )
}

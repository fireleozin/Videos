import { useState } from 'react'
import { Bug, ClipboardCopy, FolderOpen, LifeBuoy, Loader2, ShieldCheck } from 'lucide-react'
import { apiDia } from '../api/diaADia'
import { api } from '../api/client'
import { copiar } from '../lib/formato'
import { useFora } from '../lib/hooks'
import { useToast } from './Toast'
import { Botao, Modal } from './ui'

/** G6: "Copiar diagnóstico" e "Relatar problema" no rodapé da barra lateral (menu "Ajuda"). */
export function AjudaRodape() {
  const toast = useToast()
  const [menu, setMenu] = useState(false)
  const [copiando, setCopiando] = useState(false)
  const [aberto, setAberto] = useState(false)
  const ref = useFora<HTMLDivElement>(menu, () => setMenu(false))
  const item = 'flex w-full items-start gap-2.5 rounded-lg px-2.5 py-2 text-left hover:bg-painel2 disabled:opacity-60'
  async function copiarDiag() {
    setCopiando(true)
    try {
      const d = await apiDia.diagnostico()
      if (await copiar(d.texto)) toast.ok('Diagnóstico copiado. Cole na conversa de ajuda (Ctrl+V).')
      else toast.erro('Não consegui copiar. Use "Relatar problema" e o botão de lá.')
      setMenu(false)
    } catch (e) { toast.erro(e) } finally { setCopiando(false) }
  }
  return (
    <div ref={ref} className="relative shrink-0">
      <button type="button" onClick={() => setMenu(!menu)} aria-expanded={menu} aria-haspopup="menu"
        className="flex h-8 w-full items-center gap-2 rounded-lg px-2 text-[12px] text-texto2 transition-colors hover:bg-painel2 hover:text-texto">
        <LifeBuoy className="h-3.5 w-3.5 shrink-0" /><span className="flex-1 text-left">Ajuda: diagnóstico e problemas</span>
      </button>
      {menu && (
        <div role="menu" className="absolute bottom-9 left-0 z-40 w-[272px] animate-entra rounded-xl border border-linha2 bg-painel p-1.5 shadow-flutua">
          <button type="button" role="menuitem" className={item} disabled={copiando} onClick={copiarDiag}>
            {copiando ? <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-texto2" /> : <ClipboardCopy className="mt-0.5 h-4 w-4 shrink-0 text-texto2" />}
            <span className="text-[13px] leading-5"><span className="block font-medium text-texto">Copiar diagnóstico</span>
              <span className="text-[12px] leading-4 text-texto3">Versão, placa de vídeo, disco e últimos erros, para colar num pedido de ajuda.</span></span>
          </button>
          <button type="button" role="menuitem" className={item} onClick={() => { setMenu(false); setAberto(true) }}>
            <Bug className="mt-0.5 h-4 w-4 shrink-0 text-texto2" />
            <span className="text-[13px] leading-5"><span className="block font-medium text-texto">Relatar problema</span>
              <span className="text-[12px] leading-4 text-texto3">Conte o que aconteceu: o app junta o diagnóstico e guarda um arquivo.</span></span>
          </button>
          <p className="flex items-start gap-1.5 px-2.5 pb-1.5 pt-1 text-[12px] leading-4 text-texto3"><ShieldCheck className="mt-px h-3.5 w-3.5 shrink-0 text-sucesso" aria-hidden />Sem chaves, senhas, e-mails nem nomes. Pode conter nomes de vídeos: mande só para quem cuida do app.</p>
        </div>
      )}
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

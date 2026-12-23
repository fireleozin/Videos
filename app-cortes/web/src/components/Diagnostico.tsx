import { useEffect, useRef, useState } from 'react'
import type { DragEvent } from 'react'
import { Bug, ClipboardCopy, File as IconeArquivo, FileArchive, FileAudio, FileText, FileVideo, FolderOpen, ImagePlus, LifeBuoy, Loader2, Paperclip, ShieldCheck, TriangleAlert, X } from 'lucide-react'
import { apiDia } from '../api/diaADia'
import type { RelatoSalvo } from '../api/diaADia'
import { bytes, copiar, cx, plural } from '../lib/formato'
import { useFora } from '../lib/hooks'
import { useApp } from '../lib/contexto'
import { useToast } from './Toast'
import { Botao, Modal } from './ui'

/** G6: "Copiar diagnóstico" e "Relatar problema" no rodapé da barra lateral (menu "Ajuda"). */
/** "Ajuda" ao lado do sino, em todas as telas (pedido de 16/12). */
export function AjudaTopo() {
  const toast = useToast()
  const { sistema } = useApp()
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
        title="Pedir ajuda: relatar um problema ou copiar o diagnóstico" aria-label="Ajuda: relatar problema e copiar diagnóstico"
        className={cx('flex h-8 items-center gap-1.5 rounded-full border px-3 text-[13px] font-medium transition-colors',
          menu ? 'border-linha2 bg-painel3 text-texto' : 'border-linha bg-painel2 text-texto2 hover:border-linha2 hover:text-texto')}>
        <LifeBuoy className="h-4 w-4 shrink-0" />Ajuda
      </button>
      {menu && (
        <div role="menu" className="absolute right-0 top-10 z-50 w-[272px] animate-entra rounded-xl border border-linha2 bg-painel p-1.5 shadow-flutua">
          <button type="button" role="menuitem" className={item} onClick={() => { setMenu(false); setAberto(true) }}>
            <Bug className="mt-0.5 h-4 w-4 shrink-0 text-texto2" />
            <span className="text-[13px] leading-5"><span className="block font-medium text-texto">Relatar problema</span>
              <span className="text-[12px] leading-4 text-texto3">Conte o que aconteceu e cole um print; o app junta tudo num .zip.</span></span>
          </button>
          <button type="button" role="menuitem" className={item} disabled={copiando} onClick={copiarDiag}>
            {copiando ? <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-texto2" /> : <ClipboardCopy className="mt-0.5 h-4 w-4 shrink-0 text-texto2" />}
            <span className="text-[13px] leading-5"><span className="block font-medium text-texto">Copiar diagnóstico</span>
              <span className="text-[12px] leading-4 text-texto3">Versão, placa de vídeo, disco e últimos erros, para colar num pedido de ajuda.</span></span>
          </button>
          <p className="flex items-start gap-1.5 px-2.5 pb-1.5 pt-1 text-[12px] leading-4 text-texto3"><ShieldCheck className="mt-px h-3.5 w-3.5 shrink-0 text-sucesso" aria-hidden />Sem chaves, senhas, e-mails nem nomes. Pode conter nomes de vídeos: mande só para quem cuida do app.</p>
          {sistema && <p className="num border-t border-linha px-2.5 pb-1 pt-1.5 text-[12px] text-texto3">Versão instalada: {sistema.versao}</p>}
        </div>
      )}
      <ModalRelatar aberto={aberto} fechar={() => setAberto(false)} />
    </div>
  )
}

// ------------------------------------------------------------------ anexos do relato (mesmos limites do servidor)
const MAX_ANEXOS = 6
const MB = 1024 * 1024
const LIMITE_IMAGEM = 10 * MB
const LIMITE_OUTRO = 25 * MB
const LIMITE_TOTAL = 60 * MB
const EXT_IMAGEM = ['png', 'jpg', 'jpeg', 'webp', 'gif', 'bmp']
const EXT_VIDEO = ['mp4', 'mov', 'm4v', 'webm', 'mkv', '3gp']
const EXT_AUDIO = ['m4a', 'mp3', 'wav', 'opus', 'ogg', 'oga', '3ga', 'amr', 'aac', 'flac', 'weba', 'wma']
const EXT_TEXTO = ['txt', 'log', 'json', 'csv', 'srt', 'pdf']
const EXT_OUTROS = [...EXT_VIDEO, ...EXT_AUDIO, ...EXT_TEXTO, 'zip']
const ACEITA = ['image/*', ...[...EXT_IMAGEM, ...EXT_OUTROS].map((x) => `.${x}`)].join(',')
const EXT_DO_MIME: Record<string, string> = { 'image/png': 'png', 'image/jpeg': 'jpg', 'image/webp': 'webp', 'image/gif': 'gif', 'image/bmp': 'bmp' }

interface Anexo { id: number; arquivo: File; nome: string; imagem: boolean; url: string | null }

const extDe = (nome: string) => (/\.([^.\\/]+)$/.exec(nome)?.[1] ?? '').toLowerCase()

function IconeAnexo({ nome }: { nome: string }) {
  const x = extDe(nome)
  const I = EXT_VIDEO.includes(x) ? FileVideo : EXT_AUDIO.includes(x) ? FileAudio : x === 'zip' ? FileArchive : EXT_TEXTO.includes(x) ? FileText : IconeArquivo
  return <I className="h-6 w-6 text-texto2" aria-hidden />
}

function ModalRelatar({ aberto, fechar }: { aberto: boolean; fechar: () => void }) {
  const toast = useToast()
  const [texto, setTexto] = useState('')
  const [diag, setDiag] = useState<string | null>(null)
  const [salvando, setSalvando] = useState(false)
  const [salvo, setSalvo] = useState<RelatoSalvo | null>(null)
  const [anexos, setAnexos] = useState<Anexo[]>([])
  const [avisoAnexo, setAvisoAnexo] = useState<string[]>([])
  const [arrastando, setArrastando] = useState(false)
  const contaArraste = useRef(0)
  const seq = useRef(0)
  const inputArq = useRef<HTMLInputElement>(null)
  const anexosRef = useRef<Anexo[]>([])
  anexosRef.current = anexos
  const cardSalvo = useRef<HTMLDivElement>(null)
  useEffect(() => { if (salvo) cardSalvo.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }) }, [salvo])
  // o que foi salvo (texto + anexos): se mudar depois, o botão vira "Salvar de novo"
  const assinatura = `${texto}\u0000${anexos.map((a) => a.id).join(',')}`
  const [assinaturaSalva, setAssinaturaSalva] = useState<string | null>(null)
  const mudouDepois = !!salvo && assinaturaSalva !== assinatura

  // as miniaturas usam endereços temporários do navegador: libera ao sair da tela
  useEffect(() => () => anexosRef.current.forEach((a) => a.url && URL.revokeObjectURL(a.url)), [])

  function adicionar(lista: File[], colado = false) {
    if (!lista.length) return
    const atuais = anexosRef.current
    const novos: Anexo[] = []
    const avisos: string[] = []
    let total = atuais.reduce((t, a) => t + a.arquivo.size, 0)
    const usados = new Set(atuais.map((a) => a.nome.toLowerCase()))
    for (const f of lista) {
      if (atuais.length + novos.length >= MAX_ANEXOS) { avisos.push(`No máximo ${MAX_ANEXOS} anexos por relato. Tire um para colocar outro.`); break }
      let nome = f.name || ''
      const imgMime = EXT_DO_MIME[f.type]
      // print colado (Win+Shift+S, PrtSc) chega como "image.png": vira print_1.png, print_2.png...
      if (colado && imgMime && (!nome || /^image\.\w+$/i.test(nome))) {
        let k = 1
        while (usados.has(`print_${k}.${imgMime}`)) k++
        nome = `print_${k}.${imgMime}`
      } else if (!extDe(nome) && imgMime) nome = `${nome || 'imagem'}.${imgMime}`
      const ext = extDe(nome)
      const imagem = EXT_IMAGEM.includes(ext)
      if (!imagem && !EXT_OUTROS.includes(ext)) {
        avisos.push(`“${nome || 'arquivo'}” não pode ir junto. Mande print (PNG, JPG), vídeo ou áudio curto, TXT, LOG, PDF ou ZIP.`)
        continue
      }
      if (f.size === 0) { avisos.push(`“${nome}” está vazio.`); continue }
      const lim = imagem ? LIMITE_IMAGEM : LIMITE_OUTRO
      if (f.size > lim) {
        avisos.push(`“${nome}” tem ${bytes(f.size)}: ${imagem ? 'imagem vai até 10 MB' : 'vídeo, áudio ou arquivo vai até 25 MB'}.${imagem ? '' : ' Corte um trecho curto do problema.'}`)
        continue
      }
      if (total + f.size > LIMITE_TOTAL) { avisos.push(`“${nome}” não coube: os anexos juntos vão até 60 MB.`); continue }
      let final = nome, n = 2
      while (usados.has(final.toLowerCase())) { final = nome.replace(/(\.[^.]+)?$/, (m) => `_${n}${m}`); n++ }
      usados.add(final.toLowerCase())
      total += f.size
      novos.push({ id: ++seq.current, arquivo: f, nome: final, imagem, url: imagem ? URL.createObjectURL(f) : null })
    }
    if (novos.length) setAnexos([...atuais, ...novos])
    // uma linha por arquivo recusado; o print colado aparece na miniatura (sem aviso a mais)
    setAvisoAnexo(avisos)
  }
  const adicionarRef = useRef(adicionar)
  adicionarRef.current = adicionar

  function remover(id: number) {
    const a = anexos.find((x) => x.id === id)
    if (a?.url) URL.revokeObjectURL(a.url)
    setAnexos(anexos.filter((x) => x.id !== id))
    setAvisoAnexo([])
  }
  function limparAnexos() {
    anexosRef.current.forEach((a) => a.url && URL.revokeObjectURL(a.url))
    setAnexos([])
    setAvisoAnexo([])
  }

  // Ctrl+V em qualquer lugar da janela (inclusive no campo de texto): imagem vira anexo; texto segue para o campo
  useEffect(() => {
    if (!aberto) return
    const colar = (e: ClipboardEvent) => {
      const dt = e.clipboardData
      if (!dt) return
      let arquivos = Array.from(dt.files ?? [])
      if (!arquivos.length) arquivos = Array.from(dt.items ?? []).filter((i) => i.kind === 'file').map((i) => i.getAsFile()).filter((f): f is File => !!f)
      if (!arquivos.length) return
      const alvo = e.target as HTMLElement | null
      const emCampo = !!alvo && (alvo.tagName === 'TEXTAREA' || alvo.tagName === 'INPUT' || alvo.isContentEditable)
      // trecho copiado do Word/navegador traz texto E imagem: no campo de texto, fica só o texto
      if (emCampo && Array.from(dt.types ?? []).includes('text/plain') && (dt.getData('text/plain') || '').trim()) return
      e.preventDefault()
      adicionarRef.current(arquivos, true)
    }
    document.addEventListener('paste', colar)
    return () => document.removeEventListener('paste', colar)
  }, [aberto])

  async function verDiag() {
    if (diag) return
    try { setDiag((await apiDia.diagnostico()).texto) } catch (e) { toast.erro(e) }
  }
  async function salvarECopiar() {
    setSalvando(true)
    try {
      const r = await apiDia.relatar(texto, anexos.map((a) => ({ arquivo: a.arquivo, nome: a.nome })))
      setSalvo(r)
      setAssinaturaSalva(assinatura)
      setAvisoAnexo([])
      const ok = await copiar(r.texto)
      // copiar pode usar um campo escondido (tira o foco): o foco vai para o botão novo, "Abrir a pasta do relato"
      setTimeout(() => document.getElementById('relato-abrir')?.focus({ preventScroll: true }), 0)
      const n = r.anexos.length
      toast.ok(ok ? `Relato salvo${n ? ` com ${plural(n, 'anexo', 'anexos')}` : ''} e texto copiado. Envie o .zip da pasta do relato.`
        : 'Relato salvo na pasta do app.')
    } catch (e) { toast.erro(e) } finally { setSalvando(false) }
  }
  const sair = () => {
    const limpar = !!salvo
    fechar()
    setTimeout(() => { setSalvo(null); setDiag(null); if (limpar) { limparAnexos(); setTexto('') } setAvisoAnexo([]); setAssinaturaSalva(null) }, 200)
  }

  const temArquivos = (e: DragEvent) => Array.from(e.dataTransfer?.types ?? []).includes('Files')
  const arraste = {
    onDragEnter: (e: DragEvent) => { if (!temArquivos(e)) return; e.preventDefault(); contaArraste.current++; setArrastando(true) },
    onDragOver: (e: DragEvent) => { if (!temArquivos(e)) return; e.preventDefault(); e.dataTransfer.dropEffect = 'copy' },
    onDragLeave: () => { contaArraste.current = Math.max(0, contaArraste.current - 1); if (!contaArraste.current) setArrastando(false) },
    onDrop: (e: DragEvent) => {
      if (!temArquivos(e)) return
      e.preventDefault(); contaArraste.current = 0; setArrastando(false)
      adicionar(Array.from(e.dataTransfer.files))
    },
  }
  const total = anexos.reduce((t, a) => t + a.arquivo.size, 0)
  const cheio = anexos.length >= MAX_ANEXOS
  const abrirPasta = async () => { if (!salvo) return; try { await apiDia.abrirRelato(salvo.id) } catch (e) { toast.erro(e) } }
  const rodape = salvo && !mudouDepois ? (
    <>
      <Botao variante="fantasma" onClick={sair}>Fechar</Botao>
      <Botao key="abrir" id="relato-abrir" variante="primario" icone={FolderOpen} onClick={abrirPasta}>Abrir a pasta do relato</Botao>
    </>
  ) : (
    <>
      <Botao variante="fantasma" onClick={sair}>{salvo ? 'Fechar' : 'Cancelar'}</Botao>
      <Botao key="salvar" variante="primario" icone={ClipboardCopy} carregando={salvando} onClick={salvarECopiar}>{salvo ? 'Salvar de novo' : 'Salvar e copiar o relato'}</Botao>
    </>
  )

  return (
    <Modal aberto={aberto} fechar={sair} titulo="Relatar problema" largura="max-w-lg" rodape={rodape}>
      <div {...arraste}>
        <label className="rotulo" htmlFor="relato">O que aconteceu?</label>
        <textarea id="relato" className="campo min-h-[110px] py-2 leading-5" maxLength={4000} value={texto} onChange={(e) => setTexto(e.target.value)}
          placeholder="Ex.: cliquei em Gerar no lote de sexta e parou em 40% com a mensagem “AMF recusou o vídeo”." />
        <p className="mt-1.5 text-[12px] leading-4 text-texto3">Diga o que você fez, o que esperava e o que apareceu na tela. Anexe ou cole um print abaixo.</p>

        <div className="mt-4">
          <div className="mb-1.5 flex items-baseline justify-between gap-3">
            <span className="text-[13px] font-medium text-texto2">Prints e arquivos <span className="font-normal text-texto3">(opcional)</span></span>
            <span role="status" className="text-[12px] tabular-nums text-texto3">{anexos.length > 0 && `${anexos.length} de ${MAX_ANEXOS} · ${bytes(total)}`}</span>
          </div>
          <div data-zona-anexos className={cx('rounded-xl border border-dashed px-3.5 py-3 transition-colors',
            arrastando ? (cheio ? 'border-atencao/60 bg-atencao/[0.06]' : 'border-primario-contorno bg-primario-fundo') : 'border-contorno-fino bg-painel2')}>
            {arrastando ? (
              cheio
                ? <p className="flex items-center justify-center gap-2 py-3 text-[13px] font-medium text-atencao"><TriangleAlert className="h-4 w-4" />Limite de {MAX_ANEXOS} anexos: tire um para colocar outro</p>
                : <p className="flex items-center justify-center gap-2 py-3 text-[13px] font-medium text-primario-claro"><ImagePlus className="h-4 w-4" />Solte aqui para anexar</p>
            ) : (
              <>
                <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
                  <Botao variante="secundario" tam="sm" icone={Paperclip} disabled={cheio} onClick={() => inputArq.current?.click()}>Anexar print ou arquivo</Botao>
                  <span className="text-[12px] leading-4 text-texto3">{cheio ? `Limite de ${MAX_ANEXOS} anexos.` : 'ou arraste para cá'}</span>
                </div>
                <p className="mt-2 text-[12px] leading-4 text-texto2">
                  Dica: tire o print com <kbd className="rounded border border-linha2 bg-painel px-1 font-sans text-[11px] font-medium text-texto">Win+Shift+S</kbd> e cole aqui com <kbd className="rounded border border-linha2 bg-painel px-1 font-sans text-[11px] font-medium text-texto">Ctrl+V</kbd>.
                </p>
              </>
            )}
            <input ref={inputArq} type="file" multiple accept={ACEITA} className="hidden" aria-label="Anexar print ou arquivo"
              onChange={(e) => { adicionar(Array.from(e.target.files ?? [])); e.target.value = '' }} />
          </div>

          {avisoAnexo.length > 0 && (
            <ul role="alert" className="mt-2 space-y-1">
              {avisoAnexo.map((a, i) => (
                <li key={i} className="flex items-start gap-1.5 text-[12px] leading-4 text-erro">
                  <TriangleAlert className="mt-px h-3.5 w-3.5 shrink-0" aria-hidden />{a}
                </li>
              ))}
            </ul>
          )}

          {anexos.length > 0 && (
            <ul className="mt-2.5 grid grid-cols-3 gap-2 sm:grid-cols-4" aria-label="Anexos">
              {anexos.map((a) => (
                <li key={a.id} className="group relative overflow-hidden rounded-lg border border-linha bg-painel2" title={a.nome}>
                  {a.imagem && a.url ? (
                    <img src={a.url} alt={a.nome} className="h-[68px] w-full bg-black/30 object-cover" />
                  ) : (
                    <div className="flex h-[68px] items-center justify-center"><IconeAnexo nome={a.nome} /></div>
                  )}
                  <div className="border-t border-linha px-2 py-1">
                    <p className="truncate text-[11px] font-medium leading-4 text-texto">{a.nome}</p>
                    <p className="text-[11px] leading-4 tabular-nums text-texto3">{bytes(a.arquivo.size)}</p>
                  </div>
                  <button type="button" onClick={() => remover(a.id)} aria-label={`Remover ${a.nome}`} title="Remover"
                    className="absolute right-1 top-1 grid h-6 w-6 place-items-center rounded-md bg-black/65 text-white/90 transition-colors hover:bg-erro hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-primario">
                    <X className="h-3.5 w-3.5" />
                  </button>
                </li>
              ))}
            </ul>
          )}
          <p className="mt-2 flex items-start gap-1.5 text-[12px] leading-4 text-texto3">
            <TriangleAlert className="mt-px h-3.5 w-3.5 shrink-0 text-atencao" aria-hidden />
            Os anexos vão como estão: confira se o print não mostra senha ou dado pessoal.
          </p>
        </div>

        <details className="mt-4 rounded-xl border border-linha bg-painel2" onToggle={(e) => (e.target as HTMLDetailsElement).open && verDiag()}>
          <summary className="cursor-pointer select-none px-3.5 py-2.5 text-[13px] font-medium text-texto">Ver o diagnóstico que vai junto</summary>
          <pre className="max-h-[220px] overflow-auto whitespace-pre-wrap border-t border-linha px-3.5 py-2.5 font-mono text-[12px] leading-[18px] text-texto2">{diag ?? 'Carregando…'}</pre>
        </details>
        <p className="mt-2.5 flex items-start gap-1.5 text-[12px] leading-4 text-texto2">
          <ShieldCheck className="mt-px h-3.5 w-3.5 shrink-0 text-sucesso" aria-hidden />
          No texto, o app tira antes chaves de API, senhas, e-mails, telefones, nomes e o nome do usuário do Windows.
        </p>

        {salvo && (
          <div ref={cardSalvo} role="status" className="mt-4 rounded-xl border border-sucesso/25 bg-sucesso/[0.07] px-3.5 py-2.5 text-[13px] leading-5 text-texto2">
            <p><span className="font-medium text-texto">Salvo {salvo.anexos.length ? `com ${plural(salvo.anexos.length, 'anexo', 'anexos')}` : 'sem anexos'}</span> e o texto foi copiado.</p>
            <p className="mt-0.5">Na pasta do relato está o <span className="whitespace-nowrap font-mono text-[12px] text-texto" title={salvo.pasta}>{salvo.zip}</span> com
              tudo junto, pronto para mandar por WhatsApp ou e-mail.</p>
            {mudouDepois && <p className="mt-1.5 text-texto">Você mudou o relato depois de salvar: clique em <span className="font-medium">Salvar de novo</span> para o .zip levar a mudança.</p>}
          </div>
        )}
      </div>
    </Modal>
  )
}

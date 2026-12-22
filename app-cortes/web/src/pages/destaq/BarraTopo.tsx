// A barra de 44 px do editor: voltar, nome, salvo, desfazer, proteções, ver o momento, gerar.
import { useEffect, useRef, useState } from 'react'
import { AlertTriangle, Check, ChevronLeft, CloudOff, Eye, Loader2, Redo2, Undo2 } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { ChipAtividade } from '../../components/Layout'
import { Notificacoes } from '../../components/Notificacoes'
import { Botao, BotaoIcone } from '../../components/ui'
import { cx } from '../../lib/formato'
import { useEditor } from './editor'
import type { Editor } from './editor'
import { BotaoGerar } from './Gerar'
import { SeloProtecoes } from './EstadosEditor'

const semRoubarFoco = (e: React.MouseEvent) => e.preventDefault()

export function BarraTopo() {
  const { controle, podeDesfazer, podeRefazer, largura, verMomento, momento, edl } = useEditor()
  const nav = useNavigate()
  const celular = largura === 'celular'
  const quad = cx('border border-linha/70', celular && '!h-11 !w-11'), recado = useRecadoDaVolta(controle, celular)
  return (
    <div className={cx('flex h-full items-center px-2 min-[1000px]:px-3', celular ? 'gap-1.5' : 'gap-2')}>
      {celular ? <BotaoIcone icone={ChevronLeft} rotulo="Projetos" className="!h-11 !w-9" onClick={() => nav('/destaq-cut')} />
        : <><Botao variante="fantasma" tam="sm" icone={ChevronLeft} onClick={() => nav('/destaq-cut')}>Projetos</Botao><NomeProjeto /></>}
      <div className="flex shrink-0 gap-1">
        <BotaoIcone icone={Undo2} rotulo="Desfazer (Ctrl+Z)" className={quad} disabled={!podeDesfazer} onMouseDown={semRoubarFoco} onClick={() => controle.desfazer()} />
        <BotaoIcone icone={Redo2} rotulo="Refazer (Ctrl+Y)" className={quad} disabled={!podeRefazer} onMouseDown={semRoubarFoco} onClick={() => controle.refazer()} />
      </div>
      {/* depois dos botões: o texto muda de largura a cada mudança e não pode empurrar o Desfazer */}
      {celular ? <>
        <div className={cx('flex min-w-0 flex-1 items-center gap-1', recado && 'hidden')}><NomeProjeto /><Salvo /></div>
        <p role="status" data-aviso-de="desfazer" className={cx('line-clamp-3 min-w-0 flex-1 px-1 text-[12px] leading-[14px] text-texto [overflow-wrap:anywhere]', !recado && 'sr-only')}>{recado}</p>
      </> : <><Salvo /><span className="flex-1" /></>}
      {largura === 'pc' && <SeloProtecoes />}
      {!celular && <><ChipAtividade curto /><Notificacoes /></>}
      {!celular && <Botao tam="sm" icone={Eye} disabled={momento || edl.total_final <= 0} onMouseDown={semRoubarFoco} onClick={verMomento} title="Mostra 10 segundos com tudo pronto, igual ao vídeo final">Ver este momento</Botao>}
      <BotaoGerar />
    </div>
  )
}

/** Celular: "Desfeito: …" aparece aqui, ao lado do botão, no lugar do nome do projeto. */
function useRecadoDaVolta(controle: Editor['controle'], celular: boolean): string {
  const [texto, setTexto] = useState('')
  useEffect(() => {
    if (!celular) return
    let r: ReturnType<typeof setTimeout>
    const soltar = controle.aoAvisar((t, tipo, chave) => { if (chave !== 'desfazer' || tipo === 'erro') return; clearTimeout(r); setTexto(t); r = setTimeout(() => setTexto(''), 3200) })
    return () => { soltar(); clearTimeout(r); setTexto('') }
  }, [controle, celular])
  return texto
}

/** Clique no nome para trocar. Enter ou sair do campo guarda; Esc desiste. */
function NomeProjeto() {
  const { projeto, mandar } = useEditor()
  const [texto, setTexto] = useState<string | null>(null)
  useEffect(() => setTexto(null), [projeto.nome])
  const guardar = () => {
    const n = (texto ?? '').trim()
    if (texto !== null && n && n !== projeto.nome) mandar([{ op: 'projeto.renomear', nome: n }])
    setTexto(null)
  }
  // recarregar ou fechar com o campo aberto: na captura, antes de a fila ir para o navegador
  const agora = useRef(guardar)
  agora.current = guardar
  useEffect(() => { const f = () => agora.current(); window.addEventListener('pagehide', f, true); return () => window.removeEventListener('pagehide', f, true) }, [])
  if (texto === null) {
    return <button type="button" onClick={() => setTexto(projeto.nome)} title={`${projeto.nome} (clique para trocar o nome)`} className="h-8 min-w-0 max-[999px]:h-11 max-[999px]:px-1 max-w-[260px] shrink truncate rounded-lg px-2 text-left text-[14px] font-semibold text-texto hover:bg-painel2">{projeto.nome}</button>
  }
  return <input autoFocus value={texto} maxLength={80} aria-label="Nome do projeto" onFocus={(e) => e.target.select()} onChange={(e) => setTexto(e.target.value)} onBlur={guardar}
    onKeyDown={(e) => { if (e.key === 'Enter') guardar(); if (e.key === 'Escape') { e.stopPropagation(); setTexto(null) } }} className="campo h-8 w-[240px] py-0 max-[999px]:w-full" />
}

function Salvo() {
  const { salvar, ocupado, pendentes, semGuarda, largura } = useEditor()
  const classe = 'flex shrink-0 items-center gap-1.5 text-[12px]', curto = largura === 'celular' ? 'sr-only' : undefined
  if (semGuarda && pendentes > 0 && salvar !== 'salvo' && salvar !== 'salvando') return <span className={`${classe} text-erro`} title="Não feche esta tela: suas mudanças ainda não foram guardadas"><AlertTriangle className="h-3.5 w-3.5" /><span className={curto}>Não salvou</span></span>
  if (salvar === 'esperando_app') return <span className={`${classe} text-atencao`} title={ocupado ?? 'Sem conexão com o app. Entram quando ele abrir'}><CloudOff className="h-3.5 w-3.5" /><span className={curto}>{!pendentes ? (ocupado ? 'App ocupado' : 'Sem conexão') : pendentes === 1 ? '1 guardada' : `${pendentes} guardadas`}</span></span>
  if (salvar === 'erro') return <span className={`${classe} text-erro`} title="Uma mudança não entrou no app. Ela está guardada aqui"><AlertTriangle className="h-3.5 w-3.5" /><span className={curto}>Não salvou</span></span>
  if (salvar === 'salvando') return <span className={`${classe} text-texto3`}><Loader2 className="h-3.5 w-3.5 animate-spin" /><span className="max-[1279px]:sr-only">Salvando</span></span>
  return <span className={`${classe} text-texto3`}><Check className="h-3.5 w-3.5 text-sucesso" /><span className="max-[1279px]:sr-only">Salvo</span></span>
}

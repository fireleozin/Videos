// A barra de 44 px do editor: voltar, nome, salvo, desfazer, proteções, ver o momento, gerar.
import { useEffect, useState } from 'react'
import { Check, ChevronLeft, CloudOff, Eye, Loader2, Redo2, Undo2 } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { ChipAtividade } from '../../components/Layout'
import { Notificacoes } from '../../components/Notificacoes'
import { Botao, BotaoIcone } from '../../components/ui'
import { useEditor } from './editor'
import { BotaoGerar } from './Gerar'
import { SeloProtecoes } from './EstadosEditor'

const semRoubarFoco = (e: React.MouseEvent) => e.preventDefault()

export function BarraTopo() {
  const { controle, podeDesfazer, podeRefazer, largura, verMomento, momento, edl } = useEditor()
  const nav = useNavigate()
  const celular = largura === 'celular'
  const alto = celular ? 'h-11 w-11 border border-linha/70' : 'border border-linha/70'
  return (
    <div className="flex h-full items-center gap-2 px-2 min-[1000px]:px-3">
      <Botao variante="fantasma" tam="sm" icone={ChevronLeft} className={celular ? 'h-11' : undefined} onClick={() => nav('/destaq-cut')}>Projetos</Botao>
      {!celular && <><NomeProjeto /><Salvo /></>}
      <div className="flex gap-1">
        <BotaoIcone icone={Undo2} rotulo="Desfazer (Ctrl+Z)" className={alto} disabled={!podeDesfazer} onMouseDown={semRoubarFoco} onClick={() => controle.desfazer()} />
        <BotaoIcone icone={Redo2} rotulo="Refazer (Ctrl+Y)" className={alto} disabled={!podeRefazer} onMouseDown={semRoubarFoco} onClick={() => controle.refazer()} />
      </div>
      <span className="flex-1" />
      {largura === 'pc' && <SeloProtecoes />}
      {!celular && <><ChipAtividade /><Notificacoes /></>}
      {!celular && <Botao tam="sm" icone={Eye} disabled={momento || edl.total_final <= 0} onMouseDown={semRoubarFoco} onClick={verMomento} title="Mostra 10 segundos com tudo pronto, igual ao vídeo final">Ver este momento</Botao>}
      <BotaoGerar />
    </div>
  )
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
  if (texto === null) {
    return <button type="button" onClick={() => setTexto(projeto.nome)} title={`${projeto.nome} (clique para trocar o nome)`} className="h-8 min-w-0 max-w-[260px] shrink truncate rounded-lg px-2 text-left text-[14px] font-semibold text-texto hover:bg-painel2">{projeto.nome}</button>
  }
  return <input autoFocus value={texto} maxLength={80} aria-label="Nome do projeto" onFocus={(e) => e.target.select()} onChange={(e) => setTexto(e.target.value)} onBlur={guardar}
    onKeyDown={(e) => { if (e.key === 'Enter') guardar(); if (e.key === 'Escape') { e.stopPropagation(); setTexto(null) } }} className="campo h-8 w-[240px] py-0" />
}

function Salvo() {
  const { salvar, pendentes } = useEditor()
  const classe = 'flex shrink-0 items-center gap-1.5 text-[12px]'
  if (salvar === 'esperando_app') return <span className={`${classe} text-atencao`} title="Entram quando o app abrir"><CloudOff className="h-3.5 w-3.5" />{pendentes === 1 ? '1 guardada' : `${pendentes} guardadas`}</span>
  if (salvar === 'salvando') return <span className={`${classe} text-texto3`}><Loader2 className="h-3.5 w-3.5 animate-spin" /><span className="max-[1279px]:sr-only">Salvando</span></span>
  return <span className={`${classe} text-texto3`}><Check className="h-3.5 w-3.5 text-sucesso" /><span className="max-[1279px]:sr-only">Salvo</span></span>
}

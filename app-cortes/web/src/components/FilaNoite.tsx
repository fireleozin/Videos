// 1.6.1 (L4): fila da noite. Selo na lista de lotes, aviso na página do lote e cartão na tela Hoje.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, Check, Moon, Play, X } from 'lucide-react'
import { apiFila, rotuloEtapaFila, type NaFila } from '../api/fila'
import { useToast } from './Toast'
import { Aviso, Botao, Cartao, Selo } from './ui'
import { useApp } from '../lib/contexto'
import { useDados } from '../lib/hooks'

export function SeloNoite({ noite }: { noite?: NaFila | null }) {
  if (!noite) return null
  return <Selo cor="violeta" icone={Moon} titulo={`Fila da noite: vai ${rotuloEtapaFila(noite.etapa)} ${noite.comeca}`}>Na fila da noite · {noite.hora}</Selo>
}

function useAcoesFila(aoMudar: () => void) {
  const toast = useToast()
  const { atualizarAtividade } = useApp()
  const [ocupado, setOcupado] = useState<string | null>(null)
  async function agora(lote: string) {
    setOcupado(`agora:${lote}`)
    try {
      await apiFila.agora(lote)
      toast.ok('Começou agora. Dá para acompanhar no topo da tela.')
      aoMudar()
      atualizarAtividade()
    } catch (e) {
      toast.erro(e)
    } finally {
      setOcupado(null)
    }
  }
  async function tirar(lote: string) {
    setOcupado(`tirar:${lote}`)
    try {
      await apiFila.tirar(lote)
      toast.ok('Saiu da fila da noite.')
      aoMudar()
    } catch (e) {
      toast.erro(e)
    } finally {
      setOcupado(null)
    }
  }
  return { agora, tirar, ocupado }
}

/** Página do lote: "Na fila da noite: vai gerar os vídeos hoje à 01:00" + Começar agora / Tirar da fila. */
export function AvisoNoite({ lote, noite, aoMudar, className }: { lote: string; noite?: NaFila | null; aoMudar: () => void; className?: string }) {
  const { agora, tirar, ocupado } = useAcoesFila(aoMudar)
  if (!noite) return null
  return (
    <Aviso icone={Moon} className={className} titulo={`Na fila da noite: vai ${rotuloEtapaFila(noite.etapa)} ${noite.comeca}`}
      acao={<span className="flex flex-wrap gap-2">
        <Botao tam="sm" variante="primario" icone={Play} carregando={ocupado === `agora:${lote}`} onClick={() => agora(lote)}>Começar agora</Botao>
        <Botao tam="sm" icone={X} carregando={ocupado === `tirar:${lote}`} onClick={() => tirar(lote)}>Tirar da fila</Botao>
      </span>}>
      Deixe o app aberto (pode fechar a janela: ele fica perto do relógio). Um lote por vez; se o PC estiver desligado nessa hora, fica para a noite seguinte.
    </Aviso>
  )
}

/** Tela Hoje: o que vai rodar à noite (some quando a fila está vazia). */
export function CartaoFilaNoite() {
  const fila = useDados(apiFila.ver, [], 30000)
  const { agora, tirar, ocupado } = useAcoesFila(fila.recarregar)
  const d = fila.dados
  const toast = useToast()
  const avisos = d?.avisos ?? []
  if (!d || (d.itens.length === 0 && avisos.length === 0)) return null
  async function entendi(lote: string) {
    try {
      await apiFila.fecharAviso(lote)
      fila.recarregar()
    } catch (e) {
      toast.erro(e)
    }
  }
  return (
    <Cartao className="overflow-hidden">
      <div className="flex items-center gap-2 border-b border-linha px-5 py-3.5">
        <Moon className="h-4 w-4 text-texto2" />
        <h2 className="text-[16px] font-semibold">Fila da noite</h2>
        {d.itens.length > 0 && <span className="ml-auto text-[13px] text-texto2">Começa {d.comeca}</span>}
      </div>
      {avisos.map((a) => (
        <Aviso key={a.lote} tipo="alerta" icone={AlertTriangle} className="m-4 mb-0" titulo={a.nome}
          acao={<span className="flex flex-wrap gap-2">
            <Link to={`/lotes/${encodeURIComponent(a.lote)}`} className="inline-flex h-8 items-center rounded-lg px-2 text-[13px] font-medium hover:underline">Abrir o lote</Link>
            <Botao tam="sm" icone={Check} onClick={() => entendi(a.lote)}>Entendi</Botao>
          </span>}>
          {a.texto}
        </Aviso>
      ))}
      <ul className="divide-y divide-linha">
        {d.itens.map((it) => (
          <li key={it.lote} className="flex flex-wrap items-center gap-3 px-5 py-3">
            <span className="num w-5 text-[13px] text-texto3">{it.posicao}º</span>
            <span className="min-w-0 flex-1">
              <Link to={`/lotes/${encodeURIComponent(it.lote)}`} className="block truncate text-[14px] font-medium hover:underline">{it.nome}</Link>
              <span className="block text-[12px] text-texto3">Vai {rotuloEtapaFila(it.etapa)}</span>
            </span>
            <Botao tam="sm" icone={Play} carregando={ocupado === `agora:${it.lote}`} onClick={() => agora(it.lote)}>Começar agora</Botao>
            <Botao tam="sm" variante="fantasma" icone={X} carregando={ocupado === `tirar:${it.lote}`} onClick={() => tirar(it.lote)}>Tirar</Botao>
          </li>
        ))}
      </ul>
      {d.itens.length > 0 && <p className="border-t border-linha px-5 py-2.5 text-[12px] text-texto3">Deixe o app aberto. Um lote por vez, das {d.hora} até 6 h depois.</p>}
    </Cartao>
  )
}

import { Link, useNavigate } from 'react-router-dom'
import { Clapperboard, Layers, Plus, Scissors, Trash2, Tv } from 'lucide-react'
import { api } from '../api/client'
import type { LoteResumo } from '../api/types'
import { useTrilha } from '../components/Layout'
import { Miniatura } from '../components/Midia'
import { useToast } from '../components/Toast'
import { Barra, Botao, BotaoIcone, ErroCarregar, Esqueleto, Pagina, Selo, Vazio, useConfirmar } from '../components/ui'
import { useApp, useCanais } from '../lib/contexto'
import { andamento, cx, diaDePostar, diaISO, faltam, nomeLote, linhaMensagem, relativo, rotuloDia } from '../lib/formato'
import { useDados } from '../lib/hooks'
import { SeloEtapa } from './lote/LotePagina'
import { SeloNoite } from '../components/FilaNoite'

function contagem(l: LoteResumo, meta: number) {
  if (l.modo === 'edicao') return l.n_prontos ? 'Vídeo pronto' : l.n_sugestoes ? 'Roteiro pronto' : ''
  const partes = []
  // mesma conta da revisão: "4 de 5 para postar · 2 reservas"
  const reservas = l.n_reservas ?? Math.max(0, l.n_sugestoes - Math.max(meta, l.n_aprovados))
  if (l.n_sugestoes && !l.n_prontos) partes.push(`${l.n_aprovados} de ${meta} para postar${reservas ? ` · ${reservas === 1 ? '1 reserva' : `${reservas} reservas`}` : ''}`)
  if (l.n_prontos) partes.push(`${l.n_prontos} prontos`)
  return partes.join(' · ')
}

export default function Lotes() {
  useTrilha([{ rotulo: 'Acervo' }, { rotulo: 'Meus lotes' }])
  const nav = useNavigate()
  const toast = useToast()
  const confirmar = useConfirmar()
  const { atualizarAtividade, config } = useApp()
  const canais = useCanais()
  const nomeCanal = canais.nomeDe
  const { dados, carregando, erro, setDados, recarregar } = useDados(api.lotes, [], (d) => (d?.some((l) => andamento(l.etapa)) ? 3000 : 15000))

  async function apagar(l: LoteResumo) {
    if (!(await confirmar({ titulo: `Apagar “${nomeLote(l)}”?`, texto: 'As sugestões, prévias e vídeos prontos deste lote saem do app. Os vídeos originais no seu PC não são apagados.', confirmar: 'Apagar lote', perigo: true }))) return
    try {
      await api.apagarLote(l.id)
      setDados((d) => d?.filter((x) => x.id !== l.id))
      atualizarAtividade()
      toast.ok('Lote apagado.')
    } catch (e) {
      toast.erro(e)
    }
  }

  // na fila da noite não está "esperando você": vai sozinho (selo "Na fila da noite")
  const esperando = dados?.filter((l) => l.etapa === 'revisao' && !l.noite) ?? []
  const outros = dados?.filter((l) => l.etapa !== 'revisao' || !!l.noite) ?? []

  const grade = (lista: LoteResumo[]) => (
    <div className="grid grid-cols-2 gap-4 2xl:grid-cols-3">
      {lista.map((l) => (
        <div key={l.id} className={cx('group relative flex overflow-hidden rounded-card border bg-painel transition-colors hover:border-linha2',
          l.etapa === 'revisao' && !l.noite ? 'border-primario-borda/40' : 'border-linha', l.etapa === 'erro' && 'border-l-2 border-l-erro')}>
          <Link to={`/lotes/${encodeURIComponent(l.id)}`} className="flex min-w-0 flex-1">
            <div className="relative w-[112px] shrink-0 overflow-hidden bg-painel2">
              <Miniatura src={l.miniatura_url} className="absolute inset-0 h-full w-full" />
              <span className="absolute left-2 top-2 flex h-6 w-6 items-center justify-center rounded-md bg-black/60 text-white">
                {l.modo === 'edicao' ? <Clapperboard className="h-3.5 w-3.5" /> : <Scissors className="h-3.5 w-3.5" />}
              </span>
            </div>
            <div className="min-w-0 flex-1 p-4 pr-12">
              <div className="truncate font-titulo text-[16px] font-bold tracking-[-0.02em]">{nomeLote(l)}</div>
              <div className="mt-0.5 text-[12px] text-texto3">{l.modo === 'edicao' ? 'Edição completa' : 'Cortes'} · {relativo(l.criado)}{l.modo === 'cortes' ? ` · ${diaDePostar(l) < diaISO() ? 'era para' : 'postar'} ${rotuloDia(diaDePostar(l))}` : ''}</div>
              <div className="mt-3 flex flex-wrap items-center gap-2">{l.noite ? <SeloNoite noite={l.noite} /> : <SeloEtapa etapa={l.etapa} modo={l.modo} />}{l.canal && (canais.dados?.canais.length ?? 0) > 1 && <Selo icone={Tv}>{nomeCanal(l.canal)}</Selo>}</div>
              {andamento(l.etapa) ? (
                <div className="mt-3">
                  <Barra valor={l.progresso} className="h-1" />
                  <div className="mt-1.5 truncate text-[12px] text-texto3">{linhaMensagem(l.mensagem, l.modo)}{faltam(l.eta_s) ? ` · ${faltam(l.eta_s)}` : ""}</div>
                </div>
              ) : (
                <div className="mt-3 truncate text-[13px] text-texto2">{l.etapa === 'erro' ? `Parou em: ${linhaMensagem(l.mensagem, l.modo)}` : l.etapa === 'agendado' ? (l.noite ? `Vai analisar ${l.noite.comeca}` : l.mensagem) : l.etapa === 'parado' ? 'Ainda não foi analisado' : contagem(l, config?.cortes_por_lote ?? 5) || '—'}</div>
              )}
            </div>
          </Link>
          {!andamento(l.etapa) && (
            <BotaoIcone icone={Trash2} rotulo={`Apagar ${nomeLote(l)}`} onClick={() => apagar(l)}
              className="absolute right-2.5 top-2.5 opacity-0 hover:text-erro focus:opacity-100 group-hover:opacity-100" />
          )}
        </div>
      ))}
    </div>
  )

  return (
    <Pagina titulo="Meus lotes" descricao="Cada lote junta os vídeos de um dia (ou de uma gravação) e guarda as sugestões, as prévias e os vídeos prontos."
      acoes={<Botao variante="primario" icone={Plus} onClick={() => nav('/estudio')}>Novo lote</Botao>}>
      {carregando && !dados && <div className="grid grid-cols-2 gap-4 2xl:grid-cols-3">{[0, 1, 2, 3].map((i) => <Esqueleto key={i} className="h-[136px]" />)}</div>}
      {erro && !dados && !carregando && <ErroCarregar titulo="Não consegui carregar os lotes" erro={erro} tentar={recarregar} />}
      {dados && dados.length === 0 && (
        <Vazio icone={Layers} titulo="Nenhum lote ainda" texto="Comece pelo Estúdio: escolha os vídeos do dia e o app sugere os melhores momentos."
          acao={<Botao variante="primario" icone={Plus} onClick={() => nav('/estudio')}>Criar o primeiro lote</Botao>} />
      )}
      {esperando.length > 0 && (
        <section className="mb-8">
          <h2 className="mb-3 text-[18px] font-bold tracking-[-0.025em]">Esperando sua revisão <span className="num ml-1 text-texto3">{esperando.length}</span></h2>
          {grade(esperando)}
        </section>
      )}
      {outros.length > 0 && (
        <section>
          {esperando.length > 0 && <h2 className="mb-3 text-[18px] font-bold tracking-[-0.025em]">Todos os outros</h2>}
          {grade(outros)}
        </section>
      )}
    </Pagina>
  )
}

import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ChevronDown, Clapperboard, Layers, PartyPopper, RotateCcw, Scissors, Trash2 } from 'lucide-react'
import { api } from '../../api/client'
import type { Lote } from '../../api/types'
import { useTrilha } from '../../components/Layout'
import { useToast } from '../../components/Toast'
import { Aviso, Botao, Esqueleto, Pagina, Selo, Vazio, useConfirmar } from '../../components/ui'
import { useApp } from '../../lib/contexto'
import { ETAPA_ROTULO, andamento, cx, plural, relativo } from '../../lib/formato'
import { useDados } from '../../lib/hooks'
import { PainelErro, PainelProgresso } from './Progresso'
import { Prontos } from './Prontos'
import { RevisaoCortes } from './RevisaoCortes'
import { RevisaoEdicao } from './RevisaoEdicao'
import { usePlano } from './usePlano'

const temPreviaGerando = (l?: Lote) =>
  !!l?.plano && (l.plano.modo === 'cortes' ? l.plano.cortes.some((c) => c.previa_estado === 'gerando') : l.plano.edicao.previa_estado === 'gerando')

export function SeloEtapa({ etapa }: { etapa: Lote['etapa'] }) {
  const cor = etapa === 'revisao' ? 'violeta' : etapa === 'pronto' ? 'verde' : etapa === 'erro' ? 'vermelho' : andamento(etapa) ? 'amarelo' : 'cinza'
  return <Selo cor={cor}>{andamento(etapa) && <span className="mr-0.5 h-1.5 w-1.5 animate-pulse rounded-full bg-current" />}{ETAPA_ROTULO[etapa]}</Selo>
}

export default function LotePagina() {
  const { id = '' } = useParams()
  const nav = useNavigate()
  const toast = useToast()
  const confirmar = useConfirmar()
  const { atualizarAtividade, sistema } = useApp()
  const pastaProntos = `${sistema?.pasta_dados ?? 'D:\\CortesApp\\dados'}\\lotes\\${id}\\prontos`
  const { dados: config } = useDados(api.config)
  const { dados: lote, setDados, erro, carregando, recarregar } = useDados(
    () => api.lote(id), [id], (d) => (d && (andamento(d.etapa) || temPreviaGerando(d)) ? 2000 : 15000),
  )
  const edit = usePlano(id, lote?.plano, `${lote?.etapa === 'pronto' ? 'p' : ''}${lote?.etapa && andamento(lote.etapa) ? 'a' : 'r'}`)
  const [tentando, setTentando] = useState(false)
  const [ajustar, setAjustar] = useState(false)
  useTrilha([{ rotulo: 'Lotes', para: '/lotes' }, { rotulo: lote?.nome ?? '…' }])

  async function renderizar(itens?: string[]) {
    if (lote?.etapa === 'pronto') {
      const ok = await confirmar({ titulo: 'Renderizar de novo?', texto: 'Os vídeos prontos deste lote serão substituídos pelos novos. Os que você já postou continuam nas redes.', confirmar: 'Renderizar de novo' })
      if (!ok) return
    }
    try {
      await api.renderizar(id, itens)
      toast.ok('Renderização começou. Você pode acompanhar no topo da tela.')
      setAjustar(false)
      recarregar()
      atualizarAtividade()
    } catch (e) {
      toast.erro(e)
    }
  }

  async function reanalisar(perguntar = true) {
    if (perguntar && !(await confirmar({ titulo: 'Analisar de novo?', texto: 'As sugestões atuais e suas edições serão trocadas por uma análise nova.', confirmar: 'Analisar de novo' }))) return
    setTentando(true)
    try {
      await api.reanalisar(id)
      recarregar()
      atualizarAtividade()
    } catch (e) {
      toast.erro(e)
    } finally {
      setTentando(false)
    }
  }

  async function apagar() {
    if (!(await confirmar({ titulo: 'Apagar este lote?', texto: 'As sugestões, prévias e vídeos prontos dele saem do app. Os vídeos originais no seu PC não são apagados.', confirmar: 'Apagar lote', perigo: true }))) return
    try {
      await api.apagarLote(id)
      atualizarAtividade()
      nav('/lotes')
    } catch (e) {
      toast.erro(e)
    }
  }

  if (carregando && !lote) {
    return (
      <Pagina larga titulo="Carregando lote…">
        <div className="grid grid-cols-2 gap-6"><Esqueleto className="h-[420px]" /><div className="space-y-3"><Esqueleto className="h-48" /><Esqueleto className="h-48" /></div></div>
      </Pagina>
    )
  }
  if (!lote) {
    return (
      <Pagina titulo="Lote">
        <Vazio icone={Layers} titulo="Não consegui abrir este lote" texto={erro ?? 'Ele pode ter sido apagado.'}
          acao={<Botao onClick={() => nav('/lotes')}>Ver todos os lotes</Botao>} />
      </Pagina>
    )
  }

  const plano = edit.plano
  const meta = (
    <span className="flex flex-wrap items-center gap-2">
      <Selo icone={lote.modo === 'edicao' ? Clapperboard : Scissors}>{lote.modo === 'edicao' ? 'Edição completa' : 'Cortes'}</Selo>
      <SeloEtapa etapa={lote.etapa} />
      <span className="text-[13px] text-texto3">Criado {relativo(lote.criado)} · {plural(lote.videos.length, 'vídeo', 'vídeos')}</span>
    </span>
  )
  const acoes = (
    <>
      {(lote.etapa === 'revisao' || lote.etapa === 'pronto') && <Botao variante="fantasma" icone={RotateCcw} onClick={() => reanalisar()}>Analisar de novo</Botao>}
      {!andamento(lote.etapa) && <Botao variante="fantasma" icone={Trash2} onClick={apagar} className="hover:text-vermelho">Apagar</Botao>}
    </>
  )

  const revisao = plano && (plano.modo === 'cortes'
    ? <RevisaoCortes lote={lote} plano={plano} edit={edit} config={config} aoRenderizar={renderizar} recarregar={recarregar}
        rotuloRender={lote.etapa === 'pronto' ? (n) => `Renderizar ${n} de novo` : undefined} />
    : <RevisaoEdicao lote={lote} plano={plano} edit={edit} aoRenderizar={() => renderizar()} recarregar={recarregar}
        rotuloRender={lote.etapa === 'pronto' ? 'Renderizar de novo' : undefined} />)

  return (
    <Pagina larga titulo={lote.nome} descricao={meta} acoes={acoes}>
      {andamento(lote.etapa) && <PainelProgresso lote={lote} />}
      {lote.etapa === 'erro' && <PainelErro lote={lote} tentar={() => reanalisar(false)} tentando={tentando} />}
      {lote.etapa === 'revisao' && (plano ? revisao : <Vazio icone={Layers} titulo="Sem sugestões" texto="A análise terminou sem encontrar momentos. Tente analisar de novo ou use outros vídeos." />)}
      {lote.etapa === 'pronto' && (
        <div>
          <Aviso tipo="ok" icone={PartyPopper} className="mb-5"
            titulo={`${plural(lote.prontos.length, 'vídeo pronto', 'vídeos prontos')}`}
            acao={<Botao tam="sm" icone={RotateCcw} onClick={() => renderizar()}>Renderizar de novo</Botao>}>
            {lote.modo === 'cortes' && lote.prontos.some((p) => p.horario)
              ? `Poste o das ${[...lote.prontos].map((p) => p.horario).filter(Boolean).sort()[0]} primeiro. Copie a legenda de cada um e marque “Já postei” para não repetir.`
              : 'Copie o título e a descrição e marque “Já postei” quando subir no YouTube.'}
            <span className="mt-1 block break-all text-[12px] text-texto3">Arquivos em {pastaProntos}</span>
          </Aviso>
          {lote.prontos.length ? <Prontos lote={lote} aoMudar={(prontos) => setDados({ ...lote, prontos })} />
            : <Vazio icone={Clapperboard} titulo="Nenhum vídeo pronto" texto="A renderização terminou sem vídeos. Ajuste abaixo e renderize de novo." />}
          {plano && (
            <div className="mt-8">
              <button onClick={() => setAjustar(!ajustar)} aria-expanded={ajustar}
                className="flex w-full items-center gap-2 rounded-xl border border-linha bg-painel px-4 py-3 text-left text-[14px] font-medium hover:border-linha2">
                <ChevronDown className={cx('h-4 w-4 text-texto2 transition-transform', ajustar && 'rotate-180')} />
                Ajustar e renderizar de novo
                <span className="font-normal text-texto3">· mude ganchos, tempos ou enquadramento</span>
              </button>
              {ajustar && <div className="mt-4">{revisao}</div>}
            </div>
          )}
        </div>
      )}
    </Pagina>
  )
}

import { useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { AlertTriangle, Archive, Tv, ChevronDown, Clapperboard, Clock, Layers, PartyPopper, RotateCcw, Scissors, Trash2 } from 'lucide-react'
import { api } from '../../api/client'
import type { Lote } from '../../api/types'
import { useTrilha } from '../../components/Layout'
import { useToast } from '../../components/Toast'
import { Aviso, Botao, ErroCarregar, Esqueleto, Pagina, Segmentado, Selo, Vazio, useConfirmar } from '../../components/ui'
import { useApp, useCanais } from '../../lib/contexto'
import { andamento, rotuloEtapa, cx, diaDePostar, diaISO, nomeLote, plural, relativo, rotuloDia, situacaoHorario, textoHorario } from '../../lib/formato'
import { BotaoAbrirPasta } from '../../components/AbrirPasta'
import { redesDe } from '../../components/Postagem'
import { AVISO_ORIGINAIS_APAGADOS } from '../../components/Limpeza'
import { useDados } from '../../lib/hooks'
import { AvisoCartao, PainelErro, PainelProgresso } from './Progresso'
import { NaoGerados, Prontos, ProntosChegando, comVideosMantidos, falhasDeRender, mantidosDeRender, ordemDePostagem } from './Prontos'
import { RevisaoCortes } from './RevisaoCortes'
import { RevisaoEdicao } from './RevisaoEdicao'
import { usePlano } from './usePlano'
import { useOferecerAbrirComWindows, AvisoNoite, SeloNoite } from '../../components/FilaNoite'
import { apiFila } from '../../api/fila'
import { AjudaRevisao } from '../../components/AjudaTelas'
import { falhaDeTrava, seguroAjuda } from './modoSeguro'

const temPreviaGerando = (l?: Lote) =>
  !!l?.plano && (l.plano.modo === 'cortes' ? l.plano.cortes.some((c) => c.previa_estado === 'gerando') : l.plano.edicao.previa_estado === 'gerando')

export function SeloEtapa({ etapa, modo }: { etapa: Lote['etapa']; modo?: Lote['modo'] }) {
  const cor = etapa === 'revisao' || andamento(etapa) ? 'violeta' : etapa === 'pronto' ? 'verde' : etapa === 'erro' ? 'vermelho' : 'cinza'
  return <Selo cor={cor}>{andamento(etapa) && <span className="mr-0.5 h-1.5 w-1.5 animate-pulse rounded-full bg-current" />}{rotuloEtapa(etapa, modo)}</Selo>
}

export default function LotePagina() {
  const { id = '' } = useParams()
  const nav = useNavigate()
  const toast = useToast()
  const confirmar = useConfirmar()
  const { atualizarAtividade, config } = useApp()
  const canais = useCanais()
  const nomeCanal = canais.nomeDe
  const { dados: lote, setDados, erro, erroCodigo, carregando, recarregar } = useDados(
    // 1.6.3: nova tentativa que falhou em tudo, mas com os vídeos de antes mantidos, aparece como pronto
    () => api.lote(id).then(comVideosMantidos), [id], (d) => (d && (andamento(d.etapa) || temPreviaGerando(d)) ? 2000 : 15000),
  )
  const edit = usePlano(id, lote?.plano, `${lote?.etapa === 'pronto' ? 'p' : ''}${lote?.etapa && andamento(lote.etapa) ? 'a' : 'r'}`)
  const [tentando, setTentando] = useState(false)
  const [gerando, setGerando] = useState(false)
  const [ajustar, setAjustar] = useState(false)
  /** id do corte que está sendo gerado de novo sozinho ("Tentar de novo só este corte") */
  const [tentandoUm, setTentandoUm] = useState<string | null>(null)
  useTrilha([{ rotulo: 'Meus lotes', para: '/lotes' }, { rotulo: lote ? nomeLote(lote) : carregando ? '…' : 'Lote' }])

  // Aviso quando a renderização termina com a página aberta.
  const etapaAntes = useRef<string | undefined>(undefined)
  useEffect(() => {
    if (!lote) return
    if (etapaAntes.current === 'renderizando' && lote.etapa === 'pronto') {
      // 1.6.3: a nova tentativa acabou de falhar e o vídeo de antes ficou: não comemora
      const agora = Date.now() / 1000
      const mantidoAgora = mantidosDeRender(lote).some((m) => !m.em || agora - m.em < 600)
      if (mantidoAgora && !falhasDeRender(lote).length) toast.info('A nova tentativa não deu certo. O vídeo anterior continua valendo (veja o aviso no cartão).')
      else toast.ok(`${plural(lote.prontos.length, 'vídeo pronto', 'vídeos prontos')}! Já dá para postar.`)
    }
    etapaAntes.current = lote.etapa
  }, [lote?.etapa]) // eslint-disable-line react-hooks/exhaustive-deps

  async function renderizar(itens?: string[], tudo?: { prontos: number; falhas: number }) {
    if (lote?.etapa === 'pronto') {
      const ok = await confirmar(tudo ? {
        titulo: 'Gerar tudo de novo?',
        texto: `Todos os vídeos deste lote são refeitos, inclusive os ${plural(tudo.prontos, 'que já ficou pronto', 'que já ficaram prontos')}. Cada um só é trocado quando o novo fica pronto; se algum não sair, o de antes continua valendo. Para refazer só o que falhou, use “Tentar de novo só este corte”.`,
        confirmar: 'Gerar tudo de novo',
      } : { titulo: 'Gerar de novo?', texto: 'Cada vídeo pronto só é trocado quando o novo fica pronto. Se algum não sair, o de antes continua valendo. Os que você já postou continuam nas redes.', confirmar: 'Gerar de novo' })
      if (!ok) return
    }
    setGerando(true)
    try {
      await api.renderizar(id, itens)
      toast.ok('Os vídeos estão sendo gerados. Dá para acompanhar no topo da tela.')
      setAjustar(false)
      recarregar()
      atualizarAtividade()
    } catch (e) {
      toast.erro(e)
    } finally {
      setGerando(false)
    }
  }

  /** 1.6.1 (L4): "Gerar à noite". As mesmas conferências do "Gerar", feitas pelo app agora: bloqueio não entra na
   *  fila; aviso pede a mesma confirmação. O que foi confirmado vai junto e, à noite, o app confere de novo. */
  const oferecerAbrirComWindows = useOferecerAbrirComWindows()
  async function gerarANoite(itens?: string[], soFortes = false) {
    setGerando(true)
    try {
      if (!(await edit.salvar())) return
      const r = await apiFila.conferir(id, itens, soFortes)
      if (r.bloqueios.length) { toast.erro(r.bloqueios.join(' ')); return }
      if (r.avisos.length && !(await confirmar({
        titulo: 'Pôr na fila da noite assim mesmo?',
        texto: <ul className="list-disc space-y-1 pl-5">{r.avisos.map((p) => <li key={p}>{p}</li>)}</ul>,
        confirmar: 'Pôr na fila assim mesmo',
      }))) return
      await api.renderizar(id, itens, 'noite', { avisos_aceitos: r.avisos, so_fortes: soFortes })
      toast.ok('Na fila da noite. Deixe o app aberto, com o PC na tomada.')
      recarregar()
      await oferecerAbrirComWindows()             // 1.6.2: se o PC reiniciar, a fila volta sozinha
    } catch (e) {
      toast.erro(e)
    } finally {
      setGerando(false)
    }
  }

  /** Gera de novo só um corte que falhou (os prontos continuam como estão: sem a pergunta de substituir). */
  async function tentarUm(item: string, aviso?: string) {
    setTentandoUm(item)
    try {
      await api.renderizar(id, [item])
      toast.ok(aviso ?? `Gerando ${lote?.modo === 'edicao' ? 'o vídeo' : 'este corte'} de novo. Dá para acompanhar no topo da tela.`)
      recarregar()
      atualizarAtividade()
    } catch (e) {
      toast.erro(e)
    } finally {
      setTentandoUm(null)
    }
  }
  /** 1.6.3: gera no modo seguro (tudo no processador, blocos menores, sem os extras). `um`: só um item que falhou
   *  (o botão do cartão mostra que está carregando); sem `um`, os itens da lista (os prontos não são refeitos). */
  async function gerarSeguro(itens: string[], um = false) {
    if (um) setTentandoUm(`seguro:${itens[0]}`)
    else setGerando(true)
    try {
      await api.renderizar(id, [...itens, '+seguro'])
      toast.ok('Gerando no modo seguro: demora mais e sai sem memes e efeitos, com algumas transições em corte seco (música e legenda ficam). Dá para acompanhar no topo da tela.')
      setAjustar(false)
      recarregar()
      atualizarAtividade()
    } catch (e) {
      toast.erro(e)
    } finally {
      if (um) setTentandoUm(null)
      else setGerando(false)
    }
  }
  function abrirAjustes() {
    setAjustar(true)
    setTimeout(() => document.getElementById('ajustar-lote')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 80)
  }

  async function mudarDia(dia: string) {
    if (!lote || dia === diaDePostar(lote)) return
    const antes = lote.postar_em
    setDados({ ...lote, postar_em: dia })
    try {
      await api.editarLote(id, { postar_em: dia })
      toast.ok(`Vai para a fila de ${dia === diaISO() ? 'hoje' : 'amanhã'}.`)
    } catch (e) {
      setDados({ ...lote, postar_em: antes })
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
    // 404: o lote foi apagado; qualquer outro erro (app fechado, falha do app) pode ser tentado de novo
    return (
      <Pagina titulo="Lote">
        {erroCodigo === 404 || !erro ? (
          <Vazio icone={Layers} titulo="Este lote não existe mais" texto="Ele foi apagado ou o link está errado. Os vídeos originais no seu PC não foram mexidos."
            acao={<Botao onClick={() => nav('/lotes')}>Ver todos os lotes</Botao>} />
        ) : (
          <ErroCarregar titulo="Não consegui abrir este lote" erro={erro} tentar={recarregar} />
        )}
      </Pagina>
    )
  }

  const plano = edit.plano
  // cortes marcados que não saíram na última geração (só depois de terminar: durante a geração eles podem estar sendo refeitos)
  const falhas = lote.etapa === 'pronto' || lote.etapa === 'erro' ? falhasDeRender(lote) : []
  // 1.6.3: vídeos de antes que continuam valendo (a nova tentativa falhou): ficam em Prontos, não contam como falha
  const mantidos = lote.etapa === 'pronto' ? mantidosDeRender(lote) : []
  // logo depois de criar, "videos" ainda vem vazio (são preparados na análise): usa a contagem do motor
  const nVideos = lote.videos.length || lote.n_videos || 0
  const { proximo, pendentes } = ordemDePostagem(lote, (p) => redesDe(p.postado_em, lote.modo, config))
  const textoPronto = lote.modo === 'edicao'
    ? 'Copie o título e a descrição e marque o YouTube quando subir.'
    : !pendentes.length ? 'Todos já foram postados em todas as redes.'
    : proximo?.horario && situacaoHorario(diaDePostar(lote), proximo.horario) !== 'futuro'
      ? `${textoHorario(diaDePostar(lote), proximo.horario)}. Poste agora, passe para amanhã em “Postar” ou marque “Não vou postar”.`
    : proximo?.horario ? `Próximo: ${proximo.horario}. Em cada vídeo, use “Copiar tudo” e marque as redes em que já postou.`
    : 'Em cada vídeo, use “Copiar tudo” e marque as redes em que já postou.'
  const meta = (
    <span className="flex flex-wrap items-center gap-2">
      <Selo icone={lote.modo === 'edicao' ? Clapperboard : Scissors}>{lote.modo === 'edicao' ? 'Edição completa' : 'Cortes'}</Selo>
      {lote.etapa === 'pronto' && falhas.length
        ? <Selo cor="amarelo" icone={AlertTriangle} titulo={`${plural(falhas.length, 'corte não foi gerado', 'cortes não foram gerados')}`}>Pronto com falhas</Selo>
        : lote.noite ? <SeloNoite noite={lote.noite} /> : <SeloEtapa etapa={lote.etapa} modo={lote.modo} />}
      {lote.canal && (canais.dados?.canais.length ?? 0) > 1 && <Selo icone={Tv} titulo="Canal: as regras e referências deste canal guiaram o lote">{nomeCanal(lote.canal)}</Selo>}
      {lote.modo === 'cortes' && (() => {
        const hoje = diaISO()
        const amanha = diaISO(new Date(Date.now() + 86400000))
        const dia = diaDePostar(lote)
        // nunca oferece dia passado: se o dia já passou, avisa e deixa escolher Hoje ou Amanhã
        const atrasado = dia < hoje
        const opcoes = [{ valor: hoje, rotulo: 'Hoje' }, { valor: amanha, rotulo: 'Amanhã' }]
        if (dia > amanha) opcoes.push({ valor: dia, rotulo: rotuloDia(dia) })
        return (
          <span className="ml-1 flex items-center gap-2" title="Dia em que estes vídeos vão ao ar (define a fila de Publicar)">
            {atrasado && <Selo cor="amarelo" icone={Clock}>Atrasado (era para {rotuloDia(dia)})</Selo>}
            <span className="text-[13px] text-texto2">{atrasado ? 'Remarcar para:' : 'Postar:'}</span>
            <Segmentado tam="sm" valor={atrasado ? '' : dia} mudar={(v) => { if (v === hoje || v === amanha) mudarDia(v) }} opcoes={opcoes} />
          </span>
        )
      })()}
      <span className="text-[13px] text-texto2">· Criado {relativo(lote.criado)}{nVideos ? ` · ${plural(nVideos, 'vídeo', 'vídeos')}` : ''}</span>
    </span>
  )
  const acoes = (
    <>
      {lote.etapa === 'revisao' && lote.modo === 'cortes' && <AjudaRevisao canal={lote.canal} />}
      {/* com falhas, "Gerar tudo de novo" fica aqui, longe de "Tentar de novo só este corte" */}
      {lote.etapa === 'pronto' && falhas.length > 0 && !lote.originais_apagados && (
        <Botao variante="fantasma" icone={RotateCcw} carregando={gerando} onClick={() => renderizar(undefined, { prontos: lote.prontos.length, falhas: falhas.length })}>Gerar tudo de novo</Botao>
      )}
      {(lote.etapa === 'revisao' || lote.etapa === 'pronto') && !lote.originais_apagados && <Botao variante="fantasma" icone={RotateCcw} onClick={() => reanalisar()}>Analisar de novo</Botao>}
      {!andamento(lote.etapa) && <Botao variante="fantasma" icone={Trash2} onClick={apagar} className="hover:text-erro">Apagar</Botao>}
    </>
  )

  const noite = lote.etapa === 'revisao' && !lote.noite   // 1.6.1: "Gerar à noite" só na revisão
  const revisao = plano && (plano.modo === 'cortes'
    ? <RevisaoCortes lote={lote} plano={plano} edit={edit} config={config} aoRenderizar={renderizar} aoGerarSeguro={(ids) => gerarSeguro(ids)} aoGerarANoite={noite ? gerarANoite : undefined} recarregar={recarregar} gerando={gerando}
        rotuloRender={lote.etapa === 'pronto' ? (n) => `Gerar ${n} de novo` : undefined} />
    : <RevisaoEdicao lote={lote} plano={plano} edit={edit} aoRenderizar={() => renderizar()} aoGerarSeguro={() => gerarSeguro([plano.edicao.id])} aoGerarANoite={noite ? () => gerarANoite() : undefined} recarregar={recarregar} gerando={gerando}
        rotuloRender={lote.etapa === 'pronto' ? 'Gerar de novo' : undefined} />)

  const ajustarEGerar = plano && (
    <div className="mt-8" id="ajustar-lote">
      <button onClick={() => setAjustar(!ajustar)} aria-expanded={ajustar}
        className="flex w-full items-center gap-2 rounded-xl border border-linha bg-painel px-4 py-3 text-left text-[14px] font-medium hover:border-linha2">
        <ChevronDown className={cx('h-4 w-4 text-texto2 transition-transform', ajustar && 'rotate-180')} />
        Ajustar e gerar de novo
        <span className="font-normal text-texto3">· {lote.modo === 'edicao' ? 'mude o tipo do vídeo, a ordem ou os tempos' : 'mude ganchos, tempos ou enquadramento'}</span>
      </button>
      {ajustar && <div className="mt-4">{revisao}</div>}
    </div>
  )

  return (
    <Pagina larga compacta titulo={nomeLote(lote)} descricao={meta} acoes={acoes}>
      {lote.aviso && (
        <Aviso tipo="alerta" icone={AlertTriangle} className="mb-5" titulo="Atenção">{lote.aviso}</Aviso>
      )}
      <AvisoNoite lote={lote.id} noite={lote.noite} aoMudar={recarregar} className="mb-5" />
      {lote.etapa === 'revisao' && <AvisoCartao lote={lote} fechavel className="mb-4" />}
      {lote.etapa === 'parado' && (
        <Aviso icone={Layers} className="mb-5" titulo="Este lote ainda não foi analisado"
          acao={<Botao tam="sm" variante="primario" carregando={tentando} disabled={!!lote.originais_apagados} onClick={() => reanalisar(false)}>Analisar agora</Botao>}>
          Saiu da fila da noite. Os vídeos continuam escolhidos: quando quiser, é só analisar.
        </Aviso>
      )}
      {andamento(lote.etapa) && <PainelProgresso lote={lote} />}
      {lote.etapa === 'renderizando' && <ProntosChegando lote={lote} />}
      {/* falha só na geração dos vídeos: "Tentar de novo" gera de novo (não refaz a análise, que trocaria as edições) */}
      {/* 1.6.3: um lugar só com o texto e os botões. Na Edição completa (1 vídeo) é o painel de erro; nos cortes, o
          painel resume e cada corte que falhou tem o seu cartão (motivo e botões só dele) */}
      {lote.etapa === 'erro' && <PainelErro lote={lote} tentar={() => (falhas.length ? renderizar(falhas.map((f) => f.id)) : reanalisar(false))} tentando={tentando || gerando}
        seguro={!lote.originais_apagados && falhas.some((f) => seguroAjuda(f.motivo)) ? () => gerarSeguro(falhas.map((f) => f.id)) : undefined}
        travou={falhas.some((f) => falhaDeTrava(f.motivo))}
        resumo={lote.modo === 'cortes' && falhas.length
          ? `Nenhum vídeo foi gerado. Abaixo, o que aconteceu com ${falhas.length === 1 ? 'o corte' : `cada um dos ${falhas.length} cortes`}.` : undefined} />}
      {lote.etapa === 'erro' && falhas.length > 0 && (
        <div className="mx-auto mt-5 max-w-2xl">
          {lote.modo === 'cortes' && <NaoGerados lote={lote} falhas={falhas} aoTentar={tentarUm} aoSeguro={(f) => gerarSeguro([f], true)} tentando={tentandoUm} aoAjustar={abrirAjustes} />}
          {!lote.originais_apagados && ajustarEGerar}
        </div>
      )}
      {lote.etapa === 'revisao' && (plano ? revisao : <Vazio icone={Layers} titulo="Sem sugestões" texto="A análise terminou sem encontrar momentos. Tente analisar de novo ou use outros vídeos." />)}
      {lote.etapa === 'pronto' && (
        <div>
          <Aviso tipo={falhas.length ? 'alerta' : 'ok'} icone={falhas.length ? AlertTriangle : PartyPopper} className="mb-5"
            titulo={`${plural(lote.prontos.length, 'vídeo pronto', 'vídeos prontos')}${falhas.length ? ` · ${plural(falhas.length, 'não foi gerado', 'não foram gerados')}` : ''}`}
            acao={<span className="flex gap-2"><BotaoAbrirPasta alvo="prontos" lote={lote.id} />{!lote.originais_apagados && !falhas.length && <Botao tam="sm" icone={RotateCcw} carregando={gerando} onClick={() => renderizar()}>Gerar de novo</Botao>}</span>}>
            {textoPronto}
            {mantidos.length > 0 && (
              <span className="mt-1.5 block text-texto2">
                {mantidos.length === 1 && mantidos[0].curta
                  ? 'A nova versão curta não saiu e a anterior continua valendo (veja o aviso no cartão dela).'
                  : mantidos.length === 1
                  ? `${lote.modo === 'edicao' ? 'A nova tentativa' : 'Num dos vídeos, a nova tentativa'} não deu certo e o vídeo anterior continua valendo (veja o aviso no cartão).`
                  : `Em ${mantidos.length} vídeos, a nova tentativa não deu certo e o vídeo anterior continua valendo (veja o aviso em cada cartão).`}
              </span>
            )}
            {lote.avaliador === 'heuristica' && lote.modo === 'cortes' && (
              <span className="mt-1.5 flex items-center gap-1.5 text-atencao"><AlertTriangle className="h-3.5 w-3.5 shrink-0" />Gerado sem IA: revise os títulos e as descrições antes de postar.</span>
            )}
          </Aviso>
          <NaoGerados lote={lote} falhas={falhas} aoTentar={tentarUm} aoSeguro={(f) => gerarSeguro([f], true)} tentando={tentandoUm} aoAjustar={abrirAjustes} className="mb-3" />
          {lote.prontos.length ? <Prontos lote={lote} aoMudar={(prontos) => setDados({ ...lote, prontos })} refazendo={tentandoUm}
              aoTentar={tentarUm} aoSeguro={(f) => gerarSeguro([f], true)}
              aoRefazer={async (item) => {
                // 1.6.3: o modo seguro foi usado porque a geração normal não deu certo neste PC. O motor guarda o vídeo
                // do modo seguro até o novo ficar pronto (erro_render_mantido): se travar de novo, ele continua valendo
                if (!(await confirmar({
                  titulo: 'Gerar de novo com memes e efeitos?',
                  texto: <>
                    <p>Este vídeo saiu no modo seguro porque a geração normal não deu certo neste PC.</p>
                    <p className="mt-2"><span className="font-medium text-texto">O vídeo do modo seguro continua guardado até o novo ficar pronto.</span> Se a montagem travar de novo, ele continua valendo.</p>
                  </>,
                  confirmar: 'Gerar com memes e efeitos', cancelar: 'Agora não',
                }))) return
                tentarUm(item, `Gerando de novo com memes e efeitos${lote.modo === 'edicao' ? '' : ' só este corte'}. Dá para acompanhar no topo da tela.`)
              }} />
            : <Vazio icone={Clapperboard} titulo="Nenhum vídeo pronto" texto="A geração terminou sem vídeos. Ajuste abaixo e gere de novo." />}
          {lote.originais_apagados ? (
            <p className="mt-8 flex items-center gap-2 rounded-xl border border-linha bg-painel px-4 py-3 text-[13px] text-texto2">
              <Archive className="h-4 w-4 shrink-0 text-texto3" />{AVISO_ORIGINAIS_APAGADOS} Os vídeos prontos acima continuam aqui; para mudar algo, crie um lote novo com os vídeos.
            </p>
          ) : ajustarEGerar}
        </div>
      )}
    </Pagina>
  )
}

import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  AlarmClock, AlertTriangle, ArrowRight, CalendarClock, Check, Clock, Cloud, CloudDrizzle, CloudFog, CloudHail, CloudLightning, CloudMoon,
  CloudRain, CloudRainWind, CloudSnow, CloudSun, Download, Droplet, FolderOpen, HardDrive, History, Layers, MapPin, Moon, Plus, Send, Sun,
  Trash2, Umbrella, WifiOff,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { api, apiClima, MOCK } from '../api/client'
import type { Clima, CorteBiblioteca, HoraClima, IconeClima, LoteResumo } from '../api/types'
import { useDiscoDoApp, useTrilha } from '../components/Layout'
import { CartaoFilaNoite, CartaoNoiteFez } from '../components/FilaNoite'
import { CartaoVcRedist, garantirVcRedist } from '../components/VcRedist'
import { SugestaoPcLeve } from '../components/PlacaVideo'
import { PainelAjuda } from '../components/PainelAjuda'
import { apiPC } from '../api/pc'
import { apiVoz } from '../api/voz'
import { useGuardado } from '../lib/guardado'
import { useLiberarEspaco } from '../components/Limpeza'
import { Miniatura } from '../components/Midia'
import { infoRede, redesDe } from '../components/Postagem'
import { useToast } from '../components/Toast'
import { Barra, Botao, Cartao, ErroCarregar, Esqueleto, HoraPlacar, Pagina, Segmentado, Selo, useConfirmar } from '../components/ui'
import { recursosDo, useApp, useCanais, useHorarios } from '../lib/contexto'
import { andamento, cx, diaDeEpoch, faltam, gb, mmss, nomeLote, plural, linhaMensagem } from '../lib/formato'
import { useDados } from '../lib/hooks'
import { chaveVideo, linkPublicar, rotuloVersao } from '../lib/publicar'
import { SeloEtapa } from './lote/LotePagina'
import { AVISO_NOMES } from '../components/BoasVindas'
import { CartaoMeta } from '../components/CartaoMeta'
import { abrirContas } from '../components/EntrarContas'
import { ChecklistPrimeirosPassos } from '../components/ChecklistPrimeirosPassos'
import { ComoGravar, LinkComoGravar } from '../components/AjudaTelas'
import { BotaoCelularDia } from '../components/EnviarCelular'
import { semArroba, semNome } from '../components/PreviaCelular'
import { NA_FILA, postDoVideo, PostsDoInstagram, useRedes } from '../components/PostarInstagram'
import { BotaoAvisoPostagem, CartaoEstoque, EspacoEmDias, LembreteDaHora, LembreteResultados } from '../components/Agendamento'

const chave = (c: CorteBiblioteca) => chaveVideo(c)

// ------------------------------------------------------------------ relógio no fuso da cidade da previsão
const FUSO_PADRAO = 'America/Sao_Paulo'
const OFFSET_PADRAO = -3 * 3600
const doisDigitos = (n: number) => String(n).padStart(2, '0')

interface Hora { data: string; hora: number; hhmm: string; extenso: string }

function partes(ms: number, tz: string): Hora {
  const d = new Date(ms)
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-CA', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
    .formatToParts(d).map((x) => [x.type, x.value]))
  const t = new Intl.DateTimeFormat('pt-BR', { timeZone: tz, weekday: 'long', day: 'numeric', month: 'long' }).format(d)
  const hora = Number(p.hour) % 24
  return { data: `${p.year}-${p.month}-${p.day}`, hora, hhmm: `${doisDigitos(hora)}:${p.minute}`, extenso: t[0].toUpperCase() + t.slice(1) }
}

/** Hora "de parede" no fuso da cidade. Fuso que o navegador não conhece: usa o deslocamento do Open-Meteo (ou UTC−3). */
function horaNoFuso(ms: number, tz: string, offsetS?: number | null): Hora {
  try {
    return partes(ms, tz)
  } catch {
    return partes(ms + (offsetS ?? OFFSET_PADRAO) * 1000, 'UTC')
  }
}

/** "horário de Brasília", "horário do Amazonas"… (ou "UTC−3" se o navegador não souber o nome). */
function nomeDoFuso(tz: string, offsetS?: number | null): string {
  try {
    const n = new Intl.DateTimeFormat('pt-BR', { timeZone: tz, timeZoneName: 'long' }).formatToParts(new Date()).find((x) => x.type === 'timeZoneName')?.value
    if (n && !/^GMT|^UTC/.test(n)) return n.replace(/^Horário Padrão d/, 'horário d').replace(/^Horário/, 'horário')
  } catch { /* fuso desconhecido */ }
  const h = (offsetS ?? OFFSET_PADRAO) / 3600
  return `UTC${h < 0 ? '−' : '+'}${Math.abs(h)}`
}

/** Agora, atualizado a cada 30 s. */
function useAgora(intervalo = 30000) {
  const [t, setT] = useState(() => Date.now())
  useEffect(() => {
    const i = setInterval(() => setT(Date.now()), intervalo)
    return () => clearInterval(i)
  }, [intervalo])
  return t
}

export default function Hoje() {
  useTrilha([{ rotulo: 'Hoje' }])
  const nav = useNavigate()
  const { config } = useApp()
  const horarios = useHorarios()
  const cortes = useDados(() => api.cortes({ ordem: 'recentes' }), [], 60000)
  const lotes = useDados(api.lotes, [], (d) => (d?.some((l) => andamento(l.etapa)) ? 3000 : 15000))
  // previsão: busca à parte (não segura o resto da tela). Sem dados (ex.: "Buscando a previsão…" enquanto outra busca
  // termina) pergunta de novo em 10 s, o que é barato: o servidor responde na hora do cache ou da espera de 2 min.
  // Desatualizada (sem internet): 2 min. Em dia: 10 min.
  const clima = useDados(apiClima.clima, [], (d) => (!d ? 10000 : d.desatualizado ? 120000 : 600000))
  const agoraMs = useAgora()
  const fuso = clima.dados?.timezone || config?.cidade_clima?.timezone || FUSO_PADRAO
  const offset = clima.dados?.utc_offset ?? null
  const relogio = horaNoFuso(agoraMs, fuso, offset)
  const pc = new Date(agoraMs)
  const outroFuso = relogio.hhmm !== `${doisDigitos(pc.getHours())}:${doisDigitos(pc.getMinutes())}`

  const redesDo = (c: CorteBiblioteca) => redesDe(c.postado_em, c.modo, config)
  const feitas = (c: CorteBiblioteca) => {
    const redes = redesDo(c)
    const em = c.postado_em ?? Object.fromEntries(redes.map((r) => [r, c.postado]))
    return { redes, n: redes.filter((r) => em[r]).length, em }
  }
  const completo = (c: CorteBiblioteca) => c.postado || feitas(c).n === feitas(c).redes.length
  const { dados: redesPost, erro: erroRedes } = useRedes(!!config?.postar_instagram)
  /** o Instagram sai sozinho e não falta mais nenhuma rede: sem "Hora de postar" */
  const soFaltaInstagram = (c: CorteBiblioteca) => {
    const p = postDoVideo(redesPost, c)
    return !!p && NA_FILA.includes(p.estado) && redesDo(c).every((r) => r === 'reels' || (c.postado_em ?? {})[r])
  }

  const { porHorario, outrosHoje, atrasados, totalHoje, postadosHoje } = useMemo(() => {
    // "hoje" e "agora" no mesmo fuso do relógio da tela (o da cidade; sem cidade, Brasília)
    const hoje = relogio.data
    const lista = (cortes.dados ?? []).filter((c) => !c.descartado)
    const doDia = lista.filter((c) => (c.dia ?? diaDeEpoch(c.criado)) === hoje)
    const porHorario = new Map<string, CorteBiblioteca[]>()
    for (const h of horarios) porHorario.set(h, [])
    const outrosHoje: CorteBiblioteca[] = []
    for (const c of doDia) {
      const vaga = c.horario && porHorario.get(c.horario)
      if (vaga) vaga.push(c)
      else outrosHoje.push(c)
    }
    const atrasados = lista.filter((c) => (c.dia ?? diaDeEpoch(c.criado)) < hoje && !completo(c))
    return { porHorario, outrosHoje, atrasados, totalHoje: doDia.length, postadosHoje: doDia.filter(completo).length }
  }, [cortes.dados, horarios, config, relogio.data]) // eslint-disable-line react-hooks/exhaustive-deps

  // próximo horário a postar: o primeiro de hoje que ainda não passou e não foi postado
  const agora = relogio.hhmm
  const proximo = horarios.find((h) => h >= agora && (porHorario.get(h) ?? []).some((c) => !completo(c)))

  const rodando = (lotes.dados ?? []).filter((l) => andamento(l.etapa))
  const esperando = (lotes.dados ?? []).filter((l) => l.etapa === 'revisao' && !l.noite)   // a fila da noite tem cartão próprio

  // 1.4.0: meta do ano (só com a série "Dia N" do canal padrão ligada)
  const canais = useCanais()
  const canalPadrao = canais.dados?.padrao ?? ''
  // 1.7.2: o que é de motorista (roteiro de gravação, pico de corrida no clima) só no tipo Motorista de app
  const recursosPadrao = recursosDo(canais.canalDe())
  const identPadrao = canais.canalDe()?.identidade
  // 1.7.3: Desafio do canal: um cartão por canal com o selo ligado (dias ou meta); desligado, nada aparece
  const desafios = useDados(() => api.desafios().then((r) => r.desafios).catch(() => []), [canalPadrao])

  // primeiros passos: só depois que tudo carregou (não pisca para quem já fez tudo)
  // 1.6.2: o caminho de quem acabou de instalar: canal → pacote → IA → pasta → componente do Windows →
  // "Como gravar" → teste do PC → lote de teste curto. Quem já gerou vídeos (experiente) não vê os passos novos.
  const pcInfo = useDados(() => apiPC.pc().catch(() => undefined), [])
  const vc = useDados(() => (MOCK ? Promise.resolve(undefined) : apiVoz.vcredist().catch(() => undefined)), [], 120000)
  const [viuComoGravar, setViuComoGravar] = useGuardado('primeiros-passos-como-gravar', false)
  const [comoGravar, setComoGravar] = useState(false)
  const [viuPrivacidade, setViuPrivacidade] = useGuardado('primeiros-passos-privacidade', false)
  const [viuContas, setViuContas] = useGuardado('primeiros-passos-contas', false)
  const confirmarVc = useConfirmar()
  const toastVc = useToast()
  const pp = pcInfo.dados?.primeiros_passos
  // 1.6.3: "experiente" é decidido uma vez só (na primeira vez que a lista de lotes chega) e fica lembrado; senão o
  // quadro encolhia de 9 para 5 passos logo depois do primeiro vídeo, no meio do caminho de quem está começando
  const [experienteLembrado, setExperienteLembrado] = useGuardado<boolean | null>('primeiros-passos-experiente', null)
  const experienteAgora = !!lotes.dados?.some((l) => l.n_prontos > 0)
  useEffect(() => {
    if (experienteLembrado === null && lotes.dados) setExperienteLembrado(experienteAgora)
  }, [lotes.dados]) // eslint-disable-line react-hooks/exhaustive-deps
  const experiente = experienteLembrado ?? experienteAgora
  const faltaNoCanal = [semArroba(identPadrao?.arroba ?? config?.arroba) && 'o @', !experiente && pp && !pp.tem_foto && 'a foto'].filter(Boolean).join(' e ')
  const passos = config && lotes.dados && cortes.dados ? [
    // 1.7.4: basta o nome; o @ e a foto são opcionais (sem foto à mão, este passo nunca terminava)
    { id: 'nome', titulo: 'Conferir o nome e a foto do canal', dica: 'Só o nome é preciso. O @ e a foto são opcionais.', feito: !semNome(identPadrao?.nome ?? config.nome_canal),
      opcional: faltaNoCanal && `${faltaNoCanal} do canal`, para: '/configuracoes?aba=canal#canal', acao: 'Conferir' },
    ...(!experiente ? [
      { id: 'pacote', titulo: 'Importar o pacote do canal', dica: 'Se recebeu um arquivo do canal (regras, estilo, referências).', feito: !!pp?.pacote_importado,
        para: '/configuracoes?aba=canal#pacote', acao: 'Importar', pulavel: true },
      // 1.7.4: o canal novo começa com tudo desligado, menos o bipe nos nomes: quem precisa de placa/bipe liga já aqui
      { id: 'privacidade', titulo: 'Escolher o que esconder (placas, bipe, nomes)', dica: recursosPadrao.motorista ? undefined : AVISO_NOMES, feito: viuPrivacidade, acao: 'Escolher', pulavel: true,
        aoClicar: () => { setViuPrivacidade(true); nav('/configuracoes?aba=canal#privacidade') } },
      // 1.8.3 (pedido da dona): IA, YouTube e Instagram num quadro só, e o app funciona sem nenhum
      { id: 'ia', titulo: 'Entrar nas suas contas (opcional)', dica: 'O app funciona sem isso. Serve para a IA e para baixar vídeos que pedem login.', feito: viuContas,
        acao: 'Ver', pulavel: true, aoClicar: () => { setViuContas(true); abrirContas() } },
    ] : []),
    ...(vc.dados?.windows && vc.dados.falta ? [
      { id: 'vcredist', titulo: 'Instalar o componente do Windows', dica: 'A transcrição (ouvir os vídeos) precisa dele.', feito: false, acao: 'Instalar',
        aoClicar: () => { void garantirVcRedist(confirmarVc, toastVc, 'geral').catch((e) => toastVc.erro(e)).finally(vc.recarregar) } },
    ] : []),
    ...(!experiente && recursosPadrao.gravacao ? [
      { id: 'gravar', titulo: 'Ver “Como gravar para o app”', feito: viuComoGravar, acao: 'Ver',
        aoClicar: () => { setComoGravar(true); setViuComoGravar(true) } },
    ] : []),
    ...(!experiente ? [
      { id: 'teste-pc', titulo: 'Testar o PC (alguns minutos)', dica: 'Diz se a placa de vídeo ajuda e se vale o modo PC leve.', feito: !!pp?.teste_feito,
        para: '/configuracoes?aba=sistema#placa', acao: 'Testar', pulavel: true },
    ] : []),
    { id: 'cidade', titulo: 'Escolher a cidade da previsão do tempo', feito: !!config.cidade_clima, para: '/configuracoes?aba=sistema#clima', acao: 'Escolher', pulavel: true },
    { id: 'lote', titulo: experiente ? 'Fazer o primeiro lote' : 'Fazer um lote de teste com um vídeo curto (10 a 20 min)', feito: lotes.dados.length > 0,
      dica: experiente ? undefined : 'Escolha a pasta dos vídeos no Estúdio. Um vídeo curto mostra o caminho todo em poucos minutos.', para: '/estudio', acao: 'Novo lote' },
    { id: 'gerar', titulo: 'Revisar e gerar os vídeos', feito: lotes.dados.some((l) => l.n_prontos > 0),
      para: esperando[0] ? `/lotes/${encodeURIComponent(esperando[0].id)}` : '/lotes', acao: 'Revisar' },
    { id: 'publicar', titulo: 'Publicar e marcar como postado', feito: cortes.dados.some((c) => c.postado || Object.values(c.postado_em ?? {}).some(Boolean)),
      para: '/publicar', acao: 'Publicar' },
  ] : []

  // título-chamada (estilo Rolo): diz em uma frase o que fazer agora; a 2ª linha vem na cor de apoio
  const nCortesRevisar = esperando.filter((l) => l.modo === 'cortes').reduce((s, l) => s + (l.n_aprovados || Math.max(0, l.n_sugestoes - (l.n_reservas ?? 0))), 0)
  const nLongosRevisar = esperando.filter((l) => l.modo !== 'cortes').length
  const faltaPostar = totalHoje - postadosHoje
  const chamada: { l1: string; l2: string } | null = !lotes.dados || !cortes.dados ? null
    : esperando.length
      ? { l1: nCortesRevisar && nLongosRevisar
          ? `${plural(nCortesRevisar, 'corte', 'cortes')} e ${plural(nLongosRevisar, 'vídeo longo', 'vídeos longos')} para revisar.`
          : nCortesRevisar ? `${plural(nCortesRevisar, 'corte', 'cortes')} para revisar.` : `${plural(nLongosRevisar, 'vídeo longo', 'vídeos longos')} para revisar.`,
        l2: 'Bora aprovar?' }
      : faltaPostar > 0
        ? { l1: `${plural(faltaPostar, 'vídeo', 'vídeos')} para postar hoje.`, l2: proximo ? `O próximo sai às ${proximo.endsWith(':00') ? `${proximo.slice(0, 2)}h` : proximo}.` : 'Bora postar?' }
        : rodando.length
          ? { l1: `${plural(rodando.length, 'lote rodando', 'lotes rodando')}.`, l2: 'Já já tem corte novo.' }
          : { l1: totalHoje ? 'Tudo postado hoje.' : 'Dia livre.', l2: 'Bora gravar?' }

  return (
    <Pagina titulo="Hoje"
      olho={<>Hoje · {relogio.extenso} · <time className="num">{relogio.hhmm}</time>{outroFuso && <span> ({nomeDoFuso(fuso, offset)})</span>}</>}
      chamada={chamada ? <>{chamada.l1}<br /><span className="text-apoio">{chamada.l2}</span></> : undefined}
      descricao={recursosPadrao.motorista ? 'O que postar, o que está rodando e o tempo para rodar.' : 'O que postar, o que está rodando e a previsão do tempo.'}
      acoes={esperando[0] ? (
        <Botao variante="primario" tam="lg" icone={Layers}
          onClick={() => nav(esperando.length > 1 ? '/lotes' : `/lotes/${encodeURIComponent(esperando[0].id)}`)}>
          {esperando.length > 1 ? `Revisar ${esperando.length} lotes` : 'Revisar agora'}
        </Botao>
      ) : undefined}>
      <div className="grid grid-cols-1 items-start gap-5 min-[1180px]:grid-cols-[minmax(0,1fr)_326px] xl:gap-6 min-[1400px]:grid-cols-[minmax(0,1fr)_340px]">
        <div className="min-w-0 space-y-5">
          <CartaoNoiteFez />
          <CartaoVcRedist />
          <SugestaoPcLeve />
          <ChecklistPrimeirosPassos passos={passos} experiente={experiente} />
          <PainelAjuda aberto={comoGravar} fechar={() => setComoGravar(false)} titulo="Como gravar para o app"><ComoGravar /></PainelAjuda>
          <PostsDoInstagram redes={redesPost} erro={erroRedes} />
          {cortes.dados && <LembreteDaHora hoje={relogio.data} agora={relogio.hhmm} horarios={horarios} porHorario={porHorario} completo={(c) => completo(c) || soFaltaInstagram(c)} />}
          {/* ------------------------------------------------ o que postar hoje */}
          <Cartao className="overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-linha px-5 py-3.5">
              <div className="flex items-baseline gap-3">
                <h2 className="text-[18px] font-bold tracking-[-0.025em]">O que postar hoje</h2>
                {cortes.dados && totalHoje > 0 && (
                  <span className="num text-[13px] text-texto2">{postadosHoje} de {totalHoje} {totalHoje === 1 ? 'postado' : 'postados'}</span>
                )}
              </div>
              <span className="flex flex-wrap items-center gap-1">
                {cortes.dados && totalHoje > 0 && <BotaoCelularDia data={relogio.data} variante="fantasma" />}
                {/* fica sempre aqui (os Primeiros passos somem): discreto, ao lado de Abrir Publicar */}
                <BotaoAvisoPostagem />
                {recursosPadrao.gravacao && <LinkComoGravar className="inline-flex h-8 items-center gap-1.5 rounded-lg px-2 text-[13px] font-medium text-texto2 hover:bg-painel2 hover:text-texto" />}
                <Link to="/publicar" className="inline-flex h-8 items-center gap-1.5 rounded-lg px-2 text-[13px] font-medium text-texto2 hover:bg-painel2 hover:text-texto">
                  Abrir Publicar <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </span>
            </div>

            {cortes.erro && !cortes.dados && !cortes.carregando && (
              <div className="p-5"><ErroCarregar compacto titulo="Não consegui carregar a fila de postagem" erro={cortes.erro} tentar={cortes.recarregar} /></div>
            )}
            {!cortes.dados && cortes.carregando && (
              <div className="divide-y divide-linha">{horarios.map((h) => <div key={h} className="flex items-center gap-4 px-5 py-3"><Esqueleto className="h-8 w-16" /><Esqueleto className="h-12 flex-1" /></div>)}</div>
            )}
            {cortes.dados && totalHoje === 0 && (
              <div className="flex flex-col items-center px-6 py-10 text-center">
                <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-painel2 text-texto2"><CalendarClock className="h-5 w-5" /></div>
                <h3 className="text-[15px] font-semibold">Nada marcado para hoje</h3>
                <p className="mt-1 max-w-[46ch] text-[13px] leading-5 text-texto2">
                  Quando os vídeos de um lote ficam prontos, eles aparecem aqui nos horários do dia ({horarios.join(', ')}).
                </p>
                <Botao className="mt-4" variante={esperando.length ? 'secundario' : 'primario'} icone={Plus} onClick={() => nav('/estudio')}>Novo lote</Botao>
              </div>
            )}
            {cortes.dados && totalHoje > 0 && (
              <ul className="divide-y divide-linha">
                {horarios.map((h) => {
                  const itens = porHorario.get(h) ?? []
                  const passou = h < agora
                  return (
                    <li key={h} className={cx('flex items-stretch', h === proximo && 'bg-info/[0.04]')}>
                      {/* horário em "placa": número grande */}
                      <div className={cx('flex w-[88px] shrink-0 flex-col items-center justify-center border-r border-linha py-3',
                        h === proximo && 'shadow-[inset_3px_0_0_rgb(var(--info))]')}>
                        <HoraPlacar hora={h} className={cx('text-[32px]', passou && !itens.length ? 'text-texto3' : 'text-texto')} />
                        {h === proximo
                          ? <span className="mt-1 text-[12px] font-medium text-info">Próximo</span>
                          : horarios.length >= 4 && horarios.indexOf(h) >= horarios.length - 2 && <span className="mt-1 text-olho uppercase text-texto3" title="Horário nobre: os cortes mais fortes e os longos vão aqui">nobre</span>}
                      </div>
                      <div className="min-w-0 flex-1 py-1">
                        {itens.length === 0
                          ? <div className="flex h-full min-h-[56px] items-center px-4 text-[13px] text-texto3">Nada marcado para este horário</div>
                          : itens.map((c) => <LinhaCorte key={chave(c)} c={c} f={feitas(c)} passou={passou} />)}
                      </div>
                    </li>
                  )
                })}
                {outrosHoje.length > 0 && (
                  <li className="flex items-stretch">
                    <div className="flex w-[88px] shrink-0 items-center justify-center border-r border-linha px-2 py-3 text-center text-[12px] font-medium leading-4 text-texto3">Sem horário</div>
                    <div className="min-w-0 flex-1 py-1">{outrosHoje.map((c) => <LinhaCorte key={chave(c)} c={c} f={feitas(c)} passou={false} />)}</div>
                  </li>
                )}
              </ul>
            )}
            {cortes.dados && atrasados.length > 0 && (
              <Link to="/publicar" className="flex items-center gap-2.5 border-t border-linha bg-atencao/[0.05] px-5 py-3 text-[13px] text-texto2 hover:bg-atencao/[0.09]">
                <History className="h-4 w-4 shrink-0 text-atencao" />
                <span className="flex-1"><span className="font-medium text-texto">{plural(atrasados.length, 'vídeo de dias anteriores', 'vídeos de dias anteriores')}</span> ainda {atrasados.length === 1 ? 'falta' : 'faltam'} postar.</span>
                <span className="inline-flex items-center gap-1 font-medium text-texto">Ver <ArrowRight className="h-3.5 w-3.5" /></span>
              </Link>
            )}
          </Cartao>

          <CartaoFilaNoite />
          {cortes.dados && <CartaoEstoque hoje={relogio.data} agora={relogio.hhmm} aoMudar={cortes.recarregar} />}
          <LembreteResultados />

          {/* ------------------------------------------------ lotes */}
          <Cartao className="overflow-hidden">
            <div className="flex items-center justify-between gap-4 border-b border-linha px-5 py-3.5">
              <h2 className="text-[18px] font-bold tracking-[-0.025em]">Lotes em andamento</h2>
              <Link to="/lotes" className="inline-flex h-8 items-center gap-1.5 rounded-lg px-2 text-[13px] font-medium text-texto2 hover:bg-painel2 hover:text-texto">
                Meus lotes <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
            {lotes.erro && !lotes.dados && !lotes.carregando && (
              <div className="p-5"><ErroCarregar compacto titulo="Não consegui carregar os lotes" erro={lotes.erro} tentar={lotes.recarregar} /></div>
            )}
            {!lotes.dados && lotes.carregando && <div className="space-y-3 p-5"><Esqueleto className="h-12" /><Esqueleto className="h-12" /></div>}
            {lotes.dados && rodando.length === 0 && esperando.length === 0 && (
              <div className="flex items-center gap-3 px-5 py-5 text-[13px] text-texto2">
                <Layers className="h-4 w-4 shrink-0 text-texto3" />
                Nada rodando agora. Comece um lote novo com os vídeos do dia.
              </div>
            )}
            {lotes.dados && (rodando.length > 0 || esperando.length > 0) && (
              <ul className="divide-y divide-linha">
                {rodando.map((l) => <LinhaLote key={l.id} l={l} />)}
                {esperando.map((l) => <LinhaLote key={l.id} l={l} />)}
              </ul>
            )}
          </Cartao>
        </div>

        {/* ------------------------------------------------ atalhos e disco (estreito: embaixo, em 2 colunas) */}
        <div className="grid min-w-0 grid-cols-1 content-start gap-4 max-[1179px]:grid-cols-2">
          {/* uma ação de destaque por vez (estilo Rolo): com lote esperando revisão, o "Revisar" da chamada é o botão cheio
              e o "Novo lote" fica como os outros atalhos */}
          <button type="button" onClick={() => nav('/estudio')}
            className={cx('group flex w-full items-center gap-4 rounded-card px-5 py-4 text-left transition-[background-color,border-color,transform] duration-150 active:scale-[.98]',
              esperando.length ? 'border border-linha bg-painel hover:border-linha2 hover:bg-painel2'
                : 'bg-primario text-primario-texto shadow-botao-forte hover:bg-primario-hover active:bg-primario-pressionado')}>
            <span className={cx('flex h-11 w-11 shrink-0 items-center justify-center rounded-xl', esperando.length ? 'bg-painel3 text-texto2' : 'bg-primario-chapa/10')}><Plus className="h-6 w-6" strokeWidth={2.4} /></span>
            <span className="min-w-0 flex-1">
              <span className="block font-titulo text-[17px] font-bold leading-6 tracking-[-0.02em]">Novo lote</span>
              <span className={cx('block text-[13px] leading-5', esperando.length ? 'text-texto2' : 'opacity-80')}>Escolher os vídeos do dia e cortar</span>
            </span>
            <ArrowRight className={cx('h-5 w-5 shrink-0 transition-transform group-hover:translate-x-0.5', esperando.length > 0 && 'text-texto3')} />
          </button>
          <button type="button" onClick={() => nav('/baixar')}
            className="group flex w-full items-center gap-4 rounded-card border border-linha bg-painel px-5 py-4 text-left transition-[background-color,border-color,transform] duration-150 hover:border-linha2 hover:bg-painel2 active:scale-[.98]">
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-painel3 text-texto2"><Download className="h-5 w-5" /></span>
            <span className="min-w-0 flex-1">
              <span className="block font-titulo text-[16px] font-bold leading-6 tracking-[-0.02em]">Baixar vídeos</span>
              <span className="block text-[13px] leading-5 text-texto2">De um link do Drive, YouTube ou Instagram</span>
            </span>
            <ArrowRight className="h-5 w-5 shrink-0 text-texto3 transition-transform group-hover:translate-x-0.5" />
          </button>
          {(desafios.dados ?? []).map((d) => (
            <CartaoMeta key={d.canal} desafio={d} varios={(desafios.dados ?? []).length > 1}
              aoMudar={(novo) => desafios.setDados((desafios.dados ?? []).map((x) => (x.canal === novo.canal ? novo : x)))} />
          ))}
          <CartaoClima clima={clima.dados} erro={clima.erro} carregando={clima.carregando} tentar={clima.recarregar} agora={relogio} fuso={fuso} offset={offset} motorista={recursosPadrao.motorista} />
          <CartaoDisco />
        </div>
      </div>
    </Pagina>
  )
}

function LinhaCorte({ c, f, passou }: { c: CorteBiblioteca; f: { redes: string[]; n: number; em: Record<string, boolean> }; passou: boolean }) {
  const tudo = f.n === f.redes.length
  return (
    <Link to={linkPublicar(c)} className="group flex items-center gap-3 px-4 py-2 hover:bg-painel2/70">
      <Miniatura src={c.miniatura_url} className={cx('shrink-0 rounded-md', c.formato === 'horizontal' ? 'h-10 w-[72px]' : 'h-14 w-8')} vertical={c.formato !== 'horizontal'} />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-[14px] font-medium text-texto">{c.titulo}</span>
        <span className="mt-0.5 flex items-center gap-2 text-[12px] text-texto3">
          <span className="num">{mmss(c.duracao)}</span>
          {rotuloVersao(c.versao) && <span>· {rotuloVersao(c.versao)}</span>}
          <span aria-hidden>·</span>
          <span className="flex items-center gap-1" aria-label={`Postado em ${f.n} de ${f.redes.length} redes`}>
            {f.redes.map((r) => {
              const Icone = infoRede(r).icone
              return <Icone key={r} className={cx('h-3.5 w-3.5', f.em[r] ? 'text-sucesso' : 'text-apagado')} aria-hidden />
            })}
            <span className="num ml-0.5">{f.n}/{f.redes.length}</span>
          </span>
          {tudo
            ? <Selo cor="verde" icone={Check}>Postado</Selo>
            : passou
              ? <Selo cor="amarelo" icone={Clock}>Passou da hora</Selo>
              : f.n > 0 ? <Selo>Faltam {f.redes.length - f.n}</Selo> : null}
        </span>
      </span>
      {!tudo && (
        <span className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-lg border border-linha bg-painel2 px-2.5 text-[13px] font-medium text-texto transition-colors group-hover:border-linha2 group-hover:bg-painel3">
          <Send className="h-3.5 w-3.5" />Postar
        </span>
      )}
    </Link>
  )
}

function LinhaLote({ l }: { l: LoteResumo }) {
  const rodando = andamento(l.etapa)
  return (
    <li>
      <Link to={`/lotes/${encodeURIComponent(l.id)}`} className="flex items-center gap-4 px-5 py-3 hover:bg-painel2/70">
        <Miniatura src={l.miniatura_url} className="h-11 w-[72px] shrink-0 rounded-md" />
        <span className="min-w-0 flex-1">
          <span className="flex min-w-0 items-center gap-2">
            <span className="truncate text-[14px] font-medium">{nomeLote(l)}</span>
            <span className="shrink-0"><SeloEtapa etapa={l.etapa} modo={l.modo} /></span>
          </span>
          {rodando ? (
            <span className="mt-1.5 flex items-center gap-3">
              <Barra valor={l.progresso} className="h-1.5 flex-1" />
              <span className="num w-9 shrink-0 text-right text-[12px] text-texto2">{Math.round(l.progresso * 100)}%</span>
            </span>
          ) : null}
          <span className="mt-1 block truncate text-[12px] text-texto3">
            {linhaMensagem(l.mensagem, l.modo)}{rodando && faltam(l.eta_s) ? ` · ${faltam(l.eta_s)}` : ''}
          </span>
        </span>
        {l.etapa === 'revisao' && (
          <span className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-lg border border-linha bg-painel2 px-2.5 text-[13px] font-medium">Revisar <ArrowRight className="h-3.5 w-3.5" /></span>
        )}
      </Link>
    </li>
  )
}

function CartaoDisco() {
  const toast = useToast()
  const { sistema, principal, outros, situacao, rotuloDisco, letraDisco } = useDiscoDoApp()
  const { liberar, limpando } = useLiberarEspaco()
  const { semConexao } = useApp()
  return (
    <Cartao className="p-5">
      <div className="flex items-center gap-2 text-[14px] font-semibold"><HardDrive className="h-4 w-4 text-texto3" />Espaço no disco</div>
      {!sistema && semConexao && <p className="mt-3 text-[13px] leading-5 text-texto2">Sem dados do disco agora: o app está fechado.</p>}
      {!sistema && !semConexao && <div className="mt-4 space-y-2"><Esqueleto className="h-9 w-32" /><Esqueleto className="h-2 w-full" /></div>}
      {sistema && !principal && <p className="mt-3 text-[13px] text-texto2">Não consegui ler o disco do app.</p>}
      {principal && (
        <>
          <div className="mt-3 flex items-baseline gap-2">
            <span className={cx('num font-titulo text-[36px] font-extrabold leading-none tracking-[-0.045em]', situacao === 'critico' ? 'text-erro' : situacao === 'pouco' ? 'text-atencao' : 'text-texto')}>
              {gb(principal.livre_gb).replace(' GB', '')}
            </span>
            <span className="text-[14px] text-texto2">GB livres {letraDisco(principal.nome) === 'Disco' ? 'no disco do app' : `no disco ${letraDisco(principal.nome)}`}</span>
          </div>
          <Barra valor={1 - principal.livre_gb / principal.total_gb} className="mt-3 h-1.5"
            cor={situacao === 'critico' ? 'bg-erro' : situacao === 'pouco' ? 'bg-atencao' : 'bg-texto2/70'} />
          <div className="num mt-2 flex justify-between text-[12px] text-texto3">
            <span>Vídeos do app: {gb(sistema!.ocupado_gb_dados)}</span>
            <span>de {gb(principal.total_gb)}</span>
          </div>
          {situacao !== 'ok' && (
            <p className={cx('mt-3 flex gap-2 text-[12px] leading-[18px]', situacao === 'critico' ? 'text-erro' : 'text-atencao')}>
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              {situacao === 'critico' ? 'Quase sem espaço: libere espaço antes do próximo lote.' : 'Pouco espaço livre. Vale liberar os originais que já viraram vídeo.'}
            </p>
          )}
          {outros.map((d) => (
            <div key={d.nome} className="num mt-1.5 flex justify-between text-[12px] text-texto3" title="O app não grava nada neste disco">
              <span>{rotuloDisco(d.nome)} (não usado)</span><span>{gb(d.livre_gb)} livres</span>
            </div>
          ))}
          <EspacoEmDias />
          <div className="mt-4 flex gap-2">
            <Botao tam="sm" icone={Trash2} carregando={limpando} onClick={liberar} className="flex-1">Liberar espaço</Botao>
            <Botao tam="sm" variante="fantasma" icone={FolderOpen} onClick={async () => {
              try { await api.abrirPasta('dados'); toast.info('Pasta aberta no Explorador de Arquivos.') } catch (e) { toast.erro(e) }
            }}>Abrir pasta</Botao>
          </div>
        </>
      )}
    </Cartao>
  )
}

// ------------------------------------------------------------------ previsão do tempo (Open-Meteo, pelo app)
const ICONES_CLIMA: Record<IconeClima, LucideIcon> = {
  sol: Sun, lua: Moon, 'sol-nuvem': CloudSun, 'lua-nuvem': CloudMoon, nuvem: Cloud, neblina: CloudFog, garoa: CloudDrizzle,
  chuva: CloudRain, 'chuva-forte': CloudRainWind, neve: CloudSnow, trovoada: CloudLightning, granizo: CloudHail,
}
const iconeClima = (i?: string | null): LucideIcon => ICONES_CLIMA[i as IconeClima] ?? Cloud

/** Horários de pico de corrida (hora de início inclusa, fim não): 6–9 h e 17–20 h. */
const PICOS = [{ de: 6, ate: 9 }, { de: 17, ate: 20 }]
/** 1.7.2: fora do tipo Motorista de app não há pico de corrida: a frase olha o dia (das 6 h à meia-noite). */
const DIA_TODO = [{ de: 6, ate: 24 }]
const ehPico = (h: number) => PICOS.some((p) => h >= p.de && h < p.ate)
/** Chuva que muda o dia de quem roda: chance alta com chuva de verdade, ou muita chuva. Garoa (pouco mm) não conta. */
const chuvaQueConta = (x: HoraClima) => (x.mm ?? 0) >= 2 || ((x.chance ?? 0) >= 60 && (x.mm ?? 0) >= 0.5)
const graus = (t: number | null | undefined) => (t == null ? '–' : `${Math.round(t) || 0}°`)
const milimetros = (mm: number) => `${mm.toFixed(mm >= 10 ? 0 : 1).replace('.', ',')} mm`

interface ChuvaJanela { de: number; ate: number; forte: boolean }
/** Horas de chuva que conta numa janela de pico (a partir de `desde`, para não falar de hora que já passou). */
function chuvaNaJanela(horas: HoraClima[], dia: 'hoje' | 'amanha', de: number, ate: number, desde = 0): ChuvaJanela | null {
  const hs = horas.filter((x) => x.dia === dia && x.hora >= Math.max(de, desde) && x.hora < ate && chuvaQueConta(x)).sort((a, b) => a.hora - b.hora)
  if (!hs.length) return null
  return { de: hs[0].hora, ate: hs[hs.length - 1].hora + 1, forte: hs.some((x) => (x.mm ?? 0) >= 2) }
}
const fraseChuva = (j: ChuvaJanela, amanha = false, motorista = false) =>
  `${j.forte ? 'Chuva forte' : 'Chuva'} prevista ${amanha ? 'amanhã ' : ''}${j.de}h–${j.ate}h${motorista ? ': horário bom para rodar (costuma ter dinâmica)' : ': bom para planejar a gravação'}`

const LINK_CIDADE = '/configuracoes?aba=sistema#clima'

function CabecalhoClima({ titulo }: { titulo: string }) {
  return <h2 className="flex min-w-0 items-center gap-2 text-[14px] font-semibold"><Umbrella className="h-4 w-4 shrink-0 text-texto3" /><span className="truncate">{titulo}</span></h2>
}

function CartaoClima({ clima, erro, carregando, tentar, agora, fuso, offset, motorista = false }:
  { clima?: Clima; erro: string | null; carregando: boolean; tentar: () => void; agora: Hora; fuso: string; offset: number | null; motorista?: boolean }) {
  const nav = useNavigate()
  const noite = agora.hora >= 18
  const [escolhido, setEscolhido] = useState<'hoje' | 'amanha' | null>(null)
  const dia = escolhido ?? (noite ? 'amanha' : 'hoje')

  if (!clima && carregando) {
    return (
      <Cartao className="p-5" aria-busy="true">
        <CabecalhoClima titulo="Tempo" />
        <div className="mt-4 flex items-center gap-3"><Esqueleto className="h-10 w-20" /><Esqueleto className="h-9 w-9 rounded-full" /></div>
        <Esqueleto className="mt-4 h-12 w-full" />
        <Esqueleto className="mt-4 h-16 w-full" />
      </Cartao>
    )
  }
  if (!clima) {
    return (
      <Cartao className="p-5">
        <CabecalhoClima titulo="Tempo" />
        <ErroCarregar compacto className="mt-3" titulo="Sem previsão do tempo" erro={erro} tentar={tentar} />
      </Cartao>
    )
  }
  if (!clima.cidade) {
    return (
      <Cartao className="p-5">
        <CabecalhoClima titulo="Previsão do tempo" />
        <p className="mt-2 text-[13px] leading-5 text-texto2">{motorista ? 'Escolha a cidade onde você roda para ver a chance de chuva hora a hora, com os horários de pico de corrida.' : 'Escolha a sua cidade para ver a chance de chuva hora a hora e os próximos 7 dias.'}</p>
        <Botao tam="sm" className="mt-3" icone={MapPin} onClick={() => nav(LINK_CIDADE)}>Escolher cidade</Botao>
      </Cartao>
    )
  }

  const horas = Array.isArray(clima.horas) ? clima.horas : []
  const dias = Array.isArray(clima.dias) ? clima.dias : []
  const hojeDia = dias[0]
  const atual = clima.atual
  const IconeAtual = iconeClima(atual?.icone)
  const quando = clima.atualizado_em ? horaNoFuso(clima.atualizado_em * 1000, fuso, offset).hhmm : null
  // frase útil só com chuva que conta num pico que ainda não passou
  const frases = (motorista ? PICOS : DIA_TODO).map((p) => chuvaNaJanela(horas, 'hoje', p.de, p.ate, agora.hora)).filter((j): j is ChuvaJanela => !!j).map((j) => fraseChuva(j, false, motorista))
  // à noite: amanhã cedo é quando ele decide se acorda cedo
  const cedo = horas.filter((x) => x.dia === 'amanha' && x.hora >= 6 && x.hora < 9)
  const chuvaCedo = chuvaNaJanela(horas, 'amanha', 6, 9)

  return (
    <Cartao className="p-5">
      <CabecalhoClima titulo={`Tempo em ${clima.cidade.nome}`} />
      <div className="mt-1 flex min-h-[22px] items-center">
        {clima.desatualizado
          ? <Selo cor="amarelo" icone={WifiOff} titulo="O app tenta de novo sozinho">sem internet: previsão das {quando ?? '–'}</Selo>
          : <span className="text-[12px] text-texto3">{quando ? `atualizado às ${quando}` : 'Open-Meteo'}{clima.cidade.admin1 ? ` · ${clima.cidade.admin1}` : ''}</span>}
      </div>

      {/* agora */}
      {atual ? (
        <div className="mt-3 flex items-center gap-3">
          <span className="num font-titulo text-[40px] font-extrabold leading-none tracking-[-0.05em] text-texto">{graus(atual.temperatura)}</span>
          <IconeAtual className="h-9 w-9 shrink-0 text-texto2" strokeWidth={1.75} aria-hidden />
          <span className="min-w-0">
            <span className="block text-[14px] font-medium leading-5 text-texto">{atual.descricao}</span>
            {hojeDia && <span className="num block text-[12px] leading-4 text-texto3">máx {graus(hojeDia.max)} · mín {graus(hojeDia.min)}</span>}
          </span>
        </div>
      ) : (
        <p className="mt-3 text-[13px] text-texto2">Sem a temperatura de agora.</p>
      )}

      {frases.length > 0 && (
        <div className="mt-3 flex gap-2.5 rounded-xl border border-info/25 bg-info/[0.06] px-3 py-2.5">
          <CloudRain className="mt-0.5 h-4 w-4 shrink-0 text-info" aria-hidden />
          <div className="space-y-1 text-[13px] leading-5 text-texto">{frases.map((f) => <p key={f}>{f}</p>)}</div>
        </div>
      )}

      {noite && motorista && cedo.length > 0 && <AmanhaCedo horas={cedo} chuva={chuvaCedo} motorista={motorista} />}

      {/* chuva hora a hora */}
      <div className="mt-4 border-t border-linha pt-3.5">
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-[13px] font-semibold text-texto">Chuva hora a hora</h3>
          <Segmentado tam="sm" valor={dia} mudar={setEscolhido} opcoes={[{ valor: 'hoje', rotulo: 'Hoje' }, { valor: 'amanha', rotulo: 'Amanhã' }]} />
        </div>
        <FaixaChuva horas={horas.filter((x) => x.dia === dia)} agora={dia === 'hoje' ? agora.hora : -1} dia={dia} motorista={motorista} />
      </div>

      {/* 7 dias */}
      {dias.length > 0 && (
        <div className="mt-4 border-t border-linha pt-3.5">
          <h3 className="sr-only">Próximos 7 dias</h3>
          <ul className="grid grid-cols-7 text-center">
            {dias.slice(0, 7).map((d, i) => {
              const Icone = iconeClima(d.icone)
              const muita = (d.chance ?? 0) >= 60
              return (
                <li key={d.data} title={`${d.descricao}${d.mm ? ` · ${milimetros(d.mm)}` : ''}`} className="min-w-0">
                  <span className="block text-[12px] font-medium text-texto2">{i === 0 ? 'Hoje' : d.dia_semana}</span>
                  <Icone className="mx-auto my-1.5 h-5 w-5 text-texto2" strokeWidth={1.75} aria-label={d.descricao} />
                  <span className="num block font-titulo text-[15px] font-bold leading-5 tracking-[-0.03em] text-texto">{graus(d.max)}</span>
                  <span className="num block font-titulo text-[13px] font-semibold leading-5 tracking-[-0.02em] text-texto3">{graus(d.min)}</span>
                  <span className={cx('num mt-0.5 flex items-center justify-center gap-px font-sans text-[11px] font-semibold leading-4', muita ? 'text-info' : 'text-texto3')}
                    aria-label={d.chance == null ? 'chance de chuva desconhecida' : `${d.chance}% de chance de chuva`}>
                    <Droplet className="h-2.5 w-2.5 shrink-0" aria-hidden />{d.chance == null ? '–' : `${d.chance}%`}
                  </span>
                </li>
              )
            })}
          </ul>
        </div>
      )}

      <div className="mt-3 flex items-center justify-between gap-2 text-[12px] text-texto3">
        <span>Dados: Open-Meteo</span>
        <Link to={LINK_CIDADE} className="-my-1.5 -mr-2 inline-flex h-8 items-center rounded-lg px-2 font-medium text-texto2 hover:bg-painel2 hover:text-texto">Trocar cidade</Link>
      </div>
    </Cartao>
  )
}

/** À noite: a previsão de amanhã das 6 às 9 h. */
function AmanhaCedo({ horas, chuva, motorista = false }: { horas: HoraClima[]; chuva: ChuvaJanela | null; motorista?: boolean }) {
  const temps = horas.map((x) => x.temperatura).filter((t): t is number => t != null)
  const chance = Math.max(0, ...horas.map((x) => x.chance ?? 0))
  const mm = horas.reduce((s, x) => s + (x.mm ?? 0), 0)
  const pior = [...horas].sort((a, b) => (b.chance ?? 0) - (a.chance ?? 0))[0]
  const Icone = iconeClima(pior?.icone)
  return (
    <div className="mt-3 rounded-xl border border-linha2 bg-painel2 px-3.5 py-3">
      <div className="flex items-center gap-2 text-[13px] font-semibold text-texto"><AlarmClock className="h-4 w-4 text-texto2" aria-hidden />Amanhã cedo · 6–9 h</div>
      <div className="mt-1.5 flex items-center gap-2.5">
        <Icone className="h-6 w-6 shrink-0 text-texto2" strokeWidth={1.75} aria-hidden />
        {temps.length > 0 && <span className="num font-titulo text-[20px] font-bold leading-none tracking-[-0.03em]">{graus(Math.min(...temps))}–{graus(Math.max(...temps))}</span>}
        <span className={cx('num inline-flex items-center gap-1 text-[13px]', chuva ? 'font-medium text-info' : 'text-texto2')}>
          <Droplet className="h-3.5 w-3.5" aria-hidden />{chance}%{mm >= 0.1 ? ` · ${milimetros(mm)}` : ''}
        </span>
      </div>
      <p className="mt-1.5 text-[13px] leading-5 text-texto2">{chuva ? fraseChuva(chuva, true, motorista) : 'Sem chuva prevista nesse horário.'}</p>
    </div>
  )
}

/** Barras da chance de chuva por hora. Os horários de pico de CORRIDA (não de chuva) são faixas pintadas atrás das
 *  barras, com legenda; marcas fixas no eixo (0h, 6h, 12h, 18h, 23h). Grade de 24 colunas para tudo ficar alinhado. */
function FaixaChuva({ horas, agora, dia, motorista = false }: { horas: HoraClima[]; agora: number; dia: 'hoje' | 'amanha'; motorista?: boolean }) {
  const porHora = new Map(horas.map((x) => [x.hora, x]))
  if (!horas.length) return <p className="mt-3 text-[13px] text-texto2">Sem a previsão por hora {dia === 'hoje' ? 'de hoje' : 'de amanhã'}.</p>
  const maior = [...horas].sort((a, b) => (b.chance ?? 0) - (a.chance ?? 0) || (b.mm ?? 0) - (a.mm ?? 0))[0]
  const mmDia = horas.reduce((s, x) => s + (x.mm ?? 0), 0)
  const resumo = maior && (maior.chance ?? 0) > 0
    ? `Maior chance: ${maior.chance}% às ${maior.hora}h${mmDia >= 0.1 ? ` · ${milimetros(mmDia)} no dia` : ''}`
    : 'Sem chuva prevista'
  const grade = { gridTemplateColumns: 'repeat(24, minmax(0, 1fr))' }
  const MARCAS = [0, 6, 12, 18, 23]
  return (
    <div className="mt-3">
      <div className="relative">
        {/* faixas de pico de corrida, atrás das barras (só no tipo Motorista de app) */}
        <div className="absolute -inset-y-1 inset-x-0 grid gap-[2px]" style={grade} aria-hidden>
          {motorista && PICOS.map((p) => (
            <span key={p.de} className="rounded-[4px] bg-texto/[0.09] shadow-[inset_0_0_0_1px_rgb(var(--texto3)/0.35)]"
              style={{ gridColumn: `${p.de + 1} / ${p.ate + 1}`, gridRow: 1 }} />
          ))}
        </div>
        <div role="img" aria-label={`Chance de chuva ${dia === 'hoje' ? 'hoje' : 'amanhã'}, hora a hora. ${resumo}.${motorista ? ' Pico de corrida: 6 às 9 h e 17 às 20 h.' : ''}`}
          className="relative grid h-12 gap-[2px]" style={grade}>
          {Array.from({ length: 24 }, (_, h) => {
            const x = porHora.get(h)
            const chance = x?.chance ?? 0
            const passou = agora >= 0 && h < agora
            const cor = x && chuvaQueConta(x) ? 'bg-info' : chance >= 30 ? 'bg-info/50' : 'bg-texto3/40'
            return (
              <div key={h} title={`${h === agora ? 'Agora · ' : ''}${x ? `${h}h: ${chance}% de chuva${x.mm ? ` · ${milimetros(x.mm)}` : ''} · ${graus(x.temperatura)}` : `${h}h: sem dado`}${motorista && ehPico(h) ? ' · pico de corrida' : ''}`}
                className={cx('flex items-end', passou && 'opacity-40')}>
                <div className={cx('w-full rounded-[2px]', cor)} style={{ height: `${Math.max(6, chance)}%` }} />
              </div>
            )
          })}
        </div>
      </div>
      {/* "agora" (só hoje): pontinho embaixo da hora atual */}
      <div className="mt-1.5 grid h-1.5 gap-[2px]" style={grade} aria-hidden>
        {agora >= 0 && <span className="h-1.5 w-1.5 justify-self-center rounded-full bg-texto" style={{ gridColumn: agora + 1 }} title="Agora" />}
      </div>
      <div className="mt-0.5 grid gap-[2px]" style={grade} aria-hidden>
        {MARCAS.map((h) => (
          <span key={h} className={cx('num whitespace-nowrap text-[12px] leading-4 text-texto3', h === 0 ? 'justify-self-start' : h === 23 ? 'justify-self-end' : 'justify-self-center')}
            style={{ gridColumn: h + 1, gridRow: 1 }}>{h}h</span>
        ))}
      </div>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[12px] leading-4">
        <span className="text-texto2">{resumo}</span>
        {motorista && <span className="inline-flex items-center gap-1.5 text-texto3">
          <span className="h-2.5 w-4 rounded-[3px] bg-texto/[0.09] shadow-[inset_0_0_0_1px_rgb(var(--texto3)/0.35)]" aria-hidden />pico de corrida
        </span>}
      </div>
    </div>
  )
}

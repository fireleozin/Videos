// Os avisos do editor: uma faixa fina acima da prévia (sempre uma só, a mais importante), o selo das proteções e a tela de
// projeto que não existe mais.
import { porcento } from '../../lib/destaq/porcento'
import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { AlertTriangle, CheckCircle2, CloudOff, EyeOff, FileSearch, FolderSearch, Loader2, RotateCcw, Settings, ShieldCheck, VolumeX, X } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useNavigate, useParams } from 'react-router-dom'
import { ErroApi, api } from '../../api/client'
import { apiDestaq } from '../../api/destaq'
import type { Preparo, PreparoVideo, VideoProj } from '../../api/tiposDestaq'
import { useToast } from '../../components/Toast'
import { Botao, BotaoIcone, Vazio } from '../../components/ui'
import { cx, plural } from '../../lib/formato'
import { AtalhosAjuda } from './AtalhosAjuda'
import { Balao } from './Balao'
import { useEditor } from './editor'
import { ehVideo, useEscolherVideos } from './escolherVideos'

// ------------------------------------------------------------------ andamento de verdade
const acabou = (e?: string) => !e || ['ok', 'sem_fala', 'desligada', 'erro'].includes(e)
const feito = (p: { estado: string; ate_s?: number; partes?: { ate: number }[] } | undefined, dur: number): number =>
  acabou(p?.estado) ? 1 : Math.min(1, Math.max(p?.ate_s ?? 0, ...(p?.partes ?? []).map((x) => x.ate)) / Math.max(dur, 0.1))
/** quanto já foi, com cada vídeo pesando pela duração */
function andamento(videos: VideoProj[], preparo: Preparo, parte: (p: PreparoVideo) => Parameters<typeof feito>[0]): number {
  const total = videos.reduce((t, v) => t + v.dur, 0) || 1
  return videos.reduce((t, v) => t + v.dur * (preparo[v.id] ? feito(parte(preparo[v.id]), v.dur) : 0), 0) / total
}
export function resumoPreparo(videos: VideoProj[], preparo: Preparo) {
  const vs = videos.filter((v) => !v.sumiu && preparo[v.id])
  const base = andamento(vs, preparo, (p) => p.base), fala = andamento(vs, preparo, (p) => p.fala)
  const vez = (parte: (p: PreparoVideo) => string | undefined) => {
    const k = vs.findIndex((v) => parte(preparo[v.id]) === 'fazendo')
    return k >= 0 ? k : vs.findIndex((v) => !acabou(parte(preparo[v.id])))
  }
  return { base, fala, n: vs.length, trazendo: vs.findIndex((v) => preparo[v.id].arquivo === 'fazendo'), ouvindo: vez((p) => p.fala.estado), preparando: vez((p) => p.base.estado) }
}

/** Tempo que falta, medido pelo ritmo desde que a tela abriu. Só fala depois de ter visto andar um pouco. */
function useFalta(fracao: number, trabalhando: boolean): string {
  const comeco = useRef<{ t: number; f: number } | null>(null)
  if (!trabalhando) { comeco.current = null; return '' }
  const agora = Date.now() / 1000
  if (!comeco.current || fracao < comeco.current.f) comeco.current = { t: agora, f: fracao }
  const andou = fracao - comeco.current.f, passou = agora - comeco.current.t
  if (passou < 8 || andou < 0.02) return ''
  const s = ((1 - fracao) * passou) / andou
  const m = Math.max(1, Math.round(s / 60))
  return s < 50 ? 'falta menos de 1 min' : m === 1 ? 'falta 1 min' : `faltam uns ${m} min`
}

// ------------------------------------------------------------------ faixa
interface Recado { chave: string; icone: LucideIcon; gira?: boolean; cor: string; fundo: string; texto: ReactNode; ler: string; ao_lado?: string; acao?: ReactNode; barra?: number; sai?: boolean }
const FUNDO = { alerta: 'border-atencao/30 bg-atencao/[0.09]', erro: 'border-erro/30 bg-erro/[0.08]', calma: 'border-linha bg-painel', ok: 'border-sucesso/25 bg-sucesso/[0.08]' }

/** "Mostrar onde está": acha o arquivo e religa o projeto a ele. */
export function BotaoReligar({ video, className }: { video: VideoProj; className?: string }) {
  const { id, controle, largura } = useEditor()
  const toast = useToast()
  const { escolher, abrindo, elemento } = useEscolherVideos(true)
  const [levando, setLevando] = useState<number | null>(null)
  async function achar() {
    try {
      const { doPc, soltos } = await escolher()
      let caminho = doPc[0]?.caminho
      if (!caminho && soltos[0]) {
        if (!ehVideo(soltos[0])) { toast.erro(`"${soltos[0].name}" não é um vídeo.`); return }
        setLevando(0)
        caminho = (await api.enviarVideo(soltos[0], setLevando).promessa).caminho
      }
      if (!caminho) return
      setLevando((x) => x ?? 1)
      await apiDestaq.religar(id, video.id, caminho)
      await controle.consultar()
      toast.ok('Achei o vídeo. O projeto continua de onde parou.')
    } catch (e) { toast.erro(e) } finally { setLevando(null) }
  }
  return <><Botao tam="sm" icone={FolderSearch} carregando={abrindo || levando !== null} className={cx(largura === 'celular' && '!h-11', className)} onClick={achar}>
    {levando !== null && levando < 1 ? `Copiando ${Math.round(levando * 100)}%` : 'Mostrar onde está'}</Botao>{elemento}</>
}

function TentarPrevia({ videos }: { videos: string[] }) {
  const { id, controle, largura } = useEditor()
  const toast = useToast()
  const [indo, setIndo] = useState(false)
  return <Botao tam="sm" icone={RotateCcw} carregando={indo} className={largura === 'celular' ? '!h-11' : undefined} onClick={async () => {
    setIndo(true)
    try { for (const v of videos) await apiDestaq.prepararDeNovo(id, v); await controle.consultar() } catch (e) { toast.erro(e) } finally { setIndo(false) }
  }}>Tentar de novo</Botao>
}

export function FaixaEstado() {
  const { projeto, preparo, salvar, ocupado, discoCheio, pendentes, largura, controle } = useEditor()
  const [fechados, setFechados] = useState<string[]>([])
  const [ficouPronta, setPronta] = useState(false)
  const r = resumoPreparo(projeto.videos, preparo)
  const comPreparo = r.n > 0
  const trabalhando = comPreparo && (r.base < 1 || r.fala < 1 || r.trazendo >= 0)
  const falta = useFalta((r.base + r.fala) / 2, trabalhando && r.trazendo < 0)
  const comErro = projeto.videos.filter((v) => !v.sumiu && preparo[v.id]?.base.estado === 'erro')

  // "Prévia pronta" só para quem viu a espera, e some sozinha
  const viu = useRef(false)
  useEffect(() => {
    if (trabalhando) { viu.current = true; return }
    if (!viu.current || !comPreparo || comErro.length) return
    viu.current = false
    setPronta(true)
    const t = setTimeout(() => setPronta(false), 7000)
    return () => clearTimeout(t)
  }, [trabalhando, comPreparo, comErro.length])

  const sumidos = projeto.videos.filter((v) => v.sumiu || preparo[v.id]?.arquivo === 'sumiu')
  const nome = (v: VideoProj) => <span className="font-medium text-texto">{v.nome}</span>
  let x: Recado | null = null
  if (sumidos.length) {
    const v = sumidos[0]
    x = { chave: `sumiu:${v.id}`, icone: FileSearch, cor: 'text-atencao', fundo: FUNDO.alerta, texto: <>O vídeo {nome(v)} mudou de lugar.{sumidos.length > 1 && ` (e mais ${sumidos.length - 1})`}</>,
      ler: `O vídeo ${v.nome} mudou de lugar.`, acao: <BotaoReligar key={v.id} video={v} /> }
  } else if (salvar === 'erro') {
    const t = `Uma mudança não entrou: o app teve um problema. ${pendentes > 1 ? `As suas ${pendentes} mudanças estão guardadas aqui.` : 'Ela está guardada aqui.'}`
    const alto = largura === 'celular' ? '!h-11' : undefined
    x = { chave: 'naoentrou', icone: AlertTriangle, cor: 'text-erro', fundo: FUNDO.erro, texto: largura === 'celular' ? 'Uma mudança não entrou.' : t, ler: t,
      acao: <span className="flex shrink-0 gap-1.5"><Botao tam="sm" icone={RotateCcw} className={alto} onClick={() => controle.tentarDeNovo()}>Tentar de novo</Botao>
        <Botao tam="sm" variante="fantasma" className={alto} title="Tira só a mudança que não entrou" onClick={() => controle.desistirDaPrimeira()}>{largura === 'celular' ? 'Desistir' : 'Desistir dela'}</Botao></span> }
  } else if (salvar === 'esperando_app' && discoCheio !== null) {
    const disco = `O disco${discoCheio ? ` ${discoCheio}` : ''} encheu.`
    const t = `${disco} ${pendentes > 1 ? `Suas últimas ${pendentes} mudanças ainda não foram salvas.` : 'Sua última mudança ainda não foi salva.'} Libere espaço e tente de novo.`
    x = { chave: 'disco', icone: AlertTriangle, cor: 'text-erro', fundo: FUNDO.erro, texto: largura === 'celular' ? `${disco} Libere espaço.` : t, ler: t,
      acao: <Botao tam="sm" icone={RotateCcw} className={largura === 'celular' ? '!h-11' : undefined} onClick={() => controle.tentarDeNovo()}>Tentar de novo</Botao> }
  } else if (salvar === 'esperando_app' && ocupado) {
    x = { chave: 'ocupado', icone: Loader2, gira: true, cor: 'text-atencao', fundo: FUNDO.alerta, texto: ocupado, ler: ocupado }
  } else if (salvar === 'esperando_app') {
    const t = pendentes ? `${plural(pendentes, 'mudança guardada. Entra', 'mudanças guardadas. Entram')} quando o app abrir.` : 'Sem conexão com o app. O que você fizer fica guardado aqui.'
    x = { chave: 'fechado', icone: CloudOff, cor: 'text-atencao', fundo: FUNDO.alerta, texto: t, ler: t }
  } else if (comErro.length && !fechados.includes('erro')) {
    const t = `Não consegui preparar a prévia${projeto.videos.length > 1 ? ` de ${comErro.length > 1 ? `${comErro.length} vídeos` : comErro[0].nome}` : ''}.`
    x = { chave: 'erro', icone: AlertTriangle, cor: 'text-erro', fundo: FUNDO.erro, texto: largura === 'celular' ? 'A prévia falhou, mas dá para continuar.' : <><span className="font-medium text-texto">{t}</span> Dá para continuar pedindo e gerar o vídeo.</>, ler: t,
      acao: <TentarPrevia videos={comErro.map((v) => v.id)} />, sai: true }
  } else if (trabalhando && !fechados.includes('preparando')) {
    const de = (k: number) => (r.n > 1 ? `o vídeo ${k + 1} de ${r.n}` : 'o vídeo')
    const pct = porcento
    const ouvindo = r.fala < 1 ? `Ouvindo ${de(r.ouvindo)}` : ''
    const [frase, barra] = r.trazendo >= 0 ? [`Buscando ${de(r.trazendo)}.`, undefined]
      : r.base < 1 ? [`Preparando a prévia: ${pct(r.base)}%.`, r.base] : [`${ouvindo}: ${pct(r.fala)}%.`, r.fala]
    x = { chave: 'preparando', icone: Loader2, gira: true, cor: 'text-texto2', fundo: FUNDO.calma, ler: r.trazendo >= 0 ? frase : 'Preparando a prévia. Já dá para pedir no chat.',
      texto: <><span className="num font-medium text-texto">{frase}</span>{largura === 'celular' ? '' : ' Já dá para pedir no chat.'}</>, barra,
      ao_lado: [r.base < 1 && r.trazendo < 0 ? ouvindo : '', falta].filter(Boolean).join(' · '), sai: true }
  } else if (ficouPronta) {
    x = { chave: 'pronta', icone: CheckCircle2, cor: 'text-sucesso', fundo: FUNDO.ok, texto: 'Prévia pronta.', ler: 'Prévia pronta.', sai: true }
  }

  const celular = largura === 'celular'
  return (
    <>
      <span className="sr-only" role={x && x.fundo !== FUNDO.calma ? 'alert' : 'status'}>{x?.ler ?? ''}</span>
      {x && (
        <div data-faixa={x.chave.split(':')[0]} className={cx('relative flex shrink-0 items-center gap-2.5 border-b px-3 py-1 text-[13px] leading-[18px] text-texto2', celular ? 'min-h-11' : 'min-h-10', x.fundo)}>
          <x.icone className={cx('h-4 w-4 shrink-0', x.cor, x.gira && 'motion-safe:animate-spin')} aria-hidden />
          <p className="line-clamp-3 min-w-0 flex-1 [overflow-wrap:anywhere]" title={x.ler}>{x.texto}</p>
          {x.ao_lado && <span className="num hidden shrink-0 text-[12px] text-texto2 min-[1280px]:inline">{x.ao_lado}</span>}
          {x.acao}
          {x.sai && <BotaoIcone icone={X} rotulo="Fechar aviso" className={cx('border border-linha/70', celular && '!h-11 !w-11')} onClick={() => (x!.chave === 'pronta' ? setPronta(false) : setFechados((l) => [...l, x!.chave]))} />}
          {x.barra !== undefined && <span className="absolute inset-x-0 -bottom-px h-[2px] bg-painel3" aria-hidden><span className="block h-full bg-primario transition-[width] duration-700" style={{ width: `${x.barra * 100}%` }} /></span>}
        </div>
      )}
      <AtalhosAjuda />
    </>
  )
}

// ------------------------------------------------------------------ proteções
const PROTECAO: Record<string, { curto: string; nome: string; oque: string; icone: LucideIcon }> = {
  placa: { curto: 'placa', nome: 'Placa borrada', oque: 'Toda placa de carro sai borrada no vídeo pronto, desde o primeiro quadro.', icone: EyeOff },
  bipe: { curto: 'bipe', nome: 'Bipe no palavrão', oque: 'O palavrão ganha um "pi", e a legenda sai disfarçada.', icone: VolumeX },
  dados: { curto: 'dados', nome: 'Dados pessoais escondidos', oque: 'Nome, telefone e endereço de outras pessoas não aparecem.', icone: ShieldCheck },
}
const juntar = (l: string[]) => (l.length > 1 ? `${l.slice(0, -1).join(', ')} e ${l[l.length - 1]}` : l[0] ?? '')

/** O que o canal protege neste vídeo. Mostra só o que está ligado. */
export function SeloProtecoes() {
  const { protecoes, projeto, largura } = useEditor()
  const nav = useNavigate()
  const ancora = useRef<HTMLSpanElement>(null)
  const [aberto, setAberto] = useState(false)
  const l = protecoes.filter((p) => p.ligada).map((p) => PROTECAO[p.id] ?? { curto: p.id, nome: p.id, oque: '', icone: ShieldCheck })
  if (!l.length) return null
  const curto = juntar(l.map((p) => p.curto))
  const alto = largura === 'celular' ? '!h-11' : undefined
  return (
    <span ref={ancora} className="inline-flex shrink-0" data-protecoes>
      <Botao variante="fantasma" tam="sm" icone={ShieldCheck} className={cx(alto, largura === 'celular' && 'w-11')} aria-expanded={aberto} aria-label={`Proteções ligadas: ${juntar(l.map((p) => p.nome.toLowerCase()))}`}
        title="Proteções ligadas neste vídeo" onMouseDown={(e) => e.preventDefault()} onClick={() => setAberto(!aberto)}>
        {/* no celular só cabe o escudo; o nome está no toque e para quem ouve a tela */}
        {largura === 'celular' ? null : l.length === 1 ? l[0].nome : curto[0].toUpperCase() + curto.slice(1)}
      </Botao>
      {aberto && (
        <Balao ancora={ancora} fechar={() => setAberto(false)} rotulo="Proteções ligadas" largura={330}>
          <h3 className="text-[14px] font-semibold text-texto">{l.length === 1 ? 'Proteção ligada' : 'Proteções ligadas'}</h3>
          <ul className="mt-3 space-y-3">
            {l.map((p) => (
              <li key={p.nome} className="flex gap-2.5">
                <p.icone className="mt-0.5 h-4 w-4 shrink-0 text-sucesso" aria-hidden />
                <span className="min-w-0"><span className="block text-[13px] font-medium text-texto">{p.nome}</span><span className="block text-[13px] leading-[18px] text-texto2">{p.oque}</span></span>
              </li>
            ))}
          </ul>
          <div className="mt-4 border-t border-linha pt-3">
            <p className="text-[13px] leading-[18px] text-texto2">Para mudar: Configurações, Canal, Privacidade.</p>
            <Botao tam="sm" icone={Settings} className={cx('mt-2.5', alto)} onClick={() => nav(`/configuracoes?aba=canal${projeto.canal ? `&canal=${encodeURIComponent(projeto.canal)}` : ''}#privacidade`)}>Abrir Privacidade</Botao>
          </div>
        </Balao>
      )}
    </span>
  )
}

/** Apagado (em outra janela, por exemplo): dá para tirar da lixeira daqui mesmo. */
export function TelaSumiu({ reabrir }: { reabrir: () => void }) {
  const nav = useNavigate(), toast = useToast(), { id = '' } = useParams()
  const [indo, setIndo] = useState(false)
  const [naLixeira, setNaLixeira] = useState(true)
  async function restaurar() {
    setIndo(true)
    try { await apiDestaq.restaurar(id); reabrir() } catch (e) {
      if (e instanceof ErroApi && e.status === 404) setNaLixeira(false); else toast.erro(e)
    } finally { setIndo(false) }
  }
  return (
    <TelaCheia icone={FileSearch} titulo="Este projeto não existe mais" acao={<>
      {naLixeira && <Botao variante="primario" tam="lg" icone={RotateCcw} carregando={indo} onClick={() => void restaurar()}>Restaurar o projeto</Botao>}
      <Botao variante={naLixeira ? 'secundario' : 'primario'} tam="lg" onClick={() => nav('/destaq-cut')}>Ver meus projetos</Botao>
    </>}>{naLixeira ? 'Ele pode ter sido apagado em outra janela. Projeto apagado fica 30 dias na lixeira. Os vídeos originais continuam no lugar deles.'
      : 'Ele também não está mais na lixeira. Os vídeos originais continuam no lugar deles.'}</TelaCheia>
  )
}

/** O projeto não abriu. App fechado: diz o que fazer, conta o que está guardado e abre sozinho quando ele voltar. */
export function TelaNaoAbriu({ erro, fechado, guardadas: n, tentar }: { erro: string; fechado: boolean; guardadas: number; tentar: () => void }) {
  const nav = useNavigate()
  const vez = useRef(tentar)
  vez.current = tentar
  useEffect(() => {
    if (!fechado) return
    let vivo = true, t: ReturnType<typeof setTimeout>
    const olhar = () => { t = setTimeout(() => void apiDestaq.listar().then(() => { if (vivo) vez.current() }, () => { if (vivo) olhar() }), 3000) }
    olhar()
    return () => { vivo = false; clearTimeout(t) }
  }, [fechado])
  return (
    <TelaCheia icone={fechado ? CloudOff : AlertTriangle} titulo="Não consegui abrir este projeto" acao={<>
      <Botao variante="primario" tam="lg" icone={RotateCcw} onClick={tentar}>Tentar de novo</Botao>
      <Botao tam="lg" onClick={() => nav('/destaq-cut')}>Ver meus projetos</Botao>
    </>}>{fechado ? 'O app está fechado. Abra pelo atalho Destaq e o projeto volta sozinho.' : erro}
      {n > 0 && <span className="mt-2 block font-medium text-texto">{n === 1 ? 'A mudança que você fez está guardada e entra sozinha.' : `As ${n} mudanças que você fez estão guardadas e entram sozinhas.`}</span>}
    </TelaCheia>
  )
}
const TelaCheia = ({ icone, titulo, children, acao }: { icone: LucideIcon; titulo: string; children: ReactNode; acao: ReactNode }) => (
  <div role="alert" className="flex h-full items-center justify-center p-4">
    <Vazio icone={icone} titulo={titulo} className="w-full max-w-[520px]" texto={children} acao={<div className="flex flex-wrap justify-center gap-2">{acao}</div>} />
  </div>
)

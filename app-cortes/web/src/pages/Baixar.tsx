import { useEffect, useState, useRef } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AlertTriangle, AudioLines, LogIn, Clapperboard, ClipboardPaste, FolderOpen, HardDrive, Download as IconeDownload, Film, Layers, Link2, Loader2, Scissors, ShieldAlert, Trash2, Wand2, X } from 'lucide-react'
import { api } from '../api/client'
import { apiContas } from '../api/contas'
import type { ConsultaLink, Download, FormatoBaixar } from '../api/types'
import { useTrilha } from '../components/Layout'
import { Miniatura } from '../components/Midia'
import { BarraTocador, BotaoTocar, usePararAoSair } from '../components/Musica'
import { abrirContas } from '../components/EntrarContas'
import { useToast } from '../components/Toast'
import { Aviso, Barra, Botao, BotaoIcone, Cartao, Esqueleto, Pagina, Segmentado, Selecao, TituloSecao, Vazio } from '../components/ui'
import { useApp } from '../lib/contexto'
import { BotaoAbrirPasta } from '../components/AbrirPasta'
import { cx, mmss, relativo } from '../lib/formato'
import { useDados } from '../lib/hooks'
import { PLATAFORMA, detectarPlataforma } from '../lib/plataforma'
import { usePalco } from '../lib/tema'

function gb(b: number) {
  return b >= 1024 ** 3 ? `${(b / 1024 ** 3).toFixed(1).replace('.', ',')} GB` : `${Math.round(b / 1024 ** 2)} MB`
}

const pastaDe = (c: string) => c.replace(/[\\/][^\\/]*$/, '')

/** O que levar para o Estúdio: os arquivos baixados e, se todos estão na mesma pasta, a pasta (o Estúdio lista a
 *  pasta inteira e já deixa marcados só os arquivos deste download). */
export function paraOEstudio(d: Download): { arquivos: string[]; pasta?: string } {
  const arquivos = d.arquivos?.length ? d.arquivos : d.arquivo ? [d.arquivo] : []
  const pastas = new Set(arquivos.map((a) => pastaDe(a).toLowerCase()))
  return { arquivos, pasta: pastas.size === 1 && arquivos.length ? pastaDe(arquivos[0]) : undefined }
}

/** a lista de quando o app não sabe o que o link tem */
const QUALIDADES = ['melhor', '1440p', '1080p', '720p', '480p', '360p']
const AVISO_SEM_LISTA = {
  sem_info: 'Não deu para ver as qualidades deste link: vem a maior até a escolhida.',
  playlist: 'Este link é uma lista: vêm todos os vídeos dela.',
  login: 'Este site só mostra o vídeo a quem tem conta.',
  login_recusado: 'O site recusou o login usado. Entre de novo na sua conta e tente outra vez.',
  indisponivel: 'Este vídeo parece ter sido removido ou é privado.',
}
const rotuloQualidade = (q: string) => (q === '2160p' ? '4K (2160p)' : q === '1080p' ? '1080p (recomendado)' : q)

export default function Baixar() {
  useTrilha([{ rotulo: 'Criar' }, { rotulo: 'Baixar mídia' }])
  usePararAoSair()
  const nav = useNavigate()
  const toast = useToast()
  const palco = usePalco()
  const { atualizarAtividade } = useApp()
  const [url, setUrl] = useState('')
  const [qualidade, setQualidade] = useState('1080p')
  const [formato, setFormato] = useState<'video' | 'audio'>('video')
  const [tipoAudio, setTipoAudio] = useState<Exclude<FormatoBaixar, 'mp4'>>('mp3')
  /** 1.7.9: as qualidades que ESTE link tem; undefined = ainda vendo */
  const [consulta, setConsulta] = useState<{ url: string; r?: ConsultaLink } | null>(null)
  const [enviando, setEnviando] = useState<'nada' | 'cortes' | 'edicao' | null>(null)
  const [acao, setAcao] = useState<'nada' | 'cortes' | 'edicao'>('nada')
  const { dados: contas, setDados: setContas } = useDados(apiContas.listar)
  const { dados, carregando, setDados, recarregar } = useDados(api.downloads, [],
    (d) => (d?.some((x) => x.estado === 'baixando' || x.estado === 'na_fila') ? 1500 : 10000))
  const [pasta, setPasta] = useState('')
  const [diasLimpeza, setDiasLimpeza] = useState(3)
  const [escolhendo, setEscolhendo] = useState(false)
  useEffect(() => {
    api.config().then((c) => { setPasta(c.pasta_downloads ?? ''); setDiasLimpeza(c.limpeza_dias) }).catch(() => {})
  }, [])
  const plataforma = detectarPlataforma(url)
  // o Drive entrega o arquivo como está lá: não há o que converter
  const som = formato === 'audio' && plataforma !== 'drive'
  const link = url.trim()
  const [olhar, setOlhar] = useState(0)          // entrou na conta: olha o mesmo link outra vez
  const inteiro = /^https?:\/\/[^/]+\.[^/]{2,}\/\S+/i.test(link)      // link pela metade não é consultado
  useEffect(() => {
    if (!inteiro || plataforma === 'drive') { setConsulta(null); return }
    let vivo = true
    const t = setTimeout(() => {
      setConsulta({ url: link })
      const usar = (r: ConsultaLink) => { if (vivo) setConsulta({ url: link, r }) }
      api.consultarLink(link).then(usar).catch(() => usar({ titulo: null, duracao: null, opcoes: [] }))
    }, 700)
    return () => { vivo = false; clearTimeout(t) }
  }, [link, inteiro, plataforma, olhar])
  const doLink = consulta?.url === link ? consulta : null
  const vendo = !!doLink && !doLink.r
  const opcoes = doLink?.r?.opcoes.length ? doLink.r.opcoes : null
  // a escolha é um teto: vale a maior que o vídeo tem até ela (ou a menor de todas)
  const lado = (q: string) => (q === 'melhor' ? 9999 : parseInt(q, 10))
  const escolhida = opcoes ? (opcoes.find((o) => lado(o.nome ?? o.qualidade) <= lado(qualidade)) ?? opcoes[opcoes.length - 1]).qualidade
    : QUALIDADES.includes(qualidade) ? qualidade : lado(qualidade) > 1440 ? 'melhor' : '1080p'
  const pesado = lado(escolhida) > 1080 && !opcoes?.find((o) => o.qualidade === escolhida)?.h264
  const semLista = doLink?.r && !opcoes ? AVISO_SEM_LISTA[doLink.r.motivo ?? 'sem_info'] : null
  const entrarNaConta = (plataforma === 'youtube' || plataforma === 'instagram') && /^login/.test(doLink?.r?.motivo ?? '') && (
    <>{' '}<button type="button" className="font-medium text-primario-claro hover:underline"
      onClick={() => abrirContas({ site: plataforma, aoEntrar: () => setOlhar((n) => n + 1) })}>Entrar na conta</button></>
  )
  const segundos = doLink?.r?.duracao ?? 0

  async function escolherPasta() {
    setEscolhendo(true)
    try {
      const r = await api.escolherPasta('downloads')
      if (r.caminho) setPasta(r.caminho)
    } catch (e) {
      toast.erro(e)
    } finally {
      setEscolhendo(false)
    }
  }
  const P = plataforma ? PLATAFORMA[plataforma] : null

  async function colar() {
    try {
      const t = await navigator.clipboard.readText()
      if (t) setUrl(t.trim())
    } catch {
      toast.info('O navegador não deixou ler a área de transferência. Clique no campo e use Ctrl+V.')
    }
  }

  async function mostrar(d: Download) {
    try { await api.mostrarDownload(d.id) } catch (e) { toast.erro(e) }
  }

  async function baixar(escolha: 'nada' | 'cortes' | 'edicao') {
    if (!plataforma) return
    const acao = som ? 'nada' : escolha
    setEnviando(acao)
    try {
      const depois = acao === 'nada' ? 'nada' : 'criar_lote'
      await api.baixar({ url: url.trim(), formato: som ? tipoAudio : 'mp4', qualidade: escolhida, depois, modo: acao === 'edicao' ? 'edicao' : 'cortes', pasta })
      setUrl('')
      toast.ok(som ? 'Áudio na fila. Ele aparece em Downloads recentes.' : acao === 'nada' ? 'Download na fila. Quando terminar, use no Estúdio.'
        : `Download na fila. Quando terminar, ${acao === 'edicao' ? 'a edição completa' : 'o lote de cortes'} começa sozinho.`)
      recarregar()
      atualizarAtividade()
    } catch (e) {
      toast.erro(e)
    } finally {
      setEnviando(null)
    }
  }

  const conectada = (site: string) => !!contas?.sites.some((s) => s.id === site && s.conectada && !s.recusada)
  const olhando = useRef(false)
  /** Com a conta já conectada (por outro cartão ou nas Configurações), tenta direto; senão, abre o quadro e tenta quando ela entrar. */
  async function entrarOuTentar(d: Download) {
    if (olhando.current || travado.current) return
    olhando.current = true
    const agora = await apiContas.listar().catch(() => contas).finally(() => { olhando.current = false })
    setContas(agora)
    if (agora?.sites.some((s) => s.id === d.pede_login && s.conectada && !s.recusada)) return deNovo(d)
    abrirContas({ site: d.pede_login!, aoEntrar: () => { void deNovo(d); void apiContas.listar().then(setContas).catch(() => {}) } })
  }

  /** O mesmo pedido outra vez (a conta foi conectada, a internet voltou); o cartão com erro sai. */
  const [tentando, setTentando] = useState<string | null>(null)
  const travado = useRef(false)          // na hora: o estado só muda no próximo desenho, e o clique duplo passava
  async function deNovo(d: Download) {
    if (travado.current) return
    travado.current = true
    setTentando(d.id)
    try {
      await api.baixar({ url: d.url, formato: d.formato ?? 'mp4', qualidade: d.pedido?.qualidade ?? '1080p', depois: d.pedido?.depois ?? 'nada', modo: d.pedido?.modo, pasta: d.pasta || undefined, de_novo: true })
      await api.apagarDownload(d.id).catch(() => {})
      recarregar()
    } catch (e) { toast.erro(e) } finally { travado.current = false; setTentando(null) }
  }

  async function tirar(d: Download) {
    try {
      await api.apagarDownload(d.id)
      setDados((l) => l?.filter((x) => x.id !== d.id))
    } catch (e) {
      toast.erro(e)
    }
  }

  const fila = dados?.filter((d) => d.estado === 'baixando' || d.estado === 'na_fila') ?? []
  const recentes = dados?.filter((d) => d.estado === 'pronto' || d.estado === 'erro') ?? []

  return (
    <Pagina titulo="Baixar mídia" descricao="Traga vídeos do YouTube, TikTok, Instagram, Facebook, Twitch, Kick ou Google Drive para o PC e use no Estúdio.">
      <Cartao className="p-6">
        <h2 className="text-[16px] font-semibold">Comece por um link</h2>
        <div className="mt-4 flex gap-2">
          <div className="relative flex-1">
            <Link2 className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-texto3" />
            <input className="campo h-11 pl-10 pr-40 text-[15px]" value={url} onChange={(e) => setUrl(e.target.value)} spellCheck={false}
              onKeyDown={(e) => e.key === 'Enter' && baixar(acao)} placeholder="Cole aqui o link do vídeo" aria-label="Link do vídeo" />
            <div className="absolute right-2 top-1/2 flex -translate-y-1/2 items-center gap-1">
              {P && (
                <span className="flex items-center gap-1.5 rounded-md bg-painel3 px-2 py-1 text-[12px] font-medium">
                  <P.icone className="h-3.5 w-3.5" style={{ color: P.cor }} />{plataforma === 'outro' ? 'Link' : `${P.nome} detectado`}
                </span>
              )}
              {url && <BotaoIcone icone={X} rotulo="Limpar" onClick={() => setUrl('')} className="h-7 w-7" />}
            </div>
          </div>
          <Botao tam="lg" icone={ClipboardPaste} onClick={colar}>Colar</Botao>
        </div>
        {!url && (
          <p className="mt-2 text-[12px] leading-[18px] text-texto3">
            Aceita links do <span className="text-texto2">YouTube</span> (vídeos, Shorts e lives), <span className="text-texto2">TikTok</span>, <span className="text-texto2">Instagram</span> (Reels e posts), <span className="text-texto2">Facebook</span>, <span className="text-texto2">Twitch</span>, <span className="text-texto2">Kick</span> e pastas ou arquivos do <span className="text-texto2">Google Drive</span>. Só vídeo: Spotify e outros de áudio não entram.
          </p>
        )}
        {url && !plataforma && <p className="mt-2 text-[12px] text-erro">Isso não parece um link. Ele precisa começar com https://</p>}
        {plataforma === 'outro' && <p className="mt-2 text-[12px] text-texto3">Não reconheci o site, mas dá para tentar: muitos sites funcionam.</p>}

        {doLink?.r?.titulo && <p className="mt-2 truncate text-[13px] text-texto2" title={doLink.r.titulo}>{doLink.r.titulo}{doLink.r.duracao ? <span className="num text-texto3"> · {mmss(doLink.r.duracao)}</span> : null}</p>}

        <div className="mt-5">
          <div className="rotulo">O que baixar</div>
          {plataforma !== 'drive' && <Segmentado valor={formato} mudar={setFormato} opcoes={[
            { valor: 'video', rotulo: 'Vídeo (MP4)', icone: Film },
            { valor: 'audio', rotulo: 'Só o áudio', icone: AudioLines },
          ]} />}
          {plataforma === 'drive' && <p className="text-[13px] text-texto2">Do Google Drive o arquivo vem como está lá, seja vídeo ou áudio.</p>}
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-3 rounded-lg border border-linha bg-painel2/50 px-4 py-3">
          <HardDrive className="h-4 w-4 shrink-0 text-texto3" />
          <div className="min-w-0 flex-1">
            <div className="text-[13px] text-texto3">Salvar em</div>
            {pasta
              ? <div className="truncate text-[14px] font-medium" title={pasta}>{pasta}</div>
              : <div className="text-[14px] font-medium">Pasta do app <span className="font-normal text-texto3">{som ? `· o áudio é apagado depois de ${diasLimpeza} dias; para guardar, escolha uma pasta` : `· apagada sozinha depois de ${diasLimpeza} dias se não virar lote`}</span></div>}
            {pasta && <div className="text-[12px] text-texto3">Sua pasta: a limpeza automática nunca apaga nada aqui.</div>}
          </div>
          <div className="flex gap-2">
            {pasta && <Botao onClick={() => setPasta('')}>Usar a pasta do app</Botao>}
            <Botao icone={FolderOpen} carregando={escolhendo} onClick={escolherPasta}>{pasta ? 'Trocar pasta' : 'Escolher pasta…'}</Botao>
          </div>
        </div>

        {!som && <fieldset className="mt-5">
          <legend className="rotulo">Depois de baixar</legend>
          <div className="grid grid-cols-3 gap-3" role="radiogroup">
            {([
              ['nada', IconeDownload, 'Só guardar', 'Usar depois no Estúdio. Melhor quando o material vem em partes (Drive + YouTube + celular).'],
              ['cortes', Scissors, 'Fazer cortes', 'Os 5 melhores momentos em vídeos curtos (9:16).'],
              ['edicao', Clapperboard, 'Fazer edição completa', 'Um vídeo longo para o YouTube (16:9), com capítulos.'],
            ] as const).map(([id, Icone, nome, texto]) => (
              <button key={id} type="button" role="radio" aria-checked={acao === id} onClick={() => setAcao(id)}
                className={cx('flex items-start gap-3 rounded-xl border p-3.5 text-left transition-colors',
                  acao === id ? 'border-primario-borda bg-primario-fundo' : 'border-linha bg-painel2/40 hover:border-linha2')}>
                <Icone className={cx('mt-0.5 h-4 w-4 shrink-0', acao === id ? 'text-primario-claro' : 'text-texto3')} />
                <span><span className="block text-[14px] font-medium">{nome}</span>
                  <span className="mt-0.5 block text-[12px] leading-[17px] text-texto2">{texto}</span></span>
              </button>
            ))}
          </div>
        </fieldset>}

        <div className="mt-5 flex flex-wrap items-end justify-between gap-4">
          {som ? <div>
            <label className="rotulo" htmlFor="tipo-audio">Tipo do áudio</label>
            <Selecao id="tipo-audio" value={tipoAudio} onChange={(e) => setTipoAudio(e.target.value as typeof tipoAudio)} className="w-[340px]">
              <option value="mp3">MP3: toca em qualquer lugar (recomendado)</option>
              <option value="m4a">M4A: leve, costuma vir sem converter</option>
              <option value="wav">WAV: bem maior, para editar som</option>
            </Selecao>
            {segundos > 0 && <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">Cerca de {gb(Math.max(segundos * { mp3: 24000, m4a: 17000, wav: 190000 }[tipoAudio], 1024 ** 2))}.</p>}
            {semLista && doLink?.r?.motivo !== 'sem_info' && (
              <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">{semLista}{entrarNaConta}</p>
            )}
          </div> : <div>
            <label className="rotulo" htmlFor="qual">Qualidade</label>
            <Selecao id="qual" value={escolhida} onChange={(e) => setQualidade(opcoes?.find((o) => o.qualidade === e.target.value)?.nome ?? e.target.value)} className="w-[340px]">
              {opcoes ? opcoes.map((o) => (
                <option key={o.qualidade} value={o.qualidade}>{rotuloQualidade(o.nome ?? o.qualidade)}{o.tamanho ? ` · cerca de ${gb(o.tamanho)}` : ''}</option>
              )) : [['melhor', 'A melhor disponível (até 4K)'], ...QUALIDADES.slice(1).map((q) => [q, `Até ${rotuloQualidade(q)}`])].map(([v, t]) => (
                <option key={v} value={v}>{t}</option>
              ))}
            </Selecao>
            <p className="mt-1.5 flex min-h-[18px] items-center gap-1.5 text-[12px] leading-[18px] text-texto3" role="status">
              {vendo ? <><Loader2 className="h-3 w-3 animate-spin" aria-hidden />Vendo as qualidades deste vídeo… (já dá para baixar)</>
                : semLista ? <span>{semLista}{entrarNaConta}</span> : (opcoes ? 'São as qualidades que este vídeo tem.' : null)}
            </p>
            {pesado && <p className="max-w-[60ch] text-[12px] leading-[18px] text-texto3">Acima de 1080p o arquivo funciona no Destaq, mas o player do Windows e alguns celulares podem não abrir.</p>}
          </div>}
          <Botao tam="lg" variante="primario" icone={IconeDownload} disabled={!plataforma} carregando={!!enviando} onClick={() => baixar(acao)}>
            {som ? `Baixar o ${tipoAudio.toUpperCase()}` : acao === 'nada' ? 'Baixar' : acao === 'cortes' ? 'Baixar e fazer cortes' : 'Baixar e fazer edição completa'}
          </Botao>
        </div>
        <Aviso tipo="alerta" icone={ShieldAlert} className="mt-5">
          Baixe apenas conteúdo que você pode usar: vídeos do próprio canal, suas gravações ou com autorização. Vídeos de outros canais servem como referência, não para repostar.
        </Aviso>
      </Cartao>

      <section className="mt-8">
        <TituloSecao titulo="Fila de downloads" descricao={fila.length ? undefined : 'Nada baixando agora.'} />
        {carregando && !dados ? <Esqueleto className="h-20" /> : fila.length > 0 && (
          <Cartao className="divide-y divide-linha">
            {fila.map((d) => {
              const Pl = PLATAFORMA[d.plataforma]
              return (
                <div key={d.id} className="flex items-center gap-4 px-4 py-3">
                  <div className="relative h-[54px] w-24 shrink-0 overflow-hidden rounded-lg bg-painel2">
                    {d.formato && d.formato !== 'mp4' ? <span className="flex h-full items-center justify-center"><AudioLines className="h-6 w-6 text-texto3" aria-label="Só o áudio" /></span>
                      : <Miniatura src={d.miniatura_url} className="h-full w-full" />}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <Pl.icone className="h-3.5 w-3.5 shrink-0" style={{ color: Pl.cor }} />
                      <span className="truncate text-[14px] font-medium">{d.titulo}</span>
                    </div>
                    <div className="mt-2 flex items-center gap-3">
                      <Barra valor={d.progresso} className="flex-1" indeterminada={d.estado === 'na_fila'} cor={d.estado === 'na_fila' ? 'bg-linha2' : 'bg-primario'} />
                      <span className="num w-10 text-right text-[12px] text-texto2">{d.estado === 'na_fila' ? '' : `${Math.round(d.progresso * 100)}%`}</span>
                    </div>
                    <div className="mt-1 text-[12px] text-texto3">
                      {d.estado === 'na_fila' ? 'Na fila' : d.formato && d.formato !== 'mp4' && d.progresso > 0.98 ? `Preparando o ${d.formato.toUpperCase()}…` : [
                        d.bytes_total ? `${gb(d.bytes_baixados ?? 0)} de ${gb(d.bytes_total)}` : null,
                        d.arquivos_total ? `${d.arquivos_prontos ?? 0} de ${d.arquivos_total} arquivos` : null,
                        d.velocidade, d.eta && `falta ${d.eta}`,
                      ].filter(Boolean).join(' · ') || (d.plataforma === 'drive' ? 'Lendo a pasta do Drive…' : 'Começando…')}
                    </div>
                  </div>
                  {d.estado === 'baixando' && <Loader2 className="h-4 w-4 animate-spin text-primario-claro" />}
                  <BotaoIcone icone={X} rotulo="Cancelar download" onClick={() => tirar(d)} />
                </div>
              )
            })}
          </Cartao>
        )}
      </section>

      <section className="mt-8">
        <TituloSecao titulo="Downloads recentes" descricao="O que você baixa fica na pasta escolhida em “Salvar em”."
          acao={<BotaoAbrirPasta alvo="downloads" />} />
        {dados && recentes.length === 0 && <Vazio icone={IconeDownload} titulo="Nenhum download ainda" texto="Cole um link acima. Os vídeos baixados ficam aqui para você usar no Estúdio." />}
        {recentes.length > 0 && (
          <div className="grid grid-cols-3 gap-4">
            {recentes.map((d) => {
              const Pl = PLATAFORMA[d.plataforma]
              const erro = d.estado === 'erro'
              const nArq = d.arquivos?.length ?? (d.arquivo ? 1 : 0)
              const tam = d.tamanho ?? (nArq > 1 ? d.bytes_total : undefined)
              const resumo = [nArq > 1 ? `${nArq} ${d.audio ? 'áudios' : 'vídeos'}` : null, tam ? gb(tam) : null, nArq <= 1 && d.duracao != null ? mmss(d.duracao) : null]
                .filter(Boolean).join(' · ')
              return (
                <Cartao key={d.id} className={cx('group overflow-hidden', erro && 'border-erro/30')}>
                  <div className="relative aspect-video bg-painel2">
                    {d.audio ? <span className="flex h-full items-center justify-center gap-3"><AudioLines className="h-8 w-8 text-texto3" aria-hidden />
                        {!erro && <BotaoTocar url={`/api/downloads/${d.id}/audio`} rotulo={nArq > 1 ? `${d.titulo} (1º de ${nArq})` : d.titulo} className="h-11 w-11" />}</span>
                      : <Miniatura src={d.miniatura_url} className="h-full w-full" />}
                    {!erro && nArq > 1 ? (
                      <span className="num absolute bottom-2 right-2 flex items-center gap-1 rounded bg-black/75 px-1.5 text-[12px] leading-[18px] text-white"><Layers className="h-3 w-3" />{nArq} {d.audio ? 'áudios' : 'vídeos'}</span>
                    ) : d.duracao != null && <span className="num absolute bottom-2 right-2 rounded bg-black/75 px-1.5 text-[12px] leading-[18px] text-white">{mmss(d.duracao)}</span>}
                    <BotaoIcone {...palco} icone={Trash2} rotulo="Tirar da lista" onClick={() => tirar(d)} className="absolute right-2 top-2 bg-black/60 text-white opacity-0 hover:bg-black/80 focus-visible:opacity-100 group-focus-within:opacity-100 group-hover:opacity-100" />
                  </div>
                  <div className="p-3.5">
                    <div className="flex items-center gap-1.5 text-[12px] text-texto3"><Pl.icone className="h-3.5 w-3.5" style={{ color: Pl.cor }} />{Pl.nome} · {relativo(d.criado)}</div>
                    <div className="mt-1 truncate text-[14px] font-medium" title={d.titulo}>{d.titulo}</div>
                    {!erro && resumo && <div className="num mt-0.5 text-[12px] text-texto2">{resumo}</div>}
                    {erro ? (
                      <div className="mt-2 text-[12px] leading-[18px]">
                        <p className="flex gap-1.5 text-erro"><AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" />{d.erro}</p>
                        {d.pede_login ? (
                          <span className="mt-2 flex flex-wrap gap-2">
                          <Botao tam="sm" variante="primario" icone={LogIn} carregando={tentando === d.id} onClick={() => void entrarOuTentar(d)}>
                            {conectada(d.pede_login) ? 'Tentar de novo' : 'Entrar e tentar de novo'}
                          </Botao>
                            {conectada(d.pede_login) && <Botao tam="sm" variante="fantasma" onClick={() => abrirContas({ site: d.pede_login!, aoEntrar: () => void deNovo(d) })}>Entrar de novo</Botao>}
                          </span>
                        ) : /login|entrar|rob[oô]|cookies|privad/i.test(d.erro ?? '') && (
                          <Link to="/configuracoes?aba=sistema#downloads" className="ml-[10px] mt-0.5 inline-flex h-8 items-center rounded-lg px-2 text-primario-claro hover:bg-painel2 hover:underline">Abrir Configurações → Downloads</Link>
                        )}
                      </div>
                    ) : (
                      <div className="mt-3 flex gap-2">
                        {d.audio ? (
                          // 1.4.1: áudio (ex.: narração do Drive) não é vídeo: entra como narração na Edição completa
                          <div className="flex-1">
                            <Botao tam="sm" variante="suave" icone={FolderOpen} className="w-full" onClick={() => mostrar(d)}>Mostrar na pasta</Botao>
                            <p className="mt-2 text-[12px] leading-[18px] text-texto3">Também serve de narração: Estúdio › Edição completa › “Narração por cima”.</p>
                          </div>
                        ) : (
                        <Botao tam="sm" variante="suave" icone={Wand2} className="flex-1" disabled={!nArq}
                          title="Abre o Estúdio com estes vídeos: lá você escolhe quais entram e a ordem"
                          onClick={() => nav('/estudio', { state: paraOEstudio(d) })}>
                          Usar no Estúdio
                        </Botao>
                        )}
                        {!d.audio && <BotaoIcone icone={FolderOpen} rotulo="Mostrar na pasta" onClick={() => mostrar(d)} />}
                        {d.lote && <Botao tam="sm" onClick={() => nav(`/lotes/${encodeURIComponent(d.lote!)}`)}>Abrir o lote</Botao>}
                      </div>
                    )}
                  </div>
                </Cartao>
              )
            })}
          </div>
        )}
      </section>
      <BarraTocador />
    </Pagina>
  )
}

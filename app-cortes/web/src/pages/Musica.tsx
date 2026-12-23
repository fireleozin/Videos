import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Download, ExternalLink, FolderOpen, Library, Music2, Search, ShieldCheck, Trash2, Youtube } from 'lucide-react'
import { apiMusica, esquecerBiblioteca, mmssMusica, rotuloBpm } from '../api/musica'
import type { Faixa, ResultadoBusca } from '../api/musica'
import { Abas, Aviso, Barra, Botao, BotaoIcone, Cartao, ErroCarregar, Esqueleto, Pagina, Selecao, Selo, Vazio, useConfirmar } from '../components/ui'
import { AvisoRiscoMusica, BarraTocador, BotaoTocar, SeloRisco, alternarAudio, usePararAoSair, useTocando } from '../components/Musica'
import { useToast } from '../components/Toast'
import { useCanais } from '../lib/contexto'
import { useTrilha } from '../components/Layout'
import { useDados } from '../lib/hooks'
import { cx } from '../lib/formato'

type Aba = 'minhas' | 'youtube' | 'livres'

const mb = (b: number) => (b >= 1e6 ? `${(b / 1e6).toFixed(1).replace('.', ',')} MB` : `${Math.max(1, Math.round(b / 1e3))} KB`)

function Capa({ url, risco }: { url: string | null; risco?: boolean }) {
  const [falhou, setFalhou] = useState(false)
  return (
    <div className="relative h-12 w-[72px] shrink-0 overflow-hidden rounded-lg border border-linha bg-painel3">
      {url && !falhou ? <img src={url} alt="" loading="lazy" onError={() => setFalhou(true)} className="h-full w-full object-cover" />
        : <div className="flex h-full w-full items-center justify-center text-texto3">{risco ? <Youtube className="h-5 w-5" /> : <Music2 className="h-5 w-5" />}</div>}
    </div>
  )
}

function LinhaFaixa({ f, realce, aoMostrar, aoApagar }: { f: Faixa; /** veio do “Ver na biblioteca” da busca */ realce: boolean; aoMostrar: () => void; aoApagar: () => void }) {
  const ocupada = f.estado === 'baixando'
  const linha = useRef<HTMLLIElement>(null)
  useEffect(() => { if (realce) { linha.current?.scrollIntoView({ block: 'center' }); linha.current?.focus({ preventScroll: true }) } }, [realce])
  return (
    <li ref={linha} tabIndex={-1} className={cx('flex items-center gap-3 px-4 py-3 outline-none', realce && 'bg-primario-fundo')}>
      <BotaoTocar url={f.arquivo_url} rotulo={f.titulo} />
      <Capa url={f.miniatura_url} risco={f.risco} />
      <div className="min-w-0 flex-1">
        <div className="flex min-w-0 items-center gap-2">
          <span className="truncate text-[14px] font-medium text-texto" title={f.titulo}>{f.titulo}</span>
          {f.risco ? <SeloRisco curto /> : <Selo cor="verde" icone={ShieldCheck} titulo="Música livre: sem risco de strike">Livre</Selo>}
        </div>
        <div className="num mt-0.5 flex flex-wrap items-center gap-x-2 text-[12px] text-texto3">
          {f.autor && <span className="truncate">{f.autor}</span>}
          <span>{mmssMusica(f.duracao)}</span>
          <span className={cx(f.bpm && (f.confianca ?? 0) >= 0.3 ? 'text-texto2' : '')}
            title="Batidas por minuto: o “Cortar no ritmo” usa as batidas desta música">{rotuloBpm(f)}</span>
          {f.tamanho > 0 && <span>{mb(f.tamanho)}</span>}
        </div>
        {ocupada && <div className="mt-1.5 flex items-center gap-2"><Barra valor={f.progresso ?? 0.05} className="w-40" /><span className="text-[12px] text-texto2">Baixando…</span></div>}
        {f.estado === 'erro' && <p className="mt-1 text-[12px] leading-4 text-erro">{f.erro}</p>}
      </div>
      <BotaoIcone icone={FolderOpen} rotulo={`Mostrar ${f.titulo} na pasta`} disabled={ocupada || !f.arquivo_url} onClick={aoMostrar} />
      <BotaoIcone icone={Trash2} rotulo={`Apagar ${f.titulo}`} disabled={ocupada} onClick={aoApagar} />
    </li>
  )
}

function Resultado({ r, podeBaixar, aoBaixar, aoVer, baixando }: { r: ResultadoBusca; podeBaixar: boolean; aoBaixar: () => void; aoVer: () => void; baixando: boolean }) {
  const toast = useToast()
  const tocando = useTocando()
  const [url, setUrl] = useState<string | null>(null)
  const [carregando, setCarregando] = useState(false)
  async function ouvir() {
    if (url) { alternarAudio(url, 20, `20 s de ${r.titulo}`); return }
    setCarregando(true)
    try {
      const p = await apiMusica.previa(r)
      setUrl(p.url)
      alternarAudio(p.url, p.segundos, `20 s de ${r.titulo}`)
    } catch (e) {
      toast.erro(e)
    } finally {
      setCarregando(false)
    }
  }
  const bloqueio = r.longa ? 'Passa de 20 minutos (mix ou live): escolha a música sozinha.' : r.ao_vivo ? 'Transmissão ao vivo: não dá para baixar.' : null
  return (
    <li className="flex items-center gap-3 px-4 py-3">
      <BotaoTocar url={url} rotulo={`20 s de ${r.titulo}`} carregando={carregando} onClick={ouvir} />
      <Capa url={r.miniatura_url} risco />
      <div className="min-w-0 flex-1">
        <a href={r.url} target="_blank" rel="noreferrer" className="block truncate text-[14px] font-medium text-texto hover:underline" title={r.titulo}>{r.titulo}</a>
        <div className="num mt-0.5 flex flex-wrap items-center gap-x-2 text-[12px] text-texto3">
          <span className="truncate">{r.autor || 'YouTube'}</span>
          <span>{mmssMusica(r.duracao)}</span>
          {url && tocando === url && <span className="text-primario-claro">tocando o trecho de 20 s</span>}
          {carregando && <span>preparando o trecho…</span>}
        </div>
        {bloqueio && <p className="mt-0.5 text-[12px] text-atencao">{bloqueio}</p>}
      </div>
      {r.baixada ? <Botao tam="sm" variante="suave" icone={Library} onClick={aoVer} title="Abre a música em “Minhas músicas”">Ver na biblioteca</Botao> : (
        <Botao tam="sm" icone={Download} disabled={!podeBaixar || !!bloqueio} carregando={baixando} onClick={aoBaixar}
          title={!podeBaixar ? 'Leia o aviso de risco acima e clique em “Entendi”' : 'Baixa só o áudio para a pasta de músicas do app'}>
          Baixar áudio
        </Botao>
      )}
    </li>
  )
}

export default function Musica() {
  const toast = useToast()
  const confirmar = useConfirmar()
  useTrilha([{ rotulo: 'Extras' }, { rotulo: 'Música' }])
  usePararAoSair()
  const [q, setQ] = useSearchParams()
  const canais = useCanais()
  const canal = q.get('canal') || canais.dados?.padrao || ''
  const nomeCanal = canais.nomeDe(canal)
  const aba = (['minhas', 'youtube', 'livres'].includes(q.get('aba') ?? '') ? q.get('aba') : 'minhas') as Aba
  const mudarAba = (a: Aba) => setQ((p) => { const n = new URLSearchParams(p); n.set('aba', a); return n }, { replace: true })
  const bib = useDados(() => (canal ? apiMusica.biblioteca(canal) : Promise.resolve(undefined)), [canal],
    (d) => (d && (d.baixando > 0 || d.faixas.some((f) => f.estado === 'analisando')) ? 1500 : 0))
  const [busca, setBusca] = useState('')
  const [resultados, setResultados] = useState<ResultadoBusca[] | null>(null)
  const [buscando, setBuscando] = useState(false)
  const [erroBusca, setErroBusca] = useState<string | null>(null)
  const [aceitando, setAceitando] = useState(false)
  const [realce, setRealce] = useState<string | null>(null)
  const [baixandoId, setBaixandoId] = useState<string | null>(null)
  const d = bib.dados
  const aceito = !!d?.aviso_aceito
  const faixas = d?.faixas ?? []
  const nYt = faixas.filter((f) => f.risco).length

  async function buscar() {
    if (busca.trim().length < 2) return
    setBuscando(true)
    setErroBusca(null)
    try {
      setResultados((await apiMusica.buscar(busca.trim())).resultados)
    } catch (e) {
      setErroBusca(e instanceof Error ? e.message : String(e))
    } finally {
      setBuscando(false)
    }
  }
  async function aceitar() {
    setAceitando(true)
    try {
      await apiMusica.aceitarAviso(canal)
      bib.recarregar()
    } catch (e) {
      toast.erro(e)
    } finally {
      setAceitando(false)
    }
  }
  async function baixar(r: ResultadoBusca) {
    setBaixandoId(r.video_id)
    try {
      await apiMusica.baixar(r, canal)
      esquecerBiblioteca()
      setResultados((rs) => rs?.map((x) => (x.video_id === r.video_id ? { ...x, baixada: true } : x)) ?? null)
      toast.ok('Baixando só o áudio. Aparece em “Minhas músicas” com a batida medida.')
      bib.recarregar()
    } catch (e) {
      toast.erro(e)
    } finally {
      setBaixandoId(null)
    }
  }
  async function apagar(f: Faixa) {
    if (!(await confirmar({
      titulo: `Apagar “${f.titulo}”?`,
      texto: f.risco ? 'O arquivo sai da pasta do app. Lotes que usam esta música saem sem música até você escolher outra.'
        : 'O arquivo sai da pasta Músicas livres do app. Lotes que usam esta música saem sem música até você escolher outra.',
      confirmar: 'Apagar', perigo: true,
    }))) return
    try {
      await apiMusica.apagar(f.id)
      esquecerBiblioteca()
      bib.recarregar()
      toast.ok('Música apagada.')
    } catch (e) {
      toast.erro(e)
    }
  }
  async function mostrar(f: Faixa) {
    try { await apiMusica.mostrarNaPasta(f.id) } catch (e) { toast.erro(e) }
  }
  async function abrirPasta() {
    try {
      const r = await apiMusica.abrirPasta('livres')
      toast.info(`Pasta aberta no Explorador: ${r.caminho}`)
    } catch (e) {
      toast.erro(e)
    }
  }

  return (
    <Pagina titulo="Música"
      descricao="Trilhas para os cortes e a edição completa. A voz fica sempre por cima: a música abaixa sozinha enquanto alguém fala."
      acoes={canais.dados && canais.dados.canais.length > 1 && (
        <label className="flex items-center gap-2 text-[13px] text-texto2">Canal
          <Selecao value={canal} onChange={(e) => setQ({ canal: e.target.value, aba }, { replace: true })} className="w-[260px]" aria-label="Canal">
            {canais.dados.canais.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
          </Selecao>
        </label>
      )}>
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-[minmax(0,1fr)_340px]">
        <div className="min-w-0">
          <Abas rotulo="Música" valor={aba} mudar={(a) => { setRealce(null); mudarAba(a) }} idBase="musica" className="mb-4" abas={[
            { id: 'minhas', nome: `Minhas músicas${faixas.length ? ` (${faixas.length})` : ''}`, icone: Library },
            { id: 'youtube', nome: 'Buscar no YouTube', icone: Search },
            { id: 'livres', nome: 'Músicas livres', icone: ShieldCheck },
          ]} />

          {bib.erro && !d && <ErroCarregar erro={bib.erro} tentar={bib.recarregar} titulo="Não consegui carregar as músicas" />}
          {!d && !bib.erro && <Esqueleto className="h-40" />}

          {d && aba === 'minhas' && (
            <div id="musica-painel-minhas" role="tabpanel" aria-labelledby="musica-minhas">
              {faixas.length === 0 ? (
                <Vazio icone={Music2} titulo="Nenhuma música ainda"
                  texto="Ponha músicas livres na pasta do app (sem risco) ou busque uma no YouTube. Depois é só escolher na revisão do lote."
                  acao={<div className="flex gap-2"><Botao icone={ShieldCheck} onClick={() => mudarAba('livres')}>Músicas livres</Botao>
                    <Botao icone={Search} onClick={() => mudarAba('youtube')}>Buscar no YouTube</Botao></div>} />
              ) : (
                <Cartao className="overflow-hidden p-0">
                  <ul className="divide-y divide-linha">{faixas.map((f) => <LinhaFaixa key={f.id} f={f} realce={realce === f.id} aoMostrar={() => mostrar(f)} aoApagar={() => apagar(f)} />)}</ul>
                </Cartao>
              )}
              {nYt > 0 && <p className="mt-2 flex items-center gap-1.5 text-[12px] text-texto3"><SeloRisco curto />= baixada do YouTube: pode dar strike ou tirar o som do vídeo.</p>}
            </div>
          )}

          {d && aba === 'youtube' && (
            <div id="musica-painel-youtube" role="tabpanel" aria-labelledby="musica-youtube" className="space-y-4">
              {!aceito ? <AvisoRiscoMusica nomeCanal={nomeCanal || canal} aoAceitar={aceitar} aceitando={aceitando} /> : (
                <p className="flex flex-wrap items-center gap-2 text-[13px] text-texto2"><SeloRisco />Você já leu o aviso neste canal. Cada música baixada daqui fica marcada com o selo.</p>
              )}
              <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); void buscar() }}>
                <label htmlFor="musica-busca" className="sr-only">Nome da música</label>
                <input id="musica-busca" className="campo min-w-0 flex-1" placeholder="Nome da música ou do artista (ex.: phonk brasileiro, lofi para estudar)"
                  value={busca} onChange={(e) => setBusca(e.target.value)} maxLength={100} autoComplete="off" />
                <Botao type="submit" variante="primario" icone={Search} carregando={buscando} disabled={busca.trim().length < 2}>Buscar</Botao>
              </form>
              {erroBusca && <Aviso tipo="erro" titulo="A busca não deu certo">{erroBusca}</Aviso>}
              {buscando && !resultados && <Esqueleto className="h-48" />}
              {resultados && resultados.length === 0 && <Vazio icone={Search} titulo="Nada encontrado" texto="Tente outro nome, ou o nome do artista." />}
              {resultados && resultados.length > 0 && (
                <Cartao className="overflow-hidden p-0">
                  <ul className="divide-y divide-linha">
                    {resultados.map((r) => <Resultado key={r.video_id} r={r} podeBaixar={aceito} baixando={baixandoId === r.video_id} aoVer={() => { setRealce(`yt_${r.video_id}`); mudarAba('minhas') }} aoBaixar={() => baixar(r)} />)}
                  </ul>
                </Cartao>
              )}
              {!resultados && !buscando && !erroBusca && (
                <p className="text-[13px] leading-5 text-texto3">Aperte o play para ouvir 20 s antes de baixar. O app baixa só o áudio, confere o arquivo e mede o ritmo (batidas por minuto).</p>
              )}
            </div>
          )}

          {d && aba === 'livres' && (
            <div id="musica-painel-livres" role="tabpanel" aria-labelledby="musica-livres" className="space-y-4">
              <Aviso tipo="ok" icone={ShieldCheck} titulo="Sem risco de strike">
                Estas bibliotecas são oficiais e liberam o uso nos vídeos. Baixe pelo site delas e ponha o arquivo na pasta <b className="font-medium text-texto">Músicas livres</b> do app: ele aparece em “Minhas músicas” com a batida medida.
              </Aviso>
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                {d.fontes_livres.map((f) => (
                  <Cartao key={f.id} className="flex flex-col p-4">
                    <h3 className="text-[15px] font-semibold text-texto">{f.nome}</h3>
                    <p className="mt-1 text-[13px] leading-5 text-texto2">{f.descricao}</p>
                    <ol className="mt-3 list-decimal space-y-1 pl-5 text-[13px] leading-5 text-texto2">{f.passos.map((p) => <li key={p}>{p}</li>)}</ol>
                    <a href={f.url} target="_blank" rel="noreferrer"
                      className="mt-4 inline-flex h-9 w-fit items-center gap-2 rounded-[10px] border border-linha bg-painel2 px-3.5 text-[14px] font-medium text-texto hover:border-linha2 hover:bg-painel3">
                      Abrir {f.nome.replace('Biblioteca de Áudio do YouTube', 'a Biblioteca de Áudio')}<ExternalLink className="h-4 w-4" />
                    </a>
                  </Cartao>
                ))}
              </div>
              <Cartao className="flex flex-wrap items-center gap-3 p-4">
                <FolderOpen className="h-5 w-5 text-texto2" aria-hidden />
                <div className="min-w-0 flex-1">
                  <div className="text-[14px] font-medium text-texto">Pasta Músicas livres</div>
                  <div className="truncate text-[12px] text-texto3" title={d.pastas.livres}>{d.pastas.livres}</div>
                </div>
                <Botao icone={FolderOpen} onClick={abrirPasta}>Abrir pasta</Botao>
              </Cartao>
              <p className="text-[12px] leading-[18px] text-texto3">O app não baixa músicas de sites não oficiais. MP3, M4A, WAV, OGG e FLAC funcionam.</p>
            </div>
          )}
        </div>

        <aside className="space-y-4">
          <Cartao className="p-4">
            <h2 className="text-[15px] font-semibold text-texto">Como usar nos vídeos</h2>
            <ol className="mt-2 list-decimal space-y-1.5 pl-5 text-[13px] leading-5 text-texto2">
              <li>Tenha a música em “Minhas músicas” (livre ou do YouTube).</li>
              <li>Na revisão do lote, escolha a <b className="font-medium text-texto">Música do lote</b>. Cada corte pode trocar em “Mais ajustes”.</li>
              <li>Opcional: ligue <b className="font-medium text-texto">Cortar no ritmo</b>. As trocas de cena, os pop-ups e o zoom caem na batida.</li>
              <li>Gere os vídeos: a música abaixa sozinha quando alguém fala.</li>
            </ol>
          </Cartao>
          <Cartao className="p-4">
            <h2 className="text-[15px] font-semibold text-texto">Só o áudio de um vídeo</h2>
            <p className="mt-1 text-[13px] leading-5 text-texto2">Para tirar o MP3 de um corte pronto, abra o lote e use o botão <b className="font-medium text-texto">Áudio MP3</b> no vídeo pronto. O arquivo vai para a pasta <span className="whitespace-nowrap">dados\musicas\audios</span> do app.</p>
          </Cartao>
        </aside>
      </div>
      <BarraTocador />
    </Pagina>
  )
}

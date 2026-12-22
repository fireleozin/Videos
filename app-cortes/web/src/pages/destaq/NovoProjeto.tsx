// Projeto novo, numa tela só: escolher os vídeos (do PC sem copiar, arrastando, por link ou vindos do celular), conferir a
// ordem e começar.
import { useEffect, useMemo, useRef, useState } from 'react'
import { ArrowRight, CalendarClock, FolderOpen, MonitorPlay, Plus, ShieldCheck, Smartphone, UploadCloud } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { apiDestaq } from '../../api/destaq'
import type { Formato, ResumoProjeto } from '../../api/tiposDestaq'
import { Aviso, Botao, Campo, Interruptor, Pagina, Segmentado, Selecao } from '../../components/ui'
import { useCanais, useOpcoesCanal } from '../../lib/contexto'
import { cx, duracaoLonga, plural } from '../../lib/formato'
import { useDados } from '../../lib/hooks'
import { AvisoRecusados, ListaVideos, OutrosJeitos, SonsEsperando, useVideosEscolhidos } from './EscolhaVideos'
import type { Video } from './EscolhaVideos'
import { AvisoCopia } from './AvisoCopia'
import { escolherCopia } from './escolherVideos'
import { sonsCelular } from './sonsCelular'
import type { SomSolto } from './sonsCelular'

interface Rascunho { videos: Video[]; sons: SomSolto[]; naMao: boolean; formato: Formato | null; canal: string; nome: string; igual: boolean }

// ir a outra tela e voltar não perde o que já foi escolhido (só enquanto o app está aberto)
let rascunho: Rascunho | null = null
let soltosNaLista: File[] = []
/** arquivos soltos na lista de projetos abrem esta tela já com eles */
export const levarSoltos = (f: File[]) => { soltosNaLista = f }

export function NovoProjeto({ voltar }: { voltar: () => void }) {
  const nav = useNavigate()
  const { dados: canais } = useCanais()
  const [erro, setErro] = useState('')
  const v = useVideosEscolhidos({ comeco: rascunho?.videos, naMaoNoComeco: rascunho?.naMao, sonsNoComeco: rascunho?.sons, aoMexer: () => setErro('') })
  const { videos, sons, naMao, prontos, chegando, arrastando, abrindo, enviar } = v
  const [formatoEscolhido, setFormato] = useState<Formato | null>(rascunho?.formato ?? null)
  const [canalEscolhido, setCanal] = useState(rascunho?.canal ?? '')
  const [nome, setNome] = useState(rascunho?.nome ?? '')
  const [criando, setCriando] = useState(false)

  const canal = canalEscolhido || canais?.padrao || ''
  // "Começar igual ao último": o projeto mais novo do mesmo canal. Sem saber de que canal ele é, só com um canal no app
  const { dados: lista } = useDados(apiDestaq.listar, [])
  const [igual, setIgual] = useState(rascunho?.igual ?? false)
  const ultimo = useMemo(() => (lista?.projetos ?? []).filter((p) => (p.canal === undefined ? (canais?.canais.length ?? 2) < 2 : (p.canal || canais?.padrao || '') === canal))
    .reduce<ResumoProjeto | null>((m, p) => (!m || p.quando > m.quando ? p : m), null), [lista, canais, canal])
  useEffect(() => { rascunho = { videos: videos.filter((v) => v.estado === 'pronto'), sons, naMao, formato: formatoEscolhido, canal: canalEscolhido, nome, igual } }, [videos, sons, naMao, formatoEscolhido, canalEscolhido, nome, igual])
  useEffect(() => { if (soltosNaLista.length) { const f = soltosNaLista; soltosNaLista = []; enviar(f) } }, [enviar])

  // ---------------------------------------------------------------- contas da tela
  const nLinks = videos.filter((v) => v.tipo === 'link').length
  const dur = videos.reduce((t, v) => t + (v.dur ?? 0), 0)
  const emPe = videos.filter((v) => v.vertical === true).length, deitados = videos.filter((v) => v.vertical === false).length
  const sugerido: Formato = deitados > emPe ? 'horizontal' : 'vertical'
  const formato = formatoEscolhido ?? sugerido
  const nomeSugerido = useMemo(() => {
    const g = videos.find((v) => v.gravado)?.gravado
    const d = g ? new Date(g) : new Date()
    return `Vídeo de ${(isNaN(+d) ? new Date() : d).toLocaleDateString('pt-BR', { day: 'numeric', month: 'long' })}`
  }, [videos])

  const ocupado = useRef(false)
  async function comecar() {
    if (ocupado.current || !prontos.length || chegando) return
    ocupado.current = true
    setCriando(true); setErro('')
    try {
      const { id } = await apiDestaq.criar({
        arquivos: v.arquivos, links: v.links, nome: nome.trim() || nomeSugerido, formato, canal, ...(igual && ultimo ? { como: ultimo.id } : {}),
      })
      sonsCelular.guardar(id, sons)
      v.limpar(); setNome('')
      rascunho = null
      nav(`/destaq-cut/${encodeURIComponent(id)}`, { replace: true })
    } catch (e) {
      ocupado.current = false
      setCriando(false)
      setErro(e instanceof Error ? e.message : String(e))
    }
  }

  const botaoComecar = (
    <Botao variante="primario" tam="lg" className="w-full" disabled={!prontos.length || !!chegando} carregando={criando} onClick={() => void comecar()}>
      {chegando || 'Começar'}{!chegando && !criando && <ArrowRight className="h-4 w-4" aria-hidden />}
    </Botao>
  )
  const dica = erro ? '' : !videos.length ? 'Escolha pelo menos um vídeo.' : chegando ? 'Quando terminar de chegar, é só começar.' : 'O app começa a ouvir os vídeos e você já pode ir pedindo.'
  const extras = <OutrosJeitos v={v} />

  return (
    <div className="flex min-h-full flex-col max-[699px]:[&>div]:px-4 max-[999px]:[&>div:first-child]:flex-1 max-[999px]:[&>div]:pb-6">
      <Pagina titulo="Projeto novo" descricao="Escolha os vídeos e comece. O app não corta nada sozinho: você vai pedindo a edição no chat."
        acoes={<Botao variante="fantasma" className="max-[999px]:h-11 max-[699px]:hidden" onClick={voltar}>Cancelar</Botao>}>
        {v.elemento}
        <div className="grid items-start gap-5 min-[1000px]:grid-cols-[minmax(0,1fr)_300px] min-[1280px]:grid-cols-[minmax(0,1fr)_340px]">
          <section aria-label="Vídeos" className="min-w-0">
            <AvisoCopia v={v} className="mb-4" />
            {videos.length === 0 ? (
              <div className={cx('rounded-card border border-dashed p-5 transition-colors min-[700px]:p-7 [@media(max-height:500px)]:!p-4', arrastando ? 'border-primario-borda bg-primario-fundo' : 'border-linha2 bg-painel')}>
                <div className="flex flex-col items-center py-3 text-center [@media(max-height:500px)]:py-0">
                  <div className="mb-4 flex h-14 w-14 [@media(max-height:500px)]:hidden items-center justify-center rounded-2xl border border-linha bg-painel2 text-texto"><UploadCloud className="h-7 w-7" strokeWidth={1.7} aria-hidden /></div>
                  <h2 className="text-[19px] font-bold text-texto">{arrastando ? 'Pode soltar' : 'Quais vídeos entram?'}</h2>
                  <p className="mt-1.5 max-w-[44ch] text-[14px] leading-[22px] text-texto2">Escolha um ou vários de uma vez<span className="[@media(pointer:coarse)]:hidden">, ou arraste para cá</span>.{!escolherCopia() && ' Pelo botão, nada é copiado: eles ficam onde estão.'}</p>
                  <Botao variante="primario" tam="lg" icone={FolderOpen} carregando={abrindo} className="mt-5" onClick={() => void v.abrirJanela()}>Escolher vídeos</Botao>
                </div>
                <div className="mt-4 border-t border-linha pt-4 [&>div:first-child]:justify-center">{extras}</div>
              </div>
            ) : (
              <>
                <div className="mb-2.5 flex flex-wrap items-center gap-x-3 gap-y-2">
                  <h2 className="text-[15px] font-bold text-texto">Ordem dos vídeos</h2>
                  <span className="num text-[13px] text-texto2">{plural(videos.length, 'vídeo', 'vídeos')}{dur > 0 && ` · ${duracaoLonga(dur)}`}</span>
                  <span className="flex-1" />
                  {naMao && <Botao variante="fantasma" tam="sm" icone={CalendarClock} className="max-[999px]:h-11" onClick={() => v.ordenar(null)}>Ordem da gravação</Botao>}
                </div>
                <ListaVideos videos={videos} naMao={naMao} tirar={v.tirar} trocar={v.ordenar} />
                {nLinks > 0 && nLinks < videos.length && <p className="mt-2 text-[13px] leading-5 text-texto2">Os vídeos de link entram depois dos outros. No projeto dá para mudar de lugar.</p>}
                <div className={cx('mt-4 rounded-card border border-dashed p-4 transition-colors', arrastando ? 'border-primario-borda bg-primario-fundo' : 'border-linha2')}>
                  <div className="flex flex-wrap items-start gap-2">
                    <Botao icone={Plus} carregando={abrindo} className="max-[999px]:h-11" onClick={() => void v.abrirJanela()}>{arrastando ? 'Pode soltar' : 'Mais vídeos'}</Botao>
                    <div className="contents [&>div:first-child]:contents">{extras}</div>
                  </div>
                </div>
              </>
            )}
            <SonsEsperando v={v} />
            <AvisoRecusados v={v} />
          </section>

          <section aria-label="Como vai ser o vídeo" className="cartao p-4 min-[1000px]:sticky min-[1000px]:top-5 min-[700px]:p-5 curta:!p-4">
            <div className="rotulo">Formato</div>
            <Segmentado<Formato> className="flex w-full max-[999px]:[&>button]:h-11" valor={formato} mudar={setFormato}
              opcoes={[{ valor: 'vertical', rotulo: 'Em pé', icone: Smartphone }, { valor: 'horizontal', rotulo: 'Deitado', icone: MonitorPlay }]} />
            <p className="mt-1.5 text-[12px] leading-[18px] text-texto2">
              {emPe > 0 && deitados > 0 ? `${emPe} em pé e ${plural(deitados, 'deitado', 'deitados')}: o app enquadra.` : formato === 'vertical' ? 'Para TikTok, Reels e Shorts.' : 'Para o YouTube.'}
            </p>
            {(canais?.canais.length ?? 0) > 1 && (
              <Campo rotulo="Canal" htmlFor="dc-canal" className="mt-4 curta:mt-3">
                <Selecao id="dc-canal" value={canal} onChange={(e) => setCanal(e.target.value)} className="max-[999px]:[&>select]:h-11">
                  {canais!.canais.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
                </Selecao>
              </Campo>
            )}
            <LinhaProtecoes canal={canal} />
            {ultimo && (
              <div className="mt-4 curta:mt-3 max-[999px]:[&_button]:min-h-11" data-igual>
                <Interruptor compacto ligado={igual} mudar={setIgual} rotulo="Começar igual ao último"
                  descricao={<>Usa a legenda, as pausas, a música do vídeo todo e o enquadramento de <span className="font-medium text-texto [overflow-wrap:anywhere]">{ultimo.nome}</span>. Textos e cortes, não.</>} />
              </div>
            )}
            <Campo rotulo="Nome (se quiser)" htmlFor="dc-nome" className="mt-4 curta:mt-3">
              <input id="dc-nome" className="campo max-[999px]:h-11" value={nome} maxLength={80} placeholder={nomeSugerido} autoComplete="off" onChange={(e) => setNome(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') void comecar() }} />
            </Campo>
            <div className="mt-5 curta:mt-4 max-[999px]:hidden">
              {erro && <Aviso tipo="erro" className="mb-3"><span role="alert">{erro}</span></Aviso>}
              {botaoComecar}
              <p className="mt-2 min-h-[18px] text-center text-[12px] leading-[18px] text-texto2" aria-live="polite">{dica}</p>
            </div>
          </section>
        </div>
      </Pagina>
      {/* tela estreita: com um vídeo escolhido, o botão fica sempre à mão, embaixo. Antes disso, o botão da vez é Escolher vídeos */}
      {(videos.length > 0 || !!erro) && <div className="sticky bottom-0 z-20 border-t border-linha bg-fundo px-4 pb-[calc(12px+env(safe-area-inset-bottom))] pt-3 min-[1000px]:hidden">
        {erro && <Aviso tipo="erro" className="mb-3"><span role="alert">{erro}</span></Aviso>}
        {botaoComecar}
        {!prontos.length && !chegando && !erro && <p className="mt-2 text-center text-[12px] leading-4 text-texto2">{dica}</p>}
      </div>}
    </div>
  )
}

function LinhaProtecoes({ canal }: { canal: string }) {
  const op = useOpcoesCanal(canal)
  const l = [op?.desfocar_placas && 'placa borrada', op?.bipe_palavrao && 'bipe no palavrão'].filter(Boolean) as string[]
  if (!l.length) return null
  const t = l.join(' e ')
  return <p className="mt-2 flex items-start gap-1.5 text-[12px] leading-[18px] text-texto2"><ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sucesso" aria-hidden />{t[0].toUpperCase() + t.slice(1)}.</p>
}

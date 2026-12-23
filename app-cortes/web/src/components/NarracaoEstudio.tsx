// Estúdio, Edição completa (1.4.1): de onde vem o áudio (do próprio vídeo ou narração gravada à parte) e o tipo
// do vídeo. O app sugere o tipo (com o motivo numa linha), mas quem confirma é a pessoa: nada é aplicado escondido.
import { useEffect, useRef, useState } from 'react'
import { Clapperboard, Film, FolderOpen, Layers, ListVideo, Loader2, Mic, MessagesSquare, Sparkles, Video as IconeVideo, X } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Link } from 'react-router-dom'
import { apiNarracao, NOMES_TIPO, TEXTO_TIPO, TIPOS_NARRACAO } from '../api/narracao'
import type { ArquivoNarracao, SugestaoTipo, TipoVideo } from '../api/narracao'
import { Botao, Ficha, Segmentado } from './ui'
import { useToast } from './Toast'
import { cx, mmss } from '../lib/formato'
import { DESTINOS } from '../api/curta'
import type { Destino } from '../api/curta'

export interface EscolhaAudio {
  fonte: 'video' | 'narracao'
  tipo: TipoVideo
  narracao: ArquivoNarracao | null
  sugestao: SugestaoTipo | null
  /** a pessoa clicou num tipo: a sugestão não troca mais sozinha */
  escolhidoAMao: boolean
  /** borrar placas de carro (sugerido ligado em vlog e narração) */
  placas: boolean
  /** 1.6.1: para onde vai (YouTube sem limite, Reels/TikTok/Shorts até 2:59 ou os dois) */
  destino: Destino
  /** a pessoa escolheu o destino: a sugestão não troca mais sozinha */
  destinoAMao: boolean
}

export const ESCOLHA_PADRAO: EscolhaAudio = { fonte: 'video', tipo: 'conversa', narracao: null, sugestao: null, escolhidoAMao: false, placas: true, destino: 'youtube', destinoAMao: false }

/** Opções que vão para o lote. "Conversa" com o áudio do vídeo não manda nada (igual à 1.4.0). */
export function opcoesDaEscolha(e: EscolhaAudio): Record<string, unknown> {
  const sug = e.sugestao ? { sugestao_tipo: { tipo: e.sugestao.tipo, motivo: e.sugestao.motivo } } : {}
  const dest = e.destino && e.destino !== 'youtube' ? { destino: e.destino } : {}
  if (e.fonte === 'video') return e.tipo !== 'conversa' ? { tipo_video: e.tipo, desfocar_placas: e.placas, ...sug, ...dest } : dest
  return { tipo_video: e.tipo, narracao: e.narracao?.caminho, desfocar_placas: e.placas, ...sug, ...dest }
}

/** Por que ainda não dá para analisar (ou null). */
export function faltaNaEscolha(e: EscolhaAudio): string | null {
  return e.fonte === 'narracao' && !e.narracao ? 'Escolha o arquivo da narração (passo Formato).' : null
}

export function resumoEscolha(e: EscolhaAudio): string {
  const d = e.destino === 'os_dois' ? ' · Destino: YouTube + Reels' : e.destino === 'curto' ? ' · Destino: Reels/TikTok/Shorts (até 2:59)' : ''
  return (e.fonte === 'video' ? NOMES_TIPO[e.tipo] : `${NOMES_TIPO[e.tipo]} · ${e.narracao?.nome ?? 'sem narração'}`) + d
}

const ICONES: Record<TipoVideo, LucideIcon> = { conversa: MessagesSquare, vlog: Film, juntar: ListVideo, montado: Clapperboard, bruto: Layers, hibrido: IconeVideo }

function CartaoTipo({ tipo, ativo, sugerido, onClick }: { tipo: TipoVideo; ativo: boolean; sugerido: boolean; onClick: () => void }) {
  const Icone = ICONES[tipo]
  return (
    <button type="button" onClick={onClick} aria-pressed={ativo}
      className={cx('relative flex w-full items-start gap-3 rounded-xl border p-3.5 text-left transition-colors',
        ativo ? 'border-primario-borda bg-primario-fundo shadow-[0_0_0_1px_rgb(var(--primario-borda))]' : 'border-linha bg-painel2/50 hover:border-linha2 hover:bg-painel2')}>
      <Icone className={cx('mt-0.5 h-5 w-5 shrink-0', ativo ? 'text-primario-claro' : 'text-texto2')} />
      <span className="min-w-0">
        <span className="flex flex-wrap items-center gap-2 font-medium">{NOMES_TIPO[tipo]}
          {sugerido && <span className="rounded bg-sucesso/10 px-1.5 text-[12px] font-medium leading-[18px] text-sucesso">Sugerido</span>}
        </span>
        <span className="mt-1 block text-[13px] leading-5 text-texto2">{TEXTO_TIPO[tipo]}</span>
      </span>
    </button>
  )
}

export function EscolhaAudioEdicao({ caminhos, valor, mudar }: { caminhos: string[]; valor: EscolhaAudio; mudar: (e: EscolhaAudio) => void }) {
  const toast = useToast()
  const [colado, setColado] = useState('')
  const [abrindo, setAbrindo] = useState(false)
  const [sugerindo, setSugerindo] = useState(false)
  const [baixados, setBaixados] = useState<ArquivoNarracao[]>([])
  const atual = useRef(valor)
  atual.current = valor
  const chaveCaminhos = caminhos.join('|')
  const narrCaminho = valor.fonte === 'narracao' ? valor.narracao?.caminho ?? null : null

  useEffect(() => {
    if (valor.fonte !== 'narracao') return
    apiNarracao.audiosBaixados().then(setBaixados).catch(() => setBaixados([]))
  }, [valor.fonte])

  // sugestão: muda quando os vídeos ou a narração mudam; só troca o tipo se a pessoa ainda não escolheu à mão
  useEffect(() => {
    if (!caminhos.length) return
    if (valor.fonte === 'narracao' && !narrCaminho) return
    let vivo = true
    setSugerindo(true)
    const t = setTimeout(() => {
      apiNarracao.sugerir(caminhos, narrCaminho).then((s) => {
        if (!vivo) return
        const e = atual.current
        const doGrupo = e.fonte === 'narracao' ? TIPOS_NARRACAO.includes(s.tipo) : !TIPOS_NARRACAO.includes(s.tipo)
        const tipo = !e.escolhidoAMao && doGrupo ? s.tipo : e.tipo
        // 1.6.1: "já montado" curto (até 6 min) sugere a versão para Reels/TikTok/Shorts; YouTube continua o padrão
        const destino = e.destinoAMao ? e.destino : (tipo === 'montado' && s.destino_sugerido === 'curto' ? 'curto' : 'youtube')
        mudar({ ...e, sugestao: s, tipo, destino })
      }).catch(() => {}).finally(() => { if (vivo) setSugerindo(false) })
    }, 400)
    return () => { vivo = false; clearTimeout(t) }
  }, [chaveCaminhos, narrCaminho, valor.fonte]) // eslint-disable-line react-hooks/exhaustive-deps

  function trocarFonte(f: EscolhaAudio['fonte']) {
    if (f === valor.fonte) return
    mudar({ ...valor, fonte: f, tipo: f === 'video' ? 'conversa' : 'montado', escolhidoAMao: false, sugestao: f === 'video' ? null : valor.sugestao })
  }
  async function procurar() {
    setAbrindo(true)
    try {
      const r = await apiNarracao.escolherArquivo()
      if (r.caminho) mudar({ ...atual.current, narracao: { caminho: r.caminho, nome: r.nome ?? r.caminho, duracao: r.duracao ?? null } })
    } catch (e) { toast.erro(e) } finally { setAbrindo(false) }
  }
  async function usarColado() {
    const c = colado.trim().replace(/^"|"$/g, '')
    if (!c) return
    try {
      const r = await apiNarracao.conferirArquivo(c)
      mudar({ ...atual.current, narracao: r })
      setColado('')
    } catch (e) { toast.erro(e) }
  }

  const tipos: TipoVideo[] = valor.fonte === 'video' ? ['conversa', 'vlog', 'juntar'] : TIPOS_NARRACAO
  const sug = valor.sugestao
  const sugDoGrupo = sug && tipos.includes(sug.tipo) && valor.tipo !== 'juntar'      // já disse que é só juntar: nada a sugerir

  return (
    <div>
      <Segmentado valor={valor.fonte} mudar={trocarFonte} opcoes={[
        { valor: 'video', rotulo: 'Áudio do próprio vídeo', icone: IconeVideo },
        { valor: 'narracao', rotulo: 'Narração por cima (áudio separado)', icone: Mic },
      ]} />
      <p className="mt-2 text-[13px] leading-5 text-texto3">
        {valor.fonte === 'video'
          ? 'O som é o que foi gravado junto com o vídeo.'
          : 'Você gravou a narração à parte (ex.: no celular, assistindo o vídeo). A narração fica na frente; o som do vídeo continua baixinho por baixo, nunca some.'}
      </p>

      {valor.fonte === 'narracao' && (
        <div className="mt-4 rounded-xl border border-linha bg-painel2/40 p-3.5">
          <div className="rotulo">Arquivo da narração</div>
          {valor.narracao ? (
            <div className="flex items-center gap-3">
              <Mic className="h-4 w-4 shrink-0 text-primario-claro" />
              <span className="min-w-0 flex-1 truncate text-[14px] font-medium" title={valor.narracao.caminho}>{valor.narracao.nome}</span>
              {valor.narracao.duracao != null && <span className="num text-[13px] text-texto2">{mmss(valor.narracao.duracao)}</span>}
              <Botao tam="sm" variante="fantasma" icone={X} onClick={() => mudar({ ...valor, narracao: null })}>Trocar</Botao>
            </div>
          ) : (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <Botao tam="sm" icone={abrindo ? Loader2 : FolderOpen} disabled={abrindo} onClick={procurar} className={abrindo ? '[&_svg]:animate-spin' : ''}>Procurar o áudio…</Botao>
                <span className="text-[13px] text-texto3">ou cole o caminho:</span>
                <input className="campo h-8 min-w-[240px] flex-1 text-[13px]" placeholder="D:\Videos\narracao.m4a" value={colado}
                  onChange={(ev) => setColado(ev.target.value)} onKeyDown={(ev) => { if (ev.key === 'Enter') void usarColado() }} aria-label="Caminho do arquivo da narração" />
                <Botao tam="sm" variante="secundario" disabled={!colado.trim()} onClick={usarColado}>Usar</Botao>
              </div>
              {baixados.length > 0 && (
                <div className="mt-3">
                  <div className="mb-1.5 text-[12px] text-texto3">Áudios baixados pelo app</div>
                  <div className="flex flex-wrap gap-2">
                    {baixados.slice(0, 6).map((b) => (
                      <Ficha key={b.caminho} titulo={b.caminho} onClick={() => mudar({ ...valor, narracao: b })}>
                        <Mic className="h-3.5 w-3.5" />{b.nome}{b.duracao != null && <span className="num text-texto3">{mmss(b.duracao)}</span>}
                      </Ficha>
                    ))}
                  </div>
                </div>
              )}
              <p className="mt-2 text-[12px] leading-[18px] text-texto3">M4A, MP3, WAV, AAC, OGG, OPUS ou FLAC. A narração está no Google Drive? Cole o link em <Link to="/baixar" className="text-primario-claro hover:underline">Baixar mídia</Link> e depois escolha aqui.</p>
            </>
          )}
        </div>
      )}

      <div className="mt-4">
        <div className="rotulo">Tipo do vídeo</div>
        <div className={cx('grid gap-3', tipos.length === 2 ? 'grid-cols-2' : 'grid-cols-1 lg:grid-cols-3')}>
          {tipos.map((t) => (
            <CartaoTipo key={t} tipo={t} ativo={valor.tipo === t} sugerido={!!sugDoGrupo && sug!.tipo === t}
              onClick={() => mudar({ ...valor, tipo: t, escolhidoAMao: true })} />
          ))}
        </div>
        <p className="mt-2.5 flex items-start gap-1.5 text-[13px] leading-5 text-texto2" role="status">
          {sugerindo ? <><Loader2 className="mt-0.5 h-3.5 w-3.5 shrink-0 animate-spin" />Olhando o material para sugerir o tipo…</>
            : sugDoGrupo ? (
              <>
                <Sparkles className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primario-claro" />
                <span>Sugestão do app: <b className="font-medium text-texto">{NOMES_TIPO[sug!.tipo]}</b>. {sug!.motivo}
                  {valor.tipo !== sug!.tipo && <> <button type="button" className="font-medium text-primario-claro hover:underline" onClick={() => mudar({ ...valor, tipo: sug!.tipo, escolhidoAMao: true })}>Usar a sugestão</button></>}
                </span>
              </>
            ) : valor.fonte === 'narracao' && !valor.narracao ? 'Escolha a narração para o app sugerir o tipo.' : null}
        </p>
        <p className="mt-1 text-[12px] text-texto3">Dá para trocar o tipo depois, na revisão, sem o app ouvir tudo de novo.</p>
      </div>

      <div className="mt-5">
        <div className="rotulo">Para onde vai</div>
        <Segmentado valor={valor.destino} mudar={(d: Destino) => mudar({ ...valor, destino: d, destinoAMao: true })}
          opcoes={DESTINOS.map((d) => ({ valor: d.valor, rotulo: d.rotulo }))} />
        <p className="mt-2 text-[13px] leading-5 text-texto2">
          {DESTINOS.find((d) => d.valor === valor.destino)?.ajuda}
          {valor.destino !== 'youtube' && ' Tira frases inteiras (bordões, silêncios, desvios), nunca acelera a fala. Você confere o que saiu na revisão.'}
          {!valor.destinoAMao && valor.destino === 'curto' && ' (Sugerido: o vídeo já montado é curto.)'}
        </p>
      </div>
      {/* placas: ficam em Privacidade (passo Análise), valem para todos os modos */}
    </div>
  )
}

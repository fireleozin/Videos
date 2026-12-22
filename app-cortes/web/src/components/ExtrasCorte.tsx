import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, AudioLines, Check, Film, Image as ImageIcon, Pencil, Plus, Sparkles, Trash2, Wand2, X } from 'lucide-react'
import { apiEfeitos, comoEntra, novoUid, ROTULO_CATEGORIA, rotuloQuando, urlPreviaAnimacao } from '../api/efeitosProntos'
import type { Animacao, CategoriaEfeito, EfeitoPronto, ExtraCorte, IdAnimacao } from '../api/efeitosProntos'
import type { Corte } from '../api/types'
import { CampoTempo } from '../pages/lote/CampoTempo'
import { ArteAnimacao } from './ArteAnimacao'
import { useToast } from './Toast'
import { Aviso, Botao, BotaoIcone, Deslizante, Ficha, Modal, Segmentado, Selo } from './ui'
import { cx } from '../lib/formato'
import { useDados } from '../lib/hooks'

type Aba = 'animacoes' | CategoriaEfeito
const ICONE: Record<CategoriaEfeito, typeof Film> = { sons: AudioLines, overlays: Sparkles, transicoes: Film, elementos: ImageIcon }
const COMO_AUTO: Record<CategoriaEfeito, string> = {
  sons: 'O app escolhe pelo tipo do som: dinheiro no valor falado, whoosh na troca de cena, os outros numa reação.',
  overlays: 'Depois do gancho, numa reação forte (risada, susto); nunca nos 2 s finais.',
  transicoes: 'Na primeira troca de cena depois do gancho.',
  elementos: 'Depois do gancho, numa reação forte; nunca nos 2 s finais.',
}

function nomeDoExtra(x: ExtraCorte, itens: EfeitoPronto[], anims: Animacao[]): string {
  if (x.tipo === 'animacao') return anims.find((a) => a.id === x.id)?.nome ?? x.id
  return itens.find((i) => i.id === x.id)?.nome ?? 'Efeito que não está neste PC'
}

/** "Efeitos prontos e animações" dentro de "Mais ajustes" do corte: o que vai entrar, quando, e o botão de escolher. */
export function ExtrasDoCorte({ c, mudar, titulo = 'Efeitos prontos e animações', vazio }:
  { c: Corte; mudar: (fn: (c: Corte) => void) => void; titulo?: string; vazio?: string }) {
  const [abrir, setAbrir] = useState<{ aba?: Aba; editar?: ExtraCorte } | null>(null)
  const bib = useDados(apiEfeitos.biblioteca)
  const anims = useDados(apiEfeitos.animacoes)
  const extras = c.extras ?? []
  const itens = bib.dados?.itens ?? []
  const lista = anims.dados ?? []
  const visuais = extras.filter((x) => x.tipo === 'animacao' || itens.find((i) => i.id === x.id)?.categoria !== 'sons')
  const muitos = visuais.length > Math.max(1, Math.ceil((c.duracao_estimada || 30) / 30))
  const salvar = (x: ExtraCorte) => mudar((cc) => {
    const l = [...(cc.extras ?? [])]
    const k = l.findIndex((y) => y.uid === x.uid)
    if (k >= 0) l[k] = x
    else l.push(x)
    cc.extras = l
  })
  return (
    <div className="mt-3 border-t border-linha pt-3">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[13px] font-medium text-texto2">{titulo}</span>
        <Botao tam="sm" variante="fantasma" icone={Plus} className="text-primario-claro hover:text-primario-claro" onClick={() => setAbrir({})}>Adicionar</Botao>
      </div>
      {extras.length === 0 ? (
        <p className="mt-1 text-[12px] leading-[18px] text-texto3">{vazio ?? 'Nenhum. Som de efeito, overlay, transição, elemento, “R$ subindo”, seta, círculo, “curte e segue”, sininho ou moldura REC.'}</p>
      ) : (
        <ul className="mt-1.5 space-y-1.5">
          {extras.map((x) => (
            <li key={x.uid} className="flex items-center gap-2 rounded-lg border border-linha bg-painel/60 py-1 pl-2.5 pr-1 text-[13px]">
              {x.tipo === 'animacao' ? <Wand2 className="h-3.5 w-3.5 shrink-0 text-primario-claro" /> : <Sparkles className="h-3.5 w-3.5 shrink-0 text-texto2" />}
              <span className="min-w-0 flex-1 truncate">{nomeDoExtra(x, itens, lista)}</span>
              <span className="num shrink-0 text-[12px] text-texto3">{rotuloQuando(x.quando)}{x.valor ? ` · R$ ${x.valor.toLocaleString('pt-BR')}` : ''}</span>
              <BotaoIcone icone={Pencil} rotulo="Mudar quando e onde entra" onClick={() => setAbrir({ editar: x })} />
              <BotaoIcone icone={Trash2} rotulo="Tirar do corte" className="hover:text-erro" onClick={() => mudar((cc) => { cc.extras = (cc.extras ?? []).filter((y) => y.uid !== x.uid) })} />
            </li>
          ))}
        </ul>
      )}
      {muitos && (
        <p className="mt-1.5 flex items-start gap-1.5 text-[12px] leading-[17px] text-atencao">
          <AlertTriangle className="mt-px h-3.5 w-3.5 shrink-0" />O guia de estilo pede no máximo 1 efeito na tela a cada 30 s: mais que isso cansa.
        </p>
      )}
      {abrir && (
        <EscolherEfeito fechar={() => setAbrir(null)} abaInicial={abrir.aba} editar={abrir.editar} duracao={c.duracao_estimada}
          itens={itens} animacoes={lista} salvar={(x) => { salvar(x); setAbrir(null) }}
          aprovado={(novo) => bib.setDados((d) => d && { ...d, itens: d.itens.map((i) => (i.id === novo.id ? novo : i)) })} />
      )}
    </div>
  )
}

/** Escolher um efeito pronto (baixado) ou uma animação do app e dizer quando/onde entra no corte, com prévia. */
export function EscolherEfeito({ fechar, abaInicial, editar, duracao, itens, animacoes, salvar, aprovado }: {
  fechar: () => void
  abaInicial?: Aba
  editar?: ExtraCorte
  duracao: number
  itens: EfeitoPronto[]
  animacoes: Animacao[]
  salvar: (x: ExtraCorte) => void
  aprovado?: (e: EfeitoPronto) => void
}) {
  const toast = useToast()
  const doEditar = editar ? (editar.tipo === 'animacao' ? 'animacoes' : itens.find((i) => i.id === editar.id)?.categoria) : undefined
  const [aba, setAba] = useState<Aba>(doEditar ?? abaInicial ?? 'animacoes')
  const [sel, setSel] = useState<string | null>(editar?.id ?? null)
  const [quandoAuto, setQuandoAuto] = useState(editar ? editar.quando === 'auto' : true)
  const [tempo, setTempo] = useState(typeof editar?.quando === 'number' ? editar.quando : Math.min(5, Math.max(duracao / 3, 0)))
  const [dur, setDur] = useState<number | null>(editar?.duracao ?? null)
  const [lugar, setLugar] = useState<'alto' | 'baixo'>(editar?.lugar ?? 'alto')
  const [alvo, setAlvo] = useState(editar?.alvo ?? { x_pct: 50, y_pct: 55 })
  const [valor, setValor] = useState(editar?.valor ? String(editar.valor).replace('.', ',') : '')
  const [salvando, setSalvando] = useState(false)
  const [verVideo, setVerVideo] = useState(false)
  useEffect(() => { setVerVideo(false) }, [sel, alvo.x_pct, alvo.y_pct, lugar])

  const prontos = useMemo(() => itens.filter((i) => i.baixado && i.status !== 'fora'), [itens])
  const naAba = aba === 'animacoes' ? [] : prontos.filter((i) => i.categoria === aba)
  const anim = aba === 'animacoes' ? animacoes.find((a) => a.id === sel) : undefined
  const ef = aba !== 'animacoes' ? prontos.find((i) => i.id === sel) : undefined
  const faltaBaixar = aba !== 'animacoes' ? itens.filter((i) => i.categoria === aba && !i.baixado && i.status !== 'fora').length : 0
  const valorNum = valor.trim() ? Number(valor.replace(/\./g, '').replace(',', '.')) : null
  const valorRuim = valor.trim() !== '' && (valorNum == null || !(valorNum > 0) || valorNum > 1e7)
  const usaLugar = (anim?.lugar ?? false) || (!!ef && ef.categoria !== 'sons' && ['alfa', 'cartao'].includes(ef.modo))
  const usaDur = !!ef && ef.categoria !== 'sons'
  const durMax = ef ? Math.max(0.5, Math.min(ef.duracao ?? 6, ef.categoria === 'transicoes' ? 3 : 12)) : 6
  const durPadrao = ef ? (ef.categoria === 'transicoes' ? (ef.modo === 'screen_rapido' ? 0.4 : 0.9) : Math.min(3, durMax)) : 3

  async function confirmar() {
    if (!sel || valorRuim) return
    const x: ExtraCorte = {
      uid: editar?.uid ?? novoUid(), tipo: aba === 'animacoes' ? 'animacao' : 'efeito', id: sel,
      quando: quandoAuto ? 'auto' : Math.round(tempo * 10) / 10,
      ...(usaDur && dur != null ? { duracao: Math.round(dur * 10) / 10 } : {}),
      ...(usaLugar ? { lugar } : {}),
      ...(anim?.alvo ? { alvo } : {}),
      ...(anim?.valor && valorNum ? { valor: valorNum } : {}),
    }
    if (ef && ef.status === 'a_conferir') {
      setSalvando(true)
      try { aprovado?.(await apiEfeitos.editar(ef.id, { status: 'aprovado' })) } catch (e) { toast.erro(e); setSalvando(false); return }
      setSalvando(false)
    }
    salvar(x)
  }

  const abas: { valor: Aba; rotulo: string }[] = [
    { valor: 'animacoes', rotulo: 'Animações do app' },
    ...(['sons', 'overlays', 'transicoes', 'elementos'] as CategoriaEfeito[]).map((c) => ({ valor: c as Aba, rotulo: ROTULO_CATEGORIA[c] })),
  ]

  return (
    <Modal aberto fechar={fechar} titulo={editar ? 'Mudar efeito do corte' : 'Adicionar efeito ao corte'} largura="max-w-4xl">
      <div className="mb-3 flex flex-wrap gap-1.5" role="tablist" aria-label="Tipo de efeito">
        {abas.map((a) => <Ficha key={a.valor} ativo={aba === a.valor} onClick={() => { setAba(a.valor); setSel(null); setDur(null) }}>{a.rotulo}</Ficha>)}
      </div>
      <div className="grid grid-cols-1 gap-5 md:grid-cols-[minmax(0,1fr)_300px]">
        {/* lista */}
        <div className="max-h-[510px] min-h-[300px] overflow-y-auto pr-1">
          {aba === 'animacoes' ? (
            <div className="grid grid-cols-3 gap-2.5">
              {animacoes.map((a) => (
                <button key={a.id} type="button" onClick={() => setSel(a.id)} aria-pressed={sel === a.id}
                  className={cx('overflow-hidden rounded-xl border text-left transition-colors', sel === a.id ? 'border-primario-contorno ring-2 ring-primario-contorno/40' : 'border-linha hover:border-linha2')}>
                  <ArteAnimacao id={a.id as IdAnimacao} cortar className="aspect-[4/5] w-full" animar={sel === a.id} alvo={a.alvo && sel === a.id ? alvo : undefined} />
                  <span className="block px-2 py-1.5 text-[13px] font-medium">{a.nome}</span>
                </button>
              ))}
            </div>
          ) : naAba.length === 0 ? (
            <div className="flex h-full min-h-[280px] flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-linha2 px-6 text-center text-[13px] text-texto2">
              Nenhum {ROTULO_CATEGORIA[aba].toLowerCase().replace(/s$/, '')} baixado neste PC ainda.
              {faltaBaixar > 0 && <span className="text-texto3">{faltaBaixar} na lista esperando download.</span>}
              <Link to="/efeitos" className="font-medium text-primario-claro hover:underline">Abrir Efeitos prontos</Link>
            </div>
          ) : (
            <ul className="space-y-1.5">
              {naAba.map((i) => {
                const Icone = ICONE[i.categoria]
                return (
                  <li key={i.id}>
                    <button type="button" onClick={() => { setSel(i.id); setDur(null) }} aria-pressed={sel === i.id}
                      className={cx('flex w-full items-center gap-2.5 rounded-lg border px-3 py-2 text-left transition-colors',
                        sel === i.id ? 'border-primario-contorno bg-primario-fundo' : 'border-linha hover:border-linha2 hover:bg-painel2')}>
                      <Icone className="h-4 w-4 shrink-0 text-texto2" />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-[14px] font-medium">{i.nome}</span>
                        <span className="block truncate text-[12px] text-texto3">{i.licenca}{i.duracao ? ` · ${i.duracao.toLocaleString('pt-BR', { maximumFractionDigits: 1 })} s` : ''}</span>
                      </span>
                      {i.status === 'a_conferir' ? <Selo cor="amarelo">A conferir</Selo> : i.proprio ? <Selo cor="violeta">Seu pack</Selo> : null}
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
        </div>

        {/* prévia e onde entra */}
        <div className="min-w-0">
          {!sel ? (
            <div className="flex h-full min-h-[280px] items-center justify-center rounded-xl border border-dashed border-linha2 px-6 text-center text-[13px] text-texto3">
              Escolha um item à esquerda para ver a prévia e dizer quando ele entra.
            </div>
          ) : (
            <div className="space-y-3.5">
              {anim && (
                <div>
                  <div className="relative mx-auto w-[150px]">
                    {verVideo && urlPreviaAnimacao(anim.id) ? (
                      <video src={urlPreviaAnimacao(anim.id, { valor: valorNum ?? undefined, ...(anim.alvo ? alvo : {}), lugar: anim.lugar ? lugar : undefined }) ?? undefined}
                        autoPlay loop muted playsInline className="aspect-[9/16] w-full rounded-lg bg-black" />
                    ) : (
                      <div className={cx('relative', anim.alvo && 'cursor-crosshair')}
                        onClick={(ev) => {
                          if (!anim.alvo) return
                          const r = (ev.currentTarget as HTMLDivElement).getBoundingClientRect()
                          setAlvo({ x_pct: Math.round(((ev.clientX - r.left) / r.width) * 100), y_pct: Math.round(((ev.clientY - r.top) / r.height) * 100) })
                        }}>
                        <ArteAnimacao id={anim.id} className="aspect-[9/16] w-full rounded-lg" alvo={alvo}
                          valor={valorNum ? `R$ ${valorNum.toLocaleString('pt-BR', { maximumFractionDigits: 2 })}` : 'R$ 340'} />
                      </div>
                    )}
                  </div>
                  <div className="mt-1.5 flex justify-center gap-2">
                    {urlPreviaAnimacao(anim.id) && <Botao tam="sm" variante="fantasma" onClick={() => setVerVideo((v) => !v)}>{verVideo ? 'Ver o desenho' : 'Ver animação de verdade'}</Botao>}
                  </div>
                  {anim.alvo && <p className="text-center text-[12px] text-texto3">Clique no desenho para mostrar onde a {anim.id === 'seta' ? 'seta aponta' : 'roda fica'}.</p>}
                </div>
              )}
              {ef && (
                <div>
                  {ef.categoria === 'sons'
                    ? <audio src={ef.arquivo_url ?? undefined} controls className="w-full" />
                    : ef.duracao == null || /\.(png|jpe?g|webp)(\?|$)/i.test(ef.arquivo_url ?? '')
                      ? <img src={ef.arquivo_url ?? undefined} alt={ef.nome} className="h-[150px] w-full rounded-lg bg-[repeating-conic-gradient(#2a2d36_0_25%,#1d2027_0_50%)] bg-[length:16px_16px] object-contain" />
                      : <video src={ef.arquivo_url ?? undefined} controls muted className="h-[150px] w-full rounded-lg bg-black object-contain" />}
                  <p className="mt-1.5 text-[12px] leading-[17px] text-texto3">{comoEntra(ef)} {ef.credito ? `Crédito: ${ef.credito}` : ''}</p>
                </div>
              )}

              <div>
                <div className="rotulo">Quando entra</div>
                <Segmentado className="w-full" valor={quandoAuto ? 'auto' : 'tempo'} mudar={(v) => setQuandoAuto(v === 'auto')}
                  opcoes={[{ valor: 'auto', rotulo: 'Automático' }, { valor: 'tempo', rotulo: 'No tempo' }]} />
                {quandoAuto ? (
                  <p className="mt-1.5 text-[12px] leading-[17px] text-texto3">{anim ? anim.auto : ef ? COMO_AUTO[ef.categoria] : ''}</p>
                ) : (
                  <div className="mt-2 flex items-center gap-2 text-[13px] text-texto2">
                    <CampoTempo rotulo="Tempo do vídeo pronto" valor={tempo} max={Math.max(duracao, 1)} mudar={setTempo} />
                    <span className="text-[12px] text-texto3">do vídeo pronto (de {Math.floor(duracao / 60)}:{String(Math.round(duracao % 60)).padStart(2, '0')})</span>
                  </div>
                )}
              </div>
              {anim?.valor && (
                <div>
                  <label className="rotulo" htmlFor="ef-valor">Valor (R$)</label>
                  <input id="ef-valor" inputMode="decimal" className={cx('campo num', valorRuim && 'border-erro')} value={valor}
                    onChange={(ev) => setValor(ev.target.value)} placeholder="Vazio = o valor dito na fala" />
                  {valorRuim && <p className="mt-1 text-[12px] text-erro">Use só números (ex.: 412 ou 1.008,69).</p>}
                </div>
              )}
              {usaLugar && (
                <div>
                  <div className="rotulo">Onde fica</div>
                  <Segmentado className="w-full" valor={lugar} mudar={setLugar}
                    opcoes={[{ valor: 'alto', rotulo: 'Acima da cabeça' }, { valor: 'baixo', rotulo: 'Entre rosto e legenda' }]} />
                </div>
              )}
              {usaDur && (
                <Deslizante rotulo="Quanto tempo fica" sufixo=" s" passo={0.1} min={0.3} max={durMax}
                  valor={Math.min(dur ?? durPadrao, durMax)} mudar={(v) => setDur(v)} />
              )}
              <Aviso className="py-2">Depois de adicionar, clique em <b className="font-medium text-texto">Atualizar prévia</b> para ver no corte.</Aviso>
            </div>
          )}
        </div>
      </div>
      <div className="mt-5 flex justify-end gap-2">
        <Botao variante="fantasma" icone={X} onClick={fechar}>Cancelar</Botao>
        <Botao variante="primario" icone={Check} carregando={salvando} disabled={!sel || valorRuim} onClick={confirmar}>
          {editar ? 'Salvar' : ef?.status === 'a_conferir' ? 'Aprovar e adicionar' : 'Adicionar ao corte'}
        </Botao>
      </div>
    </Modal>
  )
}

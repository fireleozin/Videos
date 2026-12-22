// Ajustes de texto, efeito e meme.
import { useEffect, useRef, useState } from 'react'
import { Crosshair, Gauge, Mic, Move, Music, RotateCcw, Repeat, Smile, Snowflake, Sparkles, Type, Vibrate, ZoomIn } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { Item, OpcaoAcervo, Pos } from '../../../api/tiposDestaq'
import { Aviso, Botao, Deslizante, Ficha, Interruptor, Modal, Segmentado } from '../../../components/ui'
import { cx } from '../../../lib/formato'
import { setasRadio } from '../../../lib/teclado'
import { useEditor } from '../editor'
import { NOME_TIPO, duracao, ehNarracao, fraseNaoBaixou, nomeItem } from '../nomes'
import { ListaAcervo } from './Acervo'
import { DoMeuPc } from './DoMeuPc'
import { AVISO_TROCAR, BotoesNaoBaixou, pegarTroca } from './NaoBaixou'
import { Cores, DeslizanteOp, Linha, Secao, abrirNaPrevia, paraEscrever, semFoco, porEEscolher, useGrupo, useLegendaDoCanal, useLento } from './comum'
import { Moldura, TempoNarracao, Tempos, r3 } from './Moldura'
import { janelaFinal, temLugar } from '../../../lib/destaq/edl.ts'

const ICONE: Partial<Record<Item['tipo'], LucideIcon>> = { texto: Type, midia: Smile, zoom: ZoomIn, tremor: Vibrate, congelar: Snowflake, velocidade: Gauge, replay: Repeat }
const COR = { texto: 'text-tl-texto', efeito: 'text-tl-efeito', midia: 'text-tl-meme' }

export function AjusteItem({ item }: { item: Item }) {
  const ed = useEditor()
  const { mandar, escolher } = ed
  const id = useRef(item.id)
  id.current = item.id        // o id provisório vira o de verdade com o campo aberto
  const grupo = useGrupo(`item-${item.id}`)
  const mudar = (campos: Partial<Item>) => mandar([{ op: item.tipo === 'texto' ? 'texto.mudar' : item.tipo === 'midia' ? 'midia.mudar' : 'efeito.mudar', id: id.current, ...campos }], { grupo: `${grupo()}-${Object.keys(campos).join()}` })
  const mover = (n: { video: string; inicio: number; fim: number }) => mandar([{ op: 'item.mover', id: id.current, ...n }], { grupo: `${grupo()}-tempo` })
  const p = { item, mudar }
  const narracao = ehNarracao(item), podeInteiro = item.tipo === 'texto' || (item.tipo === 'midia' && !narracao)
  const verbo = item.midia === 'som' ? 'toca' : 'aparece'
  const inteiro = (v: boolean) => {
    const a = v ? null : ed.agulha()
    mudar(a ? { inteiro: false, video: a.video, inicio: r3(a.s), fim: r3(a.s + 2.5) } : { inteiro: v })
  }
  return (
    <Moldura icone={narracao ? Mic : item.midia === 'som' ? Music : ICONE[item.tipo] ?? Sparkles} cor={narracao ? 'text-texto2' : COR[item.faixa]} nome={item.tipo === 'texto' ? 'Texto' : nomeItem(item)} onde={item} fora
      ligado={item.ligado} ligar={(v) => mandar([{ op: 'item.ligar', id: item.id, ligado: v }])}
      copiar={item.inteiro || narracao ? undefined : () => porEEscolher(ed, { op: 'item.copiar', id: item.id, video: item.video, inicio: item.fim })}
      apagar={() => { mandar([{ op: 'item.apagar', id: item.id }]); escolher(null) }}>
      <div className={cx(!item.ligado && 'opacity-60')}>
        {item.tipo === 'texto' && <AjusteTexto {...p} />}
        {item.tipo === 'midia' && <AjusteMidia {...p} />}
        {item.faixa === 'efeito' && <AjusteEfeito {...p} />}
        {narracao && <Secao><TempoNarracao item={item} mover={(linha) => mandar([{ op: 'item.mover', id: id.current, linha }], { grupo: `${grupo()}-tempo` })} /></Secao>}
        {(podeInteiro || temLugar(item)) && <Secao>
          {podeInteiro && <Interruptor compacto ligado={!!item.inteiro} mudar={inteiro} rotulo="No vídeo todo" descricao={item.inteiro ? `Do começo ao fim. Desligado, ${verbo} por um tempo a partir de onde o vídeo está parado.` : undefined} />}
          {temLugar(item) && <Tempos x={item} mover={mover} semDura={item.tipo === 'transicao'} daGravacao={item.tipo === 'velocidade' || item.tipo === 'replay' || !!item.acrescenta} rotuloDura={item.tipo === 'velocidade' || item.tipo === 'replay' ? 'Pega' : 'Dura'} />}
          {item.tipo === 'velocidade' && <Rende item={item} />}
        </Secao>}
        {item.motivo && <p className="px-3 pb-3 text-[12px] text-texto3">Sugestão do app: {item.motivo}.</p>}
      </div>
    </Moldura>
  )
}
interface P { item: Item; mudar: (c: Partial<Item>) => void }
const Rende = ({ item }: { item: Item }) => <p className="text-[12px] leading-[18px] text-texto3">São {duracao(item.fim - item.inicio)} da gravação, que passam em {duracao((item.fim - item.inicio) / (item.velocidade ?? 0.5))}.</p>

// ------------------------------------------------------------------ texto
const ESTILOS: { id: string; nome: string; css: React.CSSProperties }[] = [
  { id: 'contorno', nome: 'Contorno', css: { color: '#fff', WebkitTextStroke: '3px #000', paintOrder: 'stroke fill' } },
  { id: 'dinheiro', nome: 'Dinheiro', css: { color: '#3EE58A', WebkitTextStroke: '3px #0b1404', paintOrder: 'stroke fill' } },
  { id: 'tarja', nome: 'Tarja', css: { color: '#111', background: '#fff', padding: '1px 6px', borderRadius: 4 } },
]
const ALTURA: Record<string, number> = { alta: 20, media: 44, baixa: 62, auto: 30 }

function CampoTexto({ item, mudar }: P) {
  const [texto, setTexto] = useState(item.texto ?? '')
  const ref = useRef<HTMLTextAreaElement>(null)
  const mandado = useRef(item.texto ?? '')
  const agora = useRef({ texto, mudar })
  agora.current = { texto, mudar }
  const espera = useRef<ReturnType<typeof setTimeout>>()
  const guardar = useRef(() => {
    clearTimeout(espera.current)
    const t = agora.current.texto
    if (!t.trim() || t === mandado.current) return
    mandado.current = t
    agora.current.mudar({ texto: t })
  })
  // mudou por fora (desfazer, chat, outra janela)
  useEffect(() => { if (item.texto !== undefined && item.texto !== mandado.current) { mandado.current = item.texto; setTexto(item.texto) } }, [item.texto])
  // fechar ou recarregar a página também guarda. Na captura: antes de o controle guardar a fila, no mesmo aviso
  useEffect(() => { const g = guardar.current; window.addEventListener('pagehide', g, true); return () => { window.removeEventListener('pagehide', g, true); g() } }, [])
  useEffect(() => {
    if (paraEscrever.id === null) return
    const t = setTimeout(() => { paraEscrever.id = null; ref.current?.focus({ preventScroll: true }); ref.current?.select(); ref.current?.scrollIntoView({ block: 'nearest' }) }, 0)
    return () => clearTimeout(t)
  }, [])
  const linhas = Math.min(5, Math.max(2, texto.split('\n').length))
  return (
    <label className="block text-[13px] text-texto2">O que aparece na tela
      <textarea ref={ref} rows={linhas} maxLength={200} value={texto} className="campo mt-1.5 resize-none text-[15px] leading-6 text-texto"
        onChange={(e) => { setTexto(e.target.value); clearTimeout(espera.current); espera.current = setTimeout(guardar.current, 350) }}
        onBlur={() => { if (!texto.trim()) setTexto(mandado.current); else guardar.current() }}
        onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); e.currentTarget.blur() } }} />
      {!texto.trim() && <span className="mt-1 block text-[12px] text-texto3" role="status">Escreva alguma coisa. Para tirar o texto, use Apagar.</span>}
    </label>
  )
}

function AjusteTexto({ item, mudar }: P) {
  const { projeto } = useEditor()
  const canal = useLegendaDoCanal(projeto.canal)
  const estilo = item.estilo ?? 'contorno', ids = ESTILOS.map((x) => x.id)
  return (
    <>
      <Secao>
        <CampoTexto item={item} mudar={mudar} />
        <Linha rotulo="Estilo">
          <div role="radiogroup" aria-label="Estilo do texto" className="grid grid-cols-3 gap-1.5">
            {ESTILOS.map((x) => (
              <button key={x.id} type="button" role="radio" aria-checked={x.id === estilo} tabIndex={x.id === estilo ? 0 : -1} onClick={() => mudar({ estilo: x.id })} onKeyDown={(e) => setasRadio(e, ids, x.id, (v) => mudar({ estilo: v }))}
                className={cx('rounded-[10px] border p-1 transition-colors', x.id === estilo ? 'border-primario-borda bg-primario-fundo shadow-[0_0_0_1px_rgb(var(--primario-borda))]' : 'border-linha bg-painel2 hover:border-linha2')}>
                <span className="flex h-10 items-center justify-center overflow-hidden rounded-md bg-[linear-gradient(160deg,#3a3f46,#14161a_75%)]" aria-hidden>
                  <span className="text-[14px] font-black leading-5" style={{ fontFamily: 'Montserrat, "Inter Variable", sans-serif', fontFeatureSettings: 'normal', ...x.css }}>{x.id === 'dinheiro' ? 'R$ 300' : 'OLHA'}</span>
                </span>
                <span className="block pt-1 text-[12px] leading-4 text-texto">{x.nome}</span>
              </button>
            ))}
          </div>
        </Linha>
        <Cores rotulo="Cor" valor={item.cor ?? null} padrao="A do estilo" doCanal={canal.cor_destaque} mudar={(cor) => mudar({ cor })} />
        <DeslizanteOp rotulo="Tamanho" valor={item.tamanho ?? 100} min={40} max={250} passo={5} mudar={(tamanho) => mudar({ tamanho })} />
      </Secao>
      <Secao>
        <Posicao item={item} mudar={mudar} />
        <Linha rotulo="Como entra"><Segmentado tam="sm" className="w-full" valor={item.animacao ?? 'pop'} mudar={(animacao) => mudar({ animacao })} opcoes={[{ valor: 'pop', rotulo: 'Pulando' }, { valor: 'aparecer', rotulo: 'Aparecendo' }, { valor: 'nenhuma', rotulo: 'Direto' }]} /></Linha>
      </Secao>
    </>
  )
}

/** Alta, meio e baixa; "Livre" mostra os dois eixos (e dá para arrastar na prévia). */
function Posicao({ item, mudar, auto }: P & { auto?: boolean }) {
  const pos: Pos = item.pos ?? { modo: auto ? 'auto' : 'alta' }
  const livre = { modo: 'livre' as const, x_pct: Math.round(pos.x_pct ?? 50), y_pct: Math.round(pos.y_pct ?? ALTURA[pos.modo] ?? 30), ...(pos.larg_pct ? { larg_pct: pos.larg_pct } : {}) }
  const por = (modo: Pos['modo']) => mudar({ pos: modo === 'livre' ? livre : { modo, ...(pos.larg_pct ? { larg_pct: pos.larg_pct } : {}) } })
  return (
    <>
      <Linha rotulo="Lugar na tela">
        <Segmentado tam="sm" className="w-full [&_button]:!px-1.5" valor={pos.modo === 'auto' && !auto ? 'alta' : pos.modo} mudar={por}
          opcoes={[...(auto ? [{ valor: 'auto' as const, rotulo: 'Auto' }] : []), { valor: 'alta', rotulo: 'Alto' }, { valor: 'media', rotulo: 'Meio' }, { valor: 'baixa', rotulo: 'Baixo' }, { valor: 'livre', rotulo: 'Livre' }]} />
        {pos.modo === 'livre' && <p className="mt-1.5 flex items-center gap-1.5 text-[12px] text-texto3"><Move className="h-3.5 w-3.5 shrink-0" aria-hidden />Arraste em cima do vídeo ou use as barras.</p>}
        {pos.modo === 'auto' && auto && <p className="mt-1 text-[12px] text-texto3">O app foge do rosto e da legenda.</p>}
      </Linha>
      {pos.modo === 'livre' && (
        <>
          <DeslizanteOp rotulo="Para os lados" valor={livre.x_pct} min={0} max={100} mostrar={(v) => (v === 50 ? 'no centro' : v < 50 ? `${50 - v}% à esquerda` : `${v - 50}% à direita`)} mudar={(x_pct) => mudar({ pos: { ...livre, x_pct } })} />
          <DeslizanteOp rotulo="Altura" valor={100 - livre.y_pct} min={0} max={100} mudar={(v) => mudar({ pos: { ...livre, y_pct: 100 - v } })} />
        </>
      )}
    </>
  )
}

// ------------------------------------------------------------------ efeitos
const FORCAS = [{ valor: 'leve', rotulo: 'Leve' }, { valor: 'media', rotulo: 'Média' }, { valor: 'forte', rotulo: 'Forte' }] as const
const VELOCIDADES = [0.25, 0.5, 0.75, 1.5, 2, 4, 8, 16]
/** barra em escala de dobro: 0,25x · 1x · 16x */
const DEGRAUS = [0.25, 0.3, 0.4, 0.5, 0.6, 0.75, 0.9, 1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4, 5, 6, 8, 10, 12, 16]
const vx = (v: number) => `${String(v).replace('.', ',')}x`

function Velocidade({ item, mudar }: P) {
  const v = item.velocidade ?? 0.5
  const perto = (x: number) => DEGRAUS.reduce((m, d, k) => (Math.abs(d - x) < Math.abs(DEGRAUS[m] - x) ? k : m), 0)
  const [local, setLocal] = useState<number | null>(null)
  const enviar = useLento((x: number) => mudar({ velocidade: x }), 160)
  useEffect(() => setLocal(null), [v])
  const k = local ?? perto(v)
  return (
    <>
      <Deslizante rotulo={v < 1 ? 'Mais devagar' : 'Mais rápido'} valor={k} min={0} max={DEGRAUS.length - 1} mostrar={vx(local === null ? v : DEGRAUS[k])} mudar={(x) => { setLocal(x); enviar(DEGRAUS[x]) }} />
      <div className="grid grid-cols-4 gap-1.5" role="group" aria-label="Velocidades prontas">
        {VELOCIDADES.map((x) => <Ficha key={x} ativo={Math.abs(x - v) < 0.01} onClick={() => mudar({ velocidade: x })} className="num justify-center !px-0">{vx(x)}</Ficha>)}
      </div>
      {v > 4 && <Aviso>Acima de 4x o som some: a fala ficaria impossível de entender.</Aviso>}
      <Interruptor compacto ligado={!!item.rampa} mudar={(rampa) => mudar({ rampa })} rotulo="Entra e sai aos poucos" descricao="A velocidade muda devagar, sem tranco." />
    </>
  )
}

const TRANSICOES = [{ valor: 'flash', rotulo: 'Clarão' }, { valor: 'preto', rotulo: 'Escurece' }, { valor: 'zoom', rotulo: 'Zoom' }, { valor: 'desfoque', rotulo: 'Embaça' }, { valor: 'glitch', rotulo: 'Falha de TV' }]
function AjusteEfeito({ item, mudar }: P) {
  const dur = item.fim - item.inicio
  switch (item.tipo) {
    case 'zoom': return (
      <Secao>
        <Linha rotulo="Força"><Segmentado tam="sm" className="w-full [&_button]:!px-1.5" valor={item.intensidade ?? 'media'} mudar={(intensidade) => mudar({ intensidade })} opcoes={[{ valor: 'suave', rotulo: 'Suave' }, ...FORCAS]} /></Linha>
        <Interruptor compacto ligado={!!item.fica} mudar={(fica) => mudar({ fica })} rotulo="Segura até o fim" descricao="Fica perto pelo tempo todo, sem voltar antes." />
        <PontoDoZoom item={item} mudar={mudar} />
        {dur > 4.05 && !item.fica && <Aviso tipo="alerta" acao={<Botao tam="sm" onClick={() => mudar({ fica: true })}>Segurar</Botao>}>O zoom que vai e volta dura até 4 s.</Aviso>}
      </Secao>
    )
    case 'tremor': return <Secao><Linha rotulo="Força"><Segmentado tam="sm" className="w-full" valor={item.intensidade === 'suave' ? 'leve' : item.intensidade ?? 'media'} mudar={(intensidade) => mudar({ intensidade })} opcoes={[...FORCAS]} /></Linha></Secao>
    case 'congelar': return (
      <Secao>
        <Interruptor compacto ligado={!!item.acrescenta} mudar={(acrescenta) => mudar({ acrescenta })} rotulo="Acrescenta tempo" descricao={item.acrescenta ? 'O vídeo para por inteiro e continua de onde parou.' : 'Só a imagem para; a fala continua por cima.'} />
        <Interruptor compacto ligado={item.zoom_lento !== false} mudar={(zoom_lento) => mudar({ zoom_lento })} rotulo="Aproxima devagar" />
      </Secao>
    )
    case 'velocidade': return <Secao><Velocidade item={item} mudar={mudar} /></Secao>
    case 'replay': return (
      <Secao>
        <p className="text-[13px] leading-5 text-texto2">Repete este momento logo depois.</p>
        <Linha rotulo="Quantas vezes"><Segmentado tam="sm" className="w-full" valor={String(item.vezes ?? 1)} mudar={(v) => mudar({ vezes: Number(v) })} opcoes={[1, 2, 3, 4].map((n) => ({ valor: String(n), rotulo: n }))} /></Linha>
        <Linha rotulo="Na repetição"><Segmentado tam="sm" className="w-full" valor={String(item.velocidade ?? 0.7)} mudar={(v) => mudar({ velocidade: Number(v) })} opcoes={[{ valor: '0.5', rotulo: 'Bem lenta' }, { valor: '0.7', rotulo: 'Lenta' }, { valor: '1', rotulo: 'Normal' }]} /></Linha>
      </Secao>
    )
    case 'transicao': return (
      <Secao><Linha rotulo="Como troca de cena">
        <div role="group" aria-label="Como troca de cena" className="flex flex-wrap gap-1.5">{TRANSICOES.map((x) => <Ficha key={x.valor} ativo={(item.estilo ?? 'flash') === x.valor} onClick={() => mudar({ estilo: x.valor })}>{x.rotulo}</Ficha>)}</div>
      </Linha></Secao>
    )
    case 'raiva': return <Secao><p className="text-[13px] leading-5 text-texto2">A imagem fica vermelha e treme, com um som forte.</p></Secao>
    case 'continua': return <Secao><p className="text-[13px] leading-5 text-texto2">A imagem para, aparece a seta “To be continued” e a música toca. Fica melhor no fim do vídeo.</p></Secao>
    default: return <Secao><p className="text-[13px] text-texto2">{NOME_TIPO[item.tipo] ?? 'Efeito'}</p></Secao>
  }
}

/** Em volta de que ponto o zoom cresce: a pessoa toca nele, em cima do vídeo. */
function PontoDoZoom({ item, mudar }: P) {
  const ed = useEditor()
  // o ponto se escolhe na imagem do zoom: fora dele, vai até lá
  const escolherPonto = () => {
    const j = janelaFinal(ed.edl, item), t = ed.relogio.t
    if (j && (t < j[0] || t > j[1])) ed.relogio.ir(j[0] + Math.min(0.3, (j[1] - j[0]) / 2))
    abrirNaPrevia(ed, 'destaq:mirar-zoom', { tipo: 'item', id: item.id })
  }
  const mirado = item.x_pct != null || item.y_pct != null, alto = ed.largura === 'celular' ? '!h-11' : undefined
  return (
    <Linha rotulo="Aproxima em">
      <div className="flex flex-wrap items-center gap-1.5">
        <Botao tam="sm" icone={Crosshair} className={cx('flex-1', alto)} {...semFoco} onClick={escolherPonto}>{mirado ? 'Escolher outro ponto' : 'Escolher o ponto'}</Botao>
        {mirado && <Botao tam="sm" variante="fantasma" icone={RotateCcw} className={alto} {...semFoco} onClick={() => mudar({ x_pct: 50, y_pct: 40 })}>Voltar ao meio</Botao>}
      </div>
      <p className="mt-1 text-[12px] leading-[18px] text-texto2">{mirado && !(item.x_pct === 50 && item.y_pct === 40) ? 'No ponto que você tocou.' : 'No meio da imagem.'}</p>
    </Linha>
  )
}

// ------------------------------------------------------------------ meme e som
const volume = (db: number) => `${Math.round(10 ** (db / 20) * 100)}%`
function AjusteMidia({ item, mudar }: P) {
  const [trocar, setTrocar] = useState(false)
  const { largura } = useEditor()
  // "Trocar" pedido na linha do tempo ou em Gerar
  useEffect(() => {
    const f = () => { if (pegarTroca(item.id)) setTrocar(true) }
    f()
    window.addEventListener(AVISO_TROCAR, f)
    return () => window.removeEventListener(AVISO_TROCAR, f)
  }, [item.id])
  const narracao = ehNarracao(item), visual = item.midia !== 'som', som = item.midia !== 'imagem'
  const comeco = item.comeco ?? 0
  const usar = (x: OpcaoAcervo, baixar: boolean) => { setTrocar(false); mudar({ origem: x.origem, ref: x.ref, nome: x.nome, midia: x.midia, comeco: 0, estado: baixar ? 'esperando' : 'pronto', ...(x.dur && temLugar(item) ? { fim: item.inicio + Math.max(0.2, x.dur) } : {}) }) }
  return (
    <>
      <Secao>
        {item.estado === 'esperando' && <Aviso titulo="Baixando">Entra no vídeo assim que chegar. Se você gerar antes, o vídeo sai sem ele.</Aviso>}
        {item.estado === 'erro' && (
          <Aviso tipo="erro">
            {fraseNaoBaixou(nomeItem(item))}
            <span className="mt-2 flex flex-wrap gap-1.5"><BotoesNaoBaixou item={item} /></span>
          </Aviso>
        )}
        {visual && <Posicao item={item} mudar={mudar} auto />}
        {visual && <DeslizanteOp rotulo="Tamanho" valor={item.pos?.larg_pct ?? 30} min={10} max={100} passo={2} sufixo="% da tela" mudar={(larg_pct) => mudar({ pos: { ...(item.pos ?? { modo: 'auto' }), larg_pct } })} />}
        {som && !narracao && <Interruptor compacto ligado={!item.mudo} mudar={(v) => mudar({ mudo: !v })} rotulo="Com som" />}
        {som && !item.mudo && <DeslizanteOp rotulo="Volume" valor={item.volume_db ?? 0} min={-24} max={12} mostrar={volume} mudar={(volume_db) => mudar({ volume_db })} />}
        {narracao && <DeslizanteOp rotulo="Som do vídeo enquanto ela toca" valor={item.abaixar_original_db ?? 0} min={-40} max={0} mostrar={(v) => (v <= -40 ? 'sem som' : v === 0 ? 'normal' : volume(v))} mudar={(v) => mudar({ abaixar_original_db: v <= -40 ? -60 : v })} />}
        {som && <DeslizanteOp rotulo="Pula o começo" valor={comeco} min={0} max={Math.max(10, Math.ceil(comeco))} passo={0.1} mostrar={(v) => (v ? duracao(v) : 'não')} mudar={(v) => mudar({ comeco: v })} />}
        {!narracao && item.estado !== 'erro' && <Botao tam="sm" className="w-full" onClick={() => setTrocar(true)}>Trocar por outro</Botao>}
      </Secao>
      <Modal aberto={trocar} fechar={() => setTrocar(false)} titulo={visual ? 'Trocar por outro meme' : 'Trocar por outro som'} semPadding>
        <div className="flex h-[min(60dvh,480px)] flex-col pt-3">
          <div className="shrink-0 px-3 pb-2.5"><DoMeuPc dedo={largura === 'celular'} trazer={(x) => usar(x, false)} /></div>
          <ListaAcervo qual={visual ? 'meme' : 'som'} verbo="Usar" dedo={largura === 'celular'} escolher={usar} />
        </div>
      </Modal>
    </>
  )
}

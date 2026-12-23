import { createContext, useCallback, useContext, useEffect, useId, useRef, useState } from 'react'
import type { ButtonHTMLAttributes, ReactNode, SelectHTMLAttributes } from 'react'
import { createPortal } from 'react-dom'
import { AlertTriangle, Check, ChevronDown, Copy, Info, Loader2, Minus, PlugZap, Plus, RotateCcw, Save, Undo2, X, XCircle } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { copiar, cx } from '../lib/formato'
import { useToast } from './Toast'
import { useApp } from '../lib/contexto'
import { ehErroDeRede } from '../api/client'
import { setasRadio } from '../lib/teclado'
import { useCores } from '../lib/tema'

// ------------------------------------------------------------------ botão
type Variante = 'primario' | 'secundario' | 'fantasma' | 'perigo' | 'suave'
const VAR: Record<Variante, string> = {
  primario: 'bg-primario text-primario-texto hover:bg-primario-hover active:bg-primario-pressionado shadow-botao disabled:bg-painel3 disabled:text-texto3 disabled:shadow-none',
  secundario: 'bg-painel2 text-texto border border-linha hover:border-linha2 hover:bg-painel3 disabled:bg-desligado',
  fantasma: 'text-texto2 border border-linha/70 hover:text-texto hover:bg-painel2 hover:border-linha2',
  perigo: 'bg-erro/10 text-erro border border-erro/30 hover:bg-erro/20',
  suave: 'bg-primario-fundo text-primario-claro hover:bg-primario-fundo',
}
const TAM = { sm: 'h-8 px-2.5 text-[13px] gap-1.5', md: 'h-9 px-3.5 text-[14px] gap-2', lg: 'h-11 px-5 text-[15px] gap-2' }

export function Botao({
  variante = 'secundario', tam = 'md', icone: Icone, carregando, children, className, ...p
}: ButtonHTMLAttributes<HTMLButtonElement> & { variante?: Variante; tam?: keyof typeof TAM; icone?: LucideIcon; carregando?: boolean }) {
  return (
    <button
      type="button"
      {...p}
      disabled={p.disabled || carregando}
      className={cx(
        'inline-flex shrink-0 items-center justify-center whitespace-nowrap rounded-[10px] font-medium transition-[background-color,border-color,color,transform] duration-150 active:scale-[.97] disabled:cursor-not-allowed disabled:active:scale-100',
        variante !== 'primario' && 'disabled:opacity-60', VAR[variante], TAM[tam], className,
      )}
    >
      {carregando ? <Loader2 className="h-4 w-4 shrink-0 animate-spin" /> : Icone ? <Icone className="h-4 w-4 shrink-0" strokeWidth={2} /> : null}
      {children}
    </button>
  )
}

export function BotaoIcone({ icone: Icone, rotulo, className, ativo, ...p }:
  ButtonHTMLAttributes<HTMLButtonElement> & { icone: LucideIcon; rotulo: string; ativo?: boolean }) {
  return (
    <button
      type="button"
      aria-label={rotulo}
      title={rotulo}
      {...p}
      className={cx(
        'inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-texto2 transition-[background-color,color,transform] duration-150 hover:bg-painel3 hover:text-texto active:scale-[.97] disabled:opacity-40',
        ativo && 'bg-primario-fundo text-primario-claro',
        className,
      )}
    >
      <Icone className="h-4 w-4" />
    </button>
  )
}

export function BotaoCopiar({ texto, rotulo, tam = 'sm', variante = 'secundario', className }:
  { texto: string; rotulo: string; tam?: 'sm' | 'md'; variante?: Variante; className?: string }) {
  const [ok, setOk] = useState(false)
  const toast = useToast()
  return (
    <Botao
      tam={tam}
      variante={variante}
      icone={ok ? Check : Copy}
      className={cx(ok && '!border !border-sucesso/30 !bg-sucesso/15 !text-sucesso', className)}
      onClick={async () => {
        if (await copiar(texto)) {
          setOk(true)
          setTimeout(() => setOk(false), 1600)
        } else toast.erro('Não consegui copiar. Selecione o texto e use Ctrl+C.')
      }}
    >
      {/* os dois rótulos na mesma célula: a largura do botão não muda ao copiar */}
      <span className="grid [&>span]:col-start-1 [&>span]:row-start-1">
        <span className={cx(ok && 'invisible')}>{rotulo}</span>
        <span className={cx(!ok && 'invisible')} aria-hidden={!ok}>Copiado</span>
      </span>
    </Botao>
  )
}

// ------------------------------------------------------------------ cartões e títulos
export function Cartao({ children, className, ...p }: React.HTMLAttributes<HTMLDivElement>) {
  return <div {...p} className={cx('cartao', className)}>{children}</div>
}

export function TituloSecao({ titulo, descricao, acao, icone: Icone }:
  { titulo: string; descricao?: ReactNode; acao?: ReactNode; icone?: LucideIcon }) {
  return (
    <div className="mb-4 flex items-start justify-between gap-4">
      <div className="min-w-0">
        <h2 className="flex items-center gap-2 font-titulo text-[17px] font-bold tracking-[-0.02em] text-texto">
          {Icone && <Icone className="h-[18px] w-[18px] text-texto2" />}
          {titulo}
        </h2>
        {descricao && <p className="mt-1 max-w-[68ch] text-[13px] leading-5 text-texto2">{descricao}</p>}
      </div>
      {acao}
    </div>
  )
}

export function Pagina({ titulo, descricao, acoes, children, larga, compacta, chamada, olho }:
  { titulo: string; descricao?: ReactNode; acoes?: ReactNode; children: ReactNode; larga?: boolean
    /** título-chamada grande (estilo Rolo, ex.: "5 cortes prontos. Bora aprovar?"): o `titulo` vira a etiqueta de cima */
    chamada?: ReactNode
    /** etiqueta em caixa alta acima do título (padrão: nada; com `chamada`, o próprio `titulo`) */
    olho?: ReactNode
    /** cabeçalho baixo: ações na linha do título e a descrição (chips) logo abaixo, na largura toda */
    compacta?: boolean }) {
  if (compacta) {
    return (
      <div className={cx('mx-auto w-full px-8 pb-16 pt-5', larga ? 'max-w-[1560px]' : 'max-w-[1240px]')}>
        <div className="mb-4">
          <div className="flex items-center justify-between gap-6">
            <h1 className="min-w-0 truncate font-titulo text-[30px] font-extrabold leading-[36px] tracking-[-0.035em] text-texto max-[1279px]:text-[25px]" title={titulo}>{titulo}</h1>
            {acoes && <div className="flex shrink-0 items-center gap-1">{acoes}</div>}
          </div>
          {descricao && <div className="mt-1.5 text-[14px] leading-6 text-texto2">{descricao}</div>}
        </div>
        {children}
      </div>
    )
  }
  return (
    <div className={cx('mx-auto w-full px-8 pb-16 pt-6', larga ? 'max-w-[1560px]' : 'max-w-[1240px]')}>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-x-6 gap-y-3 xl:mb-6">
        <div className="min-w-0">
          {/* títulos em Sora, como no protótipo Rolo: peso 800 e letras mais juntas */}
          {(olho || chamada) && <p className="mb-2 text-olho uppercase text-texto2">{olho ?? titulo}</p>}
          {chamada
            ? <h1 className="max-w-[820px] text-balance font-titulo text-[clamp(36px,3.4vw,50px)] font-extrabold leading-[1.04] tracking-[-0.045em] text-texto mini:text-[32px]">{chamada}</h1>
            : <h1 className="font-titulo text-[32px] font-extrabold leading-[38px] tracking-[-0.035em] text-texto">{titulo}</h1>}
          {descricao && <div className="mt-1.5 max-w-[72ch] text-[14px] leading-6 text-texto2">{descricao}</div>}
        </div>
        {acoes && <div className="flex shrink-0 items-center gap-2">{acoes}</div>}
      </div>
      {children}
    </div>
  )
}

/** Horário "de placar" (estilo Rolo): "09:00" vira 09 grande com um "h" pequeno; "09:30" fica inteiro. Sora 800. */
export function HoraPlacar({ hora, className, tamH = '.42em' }: { hora: string; className?: string; tamH?: string }) {
  const [hh, mm] = hora.split(':')
  return (
    <span className={cx('num inline-flex items-baseline font-titulo font-extrabold leading-none tracking-[-0.05em]', className)} aria-label={hora}>
      {mm === '00' || mm === undefined
        ? <>{hh}<span aria-hidden className="ml-[0.04em] tracking-normal" style={{ fontSize: tamH }}>h</span></>
        : <>{hh}:{mm}</>}
    </span>
  )
}

/** Contador grande de placar (estilo Rolo): "04" grande e "/05" menor, em Sora 800. */
export function Placar({ n, de, className }: { n: number; de: number; className?: string }) {
  const dd = (x: number) => String(x).padStart(2, '0')
  return (
    <span className={cx('num inline-flex items-baseline font-titulo font-extrabold leading-none tracking-[-0.06em]', className)} aria-label={`${n} de ${de}`}>
      <span aria-hidden>{dd(n)}</span><span aria-hidden className="ml-0.5 text-[.42em] tracking-[-0.02em] text-texto2">/{dd(de)}</span>
    </span>
  )
}

// ------------------------------------------------------------------ formulário
export function Campo({ rotulo, ajuda, children, className, htmlFor }:
  { rotulo?: ReactNode; ajuda?: ReactNode; children: ReactNode; className?: string; htmlFor?: string }) {
  return (
    <div className={className}>
      {rotulo && <label htmlFor={htmlFor} className="rotulo">{rotulo}</label>}
      {children}
      {ajuda && <p className="mt-1.5 text-[12px] leading-[18px] text-texto3">{ajuda}</p>}
    </div>
  )
}

export function Selecao({ className, children, ...p }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <div className={cx('relative', className)}>
      <select {...p} className="campo cursor-pointer appearance-none pr-9">{children}</select>
      <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-texto3" />
    </div>
  )
}

export function Interruptor({ ligado, mudar, rotulo, descricao, desativado, compacto, estados, ariaLabel }:
  { ligado: boolean; mudar: (v: boolean) => void; rotulo?: ReactNode; descricao?: ReactNode; desativado?: boolean; compacto?: boolean
    /** rótulo fixo ao lado da chave (ex.: { ligado: 'Usar nos lotes', desligado: 'Usar nos lotes' }); o estado vem do desenho da chave */
    estados?: { ligado: string; desligado: string }; ariaLabel?: string }) {
  const id = useId()
  const idRotulo = `${id}-r`
  const idDesc = `${id}-d`
  // ligada: preenchida com a cor do tema e a bolinha escura com ✓; desligada: cinza com a bolinha apagada.
  // A área de clique tem 32 px de altura (a chave desenhada tem 24).
  const botao = (
    <button
      type="button"
      role="switch"
      aria-checked={ligado}
      aria-label={ariaLabel}
      aria-labelledby={!ariaLabel && (rotulo || estados) ? idRotulo : undefined}
      aria-describedby={descricao ? idDesc : undefined}
      disabled={desativado}
      onClick={() => mudar(!ligado)}
      className="group/int -my-1 inline-flex h-8 w-[46px] shrink-0 items-center justify-center rounded-full disabled:cursor-not-allowed disabled:opacity-50"
    >
      <span className={cx('relative inline-flex h-[24px] w-[42px] items-center rounded-full border transition-colors',
        ligado ? 'border-primario-contorno bg-primario' : 'border-contorno bg-painel3 group-hover/int:border-texto3')}>
        <span className={cx('flex h-[18px] w-[18px] items-center justify-center rounded-full shadow transition-transform',
          ligado ? 'translate-x-[20px] bg-primario-texto' : 'translate-x-[2px] bg-texto3')}>
          {ligado && <Check className="h-3 w-3 text-primario" strokeWidth={3.5} aria-hidden />}
        </span>
      </span>
    </button>
  )
  if (estados && !rotulo) {
    return (
      <label className={cx('inline-flex items-center gap-2', desativado ? 'cursor-not-allowed opacity-60' : 'cursor-pointer')}>
        <span id={idRotulo} className="text-[13px] font-medium text-texto">{ligado ? estados.ligado : estados.desligado}</span>
        {botao}
      </label>
    )
  }
  if (!rotulo) return botao
  return (
    <label className={cx('flex cursor-pointer items-start justify-between gap-4', compacto ? 'py-1' : 'py-2')}>
      <span className="min-w-0">
        <span id={idRotulo} className="block text-[14px] text-texto">{rotulo}</span>
        {descricao && <span id={idDesc} className="mt-0.5 block text-[12px] leading-[18px] text-texto3">{descricao}</span>}
      </span>
      <span className="pt-0.5">{botao}</span>
    </label>
  )
}

/** Abas de uma tela (Configurações, Estilo dos vídeos): sublinhado na cor do tema, setas do teclado trocam de aba. */
export function Abas<T extends string>({ abas, valor, mudar, rotulo, fixa, className, idBase = 'aba' }:
  { abas: { id: T; nome: string; icone?: LucideIcon }[]; valor: T; mudar: (v: T) => void; rotulo: string
    /** gruda no topo ao rolar (telas longas) */
    fixa?: boolean; className?: string; idBase?: string }) {
  const refs = useRef<(HTMLButtonElement | null)[]>([])
  const tecla = (e: React.KeyboardEvent, i: number) => {
    const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (!d) return
    e.preventDefault()
    const n = (i + d + abas.length) % abas.length
    mudar(abas[n].id)
    refs.current[n]?.focus()
  }
  return (
    <div role="tablist" aria-label={rotulo}
      className={cx('flex gap-1 overflow-x-auto overflow-y-hidden border-b border-linha', fixa && 'sticky top-0 z-20 -mx-8 bg-barra px-8 backdrop-blur', className)}>
      {abas.map((x, i) => {
        const ativa = x.id === valor
        return (
          <button key={x.id} ref={(el) => { refs.current[i] = el }} type="button" role="tab" id={`${idBase}-${x.id}`} aria-selected={ativa}
            aria-controls={`${idBase}-painel-${x.id}`} tabIndex={ativa ? 0 : -1}
            onClick={() => mudar(x.id)} onKeyDown={(e) => tecla(e, i)}
            className={cx('relative inline-flex h-11 shrink-0 items-center gap-2 whitespace-nowrap rounded-t-lg px-3.5 text-[14px] transition-colors',
              ativa ? 'font-semibold text-texto' : 'text-texto2 hover:bg-painel2/60 hover:text-texto')}>
            {x.icone && <x.icone className={cx('h-4 w-4', ativa ? 'text-primario-claro' : 'text-texto3')} />}
            {x.nome}
            {ativa && <span className="absolute inset-x-2 -bottom-px h-[3px] rounded-full bg-primario-contorno" aria-hidden />}
          </button>
        )
      })}
    </div>
  )
}

/** Barra fixa no rodapé quando há mudanças não salvas (Configurações e Estilo dos vídeos usam a mesma). */
export function BarraSalvar({ mudou, salvando, salvar, desfazer, rotulo = 'Salvar', texto = 'Você tem mudanças não salvas.' }:
  { mudou: boolean; salvando?: boolean; salvar: () => void; desfazer: () => void; rotulo?: string; texto?: string }) {
  if (!mudou) return null
  return (
    <div className="sticky bottom-0 z-20 -mx-8 mt-6 flex animate-entra items-center justify-between border-t border-linha bg-barra px-8 py-3.5 backdrop-blur">
      <span className="flex items-center gap-2 text-[14px] text-texto2"><span className="h-2 w-2 rounded-full bg-atencao" aria-hidden />{texto}</span>
      <div className="flex gap-2">
        <Botao variante="fantasma" icone={Undo2} onClick={desfazer}>Desfazer</Botao>
        <Botao variante="primario" icone={Save} carregando={salvando} onClick={salvar}>{rotulo}</Botao>
      </div>
    </div>
  )
}

export function Segmentado<T extends string>({ opcoes, valor, mudar, tam = 'md', className }:
  { opcoes: { valor: T; rotulo: ReactNode; icone?: LucideIcon }[]; valor: T; mudar: (v: T) => void; tam?: 'sm' | 'md'; className?: string }) {
  return (
    <div role="radiogroup" className={cx('inline-flex flex-wrap rounded-[10px] border border-linha bg-painel2 p-0.5', className)}>
      {opcoes.map((o) => (
        <button
          key={o.valor}
          type="button"
          role="radio"
          aria-checked={valor === o.valor}
          tabIndex={valor === o.valor || !opcoes.some((x) => x.valor === valor) ? 0 : -1}
          onKeyDown={(e) => setasRadio(e, opcoes.map((x) => x.valor), valor, mudar)}
          onClick={() => mudar(o.valor)}
          className={cx(
            'inline-flex flex-1 items-center justify-center gap-1.5 whitespace-nowrap rounded-lg font-medium transition-[background-color,color,transform] duration-150 active:scale-[.97]',
            tam === 'sm' ? 'h-8 px-2.5 text-[13px]' : 'h-9 px-3 text-[13px]',
            valor === o.valor ? 'bg-escolhido text-texto shadow-marcado' : 'text-texto2 hover:text-texto',
          )}
        >
          {o.icone && <o.icone className="h-3.5 w-3.5" />}
          {o.rotulo}
        </button>
      ))}
    </div>
  )
}

export function Ficha({ ativo, onClick, children, className, titulo }:
  { ativo?: boolean; onClick?: () => void; children: ReactNode; className?: string; titulo?: string }) {
  return (
    <button
      type="button"
      title={titulo}
      aria-pressed={ativo}
      onClick={onClick}
      className={cx(
        'inline-flex h-8 items-center gap-1.5 rounded-full border px-3 text-[13px] transition-[background-color,border-color,color,transform] duration-150 active:scale-[.97]',
        ativo ? 'border-primario-borda bg-primario-fundo text-texto' : 'border-linha bg-painel2 text-texto2 hover:border-linha2 hover:text-texto',
        className,
      )}
    >
      {children}
    </button>
  )
}

export function Contador({ valor, mudar, min = 1, max = 20, sufixo }:
  { valor: number; mudar: (v: number) => void; min?: number; max?: number; sufixo?: string }) {
  return (
    <div className="inline-flex h-9 items-center rounded-[10px] border border-contorno bg-campo">
      <button type="button" aria-label="Menos" disabled={valor <= min} onClick={() => mudar(Math.max(min, valor - 1))}
        className="flex h-full w-9 items-center justify-center text-texto2 hover:text-texto disabled:opacity-30"><Minus className="h-4 w-4" /></button>
      <span className="num min-w-[76px] text-center text-[14px] font-medium">{valor}{sufixo && <span className="font-normal text-texto2"> {sufixo}</span>}</span>
      <button type="button" aria-label="Mais" disabled={valor >= max} onClick={() => mudar(Math.min(max, valor + 1))}
        className="flex h-full w-9 items-center justify-center text-texto2 hover:text-texto disabled:opacity-30"><Plus className="h-4 w-4" /></button>
    </div>
  )
}

export function Deslizante({ valor, mudar, min, max, passo = 1, sufixo = '%', rotulo }:
  { valor: number; mudar: (v: number) => void; min: number; max: number; passo?: number; sufixo?: string; rotulo: string }) {
  const pct = ((valor - min) / (max - min)) * 100
  return (
    <div>
      <div className="-mb-1 flex items-center justify-between text-[13px]">
        <span className="text-texto2">{rotulo}</span>
        <span className="num text-texto">{valor}{sufixo}</span>
      </div>
      <input
        type="range" min={min} max={max} step={passo} value={valor} aria-label={rotulo}
        onChange={(e) => mudar(Number(e.target.value))}
        className="h-8 w-full cursor-pointer appearance-none rounded-full bg-transparent bg-center bg-no-repeat accent-primario"
        style={{ backgroundImage: `linear-gradient(90deg,rgb(var(--primario-contorno)) ${pct}%,rgb(var(--painel3)) ${pct}%)`, backgroundSize: '100% 6px' }}
      />
    </div>
  )
}

export function Cor({ valor, mudar, rotulo }: { valor: string; mudar: (v: string) => void; rotulo: string }) {
  return (
    <label className="flex items-center justify-between gap-3 py-1">
      <span className="text-[13px] text-texto2">{rotulo}</span>
      <span className="flex items-center gap-2">
        <span className="num text-[12px] uppercase text-texto3">{valor}</span>
        <span className="relative h-[34px] w-[34px] overflow-hidden rounded-md border border-contorno-fino" style={{ background: valor }}>
          <input type="color" value={valor} onChange={(e) => mudar(e.target.value.toUpperCase())} aria-label={rotulo}
            className="absolute inset-0 h-full w-full cursor-pointer opacity-0" />
        </span>
      </span>
    </label>
  )
}

// ------------------------------------------------------------------ indicadores
export function Selo({ cor = 'cinza', children, icone: Icone, className, titulo, sobreVideo }:
  { cor?: 'cinza' | 'violeta' | 'verde' | 'amarelo' | 'vermelho'; children: ReactNode; icone?: LucideIcon; className?: string; titulo?: string
    /** em cima de vídeo ou miniatura: chapa cheia e as cores do escuro, iguais nos dois fundos do app */
    sobreVideo?: boolean }) {
  const { tema } = useCores()
  const c = sobreVideo && cor !== 'cinza' ? cx('border-video-texto/20 bg-video-fundo/75',
    { violeta: 'text-video-texto', verde: 'text-video-ok', amarelo: 'text-video-atencao', vermelho: 'text-video-erro' }[cor]) : {
    cinza: 'bg-painel3 text-texto2 border-linha2',
    // "violeta" (nome antigo): destaque neutro-azulado; o primário fica só para botão principal e item escolhido
    violeta: 'bg-info/10 text-info border-info/30',
    verde: 'bg-sucesso/10 text-sucesso border-sucesso/25',
    amarelo: 'bg-atencao/10 text-atencao border-atencao/30',
    vermelho: 'bg-erro/10 text-erro border-erro/30',
  }[cor]
  return (
    <span title={titulo} data-tema={sobreVideo ? tema : undefined} data-fundo={sobreVideo ? 'escuro' : undefined}
      className={cx('inline-flex h-[22px] items-center gap-1 whitespace-nowrap rounded-md border px-1.5 text-[12px] font-medium', c, className)}>
      {/* atenção nunca vem só pela cor: sem ícone próprio, usa o triângulo */}
      {Icone ? <Icone className="h-3 w-3 shrink-0" strokeWidth={2.4} /> : cor === 'amarelo' || cor === 'vermelho' ? <AlertTriangle className="h-3 w-3 shrink-0" strokeWidth={2.4} /> : null}
      {children}
    </span>
  )
}

export function Barra({ valor, className, cor = 'bg-primario', indeterminada }:
  { valor: number; className?: string; cor?: string; indeterminada?: boolean }) {
  return (
    <div className={cx('h-1.5 overflow-hidden rounded-full bg-painel3', className)} role="progressbar" aria-valuenow={Math.round(valor * 100)} aria-valuemin={0} aria-valuemax={100}>
      <div className={cx('h-full rounded-full transition-[width] duration-500', cor, cor === 'bg-primario' && 'shadow-fio', indeterminada && 'animate-pulse')}
        style={{ width: `${Math.max(2, Math.min(100, valor * 100))}%` }} />
    </div>
  )
}

export function corNota(n: number) {
  return n >= 75 ? 'rgb(var(--sucesso))' : n >= 55 ? 'rgb(var(--atencao))' : 'rgb(var(--texto3))'
}

/** Nota com palavra, para leigos: "Ótimo · 92", "Bom · 78", "Fraco · 55". */
export function palavraNota(n: number): { palavra: string; classe: string } {
  if (n >= 85) return { palavra: 'Ótimo', classe: 'border-sucesso/35 bg-sucesso/10 text-sucesso' }
  if (n >= 60) return { palavra: 'Bom', classe: 'border-linha2 bg-painel3 text-texto' }
  return { palavra: 'Fraco', classe: 'border-linha2 bg-painel2 text-texto2' }
}

export function NotaPalavra({ nota, titulo, className }: { nota: number; titulo?: string; className?: string }) {
  const { palavra, classe } = palavraNota(nota)
  return (
    <span title={titulo} aria-label={`Nota ${palavra}, ${nota} de 100`}
      className={cx('inline-flex h-7 items-center gap-1.5 whitespace-nowrap rounded-lg border px-2.5 text-[13px] font-semibold', classe, className)}>
      {palavra}<span className="num font-medium opacity-[var(--apagado-a)]">· {nota}</span>
    </span>
  )
}

export function AnelNota({ nota, tam = 44, titulo }: { nota: number; tam?: number; titulo?: string }) {
  const r = tam / 2 - 3.5
  const c = 2 * Math.PI * r
  const cor = corNota(nota)
  return (
    <div className="relative shrink-0" style={{ width: tam, height: tam }} title={titulo} aria-label={`Nota ${nota} de 100`}>
      <svg width={tam} height={tam} className="-rotate-90">
        <circle cx={tam / 2} cy={tam / 2} r={r} fill="none" stroke="rgb(var(--painel3))" strokeWidth={4} />
        <circle cx={tam / 2} cy={tam / 2} r={r} fill="none" stroke={cor} strokeWidth={4} strokeLinecap="round"
          strokeDasharray={`${(nota / 100) * c} ${c}`} />
      </svg>
      <span className="num absolute inset-0 flex items-center justify-center text-[14px] font-semibold" style={{ color: cor }}>{nota}</span>
    </div>
  )
}

export function Esqueleto({ className }: { className?: string }) {
  return <div className={cx('esqueleto', className)} />
}

export function Vazio({ icone: Icone, titulo, texto, acao, className }:
  { icone: LucideIcon; titulo: string; texto?: ReactNode; acao?: ReactNode; className?: string }) {
  return (
    <div className={cx('flex flex-col items-center justify-center rounded-card border border-dashed border-linha2 px-6 py-14 text-center', className)}>
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-painel2 text-texto2"><Icone className="h-6 w-6" /></div>
      <h3 className="text-[15px] font-semibold text-texto">{titulo}</h3>
      {texto && <p className="mt-1.5 max-w-[46ch] text-[13px] leading-5 text-texto2">{texto}</p>}
      {acao && <div className="mt-5">{acao}</div>}
    </div>
  )
}

export function Aviso({ tipo = 'info', titulo, children, icone: Icone, className, acao }:
  { tipo?: 'info' | 'alerta' | 'erro' | 'ok'; titulo?: ReactNode; children?: ReactNode; icone?: LucideIcon; className?: string; acao?: ReactNode }) {
  const c = {
    info: 'border-info/25 bg-info/[0.06] text-info',
    alerta: 'border-atencao/30 bg-atencao/[0.07] text-atencao',
    erro: 'border-erro/30 bg-erro/[0.07] text-erro',
    ok: 'border-sucesso/25 bg-sucesso/[0.07] text-sucesso',
  }[tipo]
  // alerta e erro sempre com ícone (a cor sozinha não basta)
  const Simbolo = Icone ?? (tipo === 'alerta' ? AlertTriangle : tipo === 'erro' ? XCircle : tipo === 'info' ? Info : undefined)
  return (
    <div className={cx('flex gap-3 rounded-xl border px-3.5 py-3', c, className)}>
      {Simbolo && <Simbolo className="mt-0.5 h-4 w-4 shrink-0" />}
      <div className="min-w-0 flex-1 text-[13px] leading-5 text-texto2">
        {titulo && <div className="mb-0.5 font-medium text-texto">{titulo}</div>}
        {children}
      </div>
      {acao && <div className="shrink-0 self-center">{acao}</div>}
    </div>
  )
}

/** Falha ao buscar dados. Uma mensagem só, conforme o tipo de erro:
 *  - app fechado (sem conexão): linha curta, porque a faixa no alto da tela já explica como abrir; volta sozinha quando o app abre;
 *  - outro erro: a mensagem do app, com "Tentar de novo". */
export function ErroCarregar({ erro, tentar, titulo = 'Não consegui carregar', compacto, className }:
  { erro?: string | null; tentar?: () => void; titulo?: string; compacto?: boolean; className?: string }) {
  const { semConexao } = useApp()
  const [tentando, setTentando] = useState(false)
  const fechado = erro ? ehErroDeRede(erro) : semConexao
  // o app voltou: busca de novo sozinho
  const antes = useRef(semConexao)
  const tentarRef = useRef(tentar)
  tentarRef.current = tentar
  useEffect(() => {
    if (antes.current && !semConexao) tentarRef.current?.()
    antes.current = semConexao
  }, [semConexao])
  const Icone = fechado ? PlugZap : AlertTriangle
  const texto = fechado ? 'O app está fechado.' : erro || 'Algo deu errado ao buscar os dados.'
  const botao = tentar && (
    <Botao tam="sm" icone={RotateCcw} carregando={tentando}
      onClick={async () => { setTentando(true); try { await tentar() } finally { setTimeout(() => setTentando(false), 400) } }}>
      Tentar de novo
    </Botao>
  )
  if (compacto || fechado) {
    return (
      <div role="alert" className={cx('flex flex-wrap items-center gap-x-3 gap-y-2 rounded-xl border px-3.5 py-2.5',
        fechado ? 'border-linha2 bg-painel2/60' : 'border-erro/30 bg-erro/[0.06]', className)}>
        <Icone className={cx('h-4 w-4 shrink-0', fechado ? 'text-texto2' : 'text-erro')} />
        <span className="min-w-[200px] flex-1 text-[13px] leading-5 text-texto2"><span className="font-medium text-texto">{titulo}.</span> {texto}</span>
        {botao}
      </div>
    )
  }
  return (
    <div role="alert" className={cx('flex flex-col items-center justify-center rounded-card border border-erro/30 bg-erro/[0.04] px-6 py-12 text-center', className)}>
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-erro/10 text-erro"><Icone className="h-6 w-6" /></div>
      <h3 className="text-[15px] font-semibold text-texto">{titulo}</h3>
      <p className="mt-1.5 max-w-[52ch] text-[14px] leading-[22px] text-texto2">{texto}</p>
      {botao && <div className="mt-5">{botao}</div>}
    </div>
  )
}

// ------------------------------------------------------------------ janela modal e confirmação
export function Modal({ aberto, fechar, titulo, children, largura = 'max-w-md', semPadding, rodape, soNoBotao = false }:
  { aberto: boolean; fechar: () => void; titulo?: ReactNode; children: ReactNode; largura?: string; semPadding?: boolean
    /** 1.6.3: botões fixos no pé da janela (não rolam junto com o conteúdo) */
    rodape?: ReactNode
    /** 1.7.4: clique fora e Esc não fecham (janela com algo digitado que só aparece uma vez); o X continua */
    soNoBotao?: boolean }) {
  const ref = useRef<HTMLDivElement>(null)
  // quem abriu a janela recebe o foco de volta ao fechar (teclado e leitor de tela não se perdem)
  const origem = useRef<HTMLElement | null>(null)
  useEffect(() => {
    if (!aberto) return
    origem.current = document.activeElement as HTMLElement | null
    return () => { const o = origem.current; if (o && document.contains(o)) setTimeout(() => o.focus({ preventScroll: true }), 0) }
  }, [aberto])
  useEffect(() => {
    if (!aberto) return
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && !soNoBotao && fechar()
    document.addEventListener('keydown', esc)
    // foca a janela, a não ser que um botão dela já tenha o foco (autoFocus)
    if (!ref.current?.contains(document.activeElement)) ref.current?.focus({ preventScroll: true })
    return () => document.removeEventListener('keydown', esc)
  }, [aberto, fechar, soNoBotao])
  if (!aberto) return null
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-veu p-6 backdrop-blur-[2px]" onMouseDown={soNoBotao ? undefined : fechar}>
      <div ref={ref} tabIndex={-1} role="dialog" aria-modal="true" onMouseDown={(e) => e.stopPropagation()}
        className={cx('flex max-h-[calc(100dvh-48px)] w-full animate-entra flex-col rounded-2xl border border-linha2 bg-painel shadow-flutua outline-none', largura)}>
        {titulo && (
          <div className="flex shrink-0 items-center justify-between gap-4 border-b border-linha px-5 py-3.5">
            <h3 className="text-[15px] font-semibold">{titulo}</h3>
            <BotaoIcone icone={X} rotulo="Fechar" onClick={fechar} />
          </div>
        )}
        <div className={cx('min-h-0 overflow-auto', !semPadding && 'p-5')}>{children}</div>
        {rodape && (
          <div className="flex shrink-0 flex-wrap items-center justify-end gap-2 rounded-b-2xl border-t border-linha bg-painel px-5 py-3.5">{rodape}</div>
        )}
      </div>
    </div>,
    document.body,
  )
}

interface PedidoConfirmacao {
  titulo: string
  texto?: ReactNode
  confirmar?: string
  perigo?: boolean
  /** o foco começa em "Cancelar" (decisão que não dá para desfazer sozinha, ex.: autorização de outra pessoa) */
  focoCancelar?: boolean
  /** 1.6.2: texto do botão de não (padrão "Cancelar"), ex.: "Agora não" */
  cancelar?: string
}
const ConfirmCtx = createContext<(p: PedidoConfirmacao) => Promise<boolean>>(async () => false)
export const useConfirmar = () => useContext(ConfirmCtx)

export function ProvedorConfirmacao({ children }: { children: ReactNode }) {
  const [pedido, setPedido] = useState<(PedidoConfirmacao & { resolver: (v: boolean) => void }) | null>(null)
  const pedir = useCallback((p: PedidoConfirmacao) => new Promise<boolean>((resolver) => setPedido({ ...p, resolver })), [])
  const fim = (v: boolean) => {
    pedido?.resolver(v)
    setPedido(null)
  }
  return (
    <ConfirmCtx.Provider value={pedir}>
      {children}
      <Modal aberto={!!pedido} fechar={() => fim(false)}>
        {pedido && (
          <div>
            <h3 className="text-[16px] font-semibold">{pedido.titulo}</h3>
            {pedido.texto && <div className="mt-2 text-[14px] leading-6 text-texto2">{pedido.texto}</div>}
            <div className="mt-6 flex justify-end gap-2">
              <Botao variante="fantasma" onClick={() => fim(false)} autoFocus={!!pedido.perigo || !!pedido.focoCancelar}>{pedido.cancelar || 'Cancelar'}</Botao>
              <Botao variante={pedido.perigo ? 'perigo' : 'primario'} onClick={() => fim(true)} autoFocus={!pedido.perigo && !pedido.focoCancelar}>
                {pedido.confirmar || 'Confirmar'}
              </Botao>
            </div>
          </div>
        )}
      </Modal>
    </ConfirmCtx.Provider>
  )
}
